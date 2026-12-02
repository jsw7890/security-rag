#!/usr/bin/env python3
"""로컬 RAG 답변: hybrid 상위 8청크 + Ollama(선택). 유료 API 없음."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.search import HybridSearcher, detect_finance

SYSTEM_PROMPT = """당신은 한국 정보보호·개인정보 법령 검색 도우미이다.
오직 제공된 검색 청크만 근거로 답한다.
인용 형식: [문서번호 · 문서명 · 조문/항목 · 쪽]
청크에 근거가 없으면 반드시 "문서에서 찾지 못함"이라고만 답한다.
추측·일반 상식 금지. 숫자·기한은 청크 원문과 같아야 한다."""


def format_context(hits: list[dict], by_id: dict) -> str:
    parts: list[str] = []
    for h in hits:
        c = by_id[h["chunk_id"]]
        cite = f"[{h['doc_no']} · {h['title']} · {h.get('article_no','')} · {h.get('page','')}]"
        body = (c.get("text") or "")[:2000]
        parts.append(f"### rank {h['rank']} {cite}\n{body}")
    return "\n\n".join(parts)


def ollama_available() -> bool:
    return shutil.which("ollama") is not None


def generate_ollama(model: str, user: str) -> str:
    proc = subprocess.run(
        ["ollama", "run", model, user],
        capture_output=True,
        text=True,
        timeout=180,
    )
    if proc.returncode != 0:
        return f"(Ollama 오류: {proc.stderr[:500]})"
    return proc.stdout.strip()


def draft_without_llm(query: str, hits: list[dict]) -> str:
    if not hits:
        return "문서에서 찾지 못함"
    top = hits[0]
    cite = (
        f"[{top['doc_no']} · {top['title']} · {top.get('article_no','')} · "
        f"{top.get('page','')}]"
    )
    preview = top.get("text_preview", "")
    return (
        f"검색 상위 근거: {cite}\n"
        f"(LLM 미연결 — Ollama 설치 후 `python -m src.chat_local \"질문\"` 재실행)\n"
        f"미리보기: {preview}"
    )


def format_sources(hits: list[dict], n: int = 3) -> str:
    """LLM이 인용을 빠뜨려도 검색 근거를 항상 붙인다(소형 모델 대비)."""
    lines = ["### 근거 문서 (검색 상위)"]
    for h in hits[:n]:
        lines.append(
            f"- [{h['doc_no']} · {h['title']} · {h.get('article_no','')} · {h.get('page','')}]"
        )
    return "\n".join(lines)


def answer(query: str, *, mode: str = "hybrid", model: str = "qwen2.5:3b") -> str:
    searcher = HybridSearcher()
    finance = detect_finance(query, None)
    hits = searcher.search(query, mode=mode, include_finance=finance, top_k=8)
    by_id = searcher.chunks_by_id()
    if not hits:
        return "문서에서 찾지 못함"
    ctx = format_context(hits, by_id)
    user = f"{SYSTEM_PROMPT}\n\n## 질문\n{query}\n\n## 검색 청크\n{ctx}\n\n## 답변"
    if ollama_available():
        return generate_ollama(model, user) + "\n\n" + format_sources(hits)
    return draft_without_llm(query, [{**h, "text_preview": by_id[h["chunk_id"]].get("text", "")[:120]} for h in hits])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("query", nargs="?", default="")
    parser.add_argument("--model", default="qwen2.5:3b")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if not args.query:
        parser.error("query required")
    text = answer(args.query, model=args.model)
    if args.json:
        print(json.dumps({"query": args.query, "answer": text}, ensure_ascii=False))
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())