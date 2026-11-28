#!/usr/bin/env bash
# Part F5: sample `kubectl top` while the pipeline works (run it during an ingestion or
# eval Job) and report the peak CPU/memory per container.
#   scripts/k8s/measure.sh 40 15    # 40 samples, every 15 s
set -euo pipefail
. "$(dirname "$0")/common.sh"
N="${1:-40}"; EVERY="${2:-15}"
OUT="$EVIDENCE/f5_kubectl_top_$(stamp).txt"
for i in $(seq 1 "$N"); do
  echo "# sample $i $(date -u +%FT%TZ)" >> "$OUT"
  kubectl top pods -n "$NS" --containers --no-headers >> "$OUT" 2>&1 || true
  sleep "$EVERY"
done
echo "# peak per pod/container (cpu millicores, memory MiB)" | tee -a "$OUT"
grep -v '^#' "$OUT" | awk '{
  key=$1"/"$2; cpu=$3; mem=$4; sub(/m$/,"",cpu); sub(/Mi$/,"",mem);
  if (cpu+0>c[key]) c[key]=cpu+0; if (mem+0>m[key]) m[key]=mem+0 }
  END { for (k in c) printf "%-60s cpu_peak=%sm mem_peak=%sMi\n", k, c[k], m[k] }' | sort | tee -a "$OUT"
run kubectl top nodes | tee -a "$OUT"
echo "saved $OUT"
