#!/usr/bin/env python3
"""Phase5 개선 후 hybrid 1회: 검증 6 + 홀드아웃 H + 신규 N → JSON."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.evaluate import load_questions, score_question  # noqa: E402
from src.search import HybridSearcher  # noqa: E402

HOLDOUT = [
    {
        "id": "H1",
        "query": "접속기록은 최소 얼마 동안 보관해야 하나요?",
        "finance": False,
        "expect": [{"doc_no": "10", "article_patterns": ["제8조", "8조"]}],
        "label": "10 제8조",
    },
    {
        "id": "H2",
        "query": "회원 비밀번호를 DB에 저장할 때 어떻게 해야 하나요?",
        "finance": False,
        "expect": [{"doc_no": "10", "article_patterns": ["제7조", "7조"]}],
        "label": "10 제7조",
    },
    {
        "id": "H3",
        "query": "사무실에 CCTV를 설치할 때 안내판은 어떻게 해야 하나요?",
        "finance": False,
        "expect": [{"doc_no": "29", "article_patterns": ["제25조", "25조"]}],
        "label": "29 제25조",
    },
    {
        "id": "H4",
        "query": "랜섬웨어에 감염됐을 때 처음에 무엇을 해야 하나요?",
        "finance": False,
        "expect": [{"doc_no": "21", "article_patterns": ["랜섬웨어", "대응"]}],
        "label": "21 랜섬웨어 대응",
    },
    {
        "id": "H5",
        "query": "가명정보를 다른 회사와 결합하려면 어떻게 해야 하나요?",
        "finance": False,
        "expect": [
            {"doc_no": "13", "article_patterns": ["제28조", "28조", "결합"]}
        ],
        "label": "13 가명정보 가이드 (29 제28조의3 OR)",
    },
]

NEW_HOLDOUT = [
    {
        "id": "N1",
        "query": "개인정보가 유출되면 정보주체에게 어떤 내용을 알려야 해?",
        "finance": False,
        "expect": [{"doc_no": "29", "article_patterns": ["제34조", "34조"]}],
        "label": "29 제34조",
    },
    {
        "id": "N2",
        "query": "개인정보 처리방침에는 무엇을 적어야 해?",
        "finance": False,
        "expect": [{"doc_no": "29", "article_patterns": ["제30조", "30조"]}],
        "label": "29 제30조",
    },
    {
        "id": "N3",
        "query": "만 14세 미만 아이의 개인정보를 받으려면 어떻게 해야 해?",
        "finance": False,
        "expect": [{"doc_no": "29", "article_patterns": ["제22조의2", "22조의2"]}],
        "label": "29 제22조의2",
    },
    {
        "id": "N4",
        "query": "다 쓴 개인정보는 어떻게 파기해야 해?",
        "finance": False,
        "expect": [
            {"doc_no": "29", "article_patterns": ["제21조", "21조"]},
            {"doc_no": "10", "article_patterns": ["파기", "제21조"]},
        ],
        "label": "29 제21조 또는 10 파기 조항",
    },
    {
        "id": "N5",
        "query": "주민등록번호는 언제 처리할 수 있어?",
        "finance": False,
        "expect": [{"doc_no": "29", "article_patterns": ["제24조의2", "24조의2"]}],
        "label": "29 제24조의2",
    },
]


def brief_hits(hits: list[dict], n: int = 8) -> str:
    parts = []
    for h in hits[:n]:
        parts.append(
            f"{h['rank']}·{h['doc_no']}·{h.get('article_no','')}·{h.get('page','')}"
        )
    return "; ".join(parts)


def main() -> int:
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/tmp/phase5_improve.json")
    eval_qs = load_questions(ROOT / "tests/eval_questions.yaml")
    for q in eval_qs:
        q["label"] = ",".join(
            f"{e['doc_no']} {'/'.join(e.get('article_patterns', []))}"
            for e in q.get("expect", [])
        )
    searcher = HybridSearcher()
    sections: list[dict] = []
    for title, questions in (
        ("eval_6", eval_qs),
        ("holdout_H", HOLDOUT),
        ("holdout_N", NEW_HOLDOUT),
    ):
        rows = []
        for q in questions:
            r = score_question(searcher, q, "hybrid")
            rows.append(
                {
                    **r,
                    "label": q.get("label", ""),
                    "brief": brief_hits(r["hits_top8"]),
                }
            )
        sections.append(
            {
                "name": title,
                "top3_pass": sum(1 for r in rows if r["top3_ok"]),
                "n": len(rows),
                "rows": rows,
            }
        )
    payload = {"sections": sections}
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({s["name"]: f"{s['top3_pass']}/{s['n']}" for s in sections}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())