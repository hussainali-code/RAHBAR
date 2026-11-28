"""Stage 5: Incremental Store.

Implements Paper Section 4.2.3 & 4.2.4:
- Preserves existing ChromaDB collection (never drops collection unless explicitly requested).
- Incremental update: Re-running ingestion on unchanged corpus embeds zero chunks.
- Changed document replaces only its own chunks in the vector store.
- Deleted document leaves no orphan chunks in the vector store.
- Superseded version is archived and excluded from retrieval through metadata.
- Can restore superseded version (rollback).
"""

from __future__ import annotations

import json
import os
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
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


def get_state_file_path(corpus_dir: str) -> Path:
    """Incremental-update state for one corpus directory.

    INDEX_STATE_NAME lets a second collection built from the same data lake
    (the Part F3 candidate collection) keep its own state, so its first run
    embeds every chunk instead of reporting the corpus as unchanged.
    """
    return Path(corpus_dir) / os.environ.get("INDEX_STATE_NAME", ".index_state.json")


def load_index_state(corpus_dir: str) -> dict[str, Any]:
    path = get_state_file_path(corpus_dir)
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def save_index_state(corpus_dir: str, state: dict[str, Any]) -> None:
    path = get_state_file_path(corpus_dir)
    path.write_text(json.dumps(state, indent=2), encoding="utf-8")


def get_or_create_collection(client: Any, settings: IndexerSettings, dim: int = 768) -> Any:
    """Retrieve existing collection or create new one without deleting existing data."""
    try:
        return client.get_collection(settings.collection)
    except Exception:
        return client.create_collection(
            name=settings.collection,
            metadata={
                "embed_model": settings.embed_model,
                "dimension": dim,
                "index_version": f"{datetime.now(timezone.utc).isoformat()}-{uuid.uuid4().hex[:8]}",
                "hnsw:space": "cosine",
            },
        )


def purge_deleted_documents(
    client: Any,
    collection: Any,
    active_sources: set[str],
    state: dict[str, Any],
) -> int:
    """Remove chunks for documents that no longer exist in the corpus."""
    tracked_sources = set(state.keys())
    deleted_sources = tracked_sources - active_sources
    purged_chunks = 0

    for source in deleted_sources:
        try:
            # Query existing chunk count for this source
            existing = collection.get(where={"source": source})
            ids_to_del = existing.get("ids", [])
            if ids_to_del:
                collection.delete(ids=ids_to_del)
                purged_chunks += len(ids_to_del)
        except Exception:
            pass
        state.pop(source, None)

    return purged_chunks


def get_chunk_counts_by_document(settings: IndexerSettings) -> dict[str, int]:
    """Return dictionary of {source: chunk_count} from the live vector store to verify no orphans."""
    client = get_client(settings)
    collection = client.get_collection(settings.collection)
    all_items = collection.get(include=["metadatas"])
    counts: dict[str, int] = {}
    for meta in all_items.get("metadatas", []):
        src = str(meta.get("source", "unknown"))
        counts[src] = counts.get(src, 0) + 1
    return counts


def archive_superseded_document(doc_path: Path, archive_dir: Path | str = "corpus/archive") -> Path:
    """Archive older/superseded document into archive storage."""
    arch_path = Path(archive_dir)
    arch_path.mkdir(parents=True, exist_ok=True)
    dest = arch_path / doc_path.name
    shutil.copy2(doc_path, dest)
    return dest


def mark_superseded(settings: IndexerSettings, sources: set[str]) -> int:
    """Set superseded=True for chunks and state entries that are not re-indexed."""
    if not sources:
        return 0

    state = load_index_state(settings.corpus_dir)
    updated = 0
    try:
        collection = get_client(settings).get_collection(settings.collection)
    except Exception:
        collection = None

    for source in sources:
        if collection is not None:
            try:
                existing = collection.get(where={"source": source}, include=["metadatas"])
                ids = existing.get("ids", [])
                if ids:
                    metas = [dict(meta) for meta in existing.get("metadatas", [])]
                    for meta in metas:
                        meta["superseded"] = True
                    collection.update(ids=ids, metadatas=metas)
                    updated += len(ids)
            except Exception:
                pass
        if source in state:
            state[source]["superseded"] = True

    save_index_state(settings.corpus_dir, state)
    return updated


def store_incremental(
    new_and_modified_chunks: list[Chunk],
    vectors: list[list[float]],
    settings: IndexerSettings,
    sources_to_replace: set[str],
    active_sources: set[str],
    doc_hashes: dict[str, str],
    doc_superseded: dict[str, bool] | None = None,
) -> dict[str, Any]:
    """Write changed/new chunks while preserving unchanged data.
    
    1. Purges existing chunks only for documents in `sources_to_replace`.
    2. Purges chunks for deleted documents.
    3. Adds only the new/modified chunks.
    4. Updates state manifest.
    """
    client = get_client(settings)
    dim = len(vectors[0]) if vectors else 768
    collection = get_or_create_collection(client, settings, dim=dim)

    state = load_index_state(settings.corpus_dir)

    # 1. Purge deleted documents
    purged_deleted = purge_deleted_documents(client, collection, active_sources, state)

    # 2. Replace only chunks for modified documents
    replaced_chunks = 0
    for src in sources_to_replace:
        try:
            existing = collection.get(where={"source": src})
            ids_to_del = existing.get("ids", [])
            if ids_to_del:
                collection.delete(ids=ids_to_del)
                replaced_chunks += len(ids_to_del)
        except Exception:
            pass

    # 3. Add new/modified chunks in batches
    _BATCH = 500
    for i in range(0, len(new_and_modified_chunks), _BATCH):
        batch_chunks = new_and_modified_chunks[i : i + _BATCH]
        batch_vectors = vectors[i : i + _BATCH]
        collection.add(
            ids=[c.id for c in batch_chunks],
            documents=[c.text for c in batch_chunks],
            embeddings=batch_vectors,
            metadatas=[c.metadata() for c in batch_chunks],
        )

    # 4. Update index state
    chunk_ids_by_source: dict[str, list[str]] = {}
    for c in new_and_modified_chunks:
        chunk_ids_by_source.setdefault(c.source, []).append(c.id)

    for src in active_sources:
        if src in sources_to_replace or src not in state:
            state[src] = {
                "sha256": doc_hashes.get(src, ""),
                "chunk_ids": chunk_ids_by_source.get(src, []),
                "chunk_count": len(chunk_ids_by_source.get(src, [])),
                "superseded": bool((doc_superseded or {}).get(src, False)),
                "indexed_at": datetime.now(timezone.utc).isoformat(),
            }

    save_index_state(settings.corpus_dir, state)

    total_in_collection = collection.count()

    return {
        "chunks_embedded": len(new_and_modified_chunks),
        "chunks_added": len(new_and_modified_chunks),
        "chunks_purged_for_update": replaced_chunks,
        "chunks_purged_for_deletion": purged_deleted,
        "total_collection_chunks": total_in_collection,
    }


def store(chunks: list[Chunk], vectors: list[list[float]], settings: IndexerSettings) -> int:
    """Backward-compatible wrapper for full store calls."""
    active_sources = {c.source for c in chunks}
    res = store_incremental(
        new_and_modified_chunks=chunks,
        vectors=vectors,
        settings=settings,
        sources_to_replace=active_sources,
        active_sources=active_sources,
        doc_hashes={},
    )
    return res["chunks_added"]
