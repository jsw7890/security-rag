#!/usr/bin/env python3
"""Phase7: 검증·개발세트·홀드아웃 P — hybrid top3, DOC_BOOST ON/OFF."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.evaluate import load_questions, score_question  # noqa: E402
from src.search import HybridSearcher  # noqa: E402

DEV_H = [
    {"id": "H1", "query": "접속기록은 최소 얼마 동안 보관해야 하나요?", "finance": False, "expect": [{"doc_no": "10", "article_patterns": ["제8조"]}]},
    {"id": "H2", "query": "회원 비밀번호를 DB에 저장할 때 어떻게 해야 하나요?", "finance": False, "expect": [{"doc_no": "10", "article_patterns": ["제7조"]}]},
    {"id": "H3", "query": "사무실에 CCTV를 설치할 때 안내판은 어떻게 해야 하나요?", "finance": False, "expect": [{"doc_no": "29", "article_patterns": ["제25조"]}]},
    {"id": "H4", "query": "랜섬웨어에 감염됐을 때 처음에 무엇을 해야 하나요?", "finance": False, "expect": [{"doc_no": "21", "article_patterns": ["랜섬웨어"]}]},
    {"id": "H5", "query": "가명정보를 다른 회사와 결합하려면 어떻게 해야 하나요?", "finance": False, "expect": [{"doc_no": "13", "article_patterns": ["제28조"]}]},
]
DEV_N = [
    {"id": "N1", "query": "개인정보가 유출되면 정보주체에게 어떤 내용을 알려야 해?", "finance": False, "expect": [{"doc_no": "29", "article_patterns": ["제34조"]}]},
    {"id": "N2", "query": "개인정보 처리방침에는 무엇을 적어야 해?", "finance": False, "expect": [{"doc_no": "29", "article_patterns": ["제30조"]}]},
    {"id": "N3", "query": "만 14세 미만 아이의 개인정보를 받으려면 어떻게 해야 해?", "finance": False, "expect": [{"doc_no": "29", "article_patterns": ["제22조의2"]}]},
    {"id": "N4", "query": "다 쓴 개인정보는 어떻게 파기해야 해?", "finance": False, "expect": [{"doc_no": "29", "article_patterns": ["제21조"]}, {"doc_no": "10", "article_patterns": ["파기"]}]},
    {"id": "N5", "query": "주민등록번호는 언제 처리할 수 있어?", "finance": False, "expect": [{"doc_no": "29", "article_patterns": ["제24조의2"]}]},
]
DEV_M = [
    {"id": "M1", "query": "개인정보 보호책임자는 어떤 업무를 해?", "finance": False, "expect": [{"doc_no": "29", "article_patterns": ["제31조"]}]},
    {"id": "M2", "query": "개인정보 영향평가는 어떤 경우에 해야 해?", "finance": False, "expect": [{"doc_no": "29", "article_patterns": ["제33조"]}, {"doc_no": "30", "article_patterns": ["제33", "36"]}]},
    {"id": "M3", "query": "개인정보 처리를 외부 업체에 맡길 때 계약서에 뭘 넣어야 해?", "finance": False, "expect": [{"doc_no": "29", "article_patterns": ["제26조"]}]},
    {"id": "M4", "query": "정보주체가 자기 개인정보 열람을 요구하면 어떻게 처리해야 해?", "finance": False, "expect": [{"doc_no": "29", "article_patterns": ["제35조"]}]},
    {"id": "M5", "query": "개인정보를 해외로 보내려면 어떻게 해야 해?", "finance": False, "expect": [{"doc_no": "29", "article_patterns": ["제28조의8"]}]},
]
DEV_P = [
    {"id": "P1", "query": "개인정보 수집 동의를 받을 때 정보주체에게 꼭 알려야 하는 건?", "finance": False, "expect": [{"doc_no": "29", "article_patterns": ["제15조"]}]},
    {"id": "P2", "query": "개인정보를 원래 목적 말고 다른 데 쓰거나 남에게 줄 수 있는 경우는?", "finance": False, "expect": [{"doc_no": "29", "article_patterns": ["제18조"]}]},
    {"id": "P3", "query": "건강 정보 같은 민감정보는 언제 처리할 수 있어?", "finance": False, "expect": [{"doc_no": "29", "article_patterns": ["제23조"]}]},
    {"id": "P4", "query": "드론이나 블랙박스처럼 움직이는 카메라로 촬영할 때 지켜야 할 건?", "finance": False, "expect": [{"doc_no": "29", "article_patterns": ["제25조의2"]}]},
    {"id": "P5", "query": "내 개인정보 처리를 멈춰 달라고 요구하면 회사는 어떻게 해야 해?", "finance": False, "expect": [{"doc_no": "29", "article_patterns": ["제37조"]}]},
]
HOLDOUT_Q = [
    {"id": "Q1", "query": "고객 정보를 협력사에 넘길 때 동의 받으면서 알려야 할 건?", "finance": False, "expect": [{"doc_no": "29", "article_patterns": ["제17조"]}]},
    {"id": "Q2", "query": "가명처리한 정보는 동의 없이 쓸 수 있어?", "finance": False, "expect": [{"doc_no": "29", "article_patterns": ["제28조의2"]}]},
    {"id": "Q3", "query": "여권번호 같은 고유식별정보는 어떻게 처리해야 해?", "finance": False, "expect": [{"doc_no": "29", "article_patterns": ["제24조"]}]},
    {"id": "Q4", "query": "내 개인정보를 삭제해 달라고 하면 회사는 어떻게 해야 해?", "finance": False, "expect": [{"doc_no": "29", "article_patterns": ["제36조"]}]},
    {"id": "Q5", "query": "개인정보 때문에 피해를 보면 손해배상 받을 수 있어?", "finance": False, "expect": [{"doc_no": "29", "article_patterns": ["제39조"]}]},
    {"id": "Q6", "query": "내부 관리계획에는 어떤 내용이 들어가야 해?", "finance": False, "expect": [{"doc_no": "10", "article_patterns": ["제4조"]}]},
]


def run_block(searcher: HybridSearcher, name: str, questions: list) -> dict:
    rows = []
    for q in questions:
        r = score_question(searcher, q, "hybrid")
        rows.append({"id": r["id"], "top3_ok": r["top3_ok"], "query": q["query"][:50]})
    return {"name": name, "pass": sum(1 for x in rows if x["top3_ok"]), "n": len(rows), "rows": rows}


def main() -> int:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/tmp/phase7_matrix.json")
    eval6 = load_questions(ROOT / "tests/eval_questions.yaml")
    results: dict = {}
    for label, boost_on in [("boost_on", True), ("boost_off", False)]:
        if boost_on:
            os.environ.pop("SECURITY_RAG_DISABLE_DOC_BOOST", None)
        else:
            os.environ["SECURITY_RAG_DISABLE_DOC_BOOST"] = "1"
        # fresh searcher (bm25 cache ok; doc flag read per call)
        searcher = HybridSearcher()
        blocks = [
            run_block(searcher, "eval_6", eval6),
            run_block(searcher, "dev_H", DEV_H),
            run_block(searcher, "dev_N", DEV_N),
            run_block(searcher, "dev_M", DEV_M),
            run_block(searcher, "dev_P", DEV_P),
            run_block(searcher, "holdout_Q", HOLDOUT_Q),
        ]
        results[label] = blocks
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    for label, blocks in results.items():
        print(label, {b["name"]: f"{b['pass']}/{b['n']}" for b in blocks})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())