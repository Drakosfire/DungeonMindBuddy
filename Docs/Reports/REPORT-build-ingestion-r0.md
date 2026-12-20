# Build ingestion R0 • Two interpretations of one saved page

Characterization at Buddy `3939dadc70f553b0003ae38aaf1e0800441c1226`. [Measured fixture receipt](evidence/build-ingestion-r0.json) · [database and Graph test](../../tests/test_build_ingestion_r0.py) · [client test](../../apps/live-control-ui/src/buildSurface/BuildRecapLaunch.test.tsx)

**Finding.** The same committed bytes can be processed first as Worldbuilding and then as a manual session recap. Saving the recap designation afterwards schedules **another** automatic work item. In this synthetic case two completed extractions produced one published node, not two copies of the fact. Changing the designation makes the old support ineligible before the replacement has published. A historical success message is insufficient evidence of current knowledge.

## Reproduce

Use the [locked setup and focused verification rules](../Guides/GUIDE-development-verification.md). Use the assigned disposable App owner and matching PostgreSQL clients. Never point these cases at a working campaign. Run serially from the Buddy root with the locked environment active.

```sh
python -m pytest -q --tb=short \
  tests/test_build_ingestion_r0.py \
  tests/test_build_recap_launch.py::test_same_request_recovers_one_actual_run_without_repeating_context_or_inference \
  tests/test_build_recap_launch.py::test_concurrent_request_race_has_one_production_executor \
  tests/test_build_recap_launch.py::test_unknown_execution_is_recovered_as_draft_without_automatic_replay \
  tests/test_build_recap_launch.py::test_unauthenticated_launch_and_recovery_never_touch_source \
  tests/test_build_worldbuilding_launch.py::test_automatic_reader_recovers_interrupted_attempt_without_duplicate_allocation \
  tests/test_build_worldbuilding_launch.py::test_automatic_and_manual_reader_retain_equivalent_candidate_spans_and_usage \
  tests/application_state/test_document_ingest_work_postgres.py::test_recap_settings_replace_old_lore_support_without_a_body_edit
cd apps/live-control-ui
flock /tmp/dungeonmind-frontend-verification-$(id -u).lock node_modules/.bin/vitest run src/buildSurface/BuildRecapLaunch.test.tsx
```

The database test compares stable observations to the JSON per case. Compare changed values against the relevant stage before revising the baseline. Never refresh expectations just to pass a test. The receipt omits random IDs. To investigate a difference, inspect work ID, request UUID, run ID, artifact ID, candidate component SHA, journal key and durable assertion IDs in that test's isolated case before fixture teardown. Do not pool the two parameterizations as one document.

## Evidence boundaries

- **Measured locally.** The native preparation fixture creates and commits a synthetic page through the page owners on real migrated PostgreSQL, pre-admits its source and provides an isolated native repository and binding. The test uses the production readers with deterministic pass responses and deterministic claim assessments. The initial Graph already exists. The native writer, application journal, evidence reopen and current-support check run against those fixtures. The registered campaign and missing “2” are checked using the production membership query on a temporary synthetic table with a pinned fixture binding. The manual route uses authenticated local operator mode. This is not hosted authorization qualification.
- **Simulated client interruption.** The Build hook uses a real API parser with substituted HTTP responses, including a 502 HTML gateway page. The separate server case discards the successful response for recovery purposes and opens a new authenticated client using the saved request ID. It compares the responses afterwards. The client prepared state and the server reviewable state are separate checkpoints, not one recorded network trace. The existing interrupted-launch test covers a durable draft. No claim is made about the original gateway status, provider execution or production data.
- **Not measured.** Actual costs, token usage, provider latency, paid retries, ongoing worker timing, full browser reload, hosted cross-device recovery, campaign-wide duplicate knowledge and Adventure answers. Fixture telemetry is schema scaffolding. No production inference. Raw model quality is outside R0.

## What happens at each boundary

| Step and owner | Evidence and interpretation |
|---|---|
| Build editing → [workspace routes](../../apps/live_control_server/routes/workspace_documents.py) → [pages](../../src/application_state/content/pages.py) | The fixture starts with one committed page, revision 2, without recap metadata. “Unclassified” here means no recap designation. The product already treats eligible authored prose as Worldbuilding. Local working state, committed text and saved classification can differ. |
| [Document work](../../src/application_state/ingest/document_work.py) → [automatic reader](../../apps/live_control_server/services/automatic_markdown_reader.py) | One pending automatic item. The worker claims current work, checks eligibility, reconstructs an attempt ID, reserves or recovers the run and executes four fixture passes. The current status reports complete. Work ownership, retry policy and launch idempotency are distinct. |
| [Build toolbar](../../apps/live-control-ui/src/buildSurface/BuildIngestToolbar.tsx) → [hook](../../apps/live-control-ui/src/buildSurface/useBuildExtraction.ts) | Switching to Recap sets next-run inputs. Save recap session changes page metadata. Extract can submit manually while no recap session is saved. Saving the session first removes that ordinary launch action. A status check on source admission cannot prove extraction or publication. |
| [Campaign authority](../../apps/live_control_server/services/recap_ingest_context.py) → [Build route](../../apps/live_control_server/routes/build_extraction.py) | The metadata route and automatic recap reader require verified membership. The manual launch resolves source grouping. Both winter and the absent identifier “2” produced manual reviewable runs locally. This is a distinction between grouping and publication authority, not evidence of unauthorized publication. Hosted routes additionally require World-scoped access. |
| [Recap launch](../../apps/live_control_server/services/build_recap_launch.py) → [source freeze](../../apps/live_control_server/services/build_recap_source.py) | Two request identities, two artifacts and two run IDs for one revision. Manual Session 31 used seven passes. GET on a second client and replay of the original POST identity incurred no extra reader passes. A new UUID is a separate intent. The reservation protects a request, not all equivalent document inputs. |
| [Recap client](../../apps/live-control-ui/src/api/buildRecapApi.ts) → recovery | Body decoding precedes status handling. HTML surfaces a parser error while the prior automatic completion label remains. Browser storage retains the request through remount. GET briefly displays “Launching extraction…” because lookup shares the launch flag. Prepared remains pending after lookup. A refresh reads the selected run. The client test intentionally captures defects for R1. |
| [Automatic publication](../../apps/live_control_server/services/automatic_markdown_publication.py) → Graph | Each retained candidate component contains one location and no edges. The automatic journal has one published node and zero other dispositions. Its result binds three native assertions to one distinct support reference. The test reopens the exact UTF-8 passage. The manual run leaves that journal and Graph head unchanged. Zero incremental Graph assertions from this manual step. No evidence of duplicate support for the inspected assertions. |
| [Current support](../../apps/live_control_server/integrations/dungeonmind/native_document_support.py) | Before metadata change the old origin is eligible under the current-save restriction. In the verified case saving campaign and session advances to revision 3 without changing the body digest. One new automatic recap item is pending. The former origin is denied and the old journal remains. This is supersession of eligibility, not physical erasure. Stop before dispatching replacement work. |
| [Corpus reads](../../apps/live_control_server/integrations/dungeonmind/native_corpus_source.py) → [ordinary capture](../Guides/ordinary-benchmark-workflow.md) | Exact admitted evidence and current source restrictions precede authorized retrieval. Candidate selection, packet inclusion, reopening under the actual principal and writer behavior need separate observations. A visible source, Graph head or reopened fixture span alone cannot certify Adventure availability. |

## Regression and disposition matrix

| Successor | Disposition and baseline | Required future proof |
|---|---|---|
| R1 | Replace parser-first errors and shared launch/lookup status | HTML, malformed success, expired session and offline are distinguishable. Recovery keeps request ID and performs zero POSTs. |
| R2 | Adapt queue and save policy. Preserve support maintenance | Repeated authored saves cause no inference without readiness. Verify deletes, scope changes and evidence invalidation independently. |
| R3 | Adapt membership and metadata. Preserve World checks | Registered choices only. Block unmatched targets before ordinary processing. Retain authorized external source use as a separate decision. |
| R4 | Preserve reservation CAS and worker leases. Add input-level ownership | Different UUIDs and tabs converge. Recover interrupted attempts without replaying unknown outcomes. |
| R5 | Adapt revision checks and working copies | Conflict, offline, reconnect and quota cases preserve acknowledged text without unrequested execution. |
| R6 | Preserve journal and evidence. Replace client status arbitration | Report historical, active, pending replacement, held and rejected separately. Never claim the old revision remains effective solely because replacement is pending. |
| R7 | Replace toolbar and duplicate save controls | One classification, destination and processing action. Test narrow and keyboard interactions. |
| R8 | Preserve exact citations and corrections. Retrieval requires additional evidence | Reopen current allowed evidence from Adventure, reject old support and prove restricted audience isolation. |
| R9 | Adapt recovery for legacy browser IDs | Inventory pending, duplicate and unknown requests without dispatch. Maintain history and private draft isolation. |
| R10 | Keep separate measurements | Compare identical synthetic inputs, live authorized receipts separately, and halt on stale support or duplicate dispatch. |
| R11 | Retire competing editors and launch controls after migration | Historical links and recoverable work remain accessible with correct permissions. |

## Research handoff

Retain the registered source digest and span, request and effective profile, per-pass raw output, candidate graph and diagnostics, validation disposition, journal and assertion IDs, active support and final packet citation in future isolated captures. Locate the earliest lost witness. This small fixture tests plumbing only. Extend it with varied claims before drawing model conclusions.

Reuse [handcrafted connected Gold](../../evals/graph_memory_layer/examples/session_29_connected_gold_v1/README.md), [candidate and QA catalog](../../evals/graph_benchmark_gold/README.md), [historical assessment limits](REPORT-ingestion-baseline-and-retrieval-history-2026-11-07.md) and [retrieval experiments](../../evals/README.md). Separate unavailable predicates, intentional holds and lost retrieval from extraction omissions. No tuning in this slice.

R1, R2 and R3 can branch independently from landed R0. Coordinate shared hook and status contracts. R4 needs both R2 and R3. Keep the historical support floor visible during migration and explicitly resolve the manual external-campaign use case before retiring it.
