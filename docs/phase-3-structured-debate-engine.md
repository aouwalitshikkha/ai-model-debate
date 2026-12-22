# Phase 3 — Structured debate engine

Phase 3 extends a completed Phase 2 independent run into three ordered model-to-model rounds:

1. Cross-examination: each model responds to the opening responses from all successful participants.
2. Rebuttal: each model responds to the preceding round contributions.
3. Final position: each model states its refined conclusion after considering the prior rounds.

Every turn is stored separately with status, latency, usage metadata, and a bounded error message. A failed turn does not discard other models contributions. Each stage uses the Phase 2 concurrency setting, capped at five. The original question remains in every prompt.

## Start

Complete a Phase 2 run with at least two successful model responses. On its result page, use Start structured debate. The run is persisted in SQLite and the page shows stage-by-stage transcripts. Cancellation prevents subsequent stages from starting, but requests already sent to OpenCode cannot be forcibly interrupted.

## Test

Run python manage.py migrate, python manage.py check, and python manage.py test debates opencode. Tests should mock provider requests. No live requests should be made by automated tests.

## Limitations

- No judge, fact-checker, evidence verification, scoring, or final AI synthesis; those are later phases.
- Execution uses in-process daemon threads. A Django process restart can interrupt work; durable job recovery is deferred.
- Context is capped to the most recent 12,000 characters and each previous contribution is truncated to 2,500 characters.
- Live model access, token limits, and billing depend on OpenCode account and model availability.
