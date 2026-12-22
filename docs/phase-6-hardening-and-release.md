# Phase 6 — Hardening and release

## Implemented in this branch

- Stronger configuration rules: production mode requires an explicit non-placeholder secret key of at least 50 characters and a non-empty allowed-host list.
- Browser security headers: Content Security Policy, frame denial, MIME sniffing protection, same-origin referrer policy, permissions policy, same-origin resource policy, and no-store caching.
- CSP script policy is self-only. The live debate polling code was moved to a static JavaScript file; existing template style blocks still require inline styles in the current UI.
- Session and CSRF cookies are HttpOnly and SameSite=Lax. Secure-cookie and HTTPS redirect/HSTS options are configurable because the default local application runs over HTTP on loopback.
- CSRF middleware remains enabled. Model-generated content continues to be rendered through Django template autoescaping; regression tests cover script-like text.
- Provider credentials remain server-side and are not rendered in the dashboard. Provider error messages are sanitized; the API client does not retry chat-completion POSTs after timeouts or rate limits, avoiding accidental duplicate usage.
- Structured rebuttal and final-position prompts explicitly treat transcripts and critiques as untrusted data. The Judge and extraction prompts already have corresponding boundaries.
- SQLite uses WAL where supported, NORMAL synchronous mode, and a 30-second busy timeout. In-memory test databases may use their supported journal mode instead.
- Added idempotent restart recovery. At startup, queued/running participant work is marked failed rather than silently retried; completed responses are retained and debates become partial where saved work exists. Abandoned structured rounds and queued Judge evaluations are finalized with interruption messages.
- `start.ps1` checks whether port 8000 is already listening before running recovery, preventing a second local startup attempt from marking work in an active server as interrupted.
- Added SQLite online backup with integrity checking and a guarded restore command. Restore requires explicit confirmation, validates the source, creates a pre-restore safety backup, and uses a temporary database before replacing the live file.
- Added tests for security headers, CSRF enforcement, secret non-rendering, XSS autoescaping, provider authentication/rate-limit/timeout handling, restart recovery, backup validation, SQLite settings, and prompt-injection boundaries.

## Windows installation and verification

From a clean Windows 10/11 environment, clone the branch and run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\setup.ps1
.\start.ps1
```

Then run the full mocked test suite:

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

The focused hardening tests can also be run with:

```powershell
python manage.py test dashboard.test_security debates.test_phase6 debates.test_prompt_security opencode.test_client_hardening
```

A Windows GitHub Actions workflow (`.github/workflows/phase6-windows.yml`) now runs the clean setup, localhost health-check startup, complete mocked test suite, Django checks, and migration consistency check on Phase 6 branch pushes and pull requests. Check the branch's Actions/status results before accepting the phase. A live OpenCode smoke test remains manual and may incur provider usage charges.

## Database backup

Stop is not required for the online backup command; it uses SQLite's online backup API:

```powershell
python manage.py backup_database
```

Backups are created in the `backups` folder, which is ignored by Git. Keep a copy on a separate drive or protected storage. A backup on the same disk is not protection against disk failure.

## Database restore

**Stop DebateCore first.** Then restore using the backup filename:

```powershell
python manage.py restore_database --from debatecore-YYYYMMDD-HHMMSS-MICROSECONDS.sqlite3 --confirm
```

The restore command accepts files directly inside the `backups` folder, checks SQLite integrity, creates a `pre-restore-...` safety backup of the current database, and then replaces the database. Restart with `.\start.ps1`.

Never restore while the web server or another process is writing to the database. Preserve the pre-restore backup until the restored application has been checked.

## Restart recovery

`.\start.ps1` automatically runs:

```powershell
python manage.py recover_interrupted_runs
```

It does not retry provider requests automatically. It preserves completed responses, marks in-flight work as interrupted, and exposes partial results. Run this command manually only after stopping the server.

## Security configuration

- Keep `.env` private. Never commit API keys or the local database.
- Keep the server bound to `127.0.0.1`; this MVP has no multi-user authentication and must not be exposed to a LAN or public network.
- The default is local HTTP. Do not enable Secure cookies or HTTPS redirects unless the app is actually served through HTTPS.
- If configuring HTTPS, set a unique `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=False`, explicit `DJANGO_ALLOWED_HOSTS`, and appropriate `DJANGO_SESSION_COOKIE_SECURE=True`, `DJANGO_CSRF_COOKIE_SECURE=True`, and HTTPS redirect/HSTS values.
- The CSP permits inline styles to support existing templates, but does not permit inline scripts.
- Prompt-injection defenses are instruction-boundary mitigations, not a guarantee that a model will resist every adversarial input. No model-generated code or shell command is executed by DebateCore.

## Known limitations and release gates

- This is a single-user, local-only application. It has no login system, multi-user authorization, or encrypted database at rest.
- Provider calls already in flight cannot be forcibly terminated by the current synchronous HTTP client; cancellation prevents queued work from starting and records cancellation state, but a request may finish before shutdown.
- Interrupted work is not resumed automatically. The user can inspect partial results and start a new run.
- Evidence sources are not automatically browsed or independently verified.
- The dashboard is not a production deployment configuration.
- Passing Windows CI, real provider failure smoke tests, and a manual backup/restore rehearsal are still required before release approval.

## Troubleshooting

- **Port 8000 is already listening:** close the existing DebateCore terminal/window before running `.\start.ps1` again. Do not run restart recovery while an active server is using the database.
- **Startup recovery fails:** keep the error output, check that migrations completed, and run `python manage.py check`. Do not delete or reset `db.sqlite3`.
- **OpenCode authentication failure:** verify `OPENCODE_API_KEY` in the local `.env` file, restart DebateCore, and refresh the model catalogue. The key is not displayed in the UI.
- **Rate limit or timeout:** wait before retrying. Chat-completion POST requests are not automatically retried to avoid duplicate provider usage.
- **Restore rejected:** confirm the web server is stopped and the source filename exists directly in the `backups` folder. Keep the pre-restore safety backup until the restored database is checked.
