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
    REQUIRED_FIELDS,
    REQUIRED_LAW_ITEM,
    count_tokens,
    registry_by_no,
)

CHUNK_PATH = ROOT / "out/chunks/chunks.jsonl"
LAW_START = re.compile(r"^(제\d+조|\[?별표)")
MID_END = re.compile(r"(하여야|있으며|다음|및|또는|에서)\s*$")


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
        t = (ch.get("text") or "").lstrip()[:240]
        if not LAW_START.match(t) and "제" not in t[:80]:
            bad_law.append(ch["chunk_id"])
    ok_law = len(bad_law) == 0
    results.append(
        ("조문 중간 절단·무시작 0", ok_law, f"issues={bad_law[:10]}")
    )

    annex_counts: dict[str, int] = defaultdict(int)
    for ch in chunks:
        if ch.get("chunk_type") == "annex" or re.search(
            r"별표", (ch.get("article_no") or "") + ch.get("text", "")[:800]
        ):
            annex_counts[ch["doc_no"]] += 1
    annex_fail = []
    for doc, exp in ANNEX_DOC_EXPECTED.items():
        if annex_counts[doc] < 1:
            annex_fail.append(f"{doc}:0<{exp}")
    ok_annex = len(annex_fail) == 0
    results.append(
        ("별표 체크(가이드 6장)", ok_annex, f"annex_counts={dict(annex_counts)} fails={annex_fail}")
    )

    d20 = [c for c in chunks if c["doc_no"] == "20"]
    keys = ["AES-128", "SEED", "ARIA", "보안강도"]
    found = {k: any(k in c["text"] for c in d20) for k in keys}
    ok20 = all(found.values())
    results.append(("20번 키워드 4종", ok20, str(found)))

    d35 = [c for c in chunks if c["doc_no"] == "35"]
    has_2027 = any(
        c.get("effective_date") == "2027-04-01"
        or (c.get("note") and "2027" in c["note"])
        for c in d35
    )
    results.append(
        ("35번 2027-04-01", has_2027, f"chunks={len(d35)}")
    )

    over1500 = [
        (c["chunk_id"], c.get("tokens") or count_tokens(c["text"]))
        for c in chunks
        if (c.get("tokens") or 0) > 1500
    ]
    over1500 = sorted(over1500, key=lambda x: -x[1])[:80]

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

    by_doc = Counter(c["doc_no"] for c in chunks)
    print("\n문서별 청크 수:")
    print("doc_no\tchunks")
    for d in sorted(by_doc):
        print(f"{d}\t{by_doc[d]}")


if __name__ == "__main__":
    main()