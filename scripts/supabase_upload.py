#!/usr/bin/env python3
"""chunks.jsonl + Chroma 벡터를 Supabase rag.chunks에 적재 (5,721행)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

BATCH = 50


def main() -> int:
    if os.system(f"{sys.executable} {ROOT / 'scripts/supabase_env_check.py'}") != 0:
        print("Supabase env missing — upload aborted", file=sys.stderr)
        return 2
    url = os.environ["SUPABASE_URL"]
    key = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    try:
        import chromadb
        from supabase import create_client
    except ImportError:
        print("pip install supabase chromadb", file=sys.stderr)
        return 1

    from src.chunk_common import load_config

    cfg = load_config()
    chunks_path = ROOT / cfg["paths"]["chunks"]
    chroma_dir = ROOT / cfg["paths"]["chroma_dir"]
    collection_name = cfg["index"]["collection"]

    client = chromadb.PersistentClient(path=str(chroma_dir))
    coll = client.get_collection(collection_name)

    sb = create_client(url, key)
    tbl = sb.schema("rag").table("chunks")
    rows: list[dict] = []
    n = 0
    with chunks_path.open(encoding="utf-8") as f:
        for line in f:
            c = json.loads(line)
            chunk_id = c["chunk_id"]
            got = coll.get(ids=[chunk_id], include=["embeddings"])
            if not got["ids"]:
                print("missing embedding", chunk_id, file=sys.stderr)
                continue
            emb = got["embeddings"][0]
            rows.append(
                {
                    "chunk_id": chunk_id,
                    "doc_no": c.get("doc_no"),
                    "doc_type": c.get("doc_type"),
                    "title": (c.get("title") or "")[:500],
                    "article_no": c.get("article_no"),
                    "article_heading": c.get("article_heading"),
                    "section_path": c.get("section_path"),
                    "item_code": c.get("item_code"),
                    "page_label": c.get("page_label"),
                    "page_number": c.get("page_number"),
                    "domain": c.get("domain") or [],
                    "source_priority": c.get("source_priority"),
                    "finance": bool("금융" in (c.get("domain") or [])),
                    "search_text": c.get("search_text") or c.get("text") or "",
                    "body_text": c.get("text") or "",
                    "embedding": emb,
                }
            )
            n += 1
            if len(rows) >= BATCH:
                tbl.upsert(rows).execute()
                rows.clear()
                print("uploaded", n, flush=True)
    if rows:
        tbl.upsert(rows).execute()
    print("total", n)
    return 0 if n == 5721 else 1


if __name__ == "__main__":
    raise SystemExit(main())