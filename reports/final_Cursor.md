# 최종 보고서 — 정보보호 RAG (Phase 6)

- 갱신: 2026-12-01 (KST)
- 실행: Cursor Cloud Agent · 브랜치 `main`

---

## 1. 문서 40종 처리 요약

| 항목 | 결과 |
|------|------|
| PDF 수 | **40/40** (`reports/phase0_final_verification_Cursor.md`) |
| 레지스트리 | `doc_registry.json` 40행, 쪽수 합계 검산 OK |
| 추출 | Phase 2 조건부 통과 — 33번 외 CONTENT_IMAGE **56쪽 OCR** 추가 (계획 예외, `reports/phase2_extract_Cursor.md`) |
| `page_label` | 인쇄 쪽 라벨 **0%** 문서: **01·06·15** 등 다수(가이드·일부 법령). 인용은 `PDF p.{page_number}` (`reports/phase2_extract_Cursor.md` 표) |
| 청킹 | **5,721** 청크 (`out/chunks/chunks.jsonl`) |
| ISMS-P 11번 | 항목 **101/101** (`chunk_item` `\d+\.\d+\.\d+` 수정) |
| 색인 | Chroma `security_rag_v1` + Kiwi BM25, 개수 **일치** |

## 2. 검색·평가 점수 (최종 고정 · 튜닝 종료)

고정 커밋: **`621a413152e1f9cfa7503c807100fadcfc40ba16`** (`reports/phase7_final_Cursor.md`).  
이전 스냅샷: `d2a4dc4` — 주제별 표제 RRF·DOC_BOOST·구어 23키 (과적합 위험).

| 세트 | hybrid top3 (boost ON) | boost OFF | 비고 |
|------|------------------------|-----------|------|
| 가이드 검증 6문항 | **2/6** | 2/6 | 개발·회귀 (DOC_BOOST 제거 영향) |
| H1~H5 | 3/5 | 3/5 | **개발용** |
| N1~N5 | 5/5 | 5/5 | **개발용(오염)** |
| M1~M5 | 4/5 | 4/5 | **개발용** — M5 X (국외이전) |
| P1~P5 | 3/5 | 3/5 | **개발용(#16~)** — P1·P4 X |
| **Q1~Q6** | **4/6** | 4/6 | **홀드아웃 · 일반화 판단 기준** — Q5·Q6 X |

**일반화 성능 판단 (#16)**

- **Q 4/6**이 최종 홀드아웃. P·M·N·검증 6은 튜닝·회귀 모니터용만 사용.
- 질문↔조문 표제 유사도만으로 위탁·국외 특화 규칙 대체 — M5 회복 실패, 검증 6은 6/6→2/6으로 하락(정직한 일반화 비용).
- `DOC_BOOST_RULES` **빈 목록** — ON/OFF ablation 무의미(동일 점수).

재현:

```bash
.venv/bin/python scripts/run_phase7_matrix.py /tmp/phase7_matrix.json
```

## 3. 주요 구현 산출물

| 영역 | 파일 |
|------|------|
| 청킹 | `src/chunk_law.py`, `chunk_item.py`, `chunk_guide.py` |
| 색인 | `src/build_index.py`, `scripts/phase4_build.py` |
| 검색 | `src/search.py` — RRF, 표제 유사도, `legal_colloquial.json`(2키), `search_text`, `chat_local.py` |
| 평가 | `src/evaluate.py`, `tests/eval_questions.yaml` |
| 설정 | `config.yaml` |

## 4. 계획서 대비 변경

| 항목 | 계획 | 실제 |
|------|------|------|
| OCR | 33번만 | 33번 + **CONTENT_IMAGE 56쪽** (14개 문서, `final` §1·`phase2_extract_Cursor.md`) |
| `page_label` | 있으면 사용 | **01·06·15** 등 **0%** — 물리 쪽만 |
| ISMS 11번 | 101 항목 | `chunk_item` 정규식 수정 후 **101/101** |
| Phase 5 튜닝 | 가이드 4.3 최소 | 검증 6 전용 부스트 **삭제**, 일반 의무형 rerank **추가** (`phase5_improve_Cursor.md`) |

## 5. 남은 문제·리스크 (검색 튜닝 종료 — 향후 과제만)

1. **Q5·Q6**: 29 제39조(손해배상)·10 제4조(내부 관리계획) — 시행령 동음이의·「손해배상」 토큰 혼동.
2. **검증 3·4·5·6·H4·H5·P1·P4·M5**: 개발 세트 미달 — 가이드 항목번호·ISMS·암호표·국외이전 등.
3. **`query_replacements.json`**: H/N 오염 가능 — 별도 감사 권장(미실시).
4. **rank1 vs top3**: 복수 기대 근거 질문은 rank1 O·top3 X 가능.
5. **Git 미포함**: 새 PC — PDF + `enrich_search_text` + `phase4_build` (`scripts/setup_local.ps1` on Windows).

## 6. 다음 단계 (JSW님 결정)

| 옵션 | 설명 |
|------|------|
| **A. 로컬 챗봇** | `src/search` 상위 8청크 + 로컬 Ollama 등으로 답변 생성 (유료 API 없음) |
| **B. Supabase pgvector** | `chunks.jsonl` 이전, 동일 메타 스키마 유지 |
| **C. Cursor Publish** | `web/` UI 공개(비밀·API 키 없음 전제) |
| **D. 유지보수** | 고시 개정 시 `doc_no` 유지 재색인, 치환 사전만 점검 |

**로컬 PC에서 JSW님이 할 일 (최소)**

- Windows: `powershell -ExecutionPolicy Bypass -File scripts\setup_local.ps1` → `scripts\run_chat.ps1 "질문"`
- 또는 README 수동 절차 (venv, Tesseract `kor`, PDF 40종, `enrich_search_text` + `phase4_build`)
- Ollama + `qwen2.5:3b` (없으면 상위 청크 미리보기만)

---

## 7. Phase별 보고서 목록

| Phase | 보고서 |
|-------|--------|
| 0 | `phase0_final_verification_Cursor.md` |
| 2 | `phase2_*` |
| 3 | `phase3_chunks_Cursor.md`, `phase3_audit9_precheck.txt` |
| 4 | `phase4_index_Cursor.md` |
| 5–7 | `phase5_*`, `phase6_audit13`, `phase7_generalize_Cursor.md`, **`phase7_final_Cursor.md`** |

**Phase 7 검색 튜닝 종료**: `621a413` 고정, 본 문서 + `README.md` 갱신.