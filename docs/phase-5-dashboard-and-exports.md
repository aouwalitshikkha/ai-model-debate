# Phase 5 — Dashboard and exports

Phase 5 adds a usable local workspace around the existing independent-run, structured-debate, evidence, and Judge services.

## Included

- Dashboard cards use live SQLite counts and show recent debates.
- Navigation to debate history, evidence explorer, Judge Room, analytics, and model manager.
- Searchable debate history with status filters and direct Markdown/JSON export links.
- Evidence explorer with claim-text and verification-status filters.
- Dedicated Judge Room for reviewing past evaluations and decisions.
- Analytics for debate states, participant completion/failure, model run counts, reported token totals, and latency.
- Live progress polling on the debate detail page through a small JSON endpoint. The page refreshes only when persisted progress changes.
- JSON export with schema version, timestamps, participant results/errors, structured rounds, claims/evidence, Judge scores/decisions, and explicit limitations.
- Markdown export with transcript, evidence status, Judge output, and limitations.
- Tests for dashboard counts, history filtering, progress polling, exports, and evidence filtering.

## Usage

- Open **Debate history** to search by question or status.
- Open **Evidence explorer** to review extracted claims and attached evidence.
- Open **Judge Room** to review saved evaluations.
- Open **Analytics** for local performance and usage reporting.
- On a debate detail page, use **Export Markdown** or **Export JSON**.

## Measurement rules

- Token totals include only provider-reported numeric token fields. Missing usage is not treated as zero usage.
- No monetary cost is estimated because reliable model-specific pricing metadata is not guaranteed by the current registry.
- Latency is the average of stored participant and structured-turn latency values; it is not a provider benchmark.
- Evidence status is the operator's manual review state. The application does not independently browse or verify source URLs.
- Exports preserve failed/partial states and include caveats; an incomplete debate must not be presented as a completed result.

## Verification

Run locally on Windows:

```powershell
python manage.py migrate
python manage.py check
python manage.py test dashboard debates opencode
python manage.py makemigrations --check --dry-run
```

These commands must be run in the owner's environment before Phase 5 is treated as runtime-verified. Tests do not make live OpenCode calls.
