#!/usr/bin/env python3
"""Download _tmp_pdf_chunks from Drive folder via MCP is external; this script decodes manifest JSON."""
import base64
import json
import sys
from pathlib import Path

PARTS = Path(__file__).resolve().parent.parent / "data" / "parts"


def write_b64(name: str, b64: str) -> int:
    raw = base64.b64decode(b64)
    path = PARTS / name
    path.write_bytes(raw)
    return len(raw)


if __name__ == "__main__":
    manifest = json.loads(Path(sys.argv[1]).read_text())
    for item in manifest:
        n = write_b64(item["name"], item["data"])
        print(f"WROTE {item['name']} {n}")