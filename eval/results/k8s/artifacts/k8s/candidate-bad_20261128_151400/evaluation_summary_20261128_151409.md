# Part B evaluation summary

- Generated: `2026-11-28T15:14:09.818725+00:00`
- Golden set: `/app/eval/golden.jsonl`
- Repetitions: 2

| Level | Metric | Run 1 | Run 2 | Delta |
|---|---|---:|---:|---:|
| component | `component.mrr` | 0.0000 | 0.0000 | 0.0000 |
| component | `component.ndcg_at_5` | 0.0000 | 0.0000 | 0.0000 |
| component | `component.recall_at_3` | 0.0000 | 0.0000 | 0.0000 |
| component | `component.recall_at_5` | 0.0000 | 0.0000 | 0.0000 |
| e2e | `e2e.abstention_correctness` | 1.0000 | 1.0000 | 0.0000 |
| e2e | `e2e.answer_rate_answerable` | 0.0000 | 0.0000 | 0.0000 |
| e2e | `e2e.latency_p50_ms` | 40.0500 | 36.9800 | 3.0700 |
| e2e | `e2e.latency_p95_ms` | 122.7300 | 52.2800 | 70.4500 |
| e2e | `e2e.lexical_groundedness` | 0.0000 | 0.0000 | 0.0000 |
| module | `module.determinism_max_abs_difference` | 0.0000 | 0.0000 | 0.0000 |
| module | `module.embedding_latency_mean_ms` | 37.9700 | 27.6400 | 10.3300 |
| module | `module.embedding_latency_p95_ms` | 45.2600 | 35.7600 | 9.5000 |
| module | `module.mean_paraphrase_similarity` | 0.8164 | 0.8164 | 0.0000 |
| module | `module.mean_unrelated_similarity` | 0.4358 | 0.4358 | 0.0000 |
| module | `module.semantic_separation_gap` | 0.3807 | 0.3807 | 0.0000 |
| noise | `noise.mrr_delta` | 0.0000 | 0.0000 | 0.0000 |
| noise | `noise.ndcg_at_5_delta` | 0.0000 | 0.0000 | 0.0000 |
| noise | `noise.recall_at_3_delta` | 0.0000 | 0.0000 | 0.0000 |
| noise | `noise.recall_at_5_delta` | 0.0000 | 0.0000 | 0.0000 |

Judge agreement status: `insufficient_labels`

Typo injection uses a fixed seed and the judge uses temperature=0; remaining variation comes from live model decoding and service scheduling across the two full repetitions.
