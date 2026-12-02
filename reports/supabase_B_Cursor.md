# B단계 Supabase 이전 보고 (Cursor)

## 선행 조건

| 항목 | VM (2026-12-02 KST) |
|------|---------------------|
| `SUPABASE_URL` | **unset** |
| `SUPABASE_SERVICE_ROLE_KEY` | **unset** |
| `SUPABASE_DB_URL` | **unset** |

→ **데이터 이전·검증 실행은 중단.** 스키마·스크립트만 커밋.

## 산출물

| 경로 | 내용 |
|------|------|
| `supabase/migrations/20251202000000_rag_schema.sql` | **`rag` 스키마** · `rag.chunks` · `rag.hybrid_search` RPC |
| `scripts/supabase_env_check.py` | set/unset만 출력 |
| `scripts/supabase_upload.py` | `chunks.jsonl` + Chroma → 5,721 upsert |
| `scripts/supabase_verify.py` | 행 수·무작위 샘플·로컬 vs RPC top3 |
| `scripts/git_secret_audit.sh` | `git log -p` 비밀 패턴 0건 스팟 체크 |

## RLS

- `rag.chunks`: RLS **ON**
- `anon` / `authenticated` / `public`에 **정책 없음** (마이그레이션 주석·`REVOKE` 명시)
- Worker·마이그레이션만 `service_role` 사용

## GitHub

- VM `origin/main`: holdout S + B/C 스캐폴드 커밋 예정
- `jsw7890/security-rag` GitHub main: **여전히 `99c1648`** (HTTPS·SSH·Origin 토큰으로 GitHub push 불가 — #24-(1) 블로커)

## JSW님 다음 액션

1. Cursor/Cloudflare에 `SUPABASE_*` + Worker 비밀 등록 후 에이전트 재실행 또는 로컬에서:
   - SQL 마이그레이션 적용
   - `.venv/bin/python scripts/supabase_upload.py`
   - `.venv/bin/python scripts/supabase_verify.py`
2. GitHub 반영: PC push 또는 Origin↔GitHub 미러(과거 `cursoragent` import 방식) / `repositoryDependencies` 환경 