#!/usr/bin/env python3
"""Three-level RAGOps evaluation suite with two full, seeded repetitions.

Level 1 uses live Ollama embeddings only. Level 2 scores retrieval against the
human-reviewed golden set. Level 3 uses the live Ollama LLM judge for faithfulness.
Stochasticity is reported as the absolute difference for every metric between
the two full repetitions.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import httpx

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

try:
    from eval.judge import judge_faithfulness
    from eval.metrics import (
        compute_citation_validity,
        compute_mrr,
        compute_ndcg_at_k,
        compute_recall_at_k,
        evaluate_faithfulness,
        inject_typo,
        mean,
        percentile,
    )
    from eval.test_embedding import run_embedding_evaluation
except ModuleNotFoundError:
    from judge import judge_faithfulness
    from metrics import (
        compute_citation_validity,
        compute_mrr,
        compute_ndcg_at_k,
        compute_recall_at_k,
        evaluate_faithfulness,
        inject_typo,
        mean,
        percentile,
    )
    from test_embedding import run_embedding_evaluation

AskFn = Callable[[str], dict[str, Any]]


def load_golden(path: Path) -> list[dict[str, Any]]:
    questions: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line and not line.startswith("#"):
                questions.append(json.loads(line))
    return questions


def load_labels(path: Path) -> dict[str, bool]:
    if not path.exists():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {
        str(key): bool(value)
        for key, value in payload.get("labels", {}).items()
        if value is not None
    }


def ask_live(api_url: str) -> AskFn:
    client = httpx.Client()

    def ask(question: str) -> dict[str, Any]:
        for attempt in range(6):
            try:
                response = client.post(
                    f"{api_url.rstrip('/')}/api/ask",
                    json={"question": question},
                    timeout=660.0,
                )
                response.raise_for_status()
                return response.json()
            except (httpx.TimeoutException, httpx.TransportError, httpx.HTTPStatusError) as exc:
                # Transient: API pod restarting or node under memory pressure. 4xx is not retried.
                if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code < 500:
                    raise
                if attempt == 5:
                    raise
                time.sleep(10 * (attempt + 1))

    return ask


def ask_offline() -> AskFn:
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from api.app.config import get_settings
    from api.app.providers.llm import get_provider
    from api.app.retrieval import get_retriever
    from api.app.services.answer import answer_question

    settings = get_settings()
    retriever = get_retriever(settings)
    provider = get_provider(settings)

    def ask(question: str) -> dict[str, Any]:
        response = answer_question(question, retriever, provider, settings)
        return json.loads(response.model_dump_json())

    return ask


def item_metrics(item: dict[str, Any]) -> dict[str, float | None]:
    relevant = item.get("relevant", [])
    retrieved = item.get("retrieved", [])
    return {
        "recall_at_3": compute_recall_at_k(relevant, retrieved, 3),
        "recall_at_5": compute_recall_at_k(relevant, retrieved, 5),
        "mrr": compute_mrr(relevant, retrieved),
        "ndcg_at_5": compute_ndcg_at_k(relevant, retrieved, 5),
    }


def summarise_component(items: list[dict[str, Any]]) -> dict[str, Any]:
    answerable = [item for item in items if not item.get("must_abstain")]
    keys = ["recall_at_3", "recall_at_5", "mrr", "ndcg_at_5"]
    per_item = {item["id"]: item_metrics(item) for item in answerable}
    summary: dict[str, Any] = {
        key: mean([metrics[key] for metrics in per_item.values()]) for key in keys
    }
    summary["per_item"] = per_item
    return summary


def summarise_e2e(items: list[dict[str, Any]], labels: dict[str, bool]) -> dict[str, Any]:
    unanswerable = [item for item in items if item.get("must_abstain")]
    answerable = [item for item in items if not item.get("must_abstain")]
    latencies = [item["latency_ms"] for item in items]

    pairs = [
        (item, labels[item["id"]])
        for item in answerable
        if item.get("judge") and item["id"] in labels
    ]
    if len(pairs) < 8:
        agreement: dict[str, Any] = {
            "status": "insufficient_labels",
            "labelled": len(pairs),
            "required": 8,
        }
    else:
        correct = sum(bool(item["judge"]["faithful"]) == label for item, label in pairs)
        agreement = {
            "status": "ok",
            "labelled": len(pairs),
            "agreement": round(correct / len(pairs), 4),
        }

    return {
        "abstention_correctness": mean(
            [1.0 if not item["answered_from_context"] else 0.0 for item in unanswerable]
        ),
        "answer_rate_answerable": mean(
            [1.0 if item["answered_from_context"] else 0.0 for item in answerable]
        ),
        "citation_validity": mean(
            [item["citation_validity"] for item in answerable if item.get("citation_validity") is not None]
        ),
        "faithfulness_llm_judge_rate": mean(
            [1.0 if item["judge"]["faithful"] else 0.0 for item in answerable if item.get("judge")]
        ),
        "lexical_groundedness": mean(
            [item["lexical_groundedness"] for item in answerable]
        ),
        "latency_ms": {
            "p50": round(percentile(latencies, 0.50), 2),
            "p95": round(percentile(latencies, 0.95), 2),
        },
        "judge_agreement": agreement,
    }


def run_noise_test(
    questions: list[dict[str, Any]],
    baseline_items: list[dict[str, Any]],
    ask: AskFn,
    seed: int,
) -> dict[str, Any]:
    rng = random.Random(seed)
    baseline_by_id = {item["id"]: item_metrics(item) for item in baseline_items}
    noisy_items: list[dict[str, Any]] = []

    for question in questions:
        if question.get("must_abstain"):
            continue
        noisy_question = inject_typo(question["question"], rng)
        started = time.perf_counter()
        response = ask(noisy_question)
        latency = (time.perf_counter() - started) * 1000
        noisy_items.append({
            "id": question["id"],
            "noisy_question": noisy_question,
            "relevant": question.get("relevant", []),
            "retrieved": response.get("retrieved", []),
            "latency_ms": round(latency, 2),
        })

    noisy_by_id = {item["id"]: item_metrics(item) for item in noisy_items}
    keys = ["recall_at_3", "recall_at_5", "mrr", "ndcg_at_5"]
    deltas: dict[str, float] = {}
    for key in keys:
        pairs = [
            (noisy_by_id[qid][key], baseline_by_id[qid][key])
            for qid in noisy_by_id
            if noisy_by_id[qid][key] is not None and baseline_by_id[qid][key] is not None
        ]
        deltas[key] = round(mean([noisy - base for noisy, base in pairs]) or 0.0, 4)

    return {
        "seed": seed,
        "question_count": len(noisy_items),
        "items": noisy_items,
        "deltas": deltas,
    }


def judge_answers(items: list[dict[str, Any]], ollama_url: str, model: str) -> None:
    for item in items:
        if item.get("must_abstain") or not item.get("answered_from_context"):
            continue
        contexts = [ret for ret in item.get("retrieved", []) if ret.get("text")]
        if not contexts:
            raise RuntimeError(
                f"no retrieved context text available for {item['id']}; cannot run a faithful LLM judge"
            )
        item["judge"] = judge_faithfulness(
            question=item["question"],
            answer=item["answer"],
            retrieved=contexts,
            ollama_url=ollama_url,
            model=model,
        )


def run_one_repetition(
    repetition: int,
    questions: list[dict[str, Any]],
    ask: AskFn,
    embed_url: str,
    embed_model: str,
    judge_url: str,
    judge_model: str,
    labels: dict[str, bool],
    seed: int,
) -> dict[str, Any]:
    module = run_embedding_evaluation(embed_url, embed_model)

    items: list[dict[str, Any]] = []
    for question in questions:
        started = time.perf_counter()
        response = ask(question["question"])
        latency = (time.perf_counter() - started) * 1000
        retrieved = response.get("retrieved", [])
        citations = response.get("citations", [])
        items.append({
            "id": question["id"],
            "type": question.get("type"),
            "question": question["question"],
            "must_abstain": bool(question.get("must_abstain")),
            "relevant": question.get("relevant", []),
            "expect": question.get("expect"),
            "answer": response.get("answer", ""),
            "answered_from_context": bool(response.get("answered_from_context")),
            "retrieved": retrieved,
            "citations": citations,
            "latency_ms": round(latency, 2),
            "citation_validity": compute_citation_validity(citations, retrieved),
            "lexical_groundedness": evaluate_faithfulness(response.get("answer", ""), retrieved),
        })

    judge_answers(items, judge_url, judge_model)

    return {
        "repetition": repetition,
        "seed": seed,
        "module": module,
        "component": summarise_component(items),
        "e2e": summarise_e2e(items, labels),
        "noise_test": run_noise_test(questions, items, ask, seed),
        "items": items,
    }


def flatten_metrics(run: dict[str, Any]) -> dict[str, float]:
    flat: dict[str, float] = {}
    module = run["module"]
    flat["module.mean_paraphrase_similarity"] = float(module["mean_paraphrase_similarity"])
    flat["module.mean_unrelated_similarity"] = float(module["mean_unrelated_similarity"])
    flat["module.semantic_separation_gap"] = float(module["semantic_separation_gap"])
    flat["module.embedding_latency_mean_ms"] = float(module["embedding_latency_per_text_ms"]["mean"])
    flat["module.embedding_latency_p95_ms"] = float(module["embedding_latency_per_text_ms"]["p95"])
    flat["module.determinism_max_abs_difference"] = float(module["determinism"]["max_abs_difference"])

    for key in ("recall_at_3", "recall_at_5", "mrr", "ndcg_at_5"):
        value = run["component"].get(key)
        if value is not None:
            flat[f"component.{key}"] = float(value)
        flat[f"noise.{key}_delta"] = float(run["noise_test"]["deltas"][key])

    e2e = run["e2e"]
    for key in (
        "abstention_correctness",
        "answer_rate_answerable",
        "citation_validity",
        "faithfulness_llm_judge_rate",
        "lexical_groundedness",
    ):
        if e2e.get(key) is not None:
            flat[f"e2e.{key}"] = float(e2e[key])
    flat["e2e.latency_p50_ms"] = float(e2e["latency_ms"]["p50"])
    flat["e2e.latency_p95_ms"] = float(e2e["latency_ms"]["p95"])
    agreement = e2e.get("judge_agreement", {})
    if agreement.get("agreement") is not None:
        flat["judge.agreement"] = float(agreement["agreement"])
    return flat


def build_stochasticity(runs: list[dict[str, Any]]) -> dict[str, Any]:
    flattened = [flatten_metrics(run) for run in runs]
    keys = sorted(set(flattened[0]).intersection(*(set(item) for item in flattened[1:])))
    return {
        "repetitions": len(runs),
        "seed": runs[0]["seed"],
        "differences": {
            key: round(abs(flattened[0][key] - flattened[1][key]), 4) for key in keys
        },
        "explanation": (
            "Typo injection uses a fixed seed and the judge uses temperature=0; remaining variation "
            "comes from live model decoding and service scheduling across the two full repetitions."
        ),
    }


def render_summary(result: dict[str, Any]) -> str:
    flat = [flatten_metrics(run) for run in result["runs"]]
    lines = [
        "# Part B evaluation summary",
        "",
        f"- Generated: `{result['generated_at']}`",
        f"- Golden set: `{result['golden']}`",
        f"- Repetitions: {result['stochasticity']['repetitions']}",
        "",
        "| Level | Metric | Run 1 | Run 2 | Delta |",
        "|---|---|---:|---:|---:|",
    ]
    for key in sorted(flat[0]):
        level = key.split(".", 1)[0]
        difference = result["stochasticity"]["differences"][key]
        lines.append(
            f"| {level} | `{key}` | {flat[0][key]:.4f} | {flat[1][key]:.4f} | {difference:.4f} |"
        )
    lines.extend([
        "",
        f"Judge agreement status: `{result['runs'][0]['e2e']['judge_agreement']['status']}`",
        "",
        result["stochasticity"]["explanation"],
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the three-level Part B evaluation suite.")
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--api-mode", choices=["live", "offline"], default="live")
    parser.add_argument("--golden", type=Path, default=HERE / "golden.jsonl")
    parser.add_argument("--labels", type=Path, default=HERE / "human_faithfulness_labels.json")
    parser.add_argument("--out-dir", type=Path, default=HERE / "results")
    parser.add_argument("--embed-url", default="http://localhost:11434")
    parser.add_argument("--embed-model", default="nomic-embed-text")
    parser.add_argument("--judge-url", default="http://localhost:11434")
    parser.add_argument("--judge-model", default="llama3.2:3b")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--pointer-file",
        type=Path,
        default=HERE / "part_b_results.json",
        help="where to record the latest result path (the k8s Job points this at the results volume)",
    )
    args = parser.parse_args()

    questions = load_golden(args.golden)
    labels = load_labels(args.labels)
    ask = ask_live(args.api) if args.api_mode == "live" else ask_offline()

    started = time.perf_counter()
    runs = [
        run_one_repetition(
            repetition=index + 1,
            questions=questions,
            ask=ask,
            embed_url=args.embed_url,
            embed_model=args.embed_model,
            judge_url=args.judge_url,
            judge_model=args.judge_model,
            labels=labels,
            seed=args.seed,
        )
        for index in range(2)
    ]

    result = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "golden": str(args.golden),
        "labels": str(args.labels),
        "api_mode": args.api_mode,
        "api": args.api if args.api_mode == "live" else "in-process",
        "runtime_seconds": round(time.perf_counter() - started, 1),
        "runs": runs,
        "stochasticity": build_stochasticity(runs),
    }

    args.out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_path = args.out_dir / f"eval_run_{stamp}.json"
    out_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    summary_path = args.out_dir / f"evaluation_summary_{stamp}.md"
    summary_path.write_text(render_summary(result), encoding="utf-8")
    args.pointer_file.write_text(
        json.dumps(
            {"latest_result": str(out_path), "generated_at": result["generated_at"]},
            indent=2,
        ) + "\n",
        encoding="utf-8",
    )

    print(f"wrote {out_path}")
    print(f"wrote {summary_path}")
    print(render_summary(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
