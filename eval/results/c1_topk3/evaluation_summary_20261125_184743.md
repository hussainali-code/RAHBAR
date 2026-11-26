# Part B evaluation summary

- Generated: `2026-11-25T18:47:43.508993+00:00`
- Golden set: `D:\FAST UNIVERSITY\semester 5\SCD\Assig_2\eval\golden.jsonl`
- Repetitions: 2

| Level | Metric | Run 1 | Run 2 | Delta |
|---|---|---:|---:|---:|
| component | `component.mrr` | 0.0682 | 0.0682 | 0.0000 |
| component | `component.ndcg_at_5` | 0.0860 | 0.0860 | 0.0000 |
| component | `component.recall_at_3` | 0.1364 | 0.1364 | 0.0000 |
| component | `component.recall_at_5` | 0.1364 | 0.1364 | 0.0000 |
| e2e | `e2e.abstention_correctness` | 1.0000 | 1.0000 | 0.0000 |
| e2e | `e2e.answer_rate_answerable` | 0.2727 | 0.2727 | 0.0000 |
| e2e | `e2e.citation_validity` | 1.0000 | 1.0000 | 0.0000 |
| e2e | `e2e.faithfulness_llm_judge_rate` | 0.0000 | 0.0000 | 0.0000 |
| e2e | `e2e.latency_p50_ms` | 27492.9000 | 25230.2500 | 2262.6500 |
| e2e | `e2e.latency_p95_ms` | 96621.4500 | 98881.6700 | 2260.2200 |
| e2e | `e2e.lexical_groundedness` | 0.2124 | 0.1796 | 0.0328 |
| module | `module.determinism_max_abs_difference` | 0.0000 | 0.0000 | 0.0000 |
| module | `module.embedding_latency_mean_ms` | 587.9800 | 739.2700 | 151.2900 |
| module | `module.embedding_latency_p95_ms` | 713.4900 | 942.7700 | 229.2800 |
| module | `module.mean_paraphrase_similarity` | 0.8164 | 0.8164 | 0.0000 |
| module | `module.mean_unrelated_similarity` | 0.4357 | 0.4357 | 0.0000 |
| module | `module.semantic_separation_gap` | 0.3807 | 0.3807 | 0.0000 |
| noise | `noise.mrr_delta` | -0.0227 | -0.0227 | 0.0000 |
| noise | `noise.ndcg_at_5_delta` | -0.0287 | -0.0287 | 0.0000 |
| noise | `noise.recall_at_3_delta` | -0.0455 | -0.0455 | 0.0000 |
| noise | `noise.recall_at_5_delta` | -0.0455 | -0.0455 | 0.0000 |

Judge agreement status: `insufficient_labels`

Typo injection uses a fixed seed and the judge uses temperature=0; remaining variation comes from live model decoding and service scheduling across the two full repetitions.
