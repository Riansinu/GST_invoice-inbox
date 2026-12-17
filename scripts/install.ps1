$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
if (-not (Test-Path '.venv')) { python -m venv .venv }
$Python = Join-Path $Root '.venv\Scripts\python.exe'
& $Python -m pip install -e '.[dev]'
if (-not (Test-Path '.env')) { Copy-Item '.env.example' '.env' }
$envText = Get-Content '.env' -Raw
if ($envText -match '(?m)^SECRET_KEY=\s*$') {
    $Secret = & $Python -c 'import secrets; print(secrets.token_urlsafe(48))'
    $envText = [regex]::Replace($envText, '(?m)^SECRET_KEY=\s*$', "SECRET_KEY=$Secret")
    Set-Content -Path '.env' -Value $envText -NoNewline
}
$Tesseract = 'C:\Program Files\Tesseract-OCR\tesseract.exe'
if (Test-Path $Tesseract) { Write-Host "Tesseract found: $Tesseract" }
else { Write-Warning "Tesseract not found at $Tesseract; install it or set TESSERACT_CMD in .env." }
