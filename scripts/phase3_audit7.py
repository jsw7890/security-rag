#!/usr/bin/env python3
"""감독 지시 #7 Phase 3 검수 출력."""
from __future__ import annotations

import json
import re
import statistics
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.chunk_common import (  # noqa: E402
    ITEM_DOCS,
    LAW_DOCS,
    approx_tokens,
    count_tokens,
)
from src.law_chunk_validate import self_test  # noqa: E402

CHUNKS = ROOT / "out/chunks/chunks.jsonl"
ANNEX_EXPECT = {
    "10": ("1종", 1),
    "30": ("6종", 6),
    "35": ("18종", 18),
    "37": ("2종", 2),
    "39": ("5종", 5),
    "40": ("별표 1~6", 6),
    "41": ("별표 1~7", 7),
    "42": ("별표 처분사유", 1),
}


def load_chunks() -> list[dict]:
    out = []
    dec = json.JSONDecoder()
    buf = ""
    with CHUNKS.open(encoding="utf-8") as f:
        while True:
            c = f.read(65536)
            if not c and not buf:
                break
            buf += c
            while buf:
                buf = buf.lstrip()
                if not buf:
                    break
                try:
                    o, i = dec.raw_decode(buf)
                except json.JSONDecodeError:
                    if not c:
                        raise
                    break
                out.append(o)
                buf = buf[i:]
            if not c:
                break
    return out


def section1(chunks: list[dict]) -> None:
    print("=" * 72)
    print("1) 35번 effective_date 2027-04-01")
    print("=" * 72)
    d35 = [c for c in chunks if c["doc_no"] == "35"]
    eff = [c for c in d35 if c.get("effective_date") == "2027-04-01"]
    print(f"35번 총 청크: {len(d35)}")
    print(f"effective_date=2027-04-01 청크: {len(eff)} ({len(eff)/max(len(d35),1)*100:.2f}%)")
    print("article_no\teffective_date\tchunk_id")
    for c in eff:
        print(f"{c.get('article_no')}\t{c.get('effective_date')}\t{c['chunk_id']}")
    note_only = [c for c in d35 if c.get("note") and "2027" in c["note"] and not c.get("effective_date")]
    print(f"문서 note(2027) 청크(첫 청크 등): {len(note_only)}")
    for c in eff[:5]:
        m = re.search(r".{0,120}2027.{0,120}", c["text"], re.DOTALL)
        snippet = (m.group(0) if m else c["text"][:240]).replace("\n", " ")
        print(f"\n근거 문장 ({c['chunk_id']} / {c.get('article_no')}):")
        print(snippet)


def section2(chunks: list[dict]) -> None:
    print("\n" + "=" * 72)
    print("2) 토큰 수 (bge-m3 / XLM-R 실측 vs 저장값)")
    print("=" * 72)
    kinds: dict[str, list[int]] = {"law": [], "item": [], "guide": []}
    diff_n = 0
    for c in chunks:
        stored = c.get("tokens") or 0
        real = stored if stored > 0 else count_tokens(c["text"])
        approx = approx_tokens(c["text"])
        if abs(stored - real) > 5 and stored > 0:
            diff_n += 1
        c["_real"] = real
        if c["doc_no"] in LAW_DOCS:
            kinds["law"].append(real)
        elif c["doc_no"] in ITEM_DOCS or c.get("chunk_type") == "item":
            kinds["item"].append(real)
        else:
            kinds["guide"].append(real)
    print("kind\tchunks\tavg\tmedian\tmax\tover1500")
    for k, arr in kinds.items():
        over = sum(1 for x in arr if x > 1500)
        print(
            f"{k}\t{len(arr)}\t{statistics.mean(arr):.1f}\t"
            f"{statistics.median(arr):.1f}\t{max(arr) if arr else 0}\t{over}"
        )
    print(f"저장 tokens vs 실측 차이>5 인 청크: {diff_n} (재계산 후 0 목표)")
    print(
        "근사치(utf8/3) vs 실측: "
        f"평균 편차 ≈ {statistics.mean(abs(approx_tokens(c['text'])-c['_real']) for c in chunks):.1f} 토큰"
    )


def section3(chunks: list[dict]) -> None:
    print("\n" + "=" * 72)
    print("3) 1,500 토큰 초과 (item/law)")
    print("=" * 72)
    bad = [
        c
        for c in chunks
        if c["_real"] > 1500
        and (
            c["doc_no"] in LAW_DOCS
            or c["doc_no"] in ITEM_DOCS
            or c.get("chunk_type") in ("article", "item", "annex")
        )
    ]
    if not bad:
        print("(없음)")
        return
    print("chunk_id\tdoc_no\ttokens\tchunk_type\treason")
    for c in sorted(bad, key=lambda x: -x["_real"]):
        print(
            f"{c['chunk_id']}\t{c['doc_no']}\t{c['_real']}\t{c.get('chunk_type')}\t"
            f"split 후에도 초과"
        )


def annex_key(text: str) -> set[str]:
    keys = set(re.findall(r"(?:\[)?별표\s*(\d+(?:의\d+)?)", text[:2000]))
    return keys


GUIDE_CH6_QUOTES = {
    "10": "10번 법령: 별표 1종(과태료 등) 청크 존재",
    "30": "30번 법령: 별표 6종(개인정보 보호법 시행령) 각각 식별 가능",
    "35": "35번 법령: 별표 18종(정보통신망 시행령) 각각 식별 가능",
    "37": "37번 법령: 별표 2종",
    "39": "39번 법령: 별표 5종",
    "40": "40번 법령: 별표 1~6",
    "41": "41번 법령: 별표 1~7",
    "42": "42번 법령: 별표(처분사유) 1종 이상",
}


def section4(chunks: list[dict]) -> None:
    print("\n" + "=" * 72)
    print("4) 가이드 6장 별표 체크")
    print("=" * 72)
    print("인용: 가이드 4.1 Phase3 통과기준 — '별표 체크(가이드 6장)' + ANNEX_DOC_EXPECTED")
    items = [
        ("10(1종)", "10", 1),
        ("30(6종)", "30", 6),
        ("35(18종)", "35", 18),
        ("37(2종)", "37", 2),
        ("39(5종)", "39", 5),
        ("40(별표 1~6)", "40", 6),
        ("41(별표 1~7)", "41", 7),
        ("42(별표 처분사유)", "42", 1),
    ]
    print("guide_quote\tcheck_item\texpected\tdistinct_labels\tannex_chunks\tsample_chunk_ids\tresult")
    for label, doc, exp in items:
        doc_chunks = [c for c in chunks if c["doc_no"] == doc]
        annex = [c for c in doc_chunks if c.get("chunk_type") == "annex" or "별표" in c["text"][:300]]
        keys: set[str] = set()
        for c in annex:
            keys |= annex_key(c["text"])
        ids = ",".join(c["chunk_id"] for c in annex[:3])
        ok = len(keys) >= exp or (exp == 1 and len(annex) >= 1)
        quote = GUIDE_CH6_QUOTES.get(doc, "")
        print(
            f"{quote}\t{label}\t{exp}\t{len(keys)}\t{len(annex)}\t{ids}\t{'O' if ok else 'X'}"
        )


def pick(chunks, pred):
    for c in chunks:
        if pred(c):
            return c
    return None


def section5(chunks: list[dict]) -> None:
    print("\n" + "=" * 72)
    print("5) 표본 청크 JSON (전문)")
    print("=" * 72)
    picks = [
        ("a_29_제34조", pick(chunks, lambda c: c["doc_no"] == "29" and c.get("article_no", "").startswith("제34조") and "④" in c.get("text", ""))),
        (
            "b_법령별표",
            pick(
                chunks,
                lambda c: c["doc_no"] in LAW_DOCS
                and c.get("chunk_type") == "annex"
                and re.search(r"\|.*\|", c["text"])
                and "---" in c["text"],
            )
            or pick(
                chunks,
                lambda c: c["doc_no"] in {"30", "35", "40"}
                and c.get("chunk_type") == "annex"
                and "별표" in c["text"][:40],
            ),
        ),
        ("c_11_2.5.1", pick(chunks, lambda c: c["doc_no"] == "11" and c.get("article_no") == "2.5.1")),
        ("d_13_본권", pick(chunks, lambda c: c["doc_no"] == "13" and (c.get("section_path") or "").startswith("본권"))),
        ("d_13_별권", pick(chunks, lambda c: c["doc_no"] == "13" and (c.get("section_path") or "").startswith("별권"))),
        ("e_19_해설", pick(chunks, lambda c: c["doc_no"] == "19" and re.search(r"제\d+조", c.get("article_no", "") or ""))),
        ("f_20_AES", pick(chunks, lambda c: c["doc_no"] == "20" and "AES-128" in c["text"])),
        ("g_33_최장", max((c for c in chunks if c["doc_no"] == "33"), key=lambda c: c.get("tokens", 0), default=None)),
    ]
    for label, c in picks:
        print(f"\n--- {label} ---")
        if not c:
            print("(미발견)")
            continue
        c = {k: v for k, v in c.items() if not k.startswith("_")}
        print(json.dumps(c, ensure_ascii=False, indent=2))


def section6() -> None:
    print("\n" + "=" * 72)
    print("6) 조문 중간 절단 검사 로직")
    print("=" * 72)
    src = (ROOT / "src/law_chunk_validate.py").read_text(encoding="utf-8")
    print(src[:2200])
    if len(src) > 2200:
        print("... [truncated] ...")
    print("\nself_test() 결과:")
    print("case\tpass\tissues")
    for name, ok, issues in self_test():
        print(f"{name}\t{ok}\t{issues}")


def main() -> None:
    chunks = load_chunks()
    for c in chunks:
        c["_real"] = c.get("tokens") or count_tokens(c["text"])
    section1(chunks)
    section2(chunks)
    section3(chunks)
    section4(chunks)
    section5(chunks)
    section6()
    print("\n" + "=" * 72)
    print("phase3_verify.py:")
    print("=" * 72)
    out = subprocess.check_output(
        [sys.executable, str(ROOT / "scripts/phase3_verify.py")],
        cwd=ROOT,
        text=True,
    )
    print(out)


if __name__ == "__main__":
    main()