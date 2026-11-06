"""Deterministic fixture retriever for local development and CI.

This does not search a real corpus. It returns a matching passage for the small
fixture golden set and abstains on topics outside that set.
"""

from __future__ import annotations

from ..schemas import Passage

_PASSAGES = {
    "attendance": Passage(
        chunk_id="fixture-attendance",
        text=(
            "A student must attend at least 80 percent of the lectures of each "
            "course to be allowed to sit the final examination."
        ),
        source="academic-rules-2026.md",
        section="1. Attendance",
        page=1,
        score=0.91,
    ),
    "warning": Passage(
        chunk_id="fixture-warning",
        text=(
            "A student whose cumulative grade point average (CGPA) falls below "
            "2.00 at the end of a regular semester is placed on academic warning."
        ),
        source="academic-rules-2026.md",
        section="2. Academic warning",
        page=1,
        score=0.91,
    ),
    "repeat": Passage(
        chunk_id="fixture-repeat",
        text=(
            "A student may repeat any course to improve the CGPA. Only the grade "
            "of the most recent attempt counts, even when it is lower than an earlier attempt."
        ),
        source="academic-rules-2026.md",
        section="3. Repeating a course",
        page=2,
        score=0.91,
    ),
    "tuition": Passage(
        chunk_id="fixture-tuition",
        text="BS programmes cost PKR 10,000 per credit hour.",
        source="fees-2026.md",
        section="1. Tuition",
        page=1,
        score=0.91,
    ),
}


class StubRetriever:
    name = "stub"

    @staticmethod
    def _copies(*keys: str, limit: int) -> list[Passage]:
        return [_PASSAGES[key].model_copy() for key in keys[:limit]]

    def retrieve(self, question: str, k: int) -> list[Passage]:
        q = question.casefold()
        if any(term in q for term in ("hostel", "transport")):
            return []
        if any(term in q for term in ("attendance", "sit the final", "optional")):
            return self._copies("attendance", "warning", "repeat", limit=k)
        if any(term in q for term in ("warning", "cgpa")):
            return self._copies("warning", "attendance", "repeat", limit=k)
        if any(term in q for term in ("repeat", "grade capped")):
            return self._copies("repeat", "warning", "attendance", limit=k)
        if any(term in q for term in ("fee", "credit hour", "tuition")):
            return self._copies("tuition", limit=k)
        return self._copies("attendance", "warning", "repeat", limit=k)
