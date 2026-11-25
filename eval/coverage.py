"""Part E2/E4: query coverage of the golden set against a live query log.

For every live query, embed it with the live Ollama embedding model, find the most
similar golden question (cosine similarity), and call the query "covered" when that
similarity is at or above ``sim_threshold``. The covered share is compared with
``min_coverage``; the script exits 1 when coverage falls below it.

Thresholds are read from eval/coverage_config.json so the "before" and "after" runs
use the same values. Command-line overrides are allowed but recorded in the result.

Embedding uses the same function as the Part B module-level test
(eval/test_embedding.py: raw text, one input per /api/embed call), so the threshold is
on the same scale as the Part B paraphrase/unrelated means. There is no simulated
embedding fallback: if Ollama is unreachable the script exits 2.

Examples:
    python eval/coverage.py --tag before
    python eval/coverage.py --tag after --extra-golden eval/golden_additions_e4.jsonl
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_embedding import cosine_similarity, get_embedding  # noqa: E402

EVAL_DIR = Path(__file__).resolve().parent
DEFAULT_CONFIG = EVAL_DIR / "coverage_config.json"
SENSITIVITY_THRESHOLDS = [0.55, 0.60, 0.626, 0.65, 0.70, 0.75, 0.80, 0.85]

# Exit codes
EXIT_OK = 0
EXIT_BELOW_THRESHOLD = 1
EXIT_ERROR = 2


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_no}: invalid JSON: {exc}") from exc
    return rows


def load_golden(paths: list[Path]) -> list[dict[str, Any]]:
    golden: list[dict[str, Any]] = []
    seen: set[str] = set()
    for path in paths:
        for row in load_jsonl(path):
            qid = str(row["id"])
            if qid in seen:
                raise ValueError(f"duplicate golden id {qid!r} in {path}")
            seen.add(qid)
            golden.append({**row, "_file": path.as_posix()})
    return golden


def nearest(
    query_vec: list[float], golden_vecs: list[list[float]]
) -> tuple[int, float]:
    """Index and cosine similarity of the most similar golden vector."""
    best_idx, best_score = -1, -math.inf
    for idx, vec in enumerate(golden_vecs):
        score = cosine_similarity(query_vec, vec)
        if score > best_score:
            best_idx, best_score = idx, score
    return best_idx, best_score


def coverage_share(scores: list[float], threshold: float) -> float:
    if not scores:
        return 0.0
    return sum(1 for s in scores if s >= threshold) / len(scores)


def group_uncovered(matches: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for match in matches:
        if not match["covered"]:
            groups[match.get("topic") or "unlabelled"].append(
                {"id": match["id"], "query": match["query"], "score": match["score"]}
            )
    return dict(sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0])))


def score_stats(scores: list[float]) -> dict[str, float | int | None]:
    if not scores:
        return {"n": 0, "mean": None, "min": None, "max": None}
    return {
        "n": len(scores),
        "mean": round(sum(scores) / len(scores), 4),
        "min": round(min(scores), 4),
        "max": round(max(scores), 4),
    }


def model_digest(ollama_url: str, model: str) -> str | None:
    """Record the exact model digest for traceability (best effort)."""
    try:
        import httpx

        resp = httpx.get(f"{ollama_url.rstrip('/')}/api/tags", timeout=10.0)
        resp.raise_for_status()
        for entry in resp.json().get("models", []):
            name = entry.get("name", "")
            if name == model or name.split(":")[0] == model.split(":")[0]:
                return entry.get("digest")
    except Exception:
        return None
    return None


def build_report(
    live: list[dict[str, Any]],
    golden: list[dict[str, Any]],
    live_vecs: list[list[float]],
    golden_vecs: list[list[float]],
    sim_threshold: float,
) -> dict[str, Any]:
    matches: list[dict[str, Any]] = []
    for row, vec in zip(live, live_vecs):
        idx, score = nearest(vec, golden_vecs)
        g = golden[idx]
        matches.append(
            {
                "id": row["id"],
                "query": row["query"],
                "domain": row.get("domain"),
                "topic": row.get("topic"),
                "nearest_golden_id": g["id"],
                "nearest_golden_question": g["question"],
                "nearest_golden_file": g["_file"],
                "score": round(score, 4),
                "covered": score >= sim_threshold,
            }
        )
    scores = [m["score"] for m in matches]
    by_domain: dict[str, dict[str, Any]] = {}
    for domain in sorted({str(m["domain"]) for m in matches}):
        subset = [m for m in matches if str(m["domain"]) == domain]
        sub_scores = [m["score"] for m in subset]
        by_domain[domain] = {
            "count": len(subset),
            "covered": sum(1 for m in subset if m["covered"]),
            "coverage": round(coverage_share(sub_scores, sim_threshold), 4),
            "nearest_score": score_stats(sub_scores),
        }
    return {
        "live_count": len(live),
        "golden_count": len(golden),
        "covered_count": sum(1 for m in matches if m["covered"]),
        "coverage": round(coverage_share(scores, sim_threshold), 4),
        "by_domain_label": by_domain,
        "uncovered_by_topic": group_uncovered(matches),
        "sensitivity": {
            f"{t:.3f}": round(coverage_share(scores, t), 4) for t in SENSITIVITY_THRESHOLDS
        },
        "matches": matches,
    }


def print_summary(result: dict[str, Any]) -> None:
    cfg = result["config"]
    rep = result["report"]
    print(f"RAHBAR query coverage  [{result['tag']}]  {result['generated_at']}")
    print(f"  embedding model : {cfg['embed_model']} ({cfg.get('embed_model_digest') or 'digest n/a'})")
    print(f"  live queries    : {rep['live_count']}  ({cfg['live_path']})")
    print(f"  golden questions: {rep['golden_count']}  ({', '.join(cfg['golden_paths'])})")
    print(f"  sim threshold   : {cfg['sim_threshold']}   min coverage: {cfg['min_coverage']}")
    print()
    print(f"  {'id':<5} {'score':>6}  {'cov':<3}  {'nearest':<6} query")
    for m in rep["matches"]:
        mark = "yes" if m["covered"] else "NO"
        print(f"  {m['id']:<5} {m['score']:>6.3f}  {mark:<3}  {m['nearest_golden_id']:<6} {m['query'][:70]}")
    print()
    for domain, info in rep["by_domain_label"].items():
        stats = info["nearest_score"]
        print(
            f"  {domain:<14} covered {info['covered']}/{info['count']} ({info['coverage']:.1%})"
            f"  nearest score mean {stats['mean']}  min {stats['min']}  max {stats['max']}"
        )
    print()
    print("  Uncovered queries by topic:")
    if not rep["uncovered_by_topic"]:
        print("    (none)")
    for topic, items in rep["uncovered_by_topic"].items():
        print(f"    {topic} ({len(items)}):")
        for item in items:
            print(f"      {item['id']}  {item['score']:.3f}  {item['query']}")
    print()
    sens = "  ".join(f"{t}:{v:.0%}" for t, v in rep["sensitivity"].items())
    print(f"  Sensitivity (coverage at other thresholds): {sens}")
    print()
    verdict = "PASS" if result["passed"] else "FAIL"
    print(
        f"  COVERAGE: {rep['covered_count']}/{rep['live_count']} = {rep['coverage']:.1%}"
        f"  (min {cfg['min_coverage']:.0%})  ->  {verdict}"
    )
    print(f"  result file: {result['result_file']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--live", default=str(EVAL_DIR / "live_queries.jsonl"))
    parser.add_argument("--golden", default=str(EVAL_DIR / "golden.jsonl"))
    parser.add_argument("--extra-golden", action="append", default=[], help="additional golden JSONL (repeatable)")
    parser.add_argument("--ollama-url", default=os.environ.get("OLLAMA_URL", "http://localhost:11434"))
    parser.add_argument("--model", default=None, help="embedding model (default: from config)")
    parser.add_argument("--sim-threshold", type=float, default=None, help="override config sim_threshold")
    parser.add_argument("--min-coverage", type=float, default=None, help="override config min_coverage")
    parser.add_argument("--tag", default="run", help="label for the result file, e.g. before / after")
    parser.add_argument("--out-dir", default=str(EVAL_DIR / "results"))
    args = parser.parse_args(argv)

    try:
        config = json.loads(Path(args.config).read_text(encoding="utf-8"))
        sim_threshold = float(args.sim_threshold if args.sim_threshold is not None else config["sim_threshold"])
        min_coverage = float(args.min_coverage if args.min_coverage is not None else config["min_coverage"])
        model = args.model or config.get("embed_model", "nomic-embed-text")
        live_path = Path(args.live)
        golden_paths = [Path(args.golden), *(Path(p) for p in args.extra_golden)]
        live = load_jsonl(live_path)
        golden = load_golden(golden_paths)
        if not live or not golden:
            raise ValueError("live query set and golden set must both be non-empty")
    except (OSError, KeyError, ValueError) as exc:
        print(f"coverage: input error: {exc}", file=sys.stderr)
        return EXIT_ERROR

    started = time.perf_counter()
    try:
        golden_vecs = [get_embedding(g["question"], args.ollama_url, model) for g in golden]
        live_vecs = [get_embedding(q["query"], args.ollama_url, model) for q in live]
    except RuntimeError as exc:
        print(f"coverage: {exc}", file=sys.stderr)
        return EXIT_ERROR
    embed_seconds = time.perf_counter() - started

    report = build_report(live, golden, live_vecs, golden_vecs, sim_threshold)
    now = datetime.now(timezone.utc)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"coverage_{args.tag}_{now.strftime('%Y%m%d_%H%M%S')}.json"
    if out_file.exists():  # never overwrite an earlier result
        print(f"coverage: refusing to overwrite {out_file}", file=sys.stderr)
        return EXIT_ERROR

    result: dict[str, Any] = {
        "tag": args.tag,
        "generated_at": now.isoformat(),
        "config": {
            "config_file": Path(args.config).as_posix(),
            "sim_threshold": sim_threshold,
            "min_coverage": min_coverage,
            "overridden": {
                "sim_threshold": args.sim_threshold is not None,
                "min_coverage": args.min_coverage is not None,
            },
            "embed_model": model,
            "embed_model_digest": model_digest(args.ollama_url, model),
            "ollama_url": args.ollama_url,
            "live_path": live_path.as_posix(),
            "golden_paths": [p.as_posix() for p in golden_paths],
        },
        "embed_seconds": round(embed_seconds, 2),
        "report": report,
        "passed": report["coverage"] >= min_coverage,
        "result_file": out_file.as_posix(),
    }
    out_file.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print_summary(result)
    return EXIT_OK if result["passed"] else EXIT_BELOW_THRESHOLD


if __name__ == "__main__":
    raise SystemExit(main())
