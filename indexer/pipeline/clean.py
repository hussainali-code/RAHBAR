"""Stage 2: Normalize extracted text without destroying information."""

from __future__ import annotations

import re

from .models import Document, Page


def clean(doc: Document) -> Document:
    """Apply cleaning rules to every page; preserve clause numbers and exact terms."""
    return Document(
        source=doc.source,
        doc_version=doc.doc_version,
        superseded=doc.superseded,
        pages=[_clean_page(p) for p in doc.pages],
    )


def _clean_page(page: Page) -> Page:
    text = page.text

    # normalize line endings
    text = re.sub(r"\r\n|\r", "\n", text)

    # collapse runs of spaces/tabs on a single line (preserve newlines)
    text = re.sub(r"[ \t]+", " ", text)

    # strip common PDF page-number artifacts like "Page 3 of 53" or "- 3 -"
    text = re.sub(r"(?im)^[ \t]*-?\s*\bpage\s+\d+\s+of\s+\d+\b.*$", "", text)
    text = re.sub(r"(?m)^[ \t]*-\s*\d+\s*-\s*$", "", text)

    # collapse 3+ blank lines to 2
    text = re.sub(r"\n{3,}", "\n\n", text)

    # deliberately do NOT strip:
    #   - clause numbers like 1.21, 5.4  (needed for exact-term retrieval)
    #   - parenthetical codes, CGPA thresholds, fee amounts

    return Page(source=page.source, page=page.page, text=text.strip(), ocr=page.ocr)
