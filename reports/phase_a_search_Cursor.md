# Phase A 검색 1라운드 보고 (Cursor)

**일시**: 2026-12-02 (KST)  
**GitHub 정본 기준**: `jsw7890/security-rag` `main` (동기화 전 VM `0eb24d7`)  
**지시**: #23-A — ablation 후 동결·커밋·보고 후 **B/C 미진행**

## HEAD (작업 종료 시 VM)

- VM `origin/main`: **`bf3ea44`** (`feat(search): Phase A freeze — title-field RRF default on`)
- GitHub `jsw7890/security-rag` main: push 실패(HTTPS 자격 없음) — 로컬/Origin만 반영
- `reports/phase_a_ablation.json` / `.md`: 8개 설정 전체 질문 40건 평가

## 채택 설정 (동결)

| 항목 | 값 | 근거 |
|------|-----|------|
| 하이브리드 + RRF | 유지 | 기준선 |
| **제목필드 bge-m3 RRF** (`SECURITY_RAG_TITLE_EMB_RRF`) | **기본 ON** (`=0`으로만 끔) | 23→29 top1, MRR 0.65→0.82 |
| 수동 쿼리 치환 | ON | `hybrid_no_manual`이 동일·소폭 악화 |
| 자동 렉시콘 (`SECURITY_RAG_AUTO_LEXICON`) | **OFF** | 5/40 top1 — 채택 안 함 |
| 로컬 cross-encoder rerank | **기본 OFF** | +1~2 top1 대비 3~6× 지연; title_emb 단독이 더 나음 |
| ④ parent context 임베딩 | **미적용** | 재색인 필요 → B 이후 검토 |
| DOC_BOOST / 주제별 규칙 | 금지 유지 (#16) | |

**로컬 rerank 옵션** (필요 시): `SECURITY_RAG_RERANK_CANDIDATES=20|40` + `RerankSearcher` (`src/rerank.py`).

## Ablation 요약 (합계 40문항)

| config | top1 | top3 | MRR | sec |
|--------|------|------|-----|-----|
| baseline_hybrid (title_emb off) | 23/40 | 29/40 | 0.654 | 31 |
| **hybrid_title_emb** | **29/40** | **33/40** | **0.819** | 111 |
| hybrid_auto_lexicon | 5/40 | 18/40 | 0.284 | 71 |
| hybrid_no_manual | 22/40 | 29/40 | 0.642 | 20 |
| hybrid_title_auto | 10/40 | 19/40 | 0.426 | 164 |
| rerank20 / rerank40 | 24/40 | 32/40 | 0.732 | 280–307 |
| title_emb_rerank20 | 22/40 | 32/40 | 0.708 | 387 |

세트: eval_6, H, N, M, P, Q, **R**(비공개·튜닝 금지) — 모두 개발용 표기.

`hybrid_title_emb` 세트별: eval_6 **4/6** top1, Q **4/6**, R **5/8** (baseline R과 동점).

상세 JSON: `reports/phase_a_ablation.json`.

## 웹·Worker 이식 메모

| 로컬 기능 | Worker/B 단계 |
|-----------|----------------|
| bge-m3 질·제목 코사인 RRF | Workers AI 또는 사전 계산 벡터 + Supabase pgvector |
| Kiwi BM25 | B: pgvector + FTS/역색인 |
| cross-encoder rerank | `@cf/baai/bge-reranker-base` (VM에 CF 자격 없어 A에서 스킵, `workers_ai_rerank_compare.json`) |

## C단계 참고만 (#23-추가2) — **이번 커밋에서 미구현**

- Worker 이름 `security-rag`, URL `https://security-rag.hiteal.workers.dev` (임시 페이지)
- 대시보드: `SUPABASE_URL`(var), `SUPABASE_SERVICE_ROLE_KEY`(secret)
- 향후 `web/wrangler.toml`: `name`, `[vars] SUPABASE_URL`, `[ai] binding = "AI"`, cron만 — **비밀은 wrangler에 넣지 않음**
- Workers Builds 루트 `web` — JSW님이 C 코드 준비 후 연결

## 버그·재실행

- `run_phase_a_ablation.py`: config 간 env **누적** 버그 → `ABLATION_KEYS` pop 후 재실행 완료
- `search.py` title pool 80→48

## B 시작 전 체크리스트 (다음 승인 시)

1. Cursor/VM Secrets: `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` (값 출력 금지, set/unset만 확인)
2. pgvector 스키마·업로드 파이프
3. index-data(`index_parts_tiny`)와 청크 메타 정합

## push

`git push github main` — VM GitHub HTTPS 자격 없으면 실패 보고(로컬 커밋은 유지).