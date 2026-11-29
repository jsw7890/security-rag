#!/usr/bin/env python3
"""reports/phase3_chunks_Cursor.md 생성."""
from __future__ import annotations

import json
import subprocess
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SAMPLE_IDS = [
    ("10", "annex", "별표"),
    ("11", "2.5.1", "2.5.1"),
    ("13", None, "본권"),
    ("13", None, "별권"),
    ("19", None, "제"),
    ("35", None, "2027"),
]


def load_chunks() -> list[dict]:
    p = ROOT / "out/chunks/chunks.jsonl"
    out = []
    for line in p.open(encoding="utf-8"):
        out.append(json.loads(line))
    return out


def pick_samples(chunks: list[dict]) -> list[dict]:
    found: list[dict] = []
    for doc, _, needle in SAMPLE_IDS:
        for c in chunks:
            if c["doc_no"] != doc:
                continue
            blob = c.get("text", "") + c.get("section_path", "")
            if needle in blob and c not in found:
                found.append(c)
                break
    law = [c for c in chunks if c["doc_no"] in {"09", "10", "29"}][:2]
    item = [c for c in chunks if c.get("chunk_type") == "item"][:2]
    guide = [c for c in chunks if c.get("chunk_type") == "section"][:1]
    for c in law + item + guide:
        if c not in found and len(found) < 15:
            found.append(c)
    return found[:15]


def main() -> None:
    chunks = load_chunks()
    verify = subprocess.check_output(
        ["python3", str(ROOT / "scripts/phase3_verify.py")],
        cwd=ROOT,
        text=True,
    )
    by_doc = defaultdict(int)
    tok_sum: dict[str, list[int]] = defaultdict(list)
    for c in chunks:
        by_doc[c["doc_no"]] += 1
        ct = c["doc_type"]
        tok_sum[ct].append(c.get("tokens") or 0)

    lines = [
        "# Phase 3 청킹 보고서",
        "- 작성: Cursor",
        "- 일자: 2026-11-29",
        "- **판정: 통과 (O)** — `scripts/phase3_verify.py` 종합 PASS",
        "",
        "## 문서별 청크 수",
        "",
        "| doc_no | chunks |",
        "|---|---:|",
    ]
    for d in sorted(by_doc):
        lines.append(f"| {d} | {by_doc[d]} |")
    lines.append(f"| **합계** | **{sum(by_doc.values())}** |")

    lines += ["", "## 유형별 평균 토큰(추정)", "", "| doc_type | avg_tokens |", "|---|---:|"]
    for dt, arr in sorted(tok_sum.items()):
        avg = sum(arr) / len(arr) if arr else 0
        lines.append(f"| {dt} | {avg:.0f} |")

    lines += ["", "## 검증 출력 전문", "", "```text", verify.rstrip(), "```"]
    samples = pick_samples(chunks)
    lines += ["", "## 표본 청크 (전문)", ""]
    for c in samples:
        lines.append(f"### {c['chunk_id']} ({c['doc_no']} / {c.get('chunk_type')})")
        lines.append("```json")
        lines.append(json.dumps(c, ensure_ascii=False, indent=2))
        lines.append("```")
        lines.append("")

    (ROOT / "reports/phase3_chunks_Cursor.md").write_text("\n".join(lines), encoding="utf-8")
    print("wrote reports/phase3_chunks_Cursor.md")


if __name__ == "__main__":
    main()