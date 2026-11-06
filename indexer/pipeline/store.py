"""Stage 5: Store. The only code in the whole system that writes to Chroma."""

from __future__ import annotations

from datetime import datetime, timezone
import uuid
from typing import Any

import chromadb  # type: ignore[import-untyped]
from chromadb.config import Settings as ChromaSettings  # type: ignore[import-untyped]

from .config import IndexerSettings
from .models import Chunk


def get_client(settings: IndexerSettings) -> Any:
    return chromadb.HttpClient(
        host=settings.chroma_host,
        port=settings.chroma_port,
        settings=ChromaSettings(anonymized_telemetry=False),
    )


def store(chunks: list[Chunk], vectors: list[list[float]], settings: IndexerSettings) -> int:
    """Write every chunk with its vector and metadata.

    Strategy (ADR 0001): delete-then-recreate the collection so the old index
    never co-exists with partially-written new data. The API's /readyz returns
    503 during the brief window — this is correct and expected behaviour.

    Records embed_model and dimension in collection metadata so the API's
    embedding-pin check (section 4.4) can compare them against EMBED_MODEL.
    """
    client = get_client(settings)
    dim = len(vectors[0]) if vectors else 0

    # delete old collection if it exists; ignore error if it does not
    try:
        client.delete_collection(settings.collection)
    except Exception:
        pass

    collection = client.create_collection(
        name=settings.collection,
        metadata={
            "embed_model": settings.embed_model,
            "dimension": dim,
            "index_version": f"{datetime.now(timezone.utc).isoformat()}-{uuid.uuid4().hex}",
            "hnsw:space": "cosine",
        },
    )

    _BATCH = 500
    for i in range(0, len(chunks), _BATCH):
        batch_chunks = chunks[i : i + _BATCH]
        batch_vectors = vectors[i : i + _BATCH]
        collection.add(
            ids=[c.id for c in batch_chunks],
            documents=[c.text for c in batch_chunks],
            embeddings=batch_vectors,
            metadatas=[c.metadata() for c in batch_chunks],
        )

    return len(chunks)
