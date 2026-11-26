#!/usr/bin/env python3
"""Corpus rollback and superseded-document management (Assignment 03 Part A2)."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from indexer.pipeline.config import IndexerSettings, get_settings
from indexer.pipeline.store import get_client, load_index_state, save_index_state


def list_archived(archive_dir: Path) -> list[str]:
    if not archive_dir.exists():
        return []
    return [p.name for p in archive_dir.iterdir() if p.is_file()]


def _set_front_matter_superseded(path: Path, value: bool) -> None:
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return
    end = next((i for i, line in enumerate(lines[1:], 1) if line.strip() == "---"), None)
    if end is None:
        return
    flag = str(value).lower()
    for i in range(1, end):
        key, _, _ = lines[i].partition(":")
        if key.strip() == "superseded":
            lines[i] = f"superseded: {flag}"
            path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            return
    lines.insert(end, f"superseded: {flag}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _update_index_metadata(corpus_dir: Path, doc_name: str) -> None:
    index_path = corpus_dir / "_index.json"
    if not index_path.exists():
        return
    try:
        entries = json.loads(index_path.read_text(encoding="utf-8"))
    except Exception:
        return
    changed = False
    for entry in entries:
        if entry.get("file") == doc_name:
            entry["superseded"] = False
            changed = True
    if changed:
        index_path.write_text(json.dumps(entries, indent=2) + "\n", encoding="utf-8")


def _update_collection_metadata(settings: IndexerSettings, doc_name: str) -> int:
    try:
        collection = get_client(settings).get_collection(settings.collection)
        existing = collection.get(where={"source": doc_name}, include=["metadatas"])
        ids = existing.get("ids", [])
        if not ids:
            return 0
        metas = [dict(meta) for meta in existing.get("metadatas", [])]
        for meta in metas:
            meta["superseded"] = False
        collection.update(ids=ids, metadatas=metas)
        return len(ids)
    except Exception as exc:
        print(f"[*] ChromaDB metadata update skipped: {exc}")
        return 0


def restore_document(
    doc_name: str,
    corpus_dir: Path,
    archive_dir: Path,
    settings: IndexerSettings | None = None,
) -> bool:
    src_file = archive_dir / doc_name
    if not src_file.exists():
        print(f"[!] Document '{doc_name}' not found in archive {archive_dir}")
        return False

    dest_file = corpus_dir / doc_name
    corpus_dir.mkdir(parents=True, exist_ok=True)
    if dest_file.exists():
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        backup = archive_dir / f"{src_file.stem}.pre-rollback-{stamp}{src_file.suffix}"
        shutil.copy2(dest_file, backup)
        print(f"[✓] Backed up active document to {backup.name}")

    shutil.copy2(src_file, dest_file)
    _set_front_matter_superseded(dest_file, False)
    _update_index_metadata(corpus_dir, doc_name)

    effective_settings = replace(settings or get_settings(), corpus_dir=str(corpus_dir))
    state = load_index_state(str(corpus_dir))
    entry = state.get(doc_name, {})
    entry["superseded"] = False
    entry["sha256"] = ""
    state[doc_name] = entry
    save_index_state(str(corpus_dir), state)

    updated = _update_collection_metadata(effective_settings, doc_name)
    print(f"[✓] Restored '{doc_name}' from archive to active corpus.")
    print(f"[✓] Next ingestion will re-embed it; updated {updated} existing chunks to superseded=False.")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Corpus document rollback and archive tool.")
    parser.add_argument("--corpus-dir", default="corpus/raw", help="Path to corpus directory")
    parser.add_argument("--archive-dir", default="corpus/archive", help="Path to archive directory")
    parser.add_argument("--list", action="store_true", help="List archived documents")
    parser.add_argument("--restore", type=str, default="", help="Document filename to restore")
    args = parser.parse_args()

    corpus_dir = Path(args.corpus_dir)
    archive_dir = Path(args.archive_dir)

    if args.list:
        archived = list_archived(archive_dir)
        print(f"Archived documents in {archive_dir} ({len(archived)}):")
        for name in archived:
            print(f"  - {name}")
        return 0

    if args.restore:
        return 0 if restore_document(args.restore, corpus_dir, archive_dir) else 1

    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
