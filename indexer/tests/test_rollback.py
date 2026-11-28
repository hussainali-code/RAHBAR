"""Tests for corpus rollback of superseded documents."""

from __future__ import annotations

import json
from pathlib import Path

from indexer.pipeline.config import IndexerSettings
from scripts import corpus_rollback


class FakeCollection:
    def __init__(self) -> None:
        self.updates: list[tuple[list[str], list[dict]]] = []

    def get(self, where: dict | None = None, include: list | None = None) -> dict:
        return {
            "ids": ["old-1", "old-2"],
            "metadatas": [
                {"source": "old-rules.md", "superseded": True},
                {"source": "old-rules.md", "superseded": True},
            ],
        }

    def update(self, ids: list[str], metadatas: list[dict]) -> None:
        self.updates.append((ids, metadatas))


class FakeClient:
    def __init__(self, collection: FakeCollection) -> None:
        self.collection = collection

    def get_collection(self, name: str) -> FakeCollection:
        return self.collection


def test_restore_document_updates_file_metadata_state_and_chroma(tmp_path: Path, monkeypatch) -> None:
    corpus_dir = tmp_path / "corpus"
    archive_dir = tmp_path / "archive"
    corpus_dir.mkdir()
    archive_dir.mkdir()

    archived = archive_dir / "old-rules.md"
    archived.write_text(
        "---\ntitle: Old Rules\ndoc_version: 2023-08\nsuperseded: true\n---\nOld rules body.\n",
        encoding="utf-8",
    )
    (corpus_dir / "old-rules.md").write_text("current active copy", encoding="utf-8")
    (corpus_dir / "_index.json").write_text(
        json.dumps([{"file": "old-rules.md", "superseded": True}]),
        encoding="utf-8",
    )
    (corpus_dir / ".index_state.json").write_text(
        json.dumps({"old-rules.md": {"sha256": "old-hash", "superseded": True}}),
        encoding="utf-8",
    )

    collection = FakeCollection()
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
    monkeypatch.setattr(corpus_rollback, "get_client", lambda value: FakeClient(collection))

    assert corpus_rollback.restore_document("old-rules.md", corpus_dir, archive_dir, settings) is True

    restored = (corpus_dir / "old-rules.md").read_text(encoding="utf-8")
    assert "superseded: false" in restored
    assert "Old rules body." in restored
    assert any(p.name.startswith("old-rules.pre-rollback-") for p in archive_dir.iterdir())

    index = json.loads((corpus_dir / "_index.json").read_text(encoding="utf-8"))
    assert index[0]["superseded"] is False

    state = json.loads((corpus_dir / ".index_state.json").read_text(encoding="utf-8"))
    assert state["old-rules.md"]["superseded"] is False
    assert state["old-rules.md"]["sha256"] == ""

    assert len(collection.updates) == 1
    ids, metas = collection.updates[0]
    assert ids == ["old-1", "old-2"]
    assert all(meta["superseded"] is False for meta in metas)


def test_restore_document_reports_missing_archive_file(tmp_path: Path) -> None:
    assert corpus_rollback.restore_document("missing.md", tmp_path / "corpus", tmp_path / "archive") is False
