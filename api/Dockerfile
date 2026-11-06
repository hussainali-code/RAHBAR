FROM python:3.12-slim

RUN apt-get update \
 && apt-get upgrade -y --no-install-recommends \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip setuptools==84.2.1 \
 && pip install --no-cache-dir -r requirements.txt \
 && pip uninstall -y pip

COPY app/ app/

RUN useradd -r -u 1000 -g root rahbar
USER 1000

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
