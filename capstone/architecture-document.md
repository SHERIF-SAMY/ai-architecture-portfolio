# Capstone: Enterprise AI Architecture for E-Commerce Personalization & Policy Assistant

> **Course:** AI Architecture Design (MLOps MENA Academy), Eng. Sameh Amin · **Author:** Sherif · **Version:** 0.1 (draft)
> **Domain:** E-Commerce & Marketing Automation (default). Company sells online in Saudi Arabia, so PDPL and data residency apply.
> This document unifies Mini Projects 1, 2, 4 and 5. Numbers in `[brackets]` are configuration, tuned by evaluation, not fixed design.

---

## Section A: Framing, Governance & ADRs

### A.1 Problem and scope

**What hurts today**

1. **Support is flooded with repeat policy questions.** About 10 support agents answer the same return, warranty and shipping questions every day. Customers wait, and CSAT suffers.
2. **Checkout is generic.** Every customer sees the same cart page. We miss easy add-on sales (a case with a phone) that Amazon and Noon already capture.

**Two flagship use cases in scope**

| # | Use case | AI type | Path | Source |
|---|---|---|---|---|
| UC1 | "Frequently bought together" at checkout | Classical ML (co-purchase), precomputed | Batch (offline) + key lookup (online) | [MP2](../docs/mini-project-2-fbt-flow.md) |
| UC2 | Multi-turn Policy & Refund Assistant (Arabic + English) | GenAI (RAG) + read-only order tool | Ingestion (offline) + inference (online) | [MP4](../docs/mini-project-4-rag-chatbot.md), [MP5](../docs/mini-project-5-deployment-context.md) |

**Non-goals for this phase**

- No AI **write actions**: the bot never issues, cancels or changes a refund or an order. Those go to a human agent.
- No autonomous campaign agent. Section E only prepares the hooks for it (Round 2).
- No model training or fine-tuning of our own LLM (see [ADR-0005](../adr/0005-rag-over-fine-tuning.md)).
- No GPU cluster on Day 1 (see Section B, Day-1 check).

### A.2 Business goals

Each goal has a baseline, a target and a way to prove that *our system* caused the change (principle P3).

| # | Goal | Baseline | Target (6 months) | How we measure and attribute |
|---|---|---|---|---|
| G1 | Raise customer satisfaction (CSAT) | 60% | 80% | Post-chat and post-order rating + sentiment on text feedback (Feedback Service) |
| G2 | Deflect repeat policy questions from human agents | 0% (all human) | [40%] of policy chats resolved with no handoff | Chats closed without handoff **and** rated ≥ 4/5; weekly sample checked by the support lead |
| G3 | Grow basket size at checkout | Attach rate measured in a 2-week pre-launch window | +[5%] relative attach rate | A/B test: widget on vs. off, 50/50 split by `user_id` |
| G4 | Keep AI cost predictable | n/a | ≤ [$0.01] per chat on average | Token usage per chat from LLM Gateway logs (Langfuse) |

> Baselines marked `[ ]` are assumptions until the business shares real numbers. The method stays the same.

### A.3 Non-functional requirements (ranked)

The order matters. **When two NFRs conflict, the higher one wins.** The "wins over" column shows a real conflict we already hit.

| Rank | NFR | Target | Wins over (example) |
|---|---|---|---|
| 1 | **Compliance & data residency (PDPL)** | All personal data, *and the models that see it*, stay in KSA. 0 PII in logs or prompts sent outside. | Quality: Llama 70B is better in Arabic, but only in-country providers are allowed ([ADR-0002](../adr/0002-llm-hosting-for-campaigns.md)). |
| 2 | **Safety & groundedness** | Faithfulness ≥ [0.90] on the golden set. 0 invented fees, dates or refund promises. 100% of answers cite a policy chunk or hand off. | Latency: input + output safeguards add ~100–300 ms, and we keep them ([ADR-0008](../adr/0008-bidirectional-safeguards.md)). |
| 3 | **Availability with graceful degradation** | 99.8% monthly. If the vector DB or the LLM is down, the customer still gets a useful fixed reply + handoff, never an error page. | Cost: we pay for health checks and a fallback path before we pay for extra features. |
| 4 | **Latency** | UC1: P95 ≤ 500 ms at 1,000 RPS (checkout page). UC2: first token ≤ [1.5 s], full answer P95 ≤ 4 s; small talk and order status < 300 ms. | Cost: we stream tokens and cache top FAQs instead of buying a bigger GPU. |
| 5 | **Cost efficiency** | G4 above. Batch where freshness allows (P5). | Evolvability: one provider on Day 1, even though two would be more flexible. |
| 6 | **Evolvability** | Swap an LLM or embedding model with config + one re-index, no code change in callers. | — |

### A.4 Architecture principles

Five principles, each tied to a goal or NFR. Every ADR names the principle it serves.

| # | Principle | Serves | What it means in practice |
|---|---|---|---|
| P1 | **Personal data and the models that read it stay in-country** | NFR 1 | Storage, DR, embeddings and LLM calls with personal data run in KSA. PII is masked on write by the data pipeline, before ingestion ([MP5](../docs/mini-project-5-deployment-context.md)). |
| P2 | **Every AI answer is guarded in both directions and grounded in a source** | G1, NFR 2 | Input safeguard (injection, PII) → retrieval → LLM → output safeguard (PII, policy, grounding). No source, no answer: hand off instead. |
| P3 | **Measure before and after launch** | G1–G3 | No release without a baseline, a golden-set eval that passes the release gate (Section D) and an A/B or shadow plan. |
| P4 | **Build the simplest thing that meets the NFRs, and name the trigger to grow** | G4, NFR 5 | Modular monolith first; batch before streaming; every deferred component has a written trigger ([ADR-0009](../adr/0009-modular-monolith-day-one.md)). |
| P5 | **AI reads, humans act** | NFR 2 | Tools are read-only and scoped to the logged-in `user_id`. Anything that moves money or reaches many customers needs human approval (Section E). |

> Changes since MP1: "freshness matched to need" is now part of P4 (it is one case of "simplest thing"), and "human approval for agent actions" became P5, widened to cover tools.

### A.5 Architecture Decision Records

Full records are in [`adr/`](../adr/). Each one lists the options we rejected and why.

| ADR | Decision | Principle | Use case |
|---|---|---|---|
| [0001](../adr/0001-abandoned-cart-detection.md) | Abandoned carts by a 15-min batch job, not streaming | P4 | Marketing |
| [0002](../adr/0002-llm-hosting-for-campaigns.md) | Route LLM calls by data classification; fail-safe to in-country | P1 | Marketing, UC2 |
| [0003](../adr/0003-agent-message-safety-check.md) | Safety check on agent messages runs inline | P2, P5 | Marketing |
| [0004](../adr/0004-fbt-precomputed-top-k.md) | FBT served from a nightly precomputed top-K list | P4 | UC1 |
| [0005](../adr/0005-rag-over-fine-tuning.md) | **RAG, not fine-tuning,** for policy answers | P2, P4 | UC2 |
| [0006](../adr/0006-pinned-embedding-model.md) | **One pinned embedding model**, one Qdrant collection per model version | P2, NFR 6 | UC2 |
| [0007](../adr/0007-llm-gateway-model-aliases.md) | **LLM Gateway with model aliases**; Groq KSA on Day 1, Qwen fallback deferred | P1, P4 | UC2 |
| [0008](../adr/0008-bidirectional-safeguards.md) | **Bidirectional safeguards** with a separate small guard model | P2 | UC2 |
| [0009](../adr/0009-modular-monolith-day-one.md) | **Modular monolith on Day 1**, ingestion worker is the first split | P4 | UC2 |

### A.6 ARB & PDPL compliance checklist

Status for the capstone design. ✅ = done in the design, 🟡 = designed but needs a business/legal owner to confirm, ⬜ = later phase.

**Architecture Review Board (ARB)**

| # | Check | Status | Evidence |
|---|---|---|---|
| 1 | Problem, baseline, target and A/B plan written | ✅ | A.2 |
| 2 | NFRs ranked, conflicts resolved by rank | ✅ | A.3 |
| 3 | Every major decision has an ADR | ✅ | A.5 |
| 4 | Guardrails on input and output of every customer-facing AI | ✅ | [ADR-0008](../adr/0008-bidirectional-safeguards.md), Section D |
| 5 | Golden-set offline eval + release gate | ✅ | Section D |
| 6 | SLOs set and load-tested in pre-prod | 🟡 | A.3 targets; load test before launch |
| 7 | Logs, metrics, traces, alerts (Prometheus, Grafana, Loki, Langfuse) | ✅ | Section D |
| 8 | Outage fallbacks defined and tested | ✅ | Section C |
| 9 | Secrets in a vault, not in code | ✅ | PoC uses `.env` (git-ignored); prod uses a vault |
| 10 | Cost estimated per month | ✅ | Section C |
| 11 | Over-engineering check done (Day 1 vs scale-up) | ✅ | Section B |

**PDPL (Saudi Personal Data Protection Law)**

| # | PDPL requirement | How the design meets it | Status |
|---|---|---|---|
| 1 | **Data stays in KSA**; transfers abroad only under the Transfer Regulations | All stores, DR site and both LLM providers in KSA (P1). Routing filter fails safe to in-country ([ADR-0002](../adr/0002-llm-hosting-for-campaigns.md)). | ✅ |
| 2 | **Purpose limitation & minimisation** | The bot only sees the logged-in customer's own orders, through a read-only tool. Policy documents hold no customer data. | ✅ |
| 3 | **Masking / pseudonymisation** | PII hashed on write by the Airflow DAG; input/output safeguards mask phone, national ID, IBAN and card numbers in chat. | ✅ |
| 4 | **Notice & lawful basis** | Chat banner: "You are talking to an AI assistant. Chats are stored for [90] days to improve the service." | 🟡 legal to approve wording |
| 5 | **Data subject rights** (access, correct, delete) | Chat history keyed by `user_id`; one API to export or delete a customer's chats. Answer within the legal deadline. | 🟡 |
| 6 | **Retention** | Chat turns [90] days, then deleted; aggregated eval metrics kept without PII. | 🟡 |
| 7 | **Breach notification** (to SDAIA within 72 hours) | Security incident runbook; alerts on unusual data access; audit log on every tool call. | 🟡 runbook owner |
| 8 | **Records of processing & DPIA** for high-risk processing | This document + ADRs act as the processing record; DPIA run before launch with the DPO. | ⬜ |

---

## Section B: End-to-End Architecture & C4 Diagrams

*To do: C1 Context, C2 Service Deployment, C3 Dual-Path, Day-1 over-engineering check.*

## Section C: Data, Context Engineering & Capacity Sizing

*To do.*

## Section D: Security, Evaluations & Feedback Loop

*To do.*

## Section E: Agentic-Ready Extension Hooks

*To do.*
