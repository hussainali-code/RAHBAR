#!/usr/bin/env bash
# Part F3 / C3: promote the candidate to the live Deployment ONLY if its eval Job passed the gate.
#   scripts/k8s/release.sh
# Refuses (exit 1) when the last eval Job did not test the current api-candidate revision
# or did not succeed (= gate FAIL). Otherwise copies the candidate's release settings into
# Deployment `api` and watches the rolling update (maxUnavailable: 0) with rollout status.
set -euo pipefail
. "$(dirname "$0")/common.sh"
LOG="$EVIDENCE/release_$(stamp).log"

target=$(kubectl get job eval -n "$NS" -o jsonpath='{.metadata.annotations.rahbar/target}' 2>/dev/null || true)
tested=$(kubectl get job eval -n "$NS" -o jsonpath='{.metadata.annotations.rahbar/candidate-generation}' 2>/dev/null || true)
current=$(kubectl get deployment api-candidate -n "$NS" -o jsonpath='{.metadata.generation}')
succeeded=$(kubectl get job eval -n "$NS" -o jsonpath='{.status.succeeded}' 2>/dev/null || true)

run kubectl get job eval -n "$NS" -o wide || true
echo "eval target=$target tested-generation=$tested current-generation=$current succeeded=${succeeded:-0}" | tee -a "$LOG"
if [ "$target" != "candidate-topk3" ] || [ "$tested" != "$current" ] || [ "$succeeded" != "1" ]; then
  echo "RELEASE BLOCKED: no passing C2 gate for the current candidate. Live Deployment unchanged." | tee -a "$LOG"
  run kubectl rollout history deployment/api -n "$NS"
  exit 1
fi

val() { kubectl get deployment api-candidate -n "$NS" -o jsonpath="{.spec.template.spec.containers[0].env[?(@.name==\"$1\")].value}"; }
TOP_K=$(val TOP_K); COLL=$(val CHROMA_COLLECTION); EMB=$(val EMBED_MODEL)
echo "gate PASS -> releasing TOP_K=$TOP_K collection=$COLL embed=$EMB to live" | tee -a "$LOG"
# Change the pod template first, then annotate: the change-cause is copied to the NEW
# ReplicaSet (annotating first would relabel the current revision instead).
run kubectl set env deployment/api -n "$NS" TOP_K="$TOP_K" CHROMA_COLLECTION="$COLL" EMBED_MODEL="$EMB"
run kubectl annotate deployment/api -n "$NS" --overwrite \
  kubernetes.io/change-cause="release C1 candidate: TOP_K=$TOP_K collection=$COLL embed=$EMB (gate PASS)"
run kubectl rollout status deployment/api -n "$NS" --timeout=300s
run kubectl rollout history deployment/api -n "$NS"
echo "log saved to $LOG"
