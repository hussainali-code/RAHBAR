#!/usr/bin/env bash
# Part F3: (re)deploy the candidate Deployment `api-candidate` as the real C1 candidate or
# as the deliberately bad negative control.
#   scripts/k8s/candidate.sh good   # TOP_K=3, collection rahbar_candidate (Part C1)
#   scripts/k8s/candidate.sh bad    # same + RELEVANCE_FLOOR=0.95 (abstains on almost everything)
set -euo pipefail
. "$(dirname "$0")/common.sh"
MODE="${1:-good}"
run kubectl apply -f "$ROOT/k8s/release/api-candidate.yaml"
if [ "$MODE" = "bad" ]; then
  run kubectl patch deployment api-candidate -n "$NS" --patch-file "$ROOT/k8s/release/api-candidate-bad.yaml"
else
  # `kubectl apply` does not remove env vars added by a patch, so clear the bad one explicitly.
  run kubectl annotate deployment/api-candidate -n "$NS" --overwrite \
    kubernetes.io/change-cause="candidate C1: TOP_K=3 collection=rahbar_candidate embed=nomic-embed-text"
  run kubectl set env deployment/api-candidate -n "$NS" RELEVANCE_FLOOR- RELEASE_TRACK=candidate
fi
run kubectl rollout status deployment/api-candidate -n "$NS" --timeout=300s
run kubectl get deployment api-candidate -n "$NS" -o jsonpath='{range .spec.template.spec.containers[0].env[*]}{.name}={.value}{"\n"}{end}'
