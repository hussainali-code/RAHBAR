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
                                  ├── Redis (:6379)                 [semantic cache]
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

**Prerequisites:** Docker Desktop, minikube, kubectl, Ollama, and a Bash-compatible shell
(WSL or Git Bash on Windows). The indexer downloads public documents from `corpus/sources.yaml`
when its Job runs; the PDFs stay out of Git and out of the indexer image.

```bash
# 1. Clone and install Python deps
git clone https://github.com/hussainali-code/RAHBAR.git
cd RAHBAR
make install

# 2. Run offline unit tests (no cluster, no model)
make test

# 3. Start minikube
make cluster            # docker driver, Calico CNI, 6 GB RAM, 4 CPUs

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
overlay after making the pinned Ollama models available to the cluster. Its indexer Job
fetches the public corpus, records a manifest, and indexes it before the API becomes ready.
Only the manifest and fetch script belong in Git; `corpus/raw/` stays local or inside the Job.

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

## Screenshot

UI screenshot evidence is pending a successful local cluster deployment.
