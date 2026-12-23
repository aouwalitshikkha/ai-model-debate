# DebateCore

DebateCore is a local, browser-based multi-model AI debate workspace for Windows 10/11. The planned AI integration is **OpenCode AI only**.

> Current development branch: `phase-7/demo-experience`, based on Phase 6. Phase 7 adds a no-provider demo tour with sample chat, debate transcript, Judge report, evidence review, guided walkthrough, and topic library.

## Requirements

- Windows 10 or 11
- Python 3.10 or newer
- Internet access to install Python dependencies
- An OpenCode Console API key is required for model discovery and model test requests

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
- `OPENCODE_API_KEY` (optional manual configuration; can also be managed from the dashboard)
- `OPENCODE_BASE_URL` (defaults to `https://opencode.ai`)
- `OPENCODE_TIMEOUT_SECONDS` (defaults to 45)

The default development configuration is intended only for local use. The development server binds to `127.0.0.1`, not a public network interface.

## Useful commands

```powershell
python manage.py test
python manage.py check
python manage.py migrate
python manage.py createsuperuser
```

Health check: http://127.0.0.1:8000/health/

## Implemented so far

**Phase 0 foundation**
- Django project and settings
- SQLite database configuration
- Environment-based local settings
- Initial dashboard and health endpoint
- Windows setup and startup scripts

**Phase 1 connectivity**
- Server-side OpenCode API credential loading
- Dynamic chat-model discovery and SQLite registry
- Model manager dashboard
- Explicit single-model test prompt
- Response text, available usage metadata, and latency persistence
- Mocked integration tests and troubleshooting documentation

Phase 2 adds multi-model independent execution. Phase 3 adds model-assisted claim/argument extraction, targeted cross-examination, configurable rebuttal rounds, participant revisions, and final-position rounds. Phase 4 adds evidence provenance, human-reviewed verification statuses, blind per-position Judge scoring, and final synthesis.

Follow `agent.md` for the complete product requirements and development phases.

## Phase 1 — OpenCode connectivity

Open **OpenCode connection** from the dashboard, enter your API key, and select **Save API key**. The key is saved to the local, Git-ignored `.env` file and activated immediately; no restart is needed. You can replace or remove it from the same page. Then refresh the model catalogue, choose a discovered chat model, and submit a short test prompt. The key is never shown back in the browser or stored in SQLite. Test requests may incur usage charges. Manual `.env` configuration remains supported.

See [`docs/phase-1-opencode.md`](docs/phase-1-opencode.md) for API behavior, security, and troubleshooting.

Run tests with `python manage.py test`. Phase 1 includes mocked tests; a live API smoke test is deliberately manual and opt-in.


## Phase 2 — Multi-model independent execution

Open **New independent run** from the dashboard, enter one question, select 2–10 discovered models, and choose a concurrency limit from 1–5. Each selected model receives the same question without seeing other responses. Results, participant status, latency, usage metadata, and sanitized errors are saved independently in SQLite. See `docs/phase-2-multi-model-execution.md` for cancellation behavior, limitations, and tests.

Run `python manage.py migrate`, then `python manage.py test debates opencode` and `python manage.py check`. These checks have not yet been executed in the development environment; run them locally before treating Phase 2 as approved.


## Phase 3 — Structured debate engine

After a Phase 2 independent run completes with at least two successful participants, use **Start structured debate** on its result page. Each model receives the original question and previous participant contributions in three ordered stages: cross-examination, rebuttal, and final position. Every turn is saved independently with status, latency, usage metadata, and errors. See `docs/phase-3-structured-debate-engine.md` for workflow and limitations.

Run `python manage.py migrate`, `python manage.py check`, and `python manage.py test debates opencode`. Runtime checks have not yet been executed; do not treat Phase 3 as verified until these pass locally.


Phase 3 now stores claims, arguments, critique targets, rebuttal classifications, and position revisions. Configure 1–3 cross-examination rounds and 1–3 rebuttal rounds from the completed run page. Claim extraction is not external fact verification. See `docs/phase-3-structured-debate-engine.md`.


## Phase 4 — Verification and Judge

The Phase 4 branch adds a human-audited evidence ledger, explicit claim verification statuses, a separate OpenCode Judge model, configurable weighted rubric scoring for every participant position, blind randomized labels, transcript-linked explanations, and a final decision with objections, limitations, uncertainty, unresolved questions, and minority report. Outcomes are Winner, Qualified Consensus, Split Decision, or Inconclusive.

The application does not browse or independently verify source URLs. Evidence starts as unverified; a user must manually check a source before assigning a supporting or contradicting status. The Judge is model-generated decision support, not ground truth. See `docs/phase-4-verification-and-judge.md`.

Run `python manage.py migrate`, `python manage.py check`, and `python manage.py test debates opencode`. Tests are mocked and runtime checks have not yet been executed in the owner's environment. A live Judge request can incur OpenCode usage charges.


## Phase 5 — Dashboard and exports

Phase 5 adds searchable debate history, an evidence explorer, a dedicated Judge Room, local usage/performance analytics, live progress polling, and Markdown/JSON exports. Exports retain partial/failure states and disclose verification limitations. See `docs/phase-5-dashboard-and-exports.md`.

Run `python manage.py migrate`, `python manage.py check`, `python manage.py test dashboard debates opencode`, and `python manage.py makemigrations --check --dry-run`. These checks have not been executed by the development agent; runtime acceptance is pending.


## Phase 6 — Hardening and release

Phase 6 adds browser security headers, stricter production secret-key checks, HttpOnly/SameSite cookies, externalized live polling JavaScript, CSRF/XSS/secret-exposure tests, prompt-injection boundaries, SQLite WAL and busy-timeout defaults, interrupted-run recovery, and verified SQLite backup/restore commands.

**Startup:** `.\start.ps1` checks that port 8000 is free, runs `recover_interrupted_runs`, and then starts the server on `127.0.0.1:8000`. Completed model results are preserved after interruption; in-flight work is marked failed/partial and is not automatically retried.

**Backup:** `python manage.py backup_database` writes an integrity-checked backup under `backups/`.

**Restore:** stop the server, then run `python manage.py restore_database --from BACKUP_FILENAME.sqlite3 --confirm`. The command validates the backup and creates a safety backup of the current database before replacement.

Keep DebateCore local-only. It has no multi-user authentication and must not be exposed to a LAN or public network. See `docs/phase-6-hardening-and-release.md` for security settings, Windows verification, backup/restore, and release gates.

Run `python manage.py check`, `python manage.py makemigrations --check --dry-run`, and `python manage.py test`. A Windows GitHub Actions workflow runs the clean setup, complete mocked test suite, Django checks, and migration consistency check on Phase 6 branch pushes. Review its result before accepting the phase; a live provider smoke test and manual restore rehearsal remain owner tasks.


## Phase 7 — Demo experience

Open **Explore demo** from the dashboard or visit http://127.0.0.1:8000/demo/. The preloaded demo includes independent sample chat responses, a full debate transcript, an illustrative Judge report with weighted rubric, an evidence ledger, a guided walkthrough, and a topic library. It does not require an OpenCode API key, make provider requests, create database records, or consume API credits. All sample names, scores, and content are fictional teaching examples, not live model outputs or verified research.

Use **Start a live debate** to leave the demo and open the existing OpenCode-powered workflow. Live debates may incur provider usage charges. See [the demo guide](docs/demo-guide.md) for page-by-page instructions. See [Phase 7 implementation notes](docs/phase-7-demo-experience.md) for scope and verification requirements.

### Demo preview images

The following illustrative UI mockups show the intended demo experience. They are documentation visuals, not screenshots captured from a running application; all displayed content is sample material.

![DebateCore demo overview mockup](docs/screenshots/demo/01-demo-overview.svg)

![DebateCore independent chat mockup](docs/screenshots/demo/02-demo-chat.svg)

![DebateCore structured debate mockup](docs/screenshots/demo/03-full-debate.svg)

![DebateCore Judge report mockup](docs/screenshots/demo/04-judge-report.svg)

![DebateCore evidence review mockup](docs/screenshots/demo/05-evidence-review.svg)

Run the demo tests with `python manage.py test demos`, then run the full suite with `python manage.py test`. The phase remains pending until automated and manual checks pass.
