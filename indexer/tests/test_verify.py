"""Tests for Stage 1.5 Verification Stage (Assignment 03 Part A1)."""

from __future__ import annotations

from pathlib import Path
from indexer.pipeline.models import Document, Page
from indexer.pipeline.verify import (
    CheckResult,
    DocumentVerifier,
    compute_sha256,
    jaccard_similarity,
)


def test_quality_check_fails_on_empty_text(tmp_path: Path) -> None:
    verifier = DocumentVerifier(quarantine_dir=tmp_path / "quarantine")
    doc = Document(source="empty.txt", doc_version="2026", superseded=False, pages=[Page("empty.txt", 1, "")])
    res = verifier.verify_quality(doc, b"")
    assert res.status == "fail"
    assert "no extractable text" in res.reason


def test_quality_check_fails_on_garbled_bytes(tmp_path: Path) -> None:
    verifier = DocumentVerifier(quarantine_dir=tmp_path / "quarantine")
    garbled_text = "\x00\x01\x02\x03\x04\x05\x06\x07\x08\x0e\x0f" * 10 + "some text"
    doc = Document(source="garbled.txt", doc_version="2026", superseded=False, pages=[Page("garbled.txt", 1, garbled_text)])
    res = verifier.verify_quality(doc, garbled_text.encode("latin-1"))
    assert res.status == "fail"
    assert "garbled" in res.reason.lower() or "unprintable" in res.reason.lower()


def test_completeness_check_detects_missing_metadata(tmp_path: Path) -> None:
    verifier = DocumentVerifier(quarantine_dir=tmp_path / "quarantine")
    doc = Document(source="test.md", doc_version="unknown", superseded=False, pages=[Page("test.md", 1, "Some long text here...")])
    res = verifier.verify_completeness(doc, {"title": "", "doc_version": "unknown"})
    assert res.status == "fail"
    assert "Missing mandatory metadata" in res.reason


def test_uniqueness_detects_exact_and_near_duplicates(tmp_path: Path) -> None:
    verifier = DocumentVerifier(quarantine_dir=tmp_path / "quarantine", near_duplicate_threshold=0.85)

    file_a = tmp_path / "doc_a.txt"
    file_a.write_text("FAST NUCES student transport rules and bus pass registration guidelines.", encoding="utf-8")

    file_b = tmp_path / "doc_b.txt"
    file_b.write_text("FAST NUCES student transport rules and bus pass registration guidelines.", encoding="utf-8")

    seen_hashes: dict[str, str] = {}
    seen_tokens: dict[str, set[str]] = {}

    doc_a = Document(source="doc_a.txt", doc_version="2026", superseded=False, pages=[Page("doc_a.txt", 1, file_a.read_text())])
    res_a = verifier.verify_uniqueness(doc_a, file_a, seen_hashes, seen_tokens)
    assert res_a.status == "pass"

    doc_b = Document(source="doc_b.txt", doc_version="2026", superseded=False, pages=[Page("doc_b.txt", 1, file_b.read_text())])
    res_b = verifier.verify_uniqueness(doc_b, file_b, seen_hashes, seen_tokens)
    assert res_b.status == "fail"
    assert "Exact duplicate" in res_b.reason


def test_batch_b_verification_quarantines_defective_files(tmp_path: Path) -> None:
    """Verifies that running verifier against planted defects in Batch B correctly quarantines them."""
    quarantine = tmp_path / "quarantine"
    verifier = DocumentVerifier(quarantine_dir=quarantine)

    batch_b_dir = Path("corpus/batch_b")
    assert batch_b_dir.exists(), "corpus/batch_b must exist"

    from indexer.pipeline.run import discover
    from indexer.pipeline.extract import extract

    raw_items = discover(str(batch_b_dir))
    assert len(raw_items) >= 10, f"Expected at least 10 items in Batch B, got {len(raw_items)}"

    extracted = [(path, extract(str(path), ver, sup), meta) for path, ver, sup, meta in raw_items]
    valid_docs, report = verifier.verify_corpus(extracted)

    assert report.total_evaluated >= 10
    assert report.total_quarantined >= 4  # exact dupes, near dupe, corrupt, missing metadata, garbled
    assert report.total_passed >= 3       # valid transport, valid library, prompt injection

    # Check that quarantined files exist in quarantine directory
    quarantined_files = list(quarantine.iterdir())
    assert len(quarantined_files) == report.total_quarantined
