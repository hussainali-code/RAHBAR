# ADR 0004 — LLM provider selection and PII handling

**Date:** 2026-11-05  
**Status:** Accepted

## Context

Two provider modes are needed:
- **Local (Ollama):** No data leaves the machine; suitable for development and sensitive data.
- **Hosted (Groq / Google AI Studio / OpenRouter):** Higher throughput; data is sent to a
  third-party API over HTTPS.

PII concern: student questions may contain names, ID numbers, or personal situations.
Credentials must never appear in source code or git history.

## Decision

Default to **Ollama** (`ollama-host` with the LLM running on the host machine, or
`ollama-incluster` for in-cluster). The hosted provider is available via
`LLM_PROVIDER=hosted` with the API key injected from a Kubernetes Secret
(`make secret` — creates the Secret from an environment variable, never from a file).

The key is stored in `Settings.llm_api_key` with `repr=False` so it never appears in log
lines. It is never committed to Git (`.gitignore` excludes `*secret*.yaml`).

Both providers: structured JSON output via `format=` (Ollama) or `response_format=`
(OpenAI-compatible), Pydantic validation of the `Answer` schema, 1 retry on failure,
safe fallback, 90-second timeout.

## Consequences

- **Good:** Ollama keeps all data on-premises by default — appropriate for real student data.
- **Good:** Hosted provider is a one-line ConfigMap change (`LLM_PROVIDER=hosted`).
- **Risk:** Hosted mode sends question text to a third party over HTTPS. Documented here
  and in `docs/AI-USAGE.md`. Institutions handling sensitive student data should use Ollama.
- **Implementation:** `api/app/providers/llm/ollama.py`, `api/app/providers/llm/hosted.py`.

