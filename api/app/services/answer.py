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
from ..providers.llm.ollama import build_user_prompt
from ..retrieval.base import Retriever
from ..schemas import Answer, AskResponse, Passage, RetrievedRef
from ..guardrails import blocked_answer, check_output, sanitize_passages, scan_question
from ..tracing import emit_trace, trace_enabled

log = logging.getLogger("rahbar.answer")

def answer_question(
    question: str,
    retriever: Retriever,
    provider: LLMProvider,
    settings: Settings,
    cache: object = None,
) -> AskResponse:
    rid = request_id_var.get()
    request_started = time.perf_counter()
    cache_lookup_ms = 0.0
    retrieval_ms = 0.0
    generation_ms = 0.0
    guardrail_ms = 0.0
    # Part D4: every rail decision is collected here and written to the trace.
    guard_actions: list[str] = scan_question(question)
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
        cache_started = time.perf_counter()
        cached = cache.lookup(question, cache_namespace)  # type: ignore[attr-defined]
        cache_lookup_ms = (time.perf_counter() - cache_started) * 1000
        if cached is not None:
            rejected = check_output(str(cached.get("answer", "")), [])
            if rejected:
                # Never serve a cached answer that fails the output rail; recompute.
                log.warning("cached answer failed output rail", extra={"request_id": rid})
                guard_actions.extend(f"cache_entry_rejected:{a}" for a in rejected)
                cached = None
        if cached is not None:
            CACHE_HITS.inc()
            log.info("serving from cache", extra={"request_id": rid})
            if trace_enabled():
                cached_passages = [Passage(**r) for r in cached.get("retrieved", [])]
                emit_trace(
                    question=question,
                    settings=settings,
                    provider_name=provider.name,
                    retrieved=cached_passages,
                    answer={
                        "answer": cached.get("answer", ""),
                        "citations": cached.get("citations", []),
                        "answered_from_context": cached.get("answered_from_context", False),
                        "confidence": cached.get("confidence", "low"),
                    },
                    prompt=build_user_prompt(question, cached_passages),
                    guardrails=guard_actions,
                    latency_ms={
                        "total": (time.perf_counter() - request_started) * 1000,
                        "cache_lookup": cache_lookup_ms,
                        "retrieval": 0.0,
                        "guardrail": 0.0,
                        "generation": 0.0,
                    },
                    cache_hit=True,
                    trace_id=rid,
                    index_version=cache_namespace,
                )
            return AskResponse(**cached)

    # ── 2. Retrieve ──────────────────────────────────────────────────────────
    retrieval_started = time.perf_counter()
    passages = retriever.retrieve(question, k=settings.top_k)
    retrieval_ms = (time.perf_counter() - retrieval_started) * 1000
    RETRIEVAL_LATENCY.observe(retrieval_ms / 1000)

    # ── 3. Relevance floor ────────────────────────────────────────────────────
    passages = [p for p in passages if p.score >= settings.relevance_floor]

    # ── 3b. Input rail (D4): retrieved text is untrusted data ────────────────
    # Instruction-like sentences are removed before the model sees them.
    guard_started = time.perf_counter()
    passages, redaction_actions, redacted_spans = sanitize_passages(passages)
    guard_actions.extend(redaction_actions)
    guardrail_ms = (time.perf_counter() - guard_started) * 1000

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
            generation_ms = (time.perf_counter() - generation_started) * 1000
            GENERATION_LATENCY.observe(generation_ms / 1000)

        # ── 5b. Output rail (D4) ──────────────────────────────────────────────
        output_actions = check_output(answer.answer, redacted_spans)
        if output_actions:
            guard_actions.extend(output_actions)
            log.warning(
                "answer withheld by output rail",
                extra={"request_id": rid, "actions": output_actions},
            )
            answer = blocked_answer()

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
                text=p.text,
                doc_version=p.doc_version,
                superseded=p.superseded,
            )
            for p in passages
        ],
        provider=provider.name,
    )

    # ── 7. Store in cache (never cache abstentions) ───────────────────────────
    if cache is not None and cache_enabled and answer.answered_from_context:
        cache.store(question, result.model_dump(), cache_namespace)  # type: ignore[attr-defined]

    if trace_enabled():
        emit_trace(
            question=question,
            settings=settings,
            provider_name=provider.name,
            retrieved=passages,
            answer={
                "answer": result.answer,
                "citations": [c.model_dump() for c in result.citations],
                "answered_from_context": result.answered_from_context,
                "confidence": result.confidence,
            },
            prompt=build_user_prompt(question, passages),
            guardrails=guard_actions,
            latency_ms={
                "total": (time.perf_counter() - request_started) * 1000,
                "cache_lookup": cache_lookup_ms,
                "retrieval": retrieval_ms,
                "guardrail": guardrail_ms,
                "generation": generation_ms,
            },
            cache_hit=False,
            trace_id=rid,
            index_version=cache_namespace,
        )

    return result

# Note: Citation verification ensures returned sources are a subset of retrieved chunks.
