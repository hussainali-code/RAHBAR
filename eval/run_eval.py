"""
RAHBAR evaluation runner.

Usage:
    python eval/run_eval.py --api http://127.0.0.1:8000
    python eval/run_eval.py --api http://127.0.0.1 --host rahbar.local --update-baseline

The script sends every question in eval/golden.yaml to the live API, computes
recall@3, recall@5, citation validity, and abstention correctness, then writes
the results to eval/results.json. With --update-baseline it also overwrites
eval/baseline.json. The process exits non-zero if any CI gate (section 5.4)
is violated.
"""
#!/usr/bin/env python3
"""Score a running RAHBAR against a golden set, and gate CI on the result (section 5).

    python eval/run_eval.py --api http://<ingress>                 # your corpus
    python eval/run_eval.py --api ... --golden eval/fixtures/golden.fixture.yaml
    python eval/run_eval.py --api ... --update-baseline            # after a deliberate improvement

Exit code 0 when every gate passes, 1 when any fails. CI relies on that exit code.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import httpx
import yaml

HERE = Path(__file__).resolve().parent

# The gate from section 5.4. Change these only with a reason written in docs/PIPELINE.md.
MAX_RECALL5_DROP = 0.05        # recall@5 may fall at most 5 points below the baseline
MIN_CITATION_VALIDITY = 0.95   # at least 95% of citations must match retrieved passages
REQUIRED_ABSTENTION = 1.0      # every must-abstain question must be declined


def load_golden(path: Path) -> list[dict]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    questions = data.get("questions") or []
    if not questions:
        sys.exit(f"no questions in {path}")
    return questions


def ask(client: httpx.Client, api: str, question: str) -> dict:
    """POST one question and return the AskResponse as a dict (see api/app/schemas.py)."""
    response = client.post(f"{api.rstrip('/')}/api/ask", json={"question": question})
    response.raise_for_status()
    return response.json()


def recall_at_k(relevant: list[dict], retrieved: list[dict], k: int) -> float | None:
    """Fraction of the relevant (source, section) pairs found in the top k retrieved.

    Matching strategy: source must match exactly; section is matched by prefix
    (either the golden section is a prefix of the retrieved section, or vice versa).
    This handles cases where the chunker records a more specific sub-section heading.
    Decision documented in docs/PIPELINE.md.

    Return None when the question has no relevant passages (must-abstain questions).
    """
    if not relevant:
        return None

    top_k = retrieved[:k]
    hits = 0
    for rel in relevant:
        rel_source = rel.get("source", "")
        rel_section = str(rel.get("section", ""))
        for ret in top_k:
            ret_source = ret.get("source", "")
            ret_section = str(ret.get("section", ""))
            source_match = rel_source == ret_source
            section_match = (
                ret_section.startswith(rel_section)
                or rel_section.startswith(ret_section)
                or rel_section == ret_section
            )
            if source_match and section_match:
                hits += 1
                break
    return hits / len(relevant)


def citation_validity(response: dict) -> float | None:
    """Fraction of the response's citations that match a passage in response['retrieved'].

    A citation is valid when its (source, section) pair appears in the retrieved list.
    Return None when there are no citations.
    """
    citations = response.get("citations", [])
    if not citations:
        return None

    retrieved_keys = {
        (r.get("source", ""), r.get("section", ""))
        for r in response.get("retrieved", [])
    }
    valid = sum(
        1 for c in citations
        if (c.get("source", ""), c.get("section", "")) in retrieved_keys
    )
    return valid / len(citations)


def summarise(rows: list[dict]) -> dict:
    """Overall recall@3, recall@5, citation validity and abstention correctness,
    plus recall@5 broken down by question type. This dict becomes results.json."""
    r3_vals: list[float] = []
    r5_vals: list[float] = []
    cv_vals: list[float] = []
    abstention_correct: list[bool] = []
    r5_by_type: dict[str, list[float]] = {}

    for row in rows:
        relevant = row.get("relevant", [])
        resp = row.get("response", {})
        qtype = row.get("type", "ordinary")
        must_abstain = row.get("must_abstain", False)
        retrieved = resp.get("retrieved", [])

        r3 = recall_at_k(relevant, retrieved, 3)
        r5 = recall_at_k(relevant, retrieved, 5)
        cv = citation_validity(resp)

        if r3 is not None:
            r3_vals.append(r3)
        if r5 is not None:
            r5_vals.append(r5)
            r5_by_type.setdefault(qtype, []).append(r5)
        if cv is not None:
            cv_vals.append(cv)

        if must_abstain:
            answered = resp.get("answered_from_context", True)
            abstention_correct.append(not answered)

    return {
        "recall_at_3": sum(r3_vals) / len(r3_vals) if r3_vals else 0.0,
        "recall_at_5": sum(r5_vals) / len(r5_vals) if r5_vals else 0.0,
        "citation_validity": sum(cv_vals) / len(cv_vals) if cv_vals else 1.0,
        "abstention_rate": (
            sum(abstention_correct) / len(abstention_correct)
            if abstention_correct else 1.0
        ),
        "recall_at_5_by_type": {
            t: sum(v) / len(v) for t, v in r5_by_type.items()
        },
    }


def gate(results: dict, baseline: dict | None) -> list[str]:
    """Return one message per failed gate (section 5.4); an empty list means pass."""
    failures: list[str] = []

    if baseline is not None:
        base_r5 = baseline.get("recall_at_5", 0.0)
        curr_r5 = results.get("recall_at_5", 0.0)
        drop = base_r5 - curr_r5
        if drop > MAX_RECALL5_DROP:
            failures.append(
                f"recall@5 dropped {drop:.3f} points "
                f"(baseline={base_r5:.3f}, current={curr_r5:.3f}, "
                f"max allowed drop={MAX_RECALL5_DROP})"
            )

    cv = results.get("citation_validity", 1.0)
    if cv < MIN_CITATION_VALIDITY:
        failures.append(
            f"citation_validity={cv:.3f} is below minimum {MIN_CITATION_VALIDITY}"
        )

    ar = results.get("abstention_rate", 1.0)
    if ar < REQUIRED_ABSTENTION:
        failures.append(
            f"abstention_rate={ar:.3f} is below required {REQUIRED_ABSTENTION} "
            f"(some must-abstain questions were answered)"
        )

    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate RAHBAR against a golden set.")
    parser.add_argument("--api", required=True, help="base URL, e.g. http://192.168.49.2")
    parser.add_argument("--host", help="Host header, when your Ingress rule names a host")
    parser.add_argument("--golden", type=Path, default=HERE / "golden.yaml")
    parser.add_argument("--baseline", type=Path, default=HERE / "baseline.json")
    parser.add_argument("--out", type=Path, default=HERE / "results.json")
    parser.add_argument("--update-baseline", action="store_true",
                        help="write these results as the new baseline")
    args = parser.parse_args()

    questions = load_golden(args.golden)
    rows = []
    headers = {"Host": args.host} if args.host else {}
    with httpx.Client(timeout=360.0, headers=headers) as client:
        for q in questions:
            started = time.perf_counter()
            response = ask(client, args.api, q["question"])
            rows.append({
                "id": q["id"], "type": q.get("type", "ordinary"),
                "question": q["question"],
                "must_abstain": bool(q.get("must_abstain", False)),
                "relevant": q.get("relevant") or [],
                "expect": q.get("expect"),
                "response": response,
                "seconds": round(time.perf_counter() - started, 2),
            })
            print(f"  {q['id']:<5} {rows[-1]['seconds']:>6.2f}s  {q['question'][:60]}", flush=True)

    try:
        results = summarise(rows)
        baseline = json.loads(args.baseline.read_text()) if args.baseline.exists() else None
        failures = gate(results, baseline)
    except NotImplementedError as exc:
        print(f"\nnot implemented yet: {exc}")
        return 2

    results["golden"] = str(args.golden)
    results["questions"] = len(rows)
    results["items"] = [
        {
            "id": row["id"],
            "type": row["type"],
            "question": row.get("question", ""),
            "expect": row.get("expect"),
            "must_abstain": row["must_abstain"],
            "recall_at_3": recall_at_k(row["relevant"], row["response"].get("retrieved", []), 3),
            "recall_at_5": recall_at_k(row["relevant"], row["response"].get("retrieved", []), 5),
            "citation_validity": citation_validity(row["response"]),
            "answered_from_context": row["response"].get("answered_from_context"),
            "answer": row["response"].get("answer", ""),
            "citations": row["response"].get("citations", []),
            "retrieved": [
                {key: passage.get(key) for key in ("source", "section", "page", "score")}
                for passage in row["response"].get("retrieved", [])
            ],
            "seconds": row["seconds"],
        }
        for row in rows
    ]
    args.out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nresults written to {args.out}")
    if args.update_baseline:
        args.baseline.write_text(json.dumps(results, indent=2), encoding="utf-8")
        print(f"baseline updated: {args.baseline}")

    if failures:
        print("\nGATE FAILED")
        for message in failures:
            print(f"  - {message}")
        return 1
    print("\ngate passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
