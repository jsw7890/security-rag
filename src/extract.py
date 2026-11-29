"""Phase 2 — 쪽별 PDF 텍스트 추출·정리·OCR(33+CONTENT_IMAGE)."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pymupdf
import yaml

from src.page_classify import PageClass, classify_page

ROOT = Path(__file__).resolve().parents[1]

VERT_TAB_TAIL = set("관리체계수립및운영보호대책요구사항개인정보처리단별")

LAW_FOOTER_RE = re.compile(r"법제처\s+(\d+)")
LAW_HEADER_LINES = (
    re.compile(r"^\s*법제처\s+\d+\s+국가법령정보센터\s*$"),
    re.compile(r"^\s*국가법령정보센터\s*$"),
)


@dataclass
class DocStats:
    doc_no: str
    file_name: str
    pages: int = 0
    total_chars: int = 0
    empty_pages: int = 0
    ocr_pages: int = 0
    ocr_non33_pages: list[int] = field(default_factory=list)
    skip_ranges: list[str] = field(default_factory=list)
    content_image_pages: list[int] = field(default_factory=list)


def load_config() -> dict[str, Any]:
    with open(ROOT / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_registry(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def empty_threshold(cfg: dict) -> int:
    return int(cfg["chunk"]["empty_page_max_chars"])


def read_pdf_page_label(page: pymupdf.Page, page_number: int) -> str:
    try:
        lab = page.get_label()
        if lab and str(lab).strip() and str(lab) != str(page_number):
            return str(lab).strip()
    except Exception:
        pass
    return ""


def _parse_bottom_line(line: str, doc_type: str) -> int | None:
    if doc_type == "①":
        m = LAW_FOOTER_RE.search(line)
        if m:
            return int(m.group(1))
    if re.fullmatch(r"\d{1,4}", line):
        return int(line)
    return None


def read_bottom_printed_number(page: pymupdf.Page, doc_type: str) -> int | None:
    """본문 하단 인쇄 쪽번호 후보만 읽는다. 실패 시 None."""
    rect = page.rect
    band = pymupdf.Rect(rect.x0, rect.y1 * 0.86, rect.x1, rect.y1)
    text = page.get_textbox(band) or ""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    for line in reversed(lines[-8:]):
        v = _parse_bottom_line(line, doc_type)
        if v is not None:
            return v
    full = page.get_text()
    lines = [ln.strip() for ln in full.splitlines() if ln.strip()]
    for line in reversed(lines[-15:]):
        v = _parse_bottom_line(line, doc_type)
        if v is not None:
            return v
    return None


def apply_consistent_page_labels(records: list[dict], doc_type: str) -> None:
    """오프셋이 연속 구간에서 일정할 때만 빈 page_label을 채운다."""
    candidates: list[tuple[int, int]] = []
    for rec in records:
        pn = rec["page_number"]
        if rec.get("page_label"):
            continue
        bot = rec.get("_bottom_label")
        if bot is not None:
            candidates.append((pn, bot))

    if not candidates:
        return

    i = 0
    while i < len(candidates):
        pn0, lab0 = candidates[i]
        offset = pn0 - lab0
        j = i + 1
        while j < len(candidates):
            pn, lab = candidates[j]
            if pn != candidates[j - 1][0] + 1 or pn - lab != offset:
                break
            j += 1
        run_len = j - i
        if run_len >= 3:
            for k in range(i, j):
                pn, lab = candidates[k]
                for rec in records:
                    if rec["page_number"] == pn and not rec.get("page_label"):
                        rec["page_label"] = str(lab)
        i = j

    # PDF get_label()·하단 숫자로 이미 채운 쪽도 오프셋에 참여
    known: list[tuple[int, int]] = []
    for rec in records:
        pl = str(rec.get("page_label") or "").strip()
        if pl.isdigit():
            known.append((rec["page_number"], int(pl)))
    known.sort()
    i = 0
    while i < len(known):
        pn0, lab0 = known[i]
        offset = pn0 - lab0
        j = i + 1
        while j < len(known):
            pn, lab = known[j]
            if pn != known[j - 1][0] + 1 or pn - lab != offset:
                break
            j += 1
        if j - i >= 3:
            for pn in range(known[i][0], known[j - 1][0] + 1):
                for rec in records:
                    if rec["page_number"] == pn and not rec.get("page_label"):
                        rec["page_label"] = str(pn - offset)
        i = j


def clean_law_lines(text: str) -> str:
    out: list[str] = []
    for line in text.splitlines():
        if any(p.match(line) for p in LAW_HEADER_LINES):
            continue
        if re.match(r"^\s*법제처\s+\d+\s+국가법령정보센터\s*$", line):
            continue
        out.append(line)
    return "\n".join(out)


def clean_doc11_line(line: str) -> str:
    line = line.rstrip()
    if len(line) >= 2 and line[-1] in VERT_TAB_TAIL and line[-2] in " \t,.·)）」】":
        line = line[:-1]
    return line


def clean_doc11_text(text: str) -> str:
    out: list[str] = []
    for line in text.splitlines():
        line = clean_doc11_line(line)
        stripped = line.strip()
        if len(stripped) == 1 and stripped in VERT_TAB_TAIL:
            continue
        out.append(line)
    return "\n".join(out)


def structural_skip(
    page_number: int, page_count: int, char_count: int, text: str
) -> tuple[bool, str | None]:
    t = text.strip()
    if char_count < 12 and page_number <= 3:
        return True, "cover"
    if char_count < 12 and page_number >= page_count - 2:
        return True, "cover"
    if char_count < 40 and page_number <= 5 and "목차" in t[:80]:
        return True, "toc"
    return False, None


def ocr_page(page: pymupdf.Page, cfg: dict) -> str:
    dpi = int(cfg["ocr"]["dpi"])
    lang = cfg["ocr"]["lang"]
    psm = str(cfg["ocr"]["psm"])
    zoom = dpi / 72.0
    mat = pymupdf.Matrix(zoom, zoom)
    pix = page.get_pixmap(matrix=mat, alpha=False)
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        png_path = Path(tmp.name)
    try:
        pix.save(png_path)
        proc = subprocess.run(
            [
                "tesseract",
                str(png_path),
                "stdout",
                "-l",
                lang,
                "--psm",
                psm,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            return ""
        return proc.stdout.strip()
    finally:
        png_path.unlink(missing_ok=True)


def merge_ranges(pages: list[int]) -> list[str]:
    if not pages:
        return []
    pages = sorted(pages)
    ranges: list[str] = []
    start = prev = pages[0]
    for p in pages[1:]:
        if p == prev + 1:
            prev = p
            continue
        ranges.append(f"{start}" if start == prev else f"{start}-{prev}")
        start = prev = p
    ranges.append(f"{start}" if start == prev else f"{start}-{prev}")
    return ranges


def process_document(
    entry: dict,
    cfg: dict,
    pages_dir: Path,
    *,
    collect_samples: dict | None = None,
) -> DocStats:
    doc_no = entry["doc_no"]
    pdf_path = ROOT / cfg["paths"]["pdf_dir"] / entry["file_name"]
    doc_type = entry["type"]
    threshold = empty_threshold(cfg)
    stats = DocStats(doc_no=doc_no, file_name=entry["file_name"])

    doc = pymupdf.open(pdf_path)
    stats.pages = doc.page_count
    out_path = pages_dir / f"{doc_no}.jsonl"
    skip_pages: list[int] = []
    records: list[dict] = []

    for i in range(doc.page_count):
        page = doc.load_page(i)
        page_number = i + 1
        raw_text = page.get_text()
        text = raw_text
        ocr_used = False
        page_class: PageClass | None = None
        skip_reason: str | None = None

        if doc_type == "①":
            text = clean_law_lines(text)
        if doc_no == "11":
            if collect_samples is not None and page_number == 91:
                collect_samples["before"] = text[:2500]
            text = clean_doc11_text(text)
            if collect_samples is not None and page_number == 91:
                collect_samples["after"] = text[:2500]

        char_count = len(text.strip())
        is_empty = char_count < threshold

        if is_empty:
            page_class = classify_page(page, char_count, text)
            if page_class == "CONTENT_IMAGE":
                ocr_text = ocr_page(page, cfg)
                if ocr_text:
                    text = ocr_text
                    char_count = len(text.strip())
                    ocr_used = True
                    is_empty = char_count < threshold
                    if doc_no != "33":
                        stats.ocr_non33_pages.append(page_number)
                stats.content_image_pages.append(page_number)
            elif page_class == "BLANK":
                skip_reason = "blank"
            elif page_class == "DIVIDER":
                skip_reason = "divider"

        if doc_no == "33" and is_empty and not ocr_used:
            ocr_text = ocr_page(page, cfg)
            if ocr_text:
                text = ocr_text
                char_count = len(text.strip())
                ocr_used = True
                is_empty = char_count < threshold

        page_label = read_pdf_page_label(page, page_number)
        bottom_label = read_bottom_printed_number(page, doc_type)
        struct_skip, struct_reason = structural_skip(
            page_number, doc.page_count, char_count, text
        )
        skip = False
        if struct_skip:
            skip = True
            skip_reason = struct_reason or skip_reason
        elif skip_reason in ("blank", "divider"):
            skip = True

        if skip:
            skip_pages.append(page_number)

        records.append(
            {
                "page_number": page_number,
                "page_label": page_label,
                "_bottom_label": bottom_label,
                "text": text,
                "char_count": char_count,
                "ocr": ocr_used,
                "skip": skip,
                "skip_reason": skip_reason if skip else None,
                "page_class": page_class,
            }
        )

    apply_consistent_page_labels(records, doc_type)

    with open(out_path, "w", encoding="utf-8") as fout:
        for rec in records:
            rec.pop("_bottom_label", None)
            fout.write(json.dumps(rec, ensure_ascii=False) + "\n")
            stats.total_chars += rec["char_count"]
            if rec["char_count"] < threshold:
                stats.empty_pages += 1
            if rec["ocr"]:
                stats.ocr_pages += 1

    doc.close()
    stats.skip_ranges = merge_ranges(skip_pages)
    return stats


def main() -> int:
    parser = argparse.ArgumentParser(description="PDF 쪽별 추출")
    parser.add_argument("--doc", help="문서 번호 2자리 (예: 33)")
    parser.add_argument("--all", action="store_true", help="20번 제외 39종 전량")
    args = parser.parse_args()
    if not args.doc and not args.all:
        parser.error("--doc 또는 --all 필요")

    cfg = load_config()
    registry_path = ROOT / cfg["paths"]["registry"]
    pages_dir = ROOT / cfg["paths"]["pages_dir"]
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows = load_registry(registry_path)
    targets = rows
    if args.doc:
        targets = [r for r in rows if r["doc_no"] == args.doc.zfill(2)]
        if not targets:
            print(f"없는 doc_no: {args.doc}", file=sys.stderr)
            return 1
    if args.all:
        targets = [r for r in rows if r["doc_no"] != "20"]

    all_stats: list[DocStats] = []
    samples_11: dict = {}
    abort_reasons: list[str] = []
    ocr_non33_total: list[dict] = []

    for entry in targets:
        if entry.get("index_source"):
            continue
        st = process_document(
            entry,
            cfg,
            pages_dir,
            collect_samples=samples_11 if entry["doc_no"] == "11" else None,
        )
        all_stats.append(st)
        if st.ocr_non33_pages:
            ocr_non33_total.append(
                {"doc_no": st.doc_no, "pages": st.ocr_non33_pages}
            )
        if entry["doc_no"] != "33" and st.empty_pages > 5:
            abort_reasons.append(
                f"doc {entry['doc_no']}: 빈 쪽 {st.empty_pages} (>5, skip 무관)"
            )

    summary_path = pages_dir / "_extract_summary.json"
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "stats": [s.__dict__ for s in all_stats],
                "samples_11_p91": samples_11,
                "abort_reasons": abort_reasons,
                "plan_deviation_ocr_non33": ocr_non33_total,
            },
            f,
            ensure_ascii=False,
            indent=2,
        )

    for s in all_stats:
        print(
            f"doc {s.doc_no}: pages={s.pages} chars={s.total_chars} "
            f"empty={s.empty_pages} ocr={s.ocr_pages} skip={s.skip_ranges}"
        )

    if abort_reasons:
        print("ABORT", abort_reasons, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())