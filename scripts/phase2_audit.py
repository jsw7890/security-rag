#!/usr/bin/env python3
"""Phase 2 extract 독립 검수 (감독 지시 #4)."""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import pymupdf
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.extract import clean_law_lines  # noqa: E402
THRESHOLD = 20

def load_registry():
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    reg = json.loads((ROOT / cfg["paths"]["registry"]).read_text(encoding="utf-8"))
    return {r["doc_no"]: r for r in reg}


def iter_pages(doc_no: str):
    p = ROOT / "out/pages" / f"{doc_no}.jsonl"
    dec = json.JSONDecoder()
    with p.open(encoding="utf-8") as f:
        buf = ""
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
                if buf.strip():
                    raise json.JSONDecodeError("trailing garbage", buf, 0)
                break


def main() -> None:
    reg = load_registry()
    pages_dir = ROOT / "out/pages"
    jsonls = sorted(pages_dir.glob("[0-9][0-9].jsonl"))

    print("=" * 72)
    print("1) char_count<20 (skip 무관) 문서별 집계")
    print("=" * 72)
    print(
        "doc_no\tpages\tempty_lt20\tskip_among_empty\tocr_among_empty\tempty_page_numbers"
    )
    over5_non33: list[str] = []
    rows = []
    for jl in jsonls:
        doc_no = jl.stem
        pages = list(iter_pages(doc_no))
        empty_nums = [r["page_number"] for r in pages if r["char_count"] < THRESHOLD]
        skip_among = sum(
            1 for r in pages if r["char_count"] < THRESHOLD and r.get("skip")
        )
        ocr_among = sum(
            1 for r in pages if r["char_count"] < THRESHOLD and r.get("ocr")
        )
        nums = ",".join(str(n) for n in empty_nums) if empty_nums else "—"
        print(
            f"{doc_no}\t{len(pages)}\t{len(empty_nums)}\t{skip_among}\t{ocr_among}\t{nums}"
        )
        rows.append((doc_no, len(empty_nums)))
        if doc_no != "33" and len(empty_nums) > 5:
            over5_non33.append(
                f"{doc_no}\t{len(empty_nums)}\t{nums}"
            )

    print("\n--- 33번 외 빈쪽(skip포함) > 5 ---")
    if over5_non33:
        for line in over5_non33:
            print(line)
    else:
        print("(없음)")

    print("\n" + "=" * 72)
    print("2) doc 33 상세")
    print("=" * 72)
    p33 = list(iter_pages("33"))
    empty_all = [r for r in p33 if r["char_count"] < THRESHOLD]
    empty_non_skip = [r for r in empty_all if not r.get("skip")]
    ocr_pages = [r for r in p33 if r.get("ocr")]
    print("empty page numbers (all char<20):", [r["page_number"] for r in empty_all])
    print("empty non-skip:", [r["page_number"] for r in empty_non_skip])
    print("skip among empty:", [r["page_number"] for r in empty_all if r.get("skip")])
    print("ocr=true page numbers:", [r["page_number"] for r in ocr_pages])
    print(
        "counts: empty_all=%d empty_non_skip=%d skip_in_empty=%d ocr=%d ocr+empty_non_skip=%d"
        % (
            len(empty_all),
            len(empty_non_skip),
            sum(1 for r in empty_all if r.get("skip")),
            len(ocr_pages),
            len(ocr_pages) + len(empty_non_skip),
        )
    )
    guide_expected = [1, 2, 8, 13, 14, 29, 30, 178, 503, 504]
    print("guide v2 cited image/간지 pages:", guide_expected)
    for pn in guide_expected:
        r = next(x for x in p33 if x["page_number"] == pn)
        print(
            f"  p{pn}: chars={r['char_count']} skip={r.get('skip')} ocr={r.get('ocr')}"
        )
    print(
        "\n9 vs 가이드 '~11': 가이드는 이미지·간지 약 10쪽(p1,2,8,13,14,29,30,178,503,504)을 가리킴. "
        "검수식 ocr(6)+empty_non_skip(3)=9는 'OCR로 텍스트 복구된 쪽' + 'OCR 후에도 char<20인 쪽' 합. "
        "p2·p612는 should_skip_page(앞·뒤 3쪽 char<12)로 skip → 빈 쪽 집계에서 제외. "
        "p1,p8,p14,p30,p178,p504는 OCR 성공으로 더 이상 빈 쪽 아님. "
        "p13,p29,p503은 33번 OCR 시도 후에도 char<20(ocr=false) → 잔여 빈 쪽 3."
    )

    print("\n" + "=" * 72)
    print("3) 쪽수 합·jsonl 줄 수")
    print("=" * 72)
    total_lines = 0
    reg_sum_excl20 = sum(r["pages"] for no, r in reg.items() if no != "20")
    reg_total = sum(r["pages"] for r in reg.values())
    print("registry pages sum (all 40):", reg_total, "expected 5796")
    print("registry pages sum (excl doc 20):", reg_sum_excl20, "= 5796 - doc20.pages")
    mismatches = []
    for jl in jsonls:
        doc_no = jl.stem
        n = sum(1 for _ in iter_pages(doc_no))
        total_lines += n
        exp = reg[doc_no]["pages"]
        if n != exp:
            mismatches.append(f"{doc_no}: lines={n} registry={exp}")
        print(f"doc {doc_no}: jsonl_lines={n} registry_pages={exp} match={n==exp}")
    print("jsonl total lines (39 docs):", total_lines)
    print("match excl20 sum:", total_lines == reg_sum_excl20)
    if mismatches:
        print("MISMATCH:", mismatches)

    print("\n" + "=" * 72)
    print("4) skip 판정 기준 (extract.py 발췌)")
    print("=" * 72)
    src = (ROOT / "src/extract.py").read_text(encoding="utf-8")
    m = re.search(
        r"def should_skip_page[\s\S]*?(?=\ndef |\nclass |\Z)", src
    )
    if m:
        print(m.group(0)[:1200])
    extra = """
    # skip_reason: cover | toc | blank | divider (BLANK/DIVIDER 분류만 skip)
    # 33번 외 CONTENT_IMAGE → Tesseract 300dpi OCR (계획서 예외)
    """
    print(extra)

    skip_ratios = []
    for jl in jsonls:
        doc_no = jl.stem
        pages = list(iter_pages(doc_no))
        sk = [r for r in pages if r.get("skip")]
        if pages:
            skip_ratios.append((len(sk) / len(pages), doc_no, len(sk), len(pages)))
    skip_ratios.sort(reverse=True)
    print("\n--- skip 비율 상위 5 문서 + 샘플 80자 ---")
    for ratio, doc_no, ns, nt in skip_ratios[:5]:
        print(f"doc {doc_no}: skip {ns}/{nt} = {ratio:.1%}")
        skip_samples = [x for x in iter_pages(doc_no) if x.get("skip")][:3]
        for r in skip_samples:
            snip = r["text"][:80].replace("\n", " ")
            print(f"  p{r['page_number']}: «{snip}»")

    print("\n" + "=" * 72)
    print("5) 법령형 ① 머리·꼬리 샘플 + page_label 비율")
    print("=" * 72)
    law_doc = "29"
    pdf = ROOT / "data/pdf" / reg[law_doc]["file_name"]
    page = pymupdf.open(pdf).load_page(5)
    raw = page.get_text()
    cleaned = clean_law_lines(raw)
    print(f"law sample doc {law_doc} PDF page 6")
    print("--- BEFORE (first 400 chars) ---")
    print(raw[:400])
    print("--- AFTER clean_law_lines (first 400 chars) ---")
    print(cleaned[:400])

    label_stats = []
    for jl in jsonls:
        doc_no = jl.stem
        pages = list(iter_pages(doc_no))
        filled = sum(1 for r in pages if str(r.get("page_label", "")).strip())
        label_stats.append((filled / len(pages) if pages else 0, doc_no, filled, len(pages)))
    label_stats.sort(key=lambda x: x[1])
    print("\npage_label 채움 비율 문서별 전체:")
    print("doc_no\tfilled\ttotal\tpct")
    for ratio, doc_no, f, t in label_stats:
        print(f"{doc_no}\t{f}\t{t}\t{ratio:.1%}")

    print("\n" + "=" * 72)
    print("6) Phase 2 통과 판정 (조건부: 분류+OCR, 우회 아님)")
    print("=" * 72)
    classify_path = ROOT / "out/pages/_empty_classify.json"
    failures: list[str] = []
    ci_pages: list[tuple[str, int]] = []
    if classify_path.exists():
        cls = json.loads(classify_path.read_text(encoding="utf-8"))
        for doc_no, groups in cls.items():
            for pn in groups.get("CONTENT_IMAGE", []):
                ci_pages.append((doc_no, pn))
    page_rec: dict[tuple[str, int], dict] = {}
    for jl in jsonls:
        doc_no = jl.stem
        for r in iter_pages(doc_no):
            page_rec[(doc_no, r["page_number"])] = r
    for doc_no, pn in ci_pages:
        r = page_rec.get((doc_no, pn))
        if not r or not r.get("ocr"):
            failures.append(f"CONTENT_IMAGE 미OCR: {doc_no} p{pn}")
    for doc_no in sorted({d for d, _ in page_rec}):
        if doc_no == "33":
            continue
        for (d, pn), r in list(page_rec.items()):
            if d != doc_no:
                continue
            if r["char_count"] >= THRESHOLD:
                continue
            sr = r.get("skip_reason") or ""
            sk = r.get("skip")
            pc = r.get("page_class")
            ok = (sk and sr in ("blank", "divider", "cover", "toc")) or pc in (
                "BLANK",
                "DIVIDER",
            )
            if not ok and not r.get("ocr"):
                failures.append(
                    f"저문자 미분류 skip: {doc_no} p{pn} skip={sk} reason={sr} class={pc}"
                )
    print(
        "기준: 33외 저문자(177) 중 CONTENT_IMAGE(56) 전부 ocr=true; "
        "잔여 저문자는 BLANK/DIVIDER(+표지·목차) skip"
    )
    print(f"CONTENT_IMAGE 쪽 수: {len(ci_pages)}")
    if failures:
        print("판정: FAIL")
        for f in failures[:50]:
            print(f"  {f}")
        if len(failures) > 50:
            print(f"  ... 외 {len(failures)-50}건")
    else:
        print("판정: PASS (조건부 통과)")
    print("\n참고: char<20 개수 기준 33외 5쪽 초과 문서 (색인 제외 skip, 중단조건 아님):")
    if over5_non33:
        print("doc_no\tempty_lt20_count")
        for line in over5_non33:
            print(line.replace("\t", "\t", 1))
    else:
        print("(없음)")

    summ_path = ROOT / "out/pages/_extract_summary.json"
    if summ_path.exists():
        summ = json.loads(summ_path.read_text(encoding="utf-8"))
        dev = summ.get("plan_deviation_ocr_non33") or []
        print("\n계획서 대비 변경 — 33번 외 OCR:")
        if dev:
            for item in dev:
                print(f"  doc {item['doc_no']}: {item['pages']}")
        else:
            print("  (없음)")


if __name__ == "__main__":
    main()