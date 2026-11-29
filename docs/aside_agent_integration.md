# Aside를 에이전트가 쓰는 방법

Aside는 **사용자 PC(Aside 브라우저 + CLI)** 에서만 동작합니다. Cloud Linux VM에는 `aside` 바이너리가 없습니다.

## 공식 인터페이스 (aside.com/developers)

| 방식 | 용도 |
|------|------|
| `aside "자연어 작업"` | 터미널에서 브라우저 에이전트 세션 시작 |
| `aside mcp` | Cursor 등에 MCP 서버로 연결 (로그인된 브라우저·계정 사용) |
| `aside repl "..."` | 결정적 다운로드·스크린샷 등 |

## Cursor Cloud Agent가 Aside를 쓰려면

1. **Self-hosted worker**에서 에이전트를 띄워야 합니다 (`jsw7890`, worker `e0c6db46-…`).
2. 대시보드 → Cloud Agents → Self-hosted → **Enable Remote Control for Team** (특정 My Machines 타깅 시).
3. 코디네이터 `CreateAgent` 예시:

```json
{
  "machine": {
    "type": "self_hosted_worker",
    "worker_id": "e0c6db46-0ed0-5da1-b33d-5d389d61a77a"
  },
  "prompt": { "text": "..." }
}
```

또는 API: `"usePrivateWorker": true`.

4. Windows 세션에서 `scripts\aside_fetch_seven_pdfs.ps1` 실행 또는 `aside mcp`가 Cursor에 연결된 상태로 브라우저 도구 호출.

## Phase 0 PDF 7개

- 원클릭: `powershell -File scripts\aside_fetch_seven_pdfs.ps1`
- 수동 문장: `docs/aside_phase0_seven_pdfs.md`

Cloud VM에서 Phase 2를 이어가려면 수신된 7개를 VM `data/pdf/`에도 복사(채팅 첨부 등). PDF는 gitignore.