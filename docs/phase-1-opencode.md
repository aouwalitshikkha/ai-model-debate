# Phase 1 — OpenCode connectivity

## Configuration

1. Open the repository folder and edit `.env`.
2. Add your OpenCode Console API key as `OPENCODE_API_KEY=...`.
3. Keep the key local. Never paste it into the browser, source files, issues, or commits.
4. Restart DebateCore.
5. Open **Model manager** from the dashboard and choose **Refresh model catalogue**.

The application checks the authenticated model catalogue at `GET https://opencode.ai/inference/v1/models`. It stores chat models dynamically; it does not ship a hardcoded catalogue. Image, video, embedding, speech, transcription, and decision models are excluded from the chat picker.

## Single-model smoke test

Choose a discovered model, enter a short prompt, and select **Send test prompt**. The app calls the OpenAI-compatible chat endpoint documented by OpenCode at `POST https://opencode.ai/inference/openai/v1/chat/completions`. The model ID is passed exactly as returned by discovery. The response text, available usage fields, and measured latency are stored in SQLite.

A test prompt can incur provider usage charges. The application does not automatically retry a chat POST because retrying could duplicate a billable request. Catalogue GET requests have a small bounded retry policy.

## Security and behavior

- The API key is read from `.env` through the server environment and is never returned to a template or browser JavaScript.
- Only HTTPS base URLs are accepted.
- HTTP error messages are deliberately sanitized; response bodies and authorization headers are not logged or displayed.
- Previous model records are disabled when absent from a refreshed catalogue, not deleted, so test history remains intact.
- Only model types reported as `chat` (or models with no type field) enter the chat picker.
- Usage fields are saved only when OpenCode actually returns them. No price or token usage is invented.

## Troubleshooting

- **API key missing:** add `OPENCODE_API_KEY` to `.env`, save, and restart the local server.
- **401/403:** verify the key and account entitlement. OpenCode documents that some free-tier chat models are only usable from within OpenCode itself; an external client may receive 403.
- **429:** wait for the provider limit to reset.
- **No models:** refresh the catalogue and check account access and the current OpenCode model list.
- **Timeout/network:** check internet access. The configured timeout defaults to 45 seconds and can be set with `OPENCODE_TIMEOUT_SECONDS` (5–180).

## Current scope

This phase adds connectivity, model discovery, a model registry, one-model testing, usage capture, and mocked tests. It does not add multi-model execution, debate rounds, parallel requests, Judge, external fact verification, or final synthesis.
