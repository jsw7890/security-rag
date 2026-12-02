"""하이브리드 검색 (bge-m3 + BM25 + RRF)."""

from __future__ import annotations

import argparse
import json
import os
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
from src.index_text import extract_article_heading

FINANCE_KW = re.compile(
    r"결제|전자금융|PG|카드|송금|전자금융거래|EFARS|사고보고|핀테크|금융감독|망분리"
)
# 지시 #16: 검증 6문항 겨냥 DOC_BOOST 제거(숫자·ISMS 등 과적합). ablation 호환용 빈 목록.
DOC_BOOST_RULES: list[tuple[re.Pattern[str], list[str]]] = []

OBLIGATION_Q = re.compile(
    r"(어떻게|무엇을|얼마(?:나)?|언제|적어야|해야\s*해|해야\s*하|할\s*수\s*있|보관해야)"
)
DEVSEC_TOPIC = re.compile(r"취약점|진단|CWE|코드\s*삽입|시큐어\s*코딩")
# 단행 침해·가이드형 질문(의무 조문 vs 운영 가이드 구분, 주제 키워드 목록 없음)
GUIDE_OPERATIONAL = re.compile(
    r"랜섬웨어|침해사고\s*대응|해킹\s*대응|감염\s*됐|감염되"
)


def _flag(name: str) -> bool:
    return os.environ.get(name, "").lower() in ("1", "true", "yes")


def _title_emb_rrf_enabled() -> bool:
    """Phase A 채택: 기본 켜짐. 끄려면 SECURITY_RAG_TITLE_EMB_RRF=0."""
    v = os.environ.get("SECURITY_RAG_TITLE_EMB_RRF", "1")
    return v.lower() not in ("0", "false", "no")


def load_replacements() -> dict[str, str]:
    path = ROOT / "src/query_replacements.json"
    base: dict[str, str] = {}
    if not _flag("SECURITY_RAG_DISABLE_MANUAL_REPLACE"):
        base = json.loads(path.read_text(encoding="utf-8"))
        for fname in ("legal_colloquial.json", "legal_colloquial_manual.json"):
            p = ROOT / "src" / fname
            if p.exists():
                base = {**base, **json.loads(p.read_text(encoding="utf-8"))}
    if _flag("SECURITY_RAG_AUTO_LEXICON"):
        auto = ROOT / "src/auto_lexicon.json"
        if auto.exists():
            base = {**base, **json.loads(auto.read_text(encoding="utf-8"))}
    return base


def doc_boost_enabled() -> bool:
    return os.environ.get("SECURITY_RAG_DISABLE_DOC_BOOST", "").lower() not in (
        "1",
        "true",
        "yes",
    )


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
        self, fused: list[tuple[str, float]], query: str
    ) -> list[tuple[str, float]]:
        by_id = self.chunks_by_id()
        q = apply_replacements(query)
        out_list: list[tuple[str, float]] = []
        for cid, sc in fused:
            c = by_id.get(cid, {})
            text = c.get("text") or ""
            pri = c.get("source_priority") or ""
            dtype = c.get("doc_type") or ""
            dno = c.get("doc_no") or ""

            if pri == "원문":
                sc *= 1.35
            elif pri == "해설":
                sc *= 0.88

            # 의무·절차 질문에서 개발보안 진단 가이드(33 등) 과다 노출 완화
            if OBLIGATION_Q.search(q) and not DEVSEC_TOPIC.search(q):
                if dno in ("33", "04") and c.get("chunk_type") == "item":
                    sc *= 0.82

            if GUIDE_OPERATIONAL.search(q):
                if "랜섬웨어" in q and "랜섬웨어" in text:
                    if dtype in ("가이드", "안내서", "지침"):
                        sc *= 1.2

            sim = self._heading_similarity(query, c)
            if dtype == "법령" and pri == "원문" and sim > 0:
                sc *= 1.0 + 0.14 * min(sim, 3.0)

            out_list.append((cid, sc))
        return out_list

    def _heading_similarity(self, query: str, chunk: dict) -> float:
        """질문 토큰 ↔ 조문 표제·번호 겹침(주제 키워드 목록 없음)."""
        qtok = set(kiwi_tokenize(apply_replacements(query)))
        if not qtok:
            return 0.0
        head = chunk.get("article_heading") or extract_article_heading(
            chunk.get("text") or ""
        )
        art = chunk.get("article_no") or ""
        htab = set(kiwi_tokenize(f"{head} {art}"))
        if not htab:
            return 0.0
        inter = len(qtok & htab)
        for t in qtok:
            if len(t) >= 2 and t in head:
                inter += 1
        if inter == 0:
            return 0.0
        return inter / max(1.0, len(qtok) ** 0.5)

    def _title_field_text(self, chunk: dict) -> str:
        parts = [
            chunk.get("article_no") or "",
            chunk.get("article_heading") or extract_article_heading(chunk.get("text") or ""),
            chunk.get("section_path") or "",
            chunk.get("item_code") or "",
            (chunk.get("title") or "")[:80],
        ]
        return " ".join(p for p in parts if p).strip()

    def _title_embedding_rrf(
        self, query: str, include_finance: bool, seeds: list[str], top_k: int = 14
    ) -> list[str]:
        """① bge-m3 질문↔제목 필드 코사인 유사도 RRF 축."""
        if not _title_emb_rrf_enabled():
            return []
        by_id = self.chunks_by_id()
        allowed = self._allowed_ids(include_finance)
        cand: list[str] = []
        seen: set[str] = set()
        for cid in seeds:
            if cid not in seen:
                seen.add(cid)
                cand.append(cid)
        extra: list[str] = []
        for cid, c in by_id.items():
            if allowed is not None and cid not in allowed:
                continue
            if len(extra) >= 120:
                break
            if c.get("doc_type") not in ("법령", "규정", "가이드", "안내서"):
                continue
            title = self._title_field_text(c)
            if title:
                extra.append(cid)
        pool = []
        for cid in cand + extra:
            if cid not in pool:
                pool.append(cid)
            if len(pool) >= 48:
                break
        if not pool:
            return []
        model = _embedder()
        qv = model.encode(
            [apply_replacements(query)],
            normalize_embeddings=True,
        )[0]
        titles = [self._title_field_text(by_id[cid])[:512] for cid in pool]
        tv = model.encode(titles, normalize_embeddings=True)
        scored = [(pool[i], float(np.dot(qv, tv[i]))) for i in range(len(pool))]
        scored.sort(key=lambda x: -x[1])
        return [cid for cid, _ in scored[:top_k]]

    def _law_heading_similarity_rrf(
        self, query: str, include_finance: bool, top_k: int = 14
    ) -> list[str]:
        """전체 법령 원문 청크를 표제 유사도로 순위화해 RRF에 추가."""
        by_id = self.chunks_by_id()
        allowed = self._allowed_ids(include_finance)
        scored: list[tuple[str, float]] = []
        for cid, c in by_id.items():
            if allowed is not None and cid not in allowed:
                continue
            if c.get("doc_type") != "법령" or c.get("source_priority") != "원문":
                continue
            sim = self._heading_similarity(query, c)
            if sim > 0:
                scored.append((cid, sim))
        scored.sort(key=lambda x: (-x[1], x[0]))
        return [cid for cid, _ in scored[:top_k]]

    def _original_law_reg_boost(
        self, query: str, include_finance: bool, top_k: int = 12
    ) -> list[str]:
        """의무·절차형 질문에서 개인정보 원문(법령·고시) BM25 상위."""
        rq = apply_replacements(query)
        if not OBLIGATION_Q.search(rq):
            return []
        if GUIDE_OPERATIONAL.search(rq):
            return []
        payload = self.bm25()
        qtok = kiwi_tokenize(apply_replacements(query))
        scores = payload["bm25"].get_scores(qtok)
        ranked = np.argsort(scores)[::-1]
        by_id = self.chunks_by_id()
        allowed = self._allowed_ids(include_finance)
        out: list[str] = []
        for idx in ranked:
            cid = payload["chunk_ids"][idx]
            if allowed is not None and cid not in allowed:
                continue
            c = by_id[cid]
            if c.get("source_priority") != "원문":
                continue
            if c.get("doc_type") not in ("법령", "규정"):
                continue
            dom = c.get("domain") or []
            if isinstance(dom, list) and "개인정보" not in dom and "법령" not in dom:
                continue
            out.append(cid)
            if len(out) >= top_k:
                break
        return out

    def doc_boost_lists(
        self, query: str, include_finance: bool
    ) -> list[list[str]]:
        if not doc_boost_enabled():
            return []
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
            law_reg = self._original_law_reg_boost(query, include_finance)
            if law_reg:
                rank_lists.append(law_reg)
                weights.append(2.0)
            head_sim = self._law_heading_similarity_rrf(query, include_finance)
            if head_sim:
                rank_lists.append(head_sim)
                weights.append(2.1)
            seed_ids = []
            if rank_lists:
                seed_ids = rank_lists[0][:15] + (rank_lists[1][:15] if len(rank_lists) > 1 else [])
            title_emb = self._title_embedding_rrf(query, include_finance, seed_ids)
            if title_emb:
                rank_lists.append(title_emb)
                weights.append(2.0)

        fused = self.rrf(rank_lists, weights)
        by_id = self.chunks_by_id()
        fused = self._rerank_source_priority(fused, query)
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