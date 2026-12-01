# Phase 2 착수 계획 (구현 전 승인용)

- 작성: Cursor · 2026-11-29
- 근거: `01_정보보호_RAG_구축계획_Claude.md` Phase 2, 가이드 v2 8.2

## 목표

39종 PDF(20번 제외)에서 쪽별 텍스트를 추출·정리해 `out/pages/{doc_no}.jsonl`을 만들고, 33번 빈 쪽만 OCR한다.

## 입력

| 입력 | 경로 | 개수 |
|------|------|------|
| PDF | `data/pdf/*.pdf` | 39 (doc 20은 전사본만) |
| 레지스트리 | `out/registry/doc_registry.json` | 40행 (20번 `index_source` 참조) |
| 전사본 | `data/transcribed/20_…_전사본_Claude.md` | Phase 2 추출 대상 아님 |
| 설정 | `config.yaml` | 경로·DPI·OCR 언어 |
| Tesseract | 시스템 `kor` (+ eng) | VM 확인됨 |

## 산출물

| 산출물 | 경로 | 스키마/내용 |
|--------|------|-------------|
| 쪽별 텍스트 | `out/pages/{doc_no}.jsonl` | `page_number`, `page_label`, `text`, `char_count`, `ocr` |
| Phase 2 보고 | `reports/phase2_extract_Cursor.md` | 빈 쪽 목록, 11번 정리 샘플 3쪽, skip 구간, OCR 통계 |
| (신규 코드) | `src/extract.py` | 레지스트리 순회, PyMuPDF 추출, 정리·OCR 훅 |

## 처리 규칙 (요약)

1. **추출**: PyMuPDF `get_text()` + `page_label` (있으면 사용, 없으면 하단 숫자 시도, 실패 시 빈 값·추정 금지).
2. **빈 쪽**: `char_count < 20` → 리포트. **33번만** 300dpi 렌더 + `tesseract -l kor+eng --psm 6`, `ocr=true`.
3. **이상**: 33 외 문서에서 빈 쪽 >5 → **중단·보고**.
4. **정리**: 법제처 머리/꼬리 제거; **11번** 세로 탭 한 글자 제거(샘플 3쪽 전후); 목차·표지 등 `skip=true` + 범위 기록.

## 검증 기준 (통과 시 Phase 3)

| # | 기준 | 확인 방법 |
|---|------|-----------|
| 1 | 39개 `out/pages/{doc_no}.jsonl` 존재·비어 있지 않음 | 파일 존재 + 라인 수 ≈ registry `pages` |
| 2 | 빈 쪽은 **33번 OCR 처리 쪽만** (가이드: 약 11쪽) | `char_count`·`ocr` 집계 |
| 3 | 11번 PDF 91쪽(2.5.1) 정리 후 세로 탭 글자 없음 | 리포트 샘플 + 스크립트 grep |
| 4 | 20번은 `out/pages/20.jsonl` 생성하지 않음(전사본은 Phase 3 `chunk_guide`) | 파일 부재 또는 스킵 문서화 |

## 구현 순서 (승인 후)

1. `src/extract.py` 골격 + CLI (`python -m src.extract --all` / `--doc 33`).
2. 단일 문서(33) 파일럿 → OCR·빈 쪽 검증.
3. 전량 배치 + `reports/phase2_extract_Cursor.md`.
4. 통과 실패 시 다음 Phase 미진행.

## 리스크

- 33번 612쪽 OCR: 시간·디스크(렌더 캐시). 배치·재개 체크포인트 검토.
- 11번 정리 규칙: 휴리스틱 오탐 가능 → 샘플 3쪽을 보고서에 필수 첨부.

## 승인 요청

Phase 2 **코드·추출 실행은 이 문서 승인 후** 시작한다.