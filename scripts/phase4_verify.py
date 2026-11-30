#!/usr/bin/env python3
"""Phase 4 통과 검증."""

from __future__ import annotations

import json
import pickle
import random
import sys
from pathlib import Path

import chromadb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.bm25_kiwi import kiwi_tokenize
from src.chunk_common import load_config, ROOT


def load_chunks() -> list[dict]:
    dec = json.JSONDecoder()
    path = ROOT / load_config()["paths"]["chunks"]
    chunks = []
    buf = ""
    with path.open(encoding="utf-8") as f:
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
                chunks.append(o)
                buf = buf[i:]
            if not c:
                break
    return chunks


def main() -> int:
    cfg = load_config()
    chunks = load_chunks()
    by_id = {c["chunk_id"]: c for c in chunks}

    client = chromadb.PersistentClient(path=str(ROOT / cfg["paths"]["chroma_dir"]))
    coll = client.get_collection(cfg["index"]["collection"])
    n_chroma = coll.count()

    bm25_path = ROOT / cfg["paths"]["bm25_path"]
    with bm25_path.open("rb") as f:
        payload = pickle.load(f)
    n_bm25 = len(payload["chunk_ids"])

    print("=" * 72)
    print("Phase 4 검증")
    print("=" * 72)
    print(f"chunks.jsonl lines\t{len(chunks)}")
    print(f"Chroma count\t{n_chroma}\t{'O' if n_chroma == len(chunks) else 'X'}")
    print(f"BM25 documents\t{n_bm25}\t{'O' if n_bm25 == len(chunks) else 'X'}")

    sample = random.sample(list(by_id.keys()), min(5, len(by_id)))
    print("\n무작위 5 chunk_id Chroma 조회 text·메타데이터 일치:")
    print("chunk_id\ttext\tmeta_doc_no\tmeta_article\tpage")
    mismatch = 0
    for cid in sample:
        got = coll.get(ids=[cid], include=["documents", "metadatas"])
        doc = (got["documents"] or [""])[0]
        meta = (got["metadatas"] or [{}])[0]
        src = by_id[cid]
        ok = doc == src["text"] and meta.get("doc_no") == src["doc_no"]
        if not ok:
            mismatch += 1
        prev = doc[:80].replace("\t", " ").replace("\n", " ")
        print(
            f"{cid}\t{'O' if doc == src['text'] else 'X'}\t"
            f"{meta.get('doc_no')}\t{meta.get('article_no')}\t"
            f"pn={meta.get('page_number')}"
        )
        print(f"  text_head: {prev}")
    print(f"sample_match\t{'O' if mismatch == 0 else 'X'}")

    # protected tokens in aggregate vocab
    vocab: set[str] = set()
    for row in payload["tokenized_corpus"][:500]:
        vocab.update(row)
    for row in payload["tokenized_corpus"]:
        vocab.update(row)
    checks = ["제6조의2", "2.5.1", "U-15"]
    print("\nBM25 보호 토큰 존재(전 코퍼스 합집합):")
    for term in checks:
        present = term in vocab
        print(f"{term}\t{'O' if present else 'X'}")
        if not present:
            for row in payload["tokenized_corpus"]:
                if term in row:
                    present = True
                    break
            print(f"  rescan row\t{'O' if present else 'X'}")

    all_ok = n_chroma == len(chunks) == n_bm25 and mismatch == 0
    print(f"\n종합 판정: {'PASS' if all_ok else 'FAIL'}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())