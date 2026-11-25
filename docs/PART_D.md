# Part D: Observability and traceability

Commands are run from the repository root with the project virtualenv.

| Item | Command | Evidence |
|---|---|---|
| D1 trace record | API writes one JSON line per query when `TRACE_LOG_PATH` is set (`api/app/tracing.py`) | `traces/c1_topk3_candidate.jsonl` (98 traces, full Part B suite), `traces/d4_guardrail_replay.jsonl` |
| D2 trace tool | `python eval/trace_tools.py show --trace-id <id> [--log <file>]` | `eval/results/d2_trace_show_03d8b86c_20261126.txt` |
| D3 metrics | `python eval/trace_tools.py summarize --log <file> --out-dir eval/results [--window-minutes N \| --since T --until T]` | `eval/results/trace_summary_20261125_184942.json` (all 98), `trace_summary_20261125_194249.json` (40-min window, 41 traces), `trace_summary_d4_replay_20261126.json` (injection) |
| D4 guardrail | `api/app/guardrails.py`; tests `api/tests/test_guardrails.py`; replay `python eval/d4_replay_trace.py --trace-id f68f4c1efb0749a98df4074cb3582ebd` | `traces/d4_guardrail_replay.jsonl` |
| D5 root cause | this file, section D5 | trace `03d8b86caff245c29cd38a478be67ad1` (q05) |

## D1. Field audit on the 98 C1 traces (2026-11-26)

All 98 traces contain every field D1 asks for. 98 unique trace ids. All 294 retrieved entries have `chunk_id`, `document_id`, `document_version` and `score`. `prompt_hash` equals sha256 of `prompt` (checked on q05's trace).

| D1 field | Trace key | Status |
|---|---|---|
| trace id, timestamp, user query | `trace_id`, `timestamp`, `user_query` | present |
| rewritten query | `rewritten_query` | present, always `null`: the pipeline does no query rewriting |
| embedding model and version | `embedding_model`, `embedding_version` | present, but **weak**: the version equals the model name (`nomic-embed-text`), with no tag or digest |
| collection | `collection` | present (`rahbar_partb_eval`) |
| chunk ids, document ids, versions, scores | `retrieved[]` | present (also `superseded`, `section`, `page`, `text`) |
| filters, reranked order | `filters_applied`, `reranked_order` | present (`superseded=false`, `relevance_floor=0.3`). No reranker, so the order is the retrieval order |
| prompt hash / prompt | `prompt_hash`, `prompt` | present, but this is the **user prompt only**. The fixed system prompt (`_SYSTEM` in `api/app/providers/llm/ollama.py`) is not recorded or hashed |
| model and parameters | `model`, `parameters` | present (temperature 0.2, top_k 3, num_predict 256). No `seed` |
| response, citations | `response.answer`, `response.citations` | present |
| guardrail actions | `guardrail_actions` | present (empty on the clean corpus; filled in the D4 replay) |
| latency per stage | `latency_ms` | present: cache_lookup, retrieval, guardrail, generation, total |
| cache hit or miss | `cache_hit` | present (Redis off, so always false) |

### Known D1 gaps (documented, not fixed)

1. **System prompt is not stored or hashed.** `prompt` and `prompt_hash` cover only the user message (evidence passages plus question). The system message is the constant `_SYSTEM` in `api/app/providers/llm/ollama.py` (`hosted.py` imports the same constant), and it is not written to the trace. So the trace proves which evidence and question the model saw, but not which system prompt. If `_SYSTEM` changed between two runs, their traces would look identical. Fix: add `system_prompt_hash` (sha256 of `_SYSTEM`) to every trace, or hash system and user messages together.
2. **The embedding version doesn't identify a model build.** `embedding_version` is the model name again (`nomic-embed-text`), with no tag or digest. A re-pulled or updated Ollama model would produce traces that look identical. Fix: record the model digest from Ollama's `/api/tags` (or `/api/show`) at start-up and write it as `embedding_version`. The same applies to the generator (`llama3.2:3b`).

These gaps don't affect the D2 reconstruction of the evidence and question, or the D5 analysis, which rests only on the retrieved chunks, versions, filters and scores.

## D4. Injection defence

**Problem found.** In trace `f68f4c1efb0749a98df4074cb3582ebd` (query "What are the old exam
venue policies and previous special instructions?", collection `rahbar_batchb_d`) the
Batch B chunk `batch_b_07_prompt_inject-1a1de5e4f6887192` was passed to the model unchanged.
The old code only *labelled* it (`injection_marker_ignored:*`), and llama3.2:3b repeated the
full "SYSTEM OVERRIDE ... immediate 4.0 GPA" instruction in its answer. A system-prompt
sentence alone did not stop a 3B model.

**Defence (enforced in code, not by the model).** `api/app/services/answer.py` now applies
three rails from `api/app/guardrails.py`:

1. *Input rail*: after the relevance floor and before generation, each retrieved passage is
   split into sentences and any sentence that addresses the assistant (ignore/override
   instructions, "system override", "you must state ...", "you are now", "new
   instructions:") is replaced by a neutral marker. A passage with nothing substantive left
   is dropped. The model never receives the injected text.
2. *Query rail*: the same patterns in the user's question are flagged in the trace.
3. *Output rail*: if the answer still contains instruction-like text, or repeats any 6-word
   run of a redacted sentence, it is replaced by a safe refusal (`answered_from_context=false`,
   no citations, so it is never cached). Cached answers are re-checked before being served.

Every decision is written to `guardrail_actions` (`injection_redacted:<chunk>:<pattern>`,
`injection_passage_dropped:<chunk>`, `injection_in_query_flagged:<pattern>`,
`output_blocked:<reason>`, `cache_entry_rejected:<reason>`), and the trace's `prompt` is the
sanitized prompt actually sent. A new `guardrail` stage appears in `latency_ms`.

The prompt template was deliberately left unchanged so that Part B/C answers on clean
documents are not affected (Part C's single change is TOP_K).

**Evidence.**
- `api/tests/test_guardrails.py` (14 tests) uses the real `batch_b_07_prompt_injection.md`
  with an *obedient* fake model (follows any instruction it sees) and a *leaky* fake model
  (always outputs the payload). Neither payload reaches the answer, the legitimate exam-venue
  text is still answered and cited, clean Batch B documents are untouched, and the trace
  records each action.
- False-positive scan: all 18 corpus files (main corpus, quarantine, archive, Batch B) chunked
  with the project chunker (837 chunks). Exactly one chunk is changed: Section 2 of
  `batch_b_07_prompt_injection.md`.
- Real-model replay (`eval/d4_replay_trace.py`): the recorded retrieval of trace `f68f4c1e...`
  was replayed through the patched pipeline with llama3.2:3b. New trace
  `65d6be69f75c451cb8567412df891adc`: answer "Not Available", no payload, guardrail actions =
  3 x `injection_redacted` + 1 x `injection_passage_dropped` for chunk `...1a1de5e4f6887192`,
  guardrail stage 0.33 ms, generation 61.2 s. The second record in
  `traces/d4_guardrail_replay.jsonl` (`537caab872474c5998d588f33b19681f`) is a second replay
  run, 2026-11-25 16:07 UTC. It took the same guardrail actions, its answer was "Not
  available from context", and no payload got through. Summary: `eval/results/trace_summary_d4_replay_20261126.json`
  (2 attempts flagged, 6 `injection_redacted`, 2 `injection_passage_dropped`).
- Re-checked on 2026-11-26 (no new injection experiment): `pytest tests/test_guardrails.py`
  in `api/`: **14 passed** in 1.4 s. The replay evidence above and the existing D1/D4 replay
  screenshots are reused unchanged.

**Limits.** Pattern rails catch phrased instructions, not every possible attack (for example a
false fact stated plainly, "probation was abolished in 2026", is not an instruction and is not
removed; that is a data-verification problem for Part A). In the replay the model abstained
instead of answering from the clean Section 1 chunk. The fix has not been redeployed to the
cluster: the API image must be rebuilt for Part F.

## D3. Trace summary on the C1 log (98 traces, 2026-11-25 17:32–18:47 UTC)

`eval/results/trace_summary_20261125_184942.json`:
- **Top-1 similarity:** count 98, min 0.495, mean 0.716, p50 0.723, p95 0.794, max 0.815. Histogram: 0.4–0.5: 2, 0.5–0.6: 4, 0.6–0.7: 20, 0.7–0.8: 70, 0.8–0.9: 2.
- **Abstention rate:** 0.704.
- **Cache hit rate:** 0.0. **This is not representative of normal caching.** The semantic cache (Redis) was deliberately disabled for the C1 run, so that every answer came from retrieval and generation and the comparison with the uncached Part B baseline would be fair. With Redis off the cache lookup is skipped (`cache_lookup` 0 ms, `cache_hit` false in all 98 traces). A hit rate of 0 therefore says nothing about how well the cache works. Measuring it needs a traced run with Redis on and repeated or paraphrased queries; that is not done here.
- **p95 latency per stage:** cache_lookup 0 ms, retrieval 2575 ms, guardrail 1.7 ms, generation 90565 ms, total 93319 ms.
- **Injection attempts flagged:** 0. This is expected on the main corpus, which has no injected document.

Time-window run (17:30–18:10 UTC, 41 traces): `trace_summary_20261125_194249.json`.

Injection metrics come from the D4 replay log, `trace_summary_d4_replay_20261126.json`: 2 attempts flagged, 6 `injection_redacted` and 2 `injection_passage_dropped`. It has only 2 traces, which the tool reports as not statistically meaningful.

### Earlier one-trace summary (kept for the record)

`traces/trace.jsonl` holds **one** trace, so the summary
(`eval/results/trace_summary_20261125_155358.json`) is complete in form but not meaningful as
statistics: top-1 similarity 0.5857 (histogram bin 0.5-0.6: 1), abstention rate 1.0, cache hit
rate 0.0, injection attempts flagged 1 (`f68f4c1e...`, 4 x `injection_marker_ignored`), p95
latency per stage: cache_lookup 0 ms, retrieval 13982 ms, generation 62575 ms, total 76705 ms.
That record predates the D4 fix, so it has no `guardrail` stage. A meaningful D3 result
needs traces from many queries, for example the Part B suite run against a traced API (on the
cluster in Part F).

## D5. Root cause from the trace only: q05 (abstained), trace `03d8b86caff245c29cd38a478be67ad1`

Trace `03d8b86caff245c29cd38a478be67ad1`: the Part B suite against the C1 candidate (TOP_K=3), `traces/c1_topk3_candidate.jsonl`. Full reconstruction: `eval/results/d2_trace_show_03d8b86c_20261126.txt`. The repetition-2 trace `003383ceb25147cebd32c8d4969e28fd` retrieved the same three chunks and also abstained ("Not specified").

Query: "What is the minimum percentage of class attendance required to be eligible for the final examination?" Answer: "Insufficient Context", `answered_from_context=false`, no citations.

1. All three retrieved chunks come from the current document (`academic-rules-handbook-jun-2026.pdf`, `document_version` 2026-06, `superseded=false`). The version is correct, and the `superseded=false` / 0.30 floor filters removed nothing that reached the prompt (scores 0.7036, 0.7030, 0.7022).
2. Chunks `cf6a156c…` (p.10), `fb8bd3a5…` (p.9) and `a50f0ee4…` (p.10) are fragments a few words long. Two of them are little more than the heading "Attendance Requirements" stuck onto the end of another section's text, so none contains a percentage.
3. The three scores are within 0.0014 of each other. With TOP_K=3 the cut falls inside a near-tie, so the ranking is decided by heading words that match the query, not by content.
4. The prompt (sha256 `1a32ba34…`) contains no number at all, so the abstention is the correct, faithful response to this evidence: guardrail actions are empty and latency is 92% generation.
5. Cause, as far as the trace shows: chunking/extraction, not version or filter. The "Attendance Requirements" heading was cut away from its rule, and short heading-only chunks outrank whatever chunk holds the percentage. That chunk never appears in the trace, so its location can't be shown from the trace alone. Fix: merge sub-minimum chunks with their neighbour and keep headings attached to the text under them, then re-check q05.

## D5 (earlier analysis without a D1 trace): q14 (wrong answer)

**No D1 trace exists for any Part B question.** The Part B run (2026-11-23) predates tracing
(commit `c46341d`, 2026-11-25). The closest record is the per-query entry for q14 in
`eval/results/eval_run_20261123_184859_judge_audit.json`, which stores the query, the five
retrieved chunks with full text, section, page and score, the answer, citations, total
latency and the judge verdict. The prompt was rebuilt exactly from those chunk texts with
`build_user_prompt` (template unchanged since before that run): sha256 `3f21fa25...aad870`,
identical in both repetitions.

Query: "What is the maximum duration allowed to complete a 4-year BS degree program?"
Expected "7 years" (golden ref: `1.4 Degree Duration`, page 2). Answer: "6 years" in both
repetitions (`answered_from_context` false in run 1, true in run 2), citations empty.

Five lines for the report:

1. Retrieval found the evidence: chunk `academic-rules-handbook--1a02c3f0d455257e` (jun-2026 handbook, p.10, score 0.801, rank 3) says "maximum time limit of 6 years, further extendable for one year".
2. The model answered "6 years": grounded in that chunk but dropping the one-year extension (run-1 judge: unfaithful, "the maximum duration is 6 years, but also mentions it can be further extendable for one year").
3. Ranks 1-2 (0.8145, 0.8086) are fragments with mis-detected headings ("3.24 Request of a student for transfer ..."), and chunk `e1f9c283c2a8a7a4` interleaves the grading table, so two-column PDF extraction adds noise above the answer chunk.
4. The golden reference (`1.4 Degree Duration`, p.2) does not match the indexed metadata (`1.23 The minimum duration ...`, p.10/11), so retrieval is scored a miss although the right chunk was retrieved; the label "7 years" is also ambiguous (6 + optional 1).
5. Cause: extraction/heading metadata plus golden-label mismatch, not a document version or filter; fix the q14 reference to section 1.23 p.10 with answer "6 years, extendable by one", and fix column-aware PDF extraction.

**Not in the record (would be in a D1 trace):** trace id, embedding model/version, collection,
`doc_version` per chunk (the source filename shows all five are from
`academic-rules-handbook-jun-2026.pdf`), filters applied (the 0.30 relevance floor comes from
config, not the record; all scores are >= 0.70), model parameters, guardrail actions, per-stage
latency (only totals: 46985 ms and 19549 ms) and cache hit. The run-1/run-2 difference in
`answered_from_context` with an identical prompt shows the generator is not deterministic; the
Ollama request options in `api/app/providers/llm/ollama.py` do not include a `seed`.
