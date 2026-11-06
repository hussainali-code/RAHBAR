"""Hosted free-tier provider — OpenAI-compatible API (Groq, Google AI Studio, OpenRouter).

The key arrives as LLM_API_KEY from a Kubernetes Secret created on the command
line. It never appears in a file you commit, and never in a log line.
"""

from __future__ import annotations

import logging

import httpx

from ...config import Settings
from ...observability import FALLBACKS, LLM_TOKENS
from ...schemas import Answer, Passage
from .ollama import _build_user_prompt, _safe_fallback, _SYSTEM

log = logging.getLogger("rahbar.hosted")


class HostedProvider:
    name = "hosted"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def generate(self, question: str, passages: list[Passage]) -> Answer:
        prompt = _build_user_prompt(question, passages)
        schema = Answer.model_json_schema()

        headers = {
            "Authorization": f"Bearer {self.settings.llm_api_key}",
            "Content-Type": "application/json",
        }
        base = self.settings.hosted_base_url.rstrip("/")

        for attempt in range(2):  # one retry on validation failure
            try:
                resp = httpx.post(
                    f"{base}/chat/completions",
                    headers=headers,
                    json={
                        "model": self.settings.llm_model,
                        "messages": [
                            {"role": "system", "content": _SYSTEM},
                            {"role": "user", "content": prompt},
                        ],
                        "response_format": {
                            "type": "json_schema",
                            "json_schema": {
                                "name": "Answer",
                                "schema": schema,
                                "strict": True,
                            },
                        },
                        "temperature": self.settings.temperature,
                    },
                    timeout=90.0,
                )
                resp.raise_for_status()
                payload = resp.json()
                usage = payload.get("usage") or {}
                if isinstance(usage.get("prompt_tokens"), int):
                    LLM_TOKENS.labels(provider=self.name, direction="input").inc(
                        usage["prompt_tokens"]
                    )
                if isinstance(usage.get("completion_tokens"), int):
                    LLM_TOKENS.labels(provider=self.name, direction="output").inc(
                        usage["completion_tokens"]
                    )
                raw = payload["choices"][0]["message"]["content"]
                return Answer.model_validate_json(raw)
            except Exception as exc:
                log.warning("hosted attempt %d/%d failed: %s", attempt + 1, 2, exc)
                if attempt == 1:
                    FALLBACKS.inc()
                    return _safe_fallback()
        return _safe_fallback()
