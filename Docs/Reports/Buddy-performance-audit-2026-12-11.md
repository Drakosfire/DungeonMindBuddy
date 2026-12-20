# Buddy performance audit, 11 December 2026

Baseline `767fe504f92`. The first change to test is removing the second Plan snapshot on the way to a new Play session. For Worlds with many past sessions, measure the run listing separately. It finishes before either snapshot request starts.

See the [revision coverage and remaining work](Buddy-audit-coverage-2026-12-12.md).

## Evidence and scope

A byte inventory of all 9,870 tracked paths found 2,720,135 lines in files without NUL bytes, counting a final unterminated line. The UI tree excluding paths matching `.test.` or `/test/` has 1,005 files, the server 448 and src 719. These counts include assets and migrations. Dockerfile.production builds the browser distribution separately and installs src alongside the server. Deleting old reports, corpus examples or evaluation fixtures would not shorten that browser path.

A Python syntax scan of src and the server found 95 distinct call sites under loops or comprehensions for execute, get_manifest, lock_work_object, read_text, read_bytes, connect, commit or fetchall. This is triage. For example, agent_conversation/library.py:355 feeds a comprehension with **one** batched lineage query. Combat scene_templates.py:63 updates historical versions during redaction, outside ordinary tracker use. Neither belongs in the first optimization. The inventory and scan do not establish semantic necessity of every line.

Signed-in production Home, no selected World, Open document initially showed Loading Worlds. Five close/reopen trials to a visible Elderwyld button took 575, 573, 573, 575 and 573 ms measured around browser automation. The click itself includes automation overhead. This checks the entry path only. It cannot isolate server latency or predict time to an editable document.

## Findings in delivery order

1. **Play entry requests the same Plan twice.** In apps/live-control-ui/src/playSurface/PlaySurfacePage.tsx:480–529 and 592–600, a non-example linked Plan without a run, recovery ID or source title needs a heading and a start panel. The server derives source_titles only from runs (apps/live_control_server/services/play_run_registry.py:882). StartRunPanel.tsx:322 independently loads the snapshot to validate the Plan. The generic document snapshot GET at api/liveApi.ts:3686 falls outside isShareableRead. Use one validated result for both consumers. Keep the title-only path for existing runs without titles. Test expired access, discarded sources, late responses after switching Worlds, retry and pinned starts. Count actual GETs and time to enabled Start. Concurrent requests need not double wall time.
2. **Play listing scales with history and can contend with edits.** Follow routes/play_runs.py:202 through services/play_run_registry.py:861 into src/application_state/play/service.py:495–535. For N successful World runs, N > 0, the body issues 2 + 3N SQL statements excluding setup. It reads runs and titles, then locks a work object FOR UPDATE, reads a retained revision FOR SHARE and fetches a manifest per run. At 50 runs that is 152 statements. content/playable_admission.py:140–209 hashes the Markdown even for repeated pins. Measure distinct versus repeated pins and concurrent saves. Batch manifests first if round trips dominate. Preserve missing-manifest failure, ordering, discarded source history, exact owner, revision and digest checks. Changing lock strength requires separate concurrency proof.
3. **Plan polling can overlap.** planSurface/components/DurableWorkPlan.tsx:43–48 schedules a read every two seconds during active execution, regardless of completion. Hold a read for five seconds to test three starts. Serialize refreshes, prove recovery after rejection, and check that scope changes and local drafts survive. WorldPlanAgentConversation.tsx:4097 already guards its history timer against busy reads.
4. **Graph remains slow on verified returns.** The [production measurements](../Roadmaps/archive/ROADMAP-surface-overhaul.md#production-unchanged-return-before-entity-listing) show desktop median 5,150 → 3,813 ms and narrow medians 5,584 → 5,985 then 3,336 ms. A zero-body response still incurred Core and provenance checks. Separate connection wait, revision read and verification with the Core owner before changing reuse. Keep revocation and same-revision withdrawal checks.
5. **Agent trace validation repeats work per historical reference.** src/application_state/agent_conversation/context_trace_store.py:708–741 queries and decodes a payload for each eligible reference. Count references versus distinct trace identities and separate Send, first dispatch and opening Details. Reuse within one validation only if repeated identities occur. Attempt ordering, provider inclusion and source checks still apply per reference.
6. **Combat persistence has two statements per distinct new mechanics target.** world_mechanics/service.py:107–130 deduplicates targets before locking and reading each latest association. combat_encounters/service.py:213 uses this for new snapshots. Measure encounter preparation separately from advancing turns. Keep deterministic lock order and rejection of changed mechanics.

## Boundaries worth keeping

- App.tsx defers guest and shared entry. SelectedWorldContext.tsx:196–204 already overlaps explicit hosted World and document reads on ordinary links. PlanSurfacePage.tsx:1109–1118 reuses the first snapshot and overlaps context and retry reads. Check cold entry separately from warm navigation.
- Build's useBuildWorkspaceDocumentController.ts:438–451 distinguishes editable and committed snapshots. A document ID alone cannot key both. Test a dirty draft and stale guided destination before attempting reuse.
- MemoryIngestPage.tsx:151 can consume an admitted extraction run. Measure exact handoff separately from refresh and a changed access generation. PlaySurfacePage.tsx:731 requests native readiness, so a prior selection read alone cannot replace it.

## Remaining acceptance

Measure each change against the same World, revision, device width and worker state. Record samples, median and p95 for cold, warm and switched-World paths through usable content. Pair timing with request counts and failure behavior. Include saved-document picker and deep link, first edit and save, Graph Find, source review, Send to first output, session resume and turn advance. Separate local rendering, Buddy storage, Core and inference time. Do not pool retries or cold workers with warm samples.

Unreviewed areas include editor keystroke rendering, media delivery, guest entry cost, ingestion workers, retrieval and model execution, database plans, deployment caching and offline tools. No runtime improvement has been measured in this audit.

### Adventure session start

Prep and Run share AdventureWorkspace and load separate editors. The redundant work occurred inside Run. For a linked Plan without a previous session, StartRunPanel now supplies the heading after checking the snapshot's identity, World and active status. Resume and recovery retain their title lookup when the list lacks a title. The committed revision and encounter preview still determine whether starting is safe.

The PlaySurfacePage test with a pinned Adventure and an enabled Start button counted two snapshot client calls on the baseline and one with the change. The unavailable Plan case stops before committed revision lookup. This measures request initiation, not elapsed time.

### Adventure session listing

For N active World runs with K distinct exact source pins, a successful nonempty listing now issues 3 + 2K statements inside the transaction instead of 2 + 3N. Empty Worlds still issue one. The manifest lookup uses only the selected run IDs. Identity and progress checks still run on each result. Verification reuse lasts only while the existing object and revision locks are held and requires identical World, campaign, object, revision number, revision ID and digest. The active session pointer and campaign listing are unchanged.

Local PostgreSQL 19, baseline e6be26c81b2, 50 historical runs in a disposable World. Each arm used V2_SOURCE_MARKDOWN and the historical_world_run fixture, one warmup then 20 timed list_world_play_run_aggregates calls including connection setup. Values are median and nearest-rank p95 in milliseconds.

| Distinct pins | Statements before → after | Baseline median / p95 | Candidate median / p95 |
| --- | --- | --- | --- |
| 1 | 152 → 5 | 14.40 / 15.36 | 9.19 / 11.46 |
| 50 | 152 → 103 | 14.35 / 15.87 | 12.40 / 13.07 |

These small synthetic documents isolate repeated SQL. The results do not estimate hosted navigation time. The three-run regression checks ordering and counts for two pins, rejection of a changed digest on an otherwise identical pin and rejection of a missing manifest.

### Active work plan refresh

Correction to finding 3. The API already shares pending reads by URL. Three concurrent calls in a focused probe made one transport request and three source digest computations for a conversation plan. A page reference with an existing digest skips hashing. Each caller still validates the record.

DurableWorkPlan now skips timer ticks while a refresh is being processed. At seven seconds with the first poll unresolved, the component test counts two calls including initial load, down from four. Rejection releases the guard, the next successful refresh clears its own warning and a changed revision preserves the local draft for comparison. The two-second cadence and per-caller scope checks remain unchanged.

### Selected Adventure history

Start Play from Prep, the creation lock's final check and a linked Run chooser now send the selected document as `playable_artifact_id`. The lock still checks for a session created during preparation. Keep unfiltered browsing for entry without a selected document, including guest example discovery. Hosted and guest access admit the optional selector only on the World list. World authorization, duplicate rejection and the registry UUID check still apply. Selection happens in SQL before revision and manifest reads.

Local PostgreSQL 19 with 50 historical sessions on 50 distinct V2 fixture sources, using the same database for all three paths. One warmup then 20 interleaved calls to list_world_play_runs including compact JSON serialization. Bytes exclude HTTP headers and compression.

| Selection | Records | Bytes | Median ms | p95 ms |
| --- | ---: | ---: | ---: | ---: |
| Entire World | 50 | 35,128 | 13.17 | 14.91 |
| One matching source | 1 | 779 | 7.39 | 8.30 |
| No prior session | 0 | 80 | 6.42 | 7.04 |

This measures the registry call. It excludes the editor, network, hosted authorization and session startup.

### Adventure handoff from Prep to Run

Count Plan reads after Start Play and before the first session preview. Prep used to verify the saved revision, load an editor snapshot and fetch the revision again. The panel now uses the revision Prep just verified, reducing three reads to one. A linked chooser offering a new session uses a single committed revision for both title and preview eligibility, superseding the earlier snapshot sharing change. An existing session can still need a title lookup.

These are component request counts. The server checks the source during preview and the client still reads the latest committed revision before retaining a new creation attempt. A revision change between preview and creation must block the write. Foreign or discarded sources must never supply a heading.

### Opening and resuming a World Run

The record and sealed manifest GETs each read and validated the same Run aggregate. World Run startup now calls `GET /api/live/world-play-runs/v2/{run_id}/opening?world_id=…` once. The response pairs the record and manifest from one aggregate. This replaces the standalone World manifest route. Refresh older clients after cutover. Record-only inspection and Campaign V1 keep their existing routes.

The browser carries the pair through the active Run URL change once. The pinned revision and session content still load concurrently after World and lifecycle checks. The HTTP test asserts one aggregate read and the UI tests cover opening, resume and navigation during loading. For a Plan this cuts Run, manifest, pinned revision and content reads from four requests to three. Response bodies add a small JSON wrapper. Wait time depends on the other parallel reads and transfer of the manifest.

### Session content and Agent snapshots

The Run owner check already locks the object, reads the exact retained revision for share and verifies its identity, World and Markdown digest. Use that verified revision in the same transaction to check session content. The Plan and Runbook PostgreSQL cases each observed two retained revision reads before the change and one after. This removes the second object lock query and duplicate digest computation as well. Never reuse a pin across transactions.

### Agent context from a saved Adventure session

Use the locked session snapshot for current turns and retained edition replay. It binds the sealed manifest, source object revision, progress, notes and saved text together. Current turns require an active Run. Historical replay can read retained editions in Trash. For edition zero keep reconstructing the accepted source from its receipt because a subsequent rebase can change the Run pin.

Local PostgreSQL 19, one synthetic Plan with a saved Scene note and one session edit. Stubbed World container lookup. Median of 15 warm calls per path, excluding inference. Profiled read counts separately. The two paths produced the same context for this fixture.

| Path | Manifest reads | Retained revision reads | Before ms | After ms |
| --- | --- | --- | ---: | ---: |
| Current turn | 3 → 1 | 3 → 1 | 35.81 | 9.45 |
| Saved edition replay | 3 → 1 | 3 → 1 | 35.68 | 9.49 |

Both paths also avoid separate document and committed-revision lookups. Counts cover this context resolver only. A turn can include additional work for access, retrieval, inference and persistence.

### One database connection per session transaction

All 35 Play service entry points that opened a connection solely to check the schema now perform that check at the start of their own transaction. Each still reads the live migration version before accessing session data. Stale schema must block the Run lock. No schema result or connection is cached across requests.

Repeating the saved Adventure fixture above on the same local database, median current resolution moved from 8.71 to 6.05 ms and replay from 8.81 to 6.00 ms. Each path still read the schema once and opened one connection instead of two. These timings cover the resolver only.

### Session history validation

A read of a Plan session with 12 small saved edits constructed 26 Markdown structure signatures. Sealing the origin once per locked transaction reduces this to 13. All 12 edits still undergo independent parsing, structure comparison, content hashing and command verification even on historical reads. The signature digest format stays unchanged. On local PostgreSQL 19 the median of 15 warm content reads fell from 11.81 to 9.25 ms. Validation still scales with total history size.

### Saved conversation history

The exact reply receipt requests one turn with a sequence cursor. Previously the history route opened separate transactions for two World pointers, active conversation and the page. Each had its own schema connection. Use the existing joined pointer and active owner as the first observation, read the World-scoped page, then compare the full pointer again under PostgreSQL READ COMMITTED. Keep the three-attempt conflict response and transaction authorization. A concurrent rotation test commits a new conversation between page read and pointer recheck and verifies that the caller sees only the new conversation.

Local PostgreSQL 19, 15 warm reads per fixture. A World without a conversation went from six connections to one and median 18.48 to 3.47 ms. One saved Plan question went from eight connections to one and median 25.36 to 4.73 ms. These measurements cover the history snapshot only. They exclude HTTP, answer projection, additional Build metadata and model execution.

### Conversation list and message refresh

Use one connection to validate schema and read each library page. For the six transcript and history reads, set repeatable-read and read-only before checking the live migration revision. Preserve independent name edits and their revision checks. A concurrent change to the active conversation must leave the original page internally consistent.

Using the same two local fixtures as the history check, a lightweight active-message refresh with retry lineage opened one connection instead of two. Median of 15 warm reads changed from 6.40 to 3.60 ms when absent and from 8.39 to 5.71 ms with one saved question. The refresh and the exact receipt are different requests.

### Typing with saved history

Reuse the transcript while its message page and full history are unchanged. Match receipts by ID and verify their contents once when merging. Bind saved metadata to the selected turn so a stale receipt cannot override a newer row.

In a local 50-message Vitest fixture, 12 draft changes dropped from 12 projections, 15,300 saved-message comparisons and 28,800 recursive serialization calls to zero of each. The seventh fastest change of twelve went from 51.53 to 6.85 ms in this synthetic run. Browser checks retained 50 answers across Prep and Run and restored the Prep draft. Proposal endpoints were outside the fixture. Pagination must refresh the transcript, preserving scroll and unsent text.

### Saved reply previews

Skip reply-object parsing for Run and for ordinary answers with explicit null collaboration. Keep citation validation independent and fully validate placement receipts, which omit collaboration. A local Python benchmark projected reply objects and citations for 50 rows from the native citation fixture. Median time across seven batches of 50 pages fell from 2.02 to 1.06 ms per Run page, 2.02 to 1.08 ms for Prep and 2.03 to 1.06 ms for Build. These numbers exclude SQL, transport and rendering. The stored Build snapshot regression checks that the native completion is validated once and citations remain available.

### Page layout projection

In a 300-paragraph fixture with CRLF, YAML and Unicode, admitting 53,912 source bytes encoded 16,213,582 bytes. Counting offsets while hashing each exact slice reduced encoding to 53,912 bytes. Parsing dominated the elapsed time. Reuse the admitted blocks during validation of the newly projected layout. Cold hydration still reconstructs its own blocks.

The local alternating comparison put the first two paragraphs into a two-column row and checked identical output on every iteration. Median projection time after two warmups fell from 196.5 to 87.4 ms over nine samples per version. This measures the mapper only. Existing validation rejects lossy inputs and altered source bindings.

## PDF inventory and direct opening, 12 December

At 26f3795e7e1 the World library waited for every 100-row catalog page.
A 101-file fixture lost all visible results when the second request failed.
After #6833 the first 100 links require one request. Load more and Retry
use the same continuation and leave the first page visible.

At f58c5ab27cc the Build route still collected the entire catalog before
looking up the requested revision. The BuildSurfacePage regression test uses
two nonempty responses and one terminal empty response. Opening a first-page
match fell from three metadata requests to one, a second-page match from
three to two. A missing revision still checks all three. The document picker
keeps reading every page because it searches the full catalog. These are
fixture request counts. They exclude PDF transfer and rendering.

### Session history for distinct sources

The World library and Adventure use the same active run listing. The old
implementation deduplicated identical pins but still locked and fetched each
distinct source separately. Lock objects in UUID order and read the requested
revision pairs together with streamed results. Keep the existing path for one distinct pin and
validate all recorded identifiers, owners, retained bytes, progress and
manifests. Discarded sources continue to omit their title.

Disposable PostgreSQL, five service calls per size, one historical run per
distinct Runbook using the World runtime fixture. Count SELECT statements
through psycopg Cursor.execute and Cursor.stream. Baseline 4805833296c. Median milliseconds
exclude HTTP and rendering.

| Runs | SELECTs before → after | Median ms before → after |
| --- | --- | --- |
| 1 | 5 → 5 | 5.54 → 6.26 |
| 10 | 23 → 5 | 7.74 → 7.05 |
| 30 | 63 → 5 | 11.01 → 8.50 |

The statement count is the regression check. Small timing changes can reflect
local noise. The response and retained bytes still scale with history size.

### Build PDF statblock reviews

The review picker previously read the entire public PDF catalog before
checking whether a World had reviews. Read the local review list first and
retain only referenced revision and digest pairs. The picker still checks
access and binding before and after the lookup. On the 201-document route
fixture the catalog page count falls from three to zero for an empty picker,
one for references on the first page and two for references spanning pages
one and two. A missing revision still takes three reads and is excluded.
Review reads, listing and saves now check the APP schema on the operation's
own connection instead of opening a second connection for that check.

### Statblock listing path resolution

The store holds an exclusive lock while validating each indexed nonarchived
draft. Resolve its directory once per list request. Draft names are validated
UUIDs. Still resolve symbolic links and reject targets outside the directory.
Continue checking embedded identity and parsing the complete record. No cache
survives the lock.

In a disposable directory with 101 World drafts and 50 drafts in a different
World, listing offsets 0 and 100 with limit 100 took a median 13.27 ms on
f6b11231b7b7 versus 7.02 ms after the change (nine local repetitions).
Path resolutions fell from 604 to two for regular files. Each page still
reads all 151 draft files. A future index would need atomic updates across
all writers, including recovery and archival.
