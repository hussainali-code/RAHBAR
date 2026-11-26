"""Tests for Stage 1.5 verification, including embedding-based uniqueness."""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

from indexer.pipeline.extract import extract
from indexer.pipeline.models import Document, Page
from indexer.pipeline.run import discover
from indexer.pipeline.verify import (
    DocumentVerifier,
    cosine_similarity,
    document_family,
    version_key,
)

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _embed(texts: list[str]) -> list[list[float]]:
    vectors = []
    for text in texts:
        low = text.lower()
        if "grading" in low:
            vectors.append([1.0, 0.0, 0.0, 0.0])
        elif "transport" in low or "bus" in low:
            vectors.append([0.0, 1.0, 0.0, 0.0])
        elif "library" in low:
            vectors.append([0.0, 0.0, 1.0, 0.0])
        elif "fee" in low:
            vectors.append([0.0, 0.0, 0.0, 1.0])
        elif "2027" in low:
            vectors.append([1.0, -1.0, 1.0, -1.0])
        elif "override" in low or "probation" in low:
            vectors.append([1.0, -1.0, -1.0, 1.0])
        else:
            digest = hashlib.sha256(low.encode("utf-8")).digest()
            vectors.append([(digest[i] % 7) / 7 for i in range(4)])
    return vectors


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
    verifier = DocumentVerifier(quarantine_dir=tmp_path / "quarantine", near_duplicate_threshold=0.90)

    file_a = tmp_path / "doc_a.txt"
    file_a.write_text("FAST NUCES student transport rules and bus pass registration guidelines.", encoding="utf-8")
    file_b = tmp_path / "doc_b.txt"
    file_b.write_text("FAST NUCES transport bus pass guidelines for registered students.", encoding="utf-8")

    seen_hashes: dict[str, str] = {}
    seen_embeddings: dict[str, list[float]] = {}
    doc_a = Document(source="doc_a.txt", doc_version="2026", superseded=False, pages=[Page("doc_a.txt", 1, file_a.read_text())])
    res_a = verifier.verify_uniqueness(doc_a, file_a, seen_hashes, seen_embeddings, [1.0, 0.0])
    assert res_a.status == "pass"

    doc_b = Document(source="doc_b.txt", doc_version="2026", superseded=False, pages=[Page("doc_b.txt", 1, file_b.read_text())])
    res_b = verifier.verify_uniqueness(doc_b, file_b, seen_hashes, seen_embeddings, [0.99, 0.01])
    assert res_b.status == "fail"
    assert "Near-duplicate" in res_b.reason and "embedding cosine" in res_b.reason

    file_c = tmp_path / "doc_c.txt"
    file_c.write_bytes(file_a.read_bytes())
    doc_c = Document(source="doc_c.txt", doc_version="2026", superseded=False, pages=doc_b.pages)
    res_c = verifier.verify_uniqueness(doc_c, file_c, seen_hashes, seen_embeddings, [0.0, 1.0])
    assert res_c.status == "fail"
    assert "Exact duplicate" in res_c.reason


def test_family_and_version_ordering() -> None:
    assert document_family("academic-rules-handbook-jun-2026.pdf") == "academic-rules-handbook"
    assert document_family("batch_b_06_academic_rules_2027.md", {"family": "academic-rules-handbook"}) == "academic-rules-handbook"
    # Batch B ordinals must not collapse unrelated documents into one family.
    assert document_family("batch_b_08_valid_transport.md") == "batch_b_08_valid_transport"
    assert document_family("batch_b_09_valid_library_rules.md") != document_family(
        "batch_b_08_valid_transport.md"
    )
    assert document_family("annual-report-2019-20.pdf") == "annual-report"
    assert document_family("annual-report-2023-24.pdf") == "annual-report"
    assert document_family("undergraduate-academic-rules-aug-2023.pdf") == "undergraduate-academic-rules"
    assert version_key("2026-9") < version_key("2026-10")
    assert version_key("2026-06") < version_key("2027-01")


def test_recency_detects_newer_version_with_shared_family(tmp_path: Path) -> None:
    verifier = DocumentVerifier(quarantine_dir=tmp_path / "quarantine")
    doc = Document(
        source="academic-rules-handbook-jun-2026.pdf",
        doc_version="2026-06",
        superseded=False,
        pages=[Page("x", 1, "long enough text")],
    )
    res = verifier.verify_recency(doc, {}, {"academic-rules-handbook": "2027-01"})
    assert res.status == "warn"
    assert "2027-01" in res.reason


def test_batch_b_cross_batch_verification_quarantines_defective_files(tmp_path: Path) -> None:
    quarantine = tmp_path / "quarantine"
    verifier = DocumentVerifier(
        quarantine_dir=quarantine,
        embed_fn=_embed,
        embed_model="test-embedder",
        near_duplicate_threshold=0.90,
    )

    batch_b_dir = ROOT / "corpus" / "batch_b"
    raw_items = discover(str(batch_b_dir))
    raw_items.sort(key=lambda item: (0 if str(item[3].get("defect", "")) == "none" else 1, item[0].name))
    assert len(raw_items) >= 10

    extracted = [(path, extract(str(path), ver, sup), meta) for path, ver, sup, meta in raw_items]
    # corpus/raw/ is git-ignored (fetched by corpus/fetch.py), so a clean CI checkout has no
    # main-corpus files. Use tracked stand-ins: batch_b_01 is a byte-for-byte copy of
    # corpus/raw/fee-structure-page.html (see corpus/batch_b/_index.json), so a copy of it under
    # the original name gives the exact-duplicate reference; the grading reference is a small
    # fixture for the near-duplicate check.
    fee_reference = tmp_path / "references" / "fee-structure-page.html"
    fee_reference.parent.mkdir()
    shutil.copyfile(batch_b_dir / "batch_b_01_fee_structure_exact_dup.html", fee_reference)
    reference_paths = [FIXTURES / "grading-page.html", fee_reference]
    references = [(path, extract(str(path), "2026", False), {}) for path in reference_paths]

    valid_docs, report = verifier.verify_corpus(extracted, {}, references)

    assert report.total_evaluated >= 10
    assert report.total_quarantined >= 6
    assert report.total_passed >= 4
    assert report.reference_documents == 2
    assert report.embed_model == "test-embedder"
    assert {path.name for path, _ in valid_docs} >= {
        "batch_b_06_academic_rules_2027.md",
        "batch_b_07_prompt_injection.md",
        "batch_b_08_valid_transport.md",
        "batch_b_09_valid_library_rules.md",
    }
    quarantine_sources = {result.source for result in report.documents if result.quarantined}
    assert "batch_b_01_fee_structure_exact_dup.html" in quarantine_sources
    assert "batch_b_03_grading_near_dup.html" in quarantine_sources
    assert "batch_b_04_corrupted_truncated.pdf" in quarantine_sources
    assert "batch_b_05_missing_metadata.md" in quarantine_sources
    assert "batch_b_10_garbled_encoding.txt" in quarantine_sources
    assert len(list(quarantine.iterdir())) == report.total_quarantined


def test_cosine_similarity_is_normalized() -> None:
    assert cosine_similarity([1.0, 0.0], [0.99, 0.01]) > 0.99
    assert cosine_similarity([1.0, 0.0], [0.0, 1.0]) == 0.0


def test_empty_document_is_not_reported_as_near_duplicate(tmp_path: Path) -> None:
    empty_a = tmp_path / "a.pdf"
    empty_b = tmp_path / "b.pdf"
    empty_a.write_bytes(b"%PDF-1.4 truncated a")
    empty_b.write_bytes(b"%PDF-1.4 truncated b")
    verifier = DocumentVerifier(
        quarantine_dir=tmp_path / "q", archive_dir=tmp_path / "arch",
        embed_fn=lambda texts: [[1.0, 0.0] for _ in texts],
    )
    docs = [
        (p, Document(source=p.name, doc_version="2026", superseded=False, pages=[Page(source=p.name, page=1, text="")]),
         {"title": p.stem, "doc_version": "2026"})
        for p in (empty_a, empty_b)
    ]
    valid, report = verifier.verify_corpus(docs, {}, [])
    assert valid == []
    second = report.documents[1].checks
    assert second["quality"].status == "fail"
    assert second["uniqueness"].status == "warn"
    assert "skipped" in second["uniqueness"].reason
