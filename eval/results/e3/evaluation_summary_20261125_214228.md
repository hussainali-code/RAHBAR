# Part B evaluation summary

- Generated: `2026-11-25T21:42:27.891494+00:00`
- Golden set: `D:\FAST UNIVERSITY\semester 5\SCD\Assig_2\eval\golden.jsonl`
- Repetitions: 2

| Level | Metric | Run 1 | Run 2 | Delta |
|---|---|---:|---:|---:|
| component | `component.mrr` | 0.2174 | 0.2174 | 0.0000 |
| component | `component.ndcg_at_5` | 0.1930 | 0.1930 | 0.0000 |
| component | `component.recall_at_3` | 0.2045 | 0.2045 | 0.0000 |
| component | `component.recall_at_5` | 0.2500 | 0.2500 | 0.0000 |
| e2e | `e2e.abstention_correctness` | 1.0000 | 1.0000 | 0.0000 |
| e2e | `e2e.answer_rate_answerable` | 0.4545 | 0.4091 | 0.0455 |
| e2e | `e2e.citation_validity` | 1.0000 | 1.0000 | 0.0000 |
| e2e | `e2e.faithfulness_llm_judge_rate` | 0.2000 | 0.2222 | 0.0222 |
| e2e | `e2e.latency_p50_ms` | 46565.3900 | 32102.5300 | 14462.8600 |
| e2e | `e2e.latency_p95_ms` | 89220.1000 | 116026.7300 | 26806.6300 |
| e2e | `e2e.lexical_groundedness` | 0.3411 | 0.2623 | 0.0788 |
| module | `module.determinism_max_abs_difference` | 0.0000 | 0.0000 | 0.0000 |
| module | `module.embedding_latency_mean_ms` | 520.4700 | 638.4400 | 117.9700 |
| module | `module.embedding_latency_p95_ms` | 666.0600 | 799.6300 | 133.5700 |
| module | `module.mean_paraphrase_similarity` | 0.8164 | 0.8164 | 0.0000 |
| module | `module.mean_unrelated_similarity` | 0.4357 | 0.4357 | 0.0000 |
| module | `module.semantic_separation_gap` | 0.3807 | 0.3807 | 0.0000 |
| noise | `noise.mrr_delta` | -0.0280 | -0.0280 | 0.0000 |
| noise | `noise.ndcg_at_5_delta` | -0.0191 | -0.0191 | 0.0000 |
| noise | `noise.recall_at_3_delta` | 0.0227 | 0.0227 | 0.0000 |
| noise | `noise.recall_at_5_delta` | -0.0227 | -0.0227 | 0.0000 |

Judge agreement status: `insufficient_labels`

Typo injection uses a fixed seed and the judge uses temperature=0; remaining variation comes from live model decoding and service scheduling across the two full repetitions.
