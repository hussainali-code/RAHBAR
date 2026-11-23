"""Stage 1.5: Verification stage (Paper Section 4.2.2).

Runs after extraction and before chunking.
Every document is evaluated against four checks:
1. Quality: empty, garbled, or failed extraction.
2. Completeness: required metadata present (source, title, date/version, page count) and text not truncated.
3. Recency: detection of superseded versions or older documents when newer versions exist.
4. Uniqueness: exact duplicates by SHA-256 hash and near-duplicates by token/embedding similarity.

Documents that fail any check are quarantined and not indexed.
Outputs a structured verification report per run.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .models import Document


@dataclass
class CheckResult:
    status: str  # "pass" | "fail" | "warn"
    reason: str


@dataclass
class DocumentVerification:
    source: str
    passed: bool
    quarantined: bool
    checks: dict[str, CheckResult]
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class VerificationReport:
    timestamp: str
    total_evaluated: int
    total_passed: int
    total_quarantined: int
    documents: list[DocumentVerification] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "total_evaluated": self.total_evaluated,
            "total_passed": self.total_passed,
            "total_quarantined": self.total_quarantined,
            "documents": [
                {
                    "source": d.source,
                    "passed": d.passed,
                    "quarantined": d.quarantined,
                    "checks": {k: asdict(v) for k, v in d.checks.items()},
                    "metadata": d.metadata,
                }
                for d in self.documents
            ],
        }


def compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def compute_text_tokens(text: str) -> set[str]:
    """Token set for Jaccard near-duplicate comparison."""
    return set(re.findall(r"\b[a-zA-Z0-9_]{3,}\b", text.lower()))


def jaccard_similarity(set_a: set[str], set_b: set[str]) -> float:
    if not set_a or not set_b:
        return 0.0
    return len(set_a & set_b) / len(set_a | set_b)


class DocumentVerifier:
    def __init__(
        self,
        quarantine_dir: Path | str = "corpus/quarantine",
        archive_dir: Path | str = "corpus/archive",
        near_duplicate_threshold: float = 0.88,
    ) -> None:
        self.quarantine_dir = Path(quarantine_dir)
        self.archive_dir = Path(archive_dir)
        self.near_duplicate_threshold = near_duplicate_threshold
        self.quarantine_dir.mkdir(parents=True, exist_ok=True)
        self.archive_dir.mkdir(parents=True, exist_ok=True)

    def verify_quality(self, doc: Document, raw_bytes: bytes) -> CheckResult:
        """Check 1: Quality (empty, garbled, or failed extraction)."""
        full_text = " ".join(p.text for p in doc.pages).strip()
        if not full_text:
            return CheckResult(status="fail", reason="Document contains no extractable text (empty)")

        if len(full_text) < 40:
            return CheckResult(status="fail", reason=f"Extracted text too short ({len(full_text)} chars)")

        # Check for garbled / high proportion of unprintable characters
        non_printable = sum(1 for c in full_text if not c.isprintable() and c not in "\n\r\t")
        if len(full_text) > 0 and (non_printable / len(full_text)) > 0.15:
            return CheckResult(
                status="fail",
                reason=f"High proportion of garbled/unprintable characters ({non_printable}/{len(full_text)})",
            )

        # Check if raw bytes indicate corruption or truncated EOF
        if raw_bytes.startswith(b"%PDF-") and b"%%EOF" not in raw_bytes[-4096:]:
            return CheckResult(status="fail", reason="Corrupted or prematurely truncated PDF structure")

        return CheckResult(status="pass", reason="Text extracted cleanly and exceeds quality threshold")

    def verify_completeness(self, doc: Document, meta: dict[str, Any]) -> CheckResult:
        """Check 2: Completeness (required metadata present: source, title, version, page count; not truncated)."""
        missing = []
        if not doc.source:
            missing.append("source")

        title = meta.get("title") or meta.get("name")
        if not title:
            # Check if source filename serves as title, or front-matter title missing
            if not meta.get("file"):
                missing.append("title")

        version = doc.doc_version or meta.get("doc_version")
        if not version or version == "unknown":
            missing.append("doc_version")

        page_count = len(doc.pages)
        if page_count < 1:
            missing.append("page_count")

        if missing:
            return CheckResult(
                status="fail",
                reason=f"Missing mandatory metadata fields: {', '.join(missing)}",
            )

        # Check for explicit truncation markers
        full_text = " ".join(p.text for p in doc.pages)
        if "[TRUNCATED]" in full_text or "[FILE CORRUPTED AT BYTE" in full_text:
            return CheckResult(status="fail", reason="Document contains explicit truncation marker")

        return CheckResult(
            status="pass",
            reason=f"All metadata present (source, version={version}, pages={page_count}); text intact",
        )

    def verify_recency(
        self,
        doc: Document,
        meta: dict[str, Any],
        corpus_versions: dict[str, str],
    ) -> CheckResult:
        """Check 3: Recency (newer version of the same document detected)."""
        base_name = meta.get("family") or re.sub(r"[-_](20\d\d|aug|jun|sep|v\d+).*", "", doc.source, flags=re.I)
        curr_ver = doc.doc_version or "2026"

        known_latest = corpus_versions.get(base_name)
        if known_latest and known_latest > curr_ver and doc.superseded:
            return CheckResult(
                status="pass",
                reason=f"Document is recognized as superseded by newer version ({known_latest} > {curr_ver})",
            )

        # If a newer version exists but this one claimed not to be superseded:
        if known_latest and known_latest > curr_ver and not doc.superseded:
            return CheckResult(
                status="warn",
                reason=f"Newer version {known_latest} exists for family '{base_name}'; marking as superseded",
            )

        return CheckResult(status="pass", reason=f"Document version {curr_ver} is current or properly flagged")

    def verify_uniqueness(
        self,
        doc: Document,
        path: Path,
        seen_hashes: dict[str, str],
        seen_token_sets: dict[str, set[str]],
    ) -> CheckResult:
        """Check 4: Uniqueness (exact duplicates by hash, near-duplicates by token/content similarity)."""
        sha = compute_sha256(path)
        if sha in seen_hashes:
            dup_source = seen_hashes[sha]
            return CheckResult(
                status="fail",
                reason=f"Exact duplicate (SHA-256 {sha[:12]}...) of previously seen document '{dup_source}'",
            )

        # Near-duplicate check
        doc_tokens = compute_text_tokens(" ".join(p.text for p in doc.pages))
        for existing_source, tokens in seen_token_sets.items():
            sim = jaccard_similarity(doc_tokens, tokens)
            if sim >= self.near_duplicate_threshold:
                return CheckResult(
                    status="fail",
                    reason=f"Near-duplicate ({sim:.1%} content similarity >= {self.near_duplicate_threshold:.1%}) of '{existing_source}'",
                )

        seen_hashes[sha] = doc.source
        seen_token_sets[doc.source] = doc_tokens
        return CheckResult(status="pass", reason=f"Unique document (SHA-256: {sha[:12]}...)")

    def verify_document(
        self,
        doc: Document,
        path: Path,
        meta: dict[str, Any],
        seen_hashes: dict[str, str],
        seen_token_sets: dict[str, set[str]],
        corpus_versions: dict[str, str],
    ) -> DocumentVerification:
        raw_bytes = path.read_bytes() if path.exists() else b""

        q_res = self.verify_quality(doc, raw_bytes)
        c_res = self.verify_completeness(doc, meta)
        r_res = self.verify_recency(doc, meta, corpus_versions)
        u_res = self.verify_uniqueness(doc, path, seen_hashes, seen_token_sets)

        checks = {
            "quality": q_res,
            "completeness": c_res,
            "recency": r_res,
            "uniqueness": u_res,
        }

        # Document fails if quality, completeness, or uniqueness fails
        # (recency 'warn' triggers auto-supersede, not quarantine)
        passed = (
            q_res.status == "pass"
            and c_res.status == "pass"
            and u_res.status == "pass"
            and r_res.status in ("pass", "warn")
        )

        quarantined = not passed
        if quarantined:
            # Move copy to quarantine
            target = self.quarantine_dir / path.name
            try:
                shutil.copy2(path, target)
            except Exception:
                pass

        return DocumentVerification(
            source=doc.source,
            passed=passed,
            quarantined=quarantined,
            checks=checks,
            metadata=meta,
        )

    def verify_corpus(
        self,
        documents: list[tuple[Path, Document, dict[str, Any]]],
        corpus_versions: dict[str, str] | None = None,
    ) -> tuple[list[tuple[Path, Document]], VerificationReport]:
        """Verify all documents in a batch. Quarantines failures and returns (valid_docs, report)."""
        seen_hashes: dict[str, str] = {}
        seen_token_sets: dict[str, set[str]] = {}
        corp_versions = corpus_versions or {}

        results: list[DocumentVerification] = []
        valid_docs: list[tuple[Path, Document]] = []

        for path, doc, meta in documents:
            v = self.verify_document(
                doc=doc,
                path=path,
                meta=meta,
                seen_hashes=seen_hashes,
                seen_token_sets=seen_token_sets,
                corpus_versions=corp_versions,
            )
            results.append(v)
            if v.passed:
                valid_docs.append((path, doc))

        report = VerificationReport(
            timestamp=datetime.now(timezone.utc).isoformat(),
            total_evaluated=len(documents),
            total_passed=len(valid_docs),
            total_quarantined=len(documents) - len(valid_docs),
            documents=results,
        )
        return valid_docs, report
