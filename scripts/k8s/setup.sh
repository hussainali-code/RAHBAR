#!/usr/bin/env bash
# Part F1: fresh minikube cluster -> working RAGOps pipeline.
# Prerequisites (see k8s/README.md): Docker Desktop, minikube, kubectl, and Ollama running
# on the host with `OLLAMA_HOST=0.0.0.0:11434 ollama serve` and both models pulled.
set -euo pipefail
. "$(dirname "$0")/common.sh"

CPUS="${MINIKUBE_CPUS:-4}"
MEMORY="${MINIKUBE_MEMORY:-3500}"

if ! minikube status >/dev/null 2>&1; then
  run minikube start --driver=docker --cni=calico --cpus="$CPUS" --memory="$MEMORY" --disk-size=20g
fi
run minikube addons enable metrics-server

# Build straight into the minikube node (works for the containerd and docker runtimes):
# no second copy of each image on the host and no `minikube image load` step.
cd "$ROOT"
run minikube image build -t rahbar-api:dev api
run minikube image build -t rahbar-indexer:dev -f indexer/Dockerfile .
run minikube image build -t rahbar-ui:dev ui
run minikube image build -t rahbar-eval:dev eval

run kubectl apply -k "$ROOT/k8s/overlays/local"
run kubectl rollout status statefulset/chroma -n "$NS" --timeout=300s
echo "ingestion Job (fetch + verify + embed) running; this takes a few minutes"
run kubectl wait --for=condition=complete job/index -n "$NS" --timeout=3600s
run kubectl rollout status deployment/api -n "$NS" --timeout=300s
run kubectl get all,pvc,configmap,cronjob,job -n "$NS"
