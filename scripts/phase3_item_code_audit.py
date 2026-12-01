#!/usr/bin/env python3
"""#9 item 코드 원문 vs 청크 대조."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.chunk_common import ITEM_DOCS, load_active_pages, pages_to_marked_text
from src.chunk_item import ITEM_PATTERNS

SKIP_NOTE = "TOC/목차 스텁(인증기준·판단 없음·짧은 블록)"


def source_codes(doc_no: str) -> tuple[set[str], set[str], set[str]]:
    pat = ITEM_PATTERNS[doc_no]
    text, _ = pages_to_marked_text(load_active_pages(doc_no))
    matches = list(pat.finditer(text))
    all_codes: set[str] = set()
    content_codes: set[str] = set()
    skipped: set[str] = set()
    for i, m in enumerate(matches):
        code = m.group(1)
        all_codes.add(code)
        start = m.start(1)
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        block = text[start:end].strip()
        keep = True
        if doc_no == "11" and "인증기준" not in block[:1200]:
            keep = False
        elif doc_no in ("04", "16", "17", "22", "28", "33") and len(block) < 120:
            if "인증기준" not in block and "판단" not in block:
                keep = False
        if keep:
            content_codes.add(code)
        else:
            skipped.add(code)
    return all_codes, content_codes, skipped


def chunk_codes(doc_no: str) -> set[str]:
    import json

    p = ROOT / f"out/chunks/{doc_no}.jsonl"
    codes: set[str] = set()
    for line in p.open(encoding="utf-8"):
        if not line.strip():
            continue
        c = json.loads(line)
        if c.get("chunk_type") == "item" or c["doc_no"] in ITEM_DOCS:
            if c.get("article_no"):
                codes.add(c["article_no"])
    return codes


def main() -> None:
    print("=" * 72)
    print("#9-1) 체크리스트 item 코드: 원문 vs chunks.jsonl")
    print("=" * 72)
    print(
        "doc\tregex_all\tsource_content\tchunk_distinct\tmissing\textra_skipped_only"
    )
    any_miss = False
    for doc_no in sorted(ITEM_DOCS):
        all_c, content_c, skipped = source_codes(doc_no)
        chunk_c = chunk_codes(doc_no)
        missing = sorted(content_c - chunk_c)
        extra = sorted(chunk_c - content_c)
        skipped_only = sorted(skipped - content_c)
        print(
            f"{doc_no}\t{len(all_c)}\t{len(content_c)}\t{len(chunk_c)}\t"
            f"{len(missing)}\t{len(skipped_only)}"
        )
        if missing:
            any_miss = True
            print(f"  missing_codes({doc_no}): {','.join(missing)}")
        if extra:
            print(f"  extra_in_chunks({doc_no}): {','.join(extra[:20])}"
                  + ("..." if len(extra) > 20 else ""))
        if skipped_only:
            print(
                f"  skipped_toc_like({doc_no}) sample: "
                f"{','.join(skipped_only[:15])}"
                + ("..." if len(skipped_only) > 15 else "")
            )
    print(f"\ncontent 기준 누락: {'있음' if any_miss else '없음'}")


if __name__ == "__main__":
    main()