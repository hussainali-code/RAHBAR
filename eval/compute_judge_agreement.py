#!/usr/bin/env python3
"""Recompute LLM-judge/human agreement in an existing result file."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--labels", type=Path, default=Path("eval/human_faithfulness_labels.json"))
    args = parser.parse_args()

    result = json.loads(args.result.read_text(encoding="utf-8"))
    labels = {
        str(key): bool(value)
        for key, value in json.loads(args.labels.read_text(encoding="utf-8")).get("labels", {}).items()
        if value is not None
    }

    agreements = []
    for run in result.get("runs", []):
        pairs = [
            (item, labels[item["id"]])
            for item in run.get("items", [])
            if item.get("judge") and item["id"] in labels
        ]
        if len(pairs) < 8:
            agreement = {"status": "insufficient_labels", "labelled": len(pairs), "required": 8}
        else:
            correct = sum(bool(item["judge"]["faithful"]) == label for item, label in pairs)
            agreement = {
                "status": "ok",
                "labelled": len(pairs),
                "agreement": round(correct / len(pairs), 4),
            }
        run.setdefault("e2e", {})["judge_agreement"] = agreement
        agreements.append(agreement)

    if len(agreements) >= 2 and all(item.get("agreement") is not None for item in agreements):
        result.setdefault("stochasticity", {}).setdefault("differences", {})["judge.agreement"] = round(
            abs(float(agreements[0]["agreement"]) - float(agreements[1]["agreement"])), 4
        )

    args.result.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"updated {args.result}")
    for index, agreement in enumerate(agreements, 1):
        print(f"run {index}: {agreement}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
