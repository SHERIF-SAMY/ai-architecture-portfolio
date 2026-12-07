# Mini Project 4: End-to-End RAG Chatbot — E-Commerce Policy & Refund Assistant

> Running system: e-commerce company in Saudi Arabia (PDPL, data stays in-country).
> **Pain:** ~10 support agents answer the same return, warranty and shipping questions every day.
> **Goal:** the bot answers policy questions from our own documents, with a source, and hands off when it cannot.

![Ingestion and inference paths](../diagrams/04-rag-refund-assistant.png)

Source: [`diagrams/04-rag-refund-assistant.drawio`](../diagrams/04-rag-refund-assistant.drawio). Numbers in `[brackets]` are configuration, tuned by evaluation.

## 1. Trade-off decisions

**D1. Parsing, chunking & sync**

- *Fixed window (500 chars)* is cheap but cuts a refund rule in half ("refund within 14 days… / …except electronics"). *Semantic chunking* is the most accurate but needs a model on every ingest.
- **Choice: heading/paragraph-aware chunks `[~500 tokens, 10% overlap]`, and one chunk per Q&A row for FAQ pages.** Policy manuals already have clear headings, so we get most of the accuracy without the extra model cost.
- **Sync:** every chunk carries `doc_id, version, section, lang, policy_type, updated_at`. Each run compares the file's `sha256`: changed → re-ingest only that `doc_id` and delete the old version's chunks; removed → delete by `doc_id`. Without this, the bot quotes last month's refund window.
- **Hard formats:** Arabic OCR is weak, so we first ask the policy team for the Word originals and use a commercial Arabic OCR only for true scans. Help-center pages: `[daily]` crawl plus a re-crawl webhook when a page is published.

**D2. Embedding compute & retrieval**

- Estimate: ~300 docs ≈ 20k chunks. *Single CPU* (~6 chunks/s) ≈ 55 min for a full load. *GPU* (~60/s) ≈ 6 min but costs a GPU we would mostly leave idle. *Multi-worker CPU* (`[4]` workers behind a queue) ≈ 15 min.
- **Choice: multi-worker CPU.** Daily changes are a few hundred chunks (< 1 min). Nobody waits for ingestion, so we take a slower full load over paying for a GPU. We rent a GPU only for a full re-index after a model change.
- **Consistency:** one `embedding_model` id in config, read by both paths. The Qdrant collection is named after the model (`policies_emb-v1`). A new model means a new collection, a full re-index, then a switch, so a question is never compared with vectors from another model.
- **Top-K:** retrieve `[20]`, cross-encoder rerank, send the best `[5]` to the LLM. K is tuned on a golden set of ~50 real support questions (is the right chunk inside the top-K?). We prefer a large K with reranking over sending 20 chunks of noise to the LLM.

**D3. Cost control & AI harness**

- **Short-circuit:** an intent gate (small classifier + rules) runs first. Small talk and off-topic get a fixed reply with no Vector DB or LLM call. "Where is my refund?" goes to the read-only order tool. Only policy questions pay for embedding, search and generation.
- *Prompt-only rules* are cheap but the same model that can be injected is also the one checking itself. A *bidirectional safeguard* (guard model + rules on input **and** output) adds about 100–300 ms, but it blocks injection before retrieval and scrubs PII and card numbers (PDPL) before the customer sees them.
- **Choice: both.** System-prompt rules for grounding and tone, plus input and output safeguards driven by one Admin Guardrail Config. GPT-OSS 120B was chosen because it keeps guardrails better than Llama 70B, even though Llama is stronger in Arabic. Tools are read-only and scoped to the logged-in `user_id`, so the model has no "issue refund" or "delete" tool to breach.

## 2. Feasibility & over-engineering check

- **MVP:** start as **one modular monolith** (`ingestion`, `rag`, `api` modules) plus Qdrant and object storage, with one deploy and one repo. The first thing to extract is the **ingestion/embedding worker**, once its CPU/memory profile clearly diverges from the light, latency-bound API (bulk re-index spikes should not slow live chats).
- **Pushback:** *"The bot must answer in under 1 second."* Guard in + embed + search + rerank + LLM + guard out cannot fit in a P95 of 1 s. **Alternative:** small talk and order status answer in < 300 ms (no LLM). For policy answers we stream tokens (first words in ~1.5 s, P95 full answer ≤ 4 s) and cache answers to the top FAQs for each policy version.

## 3. Bonus: Admin Guardrail Config

```yaml
tone: "Polite, short, Gulf-friendly Arabic or English (match the customer). No slang, no emojis."
grounding: "Answer ONLY from retrieved policy chunks and cite the document. If no chunk answers it, say:
  'I couldn't find this in our policies' and offer a human agent. Never guess dates, fees or amounts."
forbidden_topics: [politics, religion, competitor comparisons, legal or medical advice, discount promises]
tool_access: "Read-only order/refund status for the logged-in user_id only. No tool may create, change,
  cancel or refund anything. Write actions go to a human agent."
pii: "Mask phone, national ID, IBAN and card numbers on input and output. Never repeat them back."
```
