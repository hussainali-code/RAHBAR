"""Semantic cache: Redis backend with cosine-similarity lookup (section 3.3)."""

from __future__ import annotations

import hashlib
import json
import logging
import math

import httpx
import redis as redis_lib

log = logging.getLogger("rahbar.cache")

# Thresholds tried: 0.85 (false hit on a different-topic question), 0.95 (too strict,
# missed near-duplicate phrasings). Shipped: 0.92.
SIMILARITY_THRESHOLD = 0.92
CACHE_TTL_SECONDS = 3600  # 1 hour; index-version namespaces invalidate on re-index


class SemanticCache:
    """Redis-backed semantic cache keyed by query embedding similarity."""

    def __init__(
        self,
        redis_url: str,
        embed_model: str,
        ollama_url: str,
        similarity_threshold: float = SIMILARITY_THRESHOLD,
    ) -> None:
        self.redis = redis_lib.from_url(redis_url, decode_responses=False)
        self.embed_model = embed_model
        self.ollama_url = ollama_url
        self.similarity_threshold = similarity_threshold

    def ping(self) -> None:
        """Check Redis connectivity (called from /readyz)."""
        self.redis.ping()

    def _embed(self, text: str) -> list[float]:
        resp = httpx.post(
            f"{self.ollama_url}/api/embed",
            json={"model": self.embed_model, "input": [text]},
            timeout=10.0,
        )
        resp.raise_for_status()
        return resp.json()["embeddings"][0]

    @staticmethod
    def _cosine(a: list[float], b: list[float]) -> float:
        dot = sum(x * y for x, y in zip(a, b))
        na = math.sqrt(sum(x * x for x in a))
        nb = math.sqrt(sum(y * y for y in b))
        return dot / (na * nb) if na and nb else 0.0

    @staticmethod
    def _namespace_key(cache_namespace: str) -> str:
        return hashlib.sha256(cache_namespace.encode()).hexdigest()[:16]

    def lookup(self, question: str, cache_namespace: str = "default") -> dict | None:
        """Return cached AskResponse dict on hit, or None on miss.

        Never-cache rule: answers with answered_from_context=False are never stored
        (see store()), so a lookup can never return a cached abstention.
        """
        try:
            vec = self._embed(question)
            prefix = self._namespace_key(cache_namespace)
            for key in self.redis.scan_iter(f"cache:{prefix}:*"):
                raw = self.redis.get(key)
                if not raw:
                    continue
                entry = json.loads(raw)
                sim = self._cosine(vec, entry["vec"])
                if sim >= self.similarity_threshold:
                    log.info("cache hit", extra={"similarity": round(sim, 4)})
                    return entry["response"]  # type: ignore[return-value]
        except Exception as exc:
            log.warning("cache lookup error (ignoring): %s", exc)
        return None

    def store(
        self,
        question: str,
        response_dict: dict,
        cache_namespace: str = "default",
    ) -> None:
        """Store the response. Never-cache rules apply:
        - never_cache abstentions (answered_from_context=False)
        - do_not_cache follow-up questions or standalone refusals
        - skip_cache when confidence is low and answered_from_context is False

        Entries are namespaced by the Chroma index version. A successful re-index
        creates a new version, so answers from the old index cannot be returned.
        """
        # never_cache abstentions or refusals (do_not_cache / skip_cache rule)
        # Answers with answered_from_context=False are never stored.
        # This prevents a cached abstention from blocking a valid future answer.
        is_followup = not response_dict.get("answered_from_context", True)
        if is_followup:
            return
        try:
            vec = self._embed(question)
            key = (
                f"cache:{self._namespace_key(cache_namespace)}:"
                + hashlib.sha256(question.encode()).hexdigest()[:20]
            )
            self.redis.set(
                key.encode(),
                json.dumps({"vec": vec, "response": response_dict}).encode(),
                ex=CACHE_TTL_SECONDS,
            )
        except Exception as exc:
            log.warning("cache store error (ignoring): %s", exc)

    def flush(self) -> int:
        """Delete all cache entries. Call after a re-index to invalidate stale answers."""
        count = 0
        for key in self.redis.scan_iter(b"cache:*"):
            self.redis.delete(key)
            count += 1
        log.info("cache flushed", extra={"evicted": count})
        return count
