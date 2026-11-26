#!/bin/sh
set -eu

# The Job and the Chroma StatefulSet start together: wait up to 2 minutes for Chroma.
i=0
until python -c "import urllib.request; urllib.request.urlopen('http://${CHROMA_HOST:-chroma}:${CHROMA_PORT:-8000}/api/v2/heartbeat', timeout=2)" 2>/dev/null; do
  i=$((i+1))
  if [ "$i" -ge 60 ]; then echo "chroma not reachable after 120s" >&2; exit 1; fi
  echo "waiting for chroma ($i)..."
  sleep 2
done

if [ "${INDEXER_DUMMY:-false}" = "true" ]; then
    exec python -m pipeline.run --dummy
fi

export CORPUS_RAW_DIR="${CORPUS_DIR:-/app/corpus/raw}"
export CORPUS_MANIFEST="/tmp/MANIFEST.md"
python /app/corpus/fetch.py
exec python -m pipeline.run