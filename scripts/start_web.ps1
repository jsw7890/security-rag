# 정보보호 RAG 웹 챗봇 실행 (Windows)
# 사용: powershell -ExecutionPolicy Bypass -File scripts\start_web.ps1
# 접속: http://127.0.0.1:8765  (이 PC에서만, 종료는 창에서 Ctrl+C)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
# 다른 도구가 넣은 Python 환경 변수 때문에 엉뚱한 Python을 쓰는 것 방지
Get-ChildItem Env: | Where-Object { $_.Name -match '^(PIP_|PYTHONHOME|PYTHONPATH|VIRTUAL_ENV)' } | ForEach-Object { Remove-Item "Env:$($_.Name)" }
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) {
    Write-Warning "Ollama가 없으면 답변 대신 근거 문서만 보입니다. https://ollama.com/download"
}
Start-Job -ScriptBlock { Start-Sleep 90; Start-Process "http://127.0.0.1:8765" } | Out-Null
& "$Root\.venv\Scripts\python.exe" "$Root\webapp\server.py"