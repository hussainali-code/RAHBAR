"""Strict LLM-as-judge faithfulness verdicts using the live Ollama chat model."""

from __future__ import annotations

import json
import re
import time
from typing import Any

import httpx


def _extract_json(text: str) -> dict[str, Any]:
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    raw = fenced.group(1) if fenced else text
    start = raw.find("{")
    end = raw.rfind("}")
    if start == -1 or end == -1:
        raise ValueError(f"judge did not return JSON: {text[:200]}")
    return json.loads(raw[start:end + 1])


def judge_faithfulness(
    question: str,
    answer: str,
    retrieved: list[dict[str, Any]],
    ollama_url: str,
    model: str,
) -> dict[str, Any]:
    contexts = [
        f"[{index}] source={ret.get('source')} section={ret.get('section')} "
        f"page={ret.get('page')}\n{ret.get('text', '')}"
        for index, ret in enumerate(retrieved, start=1)
    ]
    prompt = (
        "You are a strict faithfulness judge for a university RAG assistant. "
        "Decide whether every factual claim in the answer is supported by the retrieved context. "
        "Return only JSON of the form "
        '{"faithful": true|false, "reason": "one short sentence"}.\n\n'
        f"Question: {question}\n\n"
        f"Answer: {answer}\n\n"
        "Retrieved context:\n" + "\n\n".join(contexts) + "\n"
    )
    try:
        for attempt in range(4):
            try:
                response = httpx.post(
                    f"{ollama_url.rstrip('/')}/api/generate",
                    json={
                        "model": model,
                        "prompt": prompt,
                        "format": "json",
                        "stream": False,
                        "options": {"temperature": 0.0},
                    },
                    timeout=300.0,
                )
                response.raise_for_status()
                payload = _extract_json(response.json()["response"])
                break
            except (httpx.ReadTimeout, httpx.HTTPStatusError) as exc:
                if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code < 500:
                    raise
                if attempt == 3:
                    raise
                time.sleep(5 * (attempt + 1))
    except Exception as exc:
        raise RuntimeError(
            f"live LLM judge failed for model '{model}' at {ollama_url}: {exc}. "
            "No heuristic verdict is substituted for the judge."
        ) from exc

    if "faithful" not in payload:
        raise RuntimeError(f"judge response missing 'faithful': {payload}")
    faithful = payload["faithful"]
    if isinstance(faithful, str):
        faithful = faithful.strip().lower() in {"true", "yes", "1"}
    return {
        "faithful": bool(faithful),
        "reason": str(payload.get("reason", "")),
        "model": model,
    }
