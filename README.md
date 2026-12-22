# DebateCore

DebateCore is a local, browser-based multi-model AI debate workspace for Windows 10/11. The planned AI integration is **OpenCode AI only**.

> Current status: Phase 0 foundation. The dashboard is a starting shell; model discovery and debate execution are not implemented yet.

## Requirements

- Windows 10 or 11
- Python 3.10 or newer
- Internet access to install Python dependencies
- OpenCode AI credentials will be needed when Phase 1 is implemented; they are not needed for Phase 0

## Quick start (PowerShell)

1. Clone or download this repository.
2. Open PowerShell in the repository folder.
3. Run:

   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .\setup.ps1
   ```

4. Start the local dashboard:

   ```powershell
   .\start.ps1
   ```

5. Open http://127.0.0.1:8000 in your browser.

The setup script creates a virtual environment, installs dependencies, creates a local `.env` file if missing, checks the Django project, and applies database migrations.

## Manual setup

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py check
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

## Local configuration

Edit `.env` for local settings. Never commit it. The example file contains:

- `DJANGO_SECRET_KEY`
- `DJANGO_DEBUG`
- `DJANGO_ALLOWED_HOSTS`

The default development configuration is intended only for local use. The development server binds to `127.0.0.1`, not a public network interface.

## Useful commands

```powershell
python manage.py test
python manage.py check
python manage.py migrate
python manage.py createsuperuser
```

Health check: http://127.0.0.1:8000/health/

## Phase 0 scope

Included:
- Django project and settings
- SQLite database configuration
- Environment-based local settings
- Initial dashboard UI
- Health endpoint
- Basic automated tests
- Windows setup and startup scripts

Not included yet:
- OpenCode AI API integration
- Model discovery
- Debate orchestration
- Agent roles, Judge, evidence verification
- Debate persistence models and history

Follow `agent.md` for product requirements, implementation phases, and coding-agent instructions. Implement Phase 1 only after Phase 0 has been reviewed and accepted.
