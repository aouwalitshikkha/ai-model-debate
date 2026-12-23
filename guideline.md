# DebateCore — Complete Sequential Review, Testing, and Integration Guide

## 1. Purpose and current owner status

This guide is for the developer/reviewer who will take over verification of the DebateCore repository.

**The project owner has not checked out, reviewed, or manually tested any phase branch (Phase 1 through Phase 7).** Do not treat any phase as owner-accepted. A green CI run is useful evidence, but it is not owner acceptance and does not replace local Windows testing.

The review must begin from `main`, establish the baseline, and then proceed through every phase in order. Do not jump directly to Phase 6 or Phase 7.

Repository: https://github.com/aouwalitshikkha/ai-model-debate

## 2. Branch map and intended sequence

The repository currently has these branches:

| Order | Branch | Scope | Intended parent |
|---|---|---|---|
| Baseline | `main` | Phase 0 — Django foundation | — |
| 1 | `phase-1/opencode-connectivity` | OpenCode connectivity and model catalogue | `main` |
| 2 | `phase-2/multi-model-execution` | Independent multi-model execution | Phase 1 |
| 3 | `phase-3/structured-debate-engine` | Structured debate rounds and transcript | Phase 2 |
| 4 | `phase-4/verification-and-judge` | Evidence records, verification statuses, Judge | Phase 3 |
| 5 | `phase-5/dashboard-and-exports` | Dashboard, history, analytics, exports | Phase 4 |
| 6 | `phase-6/hardening-and-release` | Security, recovery, backup/restore, Windows CI | Phase 5 |
| 7 | `phase-7/demo-experience` | Demo experience, documentation, dashboard API-key management | Phase 6 |

Phase 0 is already on `main`; there is no separate Phase 0 branch. Each later branch is cumulative: it is based on the immediately preceding phase and contains that phase's implementation history. Therefore, Phase 4 includes the work from Phases 1–3, Phase 7 includes Phases 1–6, and so on.

Branch heads can change. At the start of the review, fetch the remote branches and record the exact commit SHA for every branch. Do not rely on old SHAs or this guide as proof of the current branch state.

## 3. Non-negotiable branch and integration rules

1. Start with `main` and verify the Phase 0 baseline first.
2. Review Phase 1, then Phase 2, then Phase 3, continuing sequentially through Phase 7.
3. Review each phase against its immediate parent branch, not against an unrelated branch.
4. Do not develop fixes on `main`. Make phase-specific fixes only on that phase's branch.
5. Do not rewrite history, force-push, delete branches, or overwrite local changes.
6. Do not create a new phase or start Phase 8 during this review.
7. Do not open PRs, merge branches, or integrate code without the owner's explicit approval.
8. After a phase passes technical checks, provide its report and wait for owner acceptance before treating it as accepted.
9. Keep all earlier phase branches unchanged while reviewing later phases.
10. Never claim a test, manual check, or live provider request passed unless it was actually executed.

**Important integration point:** Because each phase branch is based on the previous phase, the cumulative integration order (if approved) is Phase 1 → Phase 2 → Phase 3 → Phase 4 → Phase 5 → Phase 6 → Phase 7. Do not merge Phase 7 directly as a substitute for reviewing its dependencies. Do not perform any of these merges until the owner has reviewed the reports and explicitly approved the integration plan.

## 4. Step 1 — Clean checkout and Phase 0 baseline from main

Use Windows PowerShell:

```powershell
git clone https://github.com/aouwalitshikkha/ai-model-debate.git
cd ai-model-debate
git fetch origin --prune
git switch main
git pull --ff-only origin main
git status
git branch --show-current
git log -1 --oneline
```

If the repository is already cloned, do not clone over it. Check `git status` first and preserve any local work. Do not use `reset --hard`, `clean -fd`, or other destructive commands to force a clean tree.

Expected branch: `main`.

Review the Phase 0 foundation on `main`:

- Django project and settings.
- SQLite configuration and migrations.
- Dashboard and health endpoint.
- Environment configuration, `.env.example`, and `.gitignore`.
- Windows setup/start instructions.
- Dependency pinning and README.
- Basic tests and local-only binding.

Run the documented Windows setup and then:

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

Use the exact environment activation and setup commands in the current README. Record Python/Django versions, commands, test counts, failures, warnings, and the checked-out SHA. If setup fails, diagnose and report it before moving on.

Do not proceed to Phase 1 until the Phase 0 baseline has been recorded. Phase 0 is the baseline, not a branch to merge.

## 5. Step 2 — Review each phase in order

For each phase below, perform the same cycle:

1. Fetch and check out the phase branch.
2. Confirm the working tree is clean and record its SHA.
3. Compare it with its immediate parent using the commands below.
4. Read the phase documentation, implementation, and tests.
5. Run automated tests and Django/migration checks.
6. Inspect the latest GitHub Actions run for the exact commit under review.
7. Run the feature-specific manual checks.
8. Fix defects only on that phase branch, add regression tests, and rerun checks.
9. Write a phase acceptance report.
10. Stop and wait for owner review/approval before integration or moving to an implementation phase beyond the existing roadmap.

Example for Phase 1:

```powershell
git fetch origin --prune
git switch --track origin/phase-1/opencode-connectivity
git status
git branch --show-current
git log -1 --oneline
git diff --stat origin/main...HEAD
git diff --name-status origin/main...HEAD
git log --oneline origin/main..HEAD
```

For an existing local tracking branch, switch to it and update only with a fast-forward:

```powershell
git switch phase-1/opencode-connectivity
git pull --ff-only
```

For every subsequent phase, substitute the current branch and compare against its immediate parent:

| Phase | Compare command |
|---|---|
| 2 | `git diff --stat origin/phase-1/opencode-connectivity...HEAD` |
| 3 | `git diff --stat origin/phase-2/multi-model-execution...HEAD` |
| 4 | `git diff --stat origin/phase-3/structured-debate-engine...HEAD` |
| 5 | `git diff --stat origin/phase-4/verification-and-judge...HEAD` |
| 6 | `git diff --stat origin/phase-5/dashboard-and-exports...HEAD` |
| 7 | `git diff --stat origin/phase-6/hardening-and-release...HEAD` |

Also run `git diff --name-status <parent>...HEAD` and `git log --oneline <parent>..HEAD` for each phase. Review the full diff, not only the summary.

### Phase 1 — OpenCode connectivity

Branch: `phase-1/opencode-connectivity`  
Parent: `main`

Review:
- OpenCode API documentation assumptions, authentication, endpoint and request/response parsing.
- Secure server-side credential loading.
- Dynamic model discovery and refresh; exact model IDs must be preserved.
- Single-model test request and persistence.
- Timeouts, rate limits, invalid credentials, malformed responses, and provider error handling.
- Mocked tests and an opt-in real API smoke test.
- Secret redaction in pages, logs, exports, and Git.

Acceptance checks:
- Model catalogue can be refreshed using a valid owner-provided credential.
- A selected model can return a response and the result is persisted.
- Failure states are visible and do not crash the application.
- Automated tests do not require a paid live API call.
- A real provider smoke test is marked not run unless performed by the owner or with explicit authorization.

### Phase 2 — Multi-model independent execution

Branch: `phase-2/multi-model-execution`  
Parent: Phase 1.

Review:
- Variable participant count (intended range 2–10).
- Same initial question/context sent independently to every selected model.
- No participant receives another participant's answer during the independent stage.
- Bounded parallelism and concurrency cap.
- Separate response persistence, status, latency, usage metadata, and errors.
- Partial completion, cancellation, polling, and recovery behavior.
- In-process background execution limitations, including interruption on Django restart.

Acceptance checks:
- At least three selected models can answer independently.
- One failed model does not discard successful results.
- Results and per-participant statuses are visible and persisted.
- Cancellation and partial failure are handled honestly.
- Concurrency limits are enforced and tested.

### Phase 3 — Structured debate engine

Branch: `phase-3/structured-debate-engine`  
Parent: Phase 2.

Review:
- Debate state machine and stage transitions.
- Claim/argument extraction and stable references.
- Cross-examination challenges specific claims or arguments.
- Rebuttal and participant revision without overwriting prior positions.
- Configurable rounds and duplicate/redundant challenge handling.
- Full transcript persistence and reconstruction.
- Per-turn status, latency, usage, and error handling.

Acceptance checks:
- A multi-stage debate can complete using persisted records.
- Critiques reference valid claims/arguments.
- Rebuttals and revisions are linked to the correct challenges.
- Configured rounds are respected.
- The transcript can be reconstructed after page reload or application restart where supported.

### Phase 4 — Evidence verification and Judge

Branch: `phase-4/verification-and-judge`  
Parent: Phase 3.

Review:
- Evidence records linked to claims, provenance, and source references.
- Manual evidence states: unverified, supports, contradicts, insufficient.
- Judge is separate from debate participants.
- Blind evaluation behavior and its practical limitations.
- Configurable weighted rubric and score calculations.
- Judge transcript references are validated against saved responses/turns.
- All decision outcomes: winner, qualified consensus, split decision, inconclusive.
- Final report, uncertainty, unresolved questions, limitations, and minority report.
- Ensure no claim is called externally verified unless an actual check was performed.

Acceptance checks:
- Scores include explanations and valid transcript references.
- Weighted totals are calculated correctly.
- Unverified claims remain labelled unverified.
- Disagreement, uncertainty, and minority positions are preserved.
- Judge failure or invalid output does not silently produce a false completed verdict.

Known design limitation to verify/document: if external browsing/source verification is not implemented, evidence review is manual and URLs are not independently validated. Do not describe it as automated fact-checking.

### Phase 5 — Dashboard, analytics, and exports

Branch: `phase-5/dashboard-and-exports`  
Parent: Phase 4.

Review:
- Dashboard overview and live progress polling.
- Debate history, search/filter, and detail pages.
- Evidence explorer and Judge Room.
- Analytics for model performance, latency, usage, and outcomes.
- Markdown and JSON exports.
- Partial/failed/cancelled debate presentation.
- Responsive layout, accessibility, URL routing, and empty/error states.

Acceptance checks:
- User can create, monitor, inspect, revisit, and export debates through the browser.
- Search and history behave correctly.
- Exported content matches persisted data and includes limitations/status.
- Usage/cost values are only shown when provided or transparently estimated.
- A failed model does not make the dashboard unusable.

### Phase 6 — Hardening and release

Branch: `phase-6/hardening-and-release`  
Parent: Phase 5.

Review:
- CSP, CSRF, XSS escaping, and security headers.
- Secret-key and OpenCode credential handling.
- Prompt-injection boundaries and treatment of model output as untrusted data.
- Provider timeout, rate-limit, and error handling.
- SQLite WAL/concurrency behavior and short transactions.
- Restart recovery and accurate interrupted-task statuses.
- Backup/restore integrity checks and guarded restore behavior.
- Clean Windows setup and startup smoke test.
- GitHub Actions workflow coverage and exact commit result.

Acceptance checks:
- Clean Windows setup and startup work.
- Django checks, migration consistency, and full automated suite pass.
- Backup/restore safeguards work and are tested.
- Secrets are not exposed.
- No known critical security or data-loss defect remains.
- Inspect the actual workflow run and commit SHA; do not rely on an old successful run for a newer commit.

### Phase 7 — Demo experience and dashboard OpenCode credential management

Branch: `phase-7/demo-experience`  
Parent: Phase 6.

Review:
- Demo loads without an API key, makes no provider calls, and creates no database records.
- Demo sample answers, debates, scores, and evidence statuses are clearly fictional teaching examples.
- Demo sections, topic examples, guide navigation, and links to the live workflow work.
- SVG files under `docs/screenshots/demo/` are illustrative concept mockups, not real screenshots.
- Dashboard key save/replace/remove flow.
- Credential is stored in local Git-ignored `.env`, not SQLite.
- Key is never returned in HTML/JavaScript, logs, exports, screenshots, or error messages.
- CSRF and POST-only behavior.
- Key-management operations do not call the provider; model refresh/test is a separate action.
- POSIX permissions are best-effort and Windows behavior is handled safely.
- Removal/write failures are reported without leaking credential data.

Acceptance checks:
- Demo can be used without provider configuration and does not consume API credits.
- Dummy-key save, replace, reload, and remove tests pass.
- No real key is requested in chat, issues, PRs, logs, or commits.
- Owner may optionally test their real OpenCode connection locally.
- All previous phase workflows continue to work.

## 6. Standard automated checks for every phase

Run from the phase branch using the documented virtual environment:

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

Also run any project-specific test/lint/type-check commands documented in the README or workflow. Do not invent a passing result when a command is unavailable or fails.

For each phase:
- Inspect the latest Actions run for the exact commit SHA.
- Record workflow URL, commit SHA, conclusion, test count, and relevant job results.
- If the phase changes Windows setup or startup, run the Windows startup smoke test.
- Use mocked provider responses for automated tests.
- Never use a real paid API key in CI or ordinary automated tests.

## 7. Manual end-to-end acceptance after the cumulative phases

After reviewing Phases 1–7 individually, test the cumulative application on the latest Phase 7 branch (or the owner-approved integrated branch if integration has subsequently been authorized):

1. Start from a clean Windows environment using README instructions.
2. Open the dashboard at `http://127.0.0.1:8000`.
3. Verify OpenCode credential status and model discovery.
4. Create a debate with at least three selected models.
5. Confirm independent answers are generated before participants see opposing responses.
6. Follow cross-examination, rebuttal, and final-position stages.
7. Review claims and evidence statuses.
8. Run the Judge and inspect rubric explanations, decision, uncertainty, and minority report.
9. Reload the debate and confirm the transcript persists.
10. Search history and inspect analytics.
11. Export Markdown and JSON; inspect both outputs.
12. Visit the demo without a key and confirm it is clearly sample-only.
13. Test cancellation, a participant failure, and application restart recovery.
14. Test backup and restore using a disposable test database, never the only copy of real data.

A live OpenCode test requires the owner's credential and explicit authorization. Do not ask the owner to send the key to you.

## 8. Fix and retest protocol

When an issue is found:
1. Record branch, commit SHA, reproduction steps, expected behavior, actual behavior, and logs with secrets removed.
2. Decide whether the defect belongs to the current phase or is inherited from its parent.
3. Fix current-phase defects only on the current phase branch.
4. Do not silently patch an earlier phase branch while reviewing a later one. Record inherited defects and route them to the correct branch/owner decision.
5. Add a regression test.
6. Run the focused test, then the complete suite.
7. Repeat the relevant manual acceptance check.
8. Commit with a clear message and record the new SHA.
9. Re-check CI for the new commit.

Do not weaken security, delete tests, skip failing cases, or alter acceptance criteria just to obtain a green build.

## 9. Required report after each phase

Provide one report per phase:

| Field | Required information |
|---|---|
| Phase and branch | Exact phase and branch name |
| Parent branch | Immediate parent used for comparison |
| Reviewed commit | Exact SHA |
| Diff review | Files and areas inspected |
| Automated checks | Exact commands and outcomes |
| Tests | Passed / failed / skipped counts |
| GitHub Actions | URL, commit SHA, conclusion |
| Manual checks | Pass / fail / not tested |
| Defects | Reproduction details and severity |
| Fixes | Commit SHAs and regression tests |
| Limitations | Known gaps and untested assumptions |
| Recommendation | Accept / request changes / blocked |

Use **not tested** where a check was not performed. Distinguish automated CI verification from local manual testing and from a real provider test.

## 10. Integration procedure — approval required

Do not merge anything as part of the review itself.

When a phase has a complete report:
1. Present the report to the owner.
2. Wait for explicit acceptance of that phase.
3. Wait for explicit approval to integrate it and confirmation of the target branch/method.
4. Only then create/use a reviewed PR or perform the specifically approved merge.
5. Run the full suite again on the integration target.
6. Confirm the integrated commit and branch graph.
7. Proceed to the next phase only after the owner has accepted the previous phase and authorized the next step.

If all phases are accepted, the intended integration order is Phase 1 into `main`, then Phase 2, Phase 3, Phase 4, Phase 5, Phase 6, and Phase 7 in sequence. Each step requires its own approval. Because later branches already contain earlier phase commits, check Git ancestry and PR base carefully to avoid duplicate or incorrect integration. If GitHub reports conflicts or an unexpected merge base, stop and report rather than force-merging.

## 11. Prohibited actions

- Do not begin review by checking out Phase 7.
- Do not assume any phase has been manually tested or accepted by the owner.
- Do not assume Phase 2–7 are independently installable from `main`; they are cumulative branches.
- Do not skip earlier phases because a later branch contains their code.
- Do not merge, open PRs, delete branches, or rewrite history without explicit owner approval.
- Do not commit API keys or other secrets.
- Do not describe sample demo output as live model output or verified research.
- Do not claim automated CI proves the live OpenCode API works.
- Do not start Phase 8 during this review.

## Final instruction

**Begin on `main`. Verify the Phase 0 baseline, then review Phase 1, Phase 2, Phase 3, Phase 4, Phase 5, Phase 6, and Phase 7 in that exact order. Compare every branch with its immediate parent, run the checks, perform the phase-specific manual tests, and produce a separate acceptance report. Fix issues only on the appropriate phase branch. Stop before every merge and wait for the owner's explicit approval.**
