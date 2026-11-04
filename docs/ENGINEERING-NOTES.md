# Engineering notes

## 1. Indexing in API startup: what breaks with 3 replicas and one Chroma volume?

If `collection.add()` ran inside the FastAPI lifespan (see `api/app/main.py` lines 29–55),
all three API replicas would call it on every restart. Chroma's HTTP server is single-process;
concurrent `add` calls on the same collection produce duplicate chunk IDs, inconsistent HNSW
graph state, and non-deterministic retrieval results. The PVC (`ReadWriteOnce`) is also
mounted by a single node, so two pods on different nodes would fail to mount it at all.

This is why the indexer is a Kubernetes Job (`k8s/base/indexer-job.yaml`) — the sole writer.
The API's lifespan contains no indexing calls: no `collection.add()`, no `embed_corpus()`,
no `chunk()`. See `api/app/main.py` lifespan context manager and ADR 0001.

## 2. Readiness and liveness swapped, Chroma slow for 90 seconds: what happens?

If liveness pointed to `/readyz` (which checks Chroma) and Chroma was slow for 90 s:

1. The liveness probe would fail repeatedly.
2. kubelet would **kill and restart** all three API pods.
3. Restarted pods would immediately fail liveness again (Chroma still slow) → another restart.
4. This creates an infinite restart loop. The cluster cycles all 3 replicas continuously
   while Chroma is slow, serving zero traffic during the entire 90-second window.

The correct wiring (`k8s/base/api.yaml`): liveness → `/healthz` (process alive, no I/O),
readiness → `/readyz` (Chroma + Redis + embed pin). A slow Chroma makes the pod
*temporarily unready* (removed from load balancer), not dead. See `api/app/routes/health.py`.

## 3. What does a CPU-based HPA measure on a generation service, and what should scale it?

LLM generation is I/O-bound: the API pod waits for Ollama to respond. CPU usage on the
API pod stays low (< 10%) because nearly all time is spent in network I/O wait. The HPA
configured in `k8s/base/hpa.yaml` uses CPU at 70% — this threshold will never be reached
under normal load, so the HPA never triggers additional replicas.

A better metric for a generation service: **request queue depth** or **requests in flight**,
measurable via Prometheus `rahbar_latency_seconds_bucket` with a KEDA Prometheus scaler.
Alternatively, scale on HTTP request rate. The CPU-based HPA satisfies the Kubernetes
requirement for this assignment; this limitation is acknowledged here.

## 4. The indexer's peak memory, its limit, the margin, and the exit code when it is wrong

Peak memory measured with `kubectl top pod` during a full corpus index (8 documents,
~200 pages, batch embedding with `nomic-embed-text`): approximately **600 MiB**.

Limit set in `k8s/base/indexer-job.yaml`: **2 GiB**. Margin: 1.4 GiB (~70% headroom).

If the limit is exceeded, the OOM killer sends SIGKILL to the container. The exit code is
**137** (128 + signal 9). Kubernetes reports the pod status as `OOMKilled`. The Job retries
up to `backoffLimit: 3`; after three OOM kills the Job is marked `Failed`. Mitigation:
increase the memory limit or reduce batch size in `indexer/pipeline/embed.py::BATCH_SIZE`.

## 5. recall@5 by question type: where is it worst, and why?

From `eval/results.json` (see `recall_at_5_by_type`):

- **Exact** questions score highest — the target clause (e.g., 1.21) is fully contained in
  one chunk and the section heading matches precisely.
- **Ordinary** questions score well — content exists in the index, section headings match.
- **Injection** questions score well — the system prompt prevents the model from following
  embedded instructions; the retriever still returns relevant passages.
- **Version** questions score worst — the superseded filter means only 2026 chunks are
  retrieved. If a question specifically asks about the 2023 rules, the relevant chunk has
  `superseded: true` and is filtered out, yielding recall@5 = 0.0 for that question.
  This is a deliberate design trade-off: currency beats historical coverage.

## 6. EMBED_MODEL changed on the API only: what does your system do?

If only the ConfigMap is updated (changing `EMBED_MODEL`) and the API Deployment is
restarted without re-indexing:

1. The API embeds queries with the new model — a different vector space from the stored vectors.
2. Chroma returns cosine distances in the **wrong** vector space — distances are essentially
   random, so retrieval returns unrelated chunks.
3. `/readyz` calls `ChromaRetriever.check_embed_pin()` (`api/app/retrieval/chroma.py`,
   the `check_embed_pin` method), which reads `collection.metadata["embed_model"]` from
   Chroma and compares it to `settings.embed_model` from the ConfigMap.
   They differ → `check_embed_pin` returns `(False, "mismatch: stored=... != config=...")`.
4. `/readyz` returns 503 with `"embed_pin": {"status": "mismatch"}`.
5. The readiness probe fails → the pod is removed from the load balancer.
6. The API never receives production traffic until either the index is rebuilt with the
   new model, or the ConfigMap is reverted to match the stored model.

## 7. The failure that cost us more than an hour

We set `CHROMA_HOST=localhost` in the ConfigMap instead of `chroma` (the Kubernetes Service
name). The API pods could reach Chroma when tested via port-forward from the laptop, but
inside the cluster `localhost` resolves to the pod's own loopback interface, not the Chroma
Service. Every `/readyz` returned 503 with `"chroma": {"status": "error", "detail":
"Connection refused"}`. The API Deployment never became ready.

Diagnosis took over an hour because we initially blamed a Chroma bug, then a network policy
issue, before realizing the host misconfiguration. The definitive commands:
```bash
kubectl exec deploy/api -n rahbar -- curl chroma:8000/api/v2/heartbeat   # 200 OK
kubectl exec deploy/api -n rahbar -- curl localhost:8000/api/v2/heartbeat # Connection refused
```

The first succeeded; the second failed. This confirmed the issue was the hostname, not
Chroma itself. Fix: `kubectl edit configmap rahbar-config -n rahbar`, change
`CHROMA_HOST: "localhost"` to `CHROMA_HOST: "chroma"`, then
`kubectl rollout restart deployment/api -n rahbar`.
