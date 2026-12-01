# 정보보호 RAG — Windows 로컬 1회 셋업 (유료 API 없음)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "== Python venv =="
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    python -m venv .venv
}
& .\.venv\Scripts\python.exe -m pip install -q -r requirements.txt

Write-Host "== Tesseract (kor) =="
$tess = Get-Command tesseract -ErrorAction SilentlyContinue
if (-not $tess) {
    Write-Warning "Tesseract not in PATH. Install from https://github.com/UB-Mannheim/tesseract/wiki and add kor."
} else {
    tesseract --version
    tesseract --list-langs | Select-String "kor"
}

if (-not (Test-Path "data\pdf")) {
    Write-Warning "data\pdf 에 PDF 40종이 필요합니다."
}

Write-Host "== 조문 표제 search_text + 재색인 (시간 소요) =="
& .\.venv\Scripts\python.exe scripts\enrich_search_text.py
& .\.venv\Scripts\python.exe scripts\phase4_build.py

Write-Host "Setup done. 챗봇: .\scripts\run_chat.ps1 `"질문`""