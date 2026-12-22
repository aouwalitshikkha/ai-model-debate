# Phase 2 — Multi-model independent execution

## Scope

Submit one question to multiple selected OpenCode chat models independently. Each model receives the same original question as its only user message; no participant output is included in another participant's prompt.

## Use

1. Configure OPENCODE_API_KEY and refresh the model catalogue in Model manager.
2. Open New independent run from the dashboard.
3. Enter a question and select 2–10 enabled models.
4. Set maximum simultaneous requests (1–5; default 3).
5. Start the run and monitor participant status and responses.
6. Request cancellation if needed. Queued workers check cancellation before sending a request. An HTTP request already in progress cannot be forcibly cancelled and may finish.

## Persistence and failure behavior

- Debate configuration, participant status, response text, usage metadata, latency, and sanitized errors are saved in SQLite.
- Each successful response is persisted independently as soon as it returns.
- A failed participant does not erase another participant's response.
- Run status is completed when all participants complete, partial when at least one completes but not all, and failed when none complete. A user-cancelled run remains cancelled.
- A bounded Python thread pool enforces the concurrency limit. Each worker creates its own OpenCode client.
- The API key is never sent to the browser.

## Tests

Run python manage.py test debates opencode and python manage.py check after installing requirements and applying migrations. Tests mock provider calls and do not intentionally incur API usage. A real run is opt-in and may be billable.

## Limitations

- This is an independent-response runner, not a debate engine. Claims, critiques, rebuttals, judging, verification, and synthesis are out of scope.
- Cancellation prevents queued work from starting, but cannot abort a request already submitted to the provider. The configured request timeout still applies.
- Background execution uses an in-process daemon thread. If the Django process exits, in-flight work is interrupted; durable job queuing and restart recovery are deferred. No Redis/Celery dependency is introduced.
- OpenCode model API families can differ. The existing Phase 1 client currently calls Chat Completions. Confirm the selected models' API family against current OpenCode metadata/documentation before live use.
