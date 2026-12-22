# Start DebateCore on localhost only.
$ErrorActionPreference = "Stop"

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    throw "Virtual environment not found. Run .\setup.ps1 first."
}

Write-Host "Recovering any work interrupted by a previous application shutdown..."
& ".\.venv\Scripts\python.exe" manage.py recover_interrupted_runs

Write-Host "Starting DebateCore at http://127.0.0.1:8000"
& ".\.venv\Scripts\python.exe" manage.py runserver 127.0.0.1:8000
