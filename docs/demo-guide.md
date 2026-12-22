# DebateCore demo guide

This guide explains how to open and review the Phase 7 demo experience.

## What the demo is

The demo is a preloaded, read-only product tour. It uses fictional sample conversations and scores so you can inspect the intended workflow without configuring an OpenCode API key or spending API credits.

**Important:** The sample answers, participant labels, Judge scores, and evidence statuses are illustrative. They are not live model responses, a real Judge evaluation, or independently verified research.

## Open the demo

1. Start DebateCore on your Windows computer:

   ```powershell
   .\start.ps1
   ```

2. Open the dashboard at [http://127.0.0.1:8000/](http://127.0.0.1:8000/).
3. Select **Explore demo**, or go directly to [http://127.0.0.1:8000/demo/](http://127.0.0.1:8000/demo/).

The demo is designed to work without an OpenCode API key. The separate **Start a live debate** link leaves the demo and opens the real OpenCode-powered workflow.

## Demo pages

| Page | URL | What to inspect |
|---|---|---|
| Overview | `/demo/` | Tour introduction and links to each example |
| Demo chat | `/demo/?view=chat` | Three independent sample answers to one question |
| Full debate | `/demo/?view=debate` | Independent positions, cross-examination, rebuttal/revision, and final positions |
| Judge decision | `/demo/?view=judge` | Qualified-consensus outcome, participant scores, weighted rubric, and minority report |
| Evidence review | `/demo/?view=evidence` | Example claim statuses: Supports, Insufficient, and Unverified |
| Walkthrough | `/demo/?view=guide` | Seven stages of a DebateCore run |
| Topic library | `/demo/?view=topics` | Curated example topics and prompt ideas |

## Suggested review sequence

1. Start with **Demo chat** and compare the three positions.
2. Open **Full debate** and follow how the participants challenge and revise their views.
3. Open **Evidence review**. Check that an unverified claim is not presented as a confirmed fact.
4. Open **Judge decision**. Review the rubric weights, score explanations, uncertainty, and minority report.
5. Finish with **Walkthrough** to see how the stages fit together.
6. Return to the dashboard and use the live-debate link only when you intend to call OpenCode models. Live requests may incur provider usage charges.

## Demo preview images

The repository includes five illustrative SVG UI mockups in `docs/screenshots/demo/`. They are provided to make the README and guide easier to preview without running the app. They are **not genuine screenshots** and should not be treated as proof that the current interface has been visually tested.

### Overview

![DebateCore demo overview mockup](screenshots/demo/01-demo-overview.svg)

### Independent chat

![DebateCore chat mockup](screenshots/demo/02-demo-chat.svg)

### Structured debate

![DebateCore debate mockup](screenshots/demo/03-full-debate.svg)

### Judge report

![DebateCore Judge report mockup](screenshots/demo/04-judge-report.svg)

### Evidence review

![DebateCore evidence review mockup](screenshots/demo/05-evidence-review.svg)

If genuine application screenshots are captured later, they can replace these preview images after the UI has been reviewed.

## Developer verification

Run these commands from the repository root:

```powershell
python manage.py check
python manage.py test demos
python manage.py test
```

Then manually verify:

- The demo loads without an OpenCode API key.
- Every demo navigation item opens the correct section.
- Topic selection displays the selected curated topic.
- Demo browsing does not create debate records or trigger OpenCode requests.
- The live-debate link goes to the existing real workflow.
- The app remains bound to localhost for local use.

The demo feature is not considered accepted until automated checks and manual browser review pass.
