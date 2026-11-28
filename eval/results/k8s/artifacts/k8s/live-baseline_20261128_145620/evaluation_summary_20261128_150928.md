# Part B evaluation summary

- Generated: `2026-11-28T15:09:28.727778+00:00`
- Golden set: `/app/eval/golden.jsonl`
- Repetitions: 2

| Level | Metric | Run 1 | Run 2 | Delta |
|---|---|---:|---:|---:|
| component | `component.mrr` | 0.0682 | 0.0682 | 0.0000 |
| component | `component.ndcg_at_5` | 0.0860 | 0.0860 | 0.0000 |
| component | `component.recall_at_3` | 0.1364 | 0.1364 | 0.0000 |
| component | `component.recall_at_5` | 0.1364 | 0.1364 | 0.0000 |
| e2e | `e2e.abstention_correctness` | 1.0000 | 1.0000 | 0.0000 |
| e2e | `e2e.answer_rate_answerable` | 0.3636 | 0.4545 | 0.0909 |
| e2e | `e2e.citation_validity` | 1.0000 | 1.0000 | 0.0000 |
| e2e | `e2e.faithfulness_llm_judge_rate` | 0.0000 | 0.0000 | 0.0000 |
| e2e | `e2e.latency_p50_ms` | 5389.4700 | 6300.5600 | 911.0900 |
| e2e | `e2e.latency_p95_ms` | 15786.7100 | 13946.4000 | 1840.3100 |
| e2e | `e2e.lexical_groundedness` | 0.4343 | 0.4197 | 0.0147 |
| module | `module.determinism_max_abs_difference` | 0.0000 | 0.0000 | 0.0000 |
| module | `module.embedding_latency_mean_ms` | 42.0200 | 38.7500 | 3.2700 |
| module | `module.embedding_latency_p95_ms` | 36.0400 | 62.5100 | 26.4700 |
| module | `module.mean_paraphrase_similarity` | 0.8164 | 0.8164 | 0.0000 |
| module | `module.mean_unrelated_similarity` | 0.4358 | 0.4358 | 0.0000 |
| module | `module.semantic_separation_gap` | 0.3807 | 0.3807 | 0.0000 |
| noise | `noise.mrr_delta` | -0.0227 | -0.0227 | 0.0000 |
| noise | `noise.ndcg_at_5_delta` | -0.0287 | -0.0287 | 0.0000 |
| noise | `noise.recall_at_3_delta` | -0.0455 | -0.0455 | 0.0000 |
| noise | `noise.recall_at_5_delta` | -0.0455 | -0.0455 | 0.0000 |

Judge agreement status: `insufficient_labels`

Typo injection uses a fixed seed and the judge uses temperature=0; remaining variation comes from live model decoding and service scheduling across the two full repetitions.
