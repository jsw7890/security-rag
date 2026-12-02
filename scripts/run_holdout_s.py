#!/usr/bin/env python3
"""비공개 홀드아웃 S1~S8: 1회 실행, 코드·가중치 변경 금지(튜닝 금지)."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.evaluate import hit_matches, score_question  # noqa: E402
from src.rerank import RerankSearcher  # noqa: E402
from src.search import HybridSearcher  # noqa: E402

HOLDOUT_S = [
    {
        "id": "S1",
        "query": "개인정보 처리방침에는 어떤 내용이 반드시 들어가야 해?",
        "finance": False,
        "expect": [{"doc_no": "29", "article_patterns": ["제30조"]}],
        "note": "기대: 29번 제30조",
    },
    {
        "id": "S2",
        "query": "만 14세 미만 아이 개인정보를 받으려면 누구 동의가 필요해?",
        "finance": False,
        "expect": [{"doc_no": "29", "article_patterns": ["제22조의2"]}],
        "note": "기대: 29번 제22조의2",
    },
    {
        "id": "S3",
        "query": "주민등록번호는 어떤 경우에만 처리할 수 있어?",
        "finance": False,
        "expect": [{"doc_no": "29", "article_patterns": ["제24조의2"]}],
        "note": "기대: 29번 제24조의2",
    },
    {
        "id": "S4",
        "query": "ISMS-P에서 외부 위탁업체(외부자) 보안 관리 항목은 뭐야?",
        "finance": False,
        "expect": [{"doc_no": "11", "article_patterns": ["2.3"]}],
        "note": "기대: 11번 2.3.x",
    },
    {
        "id": "S5",
        "query": "클라우드 서비스 보안인증(CSAP) 받으려면 어떤 절차를 거쳐?",
        "finance": False,
        "expect": [{"doc_no": "22", "article_patterns": []}],
        "note": "기대: 22번",
    },
    {
        "id": "S6",
        "query": "소프트웨어 개발할 때 SQL 삽입 같은 보안약점은 어떻게 점검해?",
        "finance": False,
        "expect": [{"doc_no": "33", "article_patterns": []}],
        "note": "기대: 33번",
    },
    {
        "id": "S7",
        "query": "제로트러스트의 핵심 원칙이 뭐야?",
        "finance": False,
        "expect": [{"doc_no": "18", "article_patterns": []}],
        "note": "기대: 18번",
    },
    {
        "id": "S8",
        "query": "정보보호 공시는 어떤 회사가 해야 해?",
        "finance": False,
        "expect": [
            {"doc_no": "36", "article_patterns": ["제13조"]},
            {"doc_no": "37", "article_patterns": []},
        ],
        "note": "기대: 36번 제13조 또는 37번 시행령",
    },
]


def top5_lines(searcher, q: dict) -> list[dict]:
    r = score_question(searcher, q, "hybrid")
    by_id = searcher.chunks_by_id()
    expect = q.get("expect") or []
    lines = []
    for h in r["hits_top8"][:5]:
        cid = h["chunk_id"]
        chunk = by_id[cid]
        ok = any(hit_matches(exp, h, chunk) for exp in expect)
        text = (chunk.get("text") or h.get("text") or "").strip()
        lines.append(
            {
                "rank": h["rank"],
                "doc_no": h["doc_no"],
                "title": h.get("title") or chunk.get("title", ""),
                "article_no": h.get("article_no") or chunk.get("article_no", ""),
                "item_code": chunk.get("item_code", ""),
                "page": h.get("page", ""),
                "match_expect": ok,
                "text": text,
            }
        )
    return {
        "top3_ok": r["top3_ok"],
        "rank1_ok": r["rank1_ok"],
        "mrr": r["mrr"],
        "top5": lines,
    }


def run_mode(cls) -> dict:
    t0 = time.time()
    searcher = cls()
    rows = []
    for q in HOLDOUT_S:
        rows.append({"id": q["id"], **top5_lines(searcher, q), "query": q["query"], "note": q["note"]})
    return {
        "class": cls.__name__,
        "sec": round(time.time() - t0, 1),
        "summary": {
            "top1": sum(1 for r in rows if r["rank1_ok"]),
            "top3": sum(1 for r in rows if r["top3_ok"]),
            "n": len(rows),
        },
        "rows": rows,
    }


def md_report(data: dict) -> str:
    hy, rr = data["hybrid"], data["rerank"]
    lines = [
        "# 홀드아웃 S1~S8 (비공개, 1회, bf3ea44 동결 설정)",
        "",
        "세트 **S**: 이 보고 이후 개발용 표기. **튜닝 금지.**",
        "",
        "## 합계",
        "",
        "| 설정 | top1 | top3 | 시간(초) |",
        "|------|------|------|---------|",
        f"| hybrid (제목 RRF ON, 재정렬 OFF) | {hy['summary']['top1']}/{hy['summary']['n']} | {hy['summary']['top3']}/{hy['summary']['n']} | {hy['sec']} |",
        f"| + 재정렬 (RerankSearcher) | {rr['summary']['top1']}/{rr['summary']['n']} | {rr['summary']['top3']}/{rr['summary']['n']} | {rr['sec']} |",
        "",
    ]
    for mode_key, label in (("hybrid", "hybrid"), ("rerank", "rerank")):
        block = data[mode_key]
        lines.append(f"## {label}")
        lines.append("")
        for row in block["rows"]:
            mark = "O" if row["top3_ok"] else "X"
            r1 = "O" if row["rank1_ok"] else "X"
            lines.append(f"### {row['id']} top1={r1} top3={mark} — {row['note']}")
            lines.append("")
            lines.append(f"> {row['query']}")
            lines.append("")
            for hit in row["top5"]:
                m = "O" if hit["match_expect"] else "·"
                item = f" · {hit['item_code']}" if hit.get("item_code") else ""
                lines.append(
                    f"**{hit['rank']}.** [{hit['doc_no']}] {hit['article_no']}{item} · p.{hit['page']} ({m})"
                )
                lines.append("")
                lines.append("```")
                lines.append(hit["text"])
                lines.append("```")
                lines.append("")
    return "\n".join(lines)


def main() -> int:
    out_md = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "reports/holdout_S_Cursor.md"
    out_json = out_md.with_suffix(".json")
    data = {"hybrid": run_mode(HybridSearcher), "rerank": run_mode(RerankSearcher)}
    out_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    out_md.write_text(md_report(data), encoding="utf-8")
    print("wrote", out_md, out_json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())