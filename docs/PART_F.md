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

## 4. Results (fill in from the cluster run only)

### 4.1 F1 / F2 ingestion on the cluster: *pending*

| Item | Value | Source file |
|---|---|---|
| Documents fetched / accepted / quarantined | pending | `eval/results/k8s/artifacts/verification/` |
| Chunks embedded, first run | pending | `kubectl logs job/index` |
| Chunks embedded, unchanged re-run (CronJob) | pending (expected 0) | `kubectl logs job/reindex-manual` |
| Files still on the PVC after `kubectl delete pod` | pending | `datalake_tree_*.txt` |

### 4.2 F2 eval Job and gate: *pending*

| Run | Target | Gate | Job status | Failing gates | File |
|---|---|---|---|---|---|
| live baseline | `api` (TOP_K=5) | pending | pending | | |
| bad candidate | `api-candidate` + RELEVANCE_FLOOR=0.95 | pending | pending | | |
| C1 candidate | `api-candidate` (TOP_K=3) | pending | pending | | |
| ConfigMap edit (which threshold, old → new) | re-gate of the C1 result | pending → pending | | | |

### 4.3 F3 release: *pending*

`kubectl rollout history deployment/api` after the whole sequence (revision, change-cause):
pending.

Post-undo trace: `trace_id`, `collection`, `embedding_version`, `collection_index_version`,
`release_track`: pending.

### 4.4 F4: *pending*

Trace lines in `kubectl logs`, trace file line counts on the volume, and `/metrics` sample:
pending.

### 4.5 F5 resources: *pending measurement*

| Workload | Peak CPU | Peak memory | Request set | Limit set |
|---|---|---|---|---|
| api | pending | pending | 100m / 192Mi | 1000m / 512Mi |
| chroma | pending | pending | 100m / 256Mi | 1000m / 1Gi |
| ingestion Job | pending | pending | 250m / 384Mi | 2000m / 1536Mi |
| eval Job | pending | pending | 100m / 128Mi | 500m / 256Mi |

The values in the last two columns are starting values. After measuring, set
**request ≈ steady-state usage** and **limit ≈ 1.5–2 × the observed peak**, update
`k8s/overlays/local/kustomization.yaml`, `k8s/eval-job.yaml` and `k8s/release/*.yaml`, and
copy the measured numbers into this table and into the report.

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
