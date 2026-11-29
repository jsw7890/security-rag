"""③ 안내서형 청킹 + 20번 전사본."""

from __future__ import annotations

import argparse
import re

from src.chunk_common import (
    ITEM_DOCS,
    LAW_DOCS,
    ROOT,
    base_chunk_fields,
    approx_tokens,
    count_tokens,
    load_active_pages,
    load_registry,
    pages_to_marked_text,
    page_at_offset,
    registry_by_no,
    title_from_entry,
    write_doc_chunks,
)

SECTION_RE = re.compile(
    r"(?:^|\n)((?:제\d+장|제\d+절|\d+\.\s+[가-힣]|본권|별권)[^\n]{0,50})"
)
ARTICLE_REF_RE = re.compile(r"(제\d+조(?:의\d+)?(?:[①-⑮])?)")
MAX_TOK = 1200
MIN_TOK = 800
TRANSCRIBED_20 = (
    ROOT
    / "data/transcribed/20_암호_알고리즘_및_키_길이_이용_안내서_2018_전사본_Claude.md"
)


def guide_volumes(doc_no: str, page_number: int, text: str) -> str:
    if doc_no != "13":
        return ""
    if page_number <= 100 or "본권" in text[:300]:
        return "본권"
    if "별권" in text[:300] or page_number > 250:
        return "별권"
    return "본권"


def chunk_guide_doc(entry: dict) -> list[dict]:
    doc_no = entry["doc_no"]
    pages = load_active_pages(doc_no)
    if not pages:
        return []
    text, index = pages_to_marked_text(pages)
    chunks: list[dict] = []
    seq = 1
    sec_m = list(SECTION_RE.finditer(text))
    spans: list[tuple[int, int, str]] = []
    if sec_m:
        for i, m in enumerate(sec_m):
            s = m.end()
            e = sec_m[i + 1].start() if i + 1 < len(sec_m) else len(text)
            spans.append((s, e, m.group(1).strip()))
    else:
        spans = [(0, len(text), "본문")]

    for s, e, spath in spans:
        segment = text[s:e].strip()
        if not segment:
            continue
        off = s
        while segment:
            piece = segment
            rest = ""
            if approx_tokens(piece) > MAX_TOK:
                cut = int(len(piece) * MAX_TOK / max(approx_tokens(piece), 1))
                cut = max(cut, len(piece) // 2)
                bp = piece.rfind("\n\n", 0, cut)
                if bp < MIN_TOK * 3:
                    bp = cut
                piece, rest = piece[:bp].strip(), piece[bp:].strip()
            pn, plab = page_at_offset(index, off)
            vol = guide_volumes(doc_no, pn, piece)
            path = " > ".join(x for x in [vol, spath] if x)
            art_m = ARTICLE_REF_RE.search(piece)
            article_no = art_m.group(1) if art_m and doc_no == "19" else (art_m.group(1) if art_m else spath[:40])
            fields = base_chunk_fields(entry, seq)
            header = f"[{doc_no}] {title_from_entry(entry)} / {path}"
            full = f"{header}\n\n{piece}"
            chunks.append(
                {
                    **fields,
                    "page_number": pn,
                    "page_label": plab or None,
                    "section_path": path,
                    "article_no": article_no,
                    "chunk_type": "section",
                    "text": full,
                    "tokens": approx_tokens(full),
                }
            )
            seq += 1
            off += len(piece)
            if rest:
                tail = piece[-180:] if len(piece) > 180 else piece
                segment = (tail + "\n\n" + rest).strip()
            else:
                segment = ""
    return chunks


def chunk_doc20() -> list[dict]:
    entry = registry_by_no()["20"]
    md = TRANSCRIBED_20.read_text(encoding="utf-8")
    parts = re.split(r"^##\s*\[p\.(\d+)\]\s*", md, flags=re.MULTILINE)
    chunks: list[dict] = []
    seq = 1
    i = 1
    while i < len(parts):
        pn = int(parts[i])
        body = parts[i + 1] if i + 1 < len(parts) else ""
        i += 2
        if pn in (1, 15, 16):
            continue
        buf = body.strip()
        while buf:
            take = buf
            if approx_tokens(take) > MAX_TOK:
                half = len(take) // 2
                take, buf = take[:half].strip(), take[half - 180 :].strip()
            else:
                buf = ""
            fields = base_chunk_fields(entry, seq)
            full = f"[20] {title_from_entry(entry)}\n\n{take}"
            chunks.append(
                {
                    **fields,
                    "page_number": pn,
                    "page_label": None,
                    "section_path": "전사본",
                    "article_no": "전사본",
                    "chunk_type": "section",
                    "text": full,
                    "tokens": approx_tokens(full),
                    "note": "Claude 이미지 판독 전사본",
                    "source_file": "20_암호_알고리즘_및_키_길이_이용_안내서_2018.pdf",
                }
            )
            seq += 1
    return chunks


def guide_doc_nos() -> list[str]:
    reg = load_registry()
    skip = LAW_DOCS | ITEM_DOCS | {"20"}
    return sorted(r["doc_no"] for r in reg if r["doc_no"] not in skip)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--doc", action="append")
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()
    reg = registry_by_no()
    targets = guide_doc_nos()
    if args.doc:
        targets = [d.zfill(2) for d in args.doc if d.zfill(2) != "20"]
    if not args.all and not args.doc:
        parser.error("--doc 또는 --all")
    for doc_no in targets:
        if doc_no == "20":
            continue
        chunks = chunk_guide_doc(reg[doc_no])
        write_doc_chunks(doc_no, chunks)
        print(f"doc {doc_no}: guide chunks={len(chunks)}")
    if args.all or (args.doc and "20" in [d.zfill(2) for d in args.doc]):
        c20 = chunk_doc20()
        write_doc_chunks("20", c20)
        print(f"doc 20: transcribed chunks={len(c20)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())