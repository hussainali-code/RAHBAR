#!/usr/bin/env python3
"""E3 setup: copy a Chroma collection (ids, vectors, texts, metadata) into a new collection.

Batch B ingestion marks the main-corpus handbook as superseded and adds new chunks, so it
must not run against the Part B / Part C collection. This copies the verified main-corpus
index without re-embedding anything, so E3 starts from exactly the Part B index.

    python eval/e3_copy_collection.py --source rahbar_partb_eval --target rahbar_e3_batchb
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone

import chromadb


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", type=int, default=8100)
    parser.add_argument("--source", required=True)
    parser.add_argument("--target", required=True)
    args = parser.parse_args()

    client = chromadb.HttpClient(host=args.host, port=args.port)
    if args.target in [c.name for c in client.list_collections()]:
        print(f"refusing: collection {args.target} already exists")
        return 2
    src = client.get_collection(args.source)
    meta = dict(src.metadata or {})
    meta["index_version"] = f"{datetime.now(timezone.utc).isoformat()}-copy-of-{args.source}"
    dst = client.create_collection(args.target, metadata=meta)

    total = src.count()
    for offset in range(0, total, 200):
        got = src.get(include=["embeddings", "documents", "metadatas"], limit=200, offset=offset)
        dst.add(ids=got["ids"], embeddings=got["embeddings"], documents=got["documents"], metadatas=got["metadatas"])

    src_ids = set(src.get(include=[])["ids"])
    dst_ids = set(dst.get(include=[])["ids"])
    ok = src_ids == dst_ids and dst.count() == total
    print(f"copied {args.source} ({total}) -> {args.target} ({dst.count()}); ids identical: {src_ids == dst_ids}")
    print(f"target metadata: {dst.metadata}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
