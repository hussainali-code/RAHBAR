#!/usr/bin/env bash
# Copy the cluster's result files and traces from the PVCs into the repository so they can
# be committed (eval/results/k8s/, traces/k8s/), and snapshot the namespace.
set -euo pipefail
. "$(dirname "$0")/common.sh"
POD="$(shell_pod)"
mkdir -p "$EVIDENCE/artifacts" "$ROOT/traces/k8s"
kubectl cp "$NS/$POD:/artifacts/results" "$EVIDENCE/artifacts"
kubectl cp "$NS/$POD:/artifacts/traces" "$ROOT/traces/k8s"
kubectl exec -n "$NS" "$POD" -- sh -c 'echo "## data lake"; find /datalake -maxdepth 3 | sort' > "$EVIDENCE/datalake_tree_$(stamp).txt"
kubectl get all,pvc,configmap,cronjob,job -n "$NS" > "$EVIDENCE/get_all_$(stamp).txt"
echo "copied to $EVIDENCE/artifacts and $ROOT/traces/k8s"
