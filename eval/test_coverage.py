"""Logic-only tests for eval/coverage.py (no Ollama calls, produce no results)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

# Load eval/coverage.py by path: the name "coverage" clashes with the coverage.py
# package that pytest-cov installs.
_PATH = Path(__file__).resolve().parent / "coverage.py"
_SPEC = importlib.util.spec_from_file_location("rahbar_eval_coverage", _PATH)
assert _SPEC and _SPEC.loader
cov = importlib.util.module_from_spec(_SPEC)
sys.modules["rahbar_eval_coverage"] = cov
_SPEC.loader.exec_module(cov)


def test_nearest_picks_highest_cosine() -> None:
    idx, score = cov.nearest([1.0, 0.0], [[0.0, 1.0], [1.0, 0.1], [-1.0, 0.0]])
    assert idx == 1
    assert score == pytest.approx(1 / (1.01**0.5))


def test_coverage_share_threshold_is_inclusive() -> None:
    assert cov.coverage_share([0.5, 0.7, 0.9], 0.7) == pytest.approx(2 / 3)
    assert cov.coverage_share([], 0.5) == 0.0


def test_build_report_groups_uncovered_by_topic() -> None:
    live = [
        {"id": "a", "query": "q a", "domain": "in_domain", "topic": "fees"},
        {"id": "b", "query": "q b", "domain": "out_of_domain", "topic": "hostel"},
        {"id": "c", "query": "q c", "domain": "out_of_domain", "topic": "hostel"},
    ]
    golden = [{"id": "g1", "question": "gq", "_file": "golden.jsonl"}]
    report = cov.build_report(
        live, golden, [[1.0, 0.0], [0.0, 1.0], [0.6, 0.8]], [[1.0, 0.0]], sim_threshold=0.7
    )
    assert report["covered_count"] == 1
    assert report["coverage"] == pytest.approx(1 / 3, abs=1e-4)
    assert list(report["uncovered_by_topic"]) == ["hostel"]
    assert [u["id"] for u in report["uncovered_by_topic"]["hostel"]] == ["b", "c"]
    assert report["by_domain_label"]["in_domain"]["covered"] == 1


def test_load_golden_rejects_duplicate_ids(tmp_path: Path) -> None:
    a = tmp_path / "a.jsonl"
    b = tmp_path / "b.jsonl"
    a.write_text(json.dumps({"id": "q1", "question": "x"}) + "\n", encoding="utf-8")
    b.write_text(json.dumps({"id": "q1", "question": "y"}) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate"):
        cov.load_golden([a, b])


def test_unreachable_ollama_exits_2(tmp_path: Path) -> None:
    rc = cov.main(["--ollama-url", "http://127.0.0.1:9", "--out-dir", str(tmp_path), "--tag", "t"])
    assert rc == cov.EXIT_ERROR
    assert not list(tmp_path.iterdir())


def test_real_project_files_are_well_formed() -> None:
    live = cov.load_jsonl(cov.EVAL_DIR / "live_queries.jsonl")
    assert len(live) == 40
    assert len({r["id"] for r in live}) == 40
    out = [r for r in live if r["domain"] == "out_of_domain"]
    assert len(out) >= 12
    assert {"hostel", "transport", "exam_schedule"} <= {r["topic"] for r in out}
    cov.load_golden([cov.EVAL_DIR / "golden.jsonl"])
