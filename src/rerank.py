"""Cross-encoder 재정렬(bge-reranker-v2-m3). 유료 API 없음.

HybridSearcher가 뽑은 상위 후보(기본 30개)를 질문-본문 쌍으로 다시 점수 매겨
상위 top_k를 돌려준다. 특정 질문·단어 규칙 없이 모델 점수만 사용한다.
"""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Any

from sentence_transformers import CrossEncoder

from src.search import HybridSearcher

RERANK_MODEL = os.environ.get("SECURITY_RAG_RERANK_MODEL", "BAAI/bge-reranker-v2-m3")
MAX_LEN = int(os.environ.get("SECURITY_RAG_RERANK_MAXLEN", "384"))
CANDIDATES = int(os.environ.get("SECURITY_RAG_RERANK_CANDIDATES", "20"))


@lru_cache(maxsize=1)
def _cross_encoder() -> CrossEncoder:
    return CrossEncoder(RERANK_MODEL, max_length=MAX_LEN)


def _passage(chunk: dict, hit: dict) -> str:
    head = " ".join(
        str(x)
        for x in (
            hit.get("title") or chunk.get("title", ""),
            hit.get("article_no") or chunk.get("article_no", ""),
            chunk.get("article_heading", ""),
        )
        if x
    )
    body = chunk.get("search_text") or chunk.get("text") or hit.get("text", "")
    return f"{head}\n{body}"[:1200]


class RerankSearcher(HybridSearcher):
    """search()만 재정렬 결과로 바꾼 HybridSearcher."""

    def search(
        self,
        query: str,
        *,
        mode: str = "hybrid",
        include_finance: bool = False,
        top_k: int | None = None,
    ) -> list[dict[str, Any]]:
        k = top_k or self.cfg["index"]["result_top_k"]
        cands = super().search(
            query, mode=mode, include_finance=include_finance, top_k=max(CANDIDATES, k)
        )
        if not cands:
            return cands
        by_id = self.chunks_by_id()
        pairs = [(query, _passage(by_id.get(h["chunk_id"], {}), h)) for h in cands]
        scores = _cross_encoder().predict(pairs, batch_size=8, show_progress_bar=False)
        order = sorted(range(len(cands)), key=lambda i: -float(scores[i]))
        out: list[dict[str, Any]] = []
        for new_rank, i in enumerate(order[:k], start=1):
            h = dict(cands[i])
            h["hybrid_rank"] = h.get("rank")
            h["rank"] = new_rank
            h["rerank_score"] = float(scores[i])
            out.append(h)
        return out