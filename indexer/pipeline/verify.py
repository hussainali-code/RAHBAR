"""Stage 1.5: Verification stage (Paper Section 4.2.2).

Runs after extraction and before chunking. Every document is evaluated against
four checks: quality, completeness, recency and uniqueness. Uniqueness uses
SHA-256 for exact duplicates and embedding cosine similarity for semantic
near-duplicates. Failures are copied to quarantine and excluded from indexing.
"""

from __future__ import annotations

import hashlib
import math
import re
import shutil
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from .models import Document


EmbedBatch = Callable[[list[str]], list[list[float]]]

_MONTHS = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"


def version_key(version: str) -> tuple[tuple[int, ...], str]:
    numbers = tuple(int(part) for part in re.findall(r"\d+", version or ""))
    return (numbers, (version or "").lower())


def document_family(source: str, meta: dict[str, Any] | None = None) -> str:
    meta = meta or {}
    explicit = meta.get("family") or meta.get("doc_family")
    if explicit:
        return str(explicit).strip().lower()
    stem = Path(source).stem.lower()
    # Strip version-like tokens only from the END of the name ("-jun-2026", "-2019-20").
    # Stripping from the first number onwards turned "batch_b_08_valid_transport" into
    # "batch_b", so every Batch B file looked like a version of every other one.
    while True:
        shorter = re.sub(rf"[-_](?:v?\d+|{_MONTHS})$", "", stem)
        if shorter == stem or not shorter:
            break
        stem = shorter
    return stem or Path(source).stem.lower()


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if not left or not right:
        return 0.0
    dot = sum(a * b for a, b in zip(left, right))
    norm_left = math.sqrt(sum(a * a for a in left))
    norm_right = math.sqrt(sum(b * b for b in right))
    if norm_left == 0 or norm_right == 0:
        return 0.0
    return dot / (norm_left * norm_right)


@dataclass
class CheckResult:
    status: str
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
    reference_documents: int = 0
    embed_model: str = "unknown"
    near_duplicate_threshold: float = 0.90

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "total_evaluated": self.total_evaluated,
            "total_passed": self.total_passed,
            "total_quarantined": self.total_quarantined,
            "reference_documents": self.reference_documents,
            "embed_model": self.embed_model,
            "near_duplicate_threshold": self.near_duplicate_threshold,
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


class DocumentVerifier:
    def __init__(
        self,
        quarantine_dir: Path | str = "corpus/quarantine",
        archive_dir: Path | str = "corpus/archive",
        near_duplicate_threshold: float = 0.90,
        embed_fn: EmbedBatch | None = None,
        embed_model: str = "unknown",
    ) -> None:
        self.quarantine_dir = Path(quarantine_dir)
        self.archive_dir = Path(archive_dir)
        self.near_duplicate_threshold = near_duplicate_threshold
        self.embed_fn = embed_fn
        self.embed_model = embed_model
        self.quarantine_dir.mkdir(parents=True, exist_ok=True)
        self.archive_dir.mkdir(parents=True, exist_ok=True)

    def verify_quality(self, doc: Document, raw_bytes: bytes) -> CheckResult:
        full_text = " ".join(p.text for p in doc.pages).strip()
        if not full_text:
            return CheckResult(status="fail", reason="Document contains no extractable text (empty)")

        if len(full_text) < 40:
            return CheckResult(status="fail", reason=f"Extracted text too short ({len(full_text)} chars)")

        non_printable = sum(1 for c in full_text if not c.isprintable() and c not in "\n\r\t")
        if (non_printable / len(full_text)) > 0.15:
            return CheckResult(
                status="fail",
                reason=f"High proportion of garbled/unprintable characters ({non_printable}/{len(full_text)})",
            )

        if raw_bytes.startswith(b"%PDF-") and b"%%EOF" not in raw_bytes[-4096:]:
            return CheckResult(status="fail", reason="Corrupted or prematurely truncated PDF structure")

        return CheckResult(status="pass", reason="Text extracted cleanly and exceeds quality threshold")

    def verify_completeness(self, doc: Document, meta: dict[str, Any]) -> CheckResult:
        missing = []
        if not doc.source:
            missing.append("source")

        title = meta.get("title") or meta.get("name")
        if not title and not meta.get("file"):
            missing.append("title")

        version = doc.doc_version or meta.get("doc_version")
        if not version or version == "unknown":
            missing.append("doc_version")

        if len(doc.pages) < 1:
            missing.append("page_count")

        if missing:
            return CheckResult(
                status="fail",
                reason=f"Missing mandatory metadata fields: {', '.join(missing)}",
            )

        full_text = " ".join(p.text for p in doc.pages)
        if "[TRUNCATED]" in full_text or "[FILE CORRUPTED AT BYTE" in full_text:
            return CheckResult(status="fail", reason="Document contains explicit truncation marker")

        return CheckResult(
            status="pass",
            reason=f"All metadata present (source, version={version}, pages={len(doc.pages)}); text intact",
        )

    def verify_recency(
        self,
        doc: Document,
        meta: dict[str, Any],
        corpus_versions: dict[str, str],
    ) -> CheckResult:
        if not doc.doc_version or doc.doc_version == "unknown":
            return CheckResult(status="warn", reason="Version unknown; recency could not be evaluated")

        family = document_family(doc.source, meta)
        known_latest = corpus_versions.get(family)
        if not known_latest or version_key(known_latest) <= version_key(doc.doc_version):
            if doc.superseded:
                return CheckResult(
                    status="warn",
                    reason=f"Marked superseded but no newer version found for family '{family}'",
                )
            return CheckResult(status="pass", reason=f"Document version {doc.doc_version} is current")

        if doc.superseded:
            return CheckResult(
                status="pass",
                reason=f"Document is recognized as superseded by newer version ({known_latest} > {doc.doc_version})",
            )

        return CheckResult(
            status="warn",
            reason=f"Newer version {known_latest} exists for family '{family}'; archiving and marking superseded",
        )

    def verify_uniqueness(
        self,
        doc: Document,
        path: Path,
        seen_hashes: dict[str, str],
        seen_embeddings: dict[str, list[float]],
        embedding: list[float],
    ) -> CheckResult:
        sha = compute_sha256(path)
        if sha in seen_hashes:
            return CheckResult(
                status="fail",
                reason=f"Exact duplicate (SHA-256 {sha[:12]}...) of previously seen document '{seen_hashes[sha]}'",
            )

        if not embedding:
            return CheckResult(status="fail", reason="Near-duplicate check unavailable: no embedding was supplied")

        if not " ".join(p.text for p in doc.pages).strip():
            # Empty texts embed identically; a "near-duplicate" verdict would be meaningless.
            seen_hashes[sha] = doc.source
            return CheckResult(
                status="warn",
                reason="Near-duplicate check skipped: no extractable text (see quality check)",
            )

        for existing_source, other in seen_embeddings.items():
            similarity = cosine_similarity(embedding, other)
            if similarity >= self.near_duplicate_threshold:
                return CheckResult(
                    status="fail",
                    reason=(
                        f"Near-duplicate (embedding cosine {similarity:.4f} >= "
                        f"{self.near_duplicate_threshold:.2f}) of '{existing_source}'"
                    ),
                )

        seen_hashes[sha] = doc.source
        seen_embeddings[doc.source] = embedding
        return CheckResult(status="pass", reason=f"Unique document (SHA-256: {sha[:12]}...)")

    def verify_document(
        self,
        doc: Document,
        path: Path,
        meta: dict[str, Any],
        seen_hashes: dict[str, str],
        seen_embeddings: dict[str, list[float]],
        corpus_versions: dict[str, str],
        embedding: list[float],
    ) -> DocumentVerification:
        raw_bytes = path.read_bytes() if path.exists() else b""
        q_res = self.verify_quality(doc, raw_bytes)
        c_res = self.verify_completeness(doc, meta)
        r_res = self.verify_recency(doc, meta, corpus_versions)
        u_res = self.verify_uniqueness(doc, path, seen_hashes, seen_embeddings, embedding)

        checks = {
            "quality": q_res,
            "completeness": c_res,
            "recency": r_res,
            "uniqueness": u_res,
        }
        passed = (
            q_res.status == "pass"
            and c_res.status == "pass"
            and u_res.status == "pass"
            and r_res.status in ("pass", "warn")
        )
        quarantined = not passed
        if quarantined:
            shutil.copy2(path, self.quarantine_dir / path.name)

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
        reference_documents: list[tuple[Path, Document, dict[str, Any]]] | None = None,
    ) -> tuple[list[tuple[Path, Document]], VerificationReport]:
        targets = list(documents)
        references = list(reference_documents or [])
        if self.embed_fn is None:
            raise ValueError("an embedding function is required for embedding-based uniqueness checks")

        all_docs = references + targets
        texts = [" ".join(p.text for p in doc.pages) for _, doc, _ in all_docs]
        vectors = self.embed_fn(texts)
        if len(vectors) != len(texts):
            raise ValueError(f"embedder returned {len(vectors)} vectors for {len(texts)} documents")

        seen_hashes: dict[str, str] = {}
        seen_embeddings: dict[str, list[float]] = {}
        for (ref_path, ref_doc, _), vector in zip(references, vectors[: len(references)]):
            if ref_path.exists():
                seen_hashes[compute_sha256(ref_path)] = ref_path.name
            # A reference with no extractable text (e.g. a scanned PDF) has a meaningless
            # embedding; comparing against it produced false "near-duplicate" verdicts.
            if " ".join(p.text for p in ref_doc.pages).strip():
                seen_embeddings[ref_path.name] = vector

        target_vectors = vectors[len(references) :]
        results: list[DocumentVerification] = []
        valid_docs: list[tuple[Path, Document]] = []
        for (path, doc, meta), vector in zip(targets, target_vectors):
            verification = self.verify_document(
                doc=doc,
                path=path,
                meta=meta,
                seen_hashes=seen_hashes,
                seen_embeddings=seen_embeddings,
                corpus_versions=corpus_versions or {},
                embedding=vector,
            )
            results.append(verification)
            if verification.passed:
                valid_docs.append((path, doc))

        report = VerificationReport(
            timestamp=datetime.now(timezone.utc).isoformat(),
            total_evaluated=len(targets),
            total_passed=len(valid_docs),
            total_quarantined=len(targets) - len(valid_docs),
            documents=results,
            reference_documents=len(references),
            embed_model=self.embed_model,
            near_duplicate_threshold=self.near_duplicate_threshold,
        )
        return valid_docs, report
