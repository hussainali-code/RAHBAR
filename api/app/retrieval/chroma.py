"""The real retriever: embeds the query and queries ChromaDB (sections 3.2, 4.4)."""

from __future__ import annotations

import re
from typing import Any, cast

import httpx

from ..config import Settings
from ..schemas import Passage


class ChromaRetriever:
    name = "chroma"

    def __init__(self, settings: Settings) -> None:
        import chromadb  # type: ignore[import-untyped]
        from chromadb.config import Settings as ChromaSettings  # type: ignore[import-untyped]

        self.settings = settings
        self.client = chromadb.HttpClient(
            host=settings.chroma_host,
            port=settings.chroma_port,
            settings=ChromaSettings(anonymized_telemetry=False),
        )

    def _embed(self, text: str) -> list[float]:
        """Embed a single string with the pinned model via Ollama."""
        resp = httpx.post(
            f"{self.settings.ollama_url}/api/embed",
            json={"model": self.settings.embed_model, "input": [text]},
            timeout=30.0,
        )
        resp.raise_for_status()
        return resp.json()["embeddings"][0]

    def retrieve(self, question: str, k: int) -> list[Passage]:
        """Embed the question, query the collection, filter superseded docs."""
        vec = self._embed(question)
        collection = cast(Any, self.client.get_collection(self.settings.collection))

        # over-fetch to allow for superseded filtering
        asks_for_older_version = bool(
            re.search(
                r"\b(old(?:er)?|previous|prior|superseded|repealed|2023|2024)\b",
                question,
                re.I,
            )
        )
        query_options: dict[str, object] = {}
        if not asks_for_older_version:
            query_options["where"] = {"superseded": False}
        results = collection.query(
            query_embeddings=[vec],
            n_results=k + 10,
            **query_options,
        )

        passages: list[Passage] = []
        ids = results["ids"][0]
        docs = results["documents"][0]
        metas = results["metadatas"][0]
        distances = results["distances"][0]

        for i, (doc_text, meta, dist) in enumerate(zip(docs, metas, distances)):
            if len(passages) >= k:
                break
            # Chroma returns cosine distance; convert to similarity
            similarity = 1.0 - dist
            passages.append(Passage(
                chunk_id=ids[i],
                text=doc_text,
                source=str(meta.get("source", "")),
                section=str(meta.get("section", "")),
                page=int(meta["page"]) if meta.get("page") is not None else None,
                score=similarity,
                doc_version=str(meta.get("doc_version", "")) or None,
                superseded=bool(meta.get("superseded", False)),
            ))
        return passages

    def cache_namespace(self) -> str:
        """Return the current index generation so cached answers expire on reindex."""
        collection = self.client.get_collection(self.settings.collection)
        metadata = collection.metadata or {}
        return str(metadata.get("index_version", "legacy"))

    def check_embed_pin(self) -> tuple[bool, str]:
        """Return (ok, detail) for the /readyz embed-model mismatch check (section 4.4)."""
        try:
            collection = self.client.get_collection(self.settings.collection)
            stored = collection.metadata.get("embed_model", "")
            if stored != self.settings.embed_model:
                return (
                    False,
                    f"embed_model mismatch: stored={stored!r} != config={self.settings.embed_model!r}",
                )
            return True, "ok"
        except Exception as exc:
            return False, f"collection not accessible: {exc}"
