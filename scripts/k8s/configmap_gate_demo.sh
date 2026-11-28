#!/usr/bin/env bash
# Part F2: the gate outcome changes when a threshold in ConfigMap rahbar-release-gate changes,
# with the same rahbar-eval image (no rebuild) and the same saved result file.
#   scripts/k8s/configmap_gate_demo.sh [new_p95_limit_ms]   (default 15000)
# Runs the gate Job with the current p95 threshold, edits the ConfigMap, runs it again,
# then restores the original threshold. Prints only the lines that matter.
set -euo pipefail
. "$(dirname "$0")/common.sh"
NEW="${1:-15000}"
LOG="$EVIDENCE/configmap_gate_demo_$(stamp).log"

threshold() {
  kubectl get configmap rahbar-release-gate -n "$NS" -o jsonpath='{.data.release_gate\.json}' \
    | python3 -c 'import json,sys; g=[x for x in json.load(sys.stdin)["gates"] if x["id"]=="e2e_latency_p95_ms"][0]; print("ConfigMap rahbar-release-gate: e2e_latency_p95_ms", g["op"], g["absolute"])'
}
set_threshold() {
  kubectl get configmap rahbar-release-gate -n "$NS" -o json | python3 -c '
import json, sys
cm = json.load(sys.stdin); new = float(sys.argv[1])
gate = json.loads(cm["data"]["release_gate.json"])
for g in gate["gates"]:
    if g["id"] == "e2e_latency_p95_ms":
        g["absolute"] = new
cm["data"]["release_gate.json"] = json.dumps(gate, indent=2)
for k in ("resourceVersion", "uid", "creationTimestamp", "managedFields"):
    cm["metadata"].pop(k, None)
print(json.dumps(cm))' "$1" | kubectl apply -f - >/dev/null
}
gate_once() {
  kubectl delete job eval-gate -n "$NS" --ignore-not-found >/dev/null
  kubectl apply -f "$ROOT/k8s/jobs/gate-job.yaml" >/dev/null
  kubectl wait --for=jsonpath='{.status.ready}'=0 job/eval-gate -n "$NS" --timeout=5s >/dev/null 2>&1 || true
  for _ in $(seq 1 90); do
    S=$(kubectl get job eval-gate -n "$NS" -o jsonpath='{.status.succeeded}{.status.failed}')
    [ -n "$S" ] && break; sleep 2
  done
  kubectl logs job/eval-gate -n "$NS" | grep -E "^candidate:|^\[(PASS|FAIL)\] e2e_latency|^OVERALL|^GATE EXIT"
  kubectl get job eval-gate -n "$NS" --no-headers | awk '{print "Job eval-gate status: " $2}'
  echo "image: $(kubectl get pod -n "$NS" -l job-name=eval-gate -o jsonpath='{.items[0].status.containerStatuses[0].imageID}')"
}

ORIG=$(kubectl get configmap rahbar-release-gate -n "$NS" -o jsonpath='{.data.release_gate\.json}' \
  | python3 -c 'import json,sys; print([x for x in json.load(sys.stdin)["gates"] if x["id"]=="e2e_latency_p95_ms"][0]["absolute"])')
{
  echo "=== 1) gate with the current thresholds ==="
  threshold; gate_once
  echo
  echo "=== 2) edit ConfigMap only: e2e_latency_p95_ms $ORIG -> $NEW (no image rebuild) ==="
  set_threshold "$NEW"; threshold; gate_once
  echo
  echo "=== 3) restore the original threshold ==="
  set_threshold "$ORIG"; threshold
} 2>&1 | tee "$LOG"
echo "log saved to $LOG"
