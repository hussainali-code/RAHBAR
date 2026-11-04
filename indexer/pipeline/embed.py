"""Stage 4: Embed with the pinned model only. Uses Ollama batch API."""

from __future__ import annotations

import httpx

from .config import IndexerSettings

BATCH_SIZE = 32


def embed(texts: list[str], settings: IndexerSettings) -> list[list[float]]:
    """Embed all texts in batches. Returns one vector per input text."""
    all_vectors: list[list[float]] = []
    for i in range(0, len(texts), BATCH_SIZE):
        batch = texts[i : i + BATCH_SIZE]
        resp = httpx.post(
            f"{settings.ollama_url}/api/embed",
            json={"model": settings.embed_model, "input": batch},
            timeout=120.0,
        )
        resp.raise_for_status()
        all_vectors.extend(resp.json()["embeddings"])
    return all_vectors
