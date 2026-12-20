# ADR-0007: Call LLMs through a gateway with model aliases

- **Status:** Accepted
- **Date:** 2026-12-20
- **Related principles:** P1 (in-country models), P4 (simplest thing), NFR 3 (availability), NFR 6 (evolvability)

## Context
The assistant uses two model roles: a small model for intent, query rewriting and safety checks,
and a large model for the final answer. On Day 1 the only in-country option we can afford is Groq's KSA region
(GPT-OSS 20B and 120B). Later we may need a self-hosted fallback (Qwen on vLLM) or another vendor.

## Options considered
1. **Call the Groq SDK directly from each service:** fastest to build, but every vendor change touches every caller,
   and there is no single place to add failover, logging or cost limits.
2. **LLM Gateway with aliases** (`guard-small`, `answer-large`) and one adapter per provider.
3. **Buy a managed multi-provider gateway:** more features, but another vendor, and data may leave the country.

## Decision
Option 2, built as a thin internal module on Day 1 (one adapter: Groq KSA).
Callers ask for an alias, never a vendor. The gateway owns: version pinning, timeouts, retries, token logging to Langfuse,
per-user rate limits, and failover.

## Consequences
- Adding Qwen later = one new adapter + config; no change in the RAG or Ingestion code.
- Failover is health check → Grafana alarm → switch alias (MP5). Without a fallback provider on Day 1,
  failover means the fixed rule-based reply + human handoff.
- The gateway is also the hook for agent tool-calling in Round 2 (Section E).
