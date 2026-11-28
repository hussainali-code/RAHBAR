#!/usr/bin/env bash
# Part F2: re-apply the C2 gate (current ConfigMap thresholds) to the latest eval result.
# Used for: gate FAIL -> edit ConfigMap rahbar-release-gate -> gate PASS, no image rebuild.
set -euo pipefail
. "$(dirname "$0")/common.sh"
LOG="$EVIDENCE/gate_job_$(stamp).log"
run kubectl get configmap rahbar-release-gate -n "$NS" -o jsonpath='{.metadata.resourceVersion}{"\n"}'
run kubectl delete job eval-gate -n "$NS" --ignore-not-found
run kubectl apply -f "$ROOT/k8s/jobs/gate-job.yaml"
kubectl wait --for=condition=ready pod -l job-name=eval-gate -n "$NS" --timeout=120s >/dev/null 2>&1 || true
kubectl logs -f job/eval-gate -n "$NS" | tee -a "$LOG" || true
sleep 3
run kubectl get job eval-gate -n "$NS"
echo "log saved to $LOG"
