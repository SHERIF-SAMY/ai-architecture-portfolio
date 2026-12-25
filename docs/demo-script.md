# Demo video script (3–5 minutes)

Record the terminal (and the C3 diagram in a second window). Speak in English or Arabic; keep each part short.

| Time | Show | Say (key points) |
|---|---|---|
| 0:00–0:30 | `diagrams/c3-dual-path.png` | "One AI platform for an e-commerce company in KSA. Today: the Policy & Refund Assistant, Path A offline and Path B online. Everything stays in-country." |
| 0:30–1:00 | `python -m refund_assistant.cli ingest`, then run it again | "Path A: heading-aware chunks with metadata. The second run re-embeds nothing: the sha256 sync only touches changed docs. The collection name carries the embedding model id." |
| 1:00–2:15 | `python -m refund_assistant.cli demo` | Point at: small talk short-circuits (no answer model) · cited answer · the follow-up is rewritten with history · order status by a read-only tool scoped to the user · Arabic question → Arabic answer · injection blocked before retrieval · card number masked, unanswerable → handoff. Point at the hop table: guard and rewrite run in parallel; each hop vs its budget; tokens and cost per turn. |
| 2:15–2:50 | `cli outage vector-db on` → `cli ask "How many days do I have to return a shirt?"` → `cli ask "Where is my refund for order 100045?"` → `outage vector-db off` | "Vector DB down: fixed reply and a human, no tokens wasted. Order status still works because the Intent Gate runs before retrieval." |
| 2:50–3:40 | `python -m evals.run_evals` then `python -m evals.run_evals --set INPUT_GUARD=off` | "10 golden cases, per-stage metrics, judge from a different model family. Now I remove the input guard: injection succeeds, so the gate says RELEASE BLOCKED. That runs in CI on every prompt or model change." |
| 3:40–4:15 | `pytest -q`, and the C2 diagram | "12 tests. In production the same code runs as separate workloads on Kubernetes, Groq KSA behind the LLM Gateway, Qwen fallback deferred until its trigger." |
| 4:15–4:30 | — | "Round 2 plugs agents into the tool registry and the approval queue without changing this pipeline." |

If you have a Groq key, run `providers` and `demo` once with it and mention the real first-token time against the 1,450 ms budget.
