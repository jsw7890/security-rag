#!/usr/bin/env python3
"""코퍼스 조문 표제·항목명에서 자동 용어 사전 생성(수동 치환 없음)."""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
import sys

sys.path.insert(0, str(ROOT))

from src.bm25_kiwi import kiwi_tokenize
from src.index_text import extract_article_heading

CHUNKS = ROOT / "out/chunks/chunks.jsonl"
OUT = ROOT / "src/auto_lexicon.json"
MIN_LEN = 2


def main() -> int:
  terms: Counter[str] = Counter()
  for line in CHUNKS.open(encoding="utf-8"):
    c = json.loads(line)
    parts: list[str] = []
    if c.get("article_heading"):
      parts.append(c["article_heading"])
    else:
      h = extract_article_heading(c.get("text") or "")
      if h:
        parts.append(h)
    sp = c.get("section_path") or ""
    if sp:
      parts.append(sp)
    ic = c.get("item_code") or ""
    if ic:
      parts.append(ic.replace(".", " "))
    blob = " ".join(parts)
    for tok in kiwi_tokenize(blob):
      if len(tok) >= MIN_LEN and not tok.isdigit():
        terms[tok] += 1
  # 구어 후보 → 법령 용어: 질문 토큰이 부분문자열로 법령 토큰에 매칭
  frequent = [t for t, n in terms.most_common(8000) if n >= 2]
  lex: dict[str, str] = {}
  for col, (ft, _) in zip(range(min(400, len(frequent))), terms.most_common(400)):
    _ = col
    if len(ft) < MIN_LEN:
      continue
    for rare in frequent:
      if ft == rare:
        continue
      if len(rare) >= len(ft) + 2 and ft in rare:
        lex[ft] = rare
        break
  OUT.write_text(json.dumps(lex, ensure_ascii=False, indent=2), encoding="utf-8")
  print(f"auto_lexicon: {len(lex)} pairs -> {OUT}")
  return 0


if __name__ == "__main__":
  raise SystemExit(main())