# R6 · Build processing receipts

## Activation and rollback

Build the UI with `VITE_BUILD_RECEIPTS=1` to show the receipt under the selected page title. Omit the flag and rebuild to remove the panel and its reads. This is independent of R5 enrollment. R4 and App migration 0252 are prerequisites. No new migration, processing trigger, retry command or provider configuration. Roll back the display before reverting the API. Leave the operation history and enrolled draft fences in place.

## Review map

1. `routes/document_receipts.py` and the main route registry use the existing Build page owner boundary. The server checks subject and World before and after inspection. The service rechecks the active document, audience, revision, World binding and recap membership. Missing campaigns suppress affected details. Authentication or scope failures clear client evidence.
2. `application_state/ingest/document_receipts.py` reads the committed page and a repeatable read-only evidence snapshot. The current ingest input view selects current work. A processing alias, operation UUID, deterministic reader attempt and retained run have distinct identities. The PostgreSQL advisory lock is observed through pg_locks without acquiring it. Lease loss indicates interruption, never permission to retry.
3. `services/document_receipts.py` combines the matching launch, source, worker state and journal. The Graph read checks the current GM listing and source epoch. The saved content digest and recap support floor can invalidate older support even with identical prose. Historical source eligibility does not guarantee that an assertion is visible today.
4. The Build header portal, API decoder and status hook display only the selected World and document. Reopening, focus, reconnect and the scoped `dmb:build-processing-changed` event refresh the GET. Legacy launch and recovery settlement send the same scoped notification when enabled. Unfinished retries and held publication stay refreshable. A 409 clears stale details before another read. Active reads back off from 1.5 to 30 seconds. A transient failure labels the last confirmation and retries. The exact Ingest evidence link opens separately to preserve the editor. R7 can use the same controller without tying receipt state to persistence or starting another extraction.

## Contract and counting

GET `/api/live/graph-preview/document-receipts` with `document_id` and `managed_world_id`. The result separates acknowledged revision, digest, classification, target and eligibility from current and prior processing. Append `/{reference}` before the query to inspect an R4 operation or its original request UUID. The document summary considers 20 recent work records with the current one first and 60 retained launches prioritizing linked runs. It is a recent history view. Existing manual request recovery and exact links remain available independently, including legacy external groupings outside the verified catalog.

Each journal key for the exact work, binding, run, kind and candidate contributes at most once. A verified native child readback with object results counts as new. Assertion-only commits count as other changes. The available receipt cannot reliably distinguish updates and corroboration, or count unique facts across commits. Existing identity without a write is unchanged. Deferred and rejected rows are separate. A confirmed admission refusal for the whole source is a publication failure even when the worker finished. Prepared packets and missing proof remain unconfirmed, including a crash after a native commit before the journal update. The GET never repairs a journal or selects a successful fallback. An empty journal alone cannot establish a no-op. Manual extraction history makes no publication claim.

## Verification

Use the repository's locked dependencies and an owned disposable App database. The R0 JSON remains unchanged. The R0 module exercises legacy double interpretation, R4 concurrent requests and lost responses, exact lookup, stale and revoked scope, a synthetic three-location recap with real journal and Graph writes, and failed admission after reviewable extraction. The hosted test changes ownership during the read.

```sh
python -m pytest --tb=short -q tests/test_build_ingestion_r0.py tests/test_hosted_native_graph_access.py -k 'build_ingestion_r0 or document_receipts or processing_recovery or production_app_mounts_build_extraction'
cd apps/live-control-ui
flock /tmp/dungeonmind-frontend-verification-$(id -u).lock node_modules/.bin/vitest run src/buildSurface/BuildProcessingReceipt.test.tsx src/buildSurface/BuildSurfacePage.test.tsx src/api/liveApi.buildRecapAuth.test.ts src/buildSurface/BuildRecapLaunch.test.tsx src/buildSurface/useBuildExtraction.test.tsx src/ingestSurface/MemoryIngestPage.test.tsx
flock /tmp/dungeonmind-frontend-verification-$(id -u).lock npm run typecheck
```

Local Chromium at 1300 and 390 pixels used synthetic responses, opened history with Enter, tabbed to the exact evidence link and checked bounds. Database tests use synthetic providers and native repositories. These checks do not establish hosted service behavior, performance on large Worlds or live provider quality.
