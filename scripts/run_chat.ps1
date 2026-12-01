param(
    [Parameter(Mandatory = $true, Position = 0)]
    [string]$Query,
    [string]$Model = "qwen2.5:3b"
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$ollama = Get-Command ollama -ErrorAction SilentlyContinue
if (-not $ollama) {
    Write-Warning "Ollama 없음 — hybrid 상위 청크 미리보기만 출력합니다. https://ollama.com/download"
} else {
    $models = ollama list 2>$null
    if ($models -notmatch [regex]::Escape($Model)) {
        Write-Host "Pulling $Model ..."
        ollama pull $Model
    }
}

& .\.venv\Scripts\python.exe -m src.chat_local $Query