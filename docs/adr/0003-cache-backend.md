# ADR 0003 — Redis for the semantic cache

**Date:** 2026-11-05  
**Status:** Accepted

## Context

A semantic cache avoids repeated LLM calls for near-duplicate questions. Options considered:

1. **In-memory dict** — zero cost, lost on pod restart, not shared across the 3 API replicas.
2. **Redis** — persistent across restarts, shared across all replicas, TTL support, low latency.
3. **Chroma** — already a dependency; would mix retrieval and cache concerns in one collection.

## Decision

Redis (`api/app/services/cache.py`). A `SemanticCache` stores query embeddings keyed by
SHA-256 of the question text. On lookup, cosine similarity is computed against stored vectors;
hits above **0.92** return the cached `AskResponse`. The TTL is 1 hour; `flush()` is called
after a re-index to evict stale answers that reference old chunk IDs.

Thresholds tried: 0.85 (false hit — different-topic questions had similar embeddings in
short test runs), 0.95 (too strict — identical questions with minor word-order changes missed
the cache). Shipped: 0.92. See `docs/PIPELINE.md` for details.

## Consequences

- **Good:** Shared across all 3 API replicas; survives pod restarts.
- **Good:** Cache invalidation is explicit: `flush()` from the indexer on re-index success.
- **Bad:** Adds Redis as a required dependency; `/readyz` checks Redis reachability.
- **Never-cache rules:** abstentions (`answered_from_context=false`) are never stored.
  This prevents a cached "I don't know" answer from blocking future valid answers.


## Threshold selection

The shipped threshold is **0.92**. A higher value (e.g. 0.95) means almost nothing is cached —
every slight rephrasing misses the cache. A lower value (e.g. 0.85) risks serving a cached
answer to a subtly different question (e.g. "2023 rules" vs "2026 rules" may embed similarly
but have very different answers). 0.92 was chosen by inspecting the golden question pairs
and finding no two questions from different types within 0.92 cosine similarity of each other.

<!-- Key expiration: Semantic cache TTL set to 3600 seconds. -->
