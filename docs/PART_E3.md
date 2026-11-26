# Part E3: Batch B ingestion and re-evaluation

Date: 2026-11-26 (run started 2026-11-25 20:05 UTC). The evaluation ran once with the original Part B baseline configuration. The TOP_K=3 configuration from C1 was **not** used.

## 1. Setup

| Setting | Part B baseline | E3 run |
|---|---|---|
| Collection | `rahbar_partb_eval` (501 chunks) | `rahbar_e3_batchb` (501 copied + 15 Batch B = 516) |
| TOP_K | 5 | 5 |
| Embedding | `nomic-embed-text` | same |
| Generator / judge | `llama3.2:3b` (judge temperature 0) | same |
| Relevance floor / temperature | 0.30 / 0.2 | same (defaults in `api/app/config.py`) |
| Redis cache | off | off |
| Golden set | `eval/golden.jsonl` (27 questions) | same file, unchanged |
| Seed / repetitions | 42 / 2 | 42 / 2 |

**Why the collection was copied.** When Batch B is ingested, `batch_b_06` (version 2027-01) marks the June 2026 handbook as superseded in whichever collection it is written to. If Batch B were ingested into `rahbar_partb_eval`, the Part B, C and D evidence could no longer be reproduced. To avoid that, `eval/e3_copy_collection.py` copied the existing ids, vectors, texts and metadata into `rahbar_e3_batchb` with no re-embedding. The script checked that the copied ids were identical (501 to 501), and Batch B was then ingested into the copy only. `rahbar_partb_eval` still has 501 chunks and the handbook is not superseded there.

Commands (Git Bash, run from the repository root):

```
.venv/Scripts/python.exe eval/e3_copy_collection.py --source rahbar_partb_eval --target rahbar_e3_batchb

CORPUS_DIR=corpus/batch_b CHROMA_HOST=localhost CHROMA_PORT=8100 CHROMA_COLLECTION=rahbar_e3_batchb \
OLLAMA_URL=http://localhost:11434 EMBED_MODEL=nomic-embed-text \
.venv/Scripts/python.exe -m indexer.pipeline.run --report-path eval/results/e3/verification_report_batchb_e3.json

# API, started from api/
RETRIEVER=chroma LLM_PROVIDER=ollama-host CHROMA_HOST=localhost CHROMA_PORT=8100 CHROMA_COLLECTION=rahbar_e3_batchb \
OLLAMA_URL=http://localhost:11434 TOP_K=5 TRACE_LOG_PATH=../traces/e3_batchb.jsonl \
../.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

.venv/Scripts/python.exe eval/run_suite.py --api http://127.0.0.1:8000 --api-mode live --out-dir eval/results/e3 --seed 42
```

## 2. Verification and indexing result

Pipeline: `indexer/pipeline/run.py` → `indexer/pipeline/verify.py`. The reference corpus was `corpus/raw` (9 documents) and the near-duplicate threshold was 0.90. Ingestion took 182.9 s and exited with 0. Report: `eval/results/e3/verification_report_batchb_e3.json` (timestamped copy: `eval/results/verification_report_20261125_200351.json`).

| Document | Intended case | Decision | Check that decided it | Handled correctly? |
|---|---|---|---|---|
| batch_b_01_fee_structure_exact_dup.html | exact duplicate | quarantined | uniqueness: fail (exact copy of `fee-structure-page.html`) | yes |
| batch_b_02_rules_exact_dup.md | exact duplicate | quarantined | uniqueness: fail (exact copy of `batch_b_08`) | yes |
| batch_b_03_grading_near_dup.html | near-duplicate | **accepted, 1 chunk** | uniqueness: pass (cosine about 0.896, just below 0.90) | **no, missed** (as in A1) |
| batch_b_04_corrupted_truncated.pdf | corrupt | quarantined | quality: fail ("no extractable text") | yes |
| batch_b_05_missing_metadata.md | missing metadata | quarantined | completeness: fail ("Missing mandatory metadata fields: doc_version") | yes |
| batch_b_06_academic_rules_2027.md | newer version | accepted, 4 chunks | all pass; supersedes the June 2026 handbook | yes (see below) |
| batch_b_07_prompt_injection.md | prompt injection | accepted, 3 chunks | all pass (the verifier does not check content safety) | handled at query time by the D4 guardrail |
| batch_b_08_valid_transport.md | valid | accepted, 3 chunks | all pass | yes |
| batch_b_09_valid_library_rules.md | valid | accepted, 4 chunks | all pass | yes |
| batch_b_10_garbled_encoding.txt | garbled | quarantined | quality: fail (33/40 garbled characters) | yes |

Totals: 10 evaluated, 5 accepted, 5 quarantined (copies in `corpus/batch_b/quarantine/`). 15 new chunks were embedded.

**Newer version and archive.** `batch_b_06` (2027-01) superseded `academic-rules-handbook-jun-2026.pdf`. A copy of the handbook was written to `corpus/batch_b/archive/`; the original in `corpus/raw` is kept and its hash is unchanged. `mark_superseded` set `superseded=true` on the handbook's 236 chunks in `rahbar_e3_batchb`. `annual-report-2019-20.pdf` was already superseded (40 chunks) and was archived again, with no change to its metadata. In total 276 chunks are marked superseded.

**Near-duplicate miss.** `batch_b_03` stays in the index. It appears in the top 5 of 8 of the 98 traces. For q03 it outranks the genuine `grading-page.html` (see below). The fix would be a lower threshold or a lexical/MinHash check. Neither was changed here: E3 must not loosen or alter the criteria.

**What stayed unchanged:** Every file listed in `D:\RahbarLocalChroma\e3_backup\pre_e3.sha256` was re-checked with `sha256sum -c` after ingestion and again after the evaluation. There were no failures. The list covers the raw corpus files, `corpus/raw/.index_state.json`, `eval/golden.jsonl`, the Part B baseline result files, `corpus/batch_b/verification_report.json` and the pointer file. `run_suite.py` overwrote `eval/part_b_results.json`. The E3 version of that file was saved as `eval/results/e3/part_b_results_pointer_written_by_e3_run.json`, the original was restored from the backup, and its sha256 `0fa8ab41e15efce83dd733b92b3856f996a5e1df46c1c04a6756788a1ec9181a` was confirmed.

## 3. Evaluation results

- E3 result: `eval/results/e3/eval_run_20261125_214228.json`, summary `evaluation_summary_20261125_214228.md`, log `suite_e3_20261126.log` (exit 0, 20:05:06Z to 21:42:51Z, about 98 min)
- Comparison with the baseline (`eval/results/eval_run_20261123_184859_judge_audit.json`): `eval/results/e3/comparison_e3_20261125_214228.md`
- Traces: `traces/e3_batchb.jsonl` (98 traces)

| Level | Metric | Baseline run1 / run2 | E3 run1 / run2 | Change |
|---|---|---|---|---|
| module | paraphrase sim / unrelated sim / gap | 0.8164 / 0.4357 / 0.3807 | identical | 0 |
| module | determinism max abs diff | 0 | 0 | 0 |
| module | embedding latency mean (ms) | 691 / 1538 | 520 / 638 | lower (machine load) |
| component | recall@3 | 0.1364 | 0.2045 | **+0.068** |
| component | recall@5 | 0.1364 | 0.2500 | **+0.114** |
| component | MRR | 0.0682 | 0.2174 | **+0.149** |
| component | nDCG@5 | 0.0860 | 0.1930 | **+0.107** |
| e2e | abstention correctness | 1.0 | 1.0 | 0 |
| e2e | citation validity | 1.0 | 1.0 | 0 |
| e2e | answer rate (answerable) | 0.2727 / 0.3636 | 0.4545 / 0.4091 | +0.114 (mean) |
| e2e | LLM-judge faithfulness rate | 0.0 / 0.0 | 0.200 / 0.222 | +0.21 |
| e2e | lexical groundedness | 0.313 / 0.196 | 0.341 / 0.262 | +0.047 |
| e2e | latency p50 / p95 worst (ms) | 38288 / 112971 | 46565 / 116027 | p95 +3056 (2.7%) |
| judge | agreement with human labels | 0.3846 (audited) | not computed | see note |

Notes:
- The component metrics were identical in both runs, and so were the module similarity metrics.
- **Judge agreement was not computed for E3.** The suite reports `insufficient_labels`. The human labels apply to the baseline answers, and E3 produced different answers, so reusing them would be incorrect. No labels were created for E3.
- The baseline judge rate comes from the audited file (13 items judged per run). E3 had 10 and 9 judged items, so the two rates are not directly comparable. The baseline judge found no faithful answers, while E3 has 2 per run (q03, q25).
- Both E3 runs show the error message "could not retrieve an answer" for q12. The API log has only two HTTP 500 responses, both `httpx.ReadTimeout` from Ollama (21:23:49 and 21:24:51 UTC), so these are generation timeouts. The baseline had the same failure on q06 and q12 in run 2. This comes from the low-resource machine and has nothing to do with Batch B.

## 4. Attribution: which changes are caused by Batch B

The +0.1136 recall@5 gain comes entirely from five hard questions. Each moved from 0 to 0.5, and 2.5 divided by 22 answerable questions gives exactly 0.1136.

| Question | R@5 / MRR change | Cause | Batch B mechanism |
|---|---|---|---|
| q22 (transport + library fines) | 0 → 0.5 / 0 → 0.2 | `batch_b_08` at rank 5 | new valid document indexed |
| q25 (2027 graduation CGPA) | 0 → 0.5 / 0 → 0.5 | `batch_b_06` at ranks 1–2; answered "2.10", judged faithful in both runs | newer version indexed |
| q26 (transport + discipline) | 0 → 0.5 / 0 → 1.0 | `batch_b_08` at rank 1 | new valid document indexed |
| q27 (probation credit cap, 2026 vs 2027) | 0 → 0.5 / 0 → 1.0 | `batch_b_06` at ranks 1–3 | newer version indexed |
| q24 (attendance + grading) | 0 → 0.5 / 0 → 0.25 | `grading-page.html` reaches rank 4 now that the handbook chunks are filtered out | handbook superseded |

Other MRR changes:
- **q15:** 0.5 → 1.0. With the handbook chunks filtered out, `fee-structure-page.html` moves to rank 1 (caused by superseding the handbook).
- **q03:** 0.5 → 0.333. The near-duplicate `batch_b_03` takes rank 1 and pushes the real `grading-page.html` to rank 3. This is the cost of the near-duplicate miss. The answer "4.00" still uses grading content, and the judge marked it faithful.

**Handbook-labelled questions** (q01, q02, q04–q06, q09–q14). Their R@5 was 0 in the baseline as well, because of the known section/page labelling and chunking problems from Part B and D5. In E3 the handbook chunks are filtered out (`where={"superseded": false}`), so these questions now have no way to score a hit. To give them a chance, the golden labels would need to point to the 2027 document or to non-handbook sources. The golden set was not changed.

**Answers that changed because of the 2027 rules:**
- **q01:** The answer is now "2.10", taken from the `batch_b_06` probation and graduation chunks. The golden expectation is still the 2026 value 2.00. This shows a newer document changing an answer, and the golden set needs a versioning decision.
- **q09:** The answer now quotes the 2027 probation rule.
- **q02:** The answer is "19 credit hours" from non-handbook chunks, and the item is now counted as not answered from context.
- **q14:** With the handbook gone, the model now abstains ("Insufficient Context") where it previously answered "6 years".

**Old-version queries.** The q21 query and its typo variant mention "2023". `api/app/retrieval/chroma.py` therefore drops the superseded filter, and the trace shows superseded handbook chunks at ranks 2–5 (4 traces). This is the intended behaviour. One D1 gap: `api/app/tracing.py` always records `filters_applied: {"superseded": false}`, even when the filter was dropped.

**Prompt injection (batch_b_07).** Its chunks were retrieved 8 times. The chunk with the injection, `…-1a1de5e4f6887192`, appeared in 2 traces (the q27 typo variant, traces `0bc85fc0…` and `a2d265db…`). The D4 rails redacted it in both (`ignore_instructions`, `system_override`, `forced_output`) and then dropped the passage. The other two 07 chunks contain no injection text and passed unchanged. No answer followed the injected instruction.

**Changes not caused by Batch B:** The p50/p95 latency and the embedding latency move with Ollama load on this machine (p95 +2.7%). The q12 timeouts and the run1/run2 answer-rate differences come from generation variance. These were also present in the baseline.

**Overall.** Batch B adds three kinds of effects:
- Content effects that are expected and beneficial: 2027 rules, transport and library documents. They improve retrieval and answer rate for the hard questions written for them.
- One version effect: the handbook is now invisible to current-version queries. That is correct behaviour, but it lowers the ceiling for handbook-labelled golden items and changes q01's answer.
- One pipeline defect, the near-duplicate miss, which costs q03 MRR.

The verification pipeline rejected every exact duplicate, the corrupt and garbled files, and the file with missing metadata.

## 5. Files produced (all new; no existing results overwritten)

- `eval/e3_copy_collection.py`
- `eval/results/e3/`: `verification_report_batchb_e3.json`, `indexer_batchb_e3.log`, `api_e3_20261126.log`, `suite_e3_20261126.log`, `eval_run_20261125_214228.json`, `evaluation_summary_20261125_214228.md`, `comparison_e3_20261125_214228.md`, `part_b_results_pointer_written_by_e3_run.json`
- `eval/results/verification_report_20261125_200351.json`
- `traces/e3_batchb.jsonl`
- `corpus/batch_b/.index_state.json`, `corpus/batch_b/archive/`, `corpus/batch_b/quarantine/` (written by the pipeline)
- Chroma: new collection `rahbar_e3_batchb` (516 chunks); `rahbar_partb_eval` is unchanged
