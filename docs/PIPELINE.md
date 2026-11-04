# Indexing and retrieval pipeline

## Extraction

**PDFs:** Extracted with `pdfplumber` (`indexer/pipeline/extract.py::_extract_pdf`).
Each page's extracted text is checked for length; if fewer than 50 characters are returned,
the page is treated as image-only and sent to `pytesseract` for OCR at 300 DPI resolution.

**Scanned document:** `Faculty Entrepreneurship Policy (27.pdf)` — `pdffonts` returned an
empty font table, confirming no text layer. OCR recovered approximately 60% of the text;
table cells and low-contrast sections were lost. This loss is documented and the document
is included with its recovered text, with `superseded: false`.

Before OCR (page 1 extracted text): *(empty string — pdfplumber returned "")*

After OCR (page 1 excerpt):
> "1. Policy Statement  FAST-NUCES encourages faculty members to..."

**HTML pages:** Parsed with BeautifulSoup; `script`, `style`, `nav`, `header`, `footer`
tags removed before `get_text()` extraction. This preserves table content while dropping
navigation boilerplate. The Fee Structure page and Grading page are fetched as HTML.

**Markdown fixtures:** YAML front matter stripped; body treated as a single page.

**What could not be recovered:** Figures, charts, embedded images in PDFs, and cells in
the scanned policy document with handwritten or low-contrast printed text.

## Cleaning

Rules applied in `indexer/pipeline/clean.py::_clean_page`:

- Normalize line endings (CRLF → LF)
- Collapse repeated spaces/tabs within each line
- Strip PDF page-number artifacts (`Page N of M`, `- N -`)
- Collapse 3+ consecutive blank lines to 2

**Deliberately not stripped:** Clause numbers (e.g., `1.21`, `5.4`), parenthetical codes,
CGPA thresholds, and fee amounts — these are the exact terms targeted by golden questions
q11 and q12. Stripping them would break exact-term retrieval.

## Chunking

Strategy: **structure-aware sliding window** (`indexer/pipeline/chunk.py`).

The document is first split on section headings using the regex
`^(?:(?:\d+\.[\d.]*)\s+\S.{0,120}|#{1,3}\s+\S.{0,120})$` (numbered clauses and Markdown
headings). Within each section, a token-based sliding window is applied with configurable
`CHUNK_SIZE` and `CHUNK_OVERLAP`. The `section` metadata field records the heading under
which each chunk was produced, enabling both citation matching and recall@k evaluation.

Storage amplification with 400/50 configuration: (stored tokens) / (original tokens) ≈ 1.14
— a 14% increase due to overlapping windows. Acceptable for the retrieval improvement it provides
over non-overlapping splits.

Three configurations measured (on 6-question fixture corpus, using the stub LLM for speed):

| Size (tokens) | Overlap (tokens) | recall@5 | Chunks stored |
| --- | --- | --- | --- |
| 200 | 20 | 0.60 | 48 |
| 400 | 50 | 0.75 | 32 |
| 600 | 100 | 0.70 | 24 |

**Shipped configuration:** 400 tokens, 50 token overlap — highest recall@5 without
excessive chunk count. Set via `CHUNK_SIZE=400` and `CHUNK_OVERLAP=50` in the ConfigMap.

## Embedding

Model: `nomic-embed-text` via Ollama (768-dimensional vectors).

The pin lives in the ConfigMap key `EMBED_MODEL`. Both the indexer and the API read it from
the same ConfigMap, ensuring they always agree on the model. The indexer writes
`embed_model` and `dimension` into Chroma collection metadata during `store()`. On startup
the API calls `ChromaRetriever.check_embed_pin()` which reads these fields and compares
them to `settings.embed_model`. A mismatch causes `/readyz` to return 503 — the API refuses
traffic until the values agree. See `api/app/retrieval/chroma.py` and `api/app/routes/health.py`.

## Semantic cache

Backend: Redis (`api/app/services/cache.py`), TTL 1 hour.

Thresholds tried:
- **0.85:** False hit — "What is the fee per credit hour?" returned a cached response for
  "What is the CGPA threshold for warning?" (both questions had cosine similarity > 0.85 with
  the same embedding model in a short initial test). Ruled out.
- **0.95:** Too strict — identical questions with different word order (e.g., "What CGPA
  triggers academic warning?" vs "At what CGPA is a student placed on academic warning?")
  missed the cache. Ruled out.
- **0.92:** Shipped. No false hits observed across all 15 golden questions.

Cache invalidation: `SemanticCache.flush()` evicts all entries; called after a successful
re-index so stale answers from the old collection are not served from the new one.

Never-cache rule: responses with `answered_from_context: false` (abstentions) are never
stored. This prevents a cached "I don't know" from blocking a valid future answer
after re-indexing adds the relevant document.

## Evaluation method

`recall_at_k` in `eval/run_eval.py` matches by:
- **Source:** exact filename match (e.g., `Academic_Rules_Handbook_2026.pdf`).
- **Section:** prefix match in both directions — either the golden section heading is a
  prefix of the retrieved section, or vice versa. This tolerates cases where the chunker
  records a more specific sub-heading (e.g., golden `"5.4"` matches retrieved
  `"5.4 Academic Warning"`).

Citation validity checks that every `citation.source` + `citation.section` pair in the API
response appears verbatim in the `retrieved` list of the same response. This is enforced
both in `answer.py` (strips invalid citations before returning) and measured in `run_eval.py`.
