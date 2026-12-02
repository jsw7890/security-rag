#!/usr/bin/env python3
"""SUPABASE_* 존재만 확인(값 출력 금지)."""

from __future__ import annotations

import os
import sys

KEYS = ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_DB_URL")


def main() -> int:
    missing = [k for k in KEYS if not os.environ.get(k)]
    for k in KEYS:
        print(f"{k}={'set' if k not in missing else 'unset'}")
    if missing:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())