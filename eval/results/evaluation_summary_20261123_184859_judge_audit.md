# Part B evaluation summary

- Generated: `2026-11-23T18:48:58.561769+00:00`
- Golden set: `D:\FAST UNIVERSITY\semester 5\SCD\Assig_2\eval\golden.jsonl`
- Repetitions: 2

| Level | Metric | Run 1 | Run 2 | Delta |
|---|---|---:|---:|---:|
| component | `component.mrr` | 0.0682 | 0.0682 | 0.0000 |
| component | `component.ndcg_at_5` | 0.0860 | 0.0860 | 0.0000 |
| component | `component.recall_at_3` | 0.1364 | 0.1364 | 0.0000 |
| component | `component.recall_at_5` | 0.1364 | 0.1364 | 0.0000 |
| e2e | `e2e.abstention_correctness` | 1.0000 | 1.0000 | 0.0000 |
| e2e | `e2e.answer_rate_answerable` | 0.2727 | 0.3636 | 0.0909 |
| e2e | `e2e.citation_validity` | 1.0000 | 1.0000 | 0.0000 |
| e2e | `e2e.faithfulness_llm_judge_rate` | 0.0000 | 0.0000 | 0.0000 |
| e2e | `e2e.latency_p50_ms` | 38287.7400 | 36481.3700 | 1806.3700 |
| e2e | `e2e.latency_p95_ms` | 91727.2500 | 112970.8600 | 21243.6100 |
| e2e | `e2e.lexical_groundedness` | 0.3133 | 0.1959 | 0.1174 |
| judge | `judge.agreement` | 0.3846 | 0.3846 | 0.0000 |
| module | `module.determinism_max_abs_difference` | 0.0000 | 0.0000 | 0.0000 |
| module | `module.embedding_latency_mean_ms` | 691.4900 | 1538.4800 | 846.9900 |
| module | `module.embedding_latency_p95_ms` | 818.1000 | 1753.0200 | 934.9200 |
| module | `module.mean_paraphrase_similarity` | 0.8164 | 0.8164 | 0.0000 |
| module | `module.mean_unrelated_similarity` | 0.4357 | 0.4357 | 0.0000 |
| module | `module.semantic_separation_gap` | 0.3807 | 0.3807 | 0.0000 |
| noise | `noise.mrr_delta` | -0.0227 | -0.0227 | 0.0000 |
| noise | `noise.ndcg_at_5_delta` | -0.0287 | -0.0287 | 0.0000 |
| noise | `noise.recall_at_3_delta` | -0.0455 | -0.0455 | 0.0000 |
| noise | `noise.recall_at_5_delta` | -0.0455 | -0.0455 | 0.0000 |

Judge agreement status: `ok`

Typo injection uses a fixed seed and the judge uses temperature=0; remaining variation comes from live model decoding and service scheduling across the two full repetitions.
