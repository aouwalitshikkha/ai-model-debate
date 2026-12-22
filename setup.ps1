# Run from the repository root in PowerShell.
$ErrorActionPreference = "Stop"

if (-not (Test-Path ".venv")) {
    py -3 -m venv .venv
}

& ".\.venv\Scripts\python.exe" -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed." }
& ".\.venv\Scripts\python.exe" -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed." }

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example. Review the local settings before running."
}

& ".\.venv\Scripts\python.exe" manage.py check
if ($LASTEXITCODE -ne 0) { throw "Django system check failed." }
& ".\.venv\Scripts\python.exe" manage.py migrate
if ($LASTEXITCODE -ne 0) { throw "Database migration failed." }
& ".\.venv\Scripts\python.exe" manage.py makemigrations --check --dry-run
if ($LASTEXITCODE -ne 0) { throw "Migration consistency check failed." }

Write-Host "Setup complete. Run .\start.ps1 to launch DebateCore."
