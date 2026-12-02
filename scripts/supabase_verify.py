#!/usr/bin/env python3
"""업로드 검증: 5721행, 무작위 샘플, 로컬 hybrid vs Supabase RPC top3 일치율."""

from __future__ import annotations

import json
import os
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.run_holdout_s import HOLDOUT_S  # noqa: E402
from src.evaluate import load_questions  # noqa: E402
from src.search import HybridSearcher  # noqa: E402

SAMPLE = 12
RRF_K = 60


def main() -> int:
    if os.system(f"{sys.executable} {ROOT / 'scripts/supabase_env_check.py'}") != 0:
        return 2
    from supabase import create_client

    url, key = os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    sb = create_client(url, key)
    cnt = sb.schema("rag").table("chunks").select("chunk_id", count="exact").execute()
    total = cnt.count or 0
    print("row_count", total)
    if total != 5721:
        print("expected 5721", file=sys.stderr)
        return 1

    random.seed(42)
    pool = sb.schema("rag").table("chunks").select("chunk_id").limit(5000).execute().data or []
    sample_ids = [r["chunk_id"] for r in random.sample(pool, min(SAMPLE, len(pool)))]
    print("sample_ids", len(sample_ids))

    eval6 = load_questions(ROOT / "tests/eval_questions.yaml")
    qs = eval6[:3] + HOLDOUT_S[:5]
    local = HybridSearcher()
    match = 0
    for q in qs:
        lh = [h["chunk_id"] for h in local.search(q["query"], mode="hybrid", top_k=3)]
        # 원격: query embedding via local model then RPC (동일 임베딩 공간)
        from src.search import _embedder

        qv = _embedder().encode([q["query"]], normalize_embeddings=True)[0].tolist()
        rpc = sb.schema("rag").rpc(
            "hybrid_search",
            {
                "query_text": q["query"],
                "query_embedding": qv,
                "match_count": 8,
                "include_finance": False,
            },
        ).execute()
        rh = [r["chunk_id"] for r in (rpc.data or [])[:3]]
        if lh == rh:
            match += 1
        print(q.get("id", q["query"][:20]), "local", lh, "remote", rh)
    rate = match / max(1, len(qs))
    print("top3_match_rate", f"{match}/{len(qs)}", rate)
    out = ROOT / "reports/supabase_verify.json"
    out.write_text(
        json.dumps({"rows": total, "top3_match": match, "n": len(qs), "rate": rate}, indent=2),
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())