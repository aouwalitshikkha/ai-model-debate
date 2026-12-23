# DebateCore — Handoff and Verification Guidelines

## Purpose

This file is the handoff guide for the next developer or reviewer working on DebateCore.

**Important:** The project owner has not yet checked out, reviewed, or manually tested the Phase 7 branch. Treat Phase 7 as implementation-complete but **not yet accepted**. Do not assume that the dashboard changes, demo experience, or the full application work correctly on the owner's computer.

The next person must verify the work in sequence, report the results, fix confirmed issues, and only then request approval to integrate branches.

---

## 1. Current branch state

Repository: https://github.com/aouwalitshikkha/ai-model-debate

| Branch | Purpose | Current status |
|---|---|---|
| `main` | Protected baseline | Must remain untouched unless the owner explicitly approves integration |
| `phase-6/hardening-and-release` | Phase 6: hardening and release | Previous completed implementation; Windows CI was successful |
| `phase-7/demo-experience` | Phase 7: demo experience and documentation, plus dashboard OpenCode credential management | Awaiting owner/developer review and manual acceptance |

Phase 7 was created from Phase 6. It therefore already contains the Phase 6 history and all earlier phase work. Do not merge or cherry-pick the earlier phases into Phase 7 again.

Comparison:
https://github.com/aouwalitshikkha/ai-model-debate/compare/phase-6/hardening-and-release...phase-7/demo-experience

Phase 7 branch:
https://github.com/aouwalitshikkha/ai-model-debate/tree/phase-7/demo-experience

**Branch rules**

- Work on `phase-7/demo-experience` while verifying or fixing Phase 7.
- Do not commit Phase 7 fixes to `main` or `phase-6/hardening-and-release`.
- Do not create Phase 8 until Phase 7 has passed acceptance and the owner has approved the next step.
- Do not create a pull request, merge a branch, delete a branch, or rewrite history without explicit owner approval.
- Keep all existing phase branches unchanged.

---

## 2. Step one — Prepare a clean local checkout

Use Windows PowerShell:

```powershell
git clone https://github.com/aouwalitshikkha/ai-model-debate.git
cd ai-model-debate
git fetch origin --prune
git switch --track origin/phase-7/demo-experience
git status
git branch --show-current
```

If the repository is already cloned:

```powershell
git fetch origin --prune
git switch phase-7/demo-experience
git pull --ff-only
git status
```

Expected current branch:

```text
phase-7/demo-experience
```

Before making changes, confirm the working tree is clean. Do not overwrite or discard any local work. If the branch does not exist locally, create the tracking branch with:

```powershell
git switch --track origin/phase-7/demo-experience
```

Record the checked-out commit SHA in the review report.

---

## 3. Step two — Review the branch before running it

Review the complete Phase 7 difference from Phase 6:

```powershell
git diff --stat origin/phase-6/hardening-and-release...HEAD
git diff --name-status origin/phase-6/hardening-and-release...HEAD
git log --oneline origin/phase-6/hardening-and-release..HEAD
```

Pay special attention to:

- `opencode/credentials.py`
- `opencode/views.py`
- `opencode/urls.py`
- `opencode/templates/opencode/models.html`
- `opencode/tests.py`
- `dashboard/views.py`
- `dashboard/templates/dashboard/home.html`
- `config/settings.py`
- `integrations/opencode/client.py`
- `demos/`
- `docs/demo-guide.md`
- `docs/screenshots/demo/`
- `README.md`
- `agent.md`

Check for accidental secrets, unrelated changes, insecure credential handling, missing files, broken URL names, and inconsistencies between documentation and implementation.

Never print, copy into a report, or commit a real API key. Use a dummy test key for automated checks.

---

## 4. Step three — Run the application and automated checks

Follow the repository's Windows setup instructions in `README.md`. Use the provided setup/start scripts rather than inventing a different environment.

At minimum, run:

```powershell
.setup.ps1
```

Then activate the project's documented virtual environment if the setup instructions require it, and run:

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

Use the exact commands documented by the repository if script names or setup steps differ.

Record:
- Python and Django versions.
- Exact commands executed.
- Test count, passed count, failed count, and skipped count.
- Django system-check result.
- Migration consistency result.
- Any warnings or errors.

Do not say tests passed unless the commands actually completed successfully. If a test fails, preserve the traceback and diagnose it before making a fix.

Also inspect the latest GitHub Actions result for the exact commit being reviewed. A successful run for an earlier commit does not verify later changes.

---

## 5. Step four — Manually verify the OpenCode API-key dashboard

This feature was added so the owner can manage the OpenCode credential from the dashboard instead of manually editing `.env`.

Start the local application and open:

```text
http://127.0.0.1:8000/
```

Navigate to **OpenCode connection** / **Model manager**.

Verify each action using a dummy key first:

1. With no key configured, the page clearly reports that no key is configured.
2. Enter a dummy key and save it.
3. Confirm the page reports that a key is configured, without displaying the key value.
4. Inspect the local `.env` file and confirm the dummy key was saved under `OPENCODE_API_KEY`.
5. Reload the page and confirm the key remains configured but is not revealed.
6. Replace it with a second dummy key and confirm the old value is replaced.
7. Remove the key and confirm it is removed from the local environment configuration.
8. Submit a blank key and an invalid action; confirm neither changes the existing credential.
9. Confirm state-changing requests use POST and CSRF protection remains enabled.
10. Confirm the key does not appear in HTML, browser JavaScript, application logs, SQLite records, exports, screenshots, or error messages.

After the dummy-key checks, the owner may enter their real key locally. Do not request the owner's key in chat, a GitHub issue, a pull request, or a commit.

### Live provider test — owner-controlled

Only after the owner enters their own key locally:

1. Refresh the OpenCode model catalogue.
2. Confirm that models are discovered and displayed.
3. Send one small test prompt to one selected model.
4. Record whether the request succeeded, along with non-secret status, latency, and usage metadata if returned.
5. Do not include the API key or sensitive response data in the review report.

A mocked test or a successful dashboard page load is **not** proof that the real OpenCode account works.

---

## 6. Step five — Manually verify the demo experience

Open:

```text
http://127.0.0.1:8000/demo/
```

Review the demo sections and confirm:

- The demo loads without an OpenCode API key.
- Sample chat responses are clearly identified as fictional examples.
- Independent model answers are presented separately.
- The debate transcript includes the intended stages.
- The Judge section explains its sample outcome and rubric.
- Evidence statuses are presented as sample/manual statuses, not real external verification.
- The topic examples and walkthrough navigation work.
- Links from the demo to the real debate workflow work.
- Demo page visits do not create debate records, model runs, or other database writes.
- The demo does not make OpenCode API calls or consume provider credits.

Use browser developer tools or application instrumentation to check network requests and database state where appropriate. Do not infer that no API calls or writes occur merely because the page looks static.

### Documentation preview assets

The files in `docs/screenshots/demo/` are **illustrative SVG concept mockups**, not screenshots captured from the running application. Confirm that all README and guide image links resolve. Do not describe them as verified application screenshots.

---

## 7. Step six — Regression and security review

Because Phase 7 is built on Phase 6, verify that the existing hardening behavior remains intact:

- Local server binds to localhost by default.
- CSRF protection is enabled for state-changing browser requests.
- Content Security Policy and security headers still work.
- User/model-generated content is safely escaped.
- Secrets are not rendered in pages, exports, or logs.
- Restart recovery does not silently rerun interrupted provider work.
- Backup and restore safeguards remain in place.
- Provider timeouts and error handling remain functional.
- No provider call is made by demo pages or credential save/remove actions.
- No new external provider, database, queue, or infrastructure dependency has been introduced.

Do not expose the local application to a LAN or public network during acceptance testing.

---

## 8. Step seven — Fix issues on Phase 7 and retest

If a defect is found:

1. Record the exact reproduction steps and expected/actual behavior.
2. Identify the smallest safe correction.
3. Make the fix on `phase-7/demo-experience` only.
4. Add or update a regression test.
5. Run the relevant test, then the complete test suite.
6. Re-run the affected manual acceptance steps.
7. Commit with a clear message.
8. Update this guide or the relevant documentation if behavior or setup instructions changed.

Do not hide failing tests, weaken security controls to make tests pass, or claim an issue is fixed without retesting it.

---

## 9. Step eight — Produce an acceptance report

Before requesting integration, provide a concise report containing:

| Check | Required report |
|---|---|
| Branch and commit | Exact branch name and SHA |
| Code review | Reviewed files and outstanding concerns |
| Windows setup | Pass/fail and command |
| Django checks | Pass/fail |
| Migration check | Pass/fail |
| Automated tests | Exact passed/failed/skipped counts |
| GitHub Actions | Link and conclusion for the exact commit |
| OpenCode settings UI | Save/replace/remove and secrecy checks |
| Live OpenCode call | Pass/fail/not run; never include the key |
| Demo experience | Manual checks completed and issues |
| Security regression | Pass/fail and findings |
| Remaining limitations | Explicit list |

Use **not tested** where a check was not performed. Do not convert an untested item into a pass.

The owner must review the report and explicitly accept Phase 7 before integration.

---

## 10. Step nine — Integrate branches only after approval

The integration order is deliberate:

1. **Phase 6 is the base.** Phase 7 already starts from Phase 6; do not merge Phase 6 into Phase 7 again.
2. Complete the Phase 7 review and acceptance steps above.
3. Obtain explicit owner approval for the integration target and merge action.
4. Only then integrate `phase-7/demo-experience` into the owner-approved target using a reviewed pull request or approved merge process.
5. Run the full checks again on the resulting target branch.
6. Verify the final commit and confirm no earlier phase branch or `main` was changed unexpectedly.
7. Do not start Phase 8 until the owner confirms the integration and authorizes the next phase.

**Do not merge Phase 7 into Phase 6, main, or any other branch merely because CI is green.** CI is one acceptance signal; it does not replace manual review or owner approval.

If the owner wants a different integration order or target, stop and ask before merging.

---

## 11. What the next developer must not do

- Do not assume the owner has already checked out or tested Phase 7.
- Do not put new work on `main`.
- Do not skip Phase 7 acceptance and start Phase 8.
- Do not merge or open a pull request without explicit approval.
- Do not overwrite local user changes.
- Do not put API keys in Git, chat, issues, PRs, logs, screenshots, or test fixtures.
- Do not use a real paid API key in automated tests.
- Do not call fictional demo output a real model response or verified research.
- Do not claim manual verification based only on GitHub Actions.

## Final handoff instruction

**Start by checking out `phase-7/demo-experience`, review it, run the Windows checks, and manually test the dashboard and demo. Report findings and fix issues on that branch. Stop before merging. Wait for the owner's explicit approval before integrating Phase 7 or beginning Phase 8.**
