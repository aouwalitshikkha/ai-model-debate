# Phase 1 — OpenCode connectivity

## Configuration

1. Start DebateCore and open **OpenCode connection** from the dashboard (or open **Model manager**).
2. Enter your OpenCode Console API key in the API key field and select **Save API key**.
3. The key is written to the local, Git-ignored `.env` file and activated immediately; no server restart is required.
4. Choose **Refresh model catalogue** to discover the chat models available to your account.
5. To rotate the credential, enter a replacement key and save it. To remove it, select **Remove key**.

The field is write-only: the saved key is never sent back to the page. You can still configure `OPENCODE_API_KEY` in `.env` manually if preferred. Do not paste the key into source files, issues, commits, or screenshots.

The application checks the authenticated model catalogue at `GET https://opencode.ai/inference/v1/models`. It stores chat models dynamically; it does not ship a hardcoded catalogue. Image, video, embedding, speech, transcription, and decision models are excluded from the chat picker.

## Single-model smoke test

Choose a discovered model, enter a short prompt, and select **Send test prompt**. The app calls the OpenAI-compatible chat endpoint documented by OpenCode at `POST https://opencode.ai/inference/openai/v1/chat/completions`. The model ID is passed exactly as returned by discovery. The response text, available usage fields, and measured latency are stored in SQLite.

A test prompt can incur provider usage charges. The application does not automatically retry a chat POST because retrying could duplicate a billable request. Catalogue GET requests have a small bounded retry policy.

## Security and behavior

- The API key is read by the server from the process environment, and the dashboard can save/replace/remove it in the ignored `.env` file.
- The key is never stored in SQLite, returned to a template, or exposed to browser JavaScript. The input is write-only.
- Only HTTPS base URLs are accepted.
- HTTP error messages are deliberately sanitized; response bodies and authorization headers are not logged or displayed.
- Previous model records are disabled when absent from a refreshed catalogue, not deleted, so test history remains intact.
- Only model types reported as `chat` (or models with no type field) enter the chat picker.
- Usage fields are saved only when OpenCode actually returns them. No price or token usage is invented.

## Troubleshooting

- **API key missing:** open OpenCode connection in the dashboard and save a key, or add `OPENCODE_API_KEY` to `.env` manually and restart the local server.
- **401/403:** verify the key and account entitlement. OpenCode documents that some free-tier chat models are only usable from within OpenCode itself; an external client may receive 403.
- **429:** wait for the provider limit to reset.
- **No models:** refresh the catalogue and check account access and the current OpenCode model list.
- **Timeout/network:** check internet access. The configured timeout defaults to 45 seconds and can be set with `OPENCODE_TIMEOUT_SECONDS` (5–180).

## Current scope

This phase adds connectivity, model discovery, a model registry, one-model testing, usage capture, and mocked tests. It does not add multi-model execution, debate rounds, parallel requests, Judge, external fact verification, or final synthesis.
