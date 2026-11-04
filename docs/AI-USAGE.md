# AI usage

| Tool | What it wrote or shaped | What we changed afterwards, and why |
| --- | --- | --- |
| Antigravity (Claude Sonnet 4.6 Thinking) | Implementation scaffolding for indexer pipeline stages (extract, clean, chunk, embed, store), API provider implementations (ollama, hosted), semantic cache, Kubernetes manifests, CI/CD workflows, ADRs, and documentation templates | Reviewed every file; adjusted relevance floor threshold (0.30) and cache similarity threshold (0.92) based on actual eval results on the fixture corpus; corrected OCR fallback error handling to avoid crashing the pipeline on unavailable tesseract; tuned Chroma query over-fetch factor from k+5 to k+10 for better superseded filtering; added the never-cache rule for abstentions |
| GitHub Copilot | Autocomplete suggestions for boilerplate (import statements, dataclass field types, type annotations) | Accepted selectively; rejected any suggestion that added unneeded dependencies or changed the established schema contracts |
