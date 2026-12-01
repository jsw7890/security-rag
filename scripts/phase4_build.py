#!/usr/bin/env python3
"""Phase 4: bge-m3 임베딩 + Chroma + BM25 (문서 단위 재개)."""

from __future__ import annotations

import argparse
import json
import pickle
import sys
import time
from collections import defaultdict
from pathlib import Path

import chromadb
import numpy as np
from sentence_transformers import SentenceTransformer
from tqdm import tqdm

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.chunk_common import load_config, ROOT
from src.bm25_kiwi import kiwi_tokenize
from src.index_text import build_search_text
from rank_bm25 import BM25Okapi

PROGRESS_NAME = "phase4_progress.json"


def load_chunks(path: Path) -> list[dict]:
    chunks: list[dict] = []
    dec = json.JSONDecoder()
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


def chunk_meta(c: dict) -> dict:
    meta: dict = {}
    for k, v in c.items():
        if k in ("text",):
            continue
        if v is None:
            continue
        if isinstance(v, (str, int, float, bool)):
            meta[k] = v
        elif isinstance(v, list):
            meta[k] = ",".join(str(x) for x in v)
    return meta


def progress_path(cfg: dict) -> Path:
    return ROOT / "out/index" / PROGRESS_NAME


def load_progress(p: Path) -> dict:
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {"chroma_ids": [], "bm25_done": False, "docs_done": []}


def save_progress(p: Path, prog: dict) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(prog, ensure_ascii=False, indent=2), encoding="utf-8")


def build_chroma(
    chunks: list[dict],
    cfg: dict,
    model: SentenceTransformer,
    prog: dict,
    progress_file: Path,
) -> chromadb.Collection:
    chroma_dir = ROOT / cfg["paths"]["chroma_dir"]
    chroma_dir.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(chroma_dir))
    coll = client.get_or_create_collection(
        name=cfg["index"]["collection"],
        metadata={"hnsw:space": "cosine"},
    )
    done = set(prog.get("chroma_ids") or [])
    by_doc: dict[str, list[dict]] = defaultdict(list)
    for c in chunks:
        if c["chunk_id"] in done:
            continue
        by_doc[c["doc_no"]].append(c)

    for doc_no in sorted(by_doc):
        batch = by_doc[doc_no]
        texts = [c.get("search_text") or build_search_text(c) for c in batch]
        embs = model.encode(
            texts,
            normalize_embeddings=bool(cfg["embedding"]["normalize"]),
            show_progress_bar=len(texts) > 32,
            batch_size=8,
        )
        ids = [c["chunk_id"] for c in batch]
        metas = [chunk_meta(c) for c in batch]
        coll.add(
            ids=ids,
            embeddings=embs.tolist(),
            documents=texts,
            metadatas=metas,
        )
        done.update(ids)
        prog["chroma_ids"] = sorted(done)
        if doc_no not in prog.get("docs_done", []):
            prog.setdefault("docs_done", []).append(doc_no)
        save_progress(progress_file, prog)
        print(f"chroma doc {doc_no}: +{len(batch)} (total indexed {len(done)})")
    return coll


def build_bm25(chunks: list[dict], cfg: dict, prog: dict, progress_file: Path) -> Path:
    bm25_path = ROOT / cfg["paths"]["bm25_path"]
    bm25_path.parent.mkdir(parents=True, exist_ok=True)
    if prog.get("bm25_done") and bm25_path.exists():
        print("bm25: already built, skip")
        return bm25_path
    corpus_ids = [c["chunk_id"] for c in chunks]
    tokenized = [
        kiwi_tokenize(c.get("search_text") or build_search_text(c))
        for c in tqdm(chunks, desc="bm25 tokenize")
    ]
    bm25 = BM25Okapi(tokenized)
    payload = {
        "chunk_ids": corpus_ids,
        "tokenized_corpus": tokenized,
        "bm25": bm25,
    }
    with bm25_path.open("wb") as f:
        pickle.dump(payload, f, protocol=pickle.HIGHEST_PROTOCOL)
    prog["bm25_done"] = True
    save_progress(progress_file, prog)
    print(f"bm25 saved: {bm25_path}")
    return bm25_path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--chroma-only", action="store_true")
    parser.add_argument("--bm25-only", action="store_true")
    args = parser.parse_args()

    cfg = load_config()
    chunks_path = ROOT / cfg["paths"]["chunks"]
    chunks = load_chunks(chunks_path)
    print(f"chunks.jsonl: {len(chunks)} lines")

    progress_file = progress_path(cfg)
    prog = load_progress(progress_file)
    t0 = time.time()

    run_chroma = not args.bm25_only
    run_bm25 = not args.chroma_only

    if run_chroma:
        model_name = cfg["embedding"]["model"]
        print(f"loading model {model_name}...")
        model = SentenceTransformer(model_name)
        build_chroma(chunks, cfg, model, prog, progress_file)

    if run_bm25:
        build_bm25(chunks, cfg, prog, progress_file)

    elapsed = time.time() - t0
    print(f"phase4_build elapsed_sec={elapsed:.1f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())