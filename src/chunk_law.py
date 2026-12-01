"""① 법령형 청킹."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from src.chunk_common import (
    ARTICLE_HEAD_RE,
    LAW_DOCS,
    base_chunk_fields,
    approx_tokens,
    count_tokens,
    latest_amended,
    load_active_pages,
    page_at_offset,
    pages_to_marked_text,
    registry_by_no,
    write_doc_chunks,
)
from src.chunk_split import LAW_SPLIT_TOK, split_annex_text, split_with_header
from src.index_text import build_search_text, extract_article_heading
from src.pdf_tables import LAW_MD_DOCS, merge_annex_body

ROOT = Path(__file__).resolve().parents[1]

ARTICLE_START = re.compile(
    r"(?:^|\n)(제\d+조(?:의\d+)?\s*\([^)]+\)|【별표】[^\n]*|[【\[]별표[^\]\】]*[\]】]?|■[^\n]*\[별표[^\]]*\]|별표\s*\d+(?:\s*의\s*\d+)?(?=\s|[\n\(]))"
)
ANNEX_SUB = re.compile(r"(?:^|\n)(\[?별표\s*\d+(?:\s*의\s*\d+)?[^\n\]]*\]?)")
HANG_SPLIT = re.compile(r"(?=(?:①|②|③|④|⑤|⑥|⑦|⑧|⑨|⑩|⑪|⑫|⑬|⑭|⑮))")
TOKEN_SPLIT = LAW_SPLIT_TOK
DOC35_EFF_RE = re.compile(
    r"(?:\[?시행일\s*:\s*2027\s*\.\s*4\s*\.\s*1|2027년\s*4월\s*1일)"
)
DOC35_NOTE = "일부 조항 2027.4.1 시행(조항 미특정)"

DOC_NOTES = {
    "29": "부칙 일부 누락",
    "31": "부칙 일부 누락",
    "39": "타법개정, 보안 조항 실질 변경 없음",
}


def split_long_article(head: str, body: str) -> list[tuple[str, str]]:
    full = f"{head}\n{body}".strip()
    if approx_tokens(full) <= TOKEN_SPLIT:
        return [(head, body)]
    parts = HANG_SPLIT.split(body)
    if len(parts) <= 1:
        return [(head, body)]
    out: list[tuple[str, str]] = []
    buf = ""
    for part in parts:
        if not part.strip():
            continue
        candidate = f"{head}\n{buf}{part}".strip()
        if approx_tokens(candidate) > TOKEN_SPLIT and buf.strip():
            out.append((head, buf.strip()))
            buf = part
        else:
            buf += part
    if buf.strip():
        out.append((head, buf.strip()))
    return out if out else [(head, body)]


def parse_article_no(head: str, hang_prefix: str = "") -> str:
    m = ARTICLE_HEAD_RE.match(head.strip())
    if m:
        base = m.group(1)
        return f"{base}{hang_prefix}" if hang_prefix else base
    m2 = re.match(r"^(\[?별표\s*[\d의\s]+)", head.strip())
    if m2:
        return m2.group(1).replace(" ", "").strip("]")
    return head.strip()[:40]


def annex_segments(head_line: str, body: str) -> list[tuple[str, str]]:
    """한 블록에 별표가 여러 개면 분리."""
    full = f"{head_line}\n{body}".strip()
    subs = list(ANNEX_SUB.finditer(full))
    if len(subs) <= 1:
        return [(head_line, body)]
    out: list[tuple[str, str]] = []
    for i, m in enumerate(subs):
        s = m.start()
        e = subs[i + 1].start() if i + 1 < len(subs) else len(full)
        seg = full[s:e].strip()
        h = seg.split("\n", 1)[0].strip()
        b = seg[len(h) :].strip() if "\n" in seg else ""
        out.append((h, b))
    return out


def page_span(index: list[tuple[int, int, str]], start: int, end: int) -> list[int]:
    pns: set[int] = set()
    for off, pn, _ in index:
        if start <= off < end:
            pns.add(pn)
    if not pns:
        pn, _ = page_at_offset(index, start)
        pns.add(pn)
    return sorted(pns)


def hang_in_chunk(text: str) -> str:
    m = re.search(r"(①|②|③|④|⑤|⑥|⑦|⑧|⑨|⑩)", text[:200])
    return m.group(1) if m else ""


def chunk_law_doc(entry: dict) -> list[dict]:
    doc_no = entry["doc_no"]
    pages = load_active_pages(doc_no)
    if not pages:
        return []
    text, index = pages_to_marked_text(pages)
    matches = list(ARTICLE_START.finditer(text))
    if not matches:
        return []

    chunks: list[dict] = []
    seq = 1
    doc_note = DOC_NOTES.get(doc_no)
    doc_eff = entry.get("effective_date")

    for i, m in enumerate(matches):
        start = m.start(1) if m.start(1) >= 0 else m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        block = text[start:end].strip()
        if not block:
            continue
        head_line = block.split("\n", 1)[0].strip()
        body = block[len(head_line) :].strip() if "\n" in block else ""
        is_annex = (
            "별표" in head_line[:40]
            or head_line.startswith("【")
            or head_line.startswith("■")
        )
        chunk_type = "annex" if is_annex else "article"
        if is_annex:
            text_pieces = []
            for h, b in annex_segments(head_line, body):
                if doc_no in LAW_MD_DOCS:
                    pns = page_span(index, start, end)
                    merged, used_md = merge_annex_body(
                        entry["file_name"], h, b, pns
                    )
                    if used_md:
                        h2 = merged.split("\n", 1)[0]
                        b2 = merged.split("\n", 1)[-1] if "\n" in merged else ""
                        text_pieces.extend(
                            split_annex_text(h2, b2, TOKEN_SPLIT)
                        )
                        continue
                text_pieces.extend(split_annex_text(h, b, TOKEN_SPLIT))
        else:
            splits = split_long_article(head_line, body)
            text_pieces = [
                p
                for head, bdy in splits
                for p in split_with_header(head, bdy, TOKEN_SPLIT)
            ]
        for full_text in text_pieces:
            head = full_text.split("\n", 1)[0]
            bdy = full_text.split("\n", 1)[-1] if "\n" in full_text else ""
            hang = hang_in_chunk(bdy)
            article_no = parse_article_no(head, hang)
            pn, plab = page_at_offset(index, start)
            note = doc_note
            eff = None
            if doc_no == "35":
                if DOC35_EFF_RE.search(full_text):
                    eff = "2027-04-01"
                elif seq == 1:
                    note = (
                        f"{doc_note}; {DOC35_NOTE}" if doc_note else DOC35_NOTE
                    )
            fields = base_chunk_fields(entry, seq)
            heading = extract_article_heading(full_text)
            chunk = {
                **fields,
                "page_number": pn,
                "page_label": plab or None,
                "section_path": "부칙" if "부칙" in head_line[:6] else head_line[:60],
                "article_no": article_no,
                "article_heading": heading or None,
                "chunk_type": chunk_type,
                "text": full_text,
                "tokens": count_tokens(full_text),
                "last_amended": latest_amended(full_text),
                "effective_date": eff,
                "note": note,
            }
            chunk["search_text"] = build_search_text(chunk)
            chunks.append(chunk)
            seq += 1
    return chunks


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--doc", action="append", help="2자리 doc_no")
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()
    reg = registry_by_no()
    targets = sorted(LAW_DOCS)
    if args.doc:
        targets = [d.zfill(2) for d in args.doc]
    if not args.all and not args.doc:
        parser.error("--doc 또는 --all")

    for doc_no in targets:
        entry = reg[doc_no]
        chunks = chunk_law_doc(entry)
        write_doc_chunks(doc_no, chunks)
        print(f"doc {doc_no}: law chunks={len(chunks)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())