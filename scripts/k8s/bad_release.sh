#!/usr/bin/env bash
# Part F3: a bad release and its reversal with `kubectl rollout undo`.
# The bad release points the live API at a collection that does not exist and a different
# embedding model (a broken embedding pin). /readyz fails, so with maxUnavailable: 0 the old
# pod keeps serving while `rollout status` reports the stalled rollout; we then undo it.
set -euo pipefail
. "$(dirname "$0")/common.sh"
LOG="$EVIDENCE/bad_release_undo_$(stamp).log"

run kubectl rollout history deployment/api -n "$NS"
# Change the pod template first, then annotate: the change-cause is copied to the NEW
# ReplicaSet (annotating first would relabel the current revision instead).
run kubectl set env deployment/api -n "$NS" CHROMA_COLLECTION=rahbar_missing EMBED_MODEL=all-minilm
run kubectl annotate deployment/api -n "$NS" --overwrite \
  kubernetes.io/change-cause="BAD release: collection=rahbar_missing embed=all-minilm"
run kubectl rollout status deployment/api -n "$NS" --timeout=90s || echo "rollout did NOT complete (expected for the bad release)" | tee -a "$LOG"
run kubectl get pods -n "$NS" -l app=api -o wide
NEWPOD=$(kubectl get pods -n "$NS" -l app=api --sort-by=.metadata.creationTimestamp -o jsonpath='{.items[-1:].metadata.name}')
run kubectl describe pod "$NEWPOD" -n "$NS" | grep -A3 -E "Readiness probe failed|Conditions" || true

run kubectl rollout undo deployment/api -n "$NS"
run kubectl rollout status deployment/api -n "$NS" --timeout=300s
run kubectl rollout history deployment/api -n "$NS"
run kubectl get deployment api -n "$NS" -o jsonpath='{range .spec.template.spec.containers[0].env[*]}{.name}={.value}{"\n"}{end}'
echo "log saved to $LOG"
echo "next: scripts/k8s/ask.sh \"<question>\"  -> fresh trace with the restored collection and embedding version"
