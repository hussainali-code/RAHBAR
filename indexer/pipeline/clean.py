"""Stage 2: Normalize extracted text without destroying information."""

from __future__ import annotations

import re
from collections import Counter

from .models import Document, Page


def clean(doc: Document) -> Document:
    """Clean pages and remove repeated running headers/footers at page edges."""
    edge_lines: list[str] = []
    for page in doc.pages:
        lines = [line.strip() for line in page.text.splitlines() if line.strip()]
        edge_lines.extend(lines[:2] + lines[-2:])
    counts = Counter(_normalise_edge(line) for line in edge_lines)
    # Require recurrence on multiple pages and on at least 60% of pages. This
    # avoids dropping a one-off heading while catching repeated running matter.
    minimum = max(2, (len(doc.pages) * 3 + 4) // 5)
    repeated = {line for line, count in counts.items() if count >= minimum}
    return Document(
        source=doc.source,
        doc_version=doc.doc_version,
        superseded=doc.superseded,
        pages=[_clean_page(p, repeated) for p in doc.pages],
    )


def _normalise_edge(line: str) -> str:
    return re.sub(r"\s+", " ", line).casefold()


def _clean_page(page: Page, repeated_edges: set[str] | None = None) -> Page:
    text = page.text

    # normalize line endings
    text = re.sub(r"\r\n|\r", "\n", text)

    # collapse runs of spaces/tabs on a single line (preserve newlines)
    text = re.sub(r"[ \t]+", " ", text)

    # strip common PDF page-number artifacts like "Page 3 of 53" or "- 3 -"
    text = re.sub(r"(?im)^[ \t]*-?\s*\bpage\s+\d+\s+of\s+\d+\b.*$", "", text)
    text = re.sub(r"(?m)^[ \t]*-\s*\d+\s*-\s*$", "", text)

    if repeated_edges:
        lines = text.split("\n")
        nonempty = [i for i, line in enumerate(lines) if line.strip()]
        edges = set(nonempty[:2] + nonempty[-2:])
        text = "\n".join(
            line for i, line in enumerate(lines)
            if i not in edges or _normalise_edge(line.strip()) not in repeated_edges
        )

    # collapse 3+ blank lines to 2
    text = re.sub(r"\n{3,}", "\n\n", text)

    # deliberately do NOT strip:
    #   - clause numbers like 1.21, 5.4  (needed for exact-term retrieval)
    #   - parenthetical codes, CGPA thresholds, fee amounts

    return Page(source=page.source, page=page.page, text=text.strip(), ocr=page.ocr)
