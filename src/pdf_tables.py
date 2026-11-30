"""PyMuPDF find_tables → 마크다운 표."""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import pymupdf
import yaml

from src.chunk_common import ROOT

LAW_MD_DOCS = frozenset({"10", "30", "35", "37", "39", "40", "41", "42"})


def _load_cfg() -> dict[str, Any]:
    with open(ROOT / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


@lru_cache(maxsize=32)
def _open_pdf(file_name: str) -> pymupdf.Document:
    cfg = _load_cfg()
    path = ROOT / cfg["paths"]["pdf_dir"] / file_name
    return pymupdf.open(path)


def table_to_markdown(table) -> str:
    try:
        rows = table.extract()
    except Exception:
        return ""
    if not rows:
        return ""
    ncol = max(len(r) for r in rows)
    lines: list[str] = []
    for i, row in enumerate(rows):
        cells = [(c or "").strip().replace("\n", " ") for c in row]
        cells += [""] * (ncol - len(cells))
        lines.append("| " + " | ".join(cells) + " |")
        if i == 0:
            lines.append("|" + "|".join(["---"] * ncol) + "|")
    return "\n".join(lines)


def page_tables_markdown(doc: pymupdf.Document, page_index: int) -> list[str]:
    page = doc.load_page(page_index)
    try:
        finder = page.find_tables()
    except Exception:
        return []
    out: list[str] = []
    for tab in finder.tables:
        md = table_to_markdown(tab)
        if md and len(md) > 20:
            out.append(md)
    return out


def annex_pages_markdown(file_name: str, page_numbers: list[int]) -> str:
    doc = _open_pdf(file_name)
    parts: list[str] = []
    for pn in sorted(set(page_numbers)):
        if pn < 1 or pn > doc.page_count:
            continue
        for md in page_tables_markdown(doc, pn - 1):
            parts.append(md)
    return "\n\n".join(parts)


def merge_annex_body(
    file_name: str,
    head_line: str,
    plain_body: str,
    page_numbers: list[int],
) -> tuple[str, bool]:
    md = annex_pages_markdown(file_name, page_numbers)
    if md:
        return f"{head_line}\n\n{md}", True
    return f"{head_line}\n\n{plain_body}".strip(), False


def count_md_annex_chunks(chunks: list[dict]) -> dict[str, int]:
    """doc_no -> 청크 수 with markdown table."""
    from collections import defaultdict

    counts: dict[str, int] = defaultdict(int)
    for c in chunks:
        if c.get("doc_no") not in LAW_MD_DOCS:
            continue
        if c.get("chunk_type") != "annex" and "별표" not in (c.get("text") or "")[:200]:
            continue
        t = c.get("text") or ""
        if "|" in t and "---" in t:
            counts[c["doc_no"]] += 1
    return dict(counts)