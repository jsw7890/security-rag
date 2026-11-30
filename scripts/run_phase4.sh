#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
rm -rf out/index/chroma out/index/bm25.pkl out/index/phase4_progress.json 2>/dev/null || true
.venv/bin/python scripts/phase4_build.py 2>&1 | tee /tmp/phase4_build.log
.venv/bin/python scripts/phase4_verify.py 2>&1 | tee -a /tmp/phase4_build.log
echo DONE