# ADR 0001 — Indexer as a Kubernetes Job, not API startup

**Date:** 2026-11-05  
**Status:** Accepted

## Context

A naive design would run document extraction, embedding, and Chroma ingestion inside the
FastAPI startup handler. With three API replicas sharing one Chroma PVC, three writers would
race to build the index on every restart, causing data corruption, duplicate chunk IDs, and
non-deterministic retrieval results. ReadWriteOnce PVCs can only be mounted by one node at a
time, so pods on different nodes would also fail to mount.

## Decision

The indexer is a **Kubernetes Job** (and a CronJob for periodic re-indexing). The API is
read-only: it queries Chroma but never writes to it. The API's `/readyz` probe returns 503
while the index is being built or re-indexed, so load balancers hold traffic until the new
index is ready.

See: `api/app/main.py` lifespan — no `collection.add()`, no indexing calls.
See: `k8s/base/indexer-job.yaml` — `restartPolicy: OnFailure`, `backoffLimit: 3`.
See: `k8s/base/reindex-cronjob.yaml` — weekly schedule, `concurrencyPolicy: Forbid`.

## Consequences

- **Good:** No race condition; one writer, many readers.
- **Good:** The indexer can run with higher CPU/memory limits independently of the API.
- **Good:** Re-index is a deliberate, auditable operation.
- **Bad:** Brief outage window between delete-and-recreate of the Chroma collection.
  Mitigated by `/readyz` returning 503 during the gap — traffic is held at the load balancer.

