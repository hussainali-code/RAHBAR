#!/usr/bin/env bash
# Part F2/F3: run the Part B suite as the `eval` Job against one API and apply the C2 gate.
#   scripts/k8s/eval.sh candidate      # C1 candidate (api-candidate, TOP_K=3)
#   scripts/k8s/eval.sh live           # live API (baseline TOP_K=5)
#   scripts/k8s/eval.sh candidate-bad  # deliberately bad candidate (negative control)
# Exit code = Job outcome: 0 when the gate passed, 1 when the Job failed (gate FAIL).
set -euo pipefail
. "$(dirname "$0")/common.sh"
TARGET="${1:-candidate}"
case "$TARGET" in
  candidate)     NAME=candidate-topk3; URL=http://api-candidate:8000; LABELS=/app/eval/human_faithfulness_labels_c1_topk3.json ;;
  candidate-bad) NAME=candidate-bad;   URL=http://api-candidate:8000; LABELS=/app/eval/human_faithfulness_labels_c1_topk3.json ;;
  live)          NAME=live-baseline;   URL=http://api:8000;           LABELS=/app/eval/human_faithfulness_labels.json ;;
  *) echo "unknown target $TARGET"; exit 2 ;;
esac
BASELINE="${GATE_BASELINE:-/app/eval/results/eval_run_20261123_184859_judge_audit.json}"
LOG="$EVIDENCE/eval_job_${NAME}_$(stamp).log"

run kubectl create configmap rahbar-eval-target -n "$NS" \
  --from-literal=EVAL_NAME="$NAME" --from-literal=EVAL_API_URL="$URL" \
  --from-literal=EVAL_LABELS="$LABELS" --from-literal=GATE_BASELINE="$BASELINE" \
  --from-literal=JUDGE_MODEL=llama3.2:3b --from-literal=EVAL_SEED=42 \
  --dry-run=client -o yaml | kubectl apply -f -
run kubectl delete job eval -n "$NS" --ignore-not-found
run kubectl apply -f "$ROOT/k8s/eval-job.yaml"
# Remember exactly which candidate revision this Job tested; release.sh checks it.
if [ "$URL" = "http://api-candidate:8000" ]; then
  GEN=$(kubectl get deployment api-candidate -n "$NS" -o jsonpath='{.metadata.generation}')
  kubectl annotate job eval -n "$NS" rahbar/target="$NAME" rahbar/candidate-generation="$GEN" --overwrite
fi
kubectl wait --for=condition=ready pod -l job-name=eval -n "$NS" --timeout=300s >/dev/null 2>&1 || true
kubectl logs -f job/eval -n "$NS" | tee -a "$LOG" || true
# Wait for the Job to settle into Complete or Failed.
for _ in $(seq 1 60); do
  S=$(kubectl get job eval -n "$NS" -o jsonpath='{.status.succeeded}{"/"}{.status.failed}')
  [ "$S" != "/" ] && break; sleep 2
done
run kubectl get job eval -n "$NS"
echo "log saved to $LOG"
[ "$(kubectl get job eval -n "$NS" -o jsonpath='{.status.succeeded}')" = "1" ]
