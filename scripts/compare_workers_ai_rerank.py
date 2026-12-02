#!/usr/bin/env python3
"""Cloudflare Workers AI 재정렬 대체 가능성(한국어) — CLOUDFLARE_ACCOUNT_ID + API_TOKEN 필요."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/workers_ai_rerank_compare.json"


def main() -> int:
    acc = os.environ.get("CLOUDFLARE_ACCOUNT_ID")
    tok = os.environ.get("CLOUDFLARE_API_TOKEN") or os.environ.get("CF_API_TOKEN")
    result = {
        "status": "skipped",
        "reason": "Cloudflare credentials not in environment (bind in Cursor Secrets for B/C)",
        "model_requested": "@cf/baai/bge-reranker-base",
        "local_baseline": "BAAI/bge-reranker-v2-m3",
        "web_note": "B/C에서 Workers AI로 대체; A는 로컬 cross-encoder ablation만 수행",
    }
    if acc and tok:
        result["status"] = "not_implemented_in_a_round"
        result["reason"] = "HTTP client stub; run in B with secrets"
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())