# Phase 3 — Structured debate engine

Phase 3 extends a completed Phase 2 independent run into a persisted, multi-stage debate. A minimum of two successful Phase 2 participants is required.

## Configurable stages

When starting the structured debate, choose 1–3 cross-examination rounds and 1–3 rebuttal rounds. A final-position round always follows. The sequence is persisted as numbered `DebateRound` records.

1. **Claim and argument extraction:** each successful opening response is separately analyzed into atomic claims and arguments. Claims and arguments retain a relationship to their original response. The raw extraction response and parser status are stored. Invalid extraction is marked failed; the application does not invent replacement claims.
2. **Cross-examination:** each participant sees opposing participants' extracted claims and arguments and is asked to challenge specific database-backed claim or argument IDs. Critiques store category, explanation, impact, requested correction, severity, source turn and target reference.
3. **Rebuttal:** participants directed to by a critique classify it as `accepted`, `partially_accepted`, `rejected`, or `needs_evidence`. A changed position is stored as a new revision; earlier revisions remain available.
4. **Final position:** each participant states a refined conclusion, identifies changes and unresolved disagreements, and describes what evidence could change their view.

Duplicate critiques are filtered using a stable fingerprint. Prompts also instruct models to avoid repeated, irrelevant, or already answered challenges. Model output is untrusted: JSON is parsed and target IDs are checked against the current debate before records are saved. Invalid structured output remains visible in the raw turn transcript but is not treated as validated data.

## Start and test

Finish a Phase 2 independent run with at least two successful model responses. Open its result page, choose the number of cross-examination and rebuttal rounds, then select **Start structured debate**.

Run on Windows PowerShell:

```powershell
python manage.py migrate
python manage.py check
python manage.py test debates opencode
```

Automated tests mock provider calls. Do not run a live API smoke test unless you explicitly choose to do so; real calls may incur charges.

## Persistence

- `StructuredDebateRun`: lifecycle and configured round counts.
- `DebateRound` and `DebateTurn`: ordered stage transcript, per-model status, usage and latency.
- `DebateExtraction`: raw extraction output, schema version and parse status.
- `DebateClaim` and `DebateArgument`: normalized items linked to original model responses.
- `DebateCritique`: validated target references and critique metadata.
- `DebateRebuttal` and `DebateRevision`: response classification and immutable position versions.

## Limitations and safety

- Claim extraction is model-assisted, not independent fact verification. Extracted claims remain unverified.
- The phase does not include an external evidence checker, Judge, scoring, or final synthesis; those are later phases.
- Exact duplicate filtering is deterministic; semantic duplication avoidance still depends partly on model instructions.
- Execution uses in-process daemon threads. A Django process restart can interrupt work; durable job recovery is deferred.
- Cancellation is checked between stages. Requests already sent to OpenCode may finish.
- Each model call depends on OpenCode account access, model compatibility, limits, and billing. Extraction adds one additional model request per successful opening response.
- Runtime tests and live provider compatibility have not yet been confirmed on the owner's Windows machine.
