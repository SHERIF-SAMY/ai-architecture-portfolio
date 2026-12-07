# Mini Project 5: Service Deployment View & Multi-Turn Context Engineering

> Builds on [Mini Project 4](mini-project-4-rag-chatbot.md): **E-Commerce Policy & Refund Assistant** (KSA, PDPL). Component names are the same as in the Mini Project 4 diagram.
> **Business numbers we asked for:** ~300 policy docs (≈ 20k chunks, a few hundred changed chunks a day), ~2,000 chats a day, peak ≈ [30] queries/min, answer SLA P95 ≤ 4 s. Numbers in `[brackets]` are config.

![Service deployment view](../diagrams/05-rag-deployment-view.png)

Source: [`diagrams/05-rag-deployment-view.drawio`](../diagrams/05-rag-deployment-view.drawio). Solid border = Day 1, thick dashed border = scale-up.

## 1. Four-perspective review

**Security (cross-functional)**

- PII is removed **upstream**. Data Engineering's Airflow DAG hashes or masks phone, national ID, IBAN and card numbers *on write*, before a file reaches Object Storage. Ingestion never sees raw PII, and an auditor checks one pipeline instead of every service. The Input/Output Safeguards are the second line, for PII that customers type into the chat.
- Chat turns are stored after the Input Safeguard has masked them. Tools are read-only and scoped to the `user_id`.
- **In-country:** the cluster, Object Storage, Qdrant, the Chatbot DB and both model providers (Groq's in-country region, our own Qwen cluster) are in KSA. The rule covers the *models*, not only the data.

**Performance**

- **Why split:** a full re-index (20k chunks, OCR + embedding) is a CPU burst that runs for 15+ minutes. Live chat needs P95 ≤ 4 s. If both run in one pod, a re-index slows every customer (Concurrency × Performance). Ingestion scales from 0 to [4] workers on queue length. The RAG Service scales from [2] to [6] replicas on P95 latency.
- **Shared Embedding Service:** both paths need it, and it must be the *same* model (`emb-v1`). With two copies, one could be upgraded and the other forgotten, and search would silently break. It has a priority lane for online queries, so a batch re-index cannot starve them.
- **VRAM budget (Qwen fallback, 1× 80 GB GPU):** weights ≈ 29.5 GB (14.7B params × 2 bytes). KV cache ≈ 2 × 48 layers × 8 KV heads × 128 dims × 2 bytes = **192 KB per token**. We cap `max_model_len` at **8k**, so one request uses ≈ 1.5 GB, and `max_num_seqs` = [16] uses ≈ 24 GB. About 54 GB plus overhead fits at `gpu_memory_utilization` 0.9. The advertised 128k context would need ≈ 24 GB *per request*, so we do not open it.

**Availability**

- **Vector DB down:** the Qdrant health check fails, and policy questions get a fixed, rule-based reply with a human handoff. No tokens are spent on an apology. Small talk and the refund-status tool still work, because the Intent Gate runs before retrieval.
- **LLM provider down:** Prometheus probes Groq through the gateway every [30 s]. After [3] failures, a Grafana alarm fires and the LLM Gateway switches its model alias to the Qwen adapter. It switches back after [10] minutes of healthy probes. Health check → alarm → failover: without the first two, the fallback is decoration.

**Evolution**

- Services call the **LLM Gateway** with a model alias (`answer-large`, `guard-small`), never a vendor. Moving from Groq to another provider means adding an adapter, with no change to the RAG or Ingestion code.
- The **Embedding Service** is a plain internal API. A future product-search or ticket-routing app can reuse it. A model upgrade is one new collection plus one re-index, not two code changes.

## 2. Multi-turn context engineering

**Chat history: Hybrid (sliding window + compaction)**

- Up to [6] turns: send them **verbatim**, with no summary. A short chat gains nothing from summarising and could lose meaning.
- Above [6] turns: the oldest turns are folded into a running **summary of at most 300 tokens**, written by GPT-OSS 20B and refreshed every [4] turns. The last [6] turns always stay verbatim.
- **Slots are kept apart from the prose** (`order_id`, `product_category`, `purchase_date`, `issue_type` in `conversations.slots` JSON). They survive every summary, and a newer value overwrites the old one.
- Hard cap: the whole prompt is ≤ [6k] tokens (see the budget box). This keeps both the cost and the KV cache predictable.

**Query rewriting & conflict handling**

- We never embed the raw transcript. GPT-OSS 20B gets the summary, slots, last turns and new message, and returns JSON: `{intent, standalone_queries[], slot_updates, conflict, clarification}`.
- *Synthesis:* "and for electronics?" becomes "return window for electronics bought online".
- *Compound:* "how do I return the shoes, and where is my phone refund?" is split into a RAG query and a call to the Order API tool.
- *Conflict:* "bought 3 days ago… actually last month" is a **slot update** handled by the tool, not by similarity search. If two turns contradict each other and the latest message does not settle it, the bot asks one clarifying question ("Do you mean the shoes or the phone?").
- Each standalone query fetches top-[20], and the cross-encoder reranks them to the top-[5]. If the best score is below [τ], the bot asks for clarification or says "not in our policies" instead of guessing.

## 3. Bonus: Day 1 vs scale-up

| Deferred on Day 1 | Day 1 instead | Trigger to add it |
|---|---|---|
| **Qwen fallback GPU cluster** (a GPU that sits idle most of the time) | Gateway with a single Groq adapter + the rule-based outage reply + human handoff | Groq misses its [99.5%] monthly availability, **or** the bot resolves > [30%] of support tickets, so an outage costs more than the GPU |
| **Separate Chatbot DB instance** | `chat` schema in the existing e-commerce PostgreSQL (the ops team already backs it up) | > [50] turn writes/s, or a chat retention policy that differs from the orders data |
