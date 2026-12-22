# Start DebateCore on localhost only.
$ErrorActionPreference = "Stop"

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    throw "Virtual environment not found. Run .\setup.ps1 first."
}

# Do not run recovery while another local server may still be processing a debate.
$listener = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
if ($listener) {
    throw "Port 8000 is already listening. Stop the existing DebateCore server before starting another instance."
}

Write-Host "Recovering any work interrupted by a previous application shutdown..."
& ".\.venv\Scripts\python.exe" manage.py recover_interrupted_runs
if ($LASTEXITCODE -ne 0) { throw "Startup recovery failed. Review the error before starting DebateCore." }

Write-Host "Starting DebateCore at http://127.0.0.1:8000"
& ".\.venv\Scripts\python.exe" manage.py runserver 127.0.0.1:8000
