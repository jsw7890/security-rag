# 정보보호 RAG

한국 공식 정보보호 문서 **40종**을 로컬에서 **하이브리드 검색**(bge-m3 + Kiwi BM25 + RRF)하는 프로젝트다.

- 규칙 정본: `data/guide/00_클로드_RAG_시작가이드_v2_Claude.md`
- 실행 계획: `data/guide/01_정보보호_RAG_구축계획_Claude.md` (다를 때는 가이드 우선)

원본 PDF·전사본·가이드·`out/` 색인은 **Git에 올리지 않는다**. PDF는 구글 드라이브 `정보보호` → `data/pdf/`에 둔다.

## 현재 상태 (Phase 6 기준)

| Phase | 상태 | 보고서 |
|-------|------|--------|
| 0 준비 | 통과 (PDF 40/40) | `reports/phase0_final_verification_Cursor.md` |
| 1 레지스트리 | 통과 | `out/registry/doc_registry.json` |
| 2 추출·OCR | 조건부 통과 | `reports/phase2_*` |
| 3 청킹 | 통과 | `reports/phase3_chunks_Cursor.md` |
| 4 임베딩 | Chroma + BM25 **5721** 청크 | `reports/phase4_index_Cursor.md` |
| 5–7 검색·일반화 | **튜닝 종료** · 홀드아웃 **Q 4/6** (`621a413`) | `reports/phase7_final_Cursor.md` |

## 설치

Python **3.11+** 권장 (3.12 동작 확인).

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

**Tesseract 5 + `kor`** (33번 외 CONTENT_IMAGE OCR에 사용):

```bash
tesseract --version
tesseract --list-langs    # kor 포함 확인
```

첫 하이브리드 검색 시 **Hugging Face에서 `BAAI/bge-m3`** 가 내려받아진다(약 2GB).

## 폴더 구조

```
config.yaml           경로, 청크·모델 설정
data/guide/           가이드·계획서
data/ref_md/          목록·의무표 (색인 제외)
data/pdf/             PDF 40종 (Git 제외)
data/transcribed/     20번 전사본
src/                  registry, extract, chunk_*, build_index, search, evaluate
scripts/              단계별 배치·검증
tests/eval_questions.yaml   가이드 5장 검증 6문항
out/
  registry/           doc_registry.json
  pages/              쪽별 텍스트
  chunks/chunks.jsonl 원본 청크 (색인 원천)
  index/chroma/       ChromaDB
  index/bm25.pkl      Kiwi BM25
reports/              단계 보고 (Git 커밋 대상)
web/                  (선택) Next.js UI
```

## 파이프라인 실행 순서

PDF 40종이 `data/pdf/`에 있을 때:

```bash
.venv/bin/python -m src.registry --write
.venv/bin/python scripts/phase2_extract_all.py    # 추출
.venv/bin/python scripts/phase3_chunk_all.py      # 청킹 → out/chunks/
.venv/bin/python scripts/phase4_build.py          # 임베딩·BM25 (오래 걸림)
.venv/bin/python scripts/phase4_verify.py         # Chroma=BM25 청크 수 검산
```

### 검색

```bash
.venv/bin/python -m src.search "개인정보 유출 신고 기한" --mode hybrid
.venv/bin/python -m src.search "질문" --mode vector|bm25|hybrid
# 금융 도메인 포함: --finance
```

### 자동 채점

```bash
.venv/bin/python -m src.evaluate
.venv/bin/python scripts/run_phase7_matrix.py /tmp/phase7_matrix.json
# DOC_BOOST ablation: SECURITY_RAG_DISABLE_DOC_BOOST=1 python scripts/run_phase7_matrix.py ...
```

### 로컬 챗봇 (Ollama, 유료 API 없음)

**Windows (1회 셋업 + 실행)**

```powershell
cd <repo-root>
powershell -ExecutionPolicy Bypass -File scripts\setup_local.ps1
powershell -ExecutionPolicy Bypass -File scripts\run_chat.ps1 "개인정보 유출 신고 기한은?"
```

`setup_local.ps1`: venv, `pip install`, Tesseract `kor` 확인, `enrich_search_text` + `phase4_build`.  
`run_chat.ps1`: Ollama·`qwen2.5:3b` 확인 후 `python -m src.chat_local`.

수동 경로: [Ollama for Windows](https://ollama.com/download) → `ollama pull qwen2.5:3b` → `.venv\Scripts\activate` → `python -m src.chat_local "질문"`.

Linux/macOS: README «설치»·«파이프라인» 동일. `ollama` 없으면 **상위 청크·인용 미리보기**만.

3. 답변 규칙: hybrid **상위 8청크**만 근거, `[문서번호 · 문서명 · 조문 · 쪽]` 인용, 없으면 `문서에서 찾지 못함`.

### 조문 표제 재색인 (색인 개선 후)

```bash
.venv/bin/python scripts/enrich_search_text.py
.venv/bin/python scripts/phase4_build.py
```

## 문서 교체·재색인

1. 동일 **`doc_no`** 로 PDF만 교체 (`data/pdf/`).
2. 구버전은 `_구버전` 폴더 등에 보관 (색인 제외).
3. 해당 문서만 추출·청킹 후 **전체 `phase4_build.py` 재실행** (청크 id 일관성).
4. `scripts/phase4_verify.py`로 개수 일치 확인.

## 웹 UI (선택)

`web/` 에 Next.js 프로젝트가 있으면:

```bash
cd web && npm install && npm run dev
```

(로컬 포트는 `package.json` 참고.)

## 비용

유료 LLM·클라우드 DB 없이 로컬 모델·Chroma만 사용한다. 챗봇·Supabase 이전은 **JSW님 결정** 후 별도 작업(`reports/final_Cursor.md` 참고).