"""The indexer Job's entry point with verification and incremental update (Paper Section 4.2).

Usage:
    python -m pipeline.run --dummy          # stub mode: fake chunks, no model needed
    python -m pipeline.run                  # verify + incremental update pipeline
    python -m pipeline.run --corpus-dir X   # specify corpus directory (e.g. corpus/batch_b)
    python -m pipeline.run --force-full     # force full re-embedding

Exit code 0 means success; anything else fails the Job.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

from .config import IndexerSettings, get_settings
from .models import Chunk, Document


def log(msg: str, **fields: object) -> None:
    print(
        json.dumps({
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "logger": "rahbar.indexer",
            "msg": msg,
            **fields,
        }),
        flush=True,
    )


def _compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def _front_matter(path: Path) -> dict[str, str]:
    """Read `key: value` lines between leading '---' markers."""
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    meta: dict[str, str] = {}
    for line in lines[1:]:
        if line.strip() == "---":
            break
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()
    return meta


def discover(corpus_dir: str) -> list[tuple[Path, str, bool, dict[str, Any]]]:
    """List (path, doc_version, superseded, metadata) for every document to index."""
    root = Path(corpus_dir)
    index = root / "_index.json"
    index_meta_map: dict[str, dict[str, Any]] = {}
    if index.exists():
        try:
            entries = json.loads(index.read_text(encoding="utf-8"))
            for e in entries:
                index_meta_map[e.get("file", "")] = e
        except Exception:
            pass

    found = []
    for path in sorted(root.glob("*")):
        if path.is_dir() or path.suffix.lower() not in {".pdf", ".md", ".html", ".htm", ".txt"}:
            continue
        if path.name.lower().startswith("readme") or path.name.startswith("."):
            continue

        e = index_meta_map.get(path.name, {})
        meta = _front_matter(path) if path.suffix.lower() == ".md" else {}
        # Merge index metadata with front matter
        merged_meta = {**e, **meta, "file": path.name, "source": path.name}

        doc_version = str(merged_meta.get("doc_version", meta.get("doc_version", "unknown")))
        superseded = bool(
            merged_meta.get("superseded", meta.get("superseded", "false").lower() == "true")
        )
        found.append((path, doc_version, superseded, merged_meta))
    return found


def run_pipeline(settings: IndexerSettings, force_full: bool = False, report_path: Path | None = None) -> int:
    from .chunk import chunk
    from .clean import clean
    from .embed import embed
    from .extract import extract
    from .store import (
        get_or_create_collection,
        load_index_state,
        purge_deleted_documents,
        store_incremental,
    )
    from .verify import DocumentVerifier

    documents = discover(settings.corpus_dir)
    if not documents:
        raise SystemExit(f"no documents found in {settings.corpus_dir}")

    log("stage 1: extracting documents", total=len(documents))
    extracted_docs: list[tuple[Path, Document, dict[str, Any]]] = []
    for path, doc_version, superseded, meta in documents:
        doc = extract(str(path), doc_version, superseded)
        extracted_docs.append((path, doc, meta))

    # Stage 1.5: Verification stage (Part A1)
    quarantine_dir = Path(settings.corpus_dir) / "quarantine"
    archive_dir = Path(settings.corpus_dir) / "archive"
    verifier = DocumentVerifier(quarantine_dir=quarantine_dir, archive_dir=archive_dir)

    # Build known family versions
    corpus_versions = {
        meta.get("family", path.stem): doc_version
        for path, doc_version, _, meta in documents
        if doc_version and doc_version != "unknown"
    }

    valid_docs, verification_report = verifier.verify_corpus(extracted_docs, corpus_versions)
    log(
        "stage 1.5: verification complete",
        total=verification_report.total_evaluated,
        passed=verification_report.total_passed,
        quarantined=verification_report.total_quarantined,
    )

    # Save verification report
    rep_dest = report_path or Path(settings.corpus_dir) / "verification_report.json"
    rep_dest.parent.mkdir(parents=True, exist_ok=True)
    rep_dest.write_text(json.dumps(verification_report.to_dict(), indent=2), encoding="utf-8")
    log("saved verification report", path=str(rep_dest))

    # Stage 2: Incremental analysis (Part A2)
    state = load_index_state(settings.corpus_dir) if not force_full else {}
    active_sources = {path.name for path, _ in valid_docs}
    doc_hashes = {path.name: _compute_sha256(path) for path, _ in valid_docs}

    sources_to_index: list[tuple[Path, Document]] = []
    sources_unchanged: list[str] = []

    for path, doc in valid_docs:
        src = path.name
        curr_hash = doc_hashes[src]
        prev_entry = state.get(src, {})
        if not force_full and prev_entry and prev_entry.get("sha256") == curr_hash:
            sources_unchanged.append(src)
        else:
            sources_to_index.append((path, doc))

    log(
        "incremental state check",
        active_documents=len(active_sources),
        unchanged=len(sources_unchanged),
        needs_indexing=len(sources_to_index),
    )

    # If all documents are unchanged, 0 chunks are embedded!
    if not sources_to_index:
        log("re-running ingestion on unchanged corpus: 0 chunks embedded")
        # Ensure deleted documents are purged from collection
        import chromadb
        from chromadb.config import Settings as ChromaSettings
        try:
            client = chromadb.HttpClient(
                host=settings.chroma_host,
                port=settings.chroma_port,
                settings=ChromaSettings(anonymized_telemetry=False),
            )
            col = get_or_create_collection(client, settings)
            purged = purge_deleted_documents(client, col, active_sources, state)
            if purged > 0:
                log("purged deleted document chunks", count=purged)
        except Exception:
            pass
        return 0

    # Process only documents that changed or are new
    chunks_to_embed: list[Chunk] = []
    sources_to_replace = {path.name for path, _ in sources_to_index}

    for path, doc in sources_to_index:
        cleaned_doc = clean(doc)
        pieces = chunk(cleaned_doc, settings.chunk_size, settings.chunk_overlap)
        log("chunked changed document", source=path.name, chunks=len(pieces))
        chunks_to_embed.extend(pieces)

    if not chunks_to_embed:
        log("no chunks produced from changed documents", chunks=0)
        return 0

    log("stage 4: embedding chunks", count=len(chunks_to_embed), model=settings.embed_model)
    vectors = embed([c.text for c in chunks_to_embed], settings)

    log("stage 5: storing incremental updates to ChromaDB")
    result = store_incremental(
        new_and_modified_chunks=chunks_to_embed,
        vectors=vectors,
        settings=settings,
        sources_to_replace=sources_to_replace,
        active_sources=active_sources,
        doc_hashes=doc_hashes,
    )
    log(
        "indexer finished incremental store",
        chunks_embedded=result["chunks_embedded"],
        chunks_purged=result["chunks_purged_for_update"],
        deleted_purged=result["chunks_purged_for_deletion"],
        total_in_collection=result["total_collection_chunks"],
    )
    return result["chunks_embedded"]


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the RAHBAR index, then exit.")
    parser.add_argument("--dummy", action="store_true", help="write three fake chunks")
    parser.add_argument("--force-full", action="store_true", help="force re-indexing all documents")
    parser.add_argument("--corpus-dir", type=str, default="", help="override corpus directory")
    parser.add_argument("--report-path", type=str, default="", help="custom report output path")
    args = parser.parse_args()

    settings = get_settings()
    if args.corpus_dir:
        # Override corpus_dir on settings
        from dataclasses import replace
        settings = replace(settings, corpus_dir=args.corpus_dir)

    log(
        "indexer starting",
        dummy=args.dummy,
        force_full=args.force_full,
        corpus_dir=settings.corpus_dir,
        embed_model=settings.embed_model,
        collection=settings.collection,
        chroma=f"{settings.chroma_host}:{settings.chroma_port}",
        pod=os.environ.get("HOSTNAME", "-"),
    )
    started = time.perf_counter()
    try:
        if args.dummy:
            from .dummy import write_dummy_index
            from .store import get_client

            count = write_dummy_index(settings, get_client(settings))
        else:
            rep_path = Path(args.report_path) if args.report_path else None
            count = run_pipeline(settings, force_full=args.force_full, report_path=rep_path)
    except NotImplementedError as exc:
        log("indexer stage not implemented yet", error=str(exc))
        return 2
    except Exception as exc:
        log("indexer failed with unhandled error", error=str(exc))
        raise

    log("indexer finished", chunks_embedded=count, seconds=round(time.perf_counter() - started, 1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
