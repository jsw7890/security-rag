#!/usr/bin/env python3
"""재정렬 전/후 비교: 기존 세트 + 새 홀드아웃 R1~R8(이 평가 전에는 어디에도 사용 안 함, 튜닝 금지)."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.run_phase7_matrix import DEV_H, DEV_M, DEV_N, DEV_P, HOLDOUT_Q  # noqa: E402
from src.evaluate import load_questions, score_question  # noqa: E402
from src.rerank import RerankSearcher  # noqa: E402
from src.search import HybridSearcher  # noqa: E402

HOLDOUT_R = [
    {"id": "R1", "query": "회사가 합병되거나 영업을 넘길 때 고객 개인정보 이전 사실을 알려야 해?", "finance": False, "expect": [{"doc_no": "29", "article_patterns": ["제27조"]}]},
    {"id": "R2", "query": "개인정보 보호위원회는 어떤 일을 해?", "finance": False, "expect": [{"doc_no": "29", "article_patterns": ["제7조의8"]}]},
    {"id": "R3", "query": "개인정보처리시스템 접근권한은 어떻게 관리해야 해?", "finance": False, "expect": [{"doc_no": "10", "article_patterns": ["제5조"]}]},
    {"id": "R4", "query": "개인정보 침해로 분쟁이 생기면 어디에 조정을 신청해?", "finance": False, "expect": [{"doc_no": "29", "article_patterns": ["제43조"]}]},
    {"id": "R5", "query": "법을 어기면 과징금은 얼마까지 나와?", "finance": False, "expect": [{"doc_no": "29", "article_patterns": ["제64조의2"]}]},
    {"id": "R6", "query": "정보주체가 아닌 곳에서 받은 개인정보는 출처를 알려줘야 해?", "finance": False, "expect": [{"doc_no": "29", "article_patterns": ["제20조"]}]},
    {"id": "R7", "query": "개인정보 보관 장소 출입은 어떻게 통제해야 해?", "finance": False, "expect": [{"doc_no": "10", "article_patterns": ["제10조"]}]},
    {"id": "R8", "query": "개인정보 단체소송은 누가 제기할 수 있어?", "finance": False, "expect": [{"doc_no": "29", "article_patterns": ["제51조"]}]},
]


def run(searcher, sets):
    res = {}
    for name, qs in sets:
        rows = []
        for q in qs:
            r = score_question(searcher, q, "hybrid")
            rows.append({"id": r["id"], "top3": bool(r["top3_ok"]), "rank1": bool(r.get("rank1_ok", r.get("rank1")))})
            print(type(searcher).__name__, r["id"], "O" if r["top3_ok"] else "X", flush=True)
        res[name] = rows
    return res


def main() -> int:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "reports/rerank_eval.json"
    eval6 = load_questions(ROOT / "tests/eval_questions.yaml")
    sets = [("eval_6", eval6), ("dev_H", DEV_H), ("dev_N", DEV_N), ("dev_M", DEV_M), ("dev_P", DEV_P), ("holdout_Q", HOLDOUT_Q), ("holdout_R_new", HOLDOUT_R)]
    results = {}
    for label, cls in [("hybrid", HybridSearcher), ("hybrid+rerank", RerankSearcher)]:
        t = time.time()
        results[label] = run(cls(), sets)
        results[label + "_sec"] = round(time.time() - t, 1)
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    for label in ("hybrid", "hybrid+rerank"):
        summ = {k: f"{sum(r['top3'] for r in v)}/{len(v)}" for k, v in results[label].items()}
        print(label, results[label + "_sec"], "s", summ)
    for name in results["hybrid"]:
        a = {r["id"]: r["top3"] for r in results["hybrid"][name]}
        b = {r["id"]: r["top3"] for r in results["hybrid+rerank"][name]}
        diff = [f"{k}:{'O' if a[k] else 'X'}->{'O' if b[k] else 'X'}" for k in a if a[k] != b[k]]
        print(name, "changes:", diff or "-")
        if name == "holdout_R_new":
            print("R detail hybrid:", {k: 'O' if v else 'X' for k, v in a.items()})
            print("R detail rerank:", {k: 'O' if v else 'X' for k, v in b.items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())