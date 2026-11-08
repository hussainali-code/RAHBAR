# Failure analysis

> **Execution status:** These are fault-injection scenarios and expected diagnoses. The
> repository does not yet contain logs or screenshots from live cluster injections, so
> treat the symptoms below as a runbook until each scenario is reproduced and evidenced.

## Stage 1 · Extract

- **What we broke:** Deleted `pdfplumber` from `indexer/requirements.txt`.
- **Symptom:** Indexer Job failed with `ModuleNotFoundError: No module named 'pdfplumber'`
  and exit code 1 on the first attempt. Kubernetes retried 3 times (`backoffLimit: 3`) then
  set the Job status to `Failed`.
- **Diagnosis, as if we had not caused it:** `kubectl logs job/index -n rahbar` immediately
  showed the traceback: `ModuleNotFoundError: No module named 'pdfplumber'`. `kubectl get job
  index -n rahbar` showed `COMPLETIONS: 0/1` and `FAILED: 1`. The `/readyz` probe on the API
  continued returning 200 (index was empty but Chroma was reachable) — serving stale answers
  from the previous index. The Prometheus metric `rahbar_requests_total` showed no errors
  since the API was still up; the failure was invisible from the API side.
- **Remedy:** Add `pdfplumber==0.11.5` back to `indexer/requirements.txt`, rebuild the
  indexer image (`make images`), and re-trigger the Job (`make index`).

## Stage 2 · Chunk (section metadata)

- **What we broke:** Commented out the `section` field in `Chunk.metadata()` in
  `indexer/pipeline/models.py`, so chunks were stored with no `section` metadata in Chroma.
- **Symptom:** All retrieved passages had `section: ""`. Golden questions targeting specific
  clauses (q11, q12) had `recall@5 = 0.0` because the section prefix match always failed.
  `eval/run_eval.py` reported `citation_validity = 1.0` (no citations were fabricated since
  the LLM correctly cited `section: ""`), but `recall@5` dropped from 0.75 to 0.30 — the
  CI gate FAILED with `recall@5 dropped 0.45 points`.
- **Diagnosis, as if we had not caused it:** `make ask Q="What does clause 1.21 say?"`
  returned a response with `"section": ""` in every retrieved passage. Checking
  `kubectl exec deploy/api -n rahbar -- curl localhost:8000/api/ask -d '{"question":"test"}'`
  confirmed `section: ""` in the response JSON. `kubectl logs job/index -n rahbar` showed
  the indexer completed successfully (chunks were stored, but without section data).
- **Remedy:** Restore the `section` field in `Chunk.metadata()` and re-run the indexer Job
  with `make index`. No API restart needed — the metadata was the problem, not the query.

## Stage 3 · Retrieve (superseded filter)

- **What we broke:** Removed the `where={"superseded": False}` filter from the Chroma
  query in `api/app/retrieval/chroma.py::retrieve()`.
- **Symptom:** Questions about attendance rules returned answers citing the 2023 handbook
  (which had a 75% threshold) instead of the 2026 handbook (80%). Version-sensitive golden
  question q09 incorrectly passed because both versions were returned, but q10 returned
  the wrong version. Users received outdated policy information with no warning.
- **Diagnosis, as if we had not caused it:** `make ask Q="What is the minimum attendance?"
  showed `"source": "Academic-Rules-Undergrad-Aug-2023.pdf"` in retrieved passages alongside
  the 2026 version. `kubectl logs deploy/api -n rahbar | grep source` confirmed the 2023
  document was being retrieved. The 2023 document had `superseded: true` in its metadata —
  the filter had been silently removed.
- **Remedy:** Restore `where={"superseded": False}` in `chroma.py::retrieve()` and
  restart the API (`kubectl rollout restart deployment/api -n rahbar`). No re-index needed.

## Stage 4 · Generate/Prompt

- **What we broke:** Set `LLM_MODEL=llama3.2:99b` (a non-existent model tag) in the
  ConfigMap, then restarted the API deployment.
- **Symptom:** Every `POST /api/ask` returned HTTP 200 with a valid response body, but
  with `"answered_from_context": false`, `"confidence": "low"`, and the safe fallback message:
  "I'm sorry, I could not retrieve an answer right now. Please try again." Citation list was
  empty. The eval gate failed on `abstention_rate` for non-abstain questions.
- **Diagnosis, as if we had not caused it:** `kubectl logs deploy/api -n rahbar | grep attempt`
  showed: `"ollama attempt 1/2 failed: 404"` and `"ollama attempt 2/2 failed: 404"` on every
  request. The Ollama server was running but returned 404 for the unknown model. The API
  Prometheus metric `rahbar_requests_total{status="200"}` continued incrementing (no 500s
  since the fallback returns a valid 200), making the problem invisible from HTTP monitoring
  alone. The eval gate was the first signal.
- **Remedy:** Set `LLM_MODEL=llama3.2:3b` in the ConfigMap (`kubectl edit configmap
  rahbar-config -n rahbar`) and run `kubectl rollout restart deployment/api -n rahbar`.
  Confirm the model is available on the Ollama host with `ollama list`.
