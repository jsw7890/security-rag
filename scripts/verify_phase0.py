#!/usr/bin/env python3
"""Phase 0 통과 기준 빠른 검사."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REQUIRED = {
    "guides": [
        ROOT / "data/guide/00_클로드_RAG_시작가이드_v2_Claude.md",
        ROOT / "data/guide/01_정보보호_RAG_구축계획_Claude.md",
    ],
    "ref_md": [
        ROOT / "data/ref_md/정보보호_문서_목록.md",
        ROOT / "data/ref_md/금융감독규정_문서_목록.md",
        ROOT / "data/ref_md/회사규모_보유건수별_정보보호_의무기준표.md",
        ROOT / "data/ref_md/IT비전공자용_정보보호_전체요약_플레이북.md",
    ],
    "transcribed": [
        ROOT
        / "data/transcribed/20_암호_알고리즘_및_키_길이_이용_안내서_2018_전사본_Claude.md",
    ],
}

EXPECTED_PDF_COUNT = 40


def main() -> int:
    pdf_dir = ROOT / "data/pdf"
    pdfs = list(pdf_dir.glob("*.pdf"))
    ok = True
    for label, paths in REQUIRED.items():
        for p in paths:
            if not p.is_file() or p.stat().st_size == 0:
                print(f"FAIL {label}: {p.name}")
                ok = False
    print(f"PDF count: {len(pdfs)} / {EXPECTED_PDF_COUNT}")
    if len(pdfs) != EXPECTED_PDF_COUNT:
        ok = False
    for p in pdfs:
        if p.stat().st_size == 0 or p.read_bytes()[:5] != b"%PDF-":
            print(f"FAIL invalid: {p.name}")
            ok = False
    print("PASS" if ok else "BLOCKED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())