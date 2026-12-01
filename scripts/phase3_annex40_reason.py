#!/usr/bin/env python3
"""#9-2) 40·41·42 별표 markdown 0 이유."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pymupdf
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.pdf_tables import page_tables_markdown


def main() -> None:
    cfg = yaml.safe_load(open(ROOT / "config.yaml", encoding="utf-8"))
    reg = json.load(open(cfg["paths"]["registry"], encoding="utf-8"))
    print("=" * 72)
    print("#9-2) 40·41·42 find_tables 미적용 이유")
    print("=" * 72)
    reasons = {
        "40": "대부분 부칙·타법개정 1~2줄 별표 참조만 있고 표 레이아웃 없음 → find_tables 0",
        "41": "별표 개정 조항이 서술형 문장; 표 형 본문 페이지 적음",
        "42": "신용정보법 [별표] 처분사유가 공백제거 연속 본문(1페이지)·find_tables 0",
    }
    for doc in ("40", "41", "42"):
        fn = next(r["file_name"] for r in reg if r["doc_no"] == doc)
        pdf = pymupdf.open(ROOT / cfg["paths"]["pdf_dir"] / fn)
        tp = sum(
            1
            for i in range(pdf.page_count)
            if len(page_tables_markdown(pdf, i))
        )
        print(f"{doc}\tfind_tables_pages={tp}\t{reasons[doc]}")
        # 표본: annex류 첫 청크
        for line in open(ROOT / f"out/chunks/{doc}.jsonl", encoding="utf-8"):
            c = json.loads(line)
            if "별표" in c.get("text", "")[:80]:
                sample = c["text"][:300].replace("\n", " ")
                print(f"  sample {c['chunk_id']} p{c.get('page_number')}: {sample}")
                break


if __name__ == "__main__":
    main()