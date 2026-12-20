# ADR-0010: Drive ingestion with a scheduled Airflow DAG, in batches

- **Status:** Accepted
- **Date:** 2026-12-20
- **Related principles:** P4 (simplest thing), NFR 3 (availability)

## Context
Sessions 4 and 5 drew *what* the ingestion pipeline does. Nothing said *what makes it run*.
Policies change a few times a week (a few hundred chunks a day); a full re-index happens only after a model change.
Nobody waits for ingestion: a new refund rule must be live within about an hour, not within seconds.

## Options considered
1. **Cron job on the ingestion pod:** simplest, but it lives and dies with that machine; a failed run is silent and cannot be replayed.
2. **Event-driven** (start a job for every uploaded file): fastest freshness, but one job per file, no batching, and a burst of uploads becomes a burst of jobs. Speed that nobody needs.
3. **Airflow DAG on the existing Data Engineering cluster:** `policy_ingest` runs every [hour], picks all `doc_id`s whose `sha256` changed, and processes them in batches of [10]. Failed steps are visible and can be retried alone.
4. **Durable execution (Temporal):** survives a crash in the middle of a 1,000-page file, but it is a new platform for the team to run.

## Decision
Option 3. Airflow is the orchestrator for the whole batch lane (`pii_hash_on_write`, `policy_ingest`, `fbt_nightly`, `eval_nightly`).
We reuse the cluster Data Engineering already runs, so we do not operate a second scheduler.

## Consequences
- Worst-case freshness for a policy change is ≈ [1 hour] + run time. An "urgent publish" button can trigger the DAG manually.
- The DAG, not the Ingestion Service, owns retries and alerting (failed task → Grafana alarm).
- If very long scanned files start to fail mid-way, revisit Temporal for that one step.
