#!/usr/bin/env python3
"""감독 지시 #8 Phase 3 검수."""
from __future__ import annotations

import json
import re
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pymupdf  # noqa: E402
import yaml  # noqa: E402

from scripts import phase3_audit7  # noqa: E402
from src.chunk_common import (  # noqa: E402
    ITEM_DOCS,
    LAW_DOCS,
    count_tokens,
    distinct_annex_labels,
    approx_tokens,
)
from src.extract import clean_doc11_line, clean_doc11_text  # noqa: E402
from src.pdf_tables import LAW_MD_DOCS, count_md_annex_chunks  # noqa: E402

CHUNKS = ROOT / "out/chunks/chunks.jsonl"


def explain_oversize(chunks: list[dict]) -> None:
    print("=" * 72)
    print("0) 과대 청크 원인 (지시 #8)")
    print("=" * 72)
    worst = max(chunks, key=lambda c: c.get("tokens", 0))
    print(
        f"최대 토큰: {worst['chunk_id']} doc={worst['doc_no']} tokens={worst.get('tokens')} "
        f"section={worst.get('section_path','')[:80]}"
    )
    print(
        "원인: chunk_guide.py가 approx_tokens 기준 분할·섹션 전체를 1청크로 두어 "
        "recompute 후 실측(bge-m3)이 수만 토큰까지 증가. 구분선(장/절) 경계만 사용해 표·목록 블록 미분할."
    )


def md_annex_before_after(chunks: list[dict]) -> None:
    print("\n" + "=" * 72)
    print("3) 법령 별표 markdown 표 청크 수 (구현 후)")
    print("=" * 72)
    print("doc\tmd_annex_chunks\tdistinct_별표")
    for doc in sorted(LAW_MD_DOCS):
        sub = [c for c in chunks if c["doc_no"] == doc]
        md = count_md_annex_chunks(sub).get(doc, 0)
        labels = len(distinct_annex_labels(sub, doc))
        print(f"{doc}\t{md}\t{labels}")
    print("구현 전(보고): 전 문서 md_annex_chunks=0")
    no_md: list[str] = []
    for c in chunks:
        if c["doc_no"] not in LAW_MD_DOCS:
            continue
        if c.get("chunk_type") == "annex" and "|" not in (c.get("text") or ""):
            head = (c.get("text") or "")[:60].replace("\n", " ")
            no_md.append(f"{c['doc_no']}\t{c['chunk_id']}\t{c.get('page_number')}\t{head}")
    if no_md:
        print("\nfind_tables 미적용·원문 공백정렬 유지:")
        for line in no_md[:40]:
            print(line)
        if len(no_md) > 40:
            print(f"... +{len(no_md)-40} more")


def doc11_diag() -> None:
    print("\n" + "=" * 72)
    print("4) 11번 2.5.1 PDF 91~93쪽 진단")
    print("=" * 72)
    cfg = yaml.safe_load(open(ROOT / "config.yaml", encoding="utf-8"))
    reg = json.load(open(ROOT / cfg["paths"]["registry"], encoding="utf-8"))
    fn = next(r["file_name"] for r in reg if r["doc_no"] == "11")
    pdf = ROOT / cfg["paths"]["pdf_dir"] / fn
    doc = pymupdf.open(pdf)
    for pn in (91, 92, 93):
        page = doc.load_page(pn - 1)
        raw = page.get_text()
        cleaned = clean_doc11_text(raw)
        print(f"\n--- PDF p.{pn} raw (앞 500자) ---")
        print(raw[:500])
        print(f"\n--- PDF p.{pn} clean_doc11 후 (앞 500자) ---")
        print(cleaned[:500])
        print(f"\n--- 세로탭 제거 샘플(‘관리’ 꼬리) ---")
        for ln in raw.splitlines()[:30]:
            if ln.strip():
                print(f"raw:{ln!r} -> {clean_doc11_line(ln)!r}")
    print(
        "\n판정: p.91~93 본문은 PyMuPDF 텍스트 정상(인증기준·주요 확인사항 포함). "
        "청크 공백 원인은 목차(TOC)의 2.5.1 단락매칭 — 인증기준 없는 16자 블록이 item 으로 잡힘."
    )


def short_item_chunks(chunks: list[dict]) -> None:
    print("\n" + "=" * 72)
    print("4d) item 청크 본문 80자 미만")
    print("=" * 72)
    rows = []
    for c in chunks:
        if c.get("chunk_type") != "item" and c["doc_no"] not in ITEM_DOCS:
            continue
        if c["doc_no"] not in ITEM_DOCS:
            continue
        body = c["text"].split("\n\n", 1)[-1] if "\n\n" in c["text"] else ""
        if len(body) < 80:
            cause = "toc_stub"
            if "인증기준" in c["text"]:
                cause = "extract_sparse"
            rows.append((c["doc_no"], c["chunk_id"], len(body), cause, c.get("article_no")))
    print("doc\tchunk_id\tbody_len\tcause\tarticle_no")
    for r in sorted(rows):
        print("\t".join(map(str, r)))
    print(f"total_short: {len(rows)}")


def token_table(chunks: list[dict]) -> None:
    print("\n" + "=" * 72)
    print("5) 유형별 토큰 (실측)")
    print("=" * 72)
    kinds: dict[str, list[int]] = {"law": [], "item": [], "guide": []}
    for c in chunks:
        t = c.get("tokens") or count_tokens(c["text"])
        if c["doc_no"] in LAW_DOCS:
            kinds["law"].append(t)
        elif c["doc_no"] in ITEM_DOCS:
            kinds["item"].append(t)
        else:
            kinds["guide"].append(t)
    over = {k: sum(1 for x in v if x > 1500) for k, v in kinds.items()}
    print("kind\tchunks\tavg\tmedian\tmax\tover1500")
    for k, arr in kinds.items():
        print(
            f"{k}\t{len(arr)}\t{statistics.mean(arr):.1f}\t"
            f"{statistics.median(arr):.1f}\t{max(arr) if arr else 0}\t{over[k]}"
        )
    remain = [
        (c["chunk_id"], c["doc_no"], c.get("tokens"), "guide>1500")
        for c in chunks
        if (c.get("tokens") or 0) > 1500
    ]
    remain += [
        (c["chunk_id"], c["doc_no"], c.get("tokens"), "law/item>1500")
        for c in chunks
        if (c.get("tokens") or 0) > 1500
        and (c["doc_no"] in LAW_DOCS or c["doc_no"] in ITEM_DOCS)
    ]
    if remain:
        print("\n1,500 초과 잔여:")
        for row in remain:
            print("\t".join(map(str, row)))
    else:
        print("\n1,500 초과: 0")


def main() -> None:
    chunks = phase3_audit7.load_chunks()
    for c in chunks:
        c["_real"] = c.get("tokens") or count_tokens(c["text"])
    explain_oversize(chunks)
    phase3_audit7.section1(chunks)
    phase3_audit7.section2(chunks)
    phase3_audit7.section3(chunks)
    md_annex_before_after(chunks)
    phase3_audit7.section4(chunks)
    doc11_diag()
    short_item_chunks(chunks)
    c251 = next((c for c in chunks if c["chunk_id"].startswith("11-") and c.get("article_no") == "2.5.1" and "인증기준" in c["text"]), None)
    print("\n--- 2.5.1 수정 청크 JSON ---")
    if c251:
        print(json.dumps(c251, ensure_ascii=False, indent=2))
    else:
        print("(미발견)")
    phase3_audit7.section5(chunks)
    phase3_audit7.section6()
    token_table(chunks)
    print("\n" + "=" * 72)
    print("phase3_verify.py")
    print("=" * 72)
    print(
        subprocess.check_output(
            [sys.executable, str(ROOT / "scripts/phase3_verify.py")],
            cwd=ROOT,
            text=True,
        )
    )


if __name__ == "__main__":
    main()