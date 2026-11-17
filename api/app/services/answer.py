"""Turns a question into an AskResponse. This is the full production query pipeline."""

from __future__ import annotations

import logging
import time

from ..config import Settings
from ..logjson import request_id_var
from ..observability import (
    ABSTENTIONS,
    CACHE_HITS,
    CACHE_LOOKUPS,
    FALLBACKS,
    GENERATION_LATENCY,
    RETRIEVAL_LATENCY,
)
from ..providers.llm.base import LLMProvider
from ..retrieval.base import Retriever
from ..schemas import Answer, AskResponse, RetrievedRef

log = logging.getLogger("rahbar.answer")

def answer_question(
    question: str,
    retriever: Retriever,
    provider: LLMProvider,
    settings: Settings,
    cache: object = None,
) -> AskResponse:
    rid = request_id_var.get()
    cache_enabled = (
        cache is not None
        and retriever.name != "stub"
        and provider.name != "stub"
    )

    # ── 1. Semantic cache lookup ──────────────────────────────────────────────
    cache_namespace_fn = getattr(retriever, "cache_namespace", None)
    cache_namespace = cache_namespace_fn() if callable(cache_namespace_fn) else "stub"
    if cache is not None and cache_enabled:
        CACHE_LOOKUPS.inc()
        cached = cache.lookup(question, cache_namespace)  # type: ignore[attr-defined]
        if cached is not None:
            CACHE_HITS.inc()
            log.info("serving from cache", extra={"request_id": rid})
            return AskResponse(**cached)

    # ── 2. Retrieve ──────────────────────────────────────────────────────────
    retrieval_started = time.perf_counter()
    passages = retriever.retrieve(question, k=settings.top_k)
    RETRIEVAL_LATENCY.observe(time.perf_counter() - retrieval_started)

    # ── 3. Relevance floor ────────────────────────────────────────────────────
    passages = [p for p in passages if p.score >= settings.relevance_floor]

    # ── 4. Honest abstention when nothing meets the floor ────────────────────
    if not passages:
        ABSTENTIONS.inc()
        log.info(
            "abstaining: no passage above relevance floor",
            extra={"floor": settings.relevance_floor, "request_id": rid},
        )
        answer = Answer(
            reasoning="No retrieved passage met the relevance threshold.",
            answer=(
                "I don't have enough information in the FAST-NUCES documents "
                "to answer that question."
            ),
            citations=[],
            answered_from_context=False,
            confidence="low",
        )
    else:
        # ── 5. Generate ───────────────────────────────────────────────────────
        generation_started = time.perf_counter()
        try:
            answer = provider.generate(question, passages)
        except Exception:
            log.exception("provider failed; returning safe fallback", extra={"request_id": rid})
            FALLBACKS.inc()
            answer = Answer(
                reasoning="The provider failed; returned a safe fallback.",
                answer="I'm sorry, I could not retrieve an answer right now. Please try again.",
                citations=[],
                answered_from_context=False,
                confidence="low",
            )
        finally:
            GENERATION_LATENCY.observe(time.perf_counter() - generation_started)

    # ── 6. Citation validity check ────────────────────────────────────────────
    # Every citation must refer to a passage that was actually retrieved.
    # Strip any fabricated citations; the eval script checks this invariant.
    valid_keys = {(p.source, p.section) for p in passages}
    if not answer.answered_from_context and passages:
        ABSTENTIONS.inc()
    answer = answer.model_copy(
        update={
            "citations": [
                c for c in answer.citations
                if (c.source, c.section) in valid_keys
            ]
        }
    )

    log.info(
        "answered",
        extra={
            "retriever": retriever.name,
            "provider": provider.name,
            "top_k": settings.top_k,
            "passages_after_floor": len(passages),
            "chunk_ids": [p.chunk_id for p in passages],
            "scores": [round(p.score, 4) for p in passages],
            "answered_from_context": answer.answered_from_context,
        },
    )

    result = AskResponse(
        request_id=rid,
        answer=answer.answer,
        citations=answer.citations,
        answered_from_context=answer.answered_from_context,
        confidence=answer.confidence,
        retrieved=[
            RetrievedRef(
                chunk_id=p.chunk_id,
                source=p.source,
                section=p.section,
                page=p.page,
                score=p.score,
            )
            for p in passages
        ],
        provider=provider.name,
    )

    # ── 7. Store in cache (never cache abstentions) ───────────────────────────
    if cache is not None and cache_enabled and answer.answered_from_context:
        cache.store(question, result.model_dump(), cache_namespace)  # type: ignore[attr-defined]

    return result

# Note: Citation verification ensures returned sources are a subset of retrieved chunks.
