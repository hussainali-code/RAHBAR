#!/usr/bin/env bash
# Copy a local batch of documents onto the data-lake PVC: /datalake/batches/<name>/
#   scripts/k8s/load_batch.sh corpus/batch_b batch_b
# Only top-level documents and _index.json are copied (not old quarantine/ or archive/
# folders, and not old verification reports), so the Job verifies the batch from scratch.
set -euo pipefail
. "$(dirname "$0")/common.sh"
SRC="${1:?local batch directory}"
NAME="${2:-$(basename "$SRC")}"
POD="$(shell_pod)"
run kubectl exec -n "$NS" "$POD" -- mkdir -p "/datalake/batches/$NAME"
for f in "$SRC"/*; do
  [ -f "$f" ] || continue
  case "$(basename "$f")" in
    verification_report*.json|.index_state*) continue ;;
  esac
  run kubectl cp "$f" "$NS/$POD:/datalake/batches/$NAME/$(basename "$f")"
done
run kubectl exec -n "$NS" "$POD" -- ls -la "/datalake/batches/$NAME"
