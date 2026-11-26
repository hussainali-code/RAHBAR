#!/usr/bin/env python3
"""Collect the first eight answerable responses for human faithfulness labelling."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import httpx

HERE = Path(__file__).resolve().parent


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--golden", type=Path, default=HERE / "golden.jsonl")
    parser.add_argument("--out", type=Path, default=HERE / "results" / "label_samples.json")
    args = parser.parse_args()

    samples = []
    with args.golden.open("r", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip() or line.startswith("#"):
                continue
            item = json.loads(line)
            if item.get("must_abstain"):
                continue
            with httpx.Client() as client:
                response = client.post(
                    f"{args.api.rstrip('/')}/api/ask",
                    json={"question": item["question"]},
                    timeout=120.0,
                )
                response.raise_for_status()
                answer = response.json()
            samples.append({
                "id": item["id"],
                "question": item["question"],
                "expect": item.get("expect"),
                "answer": answer.get("answer", ""),
                "contexts": [
                    ret for ret in answer.get("retrieved", []) if ret.get("text")
                ],
            })
            if len(samples) == 8:
                break

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(samples, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
