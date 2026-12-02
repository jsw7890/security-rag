#!/usr/bin/env python3
"""정보보호 RAG 웹 챗봇 (로컬 전용, 추가 패키지 없음).

실행:  .venv\\Scripts\\python.exe webapp\\server.py   →  http://127.0.0.1:8765
- /api/search : 하이브리드(+재정렬) 검색 결과(근거 목록)
- /api/answer : 검색 근거로 로컬 Ollama 답변 생성 + 근거 상위 3건 첨부
유료 API 없음. 기본 바인딩 127.0.0.1(이 PC에서만 접속).
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.chat_local import SYSTEM_PROMPT, format_context, format_sources  # noqa: E402
from src.search import HybridSearcher, detect_finance  # noqa: E402

HOST = os.environ.get("RAG_WEB_HOST", "127.0.0.1")
PORT = int(os.environ.get("RAG_WEB_PORT", "8765"))
OLLAMA = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
DEFAULT_MODEL = os.environ.get("RAG_WEB_MODEL", "exaone3.5:2.4b")
STATIC = Path(__file__).resolve().parent / "static"

_lock = threading.Lock()
_searchers: dict[str, HybridSearcher] = {}


def get_searcher(rerank: bool) -> HybridSearcher:
    key = "rerank" if rerank else "hybrid"
    with _lock:
        if key not in _searchers:
            if rerank:
                from src.rerank import RerankSearcher

                _searchers[key] = RerankSearcher()
            else:
                _searchers[key] = HybridSearcher()
        return _searchers[key]


def do_search(query: str, rerank: bool, top_k: int = 8) -> tuple[list[dict], dict]:
    s = get_searcher(rerank)
    finance = detect_finance(query, None)
    hits = s.search(query, mode="hybrid", include_finance=finance, top_k=top_k)
    return hits, s.chunks_by_id()


def ollama_models() -> list[str]:
    try:
        with urllib.request.urlopen(f"{OLLAMA}/api/tags", timeout=3) as r:
            data = json.load(r)
        return [m["name"] for m in data.get("models", []) if "bge" not in m["name"]]
    except Exception:
        return []


def ollama_generate(model: str, prompt: str) -> str:
    body = json.dumps(
        {"model": model, "prompt": prompt, "stream": False, "options": {"temperature": 0.1}}
    ).encode("utf-8")
    req = urllib.request.Request(
        f"{OLLAMA}/api/generate", data=body, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.load(r).get("response", "").strip()


class Handler(BaseHTTPRequestHandler):
    def _json(self, obj, code: int = 200) -> None:
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, fmt, *args):  # 조용히
        pass

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            raw = (STATIC / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        elif self.path == "/api/models":
            self._json({"models": ollama_models(), "default": DEFAULT_MODEL})
        else:
            self._json({"error": "not found"}, 404)

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length", "0"))
            req = json.loads(self.rfile.read(n) or b"{}")
            query = (req.get("query") or "").strip()
            rerank = bool(req.get("rerank", True))
            if not query:
                return self._json({"error": "질문을 입력하세요"}, 400)
            t = time.time()
            hits, by_id = do_search(query, rerank)
            if self.path == "/api/search":
                for h in hits:
                    c = by_id.get(h["chunk_id"], {})
                    h["snippet"] = (c.get("text") or "")[:400]
                return self._json({"hits": hits, "sec": round(time.time() - t, 1)})
            if self.path == "/api/answer":
                if not hits:
                    return self._json({"answer": "문서에서 찾지 못함", "sec": 0})
                model = req.get("model") or DEFAULT_MODEL
                ctx = format_context(hits, by_id)
                prompt = f"{SYSTEM_PROMPT}\n\n## 질문\n{query}\n\n## 검색 청크\n{ctx}\n\n## 답변"
                try:
                    text = ollama_generate(model, prompt)
                except Exception as e:  # Ollama 미실행 등
                    text = f"(로컬 AI 연결 실패: {e}) — 위 근거 문서를 참고하세요."
                return self._json(
                    {"answer": text + "\n\n" + format_sources(hits), "model": model, "sec": round(time.time() - t, 1)}
                )
            return self._json({"error": "not found"}, 404)
        except Exception as e:
            return self._json({"error": str(e)}, 500)


def main() -> int:
    print("검색 모델 준비 중...(처음 1회 1~2분)")
    get_searcher(True).search("개인정보 유출 통지", top_k=3)
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"정보보호 RAG 웹 챗봇: http://{HOST}:{PORT}  (종료: Ctrl+C)")
    srv.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())