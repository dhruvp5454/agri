$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"
$PythonExe = Join-Path $BackendDir ".venv\Scripts\python.exe"

if (-not (Test-Path $PythonExe)) {
    throw "Virtual environment python not found at $PythonExe"
}

Write-Host "==> Checking Django migrations..."
& $PythonExe (Join-Path $BackendDir "manage.py") makemigrations --check --dry-run
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "==> Collecting static files to backend/staticfiles..."
& $PythonExe (Join-Path $BackendDir "manage.py") collectstatic --noinput
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "==> Building React production bundle (VITE_API_BASE_URL=/api/v1)..."
Push-Location $FrontendDir
try {
    $env:VITE_API_BASE_URL = "/api/v1"
    cmd /c "npm.cmd run build"
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally {
    Remove-Item Env:\VITE_API_BASE_URL -ErrorAction SilentlyContinue
    Pop-Location
}

Write-Host "==> Production build and static collection completed."
