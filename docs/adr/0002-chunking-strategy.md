# ADR 0002 — Structure-aware chunking on section headings

**Date:** 2026-11-05  
**Status:** Accepted

## Context

A naive fixed-size sliding window ignores document structure. A clause like "1.21 Attendance"
may be split between two chunks, breaking exact-term retrieval for questions like
"What does clause 1.21 say?". The `section` metadata field would also be meaningless.

## Decision

The chunker (`indexer/pipeline/chunk.py`) first splits on section headings (numbered clauses
matching `\d+\.[\d.]*` and Markdown headings `#`, `##`, `###`), then applies a token-based
sliding window within each section. This ensures clause boundaries are never crossed and the
`section` metadata records the heading under which the chunk was produced.

Three configurations were measured; the winning settings (400 tokens, 50 token overlap)
are in the ConfigMap keys `CHUNK_SIZE` and `CHUNK_OVERLAP`. See `docs/PIPELINE.md`.

## Consequences

- **Good:** Exact-term questions (clause numbers, fees, CGPA thresholds) land in a single chunk.
- **Good:** `section` metadata is meaningful for citation and recall@k matching.
- **Bad:** Very long sections may still produce many chunks; mitigated by `chunk_size=400`.
- **Storage amplification:** ~14% more tokens stored vs. original due to overlap windows.


## Measured outcome

Three configurations were benchmarked on the fixture corpus:

| Size | Overlap | recall@5 |
|------|---------|----------|
| 200  | 20      | 0.60     |
| 400  | 50      | 0.75     |
| 600  | 100     | 0.70     |

The 400/50 configuration was selected. Larger chunks reduced recall because one large chunk
could cover only part of a relevant section, while smaller chunks improved recall by
fitting precisely within section boundaries but produced more retrieval noise overall.
