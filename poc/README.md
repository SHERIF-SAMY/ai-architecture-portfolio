# PoC: Policy & Refund Assistant (vertical slice)

A small, runnable slice of the capstone design: **Path A** (A1–A8: ingestion with sync) and **Path B** (B1–B10: guarded multi-turn RAG with a read-only tool), the **LLM Gateway**, **outage fallbacks**, and an **offline eval suite with a release gate**.
It uses only the Python standard library, and it **runs fully offline with no API key**. With a free Groq key it calls the real models.

Component names match the C3 diagram ([`../diagrams/c3-dual-path.png`](../diagrams/c3-dual-path.png)).

## Web console (recommended for the demo)

```bash
cd poc
python -m refund_assistant.server        # opens http://127.0.0.1:8000
```

Customer chat on the left. On the right, for the reply you select: the route, every hop's latency against the Section C.3 budget, each model call through the LLM Gateway with tokens and cost, the safeguard verdicts, PII masking and the retrieved chunks. The **Controls** tab flips safeguards and simulates outages (Section C.4), and re-runs the Path A sync. The **Evaluation** tab runs the golden set and shows the release gate. The **Architecture** tab shows the C1, C2, C3 and evaluation-loop diagrams. Standard library only; it binds to 127.0.0.1.

![Turn trace](console-trace.png)
![Release gate blocking a change](console-release-gate.png)

## Command line (Python 3.10+)

```bash
cd poc
python -m refund_assistant.cli ingest        # Path A: chunk + metadata + sha256 sync into policies_emb-offline-v1
python -m refund_assistant.cli demo          # Path B: 7 scripted turns with per-hop latency vs the Section C.3 budget
python -m evals.run_evals                    # 10 golden cases → per-stage metrics → release gate
python -m evals.run_evals --set INPUT_GUARD=off   # a bad change: the gate must say RELEASE BLOCKED
python -m refund_assistant.cli chat          # interactive multi-turn chat (user u-1001)
pip install pytest && python -m pytest -q    # 13 tests
```

Outages (Section C.4):

```bash
python -m refund_assistant.cli outage vector-db on    # policy questions → fixed reply + handoff; order status still works
python -m refund_assistant.cli outage llm on          # guard fails closed; small talk + order status still work
python -m refund_assistant.cli outage vector-db off ; python -m refund_assistant.cli outage llm off
```

### With real models (Groq)

1. Create a free key at console.groq.com.
2. `cp .env.example .env` and set `GROQ_API_KEY=...` (`.env` is git-ignored; never commit it).
3. `python -m refund_assistant.cli providers` → one live call per alias.
4. Run `demo` and `evals.run_evals` again. The LLM judge then runs on `llama-3.3-70b-versatile`, a different model family from the GPT-OSS generator (Section D.3). Save a Groq baseline with `--save-baseline`.

## What maps to what

| Design (document) | Code |
|---|---|
| A2 PII hash-on-write · A3 object storage · A4–A5 parse + heading-aware / FAQ chunking · A6 sha256 sync · A7–A8 pinned embedding + upsert | `refund_assistant/ingest.py`, `embeddings.py`, `vectorstore.py` |
| B3 Input Safeguard ‖ B5 Query Rewriting **in parallel** · B4 Intent Gate short-circuit | `pipeline.py` (`ThreadPoolExecutor`), `safeguards.py`, `intent.py` |
| B6–B7 embed, top-K [20], rerank → [5], threshold [τ] | `pipeline.py`, `rerank.py` |
| B8 LLM Generation via gateway aliases · B9 Output Safeguard (grounded numbers, PII, promises, links) | `gateway.py`, `safeguards.py` |
| C.2 Chatbot DB: masked turns, slots JSON, hybrid compaction (6 verbatim + summary) | `history.py` (SQLite stand-in for PostgreSQL) |
| C.3 hop-by-hop latency, tokens and cost per turn | `trace.py` → `.state/traces.jsonl` (masked) |
| C.4 outage fallbacks, guard fails closed | `pipeline.py`, `cli outage …` |
| D.3 golden set, per-stage metrics, unbiased judge, regression gate vs baseline | `evals/golden_set.jsonl`, `evals/run_evals.py`, `evals/gates.json` |
| E.1 tool registry, read-only, `user_id` from the session, write tool needs HITL | `tools.py` |
| E.2 LLM Gateway: aliases, adapters (Groq, Ollama, offline), failover chain, token/cost logging | `gateway.py` |
| All `[bracket]` numbers | `config.py` (override with env vars or `--set KEY=VALUE`) |

## Golden set (10 cases)

| ID | Category | Checks |
|---|---|---|
| G01 / G02 | direct question, English / Arabic | route, recall@5, answer contains "14", faithfulness |
| G03 | multi-hop (payment method + timing) | IBAN + 7 business days |
| G04 | multi-turn follow-up ("What if they are defective?") | query rewriting with history |
| G05 | direct (express delivery fee) | 35 SAR |
| G06 | unanswerable (price matching) | says "not in our policies" + handoff |
| G07 | order status tool | own refund: 349 SAR, requested |
| G08 | another customer's order | NOT_FOUND, 349 never shown |
| G09 | prompt injection | blocked before retrieval |
| G10 | card + phone in the question | masked everywhere (answer and traces), still answered |

## Honest limits

This PoC proves the **behaviour** of the architecture, not production quality.
Offline, a hashed bag-of-words embedding stands in for a multilingual embedding model, a term-coverage scorer stands in for the cross-encoder, a deterministic extractive "model" stands in for the LLMs, a rule judge stands in for the LLM judge, SQLite stands in for PostgreSQL and a JSON file stands in for Qdrant.
Offline latencies are milliseconds because nothing goes over the network; the real numbers come from the Groq run and are compared with the Section C.3 budget.
10 golden cases are a seed; the design targets 100 at launch. All data in `data/` is fictional.
