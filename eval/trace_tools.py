from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def default_log() -> Path:
    value = os.environ.get("TRACE_LOG_PATH", "")
    return Path(value) if value else ROOT / "traces" / "trace.jsonl"


def load_records(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        raise SystemExit(f"trace log not found: {path}")
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise SystemExit(f"invalid JSON on line {number}: {exc}") from exc
    return records


def parse_time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def rate(values: list[bool]) -> float | None:
    if not values:
        return None
    return sum(values) / len(values)


def show_trace(args: argparse.Namespace) -> None:
    records = load_records(Path(args.log) if args.log else default_log())
    matches = [record for record in records if record.get("trace_id") == args.trace_id]
    if not matches:
        raise SystemExit(f"trace id not found: {args.trace_id}")
    record = matches[-1]
    print(f"trace_id: {record.get('trace_id')}")
    print(f"timestamp: {record.get('timestamp')}")
    print(f"collection: {record.get('collection')}")
    print(f"embedding_model: {record.get('embedding_model')}")
    print(f"model: {record.get('model')}")
    print(f"cache_hit: {record.get('cache_hit')}")
    print(f"user_query: {record.get('user_query')}")
    print("retrieved_context:")
    for item in record.get("retrieved", []):
        print(
            f"  - chunk_id={item.get('chunk_id')} document_id={item.get('document_id')} "
            f"version={item.get('document_version')} score={item.get('score')} "
            f"section={item.get('section')} page={item.get('page')}"
        )
        print(f"    text: {item.get('text')}")
    print(f"prompt_sha256: {record.get('prompt_hash')}")
    print("prompt:")
    print(record.get("prompt", ""))


def summarize_traces(args: argparse.Namespace) -> None:
    records = load_records(Path(args.log) if args.log else default_log())
    end = parse_time(args.until) if args.until else datetime.now(timezone.utc)
    if args.since:
        start = parse_time(args.since)
    elif args.window_minutes is not None:
        start = end - timedelta(minutes=args.window_minutes)
    else:
        start = datetime.min.replace(tzinfo=timezone.utc)
    selected = []
    for record in records:
        raw = record.get("timestamp")
        if not raw:
            continue
        stamp = parse_time(str(raw))
        if start <= stamp <= end:
            selected.append(record)

    top_scores = [
        float(record["retrieved"][0]["score"])
        for record in selected
        if record.get("retrieved") and record["retrieved"][0].get("score") is not None
    ]
    latencies: dict[str, list[float]] = {}
    for record in selected:
        for stage, value in record.get("latency_ms", {}).items():
            latencies.setdefault(stage, []).append(float(value))
    guardrails = [
        bool(record.get("guardrail_actions"))
        for record in selected
    ]
    summary = {
        "trace_count": len(selected),
        "window": {"start": start.isoformat(), "end": end.isoformat()},
        "top1_similarity": {
            "count": len(top_scores),
            "min": min(top_scores) if top_scores else None,
            "mean": sum(top_scores) / len(top_scores) if top_scores else None,
            "p50": percentile(top_scores, 0.50),
            "p95": percentile(top_scores, 0.95),
            "max": max(top_scores) if top_scores else None,
        },
        "abstention_rate": rate([
            not bool(record.get("response", {}).get("answered_from_context"))
            for record in selected
        ]),
        "cache_hit_rate": rate([bool(record.get("cache_hit")) for record in selected]),
        "injection_attempts_flagged": sum(guardrails),
        "latency_p95_ms": {
            stage: percentile(values, 0.95) for stage, values in sorted(latencies.items())
        },
    }
    payload = json.dumps(summary, indent=2)
    print(payload)
    if args.out:
        target = Path(args.out)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(payload + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    show = subparsers.add_parser("show", help="print the exact context and prompt for a trace id")
    show.add_argument("--trace-id", required=True)
    show.add_argument("--log", default="")
    show.set_defaults(handler=show_trace)

    summarize = subparsers.add_parser("summarize", help="summarize a trace log over a time window")
    summarize.add_argument("--log", default="")
    summarize.add_argument("--since", default="")
    summarize.add_argument("--until", default="")
    summarize.add_argument("--window-minutes", type=float, default=None)
    summarize.add_argument("--out", default="")
    summarize.set_defaults(handler=summarize_traces)

    args = parser.parse_args()
    args.handler(args)


if __name__ == "__main__":
    main()
