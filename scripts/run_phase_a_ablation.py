#!/usr/bin/env python3
"""Phase A: 개발용 전체 질문 ablation (top1/top3/MRR). #16 원칙: 주제별 규칙 금지."""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.run_rerank_eval import HOLDOUT_R  # noqa: E402
from scripts.run_phase7_matrix import (  # noqa: E402
    DEV_H,
    DEV_M,
    DEV_N,
    DEV_P,
    HOLDOUT_Q,
)
from src.evaluate import load_questions, score_question  # noqa: E402
from src.rerank import RerankSearcher  # noqa: E402
from src.search import HybridSearcher  # noqa: E402


def summarize(rows: list[dict]) -> dict:
    n = len(rows)
    return {
        "top1": sum(1 for r in rows if r["rank1"]),
        "top3": sum(1 for r in rows if r["top3"]),
        "mrr": round(sum(r["mrr"] for r in rows) / max(1, n), 4),
        "n": n,
    }


ABLATION_KEYS = (
    "SECURITY_RAG_TITLE_EMB_RRF",
    "SECURITY_RAG_AUTO_LEXICON",
    "SECURITY_RAG_DISABLE_MANUAL_REPLACE",
    "SECURITY_RAG_RERANK_CANDIDATES",
)


def eval_config(searcher_cls, env: dict, label: str) -> dict:
    for k in ABLATION_KEYS:
        os.environ.pop(k, None)
    for k, v in env.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    eval6 = load_questions(ROOT / "tests/eval_questions.yaml")
    sets = [
        ("eval_6", eval6, "개발"),
        ("dev_H", DEV_H, "개발"),
        ("dev_N", DEV_N, "개발(오염)"),
        ("dev_M", DEV_M, "개발"),
        ("dev_P", DEV_P, "개발"),
        ("holdout_Q", HOLDOUT_Q, "개발(이전홀드아웃)"),
        ("holdout_R_new", HOLDOUT_R, "개발(비공개 R·튜닝금지)"),
    ]
    t0 = time.time()
    searcher = searcher_cls()
    per_set: dict[str, dict] = {}
    all_rows: list[dict] = []
    for name, qs, role in sets:
        rows = []
        for q in qs:
            r = score_question(searcher, q, "hybrid")
            rows.append(
                {
                    "id": r["id"],
                    "top3": bool(r["top3_ok"]),
                    "rank1": bool(r["rank1_ok"]),
                    "mrr": float(r["mrr"]),
                    "role": role,
                }
            )
        per_set[name] = {"summary": summarize(rows), "role": role, "rows": rows}
        all_rows.extend(rows)
    sec = round(time.time() - t0, 1)
    web_note = {
        "title_emb_rrf": env.get("SECURITY_RAG_TITLE_EMB_RRF", "1") not in (
            "0",
            "false",
            "no",
        ),
        "auto_lexicon": env.get("SECURITY_RAG_AUTO_LEXICON") == "1",
        "manual_replace_off": env.get("SECURITY_RAG_DISABLE_MANUAL_REPLACE") == "1",
        "rerank": searcher_cls is RerankSearcher,
        "rerank_candidates": env.get("SECURITY_RAG_RERANK_CANDIDATES", "20"),
        "cf_rerank_substitute": "@cf/baai/bge-reranker-base (B 단계, Workers AI)",
    }
    return {
        "label": label,
        "sec": sec,
        "web_portability": web_note,
        "total": summarize(all_rows),
        "sets": {k: v["summary"] for k, v in per_set.items()},
        "set_roles": {k: v["role"] for k, v in per_set.items()},
    }


CONFIGS = [
    ("baseline_hybrid", HybridSearcher, {"SECURITY_RAG_TITLE_EMB_RRF": "0"}),
    (
        "hybrid_title_emb",
        HybridSearcher,
        {"SECURITY_RAG_TITLE_EMB_RRF": "1"},
    ),
    (
        "hybrid_auto_lexicon",
        HybridSearcher,
        {"SECURITY_RAG_AUTO_LEXICON": "1"},
    ),
    (
        "hybrid_no_manual",
        HybridSearcher,
        {"SECURITY_RAG_DISABLE_MANUAL_REPLACE": "1"},
    ),
    (
        "hybrid_title_auto",
        HybridSearcher,
        {"SECURITY_RAG_TITLE_EMB_RRF": "1", "SECURITY_RAG_AUTO_LEXICON": "1"},
    ),
    ("rerank20", RerankSearcher, {"SECURITY_RAG_RERANK_CANDIDATES": "20"}),
    ("rerank40", RerankSearcher, {"SECURITY_RAG_RERANK_CANDIDATES": "40"}),
    (
        "title_emb_rerank20",
        RerankSearcher,
        {
            "SECURITY_RAG_TITLE_EMB_RRF": "1",
            "SECURITY_RAG_RERANK_CANDIDATES": "20",
        },
    ),
]


def main() -> int:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "reports/phase_a_ablation.json"
    md = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "reports/phase_a_ablation.md"
    results = []
    for label, cls, env in CONFIGS:
        print(f"== {label} ==", flush=True)
        results.append(eval_config(cls, env, label))
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "# Phase A 검색 ablation (1라운드)",
        "",
        "| config | top1 | top3 | MRR | sec |",
        "|--------|------|------|-----|-----|",
    ]
    for r in results:
        t = r["total"]
        lines.append(
            f"| {r['label']} | {t['top1']}/{t['n']} | {t['top3']}/{t['n']} | {t['mrr']} | {r['sec']} |"
        )
    lines.append("")
    lines.append("세트 역할: eval/H/N/M/P/Q/R — 모두 **개발용 표기**. R은 튜닝 금지.")
    lines.append("Workers AI rerank: VM에 Cloudflare 시크릿 없음 → B 단계에서 @cf/baai/bge-reranker-base 비교 예정.")
    lines.append("④ parent context 임베딩: 재색인 필요 → 이번 라운드 미적용( rerank passage 헤더만).")
    md.write_text("\n".join(lines), encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())