#!/usr/bin/env python3
"""Phase 3 통과 기준 자동 검증."""
from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.chunk_common import (  # noqa: E402
    ANNEX_DOC_EXPECTED,
    CITATION_RULE,
    LAW_DOCS,
    ITEM_DOCS,
    REQUIRED_FIELDS,
    REQUIRED_LAW_ITEM,
    count_tokens,
    distinct_annex_labels,
    registry_by_no,
)
from src.law_chunk_validate import law_chunk_end_ok, law_chunk_start_ok, self_test  # noqa: E402

CHUNK_PATH = ROOT / "out/chunks/chunks.jsonl"


def load_chunks() -> list[dict]:
    out = []
    dec = json.JSONDecoder()
    if not CHUNK_PATH.exists():
        return out
    buf = ""
    with CHUNK_PATH.open(encoding="utf-8") as f:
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


def main() -> None:
    chunks = load_chunks()
    reg = registry_by_no()
    print("=" * 72)
    print("Phase 3 검증 (가이드 4.1·계획서 Phase 3)")
    print("인용 규칙:", CITATION_RULE)
    print("=" * 72)
    results: list[tuple[str, bool, str]] = []

    missing = 0
    for ch in chunks:
        req = (
            REQUIRED_LAW_ITEM
            if ch["doc_no"] in LAW_DOCS or ch.get("chunk_type") == "item"
            else REQUIRED_FIELDS
        )
        if ch["doc_no"] in LAW_DOCS or ch.get("chunk_type") == "item":
            req = REQUIRED_LAW_ITEM
        else:
            req = REQUIRED_FIELDS + ("article_no",)
        for k in req:
            if k not in ch or ch[k] is None or ch[k] == "":
                if k == "article_no" and ch.get("chunk_type") == "section":
                    continue
                missing += 1
        if ch.get("page_number") is None:
            missing += 1
    ok_fields = missing == 0
    results.append(("필수 필드 누락 0", ok_fields, f"missing_count={missing}"))

    bad_law = []
    for ch in chunks:
        if ch["doc_no"] not in LAW_DOCS:
            continue
        t = ch.get("text") or ""
        if not law_chunk_start_ok(t, ch.get("chunk_type")):
            bad_law.append(ch["chunk_id"] + ":start")
        if ch.get("chunk_type") == "article" and not law_chunk_end_ok(t):
            bad_law.append(ch["chunk_id"] + ":end")
    ok_law = len(bad_law) == 0
    results.append(
        ("조문 중간 절단·무시작 0", ok_law, f"issues={bad_law[:10]}")
    )
    st = self_test()
    print("\n조문 검사 자체 테스트 (law_chunk_validate.self_test):")
    print("case\tpass\tissues")
    for name, ok, issues in st:
        print(f"{name}\t{ok}\t{issues}")

    annex_fail: list[str] = []
    annex_detail: dict[str, dict[str, int]] = {}
    for doc, exp in ANNEX_DOC_EXPECTED.items():
        labels = distinct_annex_labels(chunks, doc)
        annex_chunks = sum(
            1
            for ch in chunks
            if ch["doc_no"] == doc
            and (
                ch.get("chunk_type") == "annex"
                or "별표" in (ch.get("text") or "")[:400]
            )
        )
        annex_detail[doc] = {
            "labels": len(labels),
            "expected": exp,
            "chunks": annex_chunks,
        }
        if len(labels) < exp:
            annex_fail.append(f"{doc}:labels={len(labels)}<{exp}")
    ok_annex = len(annex_fail) == 0
    results.append(
        (
            "별표 체크(가이드 6장)",
            ok_annex,
            f"annex_detail={annex_detail} fails={annex_fail}",
        )
    )

    d20 = [c for c in chunks if c["doc_no"] == "20"]
    keys = ["AES-128", "SEED", "ARIA", "보안강도"]
    found = {k: any(k in c["text"] for c in d20) for k in keys}
    ok20 = all(found.values())
    results.append(("20번 키워드 4종", ok20, str(found)))

    d35 = [c for c in chunks if c["doc_no"] == "35"]
    eff35 = [c for c in d35 if c.get("effective_date") == "2027-04-01"]
    note35 = sum(1 for c in d35 if c.get("note") and "2027" in c["note"])
    has_2027 = len(eff35) >= 1 or note35 >= 1
    results.append(
        (
            "35번 2027-04-01",
            has_2027 and len(eff35) <= 5,
            f"total={len(d35)} eff_chunks={len(eff35)} note_chunks={note35}",
        )
    )

    over1500 = [
        (c["chunk_id"], c.get("tokens") or count_tokens(c["text"]))
        for c in chunks
        if (c.get("tokens") or count_tokens(c["text"])) > 1500
    ]
    over1500 = sorted(over1500, key=lambda x: -x[1])
    over_item_law = [
        x
        for x in over1500
        if any(
            c["chunk_id"] == x[0]
            and (
                c["doc_no"] in LAW_DOCS
                or c["doc_no"] in ITEM_DOCS
                or c.get("chunk_type") in ("article", "item", "annex")
            )
            for c in chunks
        )
    ]
    over_guide = [
        x
        for x in over1500
        if any(
            c["chunk_id"] == x[0]
            and c["doc_no"] not in LAW_DOCS
            and c["doc_no"] not in ITEM_DOCS
            for c in chunks
        )
    ]
    ok_guide_tok = len(over_guide) == 0
    results.append(
        (
            "guide/item/law 1,500 초과 0",
            ok_guide_tok and len(over_item_law) == 0,
            f"guide_over={len(over_guide)} law_item_over={len(over_item_law)}",
        )
    )

    print("\nO/X 결과:")
    print("criterion\tOK\tdetail")
    all_ok = True
    for name, ok, detail in results:
        print(f"{name}\t{'O' if ok else 'X'}\t{detail}")
        if not ok:
            all_ok = False
    print(f"\n종합 판정: {'PASS' if all_ok else 'FAIL'}")

    print("\n1,500 토큰 초과 청크:")
    print("chunk_id\ttokens")
    for cid, tk in over1500:
        print(f"{cid}\t{tk}")
    print("total_over1500:", len(over1500))
    print("item/law_over1500:", len(over_item_law))

    by_doc = Counter(c["doc_no"] for c in chunks)
    print("\n문서별 청크 수:")
    print("doc_no\tchunks")
    for d in sorted(by_doc):
        print(f"{d}\t{by_doc[d]}")


if __name__ == "__main__":
    main()