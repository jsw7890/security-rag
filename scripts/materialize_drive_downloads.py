#!/usr/bin/env python3
"""Decode Drive MCP download JSON blobs into data/parts/."""
from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest", type=Path)
    ap.add_argument("downloads_dir", type=Path)
    ap.add_argument("--parts", type=Path, default=None)
    args = ap.parse_args()
    manifest = json.loads(args.manifest.read_text())
    parts = args.parts or (args.manifest.parent.parent / "data" / "parts")
    parts.mkdir(parents=True, exist_ok=True)
    failures: list[str] = []
    for entry in manifest:
        name = entry["name"]
        dl = args.downloads_dir / f"{entry['id']}.json"
        if not dl.is_file():
            failures.append(f"missing download json: {name} ({entry['id']})")
            continue
        data = json.loads(dl.read_text())
        if "base64" not in data:
            failures.append(f"no base64 in response for {name}: keys={list(data)}")
            continue
        raw = base64.b64decode(data["base64"])
        out = parts / name
        out.write_bytes(raw)
        exp = int(entry["size"])
        if len(raw) != exp:
            failures.append(f"size mismatch {name}: got {len(raw)} expected {exp}")
        else:
            print(f"OK {name} {len(raw)}")
    if failures:
        for f in failures:
            print(f"FAIL {f}", flush=True)
        raise SystemExit(1)


if __name__ == "__main__":
    main()