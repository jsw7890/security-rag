#!/usr/bin/env python3
"""chunks.jsonl에 article_heading·search_text 부여 (재청킹 없음)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.chunk_common import load_config, ROOT as REPO
from src.index_text import build_search_text, extract_article_heading


def main() -> int:
    cfg = load_config()
    path = REPO / cfg["paths"]["chunks"]
    out_path = path
    lines_out: list[str] = []
    n = 0
    with path.open(encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            c = json.loads(line)
            h = extract_article_heading(c.get("text") or "")
            if h:
                c["article_heading"] = h
            c["search_text"] = build_search_text(c)
            lines_out.append(json.dumps(c, ensure_ascii=False))
            n += 1
    tmp = path.with_suffix(".jsonl.tmp")
    tmp.write_text("\n".join(lines_out) + "\n", encoding="utf-8")
    tmp.replace(out_path)
    prog = REPO / "out/index/phase4_progress.json"
    if prog.exists():
        p = json.loads(prog.read_text(encoding="utf-8"))
        p["bm25_done"] = False
        p["chroma_ids"] = []
        p["docs_done"] = []
        prog.write_text(json.dumps(p, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"enriched {n} chunks, reset phase4 progress for reindex")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())