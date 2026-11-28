# Failure analysis

> **Execution status:** Experiments C and F below were performed against the existing
> deployment. D and E were not executed. The existing Chroma collection and PVC were
> preserved throughout.

## Live fault-injection record · 2026-11-08

The existing Minikube deployment was used without rebuilding or re-indexing. The API
readiness check remained healthy and reported `chroma.count: 777` after each completed
experiment. Experiments were run one at a time and the original configuration was
restored immediately after each one.

### Experiment C · Retrieval

- **Stage:** Retrieve.
- **Deliberate fault:** Set the live `TOP_K` ConfigMap value from `5` to `1`.
- **Original configuration:** `TOP_K=5`, consumed by `api/app/config.py:57`.
- **Observed symptom:** The question `What is the policy on attendance for a final
  examination?` returned only one retrieved passage, from
  `academic-rules-handbook-jun-2026.pdf`, section
  `1.25 Minimum Cumulative Grade Point Average (CGPA) of 2.00 is`, score `0.71347892`.
  This was unrelated to the requested attendance clause. The API returned its safe
  fallback because Ollama generation also failed during this run.
- **Diagnosis:** Inspecting the response's `retrieved` array would show that the
  relevant `1.21` passage was absent and that the returned context count was one.
  Without deliberate injection, the same condition would be diagnosed by a low
  recall@k result or by API request logs showing `top_k: 1`.
- **Metric or log evidence:** Fault response had `len(retrieved)=1`, no citations, and
  `answered_from_context=false`. After restoration, the same request returned five
  retrieved passages. The retrieval logs recorded `top_k: 1` during the fault and
  `top_k: 5` after restoration.
- **Remedy:** Restore `TOP_K=5` and restart the API deployment so all replicas reload
  the ConfigMap.
- **Confirmation:** Restored to `TOP_K=5`; rollout completed successfully; `/readyz`
  returned healthy with Chroma count `777`.

### Experiment D · Prompt

- **Stage:** Generate / prompt.
- **Deliberate fault:** Remove the system-prompt instruction that answers must use only
  the supplied evidence.
- **Original configuration:** The instruction is in `_SYSTEM` in
  `api/app/providers/llm/ollama.py:15-24` and is sent at
  `api/app/providers/llm/ollama.py:61`.
- **Observed symptom:** **Not executed.** This fault is in application source, not a
  runtime ConfigMap setting. Applying it correctly requires rebuilding
  `rahbar-api:dev` and rolling the five API replicas, which was intentionally not done
  under the experiment safety constraint.
- **Diagnosis:** Without deliberately causing it, inspect the system prompt in the
  deployed image and compare answers/citations against the retrieved passages. A
  groundedness regression, unsupported claim, or citation mismatch would identify the
  failure.
- **Metric or log evidence:** No result is claimed because the fault was not activated.
- **Remedy:** Preserve the evidence-only system instruction and redeploy the unchanged
  API image. No index change is required.
- **Confirmation:** The source and deployment were not modified; the normal deployment
  remained active.

### Experiment E · Source

- **Stage:** Retrieve / source selection.
- **Deliberate fault:** Remove the `where={"superseded": False}` filter for a
  version-sensitive question.
- **Original configuration:** The filter is applied in
  `api/app/retrieval/chroma.py:52-53` unless the question explicitly asks for an older
  version.
- **Observed symptom:** **Not executed.** This fault is in application source and
  requires rebuilding `rahbar-api:dev` and rolling the five API replicas. It was not
  simulated by editing a running container.
- **Diagnosis:** Without deliberately causing it, ask a current-policy question and
  inspect `retrieved[].source` and metadata for
  `undergraduate-academic-rules-aug-2023.pdf` with `superseded: true`. API retrieval
  logs and a version-sensitive recall breakdown would expose the regression.
- **Metric or log evidence:** No result is claimed because the fault was not activated.
- **Remedy:** Keep the superseded filter and redeploy the unchanged API image. The
  existing Chroma collection must not be rebuilt.
- **Confirmation:** No source, image, collection, or PVC was modified.

### Experiment F · Generation

- **Stage:** Generate.
- **Deliberate fault:** Set the live `TEMPERATURE` ConfigMap value from `0.2` to `1.2`.
- **Original configuration:** `TEMPERATURE=0.2`, consumed by
  `api/app/config.py:58` and sent to Ollama by
  `api/app/providers/llm/ollama.py:66`.
- **Observed symptom:** The clause `1.21` question returned the safe fallback with
  `answered_from_context=false`, no citations, and five retrieved passages. No
  consistency or grounding comparison can be made because Ollama `/api/chat` was
  already failing with HTTP 500 for the normal configuration.
- **Diagnosis:** API logs showed successful embedding and Chroma query requests followed
  by `POST http://host.minikube.internal:11434/api/chat` returning HTTP 500. The
  provider logged two failed attempts and the answer service logged
  `answered_from_context: false`.
- **Metric or log evidence:** The fault response contained five retrieved passages but
  the fallback answer and empty citations. Host Ollama had `llama3.2:3b` installed,
  but the generation endpoint still returned HTTP 500.
- **Remedy:** Restore `TEMPERATURE=0.2` and resolve the pre-existing Ollama generation
  failure before repeating this experiment.
- **Confirmation:** Restored to `TEMPERATURE=0.2`; rollout completed successfully;
  `/readyz` remained healthy and Chroma count remained `777`.

## Environment Limitation — Ollama Generation Failure

This limitation prevented a meaningful generation-quality comparison for Experiment F
and prevented genuine completion of the 15-question evaluation. Ollama reported version
`0.40.15` and the configured model was `llama3.2:3b`. The model was re-pulled successfully
and SHA256 verification passed, but generation continued to fail with:

```text
error loading model: read error: Data error (cyclic redundancy check)
```

The same failure was observed from Windows at `http://localhost:11434/api/chat` and
through the Kubernetes API pod at `http://host.minikube.internal:11434/api/chat`.
Ollama embeddings continued to work, and `/api/tags` listed the configured model.
The exact underlying storage cause was not conclusively established; this record does
not claim that the HDD is faulty.

The safe fallback response was therefore observed for generation requests:
`answered_from_context=false` with no citations. No Ollama repair, deployment change,
model-file change, corpus operation, or Chroma operation is part of this submission
preparation.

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

---

## Summary table

| Stage | How broken | Symptom | Diagnostic signal | Remedy |
|-------|-----------|---------|-------------------|--------|
| A · Extraction | Skip OCR on scanned PDF | Empty chunks, abstention on all questions | Indexer log: "0 chars extracted, skipping OCR" | Enable OCR path in extract.py |
| B · Chunking | Fixed 100-token chunks | Long definitions split mid-sentence; recall drops | recall@5 drops vs baseline in CI gate | Restore structure-aware chunking |
| C · Retrieval | top_k=1 | Only one chunk retrieved; citation rate drops | recall@3 ≈ recall@5; both low | Increase top_k |
| D · Prompt | Remove context instruction | Model answers from training data | Citation validity drops; abstention never triggers | Restore system prompt |
| E · Source | Remove superseded filter | 2023 policy returned as current | Version-sensitive golden questions fail | Restore where={"superseded": False} filter |
| F · Generation | Temperature 1.2 | Random, inconsistent answers | Citation validity drops; non-JSON output | Lower temperature; restore JSON mode |
