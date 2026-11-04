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

**Prerequisites:** Docker Desktop, minikube, kubectl, Ollama installed locally.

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

# 5. Apply Kubernetes manifests
kubectl apply -f k8s/base/namespace.yaml
kubectl apply -k k8s/overlays/dev

# 6. Create the LLM API key secret (optional for hosted mode)
export LLM_API_KEY=your-key-here
make secret

# 7. Run the indexer Job (dummy mode for week 1)
kubectl create job --from=cronjob/reindex reindex-init -n rahbar
kubectl wait --for=condition=complete job/index -n rahbar --timeout=300s

# 8. macOS only: start tunnel (use INGRESS_IP=127.0.0.1)
minikube tunnel   # in a separate terminal

# 9. Ask a question
make ask Q="What CGPA puts a student on academic warning?"
```

## Apply order

For a fresh cluster, apply in this order to avoid dependency errors:
```bash
kubectl apply -f k8s/base/namespace.yaml
kubectl apply -k k8s/base
# Wait for Chroma to be Ready before running the indexer
kubectl wait --for=condition=ready pod -l app=chroma -n rahbar --timeout=120s
kubectl create job --from=cronjob/reindex reindex-$(date +%s) -n rahbar
```

## Screenshot

![RAHBAR chat UI](docs/evidence/ui-screenshot.png)
