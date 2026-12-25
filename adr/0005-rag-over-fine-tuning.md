# ADR-0005: Answer policy questions with RAG, not fine-tuning

- **Status:** Accepted
- **Date:** 2026-12-20
- **Related principles:** P2 (grounded answers), P4 (simplest thing that meets the NFRs)

## Context
The Policy & Refund Assistant must answer from ~300 company policy documents (returns, warranty, shipping).
The policies change every few weeks (new refund windows, seasonal shipping rules). Every answer must cite its source,
and a wrong refund promise is costly.

## Options considered
1. **Fine-tune an LLM on the policies (LoRA):**
   - Pros: no retrieval step at runtime; can learn tone.
   - Cons: every policy change means a new training run; the model cannot show *which* document it used;
     old rules stay "remembered" after they change; needs GPUs and an MLOps pipeline we do not have.
2. **RAG (retrieve policy chunks, then generate):**
   - Pros: a policy change is a re-ingest of one document (minutes, CPU only); every answer cites a chunk;
     "not found" is easy to detect (low rerank score), so the bot can hand off instead of guessing.
   - Cons: more runtime hops (embed, search, rerank) and a vector DB to run.

## Decision
Option 2, RAG. The rule from the course: **if the data changes, retrieve it; fine-tune only for a stable skill or a rare domain.**

## Consequences
- We own an ingestion pipeline with sync by `doc_id` + `sha256` (Section C).
- Answer quality now depends on retrieval, so the golden set measures retrieval hit-rate as well as the answer (Section D).
- Fine-tuning stays an option later for *tone* or *Arabic dialect*, not for facts.
