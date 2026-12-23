# DebateCore — Agent Development Plan

## 1. Project Goal

Build DebateCore, a standalone browser-based multi-model AI debate and decision-support application for personal use on Windows 10/11.

The user submits a question or problem. The application sends it independently to multiple selected models available through OpenCode AI, orchestrates structured debate rounds, evaluates claims and reasoning, and produces an evidence-aware final report.

The repository contains the Phase 0 Django foundation and Phase 1 OpenCode connectivity. Phase 2 multi-model independent execution is implemented on `phase-2/multi-model-execution`. Phase 3 structured debate rounds, claim/argument extraction, targeted critiques, configurable rebuttals, and participant revisions are implemented on `phase-3/structured-debate-engine`; runtime tests and owner approval remain pending. Build incrementally; do not attempt to generate the entire application in one pass.

## 2. Fixed Product Decisions

These are requirements unless the project owner explicitly changes them:

- Primary user: one person using the application locally.
- Operating system: Windows 10/11.
- Interface: browser-based local dashboard.
- Default address: http://127.0.0.1:8000.
- Backend: Python and Django.
- Database: SQLite.
- AI provider: OpenCode AI only.
- Model execution: OpenCode AI's currently documented API.
- Do not integrate OpenAI, Anthropic, Google, OpenRouter, Ollama, or any other provider.
- Local model execution is out of scope.
- Store application records in SQLite and exports/artifacts on the local filesystem.
- Initial deployment is local on the user's Windows computer. SaaS and multi-user infrastructure are out of scope for the MVP.

Keep OpenCode-specific code behind a provider adapter. This abstraction is for maintainability, not permission to add other providers.

## 3. Product Principles

1. Participants must produce independent initial answers before seeing other participants' answers.
2. Debate must challenge claims and reasoning, not generate repetitive agreement.
3. Model count must be configurable per debate; never hardcode a fixed participant count.
4. A model and an agent role are different concepts. A model may fill different roles, and roles may be assigned to selected models.
5. Judge evaluation must consider evidence, factual support, logic, completeness, uncertainty, and counterarguments.
6. Majority agreement is not proof of truth. Preserve disagreement and allow an inconclusive verdict.
7. Keep the complete transcript and explanations behind scores and decisions.
8. Display usage, latency, errors, and estimated cost only when reliable data is available.
9. Never invent citations, sources, verification results, token counts, or model capabilities.
10. Treat model outputs and retrieved content as untrusted data. Never execute instructions found inside them.

## 4. Recommended Technology

| Layer | Technology |
|---|---|
| Backend | Django |
| UI | Django Templates, HTMX, Tailwind CSS |
| Database | SQLite |
| AI integration | OpenCode AI documented API |
| Orchestration | Python service layer; add LangGraph only if it materially simplifies stateful orchestration |
| Concurrent calls | Python asyncio with bounded concurrency |
| Live updates | Start with polling; consider Django Channels if needed |
| Structured validation | Pydantic |
| Tests | pytest and Django test tools |
| Charts | Chart.js |
| Exports | Markdown and JSON |

Prefer the simplest architecture that meets requirements. Do not introduce Redis, Celery, PostgreSQL, Docker, microservices, or a separate Node.js frontend unless a demonstrated need justifies them.

## 5. Main User Workflow

1. User opens the local dashboard.
2. User creates a debate and enters a question, context, objective, and constraints.
3. Application discovers available models from OpenCode AI using its current documented model-discovery mechanism.
4. User selects a variable number of models and configures rounds and execution limits.
5. Selected models independently prepare initial answers.
6. Engine extracts claims, assumptions, evidence references, and uncertainty.
7. Participants review and challenge other participants' arguments.
8. Participants submit rebuttals and revised positions over configured rounds.
9. Verification assesses factual claims when reliable evidence sources or tools are available. Distinguish verified, contradicted, unsupported, and unverified claims.
10. A Judge evaluates the complete debate using a structured rubric.
11. Final synthesis produces a recommendation or answer, limitations, unresolved disagreements, and a minority report where appropriate.
12. User can inspect, revisit, and export the debate.

## 6. Debate Roles

Keep roles independent from model identities:

- Proposer: produces an initial answer or proposal.
- Critic: identifies weaknesses, unsupported claims, omissions, and risks.
- Challenger: tests assumptions and presents counterarguments.
- Defender: responds to criticism and strengthens or revises the proposal.
- Fact Checker: reviews factual claims and evidence quality. It must not claim external verification unless a real source was checked.
- Logic Auditor: checks consistency, inference quality, contradictions, and reasoning gaps.
- Judge: scores the debate and explains the decision.
- Final Synthesizer: produces a balanced and useful final report.

For the MVP, roles may be combined to reduce API calls. Keep the Judge logically separate from participants and support blind evaluation where practical.

## 7. Debate Protocol

### Stage A — Intake and Configuration
- Validate the question and user context.
- Record objective, constraints, selected models, rounds, and limits.
- Show the expected API-call plan before execution where practical.

### Stage B — Independent Responses
- Send the same neutral task context to every selected participant.
- Do not expose other participants' responses during this stage.
- Store each response separately with model ID, timestamps, status, and usage metadata.

### Stage C — Claim and Argument Extraction
Extract claims, supporting reasons, evidence or source references, assumptions, counterarguments, confidence/uncertainty, and known limitations.

### Stage D — Cross-Examination
- Give participants relevant opposing arguments.
- Require specific references to claims being challenged.
- Ask for evidence and reasoning, not rhetorical attacks.
- Reduce repeated or irrelevant arguments.

### Stage E — Rebuttal and Revision
- Give participants an opportunity to answer challenges.
- Allow participants to revise or qualify their positions.
- Preserve earlier versions rather than overwriting them.

### Stage F — Verification
- Check whether cited sources exist and support relevant claims when source access is available.
- Track verification status and source provenance.
- If external verification is unavailable, label claims unverified. Never pretend they were fact-checked.

### Stage G — Judge Evaluation

Initial suggested rubric:

| Dimension | Suggested weight |
|---|---:|
| Factual accuracy | 25% |
| Evidence quality | 25% |
| Logical consistency | 20% |
| Handling counterarguments | 15% |
| Completeness | 10% |
| Transparency about uncertainty | 5% |

Weights must be configurable. Scores require explanations and transcript references. Do not present scores as objective ground truth.

### Stage H — Final Decision

Allowed outcomes:
- Winner: one position is materially better supported.
- Qualified Consensus: participants converge with stated qualifications.
- Split Decision: significant disagreement remains.
- Inconclusive: available evidence is insufficient for a reliable decision.

The final report must include an executive answer, best-supported position, important supporting arguments, strongest objections, evidence and verification status, unresolved questions, uncertainty, Judge rubric and explanations, and a minority report where meaningful.

## 8. OpenCode AI Integration Requirements

Create a dedicated integration module, for example:

    integrations/
      opencode/
        client.py
        authentication.py
        model_discovery.py
        request_builder.py
        response_parser.py
        exceptions.py
        schemas.py

Requirements:

- Read current official OpenCode AI documentation before implementing endpoints, authentication, request formats, streaming, model discovery, and usage parsing.
- Do not assume every model uses the same API endpoint or request format.
- Implement only documented and currently supported OpenCode AI API behavior.
- Preserve model IDs exactly as returned by the API.
- Dynamically discover and refresh available models; do not hardcode a permanent catalogue.
- Handle unavailable models, unsupported capabilities, rate limits, timeouts, authentication failures, malformed responses, and provider errors.
- Use bounded retries with backoff only for retryable failures.
- Support cancellation and partial failure without losing successful participant responses.
- Provide a dashboard UI to enter, replace, and remove the OpenCode API key without requiring manual `.env` editing.
- Store credentials in the Git-ignored local `.env` file or another local secrets mechanism. Never store API secrets in SQLite or expose them to browser JavaScript, templates, logs, exports, or source control. The dashboard credential field must be write-only.
- Do not assume streaming, tools, JSON mode, or context size unless confirmed by reliable API metadata or documentation.
- Add mocked integration tests so most tests do not consume paid API usage.
- Include a manual, opt-in smoke test that makes a real API call.

## 9. Suggested Project Structure

Start with a modular monolith:

    debatecore/
      manage.py
      config/
        settings.py
        urls.py
        asgi.py
      apps/
        dashboard/
        debates/
        participants/
        models_registry/
        rounds/
        claims/
        evidence/
        evaluations/
        decisions/
        usage/
      engine/
        coordinator.py
        execution.py
        debate_protocol.py
        claim_extraction.py
        verification.py
        judging.py
        synthesis.py
      integrations/
        opencode/
      templates/
      static/
      exports/
      tests/
      docs/
      .env.example
      .gitignore
      requirements.txt
      README.md
      agent.md

Adjust this structure when implementation evidence justifies it. Avoid empty apps and abstractions without a concrete use.

## 10. Initial Data Model

Design Django models for:

- AvailableModel: OpenCode model ID, display name, available metadata, confirmed capabilities, enabled state, last-discovered timestamp.
- Debate: topic, context, objective, status, configuration, created/started/completed timestamps.
- DebateParticipant: debate, selected model, assigned role, participant status.
- DebateRound: debate, round number, stage, status, timestamps.
- ModelResponse: participant, round, response content, structured output, status, latency, usage metadata, error details.
- Claim: debate, source response, claim text, claim type, confidence, verification status.
- Evidence: claim, source title/URL or provenance, excerpt, relevance, verification status.
- Critique: target claim or response, author participant, criticism, severity, response status.
- JudgeEvaluation: debate, evaluator model, rubric scores, explanation, evaluation metadata.
- FinalDecision: debate, outcome, final answer, recommendation, limitations, minority report.
- UsageRecord: debate, participant, model, input/output token counts when provided, estimated cost when available, latency, timestamp.

Use appropriate foreign keys, indexes, constraints, and JSON fields. Never store API secrets in these tables.

## 11. Dashboard Pages

1. Overview: recent debates, model availability, usage, and quick actions.
2. New Debate: question, context, model selection, rounds, limits, and advanced settings.
3. Live Debate Room: participant responses, current stage, round progress, status, and errors.
4. Model Manager: OpenCode credential entry/rotation/removal, discovered models, refresh action, metadata, and availability.
5. Judge Room: rubric, scores, explanations, and decision.
6. Evidence Explorer: claims, evidence, source links, and verification status.
7. Debate History: search, filter, reopen, and export past debates.
8. Analytics: model performance, latency, usage, cost estimates, and debate outcomes.
9. Settings: OpenCode credential status, concurrency, timeouts, data retention, and local settings.

The dashboard must remain usable if one model fails or a debate is incomplete.

## 12. API and Execution Design

Keep internal application services separate from HTTP views. Suggested endpoints:

- GET /api/models/
- POST /api/models/refresh/
- POST /api/debates/
- GET /api/debates/<id>/
- POST /api/debates/<id>/start/
- POST /api/debates/<id>/pause/
- POST /api/debates/<id>/resume/
- POST /api/debates/<id>/cancel/
- GET /api/debates/<id>/rounds/
- GET /api/debates/<id>/result/
- GET /api/debates/<id>/usage/

Start with polling for live updates; add a real-time mechanism only when needed. For SQLite, enable WAL mode where supported, keep write transactions short, and never hold a database transaction open while waiting for an AI API call. Limit concurrent writes and handle SQLite lock errors safely.

## 13. Reliability, Privacy, and Security

- Bind the development server to localhost by default, not all network interfaces.
- Keep CSRF protection enabled for browser state-changing requests.
- Keep Django secret key and OpenCode credentials out of Git.
- Add secure local settings and clear setup instructions.
- Validate user input and enforce request-size limits.
- Escape model-generated content in the UI; do not render untrusted HTML.
- Treat prompt injection in model responses, uploaded content, and external sources as untrusted instructions.
- Do not execute model-generated shell commands or code automatically.
- Do not let AI responses change application settings, credentials, or filesystem paths.
- Add timeouts, cancellation, bounded concurrency, and per-debate call limits.
- Log operational metadata but redact secrets and sensitive prompt content where appropriate.
- Recover gracefully after application restart and mark interrupted debates accurately.

## 14. Development Phases and Acceptance Criteria

### Phase 0 — Repository and Project Foundation
Tasks:
- [ ] Inspect repository state.
- [ ] Create Python virtual environment and Django project.
- [ ] Add dependency management and pinned initial dependencies.
- [ ] Configure SQLite and environment-based settings.
- [ ] Add .gitignore and .env.example.
- [ ] Create a minimal dashboard and Windows startup instructions.
- [ ] Add basic automated tests and project documentation.

Acceptance:
- Django starts on Windows and serves the local dashboard.
- Database migrations run successfully.
- No credentials are committed.

### Phase 1 — OpenCode AI Connectivity
Tasks:
- [ ] Review current official OpenCode AI API documentation.
- [ ] Implement credential loading and validation.
- [ ] Implement model discovery and registry refresh.
- [ ] Implement a single-model test request.
- [ ] Parse responses and available usage metadata.
- [ ] Add timeout, retry, and error handling.
- [ ] Add mocked tests and an opt-in live smoke test.

Acceptance:
- User can verify the OpenCode connection.
- Available models are discovered dynamically.
- A selected model can return a response and the result is saved.
- Failures are visible and do not crash the dashboard.

### Phase 2 — Multi-Model Independent Execution
Tasks:
- [ ] Allow a variable number of model participants.
- [ ] Implement bounded parallel execution.
- [ ] Store each participant response independently.
- [ ] Track latency, usage, and failures per participant.
- [ ] Support partial completion and cancellation.

Acceptance:
- At least three selected models can answer the same question independently.
- One failed model does not discard successful responses.
- Responses are persisted and visible in the dashboard.

### Phase 3 — Structured Debate Engine
Tasks:
- [x] Implement persisted debate stages and per-turn state tracking.
- [x] Add model-assisted claim and argument extraction with raw-output/error persistence.
- [x] Implement target-specific cross-examination and rebuttal prompts.
- [x] Support configurable cross-examination and rebuttal rounds (1–3 each).
- [x] Add exact duplicate filtering and prompt-level duplicate/irrelevance avoidance.
- [x] Persist round transcripts, critique targets, rebuttal classifications, and position revisions.

Acceptance:
- A debate completes multiple rounds.
- Each critique refers to a specific argument or claim.
- The full debate can be reconstructed from saved records.

### Phase 4 — Verification and Judge
Tasks:
- [x] Reuse Phase 3 structured claims and arguments as the basis for evidence tracking.
- [x] Add evidence provenance and explicit verification statuses; unchecked sources remain unverified.
- [x] Implement configurable weighted Judge rubric (weights must total 100).
- [x] Add blind evaluation with randomized position labels and model identity masking.
- [x] Implement final synthesis and minority reports.
- [x] Support winner, qualified consensus, split decision, and inconclusive outcomes.

Acceptance:
- [x] Judge scores are stored per position and dimension with explanations and validated transcript references.
- [x] Unverified claims are not presented as verified facts.
- [x] Disagreement and uncertainty remain visible in the final report.

Runtime verification and owner review are still pending; do not treat implementation checkboxes as proof that tests passed.

### Phase 5 — Complete Dashboard and Exports
Tasks:
- [ ] Build live debate progress view.
- [ ] Build model manager and debate history.
- [ ] Add evidence explorer and Judge Room.
- [ ] Add usage and performance analytics.
- [ ] Export transcript and final report as Markdown and JSON.
- [ ] Improve responsive layout and accessibility.

Acceptance:
- Complete workflow is usable from the browser.
- Users can inspect, search, and export completed debates.
- Usage and performance data are clearly labeled, including estimates.

### Phase 6 — Hardening and Release
Tasks:
- [ ] Test Windows installation from a clean environment.
- [ ] Test API timeouts, rate limits, invalid credentials, and partial failures.
- [ ] Test cancellation and restart recovery.
- [ ] Test SQLite concurrency and backup/restore.
- [ ] Review secret handling, CSRF, XSS, and prompt-injection defenses.
- [ ] Add database backup and export guidance.
- [ ] Document known limitations and troubleshooting.

Acceptance:
- A clean Windows setup can install and run the application using documented steps.
- Core workflows pass automated tests.
- No known critical secret exposure or data-loss issue remains.

## 15. Testing and Quality Evaluation

Test at several levels:

- Unit tests for prompts, parsers, scoring, state transitions, and error handling.
- Integration tests using mocked OpenCode responses.
- Manual live API smoke tests with explicit user action.
- End-to-end tests for creating, running, judging, and exporting a debate.
- Regression tests for interrupted debates and partial model failures.

Compare DebateCore against a single-model baseline using comparable model choices and token budgets. Track factual correctness against independently checked references where possible, evidence support, source validity, unsupported-claim rate, logical consistency, completeness, human reviewer agreement, cost per useful answer, latency, disagreement, and minority-view retention.

Do not claim multi-model debate is inherently more accurate. Measure whether it improves outcomes for tested tasks.

## 16. Instructions to the Coding Agent

1. Read this file before making changes.
2. Inspect the existing repository and implementation before planning edits.
3. Work in small, reviewable phases. Do not skip ahead without passing the current phase acceptance criteria.
4. Before coding each phase, provide a concise implementation plan and identify assumptions.
5. Implement tests alongside features.
6. Run relevant tests, formatting, and static checks after changes. Report exact commands and results.
7. Do not mark a task complete unless it has been implemented and verified.
8. Do not invent API endpoints, model IDs, capabilities, or response fields. Confirm them from current official OpenCode AI documentation.
9. Do not introduce another AI provider or local model runtime.
10. Never expose API keys in frontend code, logs, screenshots, tests, commits, or exports.
11. Avoid unnecessary dependencies and infrastructure.
12. Preserve user data and migrations. Never delete or reset the database without explicit approval.
13. If a requirement is ambiguous or API behavior cannot be confirmed, explain the uncertainty and choose the safest minimal implementation.
14. Keep documentation synchronized with actual behavior.
15. At the end of each phase, report files changed, features implemented, tests run, results, known limitations, and the next recommended phase.

## 17. Current Implementation Status

### Phase 0 — Foundation
The Django project, SQLite settings, environment template, dashboard, health endpoint, and Windows setup scripts have been added to `main`. The repository content was verified on GitHub, but local Windows startup and Django test execution have not yet been confirmed by the project owner. Treat runtime acceptance as pending until the owner runs the documented checks.

### Phase 1 — OpenCode Connectivity
Phase 1 is implemented on the separate branch `phase-1/opencode-connectivity`. Its scope is credential loading, model discovery, a persistent model registry, one-model test requests, usage/latency capture, mocked tests, and troubleshooting documentation. Runtime acceptance still requires owner-run local tests and an opt-in live API smoke test.

### Phase 2 — Multi-Model Independent Execution
Phase 2 is implemented on `phase-2/multi-model-execution`, based on Phase 1. It adds variable model selection, bounded parallel requests, independent response persistence, participant-level status/latency/usage/errors, partial completion, cancellation checks, and a polling result page. It does not implement debate rounds, claim extraction, rebuttals, judging, verification, or synthesis. Runtime tests have not yet been executed; do not mark the phase verified or merge it until the owner reviews the branch and runs the documented tests.


---

# Detailed System Logic and Runtime Specification

This section defines how DebateCore should behave internally. Treat it as the implementation contract for the debate engine, not merely a UI description.

## 18. Debate State Machine

A debate is a persisted workflow with explicit states:

1. `CREATED`: configuration saved; no execution started.
2. `PREPARING`: validate configuration, selected models, limits, and expected calls; create participant and stage records.
3. `INDEPENDENT_ANALYSIS`: all participants answer independently without seeing other participants' responses.
4. `ARGUMENT_EXTRACTION`: convert responses into structured arguments and atomic claims while preserving raw outputs.
5. `CROSS_EXAMINATION`: participants challenge specific opposing claims and arguments.
6. `REBUTTAL`: participants respond to critiques and may revise their positions.
7. `VERIFICATION`: assess claims against sources only when source access is genuinely available.
8. `FINAL_ROUND`: participants submit their final positions after seeing relevant debate material.
9. `JUDGE_EVALUATION`: the separate Judge evaluates the debate using the configured rubric.
10. `FINAL_SYNTHESIS`: compile the final report, evidence status, scores, uncertainty, and unresolved disagreement.
11. `COMPLETED`: all required stages and final output are saved.

Terminal or exceptional states: `FAILED`, `CANCELLED`, and `PARTIALLY_COMPLETED`. A Judge or synthesis failure must not erase earlier successful work. Allow the failed stage to be retried without rerunning completed stages unless the user explicitly requests a full rerun.

Every transition must be validated by the coordinator. Persist state before and after each stage. Record stage start/end timestamps, status, input/output references, attempt count, and error information. On restart, detect interrupted work and mark it recoverable or interrupted; do not silently claim it completed.

## 19. Detailed Stage Inputs and Outputs

### 19.1 Intake

Collect:
- Main question or problem.
- Background/context supplied by the user.
- Objective (explain, compare, recommend, diagnose, plan, or other).
- Constraints and assumptions.
- Selected OpenCode model IDs.
- Number of debate rounds and execution limits.
- Optional custom role assignment and Judge rubric.

Validate that at least the minimum configured number of usable participants is selected. Show a planned call count or range before starting when possible. Reject invalid or excessive limits with a clear message.

### 19.2 Independent analysis

All selected participants receive the same neutral task, relevant user context, output schema, and role instructions. They must not receive other participants' answers.

Require structured output containing:
- Short conclusion / proposed position.
- Main arguments with stable argument identifiers.
- Atomic factual or testable claims with stable claim identifiers.
- Supporting reasoning and evidence references.
- Assumptions.
- Strongest known counterargument.
- Uncertainty and limitations.
- Confidence explanation (not confidence alone).

Persist raw response and parsed structured response separately. If parsing fails, preserve the raw response and record a parse error; do not discard the participant's work.

### 19.3 Argument and claim extraction

Normalize responses into arguments and atomic claims. An argument should contain a conclusion, supporting premises, reasoning link, and relevant claim references. Keep source-response provenance for every extracted item.

Do not silently rewrite the model's meaning. If extraction is uncertain, mark the extracted record as needing review and retain the original text.

### 19.4 Cross-examination

Each participant receives relevant opposing arguments, not necessarily the entire transcript if that would exceed limits. Require every critique to identify its target claim or argument and select a critique category:
- Factual error.
- Unsupported assertion.
- Logical fallacy or invalid inference.
- Missing evidence.
- Incomplete analysis.
- Contradiction.
- Hidden assumption.
- Irrelevant or non-responsive argument.
- Practical feasibility or risk.

A critique should include the target identifier, explanation, why it matters, requested evidence or correction, and severity. Encourage the strongest fair challenge, not hostile or rhetorical language. Avoid duplicate critiques.

### 19.5 Rebuttal and revision

For each critique, the target participant must classify its response as:
- `ACCEPTED`: criticism is valid; explain the correction.
- `PARTIALLY_ACCEPTED`: identify which part is valid and which remains disputed.
- `REJECTED`: explain why the critique does not hold.
- `NEEDS_EVIDENCE`: the point cannot yet be resolved.

Participants may revise their conclusion, claims, or confidence. Preserve original and revised versions with timestamps and links to the critique that caused the change. A revision is not automatically a weakness; correcting an error should be treated positively in Judge evaluation.

### 19.6 Verification

Verification is distinct from internal debate. Use these statuses:
- `VERIFIED`: a reliable source was actually checked and supports the claim within its scope.
- `CONTRADICTED`: a checked reliable source materially conflicts with the claim.
- `UNSUPPORTED`: available checked sources do not support the claim, or the cited evidence is insufficient.
- `UNVERIFIED`: no adequate source check was performed or available.
- `OPINION`: normative, subjective, or interpretive statement not directly verifiable as a fact.

Store source title, URL, publisher/author where available, relevant excerpt, access/check date, claim-to-source relationship, and explanation. Never fabricate source details. A model-generated citation is only a citation candidate until checked. If no external research capability is configured, perform internal consistency review only and label factual claims `UNVERIFIED`.

### 19.7 Final participant position

Each participant receives the original question, its own original position, relevant critiques and rebuttals, verification statuses, and the debate record needed for context. Ask for:
- Final conclusion.
- What changed and why.
- Critiques accepted or rejected.
- Claims withdrawn or qualified.
- Remaining disagreement.
- Uncertainty and information that would change the position.

### 19.8 Judge evaluation

The Judge must be logically separate from debate participants. Where practical, anonymize participant labels and avoid exposing model brand names during scoring to reduce brand bias.

Provide the Judge with the original task, anonymized initial and final submissions, claims, evidence and verification records, critiques, rebuttals, revisions, and relevant transcript. Do not ask it to judge only a pre-synthesized summary.

Score each configured rubric dimension from 0 to 10 and provide a reason tied to transcript/claim/evidence identifiers. With the default weights, calculate:

`weighted_total = sum(dimension_score * dimension_weight) / 100`

The total is a decision-support score, not objective truth. Do not reward length, confidence, or rhetorical force by themselves. Penalize fabricated citations, unsupported certainty, and failure to address strong objections. Reward valid corrections, clear reasoning, evidence quality, and honest uncertainty.

The Judge must state the strongest argument against its own verdict and may abstain or return `INCONCLUSIVE`.

### 19.9 Final synthesis

The synthesizer must not erase meaningful disagreement. The final report should contain:
1. Direct answer or recommendation.
2. Best-supported conclusion and why.
3. Strongest supporting arguments.
4. Strongest counterarguments.
5. Claims and evidence with verification statuses.
6. What participants corrected or changed.
7. Judge scores and explanations.
8. Unresolved disagreements and minority report.
9. Uncertainty, assumptions, and limitations.
10. What additional evidence could change the result.

## 20. Debate Coordinator: Execution Algorithm

Implement orchestration in a service layer, not inside Django views or templates. The coordinator should conceptually perform:

1. Create and persist the debate.
2. Validate configuration and model availability.
3. Create participant, stage, and planned-task records.
4. Execute independent model calls concurrently with a strict concurrency limit.
5. Persist each successful response immediately.
6. Wait for completion, timeout, cancellation, or configured failure threshold.
7. Check whether enough participants completed to continue; otherwise mark partial/failed with an explanation.
8. Extract and persist arguments and claims.
9. Run cross-examination tasks.
10. Persist critiques.
11. Run rebuttal and revision tasks.
12. Persist rebuttals and position versions.
13. Run verification only with real available source access; otherwise record unverified status.
14. Run final participant-position tasks.
15. Run Judge evaluation.
16. Validate Judge output against a schema and rubric.
17. Run final synthesis.
18. Validate and persist the final report.
19. Aggregate usage, latency, and errors from actual response metadata.
20. Mark the debate completed only after required output is safely saved.

Use bounded concurrency and per-request timeouts. Do not open a database transaction around a network/API call. Persist each task result in a short transaction. Support cancellation between stages and, where possible, during in-flight requests. Preserve successful responses when another model fails.

## 21. Model Discovery and Selection Logic

- Refresh the model catalogue through the current documented OpenCode AI API.
- Preserve exact API model identifiers; display names are presentation only.
- Store only metadata actually returned or confirmed by documentation.
- Let the user choose models manually; automatic suggestions may be added as an optional convenience.
- Automatic selection may consider availability, confirmed capabilities, context metadata if supplied, historical latency/errors, estimated cost if supplied, and diversity where meaningful.
- Do not claim that different model names or brands guarantee independent reasoning.
- Never silently substitute a different model when a selected model becomes unavailable. Explain the issue and ask the user to choose or explicitly enable a fallback.
- Keep role assignment configurable and separate from model identity.

## 22. MVP Defaults and Configurability

Suggested starting defaults, all configurable:
- 3 selected models.
- 1 independent analysis stage.
- 1 cross-examination round.
- 1 rebuttal round.
- 1 final participant position.
- 1 Judge evaluation.
- Maximum 3 concurrent model requests.

The number of models, rounds, retries, timeouts, and call limits must not be hardcoded into business logic. The MVP should support at least three selected models, independent parallel responses, one cross-examination, one rebuttal, one Judge evaluation, final synthesis, full transcript storage, and dashboard inspection.

## 23. Structured Output Contracts

Use Pydantic (or equivalent validated schemas) for internal stage outputs. Define versioned schemas for:
- Participant analysis.
- Argument and claim extraction.
- Critique.
- Rebuttal and revision.
- Verification record.
- Final participant position.
- Judge evaluation and per-dimension score.
- Final synthesis.

Every structured object should include stable IDs or references, schema version, and provenance where applicable. Validate model output before using it in later stages. On invalid JSON or schema mismatch, attempt a bounded repair/retry only when safe; always retain the original raw output and report parse failures. Never let unvalidated model output directly control application state, filesystem paths, SQL, or executable code.

## 24. Persistence and Recovery Details

In addition to the initial data model, persist:
- DebateStage / stage execution: stage name, sequence, status, start/end times, attempt, error, input/output references.
- ModelRequest: exact model ID, request purpose, safe request metadata, attempt, status, latency, and response relation.
- Argument: conclusion, premises/reasoning, source response, and claim references.
- Rebuttal: critique reference, classification, explanation, and revised position/version.
- VerificationRecord: claim, status, sources checked, check timestamp, and explanation.
- JudgeScore: rubric dimension, weight, score, explanation, and transcript references.
- Prompt/template version for reproducibility.

Keep raw outputs as well as normalized records. Store token counts and cost only when the API provides reliable values or a clearly documented calculation is available. Mark estimates as estimates.

## 25. Local Dashboard Behavior

The Live Debate Room should show:
- Current debate state and stage.
- Participant/model status independently (queued, running, completed, failed, timed out, cancelled).
- Round progress and completed/remaining tasks.
- Responses as they are persisted.
- Critiques, rebuttals, and revisions.
- Stage-level errors with retry affordances where safe.
- Usage/latency only when known.

A failed participant must not make the entire page unusable. History should distinguish completed, partial, failed, and cancelled debates. Exports should include status and limitations so a partial debate is never presented as a complete decision.

## 26. Additional Acceptance Tests

Add tests for:
- Independent analysis prompts do not contain other participants' answers.
- Model count and round count are configurable.
- One participant failure does not discard successful responses.
- A retry does not duplicate already completed stage results.
- Cancellation stops future stages and preserves saved work.
- Restart recovery does not mark unfinished work completed.
- Critiques reference valid claim/argument IDs.
- Rebuttal classifications are constrained to the supported values.
- Unchecked citations never receive `VERIFIED`.
- Judge scores are within 0–10 and weighted totals are calculated correctly.
- Judge may return an inconclusive verdict.
- Synthesis preserves material disagreement and minority views.
- Model-generated HTML is escaped and generated code is never executed.
- Secrets are absent from logs, browser responses, and exports.
- SQLite transactions are not held open during network requests.

These detailed requirements are implemented incrementally by phase; do not skip ahead of the currently approved phase.


### Current Phase 3 implementation note
The `phase-3/structured-debate-engine` branch adds model-assisted claim and argument extraction, target-specific cross-examination, configurable rebuttal rounds, rebuttal classifications, immutable participant position revisions, and a final-position round. It stores raw extraction output and parser status, and validates critique target IDs before persistence. Extraction is not fact verification. A Judge, external evidence verification, scoring, and final synthesis remain for later phases. Automated tests and Django checks have been added but have not been run in the owner's environment. Keep Phase 3 isolated; do not merge it into Phase 2 or main without explicit owner approval.


### Current Phase 4 implementation note
The `phase-4/verification-and-judge` branch adds user-audited evidence records, claim-level evidence aggregation, a separate non-participant OpenCode Judge, configurable weighted scoring for each position, blind randomized labels, validated transcript citations, all four decision outcomes, and a final synthesis with objections, uncertainty, unresolved questions, and a minority report. The application does not browse or independently verify sources: manually checked status records the local operator's assessment. Tests are included but have not been run in the owner's Windows environment. Keep this branch isolated; do not merge it into Phase 3, Phase 2, or main without explicit owner approval.


### Current Phase 5 implementation note
The `phase-5/dashboard-and-exports` branch adds dynamic dashboard counts and recent runs, searchable debate history, evidence explorer, Judge Room, analytics, a JSON progress endpoint with client polling, and Markdown/JSON exports. Analytics counts only numeric usage fields supplied by the provider and does not invent monetary costs. Exports preserve status/errors and include evidence-verification caveats. Tests are included but have not been run in the owner's Windows environment. Keep this branch isolated; do not merge it into Phase 4, Phase 3, Phase 2, or main without explicit owner approval.


### Phase 6 implementation status (runtime verification pending)
The `phase-6/hardening-and-release` branch adds:
- Security headers, a self-only script CSP, secure cookie defaults, CSRF/XSS regression tests, and production-mode secret validation.
- Prompt-injection boundary wording for rebuttal/final-position prompts.
- SQLite WAL where supported and a 30-second busy timeout.
- Idempotent interrupted-work recovery, invoked by the Windows startup script after a port-8000 listener check.
- SQLite online backup and guarded restore commands with integrity checks and a pre-restore safety backup.
- Mocked provider auth/rate-limit/timeout tests and local recovery/security/backup tests.
- A Windows GitHub Actions workflow for clean setup, full mocked tests, Django checks, and migration consistency.

Do not mark Phase 6 accepted until the complete test suite, clean Windows installation, provider failure tests, and a manual backup/restore rehearsal have been executed. This application remains local-only and has no multi-user authentication. See `docs/phase-6-hardening-and-release.md`.


### Phase 7 — Demo experience (implementation added; verification pending)
The `phase-7/demo-experience` branch is based directly on `phase-6/hardening-and-release`. It adds a preloaded demo route at `/demo/` with static sample chat responses, a structured debate transcript, an illustrative Judge report and weighted rubric, a claim-level evidence ledger, a guided walkthrough, and a curated topic library. The demo does not require an OpenCode API key, call the provider, create debate records, or consume API credits. All sample content and scores are fictional teaching material and must not be presented as live model output or verified research. The dashboard links to the demo and keeps live debates on the existing OpenCode workflow. Tests are included in `demos/tests.py`; run the Windows setup, `python manage.py check`, `python manage.py test demos`, and the full `python manage.py test` suite. Do not mark Phase 7 accepted until those checks and a manual browser review pass. The Phase 6 Windows workflow was extended to include Phase 7 branch pushes. Keep this branch isolated; do not merge or open a PR without explicit owner approval.
