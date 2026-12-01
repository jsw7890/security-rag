"""검색용 텍스트(조문 표제·메타 반영) — 전 코퍼스 공통."""

from __future__ import annotations

import re

ARTICLE_HEADING_RE = re.compile(
    r"^제\d+조(?:의\d+)?\(([^)]+)\)"
)


def extract_article_heading(text: str) -> str:
    first = (text or "").strip().split("\n", 1)[0].strip()
    m = ARTICLE_HEADING_RE.match(first)
    return m.group(1).strip() if m else ""


def build_search_text(chunk: dict) -> str:
    """BM25·임베딩에 쓸 텍스트(원문 text는 그대로 보존)."""
    parts: list[str] = []
    art = chunk.get("article_no") or ""
    if art:
        parts.append(art)
    heading = chunk.get("article_heading") or extract_article_heading(
        chunk.get("text") or ""
    )
    if heading:
        parts.append(heading)
    sp = chunk.get("section_path") or ""
    if sp and sp not in parts and len(sp) < 120:
        parts.append(sp)
    body = chunk.get("text") or ""
    if body:
        parts.append(body)
    return "\n".join(parts) if len(parts) > 1 else (body or "")