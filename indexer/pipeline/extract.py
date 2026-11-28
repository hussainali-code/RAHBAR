"""Stage 1: Extract text from each document (PDF, Markdown, HTML)."""

from __future__ import annotations

import re
from pathlib import Path

from .models import Document, Page


def extract(path: str, doc_version: str, superseded: bool) -> Document:
    """Extract pages from a document file. Dispatches by suffix."""
    p = Path(path)
    suffix = p.suffix.lower()
    source = p.name

    if suffix == ".pdf":
        return _extract_pdf(p, source, doc_version, superseded)
    if suffix in (".html", ".htm"):
        return _extract_html(p, source, doc_version, superseded)
    if suffix == ".md":
        return _extract_md(p, source, doc_version, superseded)
    # plain text fallback
    text = p.read_text(encoding="utf-8", errors="replace")
    return Document(
        source=source, doc_version=doc_version, superseded=superseded,
        pages=[Page(source=source, page=1, text=text)],
    )


def _extract_pdf(p: Path, source: str, doc_version: str, superseded: bool) -> Document:
    import pdfplumber  # type: ignore[import-untyped]

    pages: list[Page] = []
    try:
        with pdfplumber.open(str(p)) as pdf:
            for i, pdf_page in enumerate(pdf.pages, 1):
                text = pdf_page.extract_text() or ""
                ocr_needed = len(text.strip()) < 50
                if ocr_needed:
                    text = _ocr_page(pdf_page)
                pages.append(Page(source=source, page=i, text=text, ocr=ocr_needed))
    except Exception:
        # Failed extraction: return document with empty text to trigger verification failure
        pages = [Page(source=source, page=1, text="", ocr=False)]
    if not pages:
        pages = [Page(source=source, page=1, text="", ocr=False)]
    return Document(source=source, doc_version=doc_version, superseded=superseded, pages=pages)


def _ocr_page(pdf_page: object) -> str:  # type: ignore[type-arg]
    """OCR a single pdfplumber page when it has no text layer."""
    try:
        import pytesseract  # type: ignore[import-untyped]
        img = pdf_page.to_image(resolution=300).original  # type: ignore[attr-defined]
        return pytesseract.image_to_string(img)
    except Exception:
        # OCR unavailable or failed; return empty string rather than crashing the pipeline
        return ""


def _extract_html(p: Path, source: str, doc_version: str, superseded: bool) -> Document:
    from bs4 import BeautifulSoup, Tag  # type: ignore[import-untyped]

    html = p.read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()
    for table in soup.find_all("table"):
        if not isinstance(table, Tag):
            continue
        rows = []
        for row in table.find_all("tr"):
            if not isinstance(row, Tag):
                continue
            cells = [
                " ".join(cell.get_text(" ", strip=True).split())
                for cell in row.find_all(["th", "td"])
                if isinstance(cell, Tag)
            ]
            if cells:
                rows.append(" | ".join(cells))
        if rows:
            table.replace_with(soup.new_string("\n" + "\n".join(rows) + "\n"))
    text = soup.get_text(separator="\n")
    text = re.sub(r"\n{3,}", "\n\n", text)
    return Document(
        source=source, doc_version=doc_version, superseded=superseded,
        pages=[Page(source=source, page=1, text=text.strip())],
    )


def _extract_md(p: Path, source: str, doc_version: str, superseded: bool) -> Document:
    """Strip YAML front matter then return the body as a single page."""
    text = p.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        end = next((i for i, line in enumerate(lines[1:], 1) if line.strip() == "---"), None)
        if end is not None:
            text = "\n".join(lines[end + 1:])
    return Document(
        source=source, doc_version=doc_version, superseded=superseded,
        pages=[Page(source=source, page=1, text=text.strip())],
    )
