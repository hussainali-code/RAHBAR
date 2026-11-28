"""Scoring helpers for the three-level RAGOps evaluation suite.

Component level: recall@3, recall@5, MRR and nDCG@5.
End-to-end level: citation validity, lexical groundedness, abstention and latency.
Faithfulness verdicts come from the live LLM judge in eval/judge.py, not from a
threshold on the lexical overlap score.
"""

from __future__ import annotations

import math
import random
import re
from typing import Any


def _norm(value: Any) -> str:
    return str(value or "").strip().lower()


def matches_relevant(rel: dict[str, Any], ret: dict[str, Any]) -> bool:
    if _norm(rel.get("source")) != _norm(ret.get("source")):
        return False

    rel_section = _norm(rel.get("section"))
    ret_section = _norm(ret.get("section"))
    if rel_section and ret_section and not (
        ret_section.startswith(rel_section)
        or rel_section.startswith(ret_section)
        or rel_section in ret_section
        or ret_section in rel_section
    ):
        return False

    rel_page = rel.get("page")
    ret_page = ret.get("page")
    if rel_page is not None and ret_page is not None and int(rel_page) != int(ret_page):
        return False

    return True


def mean(values: list[float | None]) -> float | None:
    present = [value for value in values if value is not None]
    return sum(present) / len(present) if present else None


def compute_recall_at_k(relevant: list[dict[str, Any]], retrieved: list[dict[str, Any]], k: int) -> float | None:
    if not relevant:
        return None
    hits = sum(
        any(matches_relevant(rel, ret) for ret in retrieved[:k])
        for rel in relevant
    )
    return hits / len(relevant)


def compute_mrr(relevant: list[dict[str, Any]], retrieved: list[dict[str, Any]]) -> float | None:
    if not relevant:
        return None
    for rank, ret in enumerate(retrieved, start=1):
        if any(matches_relevant(rel, ret) for rel in relevant):
            return 1.0 / rank
    return 0.0


def compute_ndcg_at_k(relevant: list[dict[str, Any]], retrieved: list[dict[str, Any]], k: int = 5) -> float | None:
    if not relevant:
        return None
    gains = [
        1.0 if any(matches_relevant(rel, ret) for rel in relevant) else 0.0
        for ret in retrieved[:k]
    ]
    dcg = sum(gain / math.log2(rank + 2) for rank, gain in enumerate(gains))
    ideal = sum(1.0 / math.log2(rank + 2) for rank in range(min(len(relevant), k)))
    return dcg / ideal if ideal else None


def compute_citation_validity(
    citations: list[dict[str, Any]],
    retrieved: list[dict[str, Any]],
) -> float | None:
    if not citations:
        return None
    valid = 0
    for citation in citations:
        for ret in retrieved:
            if _norm(citation.get("source")) != _norm(ret.get("source")):
                continue
            if _norm(citation.get("section")) != _norm(ret.get("section")):
                continue
            c_page = citation.get("page")
            r_page = ret.get("page")
            if c_page is not None and r_page is not None and int(c_page) != int(r_page):
                continue
            valid += 1
            break
    return valid / len(citations)


def evaluate_faithfulness(answer: str, retrieved: list[dict[str, Any]]) -> float:
    """Lexical grounding diagnostic; it is not used as the faithfulness verdict."""
    answer_tokens = {token for token in re.findall(r"\w+", answer.lower()) if len(token) > 3}
    context_tokens = {
        token
        for ret in retrieved
        for token in re.findall(r"\w+", str(ret.get("text", "")).lower())
        if len(token) > 3
    }
    if not answer_tokens:
        return 0.0
    return len(answer_tokens & context_tokens) / len(answer_tokens)


def inject_typo(text: str, rng: random.Random) -> str:
    """Deterministic keyboard-style typo for noise resilience testing."""
    words = text.split()
    candidates = [index for index, word in enumerate(words) if len(word) > 5 and word.isalpha()]
    if not candidates:
        return text + " x"
    index = rng.choice(candidates)
    word = words[index]
    cut = len(word) // 2
    words[index] = word[:cut] + word[cut + 1:]
    return " ".join(words)


def percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, math.ceil(fraction * len(ordered)) - 1)
    return ordered[index]
