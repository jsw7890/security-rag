# Phase 3 착수 계획 (청킹 — 구현 전 승인용)

- 작성: Cursor · 2026-11-29
- 근거: 가이드 v2 §3.3·§4.1, `01_정보보호_RAG_구축계획_Claude.md` Phase 3
- 입력 전제: Phase 2 **통과** (`reports/phase2_extract_Cursor.md`)

## 목표

`out/chunks/chunks.jsonl`에 가이드 **4.1 스키마** 전 필드를 채운 청크를 생성한다. 유형별 스크립트: `chunk_law.py` / `chunk_item.py` / `chunk_guide.py`.

## 공통 입력·출력

| 구분 | 경로 |
|------|------|
| 레지스트리 | `out/registry/doc_registry.json` |
| 쪽 텍스트 | `out/pages/{doc_no}.jsonl` (`skip=true` 제외) |
| 20번 본문 | `data/transcribed/20_…_전사본_Claude.md` |
| 출력 | `out/chunks/chunks.jsonl` |
| 보고 | `reports/phase3_chunk_Cursor.md` |

### 필수 필드 (4.1)

`chunk_id`, `doc_no`, `title`, `domain`(array), `doc_type`, `source_priority`, `target_stage`, `source_file`, `page_number`, `page_label`, `section_path`, `article_no`, `chunk_type`, `effective_date`(선택), `last_amended`(선택), `publisher`(선택), `related_law`(선택), `note`(선택), `tokens`(선택)

Chroma용 추가: `is_finance`, `domain_str` (계획서).

---

## ① 법령형 — `chunk_law.py` (13종: 표 ① 유형)

**대상 doc_no**: 09·10·29~31·35~42 등 레지스트리 `type=①`.

### 정규식·경계

| 용도 | 패턴 |
|------|------|
| 조문 시작 | `제\d+조(의\d+)?\s*\(` |
| 항 | `①|②|…|⑮` (유니코드 원문자) |
| 호 | `\d+\.` |
| 목 | `[가-힣]\.` |
| 별표 | `\[별표\s*[\d의]+` |

### 청킹 규칙

- 기본 **조문 1개 = 1청크**; 800토큰보다 **조문 경계 우선**.
- 장조문(제15조 등)은 항 단위 분할 가능하나 청크 머리에 `제15조(…) ①` **반복 prepend**.
- 별표: `chunk_type=annex`, `article_no="[별표 1의4]"`, 긴 별표는 행 그룹 분할 + 머리행 반복.
- 부칙: `section_path="부칙"`.
- `last_amended`: 조문 끝 `<개정 YYYY. M. D.>` 중 최신 날짜 추출(없으면 null).

### 예외·메타

| 문서 | 처리 |
|------|------|
| 29·31 | `note="부칙 일부 누락"` |
| 35 | 시행일 혼재 → 조항별 `effective_date` (가이드 3.4) |
| 39 | `note="타법개정, 보안 조항 실질 변경 없음"` |
| 40·41 | `related_docs` 또는 `note`로 짝 검색 유도 |

### 통과 확인

- ① 문서 수 = 청크에 등장한 `doc_no` 집합 크기.
- 임의 5청크: `article_no`가 조문/별표 패턴과 일치, 본문 중간 조문 단절 없음(조문 시작 문자열이 청크 시작 근처에 존재).
- `tests/eval_questions.yaml` 법령 질문(조문 번호)에 대해 `chunk_id` 검색 시 해당 `article_no` 포함 청크 존재(Phase 5 전 수동/스크립트 grep).

---

## ② 체크리스트형 — `chunk_item.py`

**대상**: 04·11·16·17·22·28·33 (`type=②`).

### 항목 코드 정규식

| 문서 | 패턴 |
|------|------|
| 11 ISMS-P | `\d\.\d\.\d` (예 `2.5.1`), 영역 1~3 장 제목 |
| 16 | `A-\d{1,3}`, `P-\d{1,2}` |
| 17 | `U-\d`, `W-\d`, `C-\d`, `N-\d`, `D-\d`, `S-\d`, `PC-\d`, `HV-\d`, `CA-\d` |
| 33 | 항목 + `CWE-\d+` (있으면) |

### 청킹 규칙

- **항목 1개 = 1청크**.
- 머리 prepend: `[{doc_no}] {코드} {제목} / 상위 절` (예 `[11] 2.5.1 사용자 계정 관리 / 2.5 인증 및 권한관리`).
- 분할 시에도 **코드·제목·판단기준(양호/취약)** 본문을 모든 하위 청크에 복제.
- `related_law`: 「관련 법규」블록 파싱 → array.

### 예외

- **11번**: Phase 2에서 정리된 `out/pages/11.jsonl` 사용, `page_label` 비어 있으면 null 유지(추정 금지).
- **33번**: OCR 쪽은 `note`에 `ocr=true` 출처 표시 가능.

### 통과 확인

- doc 11에서 `article_no`=`2.5.1` 청크 1건 이상, 본문에 `판단` 또는 `인증기준` 포함.
- 17번 `U-` 코드 청크 수 > 0 (표 전체 항목은 리포트에 기대 개수 대조).
- 항목 코드 중복 청크 0건(동일 doc+article_no+page).

---

## ③ 안내서형 — `chunk_guide.py`

**대상**: 나머지 `type=③` + **20번 전사본**.

### 청킹·토큰

- **800~1,200 토큰**, **150~200 토큰 오버랩** (bge-m3/XLM-RoBERTa 토크나이저로 계측).
- **절 경계 우선** 분할; `section_path` = `장 > 절 > 소절` (최대 3단).
- **13번**: `section_path` 맨 앞에 `본권` / `별권` 구분(페이지 범위 또는 본문 키워드로 판별, 추정 시 리포트에 근거 쪽번호).

### 20번 전사본

- 소스: `data/transcribed/20_….md`, `source_file`은 원본 PDF 파일명.
- `note="Claude 이미지 판독 전사본"`.
- `[p.NN]` → `page_number` (PDF=인쇄 동일).
- OCR·`out/pages/20.jsonl` **사용 안 함**.

### 예외

- 표: 작으면 문단 청크에 포함, 크면 표 단독 1청크.
- 그림: 캡션만, 그림 속 OCR 금지.

### 통과 확인

- `chunks.jsonl`에서 doc 20 청크 ≥ 1, `보안강도`·`AES-128`·`SEED`·`ARIA` 문자열 grep 성공.
- ③ 문서 청크 `tokens` 분포: 대다수 800~1,200 (리포트 히스토그램).
- `skip=true` 쪽 기원 텍스트 미포함.

---

## 실행 순서 (승인 후)

1. 토크나이저 유틸 (`config.yaml` embedding 모델).
2. `chunk_law.py` → ① 전량 → spot check.
3. `chunk_item.py` → ② 전량.
4. `chunk_guide.py` → ③ + 20.
5. `chunks.jsonl` 병합·`chunk_id` 고유 검증.
6. `reports/phase3_chunk_Cursor.md` + 통과 기준 표 O/X.

## 중단 조건

- 조문/항목 경계 파싱 실패율이 특정 문서에서 >10% (리포트 후 중단).
- 유료 API·외부 LLM 필요 시 중단.
- 20번 전사본 필드 누락.

---

**Phase 3 코드·실행은 이 문서 승인 후 시작.**