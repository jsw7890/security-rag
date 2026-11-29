"""가이드 v2 3.2 표 → doc_registry.json 생성·검산 (Phase 1)."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import pymupdf
import yaml

ROOT = Path(__file__).resolve().parents[1]
GUIDE_PATH = ROOT / "data/guide/00_클로드_RAG_시작가이드_v2_Claude.md"
PDF_DIR = ROOT / "data/pdf"
TRANSCRIBED_20 = (
    ROOT
    / "data/transcribed/20_암호_알고리즘_및_키_길이_이용_안내서_2018_전사본_Claude.md"
)

ORIGINAL_DOC_NOS = {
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

ROW_RE = re.compile(
    r"^\|\s*(\d{2})\s*\|\s*`([^`]+)`\s*\|\s*([①②③])\s*\|\s*([^|]+)\|\s*([^|]+)\|\s*(\d+|전 단계)\s*\|\s*([^|]+)\|"
)


def load_config() -> dict:
    with open(ROOT / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def parse_stage(raw: str) -> list[str]:
    raw = raw.strip()
    if raw == "FIN":
        return ["FIN"]
    if raw == "전 단계":
        return ["1", "2", "3", "4", "5"]
    return [s.strip() for s in raw.replace("·", ".").split(".") if s.strip()]


def parse_domain(raw: str) -> list[str]:
    raw = raw.strip()
    if "," in raw:
        return [p.strip() for p in raw.split(",") if p.strip()]
    return [raw]


def parse_rows(guide_text: str) -> list[dict]:
    rows: list[dict] = []
    for line in guide_text.splitlines():
        m = ROW_RE.match(line.strip())
        if not m:
            continue
        doc_no, file_name, type_sym, domain_raw, stage_raw, pages_raw, note = m.groups()
        pages = 5796 if pages_raw == "전 단계" else int(pages_raw)
        entry = {
            "doc_no": doc_no,
            "file_name": file_name,
            "type": type_sym,
            "domain": parse_domain(domain_raw),
            "source_priority": "원문" if doc_no in ORIGINAL_DOC_NOS else "해설",
            "stage": parse_stage(stage_raw),
            "pages": pages,
            "note": note.strip(),
            "effective_date": None,
        }
        if doc_no == "20":
            entry["index_source"] = str(
                TRANSCRIBED_20.relative_to(ROOT)
            ).replace("\\", "/")
        rows.append(entry)
    return rows


def validate_registry(rows: list[dict]) -> dict:
    issues: list[str] = []
    doc_nos = [r["doc_no"] for r in rows]
    if len(doc_nos) != len(set(doc_nos)):
        issues.append("doc_no 중복")
    if len(rows) != 40:
        issues.append(f"행 수 {len(rows)} (기대 40)")
    page_sum = sum(r["pages"] for r in rows)
    if page_sum != 5796:
        issues.append(f"쪽수 합 {page_sum} (기대 5,796)")

    pdf_names = {p.name for p in PDF_DIR.glob("*.pdf")}
    missing_files: list[str] = []
    extra_files = sorted(pdf_names - {r["file_name"] for r in rows})
    page_mismatches: list[dict] = []

    for r in rows:
        if r["file_name"] not in pdf_names:
            missing_files.append(r["file_name"])
            continue
        path = PDF_DIR / r["file_name"]
        try:
            doc = pymupdf.open(path)
            actual = doc.page_count
            doc.close()
            if actual != r["pages"]:
                page_mismatches.append(
                    {
                        "file_name": r["file_name"],
                        "expected": r["pages"],
                        "actual": actual,
                    }
                )
        except Exception as e:
            issues.append(f"{r['file_name']} 열기 실패: {e}")

    if missing_files:
        issues.append(f"PDF 없음 {len(missing_files)}건")
    if extra_files:
        issues.append(f"표 외 PDF {len(extra_files)}건")

    return {
        "ok": len(issues) == 0 and not page_mismatches,
        "issues": issues,
        "missing_files": missing_files,
        "extra_files": extra_files,
        "page_mismatches": page_mismatches,
        "page_sum": page_sum,
        "row_count": len(rows),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="doc_registry 생성·검산")
    parser.add_argument(
        "--write",
        action="store_true",
        help="out/registry/doc_registry.json 저장",
    )
    args = parser.parse_args()

    cfg = load_config()
    out_path = ROOT / cfg["paths"]["registry"]
    guide_text = GUIDE_PATH.read_text(encoding="utf-8")
    rows = parse_rows(guide_text)
    check = validate_registry(rows)

    if args.write:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False, indent=2)

    print(json.dumps(check, ensure_ascii=False, indent=2))
    return 0 if check["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())