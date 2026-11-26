from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def get_path(data: Any, dotted: str) -> Any:
    current = data
    for part in dotted.split("."):
        if not isinstance(current, dict) or part not in current:
            return None
        current = current[part]
    return current


METRICS: list[tuple[str, str, str, str]] = [
    ("module", "mean_paraphrase_similarity", "module.mean_paraphrase_similarity", "higher"),
    ("module", "mean_unrelated_similarity", "module.mean_unrelated_similarity", "lower"),
    ("module", "semantic_separation_gap", "module.semantic_separation_gap", "higher"),
    ("module", "embedding_latency_mean_ms", "module.embedding_latency_per_text_ms.mean", "lower"),
    ("module", "embedding_latency_p95_ms", "module.embedding_latency_per_text_ms.p95", "lower"),
    ("module", "determinism_max_abs_difference", "module.determinism.max_abs_difference", "lower"),
    ("component", "recall_at_3", "component.recall_at_3", "higher"),
    ("component", "recall_at_5", "component.recall_at_5", "higher"),
    ("component", "mrr", "component.mrr", "higher"),
    ("component", "ndcg_at_5", "component.ndcg_at_5", "higher"),
    ("noise", "recall_at_3_delta", "noise_test.deltas.recall_at_3", "higher"),
    ("noise", "recall_at_5_delta", "noise_test.deltas.recall_at_5", "higher"),
    ("noise", "mrr_delta", "noise_test.deltas.mrr", "higher"),
    ("noise", "ndcg_at_5_delta", "noise_test.deltas.ndcg_at_5", "higher"),
    ("e2e", "abstention_correctness", "e2e.abstention_correctness", "higher"),
    ("e2e", "answer_rate_answerable", "e2e.answer_rate_answerable", "higher"),
    ("e2e", "citation_validity", "e2e.citation_validity", "higher"),
    ("e2e", "faithfulness_llm_judge_rate", "e2e.faithfulness_llm_judge_rate", "higher"),
    ("e2e", "lexical_groundedness", "e2e.lexical_groundedness", "higher"),
    ("e2e", "latency_p50_ms", "e2e.latency_ms.p50", "lower"),
    ("e2e", "latency_p95_ms", "e2e.latency_ms.p95", "lower"),
    ("judge", "agreement", "e2e.judge_agreement.agreement", "higher"),
]


def fmt(value: float | None) -> str:
    return "-" if value is None else f"{value:.4f}"


def mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare two Part B suite result files.")
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--candidate-name", default="candidate")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    baseline = load(args.baseline)
    candidate = load(args.candidate)
    lines = [
        "# Part C1 comparison report",
        "",
        f"- Baseline: `{args.baseline}`",
        f"- Candidate ({args.candidate_name}): `{args.candidate}`",
        f"- Baseline generated: `{baseline.get('generated_at')}`",
        f"- Candidate generated: `{candidate.get('generated_at')}`",
        "",
        "| Level | Metric | Baseline 1 | Baseline 2 | Candidate 1 | Candidate 2 | Mean delta |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]

    values: dict[str, tuple[list[float], list[float]]] = {}
    for level, label, path, _direction in METRICS:
        base_vals = [float(v) for v in (get_path(run, path) for run in baseline.get("runs", [])) if v is not None]
        cand_vals = [float(v) for v in (get_path(run, path) for run in candidate.get("runs", [])) if v is not None]
        values[label] = (base_vals, cand_vals)
        delta = (
            mean(cand_vals) - mean(base_vals)
            if base_vals and cand_vals
            else None
        )
        lines.append(
            f"| {level} | `{label}` | {fmt(base_vals[0] if base_vals else None)} | "
            f"{fmt(base_vals[1] if len(base_vals) > 1 else None)} | "
            f"{fmt(cand_vals[0] if cand_vals else None)} | "
            f"{fmt(cand_vals[1] if len(cand_vals) > 1 else None)} | {fmt(delta)} |"
        )

    recall_base = min(values["recall_at_5"][0]) if values["recall_at_5"][0] else None
    recall_cand = min(values["recall_at_5"][1]) if values["recall_at_5"][1] else None
    p95_base = max(values["latency_p95_ms"][0]) if values["latency_p95_ms"][0] else None
    p95_cand = max(values["latency_p95_ms"][1]) if values["latency_p95_ms"][1] else None

    lines.extend(["", "## Interpretation", ""])
    if recall_base is None or recall_cand is None or p95_base is None or p95_cand is None:
        lines.append("Candidate results are incomplete; no experiment conclusion can be drawn.")
    else:
        recall_change = recall_cand - recall_base
        p95_change = p95_cand - p95_base
        lines.append(
            f"Worst-run recall@5 changed by {recall_change:+.4f} "
            f"({recall_base:.4f} to {recall_cand:.4f})."
        )
        lines.append(
            f"Worst-run p95 latency changed by {p95_change:+.2f} ms "
            f"({p95_base:.2f} to {p95_cand:.2f})."
        )
        if recall_change >= -0.02 and p95_change < 0:
            lines.append(
                "The candidate improves latency while keeping retrieval within the 2-point gate; "
                "release is justified if all C2 gates pass."
            )
        elif recall_change >= -0.02:
            lines.append(
                "The candidate preserves retrieval within the 2-point gate; latency did not improve "
                "in the worst run."
            )
        else:
            lines.append("The candidate regresses recall@5 beyond the 2-point gate and should be rejected.")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
