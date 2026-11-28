# Part C handover (C1 + C2 done locally; C3 is for the partner)

## C1 candidate: TOP_K = 3 (only change)

| Setting | Baseline (Part B) | Candidate |
|---|---|---|
| TOP_K | 5 | **3** |
| Collection | `rahbar_partb_eval` (501 chunks) | same (rebuilt locally, IDs verified identical: `eval/results/index_rebuild_check_20261125_170400.json`) |
| Embedding | `nomic-embed-text` (Ollama) | same |
| Generator / judge | `llama3.2:3b` (Ollama, judge temperature 0) | same |
| Redis cache | off | off |
| Seed / repetitions | 42 / 2 | 42 / 2 |

Candidate API (run from `api/`):

```
RETRIEVER=chroma LLM_PROVIDER=ollama-host CHROMA_HOST=localhost CHROMA_PORT=8100 \
CHROMA_COLLECTION=rahbar_partb_eval OLLAMA_URL=http://localhost:11434 TOP_K=3 \
TRACE_LOG_PATH=../traces/c1_topk3_candidate.jsonl \
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Suite (from the repository root):

```
python eval/run_suite.py --api http://127.0.0.1:8000 --api-mode live --out-dir eval/results/c1_topk3 --seed 42
```

Note: `run_suite.py` overwrites the pointer file `eval/part_b_results.json`. Back it up before you run it and restore it afterwards.

## Results

- Candidate: `eval/results/c1_topk3/eval_run_20261125_184743.json` (runtime 4601 s)
- Comparison: `eval/results/c1_topk3/comparison_topk3_20261125_184743.md`
- Traces: `traces/c1_topk3_candidate.jsonl` (98 traces, 3 retrieved chunks each, 0 guardrail actions, 0 cache hits). Summary: `eval/results/trace_summary_20261125_184942.json`

| Metric (worst run) | Baseline | Candidate |
|---|---:|---:|
| recall@5 / MRR | 0.1364 / 0.0682 | 0.1364 / 0.0682 |
| abstention correctness | 1.0 | 1.0 |
| citation validity | 1.0 | 1.0 |
| answer rate (answerable) | 0.2727 | 0.2727 |
| latency p95 (ms) | 112970.86 | 98881.67 |
| judge agreement | 0.3846 (13 labelled pairs) | missing (5 of the required 8 pairs) |

## C2 release gate

Thresholds: `eval/release_gate.json` (unchanged).

```
python eval/check_release_gate.py --baseline eval/results/eval_run_20261123_184859_judge_audit.json --candidate eval/results/c1_topk3/eval_run_20261125_184743.json --config eval/release_gate.json
```

- TOP_K=3 candidate: **FAIL** (exit code 1), saved in `eval/results/c1_topk3/gate_candidate_topk3_20261125_184743.txt`. Nine of the ten gates pass. `judge_agreement` fails: the run judged only 5 of the human-labelled answers, and agreement needs at least 8.
- Baseline checked against itself: PASS (exit code 0), saved in `eval/results/c1_topk3/gate_baseline_self_20261125.txt`. This only checks that the gate works. It is not a passing candidate.

### Candidate judge audit (2026-11-26)

- Human labels for the candidate answers: `eval/human_faithfulness_labels_c1_topk3.json`, reviewed using `eval/results/c1_topk3/human_review_sheet_c1_topk3.md`. 4 are true (q01, q03, q14, q15) and 9 are false. Abstentions and error messages count as false.
- Audit: `eval/audit_candidate_judge.py` uses the same method as the baseline audit and writes `eval/results/c1_topk3/eval_run_20261125_184743_judge_audit.json`. It added 16 judge verdicts and left the original result file unchanged.
- Agreement is 0.6923 in both runs (13 pairs each). The judge marked every answer not faithful, so it agrees on the 9 `false` labels and disagrees on all 4 `true` ones.
- **Gate on the audited candidate: PASS (exit code 0), 10 of 10 gates.** Output: `eval/results/c1_topk3/gate_candidate_topk3_audited_20261126.txt`

Gate command for C3 (audited candidate):

```
python eval/check_release_gate.py --baseline eval/results/eval_run_20261123_184859_judge_audit.json --candidate eval/results/c1_topk3/eval_run_20261125_184743_judge_audit.json --config eval/release_gate.json
```

## For C3 (Kubernetes, partner)

Run the same gate command as a Job step. Exit code 0 means promote and 1 means block. Configure the candidate deployment with `TOP_K=3` and every other setting at its baseline value.
