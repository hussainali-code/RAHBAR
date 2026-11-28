"""The indexer Job's entry point with verification and incremental update (Paper Section 4.2).

Usage:
    python -m pipeline.run --dummy
    python -m pipeline.run --corpus-dir corpus/batch_b
    python -m pipeline.run --force-full
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import IndexerSettings, get_settings
from .models import Chunk, Document
from .verify import document_family, version_key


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
    root = Path(corpus_dir)
    index_meta_map: dict[str, dict[str, Any]] = {}
    index = root / "_index.json"
    if index.exists():
        try:
            for entry in json.loads(index.read_text(encoding="utf-8")):
                index_meta_map[entry.get("file", "")] = entry
        except Exception:
            pass

    found = []
    for path in sorted(root.glob("*")):
        if path.is_dir() or path.suffix.lower() not in {".pdf", ".md", ".html", ".htm", ".txt"}:
            continue
        if path.name.lower().startswith("readme") or path.name.startswith("."):
            continue

        entry = index_meta_map.get(path.name, {})
        meta = _front_matter(path) if path.suffix.lower() == ".md" else {}
        merged_meta = {**entry, **meta, "file": path.name, "source": path.name}
        doc_version = str(merged_meta.get("doc_version", "unknown"))
        raw_superseded = merged_meta.get("superseded", "false")
        if isinstance(raw_superseded, bool):
            superseded = raw_superseded
        else:
            superseded = str(raw_superseded).strip().lower() == "true"
        found.append((path, doc_version, superseded, merged_meta))
    return found


def _build_corpus_versions(
    groups: list[tuple[Path, str, bool, dict[str, Any]]],
) -> dict[str, str]:
    versions: dict[str, str] = {}
    for path, doc_version, _, meta in groups:
        if not doc_version or doc_version == "unknown":
            continue
        family = document_family(path.name, meta)
        current = versions.get(family)
        if current is None or version_key(doc_version) > version_key(current):
            versions[family] = doc_version
    return versions


def _resolve_reference_corpus(
    corpus_dir: str,
    explicit: str,
    disabled: bool,
) -> Path | None:
    if disabled:
        return None
    if explicit:
        return Path(explicit)
    default = Path("corpus/raw")
    if not default.exists():
        return None
    try:
        if Path(corpus_dir).resolve() == default.resolve():
            return None
    except OSError:
        if Path(corpus_dir) == default:
            return None
    return default


def _write_verification_reports(
    report: Any,
    settings: IndexerSettings,
    report_path: Path | None,
) -> Path:
    corpus_dest = report_path or Path(settings.corpus_dir) / "verification_report.json"
    corpus_dest.parent.mkdir(parents=True, exist_ok=True)
    corpus_dest.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    # On Kubernetes the image filesystem is read-only, so RESULTS_DIR points the
    # per-run report copy at the results volume (Part F2).
    project_root = Path(__file__).resolve().parents[2]
    results_dir = Path(os.environ.get("RESULTS_DIR") or project_root / "eval" / "results")
    results_dir.mkdir(parents=True, exist_ok=True)
    eval_dest = results_dir / f"verification_report_{timestamp}.json"
    eval_dest.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")
    log("saved verification report", path=str(corpus_dest), results_copy=str(eval_dest))
    return eval_dest


def _print_verification_table(report: dict[str, Any]) -> None:
    """Human-readable A1 summary: pass/fail per check with the reason, per document."""
    print(
        f"\nVERIFICATION REPORT  evaluated={report['total_evaluated']} "
        f"passed={report['total_passed']} quarantined={report['total_quarantined']} "
        f"reference_docs={report['reference_documents']} "
        f"near_dup_threshold={report['near_duplicate_threshold']}"
    )
    for doc in report["documents"]:
        verdict = "QUARANTINED" if doc["quarantined"] else "ACCEPTED"
        print(f"\n[{verdict}] {doc['source']}")
        for name, check in doc["checks"].items():
            print(f"    {name:<12} {check['status'].upper():<4}  {check['reason']}")
    sys.stdout.flush()


def run_pipeline(
    settings: IndexerSettings,
    force_full: bool = False,
    report_path: Path | None = None,
    reference_corpus: Path | None = None,
    verify_only: bool = False,
) -> int:
    from .chunk import chunk
    from .clean import clean
    from .embed import embed
    from .extract import extract
    from .store import (
        archive_superseded_document,
        get_client,
        get_or_create_collection,
        load_index_state,
        mark_superseded,
        purge_deleted_documents,
        save_index_state,
        store_incremental,
    )
    from .verify import DocumentVerifier

    documents = discover(settings.corpus_dir)
    if not documents:
        raise SystemExit(f"no documents found in {settings.corpus_dir}")
    documents.sort(
        key=lambda item: (0 if str(item[3].get("defect", "")) == "none" else 1, item[0].name)
    )

    reference_path = reference_corpus
    if reference_path is not None:
        reference_path = Path(reference_path)
    reference_groups = discover(str(reference_path)) if reference_path and reference_path.exists() else []
    target_paths = {path.resolve() for path, _, _, _ in documents}
    reference_groups = [item for item in reference_groups if item[0].resolve() not in target_paths]

    log(
        "stage 1: extracting documents",
        total=len(documents),
        reference_documents=len(reference_groups),
    )
    extracted_docs: list[tuple[Path, Document, dict[str, Any]]] = []
    for path, doc_version, superseded, meta in documents:
        extracted_docs.append((path, extract(str(path), doc_version, superseded), meta))

    reference_docs: list[tuple[Path, Document, dict[str, Any]]] = []
    for path, doc_version, superseded, meta in reference_groups:
        reference_docs.append((path, extract(str(path), doc_version, superseded), meta))

    corpus_versions = _build_corpus_versions(documents + reference_groups)
    verifier = DocumentVerifier(
        quarantine_dir=Path(settings.corpus_dir) / "quarantine",
        archive_dir=Path(settings.corpus_dir) / "archive",
        near_duplicate_threshold=settings.near_duplicate_threshold,
        embed_fn=lambda texts: embed(texts, settings),
        embed_model=settings.embed_model,
    )
    valid_docs, verification_report = verifier.verify_corpus(extracted_docs, corpus_versions, reference_docs)
    log(
        "stage 1.5: verification complete",
        total=verification_report.total_evaluated,
        passed=verification_report.total_passed,
        quarantined=verification_report.total_quarantined,
        references=verification_report.reference_documents,
    )
    _write_verification_reports(verification_report, settings, report_path)
    # A1 evidence in every run (also in `kubectl logs` of the ingestion Job).
    _print_verification_table(verification_report.to_dict())
    if verify_only:
        # A1 only: no index state, archive or vector-store changes.
        log("verify-only: stopped before index state and vector store", chunks_embedded=0)
        return 0

    state = load_index_state(settings.corpus_dir) if not force_full else {}
    active_sources = {path.name for path, _ in valid_docs}
    doc_hashes = {path.name: _compute_sha256(path) for path, _ in valid_docs}
    doc_superseded = {path.name: doc.superseded for path, doc in valid_docs}
    meta_by_source = {path.name: meta for path, _, _, meta in documents}
    archive_dir = Path(settings.corpus_dir) / "archive"
    sources_to_mark = set()

    for path, doc in valid_docs:
        family = document_family(path.name, meta_by_source.get(path.name, {}))
        latest = corpus_versions.get(family)
        if latest and version_key(latest) > version_key(doc.doc_version):
            if not doc.superseded:
                archive_superseded_document(path, archive_dir)
                log("archived superseded document", source=path.name, latest=latest)
            doc.superseded = True
            doc_superseded[path.name] = True
            sources_to_mark.add(path.name)

    for path, version, superseded, meta in reference_groups:
        family = document_family(path.name, meta)
        latest = corpus_versions.get(family)
        if latest and version_key(latest) > version_key(version) and not superseded:
            archive_superseded_document(path, archive_dir)
            sources_to_mark.add(path.name)
            log("archived superseded reference", source=path.name, latest=latest)

    updated_metadata_chunks = mark_superseded(settings, sources_to_mark)
    if sources_to_mark:
        log("marked superseded metadata", sources=sorted(sources_to_mark), chunks=updated_metadata_chunks)
    if not force_full:
        state = load_index_state(settings.corpus_dir)

    sources_to_index: list[tuple[Path, Document]] = []
    sources_unchanged: list[str] = []
    for path, doc in valid_docs:
        src = path.name
        prev_entry = state.get(src, {})
        previous_hash = prev_entry.get("sha256")
        previous_superseded = bool(prev_entry.get("superseded", False))
        if (
            not force_full
            and prev_entry
            and previous_hash == doc_hashes[src]
            and previous_superseded == doc.superseded
        ):
            sources_unchanged.append(src)
        else:
            sources_to_index.append((path, doc))

    log(
        "incremental state check",
        active_documents=len(active_sources),
        unchanged=len(sources_unchanged),
        needs_indexing=len(sources_to_index),
    )

    if not sources_to_index:
        log("re-running ingestion on unchanged corpus: 0 chunks embedded")
        try:
            client = get_client(settings)
            collection = get_or_create_collection(client, settings)
            purged = purge_deleted_documents(client, collection, active_sources, state)
            if purged > 0:
                log("purged deleted document chunks", count=purged)
        except Exception as exc:
            log("deleted-document purge skipped", error=str(exc))
        save_index_state(settings.corpus_dir, state)
        return 0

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
        doc_superseded=doc_superseded,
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
    parser.add_argument("--report-path", type=str, default="", help="custom verification report path")
    parser.add_argument("--reference-corpus", type=str, default="", help="corpus used only for cross-batch checks")
    parser.add_argument("--no-reference-corpus", action="store_true", help="disable cross-batch reference corpus")
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="run A1 verification and write the report, then stop (no index or vector-store writes)",
    )
    args = parser.parse_args()

    settings = get_settings()
    if args.corpus_dir:
        settings = replace(settings, corpus_dir=args.corpus_dir)

    reference_path = _resolve_reference_corpus(
        settings.corpus_dir,
        args.reference_corpus,
        args.no_reference_corpus,
    )
    log(
        "indexer starting",
        dummy=args.dummy,
        force_full=args.force_full,
        corpus_dir=settings.corpus_dir,
        reference_corpus=str(reference_path) if reference_path else "-",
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
            count = run_pipeline(
                settings,
                force_full=args.force_full,
                report_path=Path(args.report_path) if args.report_path else None,
                reference_corpus=reference_path,
                verify_only=args.verify_only,
            )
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
