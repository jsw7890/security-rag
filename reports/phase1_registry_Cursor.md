# Phase 1 레지스트리 보고서

- 작성: Cursor
- 일자: 2026-11-29
- 판정: **통과**
- 다음 단계: Phase 2 착수 **승인 대기** (구현 전 착수 계획만 `reports/phase2_kickoff_plan_Cursor.md`)

## 수행 내용

1. `src/registry.py` — 가이드 v2 **3.2 표** → `out/registry/doc_registry.json`
2. 검산: 행 **40**, `doc_no` 중복 **0**, 쪽수 합 **5,796**
3. `data/pdf` 40개 파일명 100% 일치
4. PyMuPDF `page_count` vs 표 → **불일치 0**

## `src.registry --write` 출력

```json
{
  "ok": true,
  "issues": [],
  "missing_files": [],
  "extra_files": [],
  "page_mismatches": [],
  "page_sum": 5796,
  "row_count": 40
}
```

## 20번

`index_source`: `data/transcribed/20_암호_알고리즘_및_키_길이_이용_안내서_2018_전사본_Claude.md`

## 재실행

```bash
.venv/bin/python -m src.registry --write
```

종료 코드 0 — Phase 1 통과 기준 충족.