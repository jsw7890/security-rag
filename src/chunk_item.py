"""② 체크리스트형 청킹."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from src.chunk_common import (
    ITEM_DOCS,
    base_chunk_fields,
    count_tokens,
    load_active_pages,
    page_at_offset,
    pages_to_marked_text,
    registry_by_no,
    write_doc_chunks,
)
from src.chunk_split import ITEM_SPLIT_TOK, split_with_header

ITEM_PATTERNS: dict[str, re.Pattern[str]] = {
    "11": re.compile(r"(?:^|\n)(\d+\.\d+\.\d+)\s+([^\n]{3,80})"),
    "04": re.compile(r"(?:^|\n)(\d+\.\d+(?:\.\d+)?)\s+([^\n]{3,80})"),
    "16": re.compile(r"(?:^|\n)([AP]-\d{1,3})\s+([^\n]{3,80})"),
    "17": re.compile(
        r"(?:^|\n)((?:U|W|C|N|D|S|PC|HV|CA)-\d{1,3})\s+([^\n]{3,80})"
    ),
    "22": re.compile(r"(?m)^(\d{1,2}\.\d{1,2}\.\d{1,2})(?:\s+([^\n]{2,80}))?"),
    "28": re.compile(r"(?m)^(\d{1,2}\.\d{1,2})(?:\s+([^\n]{2,80}))?"),
    "33": re.compile(r"(?:^|\n)(\d+(?:\.\d+)+|CWE-\d+)\s+([^\n]{3,120})"),
}

RELATED_LAW_RE = re.compile(
    r"관련\s*법규[:\s]*([^\n]+(?:\n[^\n]+){0,5})", re.IGNORECASE
)


def extract_related_law(block: str) -> list[str]:
    out: list[str] = []
    for m in RELATED_LAW_RE.finditer(block):
        chunk = m.group(1)
        for piece in re.split(r"[,·]", chunk):
            p = piece.strip()
            if len(p) > 6 and ("법" in p or "조" in p or "령" in p):
                out.append(p)
    return out[:8]


def chunk_item_doc(entry: dict) -> list[dict]:
    doc_no = entry["doc_no"]
    pat = ITEM_PATTERNS.get(doc_no)
    if not pat:
        return []
    pages = load_active_pages(doc_no)
    text, index = pages_to_marked_text(pages)
    matches = list(pat.finditer(text))
    if not matches:
        return []
    chunks: list[dict] = []
    seq = 1
    title = entry["file_name"]
    for i, m in enumerate(matches):
        code = m.group(1)
        item_title = (m.group(2) or "").strip() or code
        start = m.start(1)
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        block = text[start:end].strip()
        if doc_no == "11" and "인증기준" not in block[:1200]:
            continue
        if doc_no in ("04", "16", "17", "22", "28", "33") and len(block) < 120:
            if "인증기준" not in block and "판단" not in block:
                continue
        parent = ""
        if doc_no == "11":
            zone = text[max(0, start - 400) : start]
            sec = re.search(r"(\d\.\d)\.\s*([^\n]{2,40})", zone)
            if sec and sec.group(1) in code:
                parent = f" / {sec.group(1)} {sec.group(2).strip()}"
        header = f"[{doc_no}] {code} {item_title}{parent}"
        pn, plab = page_at_offset(index, start)
        note = None
        if doc_no == "33" and any(p.get("ocr") for p in pages if p["page_number"] == pn):
            note = "일부 쪽 OCR 추출"
        related = extract_related_law(block) or None
        for full_text in split_with_header(header, block, ITEM_SPLIT_TOK):
            fields = base_chunk_fields(entry, seq)
            chunks.append(
                {
                    **fields,
                    "page_number": pn,
                    "page_label": plab or None,
                    "section_path": item_title[:80],
                    "article_no": code,
                    "chunk_type": "item",
                    "related_law": related,
                    "text": full_text,
                    "tokens": count_tokens(full_text),
                    "note": note,
                }
            )
            seq += 1
    return chunks


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--doc", action="append")
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()
    reg = registry_by_no()
    targets = sorted(ITEM_DOCS)
    if args.doc:
        targets = [d.zfill(2) for d in args.doc]
    if not args.all and not args.doc:
        parser.error("--doc 또는 --all")
    for doc_no in targets:
        chunks = chunk_item_doc(reg[doc_no])
        if not chunks and doc_no == "28":
            from src.chunk_guide import chunk_guide_doc

            chunks = chunk_guide_doc(reg[doc_no])
            for c in chunks:
                c["chunk_type"] = "item"
                c["article_no"] = c.get("section_path", "28")[:40]
        write_doc_chunks(doc_no, chunks)
        print(f"doc {doc_no}: item chunks={len(chunks)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())