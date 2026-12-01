#!/usr/bin/env python3
"""chunks.jsonl·per-doc jsonl tokens 필드를 bge-m3 토크나이저로 재계산."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.chunk_common import approx_tokens, count_tokens, merge_all_chunks

CHUNK_DIR = ROOT / "out/chunks"


def _load_jsonl(path: Path) -> list[dict]:
    dec = json.JSONDecoder()
    rows: list[dict] = []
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
                rows.append(o)
                buf = buf[i:]
            if not c:
                break
    return rows


def main() -> None:
    for path in sorted(CHUNK_DIR.glob("[0-9][0-9].jsonl")):
        rows = _load_jsonl(path)
        diff = 0
        for c in rows:
            approx = c.get("tokens") or approx_tokens(c["text"])
            real = count_tokens(c["text"])
            if approx != real:
                diff += 1
            c["tokens"] = real
        tmp = path.with_suffix(".jsonl.tmp")
        with tmp.open("w", encoding="utf-8") as f:
            for c in rows:
                f.write(json.dumps(c, ensure_ascii=False) + "\n")
        tmp.replace(path)
        print(f"{path.stem}: {len(rows)} chunks, token field updated, approx≠real rows={diff}")
    merge_all_chunks()
    print("merged chunks.jsonl")


if __name__ == "__main__":
    main()