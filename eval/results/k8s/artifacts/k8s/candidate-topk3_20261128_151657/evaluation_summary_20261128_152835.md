# Part B evaluation summary

- Generated: `2026-11-28T15:28:35.464583+00:00`
- Golden set: `/app/eval/golden.jsonl`
- Repetitions: 2

| Level | Metric | Run 1 | Run 2 | Delta |
|---|---|---:|---:|---:|
| component | `component.mrr` | 0.0682 | 0.0682 | 0.0000 |
| component | `component.ndcg_at_5` | 0.0860 | 0.0860 | 0.0000 |
| component | `component.recall_at_3` | 0.1364 | 0.1364 | 0.0000 |
| component | `component.recall_at_5` | 0.1364 | 0.1364 | 0.0000 |
| e2e | `e2e.abstention_correctness` | 1.0000 | 1.0000 | 0.0000 |
| e2e | `e2e.answer_rate_answerable` | 0.3182 | 0.3636 | 0.0455 |
| e2e | `e2e.citation_validity` | 1.0000 | 1.0000 | 0.0000 |
| e2e | `e2e.faithfulness_llm_judge_rate` | 0.1429 | 0.1250 | 0.0179 |
| e2e | `e2e.latency_p50_ms` | 5964.4600 | 4790.2700 | 1174.1900 |
| e2e | `e2e.latency_p95_ms` | 17703.2300 | 15897.2900 | 1805.9400 |
| e2e | `e2e.lexical_groundedness` | 0.3526 | 0.3045 | 0.0482 |
| module | `module.determinism_max_abs_difference` | 0.0000 | 0.0000 | 0.0000 |
| module | `module.embedding_latency_mean_ms` | 34.5200 | 33.2900 | 1.2300 |
| module | `module.embedding_latency_p95_ms` | 45.8000 | 42.8100 | 2.9900 |
| module | `module.mean_paraphrase_similarity` | 0.8164 | 0.8164 | 0.0000 |
| module | `module.mean_unrelated_similarity` | 0.4358 | 0.4358 | 0.0000 |
| module | `module.semantic_separation_gap` | 0.3807 | 0.3807 | 0.0000 |
| noise | `noise.mrr_delta` | -0.0227 | -0.0227 | 0.0000 |
| noise | `noise.ndcg_at_5_delta` | -0.0287 | -0.0287 | 0.0000 |
| noise | `noise.recall_at_3_delta` | -0.0455 | -0.0455 | 0.0000 |
| noise | `noise.recall_at_5_delta` | -0.0455 | -0.0455 | 0.0000 |

Judge agreement status: `insufficient_labels`

Typo injection uses a fixed seed and the judge uses temperature=0; remaining variation comes from live model decoding and service scheduling across the two full repetitions.
