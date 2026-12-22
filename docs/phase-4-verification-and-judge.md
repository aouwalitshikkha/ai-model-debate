# Phase 4 — Verification and Judge

Phase 4 adds a human-audited evidence ledger, a separate OpenCode Judge, configurable weighted scoring, and a persisted final decision.

## Evidence workflow

From each extracted claim, add a source title, optional URL, and relevant excerpt. New evidence is always unverified. To assign **Supports**, **Contradicts**, or **Insufficient**, the local operator must tick the manual-review confirmation. The app stores provenance and the review timestamp.

Claim-level status is aggregated from its evidence:
- no evidence or only unverified evidence → `unverified`
- all reviewed evidence supports → `supports`
- all reviewed evidence contradicts → `contradicts`
- conflicting or inconclusive evidence → `insufficient`

This application does not browse or independently validate URLs. A manually checked status records the operator's assessment; it is not an automated guarantee of source authenticity or truth. Never describe unverified claims as verified facts.

## Judge workflow

After a structured debate reaches completed or partial status, choose an enabled OpenCode model that was not a participant. The Judge request is a separate provider call and may incur usage charges.

Blind evaluation is enabled by default. Participant model names are removed from the Judge transcript and participant positions are randomly relabeled. This is practical anonymization, not perfect blindness. This is practical anonymization, not perfect blindness: a response may identify its own model or contain recognizable style.

The Judge model must be separate from the debate participants. It scores every position independently on every rubric dimension. The application calculates a weighted total from the validated scores and configured weights. The default weighted rubric totals 100:
- Factual accuracy — 25
- Evidence quality — 25
- Logical consistency — 20
- Handling counterarguments — 15
- Completeness — 10
- Transparency about uncertainty — 5

Weights can be changed, but must remain whole numbers totaling exactly 100. The Judge scores each position on every dimension from 0 to 10. Every per-position score stores an explanation and validated references to persisted opening responses or debate turns. Invented or missing references are rejected. A split decision must include a minority report; every decision must state uncertainty.

## Decision and synthesis

The Judge must choose one outcome:
- `winner`: one position is materially better supported.
- `qualified_consensus`: positions converge with meaningful qualifications.
- `split_decision`: significant disagreement remains.
- `inconclusive`: available evidence is insufficient for a reliable decision.

The final decision stores an executive answer, best-supported position, supporting arguments, strongest objections, limitations, unresolved questions, uncertainty, and a minority report. The Judge is not ground truth; review its reasoning and cited transcript passages.

## Tests

Run on Windows PowerShell:

```powershell
python manage.py migrate
python manage.py check
python manage.py test debates opencode
```

Tests mock OpenCode calls. A live Judge run is opt-in and may incur API usage.

## Limitations

- No automatic web search or source retrieval is implemented in this phase.
- Evidence review is a user action; the application does not independently verify a source.
- Blind mode hides model display names and randomizes labels, but cannot prevent identity inference from response text.
- Judge outputs are model-generated assessments, not objective ground truth.
- The Judge call is synchronous in the local request and uses the configured OpenCode timeout.
- Runtime tests have not yet been executed in the owner's Windows environment.
