"""Phase 3 공통: 페이지 로드·토큰·스키마·병합·인용 규칙."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Iterator

import yaml

ROOT = Path(__file__).resolve().parents[1]

# 가이드 v2 §4.1 필수 + Chroma 보조
REQUIRED_FIELDS = (
    "chunk_id",
    "doc_no",
    "title",
    "domain",
    "doc_type",
    "source_priority",
    "target_stage",
    "source_file",
    "page_number",
    "section_path",
    "chunk_type",
    "text",
)
REQUIRED_LAW_ITEM = REQUIRED_FIELDS + ("article_no",)

# 인용: page_label 있으면 인쇄 쪽, 없으면 'PDF p.N' (Phase 3 규칙)
CITATION_RULE = (
    "인용 쪽 표기: page_label이 비어 있지 않으면 label 값, "
    "없으면 'PDF p.{page_number}' 형식(추정 금지). "
    "page_number(PDF 물리 쪽)는 항상 채운다."
)

CAT_TO_DOCTYPE = {
    "보고서": "보고서",
    "가이드": "가이드",
    "규정": "규정",
    "법령": "법령",
    "금융": "규정",
    "인증": "인증기준",
    "암호": "안내서",
    "점검": "점검가이드",
}

LAW_DOCS = {
    "09",
    "10",
    "29",
    "30",
    "31",
    "35",
    "36",
    "37",
    "38",
    "39",
    "40",
    "41",
    "42",
}
ITEM_DOCS = {"04", "11", "16", "17", "22", "28", "33"}

ANNEX_DOC_EXPECTED: dict[str, int] = {
    "10": 1,
    "30": 6,
    "35": 18,
    "37": 2,
    "39": 5,
    "40": 6,
    "41": 7,
    "42": 1,
}

ANNEX_LABEL_RE = re.compile(r"별표\s*(\d+(?:\s*의\s*\d+)?)")
ANNEX_BARE_RE = re.compile(r"[【\[]별표[\]】]")


def normalize_annex_label(raw: str) -> str:
    return re.sub(r"\s+", "", raw)


def distinct_annex_labels(chunks: list[dict], doc_no: str) -> set[str]:
    keys: set[str] = set()
    for c in chunks:
        if c["doc_no"] != doc_no:
            continue
        t = c.get("text") or ""
        if "별표" not in t and "【별표" not in t:
            continue
        for m in ANNEX_LABEL_RE.finditer(t):
            keys.add(normalize_annex_label(m.group(1)))
        if ANNEX_BARE_RE.search(t):
            keys.add("별표")
    return keys

AMEND_RE = re.compile(r"<개정\s+(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})\.")
ARTICLE_HEAD_RE = re.compile(r"^(제\d+조(?:의\d+)?)\s*\(([^)]+)\)")
ANNEX_HEAD_RE = re.compile(r"^(\[?별표\s*[\d의\s]+)\]?", re.MULTILINE)

_tokenizer = None


def load_config() -> dict[str, Any]:
    with open(ROOT / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_registry() -> list[dict]:
    cfg = load_config()
    path = ROOT / cfg["paths"]["registry"]
    return json.loads(path.read_text(encoding="utf-8"))


def registry_by_no() -> dict[str, dict]:
    return {r["doc_no"]: r for r in load_registry()}


def title_from_entry(entry: dict) -> str:
    stem = entry["file_name"].replace(".pdf", "")
    parts = stem.split("_", 2)
    if len(parts) >= 3:
        return parts[2].replace("_", " ")
    return stem


def doc_type_from_file(file_name: str) -> str:
    cat = file_name.split("_")[1] if "_" in file_name else ""
    return CAT_TO_DOCTYPE.get(cat, "안내서")


def publisher_for(entry: dict) -> str | None:
    d = entry.get("domain") or []
    if "금융" in d:
        return "금융감독원"
    if entry["doc_no"] in {"29", "30", "31"}:
        return "개인정보보호위원회"
    if entry["type"] == "①" and "법령" in d:
        return "법제처"
    return None


def iter_page_records(doc_no: str) -> Iterator[dict]:
    cfg = load_config()
    path = ROOT / cfg["paths"]["pages_dir"] / f"{doc_no}.jsonl"
    if not path.exists():
        return
    dec = json.JSONDecoder()
    buf = ""
    with path.open(encoding="utf-8") as f:
        while True:
            chunk = f.read(65536)
            if not chunk and not buf:
                break
            buf += chunk
            while buf:
                buf = buf.lstrip()
                if not buf:
                    break
                try:
                    obj, idx = dec.raw_decode(buf)
                except json.JSONDecodeError:
                    if not chunk:
                        raise
                    break
                yield obj
                buf = buf[idx:]
            if not chunk:
                break


def load_active_pages(doc_no: str) -> list[dict]:
    return [r for r in iter_page_records(doc_no) if not r.get("skip")]


def pages_to_marked_text(pages: list[dict]) -> tuple[str, list[tuple[int, int, str]]]:
    """텍스트 + (offset, page_number, page_label) 인덱스."""
    parts: list[str] = []
    index: list[tuple[int, int, str]] = []
    pos = 0
    for p in pages:
        index.append((pos, p["page_number"], str(p.get("page_label") or "")))
        block = p.get("text") or ""
        parts.append(block)
        pos += len(block) + 2
        parts.append("\n\n")
    return "".join(parts), index


def page_at_offset(index: list[tuple[int, int, str]], offset: int) -> tuple[int, str]:
    pn, lab = 1, ""
    for off, pnum, plab in index:
        if off <= offset:
            pn, lab = pnum, plab
        else:
            break
    return pn, lab


def approx_tokens(text: str) -> int:
    """분할용 빠른 추정(bge-m3는 최종 필드에만 정확 계산)."""
    return max(1, len(text.encode("utf-8")) // 3)


def count_tokens(text: str) -> int:
    global _tokenizer
    if _tokenizer is None:
        from transformers import AutoTokenizer

        _tokenizer = AutoTokenizer.from_pretrained("BAAI/bge-m3")
    total = 0
    step = 8000
    for i in range(0, len(text), step):
        total += len(
            _tokenizer.encode(text[i : i + step], add_special_tokens=False)
        )
    return total


def format_citation_page(page_number: int, page_label: str | None) -> str:
    pl = (page_label or "").strip()
    if pl:
        return pl
    return f"PDF p.{page_number}"


def chrome_meta(domain: list[str]) -> dict[str, Any]:
    return {
        "is_finance": "금융" in domain,
        "domain_str": ",".join(domain),
    }


def base_chunk_fields(entry: dict, seq: int) -> dict[str, Any]:
    domain = list(entry["domain"])
    return {
        "chunk_id": f"{entry['doc_no']}-{seq:04d}",
        "doc_no": entry["doc_no"],
        "title": title_from_entry(entry),
        "domain": domain,
        "doc_type": doc_type_from_file(entry["file_name"]),
        "source_priority": entry["source_priority"],
        "target_stage": list(entry["stage"]),
        "source_file": entry["file_name"],
        "publisher": publisher_for(entry),
        **chrome_meta(domain),
    }


def write_doc_chunks(doc_no: str, chunks: list[dict]) -> Path:
    cfg = load_config()
    out_dir = ROOT / cfg["paths"]["chunks"]
    if isinstance(out_dir, str):
        out_dir = ROOT / "out/chunks"
    out_dir = Path(out_dir)
    if out_dir.name == "chunks.jsonl":
        out_dir = out_dir.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{doc_no}.jsonl"
    with path.open("w", encoding="utf-8") as f:
        for ch in chunks:
            f.write(json.dumps(ch, ensure_ascii=False) + "\n")
    return path


def merge_all_chunks() -> Path:
    cfg = load_config()
    chunk_dir = ROOT / "out/chunks"
    chunk_dir.mkdir(parents=True, exist_ok=True)
    out_path = chunk_dir / "chunks.jsonl"
    parts = sorted(chunk_dir.glob("[0-9][0-9].jsonl"))
    with out_path.open("w", encoding="utf-8") as out:
        for p in parts:
            out.write(p.read_text(encoding="utf-8"))
    return out_path


def latest_amended(text: str) -> str | None:
    dates = []
    for m in AMEND_RE.finditer(text):
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        dates.append(f"{y:04d}-{mo:02d}-{d:02d}")
    return max(dates) if dates else None