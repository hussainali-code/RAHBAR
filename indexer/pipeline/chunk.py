"""Stage 3: Structure-aware chunking on section headings, then sliding window."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterator

from .models import Chunk, Document

# Matches numbered headings (1.  / 1.2  / 1.2.3) and markdown headings (#, ##, ###)
HEADING_RE = re.compile(
    r"^(?:(?:\d+\.[\d.]*)\s+\S.{0,120}|#{1,3}\s+\S.{0,120})$",
    re.MULTILINE,
)


def chunk(doc: Document, chunk_size: int, chunk_overlap: int) -> list[Chunk]:
    """Split a document into overlapping chunks anchored to section headings."""
    full_text = "\n\n".join(p.text for p in doc.pages)
    page_map = _build_page_map(doc)

    chunks: list[Chunk] = []
    for heading, body, char_offset in _split_on_headings(full_text):
        page = _char_to_page(char_offset, page_map)
        for idx, window in enumerate(_sliding_window(body, chunk_size, chunk_overlap)):
            if not window.strip():
                continue
            cid = _stable_id(doc.source, heading, char_offset, idx)
            chunks.append(Chunk(
                id=cid,
                text=window,
                source=doc.source,
                section=heading,
                page=page,
                doc_version=doc.doc_version,
                superseded=doc.superseded,
            ))
    return chunks


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _split_on_headings(text: str) -> Iterator[tuple[str, str, int]]:
    """Yield (heading, body_text, char_offset_of_heading) for each section."""
    matches = list(HEADING_RE.finditer(text))
    if not matches:
        yield ("General", text, 0)
        return
    # text before the first heading (preamble)
    if matches[0].start() > 0:
        preamble = text[: matches[0].start()].strip()
        if preamble:
            yield ("General", preamble, 0)
    for i, m in enumerate(matches):
        heading = m.group(0).strip()
        body_start = m.end()
        body_end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        yield (heading, text[body_start:body_end].strip(), m.start())


def _sliding_window(text: str, size: int, overlap: int) -> Iterator[str]:
    """Yield token-window strings of `size` tokens with `overlap` token overlap."""
    tokens = text.split()
    if not tokens:
        return
    step = max(1, size - overlap)
    for i in range(0, len(tokens), step):
        window_tokens = tokens[i : i + size]
        yield " ".join(window_tokens)
        if i + size >= len(tokens):
            break


def _stable_id(source: str, heading: str, section_offset: int, idx: int) -> str:
    """Include the section's document offset so repeated headings stay unique."""
    h = hashlib.sha256(
        f"{source}::{heading}::{section_offset}::{idx}".encode()
    ).hexdigest()[:16]
    prefix = re.sub(r"[^a-zA-Z0-9_-]", "_", source[:24])
    return f"{prefix}-{h}"


def _build_page_map(doc: Document) -> list[tuple[int, int]]:
    """Return list of (char_offset_start, page_number) sorted by offset."""
    offset = 0
    pmap: list[tuple[int, int]] = []
    for p in doc.pages:
        pmap.append((offset, p.page))
        offset += len(p.text) + 2  # +2 for "\n\n" separator
    return pmap


def _char_to_page(offset: int, pmap: list[tuple[int, int]]) -> int:
    page = 1
    for start, pnum in pmap:
        if start <= offset:
            page = pnum
        else:
            break
    return page
