#!/usr/bin/env bash
# Ask one question through `kubectl port-forward` and print the trace that answer produced
# (read back from `kubectl logs`, Part F4).
#   scripts/k8s/ask.sh "What CGPA puts a student on academic warning?" [api|api-candidate]
set -euo pipefail
. "$(dirname "$0")/common.sh"
Q="${1:?question}"
SVC="${2:-api}"
PORT="${PORT:-9000}"
LOG="$EVIDENCE/ask_${SVC}_$(stamp).log"
kubectl port-forward -n "$NS" "service/$SVC" "$PORT:8000" >/dev/null 2>&1 &
PF=$!
trap 'kill $PF 2>/dev/null || true' EXIT
for _ in $(seq 1 20); do curl -s "http://127.0.0.1:$PORT/healthz" >/dev/null 2>&1 && break; sleep 0.5; done
BODY=$(Q="$Q" python3 -c 'import json,os; print(json.dumps({"question": os.environ["Q"]}))')
RESP=$(curl -s -X POST "http://127.0.0.1:$PORT/api/ask" -H 'Content-Type: application/json' -d "$BODY")
RID=$(printf '%s' "$RESP" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("request_id",""))')
{ echo "\$ curl -X POST http://127.0.0.1:$PORT/api/ask -d '$BODY'"
  printf '%s\n' "$RESP" | python3 -c 'import json,sys
r=json.load(sys.stdin)
print(json.dumps({k:r.get(k) for k in ("request_id","answer","answered_from_context","citations")}, indent=2))'
  printf '%s\n' "$RESP" >> "$LOG"; } | tee -a "$LOG"
sleep 1
echo "\$ kubectl logs deployment/$SVC -n $NS | grep '\"trace_id\": \"$RID\"'" | tee -a "$LOG"
kubectl logs "deployment/$SVC" -n "$NS" --tail=500 | grep "\"trace_id\": \"$RID\"" | tail -1 \
  | python3 -c 'import json,sys
r=json.loads(sys.stdin.read())
keep=["trace_id","timestamp","user_query","collection","collection_index_version","embedding_model","embedding_version","release_track","pod","parameters","guardrail_actions","latency_ms","cache_hit"]
print(json.dumps({k:r.get(k) for k in keep}, indent=2))
print("retrieved:", [(x["chunk_id"], x["document_id"], x["document_version"], round(x["score"],3)) for x in r["retrieved"]])' \
  | tee -a "$LOG"
echo "log saved to $LOG"
