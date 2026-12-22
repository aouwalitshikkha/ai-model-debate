# Start DebateCore on localhost only.
$ErrorActionPreference = "Stop"

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    throw "Virtual environment not found. Run .\setup.ps1 first."
}

& ".\.venv\Scripts\python.exe" manage.py runserver 127.0.0.1:8000
