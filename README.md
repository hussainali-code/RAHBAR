# RAHBAR — University Information Assistant

[![CI](https://github.com/hussainali-code/RAHBAR/actions/workflows/ci.yml/badge.svg)](https://github.com/hussainali-code/RAHBAR/actions/workflows/ci.yml)

RAHBAR is a **Retrieval-Augmented Generation (RAG)** chatbot that answers questions about
FAST-NUCES university policies and procedures, grounded exclusively in official documents.
It runs on Kubernetes with ChromaDB for vector storage, Ollama for local LLM inference,
Redis for semantic caching, and a FastAPI service for query handling.

## Architecture

```
User → Ingress (rahbar.local) → nginx UI (:8080)
                              → FastAPI API (:8000) [3 replicas]
                                  ├── ChromaDB StatefulSet (:8000)  [PVC: 5Gi]
                                  ├── Redis (:6379)                 [semantic cache, PVC: 1Gi]
                                  └── Ollama (:11434)               [host or in-cluster]
Indexer Job/CronJob → ChromaDB (write-only path)
```

## Endpoints

| Endpoint | Method | Purpose |
|---|---|---|
| `/` | GET | Chat UI (served by nginx) |
| `/api/ask` | POST | Answer a question from the corpus |
| `/healthz` | GET | Liveness: is the process alive? |
| `/readyz` | GET | Readiness: Chroma + Redis + embed-pin check |
| `/metrics` | GET | Prometheus metrics |

## From a clean clone to an answered question

**Prerequisites:** Docker Desktop, minikube, kubectl, Ollama, GNU make, Python 3, and
PowerShell on Windows (or a Bash-compatible shell elsewhere). The indexer downloads public documents from `corpus/sources.yaml`
when its Job runs; the PDFs stay out of Git and out of the indexer image.

```powershell
# 1. Clone and install Python deps
git clone https://github.com/hussainali-code/RAHBAR.git
cd RAHBAR
make install

# 2. Run offline unit tests (no cluster, no model)
make test

# 3. Start minikube
# On Windows, keep Minikube's profile and kubeconfig on D: before starting it:
$env:MINIKUBE_HOME='D:\MinikubeData'
$env:KUBECONFIG='D:\MinikubeData\config'
make cluster            # Docker driver, Calico CNI, 4 CPUs, 5700 MiB node memory

# 4. Build and load the three images
make images

# 5. Apply the development overlay (stub answers and a dummy index)
kubectl apply -f k8s/base/namespace.yaml
kubectl apply -k k8s/overlays/dev

# 6. Wait for the initial Job (the dev overlay writes dummy chunks)
kubectl wait --for=condition=complete job/index -n rahbar --timeout=300s

# 7. Start the Ingress tunnel in another terminal
minikube tunnel

# 8. Ask a question
make ask Q="What CGPA puts a student on academic warning?"
```

The dev overlay deliberately uses a stub retriever, a stub LLM, and a dummy index so the
cluster can be brought up without model downloads. For real answers, use the production
overlay with Ollama listening on the host at `0.0.0.0:11434` and the pinned models available.
Its indexer Job fetches the public corpus, records a manifest, and indexes it before the API
becomes ready. Only the manifest and fetch script belong in Git; `corpus/raw/` stays local or
inside the Job. On Windows, keep Docker Desktop's disk image, Ollama models, and Minikube
state on D: if C: space is limited.

### Run with the real Ollama models

In a separate PowerShell window, start Ollama with a host-reachable bind address if it is not
already running, then confirm both pinned models are present:

```powershell
$env:OLLAMA_HOST='0.0.0.0:11434'
ollama serve
# In another PowerShell window:
ollama list
```

With the D-drive Minikube environment from step 3 active, build/load the images and deploy the
production overlay:

```powershell
make images
kubectl delete job index -n rahbar --ignore-not-found
kubectl apply -k k8s/overlays/prod
kubectl wait --for=condition=complete job/index -n rahbar --timeout=1800s
kubectl rollout status deployment/api -n rahbar --timeout=300s
kubectl port-forward -n rahbar service/api 9000:8000
```

In another terminal, forward the UI service with `kubectl port-forward -n rahbar service/ui 9001:8080`.
Because the UI and API are forwarded on separate local ports, open
`http://127.0.0.1:9001/?api=http://127.0.0.1:9000`. Without the `api` query parameter,
the browser posts `/api/ask` to the UI's static Nginx server, which returns HTTP 405. The
updated API source permits these local UI origins for CORS preflight; rebuild and deploy the
API image before this cross-port browser setup will work. If an Ingress controller is enabled,
opening the UI and API under its shared host also avoids cross-origin requests. Check API
readiness at `http://127.0.0.1:9000/readyz` before asking questions.

## Apply order

For a fresh cluster, the Job retries while Chroma starts. Wait for both Chroma and the
initial index Job before sending a question:
```bash
kubectl apply -f k8s/base/namespace.yaml
kubectl apply -k k8s/overlays/dev
kubectl wait --for=condition=ready pod -l app=chroma -n rahbar --timeout=120s
kubectl wait --for=condition=complete job/index -n rahbar --timeout=300s
```

`make secret` is only needed for a hosted LLM provider. The dev overlay uses no API key.

## Deployment evidence

The latest local deployment snapshot, including the four-CPU Minikube node, running
workloads, bound Chroma and Redis volumes, HPA state, successful 777-chunk index run,
and Ollama model connectivity, is recorded in [`docs/evidence/cluster-live.txt`](docs/evidence/cluster-live.txt).
The later live readiness response and embedding-pin guard demonstration are recorded in
[`docs/evidence/current-readiness.txt`](docs/evidence/current-readiness.txt) and
[`docs/evidence/embed-pin-guard.txt`](docs/evidence/embed-pin-guard.txt). The rollout attempt
and recovery are recorded in [`docs/evidence/k8s-rollout-rollback.txt`](docs/evidence/k8s-rollout-rollback.txt);
the API server became slow afterward, so this is not claimed as a successful `rollout undo`
demonstration. A UI screenshot and successful `kubectl rollout undo` evidence remain to be
captured when the cluster is responsive.

---

## CI Status

See the [Actions tab](https://github.com/hussainali-code/RAHBAR/actions) for the latest CI and CD runs. The `ci.yml` workflow runs on every push to `dev` and every pull request to `main`. The `cd.yml` workflow runs on merge to `main` and publishes Docker images tagged with the commit SHA.

<!-- Note: If minikube tunnel drops, restart with: minikube tunnel --cleanup -->
