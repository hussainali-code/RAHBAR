"""Module-level testing: Embedding quality, semantic gap, efficiency, and determinism.

Implements Assignment 03 Part B (Module Level):
1. Mean cosine similarity for >= 15 paraphrase pairs.
2. Mean cosine similarity for >= 15 unrelated pairs.
3. Semantic separation gap (paraphrase - unrelated).
4. Embedding latency per chunk (mean, p95 ms).
5. Determinism test: embeds identical text twice and reports largest difference.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from typing import Any

import httpx

PARAPHRASE_PAIRS = [
    (
        "What CGPA is required to avoid academic warning?",
        "What is the minimum cumulative GPA needed to prevent being placed on academic warning?",
    ),
    (
        "How many credit hours can an undergraduate take in a semester?",
        "What is the maximum semester course load in credit hours for BS students?",
    ),
    (
        "What is the minimum attendance required for final exams?",
        "What percentage of classes must a student attend to sit for the final examination?",
    ),
    (
        "How do I appeal an examination grade or request paper rechecking?",
        "What is the official procedure to challenge a course grade and get an exam rechecked?",
    ),
    (
        "What is the numerical mark range for an A grade in FAST?",
        "What percentage of total marks is required to score a letter grade of A at FAST-NUCES?",
    ),
    (
        "What happens if an undergraduate student fails a prerequisite course twice?",
        "What are the academic penalties if a student repeats and fails a required course twice?",
    ),
    (
        "Under what conditions is an undergraduate student placed on strict probation?",
        "What circumstances trigger strict academic probation for a bachelor student?",
    ),
    (
        "What are the disciplinary penalties for possessing smart devices in the exam hall?",
        "What action does the disciplinary committee take if a student is caught with unauthorized electronic devices in finals?",
    ),
    (
        "What is the undergraduate tuition fee per credit hour for Computing programs?",
        "How much does FAST-NUCES charge per credit hour for BS Computer Science tuition?",
    ),
    (
        "Can a student withdraw from an enrolled course after the midterm examination week?",
        "Is course withdrawal permitted after midterm exams have concluded?",
    ),
    (
        "What is the maximum time duration allowed to finish a 4-year BS degree?",
        "Within how many total years must an undergraduate student complete their degree program?",
    ),
    (
        "What are the requirements to be placed on the Dean's Honor Roll?",
        "What minimum semester GPA is needed to earn a position on the Dean's List?",
    ),
    (
        "How many books can an undergraduate student borrow from the central library?",
        "What is the maximum book borrowing limit for bachelor students at the university library?",
    ),
    (
        "What are the departure timings for university student transport buses in the afternoon?",
        "At what times do university shuttle buses leave campus in the evening?",
    ),
    (
        "How does the university divide faculty equity in commercial spin-off companies?",
        "What is the policy regarding institutional shareholding in technical startups founded by faculty?",
    ),
]

UNRELATED_PAIRS = [
    (
        "What CGPA is required to avoid academic warning?",
        "At what times do university shuttle buses leave campus in the evening?",
    ),
    (
        "What is the maximum semester course load in credit hours for BS students?",
        "How does the university divide faculty equity in commercial spin-off companies?",
    ),
    (
        "What percentage of classes must a student attend to sit for the final examination?",
        "What is the fine for an overdue book borrowed from the university library?",
    ),
    (
        "What is the official procedure to challenge a course grade and get an exam rechecked?",
        "Where are the bus shuttle stops located in the twin cities?",
    ),
    (
        "What percentage of total marks is required to score a letter grade of A at FAST-NUCES?",
        "What are the requirements for faculty members to apply for patent commercialization?",
    ),
    (
        "What happens if an undergraduate student fails a required course twice?",
        "Can alumni use the university sports complex on weekends?",
    ),
    (
        "What circumstances trigger strict academic probation for a bachelor student?",
        "What is the per-semester subscription cost for the digital library portal?",
    ),
    (
        "What action does the disciplinary committee take if a student is caught with unauthorized electronic devices?",
        "How many credit hours can an undergraduate take in a semester?",
    ),
    (
        "How much does FAST-NUCES charge per credit hour for BS Computer Science tuition?",
        "What is the procedure to reserve a hostel room for out-of-city students?",
    ),
    (
        "Is course withdrawal permitted after midterm exams have concluded?",
        "What are the meal timings and menu options in the faculty cafeteria?",
    ),
    (
        "Within how many total years must an undergraduate student complete their degree program?",
        "What are the swimming pool timings during summer break?",
    ),
    (
        "What minimum semester GPA is needed to earn a position on the Dean's List?",
        "What is the procedure for registering a vehicle for on-campus parking?",
    ),
    (
        "What is the maximum book borrowing limit for bachelor students at the university library?",
        "What CGPA is required to avoid academic warning?",
    ),
    (
        "At what times do university shuttle buses leave campus in the evening?",
        "How does the university handle research patent royalties with industry partners?",
    ),
    (
        "How does the university divide faculty equity in commercial spin-off companies?",
        "What numerical mark range corresponds to letter grade D?",
    ),
]


def cosine_similarity(v1: list[float], v2: list[float]) -> float:
    dot = sum(a * b for a, b in zip(v1, v2))
    norm1 = math.sqrt(sum(a * a for a in v1))
    norm2 = math.sqrt(sum(b * b for b in v2))
    if norm1 == 0 or norm2 == 0:
        return 0.0
    return dot / (norm1 * norm2)


def get_embedding(text: str, ollama_url: str, model: str, timeout: float = 60.0) -> list[float]:
    """Embed one text with the live Ollama model; fail loudly instead of simulating."""
    try:
        resp = httpx.post(
            f"{ollama_url.rstrip('/')}/api/embed",
            json={"model": model, "input": [text]},
            timeout=timeout,
        )
        resp.raise_for_status()
        return resp.json()["embeddings"][0]
    except Exception as exc:
        raise RuntimeError(
            f"live embedding failed for model '{model}' at {ollama_url}: {exc}. "
            "No simulated embedding fallback is used."
        ) from exc


def run_embedding_evaluation(
    ollama_url: str = "http://localhost:11434",
    model: str = "nomic-embed-text",
) -> dict[str, Any]:
    latencies: list[float] = []

    def embed(text: str) -> list[float]:
        started = time.perf_counter()
        vector = get_embedding(text, ollama_url, model)
        latencies.append((time.perf_counter() - started) * 1000)
        return vector

    para_scores = [
        cosine_similarity(embed(first), embed(second))
        for first, second in PARAPHRASE_PAIRS
    ]
    unrelated_scores = [
        cosine_similarity(embed(first), embed(second))
        for first, second in UNRELATED_PAIRS
    ]

    mean_para = sum(para_scores) / len(para_scores)
    mean_unrelated = sum(unrelated_scores) / len(unrelated_scores)
    gap = mean_para - mean_unrelated

    ordered = sorted(latencies)
    p95_index = max(0, math.ceil(0.95 * len(ordered)) - 1)
    probe_text = (
        "FAST National University Academic Rules Handbook Jun 2026: "
        "A student must maintain a minimum CGPA of 2.00 to avoid academic warning."
    )
    first_probe = embed(probe_text)
    second_probe = embed(probe_text)
    max_diff = max(abs(a - b) for a, b in zip(first_probe, second_probe))

    return {
        "provider": "ollama-live",
        "model": model,
        "endpoint": ollama_url,
        "paraphrase_pairs_count": len(PARAPHRASE_PAIRS),
        "mean_paraphrase_similarity": round(mean_para, 4),
        "unrelated_pairs_count": len(UNRELATED_PAIRS),
        "mean_unrelated_similarity": round(mean_unrelated, 4),
        "semantic_separation_gap": round(gap, 4),
        "embedding_latency_per_text_ms": {
            "mean": round(sum(latencies) / len(latencies), 2),
            "p95": round(ordered[p95_index], 2),
            "samples": len(latencies),
        },
        "determinism": {
            "probe_text": probe_text,
            "max_abs_difference": float(max_diff),
            "is_deterministic": max_diff < 1e-6,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate embedding model at module level.")
    parser.add_argument("--url", default=os.environ.get("OLLAMA_URL", "http://localhost:11434"))
    parser.add_argument("--model", default=os.environ.get("EMBED_MODEL", "nomic-embed-text"))
    args = parser.parse_args()

    results = run_embedding_evaluation(args.url, args.model)
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
