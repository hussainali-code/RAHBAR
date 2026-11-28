# Part F: RAGOps on Kubernetes (also completes C3)

The commands are in [`k8s/README.md`](../k8s/README.md). This file gives the design, the
order of the demo run, and the results. **Every number in section 4 must come from our own
cluster run and the files under `eval/results/k8s/`.** Anything not yet measured is
marked *pending*.

## 1. Design: which Kubernetes object carries which RAGOps responsibility (G4f)

| RAGOps responsibility (paper Fig. 3 / Table 2) | Kubernetes object | How |
|---|---|---|
| Query pipeline, live | Deployment `api` + Service `api` | `RollingUpdate`, `maxUnavailable: 0`, `maxSurge: 1`, `progressDeadlineSeconds: 180`. Readiness `/readyz` checks that the collection exists, is non-empty and matches the embedding pin |
| Query pipeline, candidate | Deployment `api-candidate` + Service `api-candidate` | Same image, `TOP_K=3`, its own collection `rahbar_candidate`, never selected by Service `api` |
| Vector store | StatefulSet `chroma` + volumeClaimTemplate `chroma-data` + Service | Index survives pod restarts |
| Data lake, quarantine, archive | PVC `rahbar-datalake` (`/datalake/raw`, `raw/quarantine`, `raw/archive`, `batches/`) | Written by ingestion Jobs. `datalake-shell` is used for copying in and out only |
| Ingest + verify + update retrieval sources | Job `index`, CronJob `reindex`, Jobs `ingest-batch-*` and `ingest-candidate` | One container image, `parallelism: 1`, CronJob `concurrencyPolicy: Forbid` |
| **Single writer to the vector store** | the ingestion Jobs above | The API only calls `get_collection`/`query`. The eval Job only calls the API. NetworkPolicy `allow-chroma` admits only `role: query-api` and `app: indexer` pods, and `allow-eval` gives the eval Job no route to Chroma |
| Offline testing (Part B) | Job `eval` (`k8s/eval-job.yaml`) | Writes results to PVC `rahbar-artifacts`. Exit 1 when the gate fails, and with `backoffLimit: 0` the Job ends in Failed |
| Release gate thresholds (C2) | ConfigMap `rahbar-release-gate`, mounted at `/config/release_gate.json` | Edit the ConfigMap, then re-run Job `eval-gate`; no image rebuild |
| Which system is under test | ConfigMap `rahbar-eval-target` | Live, candidate or bad candidate |
| Controlled release + rollback | `scripts/k8s/release.sh` (refuses unless Job `eval` passed for the current candidate generation), `kubectl rollout status`, `kubectl rollout undo` | Release settings are in the pod template, so every release is a revision |
| Observability | API stdout (`kubectl logs`), `/artifacts/traces/api-*.jsonl`, `/metrics` via `kubectl port-forward`, Job `trace-report` | Each trace now also records `collection_index_version`, `embedding_version` = `model@digest`, `release_track` and `pod` |
| Reliability / resources | requests and limits on API, Chroma, ingestion and eval Jobs | From the `kubectl top` peaks (section 4.5) |

## 2. Code changes made for Part F

- `api/app/tracing.py`: `embedding_version` is now `<model>@<ollama digest>`; the trace also
  records `collection_index_version`, `release_track` and `pod`. This fixes the D1 limitation
  "embedding version recorded as model name". Tests: `api/tests/test_tracing.py`.
- `indexer/pipeline/run.py`: `RESULTS_DIR` sends the per-run verification report to the results
  volume (the image filesystem is read-only).
- `indexer/pipeline/store.py`: `INDEX_STATE_NAME` gives each collection its own incremental state
  on the shared data lake, so the candidate collection is fully embedded once and then incremental.
- `indexer/entrypoint.sh`: `SKIP_FETCH=true` and pass-through arguments, for batch ingestion.
- `eval/run_suite.py`: `--pointer-file`, so the Job writes nothing inside the image.
- `eval/k8s_job.py`, `eval/Dockerfile`: the eval image. `suite` runs run_suite → judge audit
  (same method as C2) → gate. `gate` re-gates the latest result with the current ConfigMap.

## 3. Demo order (each step's log is saved under `eval/results/k8s/`)

1. `scripts/k8s/setup.sh`. Screenshot **F1**: `kubectl get all,pvc,configmap,cronjob,job -n rahbar`.
2. `kubectl logs job/index -n rahbar`. Screenshot **F2a**: completed ingestion Job.
3. `kubectl create job --from=cronjob/reindex reindex-manual -n rahbar` → 0 chunks embedded (A2 on the cluster).
4. `scripts/k8s/eval.sh live` → baseline on the cluster. Screenshot **F2b**: completed eval Job.
5. `kubectl apply -f k8s/release/ingest-candidate-job.yaml` → collection `rahbar_candidate`.
6. `scripts/k8s/candidate.sh bad` → `scripts/k8s/eval.sh candidate-bad` (Failed) → `scripts/k8s/release.sh`
   (BLOCKED). Screenshot **F3a**: candidate stopped by the gate, live `rollout history` unchanged.
7. `scripts/k8s/candidate.sh good` → `scripts/k8s/eval.sh candidate`.
8. `scripts/k8s/gate.sh` → `kubectl edit configmap rahbar-release-gate` → `scripts/k8s/gate.sh`.
   Screenshot **F2c**: gate outcome changes, same image.
9. `scripts/k8s/release.sh` → Screenshot **F3b**: `kubectl rollout status` of the approved rollout.
10. `scripts/k8s/bad_release.sh` → Screenshot **F3c**: `kubectl rollout undo`.
11. `scripts/k8s/ask.sh "<question>"` → Screenshot **F3d**: fresh trace with the previous collection
    and embedding version. Screenshot **F4a**: `kubectl logs` JSON-line trace.
12. `kubectl port-forward -n rahbar service/api 9000:8000` + `curl localhost:9000/metrics`. Screenshot **F4b**.
13. `scripts/k8s/measure.sh` during steps 4–7. Screenshot **F5**: `kubectl top`.
14. `scripts/k8s/collect_evidence.sh`, then commit `eval/results/k8s/` and `traces/k8s/`.

**Gate baseline.** By default the gate compares with the audited Part B baseline
(`eval_run_20261123_184859_judge_audit.json`), the same reference C2 used. To compare
against the baseline measured on the cluster in step 4 instead, run
`GATE_BASELINE=<path on /artifacts> scripts/k8s/eval.sh candidate`. Report which one was used.

## 4. Results from our cluster run (2026-11-28, minikube 4 CPU / 3.5 GB, Ollama on host)

Every value below is from the files under `eval/results/k8s/` (copied from the PVCs with
`scripts/k8s/collect_evidence.sh`) and `traces/k8s/`. Screenshots are in `docs/evidence/a3/`.

### 4.1 F1 / F2 ingestion

| Item | Value | Source |
|---|---|---|
| Job `index`: fetched / accepted / quarantined | 9 / 8 / 1 (`annual-report-2023-24.pdf`, near-duplicate of 2019-20 at cosine 0.9515) | `artifacts/verification/verification_report_20261128_133329.json` |
| Superseded version archived | `annual-report-2019-20.pdf` → `/datalake/raw/archive/` | same |
| Chunks embedded, first run | 639 in 125.3 s | `kubectl logs job/index` (screenshot F2-a) |
| CronJob run `reindex-manual` on the unchanged data lake | `unchanged=8, needs_indexing=0`, **0 chunks embedded** | screenshot F2-b |
| Files on PVC after `kubectl delete pod` (and after a Docker Desktop restart) | all present | `f1_pvc_persistence_*.txt` |
| Batch B via `ingest-batch` Job | 5 accepted / 5 quarantined; #01 caught by near-duplicate (cosine 1.0) because the live page changed; #03 missed (as on the workstation); 15 chunks, 639 → 654 | `artifacts/verification/verification_report_20261128_155134.json` |

### 4.2 F2 eval Job and gate (baseline = audited Part B result)

| Run | Target | Gate | Job | Notes | Folder |
|---|---|---|---|---|---|
| live baseline | `api` TOP_K=5 | PASS 10/10 | Complete, 13 min | recall@5 0.1364, MRR 0.0682, abstention 1.0, p50 5.4 s, p95 15.8 s | `artifacts/k8s/live-baseline_20261128_145620/` |
| bad candidate | `api-candidate` + RELEVANCE_FLOOR=0.95 | FAIL 6/10 | Failed, 61 s | recall 0, MRR 0, answer rate 0, citations / judge missing | `artifacts/k8s/candidate-bad_20261128_151400/` |
| C1 candidate | `api-candidate` TOP_K=3, `rahbar_candidate` | PASS 10/10 | Complete, 12 min | recall@5 0.1364, judge agreement 0.6154, p95 17.7 s | `artifacts/k8s/candidate-topk3_20261128_151657/` |
| ConfigMap edit | re-gate C1 result | PASS → FAIL | Complete → Failed | `e2e_latency_p95_ms` 125000 → 15000; same image `sha256:aa526398…`; restored | `configmap_gate_demo_20261128_153308.log` |

### 4.3 F3 release

`kubectl rollout history deployment/api`: 1 baseline, 2 probe-timeout fix, 3 F5 resources
(change-cause overwritten by the old annotate-before-change order in `release.sh`, now fixed),
4 release C1 candidate (gate PASS), 5 BAD release (`rahbar_missing`, `all-minilm`), 6 = undo to 4.
The bad pod stayed 0/1 (readiness 503), while the old pod served throughout.

Post-undo trace `26342bed78dc4ecfb4c119c952679cb7`: `collection=rahbar_candidate`,
`collection_index_version=2026-11-28T15:12:53.481921+00:00-7cdb9fb4`,
`embedding_version=nomic-embed-text:latest@0a109f422b47`, `top_k=3`, `release_track=live`.

### 4.4 F4

162 live + 196 candidate JSON-line traces on the volume (`traces/k8s/`). Trace-report Job
summaries: `artifacts/traces/trace_summary_api-*.json` (live: top-1 mean 0.721 / p95 0.794,
abstention 0.67, cache hit 0, p95 retrieval 3.2 s / generation 20.6 s, 0 injection attempts).
`/metrics` via `kubectl port-forward` (screenshot F4-b).

### 4.5 F5 resources

| Workload | Peak CPU | Peak memory | Request | Limit |
|---|---|---|---|---|
| api (live/candidate) | 145m | 338Mi | 100m / 320Mi | 1000m / 640Mi |
| chroma | 46m | 614Mi | 100m / 512Mi | 1000m / 1Gi |
| ingestion Jobs | 1266m | 1211Mi | 500m / 768Mi | 2000m / 2Gi |
| eval / gate Jobs | 36m | 40Mi | 50m / 64Mi | 500m / 128Mi |

Samples: `f5_kubectl_top_20261128_133132.txt`, `_134226.txt`, `_150111.txt`, `_151700.txt`.
Node peak 825m CPU / 2.8 GiB.

### 4.6 Problems met on the cluster (and fixes)

- A Docker Desktop restart stopped minikube. All data survived on the PVCs.
- Under memory pressure on the 8 GB Mac, the 1 s default probe timeouts killed healthy API and
  Chroma pods: timeouts were raised to 5 s, and liveness to 6 failures.
- `run_suite.py` now retries transient connection errors (an API pod restart crashed one run).
- Chroma was once restarted by its liveness probe during Batch B ingestion. The Job's retry finished
  the batch.
- `minikube image build` exits 0 even when a build fails, so check `crictl images` after building.

## 5. Known limitations

- NetworkPolicies are enforced only with a policy-capable CNI (`--cni=calico` in `setup.sh`).
  Without one, single-writer is still guaranteed by the code paths, but not by the network.
- Ollama runs on the host rather than in the cluster, so model inference time is outside the
  pods' resource limits.
- The candidate is a copy of the same corpus in a second collection (TOP_K is the only C1
  change), so the release changes retrieval depth, not content.
- The Part B human labels were written for the workstation runs' answers. On the cluster the
  judge audit re-uses those labels per question id, so judge agreement on the cluster is
  approximate.
