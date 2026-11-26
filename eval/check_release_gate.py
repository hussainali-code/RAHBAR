from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def get_path(data: Any, dotted: str) -> Any:
    current = data
    for part in dotted.split("."):
        if not isinstance(current, dict) or part not in current:
            return None
        current = current[part]
    return current


def aggregate(result: dict[str, Any], dotted: str, how: str) -> float | None:
    values: list[float] = []
    for run in result.get("runs", []):
        value = get_path(run, dotted)
        if value is not None:
            values.append(float(value))
    if not values:
        return None
    return min(values) if how == "min" else max(values)


def fmt(value: float | None) -> str:
    return "missing" if value is None else f"{value:.4f}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply the Part C2 release gate to real result files.")
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--config", type=Path, default=Path("eval/release_gate.json"))
    args = parser.parse_args()

    config = load_json(args.config)
    baseline = load_json(args.baseline)
    candidate = load_json(args.candidate)

    outcomes: list[bool] = []
    for gate in config["gates"]:
        base_value = aggregate(baseline, gate["path"], gate["aggregate"])
        cand_value = aggregate(candidate, gate["path"], gate["aggregate"])
        if "delta" in gate and base_value is not None:
            threshold = base_value + float(gate["delta"])
        elif "absolute" in gate:
            threshold = float(gate["absolute"])
        else:
            threshold = None

        if cand_value is None or threshold is None:
            passed = False
        elif gate["op"] == ">=":
            passed = cand_value >= threshold
        elif gate["op"] == "<=":
            passed = cand_value <= threshold
        else:
            passed = False

        if gate.get("required", True):
            outcomes.append(passed)
        status = "PASS" if passed else "FAIL"
        print(
            f"[{status}] {gate['id']}: candidate={fmt(cand_value)} "
            f"{gate['op']} threshold={fmt(threshold)} (baseline={fmt(base_value)})"
        )
        print(f"       {gate['rationale']}")

    overall = all(outcomes)
    print(f"OVERALL: {'PASS' if overall else 'FAIL'}")
    return 0 if overall else 1


if __name__ == "__main__":
    raise SystemExit(main())
