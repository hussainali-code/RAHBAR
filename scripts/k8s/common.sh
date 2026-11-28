# Shared helpers for the Part F scripts. Source it: . scripts/k8s/common.sh
NS="${NS:-rahbar}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")/../.." && pwd)"
EVIDENCE="${EVIDENCE:-$ROOT/eval/results/k8s}"
mkdir -p "$EVIDENCE"

stamp() { date -u +%Y%m%d_%H%M%S; }

# Print the command, run it, and append both to an evidence log ($LOG) when set.
run() {
  # The echoed command goes to stderr so `run ... | kubectl apply -f -` stays valid YAML.
  echo "\$ $*" >&2
  if [ -n "${LOG:-}" ]; then
    { echo "\$ $*"; } >> "$LOG"
    "$@" 2>&1 | tee -a "$LOG"
    return "${PIPESTATUS[0]}"
  fi
  "$@"
}

shell_pod() {
  kubectl get pod -n "$NS" -l app=datalake-shell -o jsonpath='{.items[0].metadata.name}'
}
