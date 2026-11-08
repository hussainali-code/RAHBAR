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

At idle, the live API pods used about 3% of their CPU request. During the local Ollama
generation attempt, HPA CPU reached 99% and scaled the API from 3 to 8 replicas. This shows
CPU scaling does trigger under this CPU-only inference setup; it also shows why 4 host CPUs
make real-model evaluation slow.

A better metric for a generation service: **request queue depth** or **requests in flight**,
measurable via Prometheus `rahbar_latency_seconds_bucket` with a KEDA Prometheus scaler.
Alternatively, scale on HTTP request rate. The CPU-based HPA satisfies the Kubernetes
requirement for this assignment; this limitation is acknowledged here.

## 4. The indexer's peak memory, its limit, the margin, and the exit code when it is wrong

The highest `kubectl top pod` sample captured during the corrected full-corpus run was
**982 MiB**. The run indexed 9 documents into 777 chunks. This was sampled, not continuously
profiled, so it is an observed high-water mark rather than a guaranteed maximum.

Limit set in `k8s/base/indexer-job.yaml`: **2 GiB**. At the observed sample, roughly 1 GiB of
headroom remained.

If the limit is exceeded, the OOM killer sends SIGKILL to the container. The exit code is
**137** (128 + signal 9). Kubernetes reports the pod status as `OOMKilled`. The Job retries
up to `backoffLimit: 3`; after three OOM kills the Job is marked `Failed`. Mitigation:
increase the memory limit or reduce batch size in `indexer/pipeline/embed.py::BATCH_SIZE`.

## 5. recall@5 by question type: where is it worst, and why?

The genuine 15-question run against the existing 777-chunk Chroma index measured
recall@5 of **0.462** overall (13 answerable questions; the two must-abstain questions are
excluded from retrieval recall). By type: ordinary **0.500**, version **0.500**, exact
**0.000**, injection **1.000**. Recall@3 was **0.308** overall: ordinary **0.250**,
version **0.500**, exact **0.000**, injection **1.000**. The per-question results and actual
retrieved passages are in `eval/results.json`.

The exact-term category is the worst. Embedding similarity often retrieves nearby rules but
misses the precise clause or fee passage; for example, q11's top five did not contain the
gold clause 1.21, while the injection question q15 did retrieve it. Some ordinary questions
also abstained despite relevant text being retrieved. This is a real retrieval/generation
quality gap, not a passing quality claim. Next improvements should compare lexical/hybrid
retrieval and exact metadata filters against the same golden set, then tune the relevance
floor. Do not change the golden labels just to raise the score.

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

## 7. Live deployment failures found and fixed

- **Chroma configuration crash:** Kubernetes injected `CHROMA_PORT=tcp://...` from the
  `chroma` Service into its pod. Chroma expected a numeric port and exited with an invalid
  `CHROMA_PORT` type. `enableServiceLinks: false` fixed the conflict.
- **Duplicate chunk IDs:** repeated section headings generated identical IDs because IDs
  included only the source, heading, and within-section window index. Including the section's
  document offset fixed uniqueness; the next full index completed with 777 chunks.
- **Slow local inference:** the first golden question exceeded the 120-second evaluation
  timeout. Local Ollama is CPU-only on this four-CPU machine. The API timeout is now 300 seconds,
  output is capped at 256 tokens, and the evaluator allows 360 seconds per question.

The completed 15-question run took about **441 seconds** in aggregate on the four-CPU,
6-GiB Minikube environment. Kubernetes API pods restarted during two uncheckpointed attempts;
the completed result was collected in resumable batches using the existing evaluator's scoring
functions. The cluster remained available and its Chroma index was not re-indexed.
