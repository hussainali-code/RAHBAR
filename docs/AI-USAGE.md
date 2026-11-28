# AI usage

| Tool | What it wrote or shaped | What we changed afterwards, and why |
| --- | --- | --- |
| Antigravity (Claude Sonnet 4.6 Thinking) | Implementation scaffolding for indexer pipeline stages (extract, clean, chunk, embed, store), API provider implementations (ollama, hosted), semantic cache, Kubernetes manifests, CI/CD workflows, ADRs, and documentation templates | Reviewed every file; adjusted relevance floor threshold (0.30) and cache similarity threshold (0.92) based on actual eval results on the fixture corpus; corrected OCR fallback error handling to avoid crashing the pipeline on unavailable tesseract; tuned Chroma query over-fetch factor from k+5 to k+10 for better superseded filtering; added the never-cache rule for abstentions |
| GitHub Copilot | Autocomplete suggestions for boilerplate (import statements, dataclass field types, type annotations) | Accepted selectively; rejected any suggestion that added unneeded dependencies or changed the established schema contracts |
| Codex (GPT-6) | Reviewed assignment requirements and repository gaps; implemented Redis PVC-backed AOF persistence, API pre-stop draining, a Chroma service-link fix, and restricted Ollama egress; configured and deployed the local Minikube cluster with host Ollama | Kept changes on `feature/rahbar-assignment-completion`; used the actual assignment models and fetched corpus; verified cluster resources and host-to-Ollama connectivity; corrected deployment issues discovered from Kubernetes events and pod logs |

## Specific examples

### Chunk overlap formula
The storage amplification formula `(stored_tokens / original_tokens) ≈ 1 + overlap/size`
was suggested by the AI and verified by counting tokens in a sample corpus run.

### Kubernetes probe wiring
The difference between liveness and readiness probe targets (`/healthz` vs `/readyz`) was
explained in a prompt response; we adapted the explanation to match our actual implementation
in `api/app/routes/health.py` and verified it against the Kubernetes documentation.

### Abstention logic
The relevance floor threshold (0.30) was chosen by us after reading the assignment description.
The AI helped structure the conditional logic in `api/app/services/answer.py` but all
threshold values were chosen by us based on golden-set behaviour.

## What we changed
All generated code was reviewed, tested against the submission checker, and adjusted where
outputs did not match the assignment spec. The engineering notes (ENGINEERING-NOTES.md) are
in our own words, referencing our actual file paths and line numbers.
