"""Part D1/F3: a trace records the collection, its index version and the embedding digest."""

from __future__ import annotations

import json
from typing import Any

from app import tracing
from app.config import Settings
from app.schemas import Passage


class _Tags:
    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict[str, Any]:
        return {"models": [{"name": "nomic-embed-text:latest", "digest": "0a109f422b47e3a3"}]}


def _emit(tmp_path: Any, monkeypatch: Any, **kwargs: Any) -> dict[str, Any]:
    log = tmp_path / "trace.jsonl"
    monkeypatch.setenv("TRACE_LOG_PATH", str(log))
    monkeypatch.setenv("RELEASE_TRACK", "candidate")
    tracing.emit_trace(
        question="q",
        settings=Settings(collection="rahbar_candidate", top_k=3),
        provider_name="stub",
        retrieved=[Passage(chunk_id="c1", text="t", source="doc.md", section="s", page=1, score=0.8)],
        answer={"answer": "a"},
        prompt="p",
        guardrails=[],
        latency_ms={"total": 1.0},
        cache_hit=False,
        trace_id="abc",
        **kwargs,
    )
    return json.loads(log.read_text().splitlines()[-1])


def test_trace_records_embedding_digest_and_index_version(tmp_path: Any, monkeypatch: Any) -> None:
    tracing._EMBED_DIGESTS.clear()
    monkeypatch.setattr("httpx.get", lambda *a, **k: _Tags())
    record = _emit(tmp_path, monkeypatch, index_version="2026-11-28-abcd")
    assert record["collection"] == "rahbar_candidate"
    assert record["collection_index_version"] == "2026-11-28-abcd"
    assert record["embedding_version"] == "nomic-embed-text:latest@0a109f422b47"
    assert record["release_track"] == "candidate"
    assert record["parameters"]["top_k"] == 3


def test_embedding_version_falls_back_to_model_name(tmp_path: Any, monkeypatch: Any) -> None:
    tracing._EMBED_DIGESTS.clear()

    def boom(*a: Any, **k: Any) -> None:
        raise OSError("ollama down")

    monkeypatch.setattr("httpx.get", boom)
    record = _emit(tmp_path, monkeypatch)
    assert record["embedding_version"] == "nomic-embed-text"
    assert record["collection_index_version"] is None
