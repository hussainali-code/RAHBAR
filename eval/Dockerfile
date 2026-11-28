# Part F2 evaluation image: Part B suite, judge audit and the C2 release gate.
# Build context is eval/ (see eval/.dockerignore). Gate thresholds are NOT baked
# in: the Job mounts them from the rahbar-release-gate ConfigMap, so changing a
# threshold never needs a rebuild.
FROM python:3.12-slim

WORKDIR /app/eval
COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt \
 && pip uninstall -y pip

COPY *.py ./
COPY golden.jsonl golden_additions_e4.jsonl human_faithfulness_labels.json human_faithfulness_labels_c1_topk3.json ./
# Reference result for the gate: the audited Part B baseline (same file C2 used).
COPY results/eval_run_20261123_184859_judge_audit.json ./results/

RUN useradd -r -u 1000 -g root evaluator
USER 1000
ENTRYPOINT ["python", "/app/eval/k8s_job.py"]
CMD ["suite"]
