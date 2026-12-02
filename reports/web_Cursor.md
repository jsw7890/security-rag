# C단계 웹·Worker 보고 (Cursor)

## 배포

- **직접 `wrangler deploy` 하지 않음** (지시 준수)
- Worker 이름: `security-rag` (`web/wrangler.toml`)
- 빌드 루트: `web` — Workers Builds 연결은 JSW님

## wrangler.toml (비밀 없음)

- `[vars] SUPABASE_URL` (공개 URL만)
- `[ai] binding = "AI"`
- `[[triggers.crons]]` — UTC 18:00 = KST 03:00 Supabase keepalive ping
- 대시보드 비밀(등록 필요): `SUPABASE_SERVICE_ROLE_KEY`, `EVAL_API_TOKEN`, KV namespace id(`RATE_KV`)

## API

| 경로 | 설명 |
|------|------|
| `POST /api/chat` | Workers AI bge-m3 → `rag.hybrid_search` → (옵션) bge-reranker-base → LLM |
| `POST /api/eval` | `Authorization: Bearer <EVAL_API_TOKEN>` — S1~S3 + eval 샘플 top5 JSON |

## UI (`web/src/App.tsx`)

- 쉬운 한국어, 예시 질문 4개, 근거 `<details>` 펼치기
- 인용 형식 `[문서번호 · 문서명 · 조문/쪽]`
- 근거 없음 → API가 `문서에서 찾지 못했습니다`
- 하단 면책 · 일일 질문 한도(기본 40) · neurons 초과 안내 문구
- `max-w-lg` — **390px** 모바일 확인용

## LLM·재정렬 (실측 전 기본값)

| 항목 | 기본 |
|------|------|
| 임베딩 | `@cf/baai/bge-m3` |
| 재정렬 | `RERANK_ENABLED=1` — 한국어 이득 없으면 `0`으로 끄고 수치 비교 |
| 답변 LLM | `@cf/google/gemma-3-26b-it` (`LLM_MODEL`로 `@cf/qwen/qwen3-30b-a3b-fp8` 등 비교 가능) |

**간단 비교 표** (Worker 연결 후 `/api/eval` + 동일 프롬프트 2모델 수동 스위치 권장):

| 모델 | 한국어 자연스러움 | 인용 형식 준수 | 비고 |
|------|-------------------|----------------|------|
| gemma-3-26b-it | (실측 대기) | (실측 대기) | 기본 |
| qwen3-30b-a3b-fp8 | (실측 대기) | (실측 대기) | `LLM_MODEL` 변경 |

## 개선 여지 (일반 규칙만)

| 개선 | 전 | 후 (코드 반영) |
|------|-----|----------------|
| 재정렬 | 항상 ON | `RERANK_ENABLED` env로 OFF 가능 (ablation·비용) |
| 일일 한도 | 없음 | KV `DAILY_QUERY_LIMIT` (기본 40) |
| AI 한도 안내 | 없음 | 503 `ai_quota` 사용자 메시지 |

질문별 맞춤 규칙 **추가 없음**.

## 로컬 빌드

```bash
cd web && npm install && npm run build
# Worker 로컬: npm run worker:dev (비밀·KV는 대시보드와 동일하게 필요)
```