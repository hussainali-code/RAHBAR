#!/usr/bin/env bash
# Run the ingestion Job (A1 verification + A2 incremental update) on a batch already on the PVC.
#   scripts/k8s/ingest_batch.sh batch_b
set -euo pipefail
. "$(dirname "$0")/common.sh"
NAME="${1:?batch name under /datalake/batches}"
LOG="$EVIDENCE/ingest_${NAME}_$(stamp).log"
JOB=$(sed "s/value: batch_b$/value: $NAME/" "$ROOT/k8s/jobs/ingest-batch-job.yaml" \
      | kubectl create -f - -o name)
echo "created $JOB"
run kubectl wait --for=condition=complete "$JOB" -n "$NS" --timeout=1800s || true
run kubectl logs "$JOB" -n "$NS"
run kubectl get "$JOB" -n "$NS"
echo "log saved to $LOG"
