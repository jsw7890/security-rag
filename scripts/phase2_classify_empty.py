#!/usr/bin/env python3
"""33번 외 char<threshold 쪽 분류 보고 (BLANK/DIVIDER/CONTENT_IMAGE)."""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import pymupdf
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.extract import (  # noqa: E402
    clean_doc11_text,
    clean_law_lines,
    empty_threshold,
    load_config,
    load_registry,
    ocr_page,
)
from src.page_classify import (  # noqa: E402
    BLANK_MAX_NONWHITE,
    CONTENT_MIN_IMAGES,
    CONTENT_MIN_NONWHITE,
    classify_page,
)

THRESHOLD = 20


def page_text(entry: dict, page: pymupdf.Page, doc_no: str, doc_type: str) -> str:
    text = page.get_text()
    if doc_type == "①":
        text = clean_law_lines(text)
    if doc_no == "11":
        text = clean_doc11_text(text)
    return text


def main() -> None:
    cfg = load_config()
    threshold = empty_threshold(cfg)
    rows = [r for r in load_registry(ROOT / cfg["paths"]["registry"]) if r["doc_no"] != "20"]
    pdf_dir = ROOT / cfg["paths"]["pdf_dir"]

    by_doc_class: dict[str, dict[str, list[int]]] = defaultdict(
        lambda: defaultdict(list)
    )
    content_all: list[tuple[str, int]] = []
    forced: list[tuple[str, int, str, str]] = []

    print("=" * 72)
    print("분류 임계값")
    print("=" * 72)
    print(f"empty char threshold: {threshold}")
    print(f"BLANK: non_white_ratio < {BLANK_MAX_NONWHITE}, images=0, drawings<8")
    print(f"CONTENT_IMAGE: images>={CONTENT_MIN_IMAGES} or non_white>={CONTENT_MIN_NONWHITE} + OCR probe")
    print(f"preview_dpi: 96, OCR probe psm 6 kor+eng")
    print()

    for entry in sorted(rows, key=lambda x: x["doc_no"]):
        doc_no = entry["doc_no"]
        if doc_no == "33":
            continue
        pdf = pymupdf.open(pdf_dir / entry["file_name"])
        for i in range(pdf.page_count):
            pn = i + 1
            page = pdf.load_page(i)
            text = page_text(entry, page, doc_no, entry["type"])
            cc = len(text.strip())
            if cc >= threshold:
                continue
            cls = classify_page(page, cc, text)
            by_doc_class[doc_no][cls].append(pn)
            if cls == "CONTENT_IMAGE":
                content_all.append((doc_no, pn))
            if doc_no == "09" and 22 <= pn <= 28:
                snip = ""
                if cls == "CONTENT_IMAGE":
                    snip = ocr_page(page, cfg)[:100].replace("\n", " ")
                forced.append((doc_no, pn, cls, snip))
            if doc_no == "13":
                snip = ""
                if cls == "CONTENT_IMAGE":
                    snip = ocr_page(page, cfg)[:100].replace("\n", " ")
                forced.append((doc_no, pn, cls, snip))
        pdf.close()

    print("=" * 72)
    print("문서별·분류별 개수")
    print("=" * 72)
    print("doc_no\tBLANK\tDIVIDER\tCONTENT_IMAGE\ttotal_lt20")
    totals = {"BLANK": 0, "DIVIDER": 0, "CONTENT_IMAGE": 0}
    for doc_no in sorted(by_doc_class.keys()):
        d = by_doc_class[doc_no]
        b, div, ci = len(d["BLANK"]), len(d["DIVIDER"]), len(d["CONTENT_IMAGE"])
        t = b + div + ci
        print(f"{doc_no}\t{b}\t{div}\t{ci}\t{t}")
        totals["BLANK"] += b
        totals["DIVIDER"] += div
        totals["CONTENT_IMAGE"] += ci
    print(f"TOTAL\t{totals['BLANK']}\t{totals['DIVIDER']}\t{totals['CONTENT_IMAGE']}\t{sum(totals.values())}")

    print("\n" + "=" * 72)
    print("CONTENT_IMAGE 쪽 번호 전체")
    print("=" * 72)
    for doc_no, pn in sorted(content_all):
        print(f"{doc_no}:{pn}")
    if not content_all:
        print("(없음)")

    print("\n" + "=" * 72)
    print("09번 p22-28 · 13번 전체 (lt20) 분류")
    print("=" * 72)
    print("doc\tpage\tclass\tocr100")
    for doc_no, pn, cls, snip in sorted(forced):
        print(f"{doc_no}\t{pn}\t{cls}\t«{snip}»")

    print("\n" + "=" * 72)
    print("CONTENT_IMAGE 의심 쪽 OCR 앞 100자 (문서당 최대 3쪽)")
    print("=" * 72)
    per_doc: dict[str, int] = defaultdict(int)
    for doc_no, pn in sorted(content_all):
        if per_doc[doc_no] >= 3:
            continue
        pdf = pymupdf.open(pdf_dir / next(r for r in rows if r["doc_no"] == doc_no)["file_name"])
        page = pdf.load_page(pn - 1)
        snip = ocr_page(page, cfg)[:100].replace("\n", " ")
        pdf.close()
        print(f"{doc_no} p{pn}: «{snip}»")
        per_doc[doc_no] += 1

    out = ROOT / "out/pages/_empty_classify.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    serial = {
        doc: {k: v for k, v in classes.items()}
        for doc, classes in by_doc_class.items()
    }
    out.write_text(json.dumps(serial, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n(saved {out})")


if __name__ == "__main__":
    main()