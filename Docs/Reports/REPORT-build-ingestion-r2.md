# Build ingestion R2 • Processing readiness

## Activation and rollback

Apply the App State migration before starting services at the new schema head. The migration neither schedules nor replays existing documents. Legacy pages, imported Markdown and existing creation paths keep their automatic behavior. No production route enables the new policy in this slice.

A future authorized Build allocation can pass `require_processing_intent=True` to `application_state.content.pages.create_page`. Use this only for authored drafts. A connected page cannot opt in. Keep automatic import allocations on their existing path. Enrolment belongs to the page and survives restarts and ordinary saves. An import into an already enrolled page cannot bypass the gate.

To pause rollout, stop opting in new allocations. Retain the schema and readiness checks for existing drafts. Already requested work retains its normal interruption and retry behavior. The application checks its migration head at startup. Recover forward with compatible code if necessary. Dropping the policy columns or reverting the scheduling view would expose all saved drafts to startup reconciliation.

## From intent to work

An authorized internal caller invokes `apps.live_control_server.services.document_readiness.request_processing` with the managed World ID, document ID, acknowledged page object revision, exact committed SHA-256 and explicit kind. Supply the page campaign ID, if any, for `worldbuilding`. The Worldbuilding profile must admit the saved document class. A missing or unsupported class leaves the page unready and creates no job. Save a supported class and request processing again with the new page revision. For `recap`, supply the saved canonical campaign ID and positive integer session. The service checks campaign membership and pins the active World binding. The worker checks membership again. The caller remains responsible for user authorization.

The page lock guards validation and queue insertion in one transaction. The gated view matches the page revision, saved processing context and native binding. This view controls scheduling, restart recovery, work ownership and completion. A title or metadata edit advancing the page revision invalidates outstanding work even if the body bytes stay identical. A subsequent deliberate request creates a fresh context. Concurrent requests for the same context return one work ID, including after completion. Existing launch recovery can still read historical runs. Legacy manual launches cannot create new runs for enrolled pages.

A saved draft without eligible work has no automatic job. The absence of a job says nothing about the success of an earlier request. A work ID confirms queue ownership only. It does not establish extraction success or Graph publication.

## Evidence and support

The [R0 baseline](REPORT-build-ingestion-r0.md) remains reproducible for legacy pages. On enrolled pages, changing recap metadata still advances the support floor immediately. Prior incompatible evidence loses current support before replacement knowledge exists. The historical publication journal remains readable. There may be a period without supported replacement knowledge until an authorized request is processed and published. Access changes, deletion, restoration and physical removal continue to use the separate support queue.

Regression cases in `tests/application_state/test_document_ingest_work_postgres.py` exercise the predecessor upgrade, twenty committed saves and renames, zero queue rows before intent, concurrent retries, missing work recovery, stale completion, target changes, manual launch guards, import compatibility and support maintenance. Use a disposable App State assignment and deterministic providers only.
