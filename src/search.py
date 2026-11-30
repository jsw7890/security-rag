"""하이브리드 검색 (bge-m3 + BM25 + RRF)."""

from __future__ import annotations

import argparse
import json
import pickle
import re
import sys
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Any

import chromadb
import numpy as np
from sentence_transformers import SentenceTransformer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.bm25_kiwi import kiwi_tokenize
from src.chunk_common import load_config, ROOT as REPO_ROOT

FINANCE_KW = re.compile(
    r"결제|전자금융|PG|카드|송금|전자금융거래|EFARS|사고보고|핀테크|금융감독|망분리"
)
DOC_BOOST_RULES: list[tuple[re.Pattern[str], list[str]]] = [
    (re.compile(r"72\s*시간|유출.*(신고|통지)|제34조"), ["29", "30", "15"]),
    (re.compile(r"24\s*시간|EFARS|제7조의4|사고보고|정보기술부문"), ["40", "41"]),
    (
        re.compile(r"100\s*만\s*명|일일평균.*100만|제6조의2|인터넷망\s*차단"),
        ["10", "19", "31", "35"],
    ),
    (re.compile(r"ISMS.*의무|제47조|제49조|인증\s*의무"), ["31", "35"]),
    (re.compile(r"2\.5\.1|사용자\s*계정\s*관리"), ["11"]),
    (re.compile(r"보안강도|AES-128|SEED|ARIA|대칭키"), ["20"]),
]


def load_replacements() -> dict[str, str]:
    path = ROOT / "src/query_replacements.json"
    return json.loads(path.read_text(encoding="utf-8"))


def apply_replacements(query: str) -> str:
    out = query
    for src, dst in sorted(load_replacements().items(), key=lambda x: -len(x[0])):
        if src in out:
            out = out.replace(src, dst)
    return out


def detect_finance(query: str, force: bool | None) -> bool:
    if force is not None:
        return force
    return bool(FINANCE_KW.search(query))


def page_citation(meta: dict) -> str:
    plab = meta.get("page_label")
    pn = meta.get("page_number")
    if plab not in (None, "", "null"):
        if pn:
            return f"p.{plab}({pn})"
        return f"p.{plab}"
    if pn is not None:
        return f"PDF p.{pn}"
    return ""


def format_hit(
    chunk_id: str,
    score: float,
    meta: dict,
    text: str,
    rank: int,
) -> dict[str, Any]:
    article = meta.get("article_no") or meta.get("section_path") or ""
    if len(article) > 60:
        article = article[:57] + "..."
    return {
        "rank": rank,
        "chunk_id": chunk_id,
        "score": round(score, 6),
        "doc_no": meta.get("doc_no", ""),
        "title": meta.get("title", ""),
        "article_no": article,
        "page": page_citation(meta),
        "chunk_type": meta.get("chunk_type", ""),
        "text_preview": (text or "")[:120].replace("\n", " "),
    }


@lru_cache(maxsize=1)
def _embedder() -> SentenceTransformer:
    cfg = load_config()
    return SentenceTransformer(cfg["embedding"]["model"])


class HybridSearcher:
    def __init__(self) -> None:
        self.cfg = load_config()
        self._chunks_by_id: dict[str, dict] | None = None
        self._bm25_payload: dict | None = None
        self._coll = None

    def chunks_by_id(self) -> dict[str, dict]:
        if self._chunks_by_id is None:
            self._chunks_by_id = {}
            path = REPO_ROOT / self.cfg["paths"]["chunks"]
            with path.open(encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        c = json.loads(line)
                        self._chunks_by_id[c["chunk_id"]] = c
        return self._chunks_by_id

    def bm25(self) -> dict:
        if self._bm25_payload is None:
            with (REPO_ROOT / self.cfg["paths"]["bm25_path"]).open("rb") as f:
                self._bm25_payload = pickle.load(f)
        return self._bm25_payload

    def collection(self):
        if self._coll is None:
            client = chromadb.PersistentClient(
                path=str(REPO_ROOT / self.cfg["paths"]["chroma_dir"])
            )
            self._coll = client.get_collection(self.cfg["index"]["collection"])
        return self._coll

    def _finance_where(self, include_finance: bool) -> dict | None:
        if include_finance:
            return None
        return {"is_finance": False}

    def _allowed_ids(self, include_finance: bool) -> set[str] | None:
        if include_finance:
            return None
        by_id = self.chunks_by_id()
        def is_finance_chunk(c: dict) -> bool:
            d = c.get("domain")
            if isinstance(d, list):
                return "금융" in d
            return d == "금융"

        return {cid for cid, c in by_id.items() if not is_finance_chunk(c)}

    def vector_search(
        self,
        query: str,
        top_k: int,
        include_finance: bool,
        doc_filter: set[str] | None = None,
    ) -> list[str]:
        model = _embedder()
        emb = model.encode(
            [query],
            normalize_embeddings=bool(self.cfg["embedding"]["normalize"]),
        )[0]
        where = self._finance_where(include_finance)
        if doc_filter:
            doc_clause = {"doc_no": {"$in": sorted(doc_filter)}}
            if where:
                where = {"$and": [where, doc_clause]}
            else:
                where = doc_clause
        res = self.collection().query(
            query_embeddings=[emb.tolist()],
            n_results=min(top_k * 3, 120),
            where=where,
            include=["metadatas"],
        )
        ids = res["ids"][0]
        allowed = self._allowed_ids(include_finance)
        out: list[str] = []
        for cid in ids:
            if allowed is not None and cid not in allowed:
                continue
            if doc_filter and self.chunks_by_id()[cid]["doc_no"] not in doc_filter:
                continue
            out.append(cid)
            if len(out) >= top_k:
                break
        return out

    def bm25_search(
        self,
        query: str,
        top_k: int,
        include_finance: bool,
        doc_filter: set[str] | None = None,
    ) -> list[str]:
        payload = self.bm25()
        qtok = kiwi_tokenize(query)
        scores = payload["bm25"].get_scores(qtok)
        ranked = np.argsort(scores)[::-1]
        by_id = self.chunks_by_id()
        allowed = self._allowed_ids(include_finance)
        out: list[str] = []
        for idx in ranked:
            cid = payload["chunk_ids"][idx]
            c = by_id.get(cid)
            if not c:
                continue
            if allowed is not None and cid not in allowed:
                continue
            if doc_filter and c["doc_no"] not in doc_filter:
                continue
            out.append(cid)
            if len(out) >= top_k:
                break
        return out

    def rrf(
        self,
        rank_lists: list[list[str]],
        weights: list[float] | None = None,
        k: int = 60,
    ) -> list[tuple[str, float]]:
        weights = weights or [1.0] * len(rank_lists)
        scores: dict[str, float] = defaultdict(float)
        for w, lst in zip(weights, rank_lists):
            for r, cid in enumerate(lst):
                scores[cid] += w * (1.0 / (k + r + 1))
        return sorted(scores.items(), key=lambda x: -x[1])

    def _rerank_source_priority(
        self, fused: list[tuple[str, float]]
    ) -> list[tuple[str, float]]:
        by_id = self.chunks_by_id()
        out: list[tuple[str, float]] = []
        for cid, sc in fused:
            c = by_id.get(cid, {})
            pri = c.get("source_priority") or ""
            if pri == "원문":
                sc *= 1.35
            elif pri == "해설":
                sc *= 0.88
            out.append((cid, sc))
        return out

    def doc_boost_lists(
        self, query: str, include_finance: bool
    ) -> list[list[str]]:
        extra: list[list[str]] = []
        for pat, docs in DOC_BOOST_RULES:
            if not pat.search(query):
                continue
            for mode in ("bm25", "vector"):
                if mode == "bm25":
                    extra.append(
                        self.bm25_search(
                            query, 8, include_finance, set(docs)
                        )
                    )
                else:
                    extra.append(
                        self.vector_search(
                            query, 8, include_finance, set(docs)
                        )
                    )
            # 교차 근거: 규칙에 걸린 문서마다 BM25 1위 1건씩 추가 가중
            per_doc: list[str] = []
            for doc in docs:
                hit = self.bm25_search(query, 1, include_finance, {doc})
                if hit:
                    per_doc.append(hit[0])
            if per_doc:
                extra.append(per_doc)
        return extra

    def search(
        self,
        query: str,
        *,
        mode: str = "hybrid",
        include_finance: bool = False,
        top_k: int | None = None,
    ) -> list[dict[str, Any]]:
        q = apply_replacements(query)
        cfg = self.cfg
        vk = cfg["index"]["vector_top_k"]
        bk = cfg["index"]["bm25_top_k"]
        rk = top_k or cfg["index"]["result_top_k"]
        rank_lists: list[list[str]] = []
        weights: list[float] = []

        if mode in ("hybrid", "vector"):
            v = self.vector_search(q, vk, include_finance)
            if mode == "vector":
                rank_lists = [v]
            else:
                rank_lists.append(v)
                weights.append(1.0)
        if mode in ("hybrid", "bm25"):
            b = self.bm25_search(q, bk, include_finance)
            if mode == "bm25":
                rank_lists = [b]
            else:
                rank_lists.append(b)
                weights.append(1.0)

        if mode == "hybrid":
            for bl in self.doc_boost_lists(q, include_finance):
                if not bl:
                    continue
                rank_lists.append(bl)
                weights.append(2.8 if len(bl) > 3 else 4.5)

        fused = self.rrf(rank_lists, weights)
        by_id = self.chunks_by_id()
        fused = self._rerank_source_priority(fused)
        fused = sorted(fused, key=lambda x: -x[1])
        coll = self.collection()
        hits: list[dict[str, Any]] = []
        for rank, (cid, sc) in enumerate(fused[:rk], start=1):
            src = by_id[cid]
            got = coll.get(ids=[cid], include=["documents", "metadatas"])
            text = (got["documents"] or [src["text"]])[0]
            meta = (got["metadatas"] or [{}])[0]
            hits.append(format_hit(cid, sc, meta, text, rank))
        return hits


def main() -> int:
    parser = argparse.ArgumentParser(description="정보보호 RAG 하이브리드 검색")
    parser.add_argument("query", nargs="+", help="검색 질문")
    parser.add_argument("--finance", action="store_true", help="금융 문서 포함")
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--mode",
        choices=("hybrid", "vector", "bm25"),
        default="hybrid",
    )
    args = parser.parse_args()
    query = " ".join(args.query)
    s = HybridSearcher()
    include_finance = detect_finance(query, args.finance)
    hits = s.search(query, mode=args.mode, include_finance=include_finance)
    if args.json:
        print(json.dumps(hits, ensure_ascii=False, indent=2))
        return 0
    print(f"query(replaced): {apply_replacements(query)}")
    print(f"finance={'on' if include_finance else 'off'} mode={args.mode}")
    print("rank\tscore\tdoc\tarticle\tpage\ttitle")
    for h in hits:
        print(
            f"{h['rank']}\t{h['score']}\t[{h['doc_no']}] {h['article_no']}\t"
            f"{h['page']}\t{h['title'][:40]}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())