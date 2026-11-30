# One command: installs what is missing, starts API + PWA, opens the app.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendDir = Join-Path $root "backend"
$frontendDir = Join-Path $root "frontend"

Write-Host "== Bolti Bahi: preparing backend ==" -ForegroundColor Green
if (-not (Test-Path (Join-Path $backendDir ".venv"))) {
  python -m venv (Join-Path $backendDir ".venv")
}
$venvPython = Join-Path $backendDir ".venv\Scripts\python.exe"
& $venvPython -m pip install -q -r (Join-Path $backendDir "requirements.txt")

Write-Host "== Starting FastAPI on http://127.0.0.1:8000 ==" -ForegroundColor Green
$backend = Start-Process -FilePath $venvPython `
  -ArgumentList "-m","uvicorn","app.main:app","--host","127.0.0.1","--port","8000" `
  -WorkingDirectory $backendDir -PassThru

try {
  Write-Host "== Preparing frontend ==" -ForegroundColor Green
  Push-Location $frontendDir
  if (-not (Test-Path "node_modules")) {
    npm install --no-audit --no-fund
  }
  Write-Host "== Open http://localhost:5173 (hidden simulator: /test) ==" -ForegroundColor Green
  npm run dev
}
finally {
  Pop-Location
  if ($backend -and -not $backend.HasExited) { Stop-Process -Id $backend.Id -Force }
}
