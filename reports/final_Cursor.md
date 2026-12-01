# 최종 보고서 — 정보보호 RAG (Phase 6)

- 갱신: 2026-11-30 (KST)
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

## 2. 검색·평가 점수 (최종 고정)

고정 커밋·설정: `d2a4dc47216192fff41944eef65885a266c730fe` (`reports/phase7_generalize_Cursor.md`).

| 세트 | hybrid top3 (boost ON) | boost OFF | 비고 |
|------|------------------------|-----------|------|
| 가이드 검증 6문항 | **6/6** | 4/6 | 개발·회귀 |
| H1~H5 | **5/5** | 5/5 | **개발용** |
| N1~N5 | **5/5** | 5/5 | **개발용(오염)** |
| M1~M5 | **5/5** | 5/5 | **개발용(#15~)** |
| **P1~P5 (홀드아웃)** | **3/5** | 3/5 | **일반화 판단 기준** — P1·P4 X |

**일반화 성능 판단 (#15)**

- 검증·N·M 점수는 **과대평가** 가능 — **P 3/5**가 운영 홀드아웃.
- **조문 표제·동의어·위탁/국외 RRF**로 M3·M5는 개발 세트에서 회복; P는 **수집 고지(제15)·이동형 영상(제25조의2)** 미달.
- DOC_BOOST OFF 시 검증 6만 −2 → 숫자·ISMS 부스트 과적합 위험 잔존.

**과적합 주의 (독립 검수 #13)**

- `DOC_BOOST_RULES` 4규칙 중 3규칙은 검증 Q1~Q3·Q6과 **숫자·문구 중복** 가능 (`72시간`, `100만`, ISMS 의무).
- `query_replacements.json` 신규 11키 중 H2/H3·**N 겨냥** 다수 — M 문항 키워드는 **사전·부스트에 없음** (`phase5_holdout_M_Cursor.md`).
- `cef5d23`에서 **`DOC_BOOST` 전부 OFF** 토글·환경변수 **없음** — 동일 커밋 ablation **미실시**.

재현:

```bash
.venv/bin/python scripts/run_phase5_improve_eval.py /tmp/phase5_improve.json
```

## 3. 주요 구현 산출물

| 영역 | 파일 |
|------|------|
| 청킹 | `src/chunk_law.py`, `chunk_item.py`, `chunk_guide.py` |
| 색인 | `src/build_index.py`, `scripts/phase4_build.py` |
| 검색 | `src/search.py` — RRF, `legal_colloquial.json`, `search_text` 색인, `chat_local.py` |
| 평가 | `src/evaluate.py`, `tests/eval_questions.yaml` |
| 설정 | `config.yaml` |

## 4. 계획서 대비 변경

| 항목 | 계획 | 실제 |
|------|------|------|
| OCR | 33번만 | 33번 + **CONTENT_IMAGE 56쪽** (14개 문서, `final` §1·`phase2_extract_Cursor.md`) |
| `page_label` | 있으면 사용 | **01·06·15** 등 **0%** — 물리 쪽만 |
| ISMS 11번 | 101 항목 | `chunk_item` 정규식 수정 후 **101/101** |
| Phase 5 튜닝 | 가이드 4.3 최소 | 검증 6 전용 부스트 **삭제**, 일반 의무형 rerank **추가** (`phase5_improve_Cursor.md`) |

## 5. 남은 문제·리스크

1. **과적합 위험**: 숫자·기한 `DOC_BOOST_RULES` 4규칙 + 구어 치환 일부가 검증·홀드아웃과 의미 중복 — `phase6_audit13_Cursor.md`.
2. **rank1 vs top3**: 복수 기대 근거 질문은 rank1 O·top3 X 가능 (채점 정의상 정상).
3. **청크**: 조문 ①② 합체·긴 가이드 분할 — 일부 질문에서 순위 흔들림.
4. **OCR·저문자 쪽**: 간지·별지 분류에 의존 — 드물게 본문 누락 가능성.
5. **Git 미포함**: 새 PC에서는 PDF + `phase4_build` 재실행 필요.

## 6. 다음 단계 (JSW님 결정)

| 옵션 | 설명 |
|------|------|
| **A. 로컬 챗봇** | `src/search` 상위 8청크 + 로컬 Ollama 등으로 답변 생성 (유료 API 없음) |
| **B. Supabase pgvector** | `chunks.jsonl` 이전, 동일 메타 스키마 유지 |
| **C. Cursor Publish** | `web/` UI 공개(비밀·API 키 없음 전제) |
| **D. 유지보수** | 고시 개정 시 `doc_no` 유지 재색인, 치환 사전만 점검 |

**로컬 PC에서 JSW님이 할 일 (최소)**

- Windows: Python venv, Tesseract `kor`, PDF 40종 in `data/pdf/`, `phase4_build.py` 1회
- (선택) Ollama 설치 후 답변 생성 실험

---

## 7. Phase별 보고서 목록

| Phase | 보고서 |
|-------|--------|
| 0 | `phase0_final_verification_Cursor.md` |
| 2 | `phase2_*` |
| 3 | `phase3_chunks_Cursor.md`, `phase3_audit9_precheck.txt` |
| 4 | `phase4_index_Cursor.md` |
| 5–7 | `phase5_*`, `phase6_audit13`, **`phase7_generalize_Cursor.md`** |

**Phase 6 완료**: 본 문서 + `README.md` 갱신.