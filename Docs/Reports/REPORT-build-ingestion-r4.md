# R4 · Processing ownership for enrolled Build pages

## Command contract

Only authored pages allocated with `require_processing_intent=True` participate. Production enrollment remains off. Save the intended classification and wait for the acknowledged snapshot before submitting. Reuse the World binding fingerprint from the R3 campaign catalog. The ordinary path accepts whole-document evidence only. Additional evidence and correction inputs are rejected until they can be pinned in the work identity. External grouping and legacy import policy remain separate.

POST `/api/live/graph-preview/document-processing` with a new client UUID in `request_id`, canonical `document_id`, `managed_world_id`, `expected_revision`, `expected_content_sha256`, `binding`, `kind` and effective `campaign_id`. Supply a positive integer `session` for recap. Worldbuilding requires a supported saved class and the page campaign, if any. For an unclassified enrolled page, explicitly setting the recap pair fills the missing recap class required for native admission. Ordinary saves confer no permission to dispatch.

On a conflict, reload the acknowledged page and verify the selection before another deliberate action. On a lost response use GET on the same path with `document_id` and `managed_world_id` query parameters. Append `/{request_id}` before the query to recover a particular submission. With no key the server returns the latest operation for this page. Check `current_revision` before presenting it as current. Both reads are owner-scoped and read-only. A missing record or failed lookup does not authorize a retry.

## Review map and invariants

1. Migration 0252 and the processing operation repository. The R2 page lock and transaction bind one operation to the unique revision work row and many client aliases to the operation. Reuse checks authority, binding and profile. A key collision rolls back readiness and scheduling. A new object revision, including A→B→A, requires fresh intent. No bulk backfill.
2. The processing routes and hosted registry enforce the existing Build owner boundary. The worker rechecks ownership, campaign membership and current work. Runtime profile drift prevents dispatch. The original client ID, server operation, queue work ID, deterministic attempt UUID and run ID are distinct.
3. The automatic reader holds the existing advisory lease. Only the queued-to-reading transition allows extraction. A crash before that transition leaves queued work. A crash after it may have sent a request. Reconcile by exact retained run. With no confirmed result, leave the operation unknown for intervention. No automatic second attempt or force-retry endpoint. Use the run's existing usage evidence where available. Missing provider receipts mean cost is unknown.
4. Publication resumes with retained reviewable output and the per-item journal. A durable assessment digest prevents silent re-dispatch after losing a grounding response. The page fence still applies at first publication. A committed packet can recover via its native receipt. Queue completion and finished state commit together. Finished describes worker completion only. R6 must inspect dispositions and current support before claiming a fact was published.
5. Use the focused processing cases in `tests/test_build_ingestion_r0.py`, plus the document work, automatic publication and hosted access tests. The concurrency fixture uses separate HTTP clients, real App PostgreSQL, a synthetic Core repository, stubbed campaign membership and deterministic providers. An injected worker exit unwinds the lease. This does not measure live provider delivery guarantees.

## Rollback

Apply the additive migration before serving the new command. Stop accepting new requests and drain or stop the worker before rollback. Keep migration 0252, the enrolled-page guards and dispatch markers. Never run an older worker against enrolled jobs. Inspect unknown outcomes and reconcile retained receipts before authorizing any separately audited repair. Never erase markers to force a retry. No production rollout in R4.
