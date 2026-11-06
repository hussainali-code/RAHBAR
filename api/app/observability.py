"""Prometheus instruments shared by request handling and provider adapters."""

from prometheus_client import Counter, Histogram

REQUESTS = Counter("rahbar_requests_total", "HTTP requests", ["path", "status"])
LATENCY = Histogram(
    "rahbar_request_seconds",
    "HTTP request latency",
    ["path"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 30, 60),
)
RETRIEVAL_LATENCY = Histogram("rahbar_retrieval_seconds", "Retrieval latency")
GENERATION_LATENCY = Histogram("rahbar_generation_seconds", "Generation latency")
CACHE_LOOKUPS = Counter("rahbar_cache_lookups_total", "Semantic cache lookups")
CACHE_HITS = Counter("rahbar_cache_hits_total", "Semantic cache hits")
ABSTENTIONS = Counter(
    "rahbar_abstentions_total",
    "Answers declined for insufficient evidence",
)
FALLBACKS = Counter("rahbar_fallbacks_total", "Safe fallback responses")
LLM_TOKENS = Counter(
    "rahbar_llm_tokens_total",
    "Provider-reported prompt and completion tokens",
    ["provider", "direction"],
)
