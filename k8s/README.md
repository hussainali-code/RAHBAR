# RAHBAR on Kubernetes: from a fresh cluster to the full RAGOps pipeline (Assignment 03, Part F)

Every object is in this folder. A fresh minikube cluster becomes a working pipeline with
`kubectl apply -k k8s/overlays/local`, plus the few commands below that Kubernetes cannot
do for you: start the cluster, build the images, and run Ollama on the host.

## Layout

| Path | What it is | Part |
|---|---|---|
| `base/storage.yaml` | PVCs `rahbar-datalake` (data lake, quarantine, archive, batches) and `rahbar-artifacts` (results, traces) | F1 |
| `base/chroma.yaml` | Vector store: StatefulSet + PVC (volumeClaimTemplate) + Service | F1 |
| `base/api.yaml` | **Live** query API: Deployment (`maxUnavailable: 0`) + Service `api` | F1, F3 |
| `base/indexer-job.yaml` | Ingestion + verification Job `index`: the only writer to Chroma | F2 |
| `base/reindex-cronjob.yaml` | CronJob `reindex`: same ingestion on a daily schedule | F2 |
| `base/release-gate-configmap.yaml` | ConfigMap `rahbar-release-gate`: the C2 thresholds | F2 |
| `base/eval-target-configmap.yaml` | ConfigMap `rahbar-eval-target`: which API the eval Job tests | F2, F3 |
| `base/datalake-shell.yaml` | Small busybox pod that mounts both PVCs (copy batches in, copy results out) | F1 |
| `base/networkpolicy.yaml` | Deny by default; only query APIs and ingestion Jobs reach Chroma | F2 |
| `eval-job.yaml` | Part B suite + judge audit + C2 gate as Job `eval` (fails when the gate fails) | F2 |
| `jobs/gate-job.yaml` | Re-applies the gate to the latest saved result with the current ConfigMap | F2 |
| `jobs/ingest-batch-job.yaml` | Ingest a new batch from `/datalake/batches/<name>` | F2, demo |
| `jobs/trace-report-job.yaml` | D3 trace summary over the traces on the artifacts volume | F4 |
| `release/api-candidate.yaml` | **Candidate** Deployment + Service `api-candidate` (TOP_K=3, collection `rahbar_candidate`) | F3 |
| `release/ingest-candidate-job.yaml` | Builds the candidate's own collection with the ingestion pipeline | F3 |
| `release/api-candidate-bad.yaml` | Patch that turns the candidate into a deliberately bad one (negative control) | F3 |
| `overlays/local` | Laptop overlay: real models, 1 API replica, no Redis, F5 resources | all |
| `overlays/dev`, `overlays/prod` | Assignment 02 overlays (stub/dev and 3-replica prod), still valid | - |

## 0. Prerequisites (macOS; Windows/Linux are the same apart from the install commands)

```bash
brew install minikube            # kubectl comes with Docker Desktop
brew install ollama
OLLAMA_HOST=0.0.0.0:11434 ollama serve      # keep this terminal open
ollama pull nomic-embed-text && ollama pull llama3.2:3b
```

Docker Desktop needs at least 4 GB of memory (Settings → Resources) and about 15 GB of
free disk for the minikube node, the images and the models.

## 1. Fresh cluster → working pipeline (F1)

```bash
scripts/k8s/setup.sh
```

This script runs:

```bash
minikube start --driver=docker --cni=calico --cpus=4 --memory=3500 --disk-size=20g
minikube addons enable metrics-server
eval $(minikube docker-env)                      # build inside minikube: no image load step
docker build -t rahbar-api:dev api
docker build -f indexer/Dockerfile -t rahbar-indexer:dev .
docker build -t rahbar-ui:dev ui
docker build -t rahbar-eval:dev eval
kubectl apply -k k8s/overlays/local
kubectl rollout status statefulset/chroma -n rahbar
kubectl wait --for=condition=complete job/index -n rahbar --timeout=3600s
kubectl rollout status deployment/api -n rahbar
kubectl get all,pvc,configmap,cronjob,job -n rahbar
```

Check that the API can reach the vector store and that the mounts are persistent:

```bash
kubectl port-forward -n rahbar service/api 9000:8000 &
curl -s localhost:9000/readyz          # chroma ok + count, embed_pin ok
kubectl exec -n rahbar deploy/datalake-shell -- ls -la /datalake/raw /datalake/raw/quarantine /datalake/raw/archive
kubectl delete pod -n rahbar -l app=datalake-shell      # restart the pod ...
kubectl exec -n rahbar deploy/datalake-shell -- ls /datalake/raw   # ... files are still there
```

## 2. Jobs (F2)

```bash
# Ingestion + verification again (CronJob template). On an unchanged data lake: 0 chunks embedded.
kubectl create job --from=cronjob/reindex reindex-manual -n rahbar
kubectl logs -f job/reindex-manual -n rahbar

# Part B suite as a Job (defaults to the candidate; scripts/k8s/eval.sh live|candidate|candidate-bad)
kubectl delete job eval -n rahbar --ignore-not-found
kubectl apply -f k8s/eval-job.yaml
kubectl logs -f job/eval -n rahbar
kubectl get job eval -n rahbar          # Complete = gate PASS, Failed = gate FAIL

# Gate outcome changes with a ConfigMap edit, without rebuilding the image
scripts/k8s/gate.sh                                       # current thresholds
kubectl edit configmap rahbar-release-gate -n rahbar      # e.g. tighten e2e_latency_p95_ms
scripts/k8s/gate.sh                                       # same result file, new outcome
```

## 3. Controlled release (F3 / C3)

```bash
kubectl apply -f k8s/release/ingest-candidate-job.yaml        # build collection rahbar_candidate
kubectl wait --for=condition=complete job/ingest-candidate -n rahbar --timeout=3600s

# (a) a candidate that the gate stops; it is never rolled out
scripts/k8s/candidate.sh bad               # second Deployment + Service, with the bad patch
scripts/k8s/eval.sh candidate-bad          # Job Failed (gate FAIL)
scripts/k8s/release.sh                     # RELEASE BLOCKED; live Deployment unchanged

# (b) the real C1 candidate; release only if the gate passes
scripts/k8s/candidate.sh good              # = kubectl apply -f k8s/release/api-candidate.yaml (+ clear the bad env)
scripts/k8s/eval.sh candidate              # Job Complete (gate PASS)
scripts/k8s/release.sh                     # kubectl set env + kubectl rollout status deployment/api

# (c) a bad release, reversed with kubectl rollout undo, then a fresh trace
scripts/k8s/bad_release.sh
scripts/k8s/ask.sh "What CGPA puts a student on academic warning?"
```

## 4. Observability (F4)

```bash
kubectl logs deployment/api -n rahbar | grep '"trace_id"' | tail -1 | python3 -m json.tool
kubectl exec -n rahbar deploy/datalake-shell -- tail -n 1 /artifacts/traces/api-live.jsonl
kubectl port-forward -n rahbar service/api 9000:8000 &
curl -s localhost:9000/metrics | grep rahbar_
kubectl apply -f k8s/jobs/trace-report-job.yaml && kubectl logs -f job/trace-report -n rahbar
```

## 5. Resources (F5)

```bash
scripts/k8s/measure.sh 40 15     # run while an ingestion or eval Job is working
kubectl top pods -n rahbar --containers
kubectl top nodes
```

The measured peaks and the requests and limits derived from them are in `docs/PART_F.md`.
The limits live in `overlays/local/kustomization.yaml` (API, Chroma, ingestion Job,
CronJob) and in `eval-job.yaml` and `release/*.yaml`.

## 6. Demo: ingest an unseen batch

```bash
scripts/k8s/load_batch.sh <folder-with-new-docs> demo_batch
scripts/k8s/ingest_batch.sh demo_batch
kubectl exec -n rahbar deploy/datalake-shell -- ls /datalake/batches/demo_batch/quarantine
```

## 7. Copy evidence into the repository

```bash
scripts/k8s/collect_evidence.sh      # -> eval/results/k8s/artifacts, traces/k8s
```

## Notes

- **Ollama address.** NetworkPolicies allow egress to Ollama at `192.168.65.254`, which is
  `host.minikube.internal` with Docker Desktop. Check yours with
  `minikube ssh -- grep host.minikube.internal /etc/hosts` and edit the `ipBlock` entries in
  `base/networkpolicy.yaml` if it differs.
- **Single node.** The PVCs are `ReadWriteOnce`. On single-node minikube several pods can mount
  them at once. On a multi-node cluster you would need `ReadWriteMany` storage or a
  per-pod trace volume.
- **Never** `kubectl delete pvc` or `minikube delete` without first running
  `scripts/k8s/collect_evidence.sh`: the data lake, quarantine, archive, results and traces
  are on those volumes.
