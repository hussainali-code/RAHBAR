# Part C1 comparison report

- Baseline: `eval\results\eval_run_20261123_184859_judge_audit.json`
- Candidate (smoke): `eval\results\eval_run_20261123_184859_judge_audit.json`
- Baseline generated: `2026-11-23T18:48:58.561769+00:00`
- Candidate generated: `2026-11-23T18:48:58.561769+00:00`

| Level | Metric | Baseline 1 | Baseline 2 | Candidate 1 | Candidate 2 | Mean delta |
|---|---|---:|---:|---:|---:|---:|
| module | `mean_paraphrase_similarity` | 0.8164 | 0.8164 | 0.8164 | 0.8164 | 0.0000 |
| module | `mean_unrelated_similarity` | 0.4357 | 0.4357 | 0.4357 | 0.4357 | 0.0000 |
| module | `semantic_separation_gap` | 0.3807 | 0.3807 | 0.3807 | 0.3807 | 0.0000 |
| module | `embedding_latency_mean_ms` | 691.4900 | 1538.4800 | 691.4900 | 1538.4800 | 0.0000 |
| module | `embedding_latency_p95_ms` | 818.1000 | 1753.0200 | 818.1000 | 1753.0200 | 0.0000 |
| module | `determinism_max_abs_difference` | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| component | `recall_at_3` | 0.1364 | 0.1364 | 0.1364 | 0.1364 | 0.0000 |
| component | `recall_at_5` | 0.1364 | 0.1364 | 0.1364 | 0.1364 | 0.0000 |
| component | `mrr` | 0.0682 | 0.0682 | 0.0682 | 0.0682 | 0.0000 |
| component | `ndcg_at_5` | 0.0860 | 0.0860 | 0.0860 | 0.0860 | 0.0000 |
| noise | `recall_at_3_delta` | -0.0455 | -0.0455 | -0.0455 | -0.0455 | 0.0000 |
| noise | `recall_at_5_delta` | -0.0455 | -0.0455 | -0.0455 | -0.0455 | 0.0000 |
| noise | `mrr_delta` | -0.0227 | -0.0227 | -0.0227 | -0.0227 | 0.0000 |
| noise | `ndcg_at_5_delta` | -0.0287 | -0.0287 | -0.0287 | -0.0287 | 0.0000 |
| e2e | `abstention_correctness` | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.0000 |
| e2e | `answer_rate_answerable` | 0.2727 | 0.3636 | 0.2727 | 0.3636 | 0.0000 |
| e2e | `citation_validity` | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.0000 |
| e2e | `faithfulness_llm_judge_rate` | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| e2e | `lexical_groundedness` | 0.3133 | 0.1959 | 0.3133 | 0.1959 | 0.0000 |
| e2e | `latency_p50_ms` | 38287.7400 | 36481.3700 | 38287.7400 | 36481.3700 | 0.0000 |
| e2e | `latency_p95_ms` | 91727.2500 | 112970.8600 | 91727.2500 | 112970.8600 | 0.0000 |
| judge | `agreement` | 0.3846 | 0.3846 | 0.3846 | 0.3846 | 0.0000 |

## Interpretation

Worst-run recall@5 changed by +0.0000 (0.1364 to 0.1364).
Worst-run p95 latency changed by +0.00 ms (112970.86 to 112970.86).
The candidate preserves retrieval within the 2-point gate; latency did not improve in the worst run.
