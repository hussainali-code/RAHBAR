"""Stage 4: Embed with the pinned model only. Uses Ollama batch API."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone

import httpx

from .config import IndexerSettings

BATCH_SIZE = 8


def _log(msg: str, **fields: object) -> None:
    print(json.dumps({
        "ts": datetime.now(timezone.utc).isoformat(),
        "logger": "rahbar.indexer",
        "msg": msg,
        **fields,
    }), flush=True)


def embed(texts: list[str], settings: IndexerSettings) -> list[list[float]]:
    """Embed all texts in batches. Returns one vector per input text."""
    all_vectors: list[list[float]] = []
    batch_count = (len(texts) + BATCH_SIZE - 1) // BATCH_SIZE
    for batch_number, i in enumerate(range(0, len(texts), BATCH_SIZE), 1):
        batch = texts[i : i + BATCH_SIZE]
        for attempt in range(1, 4):
            try:
                resp = httpx.post(
                    f"{settings.ollama_url}/api/embed",
                    json={"model": settings.embed_model, "input": batch},
                    timeout=180.0,
                )
                resp.raise_for_status()
                vectors = resp.json()["embeddings"]
                if len(vectors) != len(batch):
                    raise ValueError(
                        f"Ollama returned {len(vectors)} vectors for {len(batch)} texts"
                    )
                all_vectors.extend(vectors)
                _log("embedded batch", batch=batch_number, batches=batch_count,
                     vectors=len(vectors))
                break
            except (httpx.TransportError, httpx.HTTPStatusError) as exc:
                if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code < 500:
                    raise
                if attempt == 3:
                    raise
                _log("embedding retry", batch=batch_number, attempt=attempt,
                     error=str(exc))
                time.sleep(2 ** attempt)
    return all_vectors
