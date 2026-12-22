# Phase 7 — Demo experience

## Goal
Provide a no-provider, no-credit product tour so a visitor can understand DebateCore before configuring OpenCode AI.

## Included
- A preloaded demo landing page at /demo/.
- Three independent sample chat responses.
- A complete sample transcript: independent positions, cross-examination, rebuttal/revision, and final positions.
- Sample Judge outcome, per-position scores, weighted rubric explanations, minority report, and explicit limitations.
- Claim-level evidence ledger with support, insufficient, and unverified examples.
- Guided walkthrough of the debate lifecycle and a curated topic library.
- Clear separation between preloaded demo and the live /debates/new/ workflow.
- Automated Django tests for page availability and section routing.

## Data and safety rules
- Demo data is fictional teaching content. It must never be represented as real provider output, a live Judge evaluation, or independently verified evidence.
- Demo routes must not call OpenCode, create Debate records, mutate application state, or require an API key.
- Keep OpenCode AI as the only live model provider.
- Keep the application local-only.

## Verification
Run in PowerShell:
    python manage.py check
    python manage.py test demos
    python manage.py test

Manual review:
1. Open http://127.0.0.1:8000/demo/ without an OpenCode key.
2. Visit every demo tab.
3. Confirm demo pages do not create a live debate or provider request.
4. Use the separate live-debate link only when ready to use OpenCode.

Do not accept Phase 7 until automated checks and manual review pass.
