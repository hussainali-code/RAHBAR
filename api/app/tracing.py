from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import Settings
from .schemas import Passage

_EMBED_DIGESTS: dict[tuple[str, str], str] = {}


def trace_enabled() -> bool:
    return bool(os.environ.get("TRACE_LOG_PATH"))


def embedding_version(settings: Settings) -> str:
    """Return "<model>@<digest>" for the pinned embedding model.

    The digest comes from Ollama's /api/tags, so a trace records the exact model
    build and not only its name. Only successful lookups are cached; if Ollama
    cannot be asked, the bare model name is returned (the old behaviour).
    """
    key = (settings.ollama_url, settings.embed_model)
    if key in _EMBED_DIGESTS:
        return _EMBED_DIGESTS[key]
    try:
        import httpx

        resp = httpx.get(f"{settings.ollama_url}/api/tags", timeout=2.0)
        resp.raise_for_status()
        wanted = settings.embed_model
        for model in resp.json().get("models", []):
            name = str(model.get("name", ""))
            if name == wanted or name == f"{wanted}:latest" or name.split(":")[0] == wanted:
                version = f"{name}@{str(model.get('digest', ''))[:12]}"
                _EMBED_DIGESTS[key] = version
                return version
    except Exception:
        pass
    return settings.embed_model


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
    index_version: str | None = None,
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
        "embedding_version": embedding_version(settings),
        "collection": settings.collection,
        "collection_index_version": index_version,
        "release_track": os.environ.get("RELEASE_TRACK"),
        "pod": os.environ.get("HOSTNAME"),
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
