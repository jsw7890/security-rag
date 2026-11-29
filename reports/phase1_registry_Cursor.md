# Phase 1 레지스트리 보고서

- 작성: Cursor
- 일자: 2026-11-29
- 판정: **미통과**
- 다음 단계: Phase 2 미시작

## 수행 내용

1. `src/registry.py` — 가이드 v2 **3.2 표**를 파싱해 `out/registry/doc_registry.json` 생성
2. 검산: 행 40, `doc_no` 중복 0, 쪽수 합 **5,796**
3. 보유 33개 PDF에 대해 PyMuPDF `page_count`와 표 쪽수 대조 → **불일치 0**

## 미통과 원인

`data/pdf/`에 다음 **7개 파일 없음** (Phase 0과 동일):

- 05, 06, 13, 15, 23, 28, 33번 PDF

표 외 PDF, 쪽수 불일치는 없음.

## 20번

`index_source`: `data/transcribed/20_암호_알고리즘_및_키_길이_이용_안내서_2018_전사본_Claude.md` (json에 반영됨)

## 재실행

```bash
.venv/bin/python -m src.registry --write
```

종료 코드 0이면 Phase 1 통과 기준 충족.