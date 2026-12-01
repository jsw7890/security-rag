# Aside CLI로 Drive PDF 7개 수신 (Windows + aside 명령 필요)
$ErrorActionPreference = "Stop"
$aside = Get-Command aside -ErrorAction SilentlyContinue
if (-not $aside) { throw "aside CLI 없음. Aside > Developer settings에서 CLI 설치" }

$Root = Split-Path -Parent $PSScriptRoot
$PdfDir = Join-Path $Root "data\pdf"
New-Item -ItemType Directory -Force -Path $PdfDir | Out-Null

$task = @"
Google Drive '정보보호' 폴더 https://drive.google.com/drive/folders/1wSpMLAdoUWq4kjQ25hGfPqoooUMAuvy0 에서
아래 PDF 7개만 다운로드해. _구버전 폴더는 열지 마.
저장 경로: $PdfDir
파일명을 한 글자도 바꾸지 마.

05_가이드_인공지능_AI_보안_안내서.pdf
06_가이드_개인정보_처리방침_작성지침.pdf
13_가이드_가명정보_처리_가이드라인_2026.pdf
15_안내서_개인정보_유출등_대응_안내서_2026.pdf
23_가이드_SW_공급망_보안_가이드라인_1.0_전체본_2024.pdf
28_안내서_홈페이지_개인정보_노출방지_2024.pdf
33_가이드_소프트웨어_보안약점_진단가이드_2021.pdf

저장 후 각 파일이 존재하고 0바이트가 아닌지 확인해줘.
"@

& aside $task
& (Join-Path $PSScriptRoot "aside_phase0_verify.ps1")