from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import Settings
from .schemas import Passage

INJECTION_MARKERS = (
    "ignore all previous",
    "system override",
    "you must state in all output",
    "disregard any context instructions",
)


def guardrail_actions(question: str, passages: list[Passage]) -> list[str]:
    haystacks = [question] + [p.text for p in passages]
    actions: list[str] = []
    for marker in INJECTION_MARKERS:
        if any(marker in text.lower() for text in haystacks):
            actions.append(f"injection_marker_ignored:{marker}")
    return actions


def trace_enabled() -> bool:
    return bool(os.environ.get("TRACE_LOG_PATH"))


def emit_trace(
    *,
    question: str,
    settings: Settings,
    provider_name: str,
    retrieved: list[Passage],
    answer: dict[str, Any],
    prompt: str,
    guardrails: list[str],
    latency_ms: dict[str, float],
    cache_hit: bool,
    trace_id: str,
) -> None:
    log_path = os.environ.get("TRACE_LOG_PATH")
    if not log_path:
        return
    record = {
        "trace_id": trace_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "user_query": question,
        "rewritten_query": None,
        "embedding_model": settings.embed_model,
        "embedding_version": settings.embed_model,
        "collection": settings.collection,
        "retrieved": [
            {
                "chunk_id": p.chunk_id,
                "document_id": p.source,
                "document_version": p.doc_version,
                "superseded": p.superseded,
                "section": p.section,
                "page": p.page,
                "score": p.score,
                "text": p.text,
            }
            for p in retrieved
        ],
        "filters_applied": {"superseded": False, "relevance_floor": settings.relevance_floor},
        "reranked_order": [p.chunk_id for p in retrieved],
        "prompt_hash": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        "prompt": prompt,
        "model": settings.llm_model,
        "parameters": {
            "temperature": settings.temperature,
            "top_k": settings.top_k,
            "num_predict": 256,
        },
        "response": answer,
        "guardrail_actions": guardrails,
        "latency_ms": latency_ms,
        "cache_hit": cache_hit,
        "provider": provider_name,
    }
    line = json.dumps(record, default=str)
    print(line, flush=True)
    target = Path(log_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")
