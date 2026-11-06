#!/bin/sh
set -eu

if [ "${INDEXER_DUMMY:-false}" = "true" ]; then
    exec python -m pipeline.run --dummy
fi

export CORPUS_RAW_DIR="${CORPUS_DIR:-/app/corpus/raw}"
export CORPUS_MANIFEST="/tmp/MANIFEST.md"
python /app/corpus/fetch.py
exec python -m pipeline.run
