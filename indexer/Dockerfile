FROM python:3.12-slim

RUN apt-get update \
 && apt-get upgrade -y --no-install-recommends \
 && apt-get install -y --no-install-recommends \
      tesseract-ocr \
      tesseract-ocr-eng \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY indexer/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir --upgrade pip setuptools==84.2.1 \
 && pip install --no-cache-dir -r requirements.txt \
 && pip uninstall -y pip

COPY indexer/pipeline/ pipeline/
COPY indexer/entrypoint.sh /usr/local/bin/rahbar-indexer
COPY corpus/fetch.py /app/corpus/fetch.py
COPY corpus/sources.yaml /app/corpus/sources.yaml

RUN useradd -r -u 1000 -g root indexer \
 && mkdir -p /app/corpus/raw \
 && chown -R indexer:root /app/corpus \
 && chmod 0555 /usr/local/bin/rahbar-indexer
USER 1000

ENTRYPOINT ["/usr/local/bin/rahbar-indexer"]
