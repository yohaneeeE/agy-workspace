<#
.SYNOPSIS
  Start both the FastAPI backend (port 8000) and Next.js frontend (port 3000).
#>
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $Root "backend"
$FrontendDir = Join-Path $Root "frontend"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Error "Backend virtual environment not found at $VenvPython. Run 'python -m venv .venv' and 'pip install -r requirements.txt' in backend/ first."
}

Write-Host "Starting FastAPI backend on http://localhost:8000 ..." -ForegroundColor Cyan
$backendProc = Start-Process -FilePath $VenvPython `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--reload", "--port", "8000" `
    -WorkingDirectory $BackendDir `
    -PassThru

try {
    Write-Host "Starting Next.js frontend on http://localhost:3000 ..." -ForegroundColor Cyan
    Push-Location $FrontendDir
    npm run dev
}
finally {
    if ($backendProc -and -not $backendProc.HasExited) {
        Write-Host "Stopping backend server..." -ForegroundColor Yellow
        Stop-Process -Id $backendProc.Id -Force
    }
    Pop-Location -ErrorAction SilentlyContinue
}
