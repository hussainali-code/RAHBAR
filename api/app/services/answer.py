"""Turns a question into an AskResponse. This is the full production query pipeline."""

from __future__ import annotations

import logging

from ..config import Settings
from ..logjson import request_id_var
from ..providers.llm.base import LLMProvider
from ..retrieval.base import Retriever
from ..schemas import AskResponse, RetrievedRef

log = logging.getLogger("rahbar.answer")

# Passages whose cosine similarity is below this floor are dropped before generation.
# Prevents hallucination from barely-related chunks (configure in ConfigMap if needed).
RELEVANCE_FLOOR = 0.30


def answer_question(
    question: str,
    retriever: Retriever,
    provider: LLMProvider,
    settings: Settings,
    cache: object = None,
) -> AskResponse:
    rid = request_id_var.get()

    # ── 1. Semantic cache lookup ──────────────────────────────────────────────
    if cache is not None:
        cached = cache.lookup(question)  # type: ignore[attr-defined]
        if cached is not None:
            log.info("serving from cache", extra={"request_id": rid})
            return AskResponse(**cached)

    # ── 2. Retrieve ──────────────────────────────────────────────────────────
    passages = retriever.retrieve(question, k=settings.top_k)

    # ── 3. Relevance floor ────────────────────────────────────────────────────
    passages = [p for p in passages if p.score >= RELEVANCE_FLOOR]

    # ── 4. Honest abstention when nothing meets the floor ────────────────────
    if not passages:
        log.info(
            "abstaining: no passage above relevance floor",
            extra={"floor": RELEVANCE_FLOOR, "request_id": rid},
        )
        from ..schemas import Answer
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
        answer = provider.generate(question, passages)

    # ── 6. Citation validity check ────────────────────────────────────────────
    # Every citation must refer to a passage that was actually retrieved.
    # Strip any fabricated citations; the eval script checks this invariant.
    valid_keys = {(p.source, p.section) for p in passages}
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
    if cache is not None and answer.answered_from_context:
        cache.store(question, result.model_dump())  # type: ignore[attr-defined]

    return result
