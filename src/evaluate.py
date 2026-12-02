#!/usr/bin/env python3
"""검증 질문 자동 채점 (vector / bm25 / hybrid)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.search import HybridSearcher, apply_replacements, detect_finance


def load_questions(path: Path) -> list[dict]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data["questions"]


def hit_matches(expect: dict, hit: dict, chunk: dict) -> bool:
    if hit["doc_no"] != expect["doc_no"]:
        return False
    patterns = expect.get("article_patterns") or []
    article = hit.get("article_no") or chunk.get("article_no") or ""
    text = chunk.get("text") or ""
    for pat in patterns:
        if pat in article or pat in text:
            return True
    return False


def mrr_for_question(hits: list[dict], expect: list[dict], by_id: dict) -> float:
    """복수 expect 중 하나라도 맞으면 해당 rank의 역수."""
    for rank, h in enumerate(hits, start=1):
        cid = h["chunk_id"]
        chunk = by_id[cid]
        if any(hit_matches(exp, h, chunk) for exp in expect):
            return 1.0 / rank
    return 0.0


def score_question(
    searcher: HybridSearcher,
    q: dict,
    mode: str,
) -> dict[str, Any]:
    query = q["query"]
    finance = q.get("finance", False) or detect_finance(query, None)
    hits = searcher.search(query, mode=mode, include_finance=finance, top_k=8)
    by_id = searcher.chunks_by_id()
    top3 = hits[:3]
    top8 = hits
    expect = q.get("expect") or []
    matched_rank: dict[int, str] = {}
    for exp in expect:
        for h in top3:
            cid = h["chunk_id"]
            if hit_matches(exp, h, by_id[cid]):
                matched_rank.setdefault(exp["doc_no"], str(h["rank"]))
                break
    all_top3 = all(
        any(hit_matches(exp, h, by_id[h["chunk_id"]]) for h in top3) for exp in expect
    )
    rank1 = bool(hits) and any(
        hit_matches(exp, hits[0], by_id[hits[0]["chunk_id"]]) for exp in expect
    )
    return {
        "id": q["id"],
        "mode": mode,
        "query": query,
        "query_replaced": apply_replacements(query),
        "finance": finance,
        "top3_ok": all_top3,
        "rank1_ok": rank1,
        "mrr": mrr_for_question(hits, expect, by_id),
        "matched_ranks": matched_rank,
        "hits_top8": top8,
    }


def run_all(searcher: HybridSearcher, questions: list[dict]) -> dict:
    modes = ("vector", "bm25", "hybrid")
    rows: list[dict] = []
    for q in questions:
        for mode in modes:
            rows.append(score_question(searcher, q, mode))
    summary: dict[str, Any] = {}
    for mode in modes:
        sub = [r for r in rows if r["mode"] == mode]
        summary[mode] = {
            "top3_all": sum(1 for r in sub if r["top3_ok"]),
            "rank1_count": sum(1 for r in sub if r["rank1_ok"]),
            "mrr_mean": sum(r["mrr"] for r in sub) / max(1, len(sub)),
            "n": len(sub),
        }
    return {"rows": rows, "summary": summary}


def print_markdown_table(summary: dict) -> str:
    lines = [
        "| mode | top3 pass | rank1 | MRR |",
        "|------|-----------|-------|-----|",
    ]
    for mode in ("vector", "bm25", "hybrid"):
        s = summary[mode]
        lines.append(
            f"| {mode} | {s['top3_all']}/{s['n']} | {s['rank1_count']}/{s['n']} | {s['mrr_mean']:.3f} |"
        )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--questions",
        default=str(ROOT / "tests/eval_questions.yaml"),
    )
    parser.add_argument("--json", default="", help="write full result JSON path")
    args = parser.parse_args()
    questions = load_questions(Path(args.questions))
    searcher = HybridSearcher()
    result = run_all(searcher, questions)
    print(print_markdown_table(result["summary"]))
    if args.json:
        Path(args.json).write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    hybrid = result["summary"]["hybrid"]
    ok = hybrid["top3_all"] == 6 and hybrid["rank1_count"] >= 3
    print(f"hybrid_pass={'YES' if ok else 'NO'}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())