# ADR-0009: Start as a modular monolith; split the ingestion worker first

- **Status:** Accepted
- **Date:** 2026-12-20
- **Related principles:** P4 (simplest thing, with a trigger to grow)

## Context
The assistant has three logical parts: ingestion, RAG query, and API. Traffic on Day 1 is small (~2,000 chats/day,
peak ≈ [30] queries/min). The team is small.

## Options considered
1. **Microservices from Day 1** (ingestion, embedding, RAG, guard, gateway, chat history as separate services):
   clean boundaries, but six deploys, six on-call surfaces and network hops for a team of a few people.
2. **Modular monolith:** one repo and one deploy with clear modules (`ingestion`, `rag`, `api`, `gateway`), plus Qdrant and object storage.

## Decision
Option 2. Modules talk through interfaces, not shared globals, so each one can move out later.

## Consequences
- **First split:** the ingestion/embedding worker, when a full re-index (a 15+ min CPU burst) starts to hurt chat P95.
  Embedding then becomes a shared service with a priority lane (MP5).
- Chat history lives in a `chat` schema in the existing PostgreSQL until > [50] writes/s or a different retention policy.
- Every deferred split has a trigger, recorded in the Day-1 check (Section B).
