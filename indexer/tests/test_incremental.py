"""Tests for Stage 5 Incremental Store and Orphan Chunk Prevention (Assignment 03 Part A2)."""

from __future__ import annotations

import json
from pathlib import Path
from indexer.pipeline.models import Chunk
from indexer.pipeline.config import IndexerSettings
from indexer.pipeline.store import (
    load_index_state,
    save_index_state,
    purge_deleted_documents,
)


class MockCollection:
    def __init__(self, name: str, metadata: dict | None = None) -> None:
        self.name = name
        self.metadata = metadata or {}
        self.items: dict[str, dict] = {}

    def get(self, where: dict | None = None, include: list | None = None) -> dict:
        matched_ids = []
        matched_metas = []
        matched_docs = []
        for cid, record in self.items.items():
            if where:
                match = all(record["metadata"].get(k) == v for k, v in where.items())
                if not match:
                    continue
            matched_ids.append(cid)
            matched_metas.append(record["metadata"])
            matched_docs.append(record["document"])
        return {"ids": matched_ids, "metadatas": matched_metas, "documents": matched_docs}

    def delete(self, ids: list[str]) -> None:
        for cid in ids:
            self.items.pop(cid, None)

    def add(self, ids: list[str], documents: list[str], embeddings: list[list[float]], metadatas: list[dict]) -> None:
        for i, cid in enumerate(ids):
            self.items[cid] = {
                "document": documents[i],
                "embedding": embeddings[i],
                "metadata": metadatas[i],
            }

    def count(self) -> int:
        return len(self.items)


class MockClient:
    def __init__(self) -> None:
        self.collections: dict[str, MockCollection] = {}

    def get_collection(self, name: str) -> MockCollection:
        if name not in self.collections:
            self.collections[name] = MockCollection(name)
        return self.collections[name]

    def create_collection(self, name: str, metadata: dict | None = None) -> MockCollection:
        self.collections[name] = MockCollection(name, metadata)
        return self.collections[name]


def test_purge_deleted_documents_leaves_no_orphans(tmp_path: Path) -> None:
    """Verifies that deleted documents are purged from collection leaving 0 orphan chunks."""
    client = MockClient()
    col = client.create_collection("test_col")

    # Add chunks for doc_a and doc_b
    col.add(
        ids=["a1", "a2", "b1"],
        documents=["text a1", "text a2", "text b1"],
        embeddings=[[0.1]*10, [0.2]*10, [0.3]*10],
        metadatas=[
            {"source": "doc_a.pdf", "superseded": False},
            {"source": "doc_a.pdf", "superseded": False},
            {"source": "doc_b.pdf", "superseded": False},
        ],
    )
    assert col.count() == 3

    state = {
        "doc_a.pdf": {"sha256": "hash_a", "chunk_ids": ["a1", "a2"]},
        "doc_b.pdf": {"sha256": "hash_b", "chunk_ids": ["b1"]},
    }

    # Now doc_a is deleted from active corpus: active_sources only has doc_b
    active_sources = {"doc_b.pdf"}
    purged = purge_deleted_documents(client, col, active_sources, state)

    assert purged == 2
    assert col.count() == 1
    remaining = col.get()
    assert remaining["ids"] == ["b1"]
    assert "doc_a.pdf" not in state
    assert remaining["metadatas"][0]["source"] == "doc_b.pdf"


def test_state_manifest_persistence(tmp_path: Path) -> None:
    corpus_dir = str(tmp_path)
    state = {
        "rules.pdf": {
            "sha256": "abcdef123456",
            "chunk_ids": ["rules-1", "rules-2"],
            "chunk_count": 2,
        }
    }
    save_index_state(corpus_dir, state)

    loaded = load_index_state(corpus_dir)
    assert loaded == state
    assert loaded["rules.pdf"]["chunk_count"] == 2
