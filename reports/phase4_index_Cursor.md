# Phase 4 인덱스 (Cursor)

## 요약

| 항목 | 값 |
|------|-----|
| 청크 수 (`chunks.jsonl`) | 5718 → **5721** (#10 ISMS 2.10~2.12 항목 16건 추가) |
| Chroma 컬렉션 | `security_rag_v1` (`out/index/chroma`, cosine, bge-m3 정규화 임베딩) |
| BM25 | `out/index/bm25.pkl` (Kiwi + 보호 토큰) |
| `phase4_build` 소요 | **2823.6 s** (~47.1 min, CPU) |
| `out/index` 디스크 | **115M** (chroma + bm25.pkl + `phase4_progress.json`; bm25.pkl ~19.8 MiB) |
| 검증 | **PASS** |

## 구현

- `scripts/phase4_build.py`: 문서(`doc_no`) 단위 Chroma 적재 + `out/index/phase4_progress.json` 재개
- `src/bm25_kiwi.py`: `제N조의M`, `d.d.d`, `U-NN` 등 BM25 전처리 보호
- `scripts/phase4_verify.py`: 개수 일치, 무작위 5건 Chroma 대조, 보호 토큰 어휘 검사
- `scripts/run_phase4.sh`: 로컬/tmux 일괄 실행용

## 검증 출력 (`scripts/phase4_verify.py`)

```
========================================================================
Phase 4 검증
========================================================================
chunks.jsonl lines	5718
Chroma count	5718	O
BM25 documents	5718	O

무작위 5 chunk_id Chroma 일치:
chunk_id	ext	doc_no	article_no
18-0359	O	18	3. 보안 기술 및 솔루션 용어 설명
31-0095	O	31	제50조의6②
30-0154	O	30	제1조
06-0077	O	06	제26조
19-0244	O	19	8. 상시적으로 불법적인 해킅시도를 방지하고, 이에 대해 모니터링을 실시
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

Phase 5 완료 후 재검증 **PASS** (5721=Chroma=BM25).