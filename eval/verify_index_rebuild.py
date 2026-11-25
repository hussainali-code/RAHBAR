"""Check that a rebuilt Chroma collection reproduces the Part B baseline index.

Two independent checks, written to eval/results/index_rebuild_check_<UTC>.json:

1. Chunk ids: the collection's ids (per source document, and the superseded flag) are
   compared with the chunk ids recorded in the indexer state file of the original build.
2. Retrieval replay: every Part B question is sent through the API's own
   ChromaRetriever (same embedding model, k, superseded filter) and the returned chunk
   ids and scores are compared with those recorded in the Part B result file.

    python eval/verify_index_rebuild.py --state D:\\RahbarLocalChroma\\pre_stage1_backup\\.index_state.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "api"))
DEFAULT_BASELINE = ROOT / "eval" / "results" / "eval_run_20261123_184859_judge_audit.json"
SCORE_TOLERANCE = 1e-4


def collection_ids(collection: Any) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    total = collection.count()
    for offset in range(0, total, 500):
        got = collection.get(include=["metadatas"], limit=500, offset=offset)
        for cid, meta in zip(got["ids"], got["metadatas"]):
            out[cid] = meta or {}
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--state", required=True, type=Path, help="index state file of the ORIGINAL build")
    parser.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--chroma-host", default="localhost")
    parser.add_argument("--chroma-port", type=int, default=8100)
    parser.add_argument("--collection", default="rahbar_partb_eval")
    parser.add_argument("--ollama-url", default="http://localhost:11434")
    parser.add_argument("--out-dir", type=Path, default=ROOT / "eval" / "results")
    args = parser.parse_args()

    os.environ.update({
        "CHROMA_HOST": args.chroma_host, "CHROMA_PORT": str(args.chroma_port),
        "CHROMA_COLLECTION": args.collection, "OLLAMA_URL": args.ollama_url,
        "RETRIEVER": "chroma",
    })
    from app.config import get_settings
    from app.retrieval.chroma import ChromaRetriever

    settings = get_settings()
    retriever = ChromaRetriever(settings)
    collection = retriever.client.get_collection(args.collection)

    # 1. chunk ids per document
    state = json.loads(args.state.read_text(encoding="utf-8"))
    original = {cid: (src, bool(entry.get("superseded"))) for src, entry in state.items()
                for cid in entry.get("chunk_ids", [])}
    rebuilt_meta = collection_ids(collection)
    rebuilt = {cid: (str(m.get("source", "")), bool(m.get("superseded", False)))
               for cid, m in rebuilt_meta.items()}
    per_doc: dict[str, dict[str, int]] = defaultdict(lambda: {"original": 0, "rebuilt": 0})
    for cid, (src, _) in original.items():
        per_doc[src]["original"] += 1
    for cid, (src, _) in rebuilt.items():
        per_doc[src]["rebuilt"] += 1
    missing = sorted(set(original) - set(rebuilt))
    extra = sorted(set(rebuilt) - set(original))
    superseded_mismatch = sorted(
        cid for cid in set(original) & set(rebuilt) if original[cid][1] != rebuilt[cid][1]
    )
    ids_match = not missing and not extra and not superseded_mismatch

    # 2. retrieval replay of every Part B question (repetition 1)
    baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
    items = baseline["runs"][0]["items"]
    replay = []
    for item in items:
        got = retriever.retrieve(item["question"], k=settings.top_k)
        want = item["retrieved"]
        got_ids = [p.chunk_id for p in got]
        want_ids = [r["chunk_id"] for r in want]
        max_diff = max(
            (abs(p.score - r["score"]) for p, r in zip(got, want)), default=0.0
        )
        replay.append({
            "id": item["id"], "same_ids_same_order": got_ids == want_ids,
            "same_id_set": set(got_ids) == set(want_ids),
            "max_score_diff": round(max_diff, 8),
            "baseline_ids": want_ids, "rebuilt_ids": got_ids,
        })
    order_ok = sum(r["same_ids_same_order"] for r in replay)
    score_ok = sum(r["max_score_diff"] <= SCORE_TOLERANCE for r in replay)

    result = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "collection": args.collection,
        "chroma": f"{args.chroma_host}:{args.chroma_port}",
        "state_file": str(args.state),
        "baseline_result": str(args.baseline),
        "chunk_ids": {
            "original_count": len(original), "rebuilt_count": len(rebuilt),
            "missing_from_rebuilt": missing, "extra_in_rebuilt": extra,
            "superseded_flag_mismatch": superseded_mismatch,
            "per_document": dict(sorted(per_doc.items())), "match": ids_match,
        },
        "retrieval_replay": {
            "questions": len(replay), "same_ids_same_order": order_ok,
            "scores_within_tolerance": score_ok, "score_tolerance": SCORE_TOLERANCE,
            "top_k": settings.top_k, "items": replay,
        },
    }
    args.out_dir.mkdir(parents=True, exist_ok=True)
    out = args.out_dir / f"index_rebuild_check_{datetime.now(timezone.utc):%Y%m%d_%H%M%S}.json"
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    print(f"collection {args.collection} @ {result['chroma']}")
    print(f"chunk ids : original={len(original)} rebuilt={len(rebuilt)} missing={len(missing)} "
          f"extra={len(extra)} superseded_mismatch={len(superseded_mismatch)} -> "
          f"{'MATCH' if ids_match else 'MISMATCH'}")
    for src, c in sorted(per_doc.items()):
        print(f"    {src:<55} original={c['original']:>4} rebuilt={c['rebuilt']:>4}")
    print(f"retrieval : {order_ok}/{len(replay)} questions return the same top-{settings.top_k} ids in the same order; "
          f"{score_ok}/{len(replay)} with all scores within {SCORE_TOLERANCE}")
    for r in replay:
        if not r["same_ids_same_order"]:
            print(f"    differs: {r['id']} max_score_diff={r['max_score_diff']}")
    print(f"written   : {out}")
    return 0 if ids_match and order_ok == len(replay) else 1


if __name__ == "__main__":
    raise SystemExit(main())
