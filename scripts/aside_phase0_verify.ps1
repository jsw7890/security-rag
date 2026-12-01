# Aside로 PDF 7개를 data\pdf 에 넣은 뒤 실행
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$PdfDir = Join-Path $Root "data\pdf"
$expected = @(
  "05_가이드_인공지능_AI_보안_안내서.pdf",
  "06_가이드_개인정보_처리방침_작성지침.pdf",
  "13_가이드_가명정보_처리_가이드라인_2026.pdf",
  "15_안내서_개인정보_유출등_대응_안내서_2026.pdf",
  "23_가이드_SW_공급망_보안_가이드라인_1.0_전체본_2024.pdf",
  "28_안내서_홈페이지_개인정보_노출방지_2024.pdf",
  "33_가이드_소프트웨어_보안약점_진단가이드_2021.pdf"
)
foreach ($name in $expected) {
  $path = Join-Path $PdfDir $name
  if (-not (Test-Path $path)) { throw "없음: $name" }
  if ((Get-Item $path).Length -eq 0) { throw "0바이트: $name" }
}
$venvPy = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPy)) { throw ".venv 없음. python -m venv .venv 후 requirements 설치" }
& $venvPy (Join-Path $Root "scripts\verify_phase0.py")
& $venvPy -m src.registry --write
Write-Host "Phase 0·1 검증 통과"