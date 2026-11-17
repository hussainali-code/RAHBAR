# Corpus

Source: FAST-NUCES public website (nu.edu.pk/Downloads and related pages)  
Documents: 9 (7 PDFs and 2 HTML pages) · PDF pages: 279 (counted from the fetched PDFs)

| # | Required property | Document(s) that provide it | Evidence or notes |
| --- | --- | --- | --- |
| 1 | At least 6 documents, 40 pages | All 9 documents in corpus/sources.yaml | The seven PDFs total 279 pages; Fee Structure and Grading are HTML pages |
| 2 | Two versions of one policy | Academic Rules Undergrad Aug 2023 (`superseded: true`, `doc_version: 2023-08`) + Academic Rules Handbook Jun 2026 (`superseded: false`, `doc_version: 2026-06`) | The 2026 handbook supersedes the 2023 undergraduate rules. Metadata field `superseded: true` on the 2023 document prevents it from being cited as current policy by the retriever's `where={"superseded": False}` filter in `api/app/retrieval/chroma.py`. Both versions are indexed so version-sensitive golden questions (q09, q10) can test the filter. |
| 3 | Scanned, image-only PDF | Faculty Entrepreneurship and Technical Start-ups Policy (`faculty-entrepreneurship-and-technical-start-ups-policy.pdf`, `doc_version: 2022-05`) | `pypdf` extracted zero text characters from all 8 pages. Pages below the 50-character threshold go through the Tesseract OCR path at 300 DPI; `indexer/Dockerfile` installs English Tesseract. OCR output has not yet been verified in a cluster run, and no OCR evidence screenshot is present. |
| 4 | A table with real information | Fee Structure page (HTML, `doc_version: 2026-27`), Annual Report 2023-24 | The fetched Fee Structure page and Annual Reports provide real tables. The HTML extractor uses BeautifulSoup to retain page text; a measured before/after table example still needs to be added to `docs/PIPELINE.md`. |
| 5 | Long definitions | Student Handbook Jun 2026 (`doc_version: 2026-06`) | Contains multi-paragraph definitions of academic misconduct, plagiarism policy (spanning several pages), disciplinary committee procedures, and student rights and responsibilities — each covering multiple sections. |
| 6 | A deliberately absent topic | Hostel and transport rules are intentionally excluded. The document "Prospectus - Transport and Hostel Facilities" is commented out in `corpus/sources.yaml`. | A student asking "How do I apply for a hostel room?" or "What is the transport fee?" should receive an abstention (`answered_from_context: false`). These are plausible questions any enrolled student might ask. Golden questions q13 and q14 test this behaviour. The corpus covers academic rules, fees, and student conduct — but not accommodation or transport. |
| 7 | Exact-term content | Academic Rules Handbook Jun 2026 | Clause 1.21 (attendance requirement: 80%), clause 5.4 (academic warning threshold: CGPA < 2.00), numbered clauses throughout (1.1–9.x). The Fee Structure page lists exact amounts in PKR per credit hour by programme. Annual Report 2023-24 lists exact enrolment figures by campus and programme. Golden questions q11 (clause 1.21) and q12 (fee per credit hour) test exact-term retrieval. |

## OCR verification

To confirm that `faculty-entrepreneurship-and-technical-start-ups-policy.pdf` is truly image-only, run:

```bash
pdffonts corpus/raw/faculty-entrepreneurship-and-technical-start-ups-policy.pdf
```

An empty font table (no rows returned) confirms no embedded text layer. The indexer then sends every page through `pytesseract` at 300 DPI. Recovery rate depends on scan quality and is recorded in the indexer logs during each index run.
