#!/usr/bin/env python3
"""Extract Drive download_file JSON from agent-tools spill files into data/parts."""
from __future__ import annotations

import base64
import json
import sys
from pathlib import Path

MANIFEST = Path(__file__).resolve().parent / "drive_chunk_manifest.json"
PARTS = Path(__file__).resolve().parent.parent / "data" / "parts"
TOOLS = Path("/home/ubuntu/.cursor/projects/agent-repos-tmp-62c94b9fe0ab2a01/agent-tools")

EXPECTED = {e["name"]: int(e["size"]) for e in json.loads(MANIFEST.read_text())}


def main() -> None:
    found: dict[str, bytes] = {}
    for p in sorted(TOOLS.glob("*.txt"), key=lambda x: x.stat().st_mtime, reverse=True):
        if p.stat().st_size < 1000:
            continue
        try:
            data = json.loads(p.read_text())
        except json.JSONDecodeError:
            continue
        if not isinstance(data, dict) or "base64" not in data or "name" not in data:
            continue
        name = data["name"]
        if not name.endswith(".bin") or not name.startswith("p"):
            continue
        raw = base64.b64decode(data["base64"])
        if name not in found or len(raw) > len(found[name]):
            found[name] = raw
    PARTS.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []
    for name, exp in sorted(EXPECTED.items()):
        if name not in found:
            errors.append(f"missing {name}")
            continue
        raw = found[name]
        (PARTS / name).write_bytes(raw)
        head = raw[:5]
        if head != b"%PDF-" and "part01" in name:
            errors.append(f"{name}: part01 missing %PDF- header (got {head!r}) — possible text export")
        if len(raw) != exp:
            errors.append(f"{name}: size {len(raw)} != expected {exp}")
        else:
            print(f"OK {name} {len(raw)} mime_hint={head[:8]!r}")
    missing = set(EXPECTED) - set(found)
    if missing:
        errors.append(f"not decoded: {sorted(missing)}")
    if errors:
        for e in errors:
            print(f"FAIL {e}")
        sys.exit(1)
    print(f"Wrote {len(EXPECTED)} parts to {PARTS}")


if __name__ == "__main__":
    main()