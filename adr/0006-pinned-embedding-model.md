# ADR-0006: Pin one embedding model and keep one Qdrant collection per model version

- **Status:** Accepted
- **Date:** 2026-12-20
- **Related principles:** P2 (grounded answers), NFR 6 (evolvability)

## Context
Two paths use embeddings: ingestion (documents → vectors) and inference (question → vector).
If they use different models, or different versions of one model, the vectors live in different "spaces".
Search still returns results, but the wrong ones, and nothing raises an error.

## Options considered
1. **Each service picks its own model in its own config:** simple, but one side can be upgraded and the other forgotten.
2. **One shared Embedding Service with one pinned model id, and a collection named after it** (`policies_emb-v1`).
3. **Upgrade the model in place** (re-embed into the same collection): no extra storage, but during the re-index
   half the collection is v1 and half is v2.

## Decision
Option 2. `embedding_model: emb-v1` is set once in config and read by both paths through the shared Embedding Service.
The Qdrant collection carries the model id in its name.

## Consequences
- A model upgrade = create `policies_emb-v2`, re-index fully, run the golden set, then switch an alias. Rollback = switch the alias back.
- During an upgrade we pay for two collections for a short time (≈ 20k chunks, small).
- The Embedding Service has a priority lane so a bulk re-index cannot starve live questions.
- The LLM model version is pinned the same way (`answer-large → gpt-oss-120b@<version>`, see ADR-0007).
