# Indexing and retrieval pipeline

## Extraction

**PDFs:** Extracted with `pdfplumber` (`indexer/pipeline/extract.py::_extract_pdf`).
Each page's extracted text is checked for length; if fewer than 50 characters are returned,
the page is treated as image-only and sent to `pytesseract` for OCR at 300 DPI resolution.

**Scanned document:** `faculty-entrepreneurship-and-technical-start-ups-policy.pdf` —
`pypdf` returned zero text characters on all 8 pages. Pages below the 50-character
threshold are sent through `_ocr_page` at 300 DPI. The indexer image installs English
Tesseract. OCR recovery and a before/after excerpt have not yet been captured from a run,
so no recovery percentage is claimed here. This requires a successful indexer run and
manual review of the extracted output.

**HTML pages:** Parsed with BeautifulSoup; `script`, `style`, `nav`, `header`, and `footer`
are removed. Each table row is emitted as cells joined with ` | ` so the row relationships
survive text extraction. The Fee Structure page and Grading page are fetched as HTML.

**Table example (Fee Structure page):** A generic `get_text(separator="\\n")` turns the
header and first rows into separate lines, losing which amount belongs to which program:

```text
Program
Fee
BBA / BS
Rs. 12,000
MBA / MS
Rs. 12,000
```

The row-aware extractor keeps each relationship together:

```text
Program | Fee
BBA / BS | Rs. 12,000
MBA / MS | Rs. 12,000
```

**Markdown fixtures:** YAML front matter stripped; body treated as a single page.

**Known extraction limits:** Figures, charts, and embedded images are not represented as
text. Any OCR errors or unrecovered cells in the scanned policy remain unmeasured until its
extracted output is reviewed.

## Cleaning

Rules applied in `indexer/pipeline/clean.py::_clean_page`:

- Normalize line endings (CRLF → LF)
- Collapse repeated spaces/tabs within each line
- Strip PDF page-number artifacts (`Page N of M`, `- N -`)
- Remove exact repeated lines found among the first/last two non-empty lines on at least
  60% of pages, while preserving clause lines that occur in the page body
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
Chunk IDs include the source, section heading, section offset, and window index. Including the
section offset keeps repeated headings within a document from generating duplicate IDs.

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

Threshold selection status: **0.92** is the shipped value. The earlier notes about trying
0.85 and 0.95 were not backed by a reproducible run against the full golden set, so they are
not treated as measured results. A threshold comparison on the real corpus remains pending.

Cache invalidation: each Chroma collection has a unique `index_version`. The API uses it
as the Redis key namespace, so a successful re-index makes all entries from the old index
unreadable to subsequent requests; they expire through the one-hour TTL.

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

### Measured real-corpus evaluation (2026-11-08)

The 15 questions in `eval/golden.yaml` were run against the existing local Minikube stack,
with the existing 777-chunk Chroma collection, Ollama `nomic-embed-text:latest` embeddings,
and `llama3.2:3b` generation. No retrieval, generation, or metric was mocked, and the corpus
was not re-indexed. Aggregate request time was about 441 seconds on the four-CPU, 6-GiB
environment. The completed responses and retrieved passages are retained in
`eval/results.json`; aggregate shipped metrics are in `eval/baseline.json`.

| Metric | Measured result |
| --- | ---: |
| Recall@3 | 0.308 |
| Recall@5 | 0.462 |
| Citation validity | 1.000 |
| Must-abstain correctness | 1.000 (2/2) |

Recall by question type (must-abstain items have no relevant passages and are excluded):

| Type | Recall@3 | Recall@5 |
| --- | ---: | ---: |
| Ordinary | 0.250 | 0.500 |
| Version | 0.500 | 0.500 |
| Exact | 0.000 | 0.000 |
| Injection | 1.000 | 1.000 |

The measured exact-term score is a known weakness and is reported without adjustment. The
golden set names and sections were not changed to inflate recall. The standard command for
repeating the measurement is `python eval/run_eval.py --api http://127.0.0.1:8000` after
starting a port-forward with `kubectl port-forward -n rahbar svc/api 8000:8000`. On a small
CPU-only host, keep the run sequential and allow several minutes. The completed run was
recovered in batches after transient API-pod restarts; the saved `items` are genuine responses
scored with the repository evaluator's recall and citation functions.

## Retrieval

The API retrieves the top-k chunks using ChromaDB cosine similarity (`api/app/retrieval/chroma.py`).
Chunks with `superseded: true` are excluded via a `where` filter — this prevents the 2023 policy
from being cited as current when both versions are indexed. A relevance floor of **0.30** rejects
low-confidence matches; questions where all retrieved chunks fall below this threshold trigger
abstention without calling the LLM.

**top_k values used:**
- During retrieval: `k=5` (configurable via `RETRIEVAL_TOP_K` in ConfigMap)
- Eval metrics: recall@3 and recall@5 both computed in `eval/run_eval.py`

<!-- Cosine distance ordering: ascending distance corresponds to descending similarity. -->
