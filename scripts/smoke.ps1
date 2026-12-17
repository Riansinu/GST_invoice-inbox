$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Python = if (Test-Path '.venv\Scripts\python.exe') { '.venv\Scripts\python.exe' } else { 'python' }
$old = @{}; foreach ($name in @('APP_ENV','SECRET_KEY','DATABASE_URL','DATA_DIR','WATCH_DIR')) { $old[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }
$db = Join-Path $Root 'data\smoke.sqlite3'; $data = Join-Path $Root 'data\smoke-data'
$process = $null
try {
    New-Item -ItemType Directory -Force (Split-Path $db), $data | Out-Null
    Remove-Item -LiteralPath $db -Force -ErrorAction SilentlyContinue
    $env:APP_ENV = 'dev'; $env:SECRET_KEY = & $Python -c 'import secrets; print(secrets.token_urlsafe(48))'
    $env:DATABASE_URL = 'sqlite:///' + $db.Replace('\','/')
    $env:DATA_DIR = $data; $env:WATCH_DIR = Join-Path $Root 'watch'
    & $Python -m scripts.migrate
    $seedOutput = & $Python -m scripts.seed --smoke 2>&1 | Out-String
    Write-Host $seedOutput
    $adminMatch = [regex]::Match($seedOutput, 'Generated admin password .*: (\S+)')
    if (-not $adminMatch.Success) { throw 'Smoke seed did not create an admin credential.' }
    $env:SMOKE_USERNAME = 'admin'; $env:SMOKE_PASSWORD = $adminMatch.Groups[1].Value
    $env:SMOKE_BASE_URL = 'http://127.0.0.1:8123'
    $process = Start-Process -FilePath $Python -ArgumentList '-m','uvicorn','app.main:create_app','--factory','--host','127.0.0.1','--port','8123' -WorkingDirectory $Root -PassThru -WindowStyle Hidden
    $healthy = $false
    for ($i=0; $i -lt 45; $i++) { try { Invoke-RestMethod "$env:SMOKE_BASE_URL/health" | Out-Null; $healthy=$true; break } catch { Start-Sleep -Seconds 1 } }
    if (-not $healthy) { throw 'Smoke app did not become healthy.' }
    & $Python -m scripts.smoke_client
    if ($LASTEXITCODE -ne 0) { throw 'Smoke client failed.' }
} finally {
    if ($process -and -not $process.HasExited) { Stop-Process -Id $process.Id -Force }
    foreach ($name in @('APP_ENV','SECRET_KEY','DATABASE_URL','DATA_DIR','WATCH_DIR','SMOKE_USERNAME','SMOKE_PASSWORD','SMOKE_BASE_URL')) { [Environment]::SetEnvironmentVariable($name, $old[$name], 'Process') }
}
