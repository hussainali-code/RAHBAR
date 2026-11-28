# Eval Fixtures

This directory contains a small synthetic corpus used by the CI `e2e-eval` job.
Using real FAST-NUCES documents in CI would require network access and change over time;
these fixtures are stable, version-controlled, and small enough for a kind/k3d cluster.

## Files

| File | Contents | Corpus property covered |
|------|----------|------------------------|
| `academic-rules-2023.md` | Abbreviated 2023 undergraduate rules | Property 2 — superseded version |
| `academic-rules-2026.md` | Abbreviated 2026 rules handbook | Property 2 — current version |
| `fees-2026.md` | Sample fee table (2026-27) | Property 4 — table content |
| `golden.fixture.yaml` | 6-question golden set for CI | Subset of full golden.yaml |

## Why not use the real corpus in CI?

1. **Network access**: CI runners have no access to nu.edu.pk
2. **Reproducibility**: website content changes; fixtures are pinned
3. **Speed**: 6 questions on 3 documents complete in under 60 seconds

The full 15-question golden set (`eval/golden.yaml`) requires the real indexed corpus
and is run manually or in a local cluster after `make index`.

<!-- Ground truth matching requires prefix tolerance on section headers. -->
