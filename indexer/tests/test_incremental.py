"""Tests for incremental store, orphan prevention and superseded metadata."""

from __future__ import annotations

from pathlib import Path

from indexer.pipeline.config import IndexerSettings
from indexer.pipeline.models import Chunk
from indexer.pipeline.store import (
    get_state_file_path,
    load_index_state,
    mark_superseded,
    purge_deleted_documents,
    save_index_state,
    store_incremental,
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
            if where and not all(record["metadata"].get(k) == v for k, v in where.items()):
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

    def update(self, ids: list[str], metadatas: list[dict] | None = None) -> None:
        for cid, meta in zip(ids, metadatas or []):
            if cid in self.items:
                self.items[cid]["metadata"] = meta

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


def _settings(corpus_dir: Path, client: MockClient) -> IndexerSettings:
    settings = IndexerSettings(
        embed_model="test-model",
        chroma_host="localhost",
        chroma_port=8000,
        collection="test_col",
        corpus_dir=str(corpus_dir),
        chunk_size=400,
        chunk_overlap=50,
        ollama_url="http://localhost:11434",
    )
    return settings


def test_purge_deleted_documents_leaves_no_orphans(tmp_path: Path) -> None:
    client = MockClient()
    col = client.create_collection("test_col")
    col.add(
        ids=["a1", "a2", "b1"],
        documents=["text a1", "text a2", "text b1"],
        embeddings=[[0.1] * 10, [0.2] * 10, [0.3] * 10],
        metadatas=[
            {"source": "doc_a.pdf", "superseded": False},
            {"source": "doc_a.pdf", "superseded": False},
            {"source": "doc_b.pdf", "superseded": False},
        ],
    )
    state = {
        "doc_a.pdf": {"sha256": "hash_a", "chunk_ids": ["a1", "a2"]},
        "doc_b.pdf": {"sha256": "hash_b", "chunk_ids": ["b1"]},
    }

    purged = purge_deleted_documents(client, col, {"doc_b.pdf"}, state)

    assert purged == 2
    assert col.count() == 1
    assert col.get()["ids"] == ["b1"]
    assert "doc_a.pdf" not in state


def test_state_manifest_persistence(tmp_path: Path) -> None:
    state = {
        "rules.pdf": {
            "sha256": "abcdef123456",
            "chunk_ids": ["rules-1", "rules-2"],
            "chunk_count": 2,
        }
    }
    save_index_state(str(tmp_path), state)
    loaded = load_index_state(str(tmp_path))
    assert loaded == state
    assert get_state_file_path(str(tmp_path)).name == ".index_state.json"


def test_mark_superseded_updates_chunks_and_state(tmp_path: Path, monkeypatch) -> None:
    client = MockClient()
    col = client.create_collection("test_col")
    col.add(
        ids=["old-1", "old-2"],
        documents=["old text 1", "old text 2"],
        embeddings=[[0.1], [0.2]],
        metadatas=[
            {"source": "old.pdf", "superseded": False},
            {"source": "old.pdf", "superseded": False},
        ],
    )
    save_index_state(str(tmp_path), {"old.pdf": {"sha256": "old", "chunk_ids": ["old-1", "old-2"]}})
    monkeypatch.setattr("indexer.pipeline.store.get_client", lambda settings: client)

    updated = mark_superseded(_settings(tmp_path, client), {"old.pdf"})

    assert updated == 2
    assert all(meta["superseded"] is True for meta in col.get()["metadatas"])
    assert load_index_state(str(tmp_path))["old.pdf"]["superseded"] is True


def test_store_incremental_records_superseded_state(tmp_path: Path, monkeypatch) -> None:
    client = MockClient()
    monkeypatch.setattr("indexer.pipeline.store.get_client", lambda settings: client)
    chunk = Chunk(
        id="new-1",
        text="new rules",
        source="new.pdf",
        section="1. Rules",
        page=1,
        doc_version="2027-01",
        superseded=False,
    )

    store_incremental(
        new_and_modified_chunks=[chunk],
        vectors=[[0.1]],
        settings=_settings(tmp_path, client),
        sources_to_replace={"new.pdf"},
        active_sources={"new.pdf"},
        doc_hashes={"new.pdf": "new"},
        doc_superseded={"new.pdf": False},
    )

    entry = load_index_state(str(tmp_path))["new.pdf"]
    assert entry["superseded"] is False
    assert entry["sha256"] == "new"
