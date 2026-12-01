# Phase 4 인덱스 (Cursor)

## 요약

| 항목 | 값 |
|------|-----|
| 청크 수 (`chunks.jsonl`) | 5718 → **5721** (#10 ISMS 2.10~2.12 항목 16건 추가) |
| Chroma 컬렉션 | `security_rag_v1` (`out/index/chroma`, cosine, bge-m3 정규화 임베딩) |
| BM25 | `out/index/bm25.pkl` (Kiwi + 보호 토큰) |
| `phase4_build` 소요 | **2823.6 s** (~47.1 min, CPU) |
| `out/index` 디스크 | **115M** (chroma + bm25.pkl + `phase4_progress.json`; bm25.pkl ~19.8 MiB) |
| 검증 | **PASS** (5721=Chroma=BM25) |

## 구현

- `scripts/phase4_build.py`: 문서(`doc_no`) 단위 Chroma 적재 + `out/index/phase4_progress.json` 재개
- `src/bm25_kiwi.py`: `제N조의M`, `d.d.d`, `U-NN` 등 BM25 전처리 보호
- `scripts/phase4_verify.py`: 개수 일치, 무작위 5건 Chroma text·메타데이터 대조, 보호 토큰 어휘 검사
- `scripts/run_phase4.sh`: 로컬/tmux 일괄 실행용

## 검증 출력 (`scripts/phase4_verify.py`)

```
========================================================================
Phase 4 검증
========================================================================
chunks.jsonl lines	5721
Chroma count	5721	O
BM25 documents	5721	O

무작위 5 chunk_id Chroma 조회 text·메타데이터 일치:
chunk_id	text	meta_doc_no	meta_article	page
06-0035	O	06	2. 주요 개인정보 처리 표시…	pn=7
  text_head: [06] 개인정보 처리방침 작성지침 / 2. 주요 개인정보 처리 표시…
35-0075	O	35	제54조의3②	pn=22
sample_match	O

BM25 보호 토큰 존재(전 코퍼스 합집합):
제6조의2	O
2.5.1	O
U-15	O

종합 판정: PASS
```

## 지시 #9 사전 확인 (요지)

- item 코드: 체크리스트 문서별 **content 기준 누락 없음** (TOC 스텁만 스킵). 상세: `reports/phase3_audit9_precheck.txt`
- 40·41·42 별표 md=0: 부칙 참조·서술형 별표·공백연속 본문 → `find_tables` 0. 동 파일 참조.

---

**Phase 6 대기** (`out/`·`data/`·인덱스는 git 미포함).