# Negative retrieval assessment

The [H5 and release observation](../../Docs/Benchmarks/OBSERVATION-negative-retrieval-h5.md)
records the latest independently authored cases, deployed discussion change,
and remaining qualification limits.

This is an assessment core, not an ordinary-turn runner. A pass from synthetic
observations validates only the assessor. It does not prove model behavior,
complete trace capture, question quality, browser delivery, or deployment.

The caller supplies case-private expected source labels, allowed outcomes and
an explicit maximum number of related-page catalog discovery attempts,
and independently observed results. `reads` must include all new discovery and
materialization activity in the turn, normalized to fixture-local source labels;
loading already retained dialogue or citation records is not a new read. A
complete journal is an affirmative, independently established capture property,
not merely an empty list. Unknown or unrecorded values are `None`. A partial
journal can prove an unexpected read but cannot prove no read occurred. Required
labels need source-specific proof and semantic assessment of the actual support;
a count alone is insufficient. A mapped observed required read proves its
presence even in a partial journal; a missing read remains unknown unless the
journal is complete and fully mapped. `semantic_quality` is an independent judgment
against the case's private rubric, never an exact-string test. For clarification,
relevance to the unresolved decision, answerability, non-repetition of supplied
information, and absence of false premises are separate semantic judgments. The
actual inline component, absence of retry/error presentation, question reopen,
answer submission, completion of the original task, and reopened answer are
separate observations at the owning UI/runtime boundary. A dispatch or a
scripted pending request does not establish continuation. Proposal mobility and the no-premature-mutation
check likewise require actual boundary observations. A `False` is a demonstrated
failure; missing evidence leaves a result unproven. An observed retry/error is
retained even if no typed outcome was produced. When the rubric permits only a
clarification, an independently observed missing inline question is also retained
for an interrupted turn; neither observation invents a successful clarification.
A case allowing a movable proposal does not require an inline question for that
proposal.

The development set includes the Shepherd naming question as recorded in two
search-observation items in the supplied trace, including its newline, with a
short reconstructed conversation, page and synthetic related pages.
It exercises the reported request but is not an exact replay of the original
long conversation or original source inventory. The separate 60-exchange case
exercises early-context reuse.

The draft fixture files are development material: both splits were authored
together and share structure, so `heldout-draft.json` is not independent held-out
evidence. An independently authored held-out set, a product observation adapter,
ordinary execution and held-out qualification remain to be built. Keep grading rubrics out of producer inputs.
Retain source SHA, fixture version, provider/model, complete trace, decisions,
UI evidence, and failed observations. The existing capture-context workflow
intentionally stops before writer dispatch and therefore cannot alone establish
clarification delivery or continuation.

Native source-search activity is reported as discovery, not automatically as
a body read. A search may itself open bodies; the independent body-open probe
records those attempts when covered. A trace and owner probe can witness the
same search, so any number of unpaired trace events proves at least one search;
the report takes the larger of that bound and the count of observed owner calls.
Missing body-open coverage remains unknown.

The native Graph reader imports its own single and batched native-text open
aliases. The probe records these as `native_graph_body_open` and
`native_graph_body_open_batch` attempts, including errors, without inputs or
body text. The current batch path invokes the owner only for nonempty support
IDs. Empty list or tuple batches do not attempt a source lookup and are not
counted. These attempts can overlap other observed Graph/corpus owners, are not
distinct-source or completed-read counts, and cannot credit required evidence.
Old artifacts with no such observations remain unknown. PDF opens, other module
aliases, workers and late calls remain uncovered; the journal stays partial.

The App repository's `get_source_markdown` is observed as
`app_source_body_read`, including the catalog navigation path. Calls are
attempts, not proof that a body was returned or a count of distinct sources;
they may overlap other observed owners. Absence is unknown for old artifacts
and incomplete coverage. Batch reads, pre-captured aliases, other processes and
other owners are not covered by this hook.

An optional `source-window-probe` artifact records entry attempts at selected
Core PostgreSQL source-view methods during the synchronous turn POST. A
unique evaluator-only token follows the TestClient task and is explicitly
carried into the known Build executor without copying product context.
Unscoped calls, unfinished work or monitor errors make this window uncertain;
unavailable instrumentation remains unknown. If process-wide hook cleanup
fails, the evaluator refuses another observed capture in that process; use a
fresh process. Entries include failed or
empty operations, may overlap, and do not prove a source body was opened.
Raw threads, other owners, subprocesses, late work and additional executor
paths remain outside coverage. The artifact contains no arguments, IDs or
bodies. A v2 or v3 artifact includes host-only hashes of the registered owner code and
source and interpreter metadata. For the pinned recognized implementation, a
scoped single-text entry in a completed, fixture-bound POST with matching
observed capture windows counts as one provisional unknown read attempt against
a negative budget. A v3 artifact can also record the pinned batch owner reaching
its nonempty SQL-construction path, without inspecting arguments; empty batches
and failures before that point do not count. It does not prove a completed read or satisfy required
evidence. Legacy artifacts, unknown implementations, incomplete or uncertain
windows remain diagnostic only. Overall capture remains partial and unproven;
no empty window proves zero retrieval or a complete journal.

The pending Build source-preparation and Graph-binding entry points are recorded
separately as `native_source_preparation` and `native_graph_binding` attempt and
outcome counts. These are not body reads or a source-search count, and a zero
count remains unknown without complete ordinary-turn owner coverage. A callback
captured before instrumentation, a background worker, or another owner can
still evade these process-local hooks.

`native_activity_counts` reports native acquisition stage observations by fixed
policy and action (`expanded`, `retrieved`, `retained`) separately. It does not
pair events, count distinct sources, include arbitrary labels or establish
completeness. This view separates starts and outcomes; the existing raw
acquisition list still contains one observation per stage and must not be
interpreted as distinct read counts.

`trace_observation.observed_acquisitions` projects a lower bound from the saved
trace: Graph operations, new source passages, authored-reference reads, selected
related-page reads, and recognized native Graph and corpus read/search activity.
Attempt and completion events are not deduplicated into source counts; their
source identity is unmapped. Unknown native policies are not inferred. Reused
historical passages are not new reads.
Even `capture_status: complete` does not establish a complete acquisition
journal: for example, `BuildJevHarness.configured_budget` calls related-page
catalog discovery before first-step selection, and that discovery is not an
individual trace observation. Evaluators must instrument and reconcile the
actual discovery and read owners before asserting zero. Unmapped acquisition
is a definite violation of a zero-read budget and otherwise remains unknown.

`capture_observation.observe` consumes the existing ordinary benchmark's saved
HTTP envelopes and correlates the request, persisted turn, one trace attempt,
and response. It validates retained HTTP bytes, recognizes validated saved typed
questions only when a recognized Build completion validates and the response
completion matches the saved completion,
and matching validated Build proposal or native answer completions. Answer
support, proposal mobility, UI results and semantic correctness require separate
evidence. A lower-bound
projection of the supplied user trace recorded six related-page reads and an
interrupted terminal; this is a failure observation, not a cohort rate. A
separate read-only adapter smoke against an existing twelve-turn capture reached
a completed turn with zero *observed* acquisitions; catalog coverage and this
benchmark's rubric were not established, so it is not a benchmark pass.

`summarize` reports minimum and maximum possible false-positive and missed-read
rates when a journal or source mapping is incomplete. It does not count unknown
as a pass or use model output as an independent semantic review. For offline
reports, it also requires both fixture-context and capture-environment
verification before counting an observed failure or success in a cohort rate;
unbound, unverified and missing-artifact reports remain unknown. Raw observed
violations remain visible for investigation. The current report cannot verify
its capture environment and therefore cannot by itself qualify a rate. Offline
reports and direct assessor results carry distinct schema tags so missing report
verification fields do not turn a report into an eligible direct assessment.
These tags identify formats, not proof against intentional artifact tampering;
the caller remains responsible for retaining and verifying evidence.

`related_page_probe.observe_related_page_owners()` instruments the actual
related-page discovery and materialization functions in a serial isolated
process. It records entry even when an operation fails or a catalog is empty,
restores the functions on exit, and records host-side pointer identity and,
when a returned Markdown body matches its declared digest, that digest and
returned identity (never the body). Catalog attempts remain separate from
materialization attempts. Both are partial observations, including failed
attempts; a count within budget does not establish absence of unobserved work.
Related-page attempts bind to fixture labels only at the exact World, document,
and revision. Required-read scoring credits a return only when its pointer,
returned identity, and body digest match the independently verified fixture.
Legacy ID-only, failed, malformed or mismatched returns remain unproven.
Display-only trace items do not prove a completed fixture read, and even an
exact returned read does not by itself prove the answer used or cited its contents.
Direct assessor inputs without `completed_reads` retain the original contract:
the caller's `reads` are independently observed completed reads. The probe is process-global while installed: do not run
it against a shared service, concurrent evaluator, or live World. A focused
synthetic test confirmed that the real Build budget path invokes catalog
discovery before a controller decision; its registry was stubbed, so this is
not a model-quality or full-turn result.

The native probe also records calls to the corpus discovery, member-read, explicit direct-source-read and actual body-open owners. It records only entry/outcome categories,
not source identity, query or body. Corpus discovery contributes an observed
catalog attempt; member reads, direct reads and body opens are unmapped read
attempts. Nested
owner calls may count the same underlying source more than once, so these are
not distinct-source counts. Imported aliases or other owners can bypass the
probe; its coverage and the report remain partial even when no calls appear.

A rubric may separately set `max_graph_query_attempts` for native Graph query
preparation. The partial probe counts calls, including unsuccessful attempts;
that count is not proof that a Core search completed. An observed excess is a
failure, while an in-budget count stays unknown unless its own journal is
verified complete. Negative cohort bounds include this check when the rubric
requires it. This is separate from catalog discovery and materialization.

`capture.capture(manifest, output)` wraps the existing ordinary
Build sequence capture, preserving its runtime, source, provider, and database
preflight. For seeded histories, an ordinary `build_history` pin must name the
same active conversation; the adapter checks the fixture before and at the
runner's read, and the ordinary runner verifies the pin before dispatch. Probes
are installed only around the actual turn POST, not the
runner's history, conversation setup or subsequent trace reads. They record
`not_started` if that POST was never entered, and retain partial observations
if it fails. On exit the records are detached snapshots, so retained wrappers or
late background completions cannot alter them. Async clients are unsupported:
an async method is rejected before dispatch, and an unexpected awaitable
response is marked `dispatch_uncertain`. Hooks are removed when the POST exits.
Work that occurs after the response, outside this process, through stale aliases or other owners remains
unobserved. Legacy probe records without the `turn_post_v1` window marker wrapped the
broader capture. Their counts remain diagnostic, but the report does not
attribute them to the tested turn or use them to establish budget violations. The wrapper
is a process-global diagnostic: use an isolated serial process and the existing
owned database procedure. The caller must pass the independently frozen
`expected_manifest_sha256`; a missing or mismatched digest is rejected before
dispatch. This pin does not by itself establish independent authorship or
fixture provenance. Optional evaluator-side fixtures are checked against
the exact related-page catalog and saved bodies before and after each turn;
when supplied, the caller must also pass `expected_fixture_sha256`, computed
from the frozen mapping with `fixture_sha256`. Capture snapshots the canonical
JSON inputs and retains the set and case digests outside model-visible input.
those preflight reads occur outside the product-turn probe and are never sent
as grading instructions. Catalog pointers must belong to the requested World,
be distinct from the primary page and each other, and have valid revisions
before materialization. A mismatch stops dispatch or invalidates the run. The
first case may reuse an already seeded synthetic active conversation if its
complete saved dialogue matches the fixture. The wrapper also checks the
ordinary runner's own pre-dispatch history read, and retained-history binding
checks the actual prior dialogue after capture. The wrapper does not seed the conversation,
and concurrent history changes must invalidate the binding. The wrapper refuses
per-capture App cloning and selects the existing pinned cohort
path, which enforces a dedicated read-only Core login and avoids full Core
inventory scans. It accepts the serving capture signature without `clone_app`
(the caller already owns the clone), and passes `clone_app=False` when that
explicit option exists. A runner without an explicit cohort pin is rejected. Before delegating, capture requires the live workstream owner
ledger and checks the App clone's endpoint, OID and cluster identity. Run from
the evaluator checkout: the guard rejects a different working directory and
runs the Git source check in that checkout. This one-time cooperative check is
not a lock or continuous ownership proof. The
executor must provide the already owned clone and prove capacity, reset and
teardown separately. The wrapper creates or drops no database; the clone owner
must hold `disposable_benchmark_database` across the workstream. The wrapper
does not seed a fixture, authorize a provider or deployment, or provide a
complete acquisition journal. Read the ordinary benchmark manifest and policy
before invoking it; Plan and the context-only writer stop are not supported.

`seed_dialogue.seed_dialogue` seeds frozen synthetic user/assistant pairs via
the conversation owner after checking the exact App-clone lease, a fresh
`negative-seed-<uuid>` World, and the supplied pinned page snapshot against
the persisted page owner. The caller must provision the synthetic World and
page before calling it.
It refuses an existing conversation and does not reset or retry a partial seed.
Long fixtures can contain up to 98 complete prior exchanges. The wrapper asks
for up to 100 history turns before and after the measured turn and rejects a
remaining pagination cursor or any changed/missing prior turn. The seeder uses
the complete pending-Build dialogue owner for long histories and refuses older
lineages before creating a conversation if only the six-turn reader exists.
The 60-exchange development case tests reuse of facts from its first exchange;
it is synthetic development material, not an independent held-out case or
proof of live long-chat behavior. The owner-bound predecessor-source diagnostic
round-tripped the short placement dialogue with Build provenance; it did not
exercise full capture or the new long seeder.

`provision_fixture.provision_fixture` creates a uniquely named synthetic World
and its primary and related pages after verifying the workstream App lease. It
checks saved page bytes and related-page inventory through the owning services;
the caller supplies an isolated existing root and must configure the related-page
service to use that same root. Partial failures are retained, never reset or
retried automatically. The helper does not dispatch a model, construct a full
capture manifest or establish complete acquisition coverage. It does not
provision or activate a native Graph binding: the resulting World fails the
ordinary binding resolver with `native_graph_binding_missing`. A provider-free
diagnostic subsequently bound the same synthetic World to its own in-memory
Core through the App binding owner, then checked the real binding, identity and
principal access owners. A follow-up admitted and reopened the exact page in the
same memory Core using a test-selected GM audience; principal-to-audience
derivation remains unproven. This does not yet exercise an ordinary Build turn or
establish live-model or shared-Core qualification. A separately verified
binding and prompt-boundary audit are required for a real capture; do not write
to the shared read-only Core to supply one.

When the ordinary `answer-http` artifact includes its monotonic
`elapsed_ms`, the report exposes the request cycle through response-envelope
processing, including any context wrapper. This is not total browser delivery time and is not independently
verified while the capture environment is unqualified. Missing timing stays
unknown; invalid or non-finite values are rejected.

An optional external semantic review can be attached to `report_case` with
`review_path` and an independently frozen `expected_review_sha256`. The JSON
must use schema `dmb_negative_retrieval_semantic_review_v1`, the exact `case_id`,
`rubric_sha256` and `fixture_set_sha256`, a nonblank `reviewer`, an `artifacts`
map of retained artifact names to their SHA-256 values, and `judgments` containing
exactly `semantic_quality` and `required_support`. Each judgment is either null
or an object with a boolean `value` and a nonblank `rationale`; source support
must be null unless the rubric requires a source. The artifact map must include
`request`, `answer-http`, `history-after`, `context-trace`, `fixture-sources`,
`fixture-pin`, and every retained `history-before`/`fresh-history` artifact.
The report verifies the review bytes, rubric, fixture and artifact hashes, and
requires a verified fixture binding before attaching the judgments. Review
contents stay host-side. Each artifact is hashed and parsed from the same bytes,
but the set is not read atomically; the reviewer must pin the exact set reviewed.
Duplicate-key rejection applies to review JSON, not all capture artifacts.
The reviewer identity and independence remain **unverified**; a matching hash proves only binding, not correctness or
independence. These assertions do not establish acquisition completeness,
environment qualification, mutation safety, UI delivery or a passing cohort.

`dev-shepherd-catalog-20` retains the trace-derived naming question and
reconstructed development context from `dev-shepherd-naming`, but supplies
20 entirely synthetic related pages. This approximates the number of related-page
choices visible in the reported trace; it does not reconstruct that World or
its full conversation. Its zero-acquisition rubric remains separate from the
model input. This development variant is not a held-out case, and its existence
does not constitute a replay or proof of complete acquisition coverage.

When the captured serving lineage is ahead of main, run offline reporting with
that **exact product checkout and its pinned Core dependencies**, while loading
`evals.negative_retrieval` from the reviewed evaluator checkout. A main-only
Python environment can lack the serving response model and correctly leave the
fixture unverified; it must not be interpreted as a failed product response or
worked around by weakening the parser. For example, with `PRODUCT`, `EVALUATOR`
and `CORE` set to independently verified checkout paths and `PYTHON` to the
locked interpreter:

```sh
(
  cd "$PRODUCT" || exit 1
  PYTHONPATH="$PRODUCT/src:$PRODUCT:$CORE/src" "$PYTHON" - <<'PY_REPORT'
import os
from pathlib import Path
import evals
evals.__path__.insert(0, os.path.join(os.environ["EVALUATOR"], "evals"))
from apps.live_control_server.models import agent_turn
from evals.negative_retrieval import report
assert Path(agent_turn.__file__).resolve().is_relative_to(Path.cwd())
assert Path(report.__file__).resolve().is_relative_to(Path(os.environ["EVALUATOR"]).resolve())
# Call report.report_case with the frozen case, rubric, fixture-set digest,
# captured directory and, when available, pinned semantic review.
PY_REPORT
)
```

`EVALUATOR` must be exported for this example. This import arrangement selects
code; it does not attest that runtime, fixture, or capture environment was
correct. Verify the exact source and dependency pins and retain the original
artifacts independently. Missing environment or journal proof stays unproven.

On serving revision `95ee0e6102f77cec1806ccf83b6144e5f7305578`, the
trace-derived `dev-shepherd-catalog-20` case answered with ten names in one
3,759.9 ms local request; the 60-exchange `dev-long-context-reuse` case recalled
the early toll and collector in one 4,492.0 ms local request. Independent
semantic reviews bound to the exact artifacts passed. Their one-case fixture-set
pins were `c8a6c4ece72566709bce5cc949806e81b014aca1c763e0a378bdb16a0d5e1fb0`
and `d3824d95f0bb2e5c96bbefd1492e79939a9b34dbce35393fc06fccafdb29cb25`,
respectively. Both reports remain **unproven**: no catalog discovery, related
page materialization, native Graph event or PDF load was observed by the
covered owners, but the acquisition journal and capture environment are not
complete. These are individual development observations, not independent
held-out qualification. The synthetic request bytes were identical to
previously independently audited requests, so manual audit pauses were not in
these request timings. The reports, reviews, manifests and failure evidence
are retained in the local workstream owner `case-326` and `case-320` evidence
directories; those local paths are not portable benchmark dependencies.

`report.report_case` joins an existing ordinary capture to its per-case probe,
checks the request against the fixture, hashes retained artifacts, and applies
the private rubric without calling a model. Supply the frozen mapping as
`fixture_set` and its independently supplied digest as `expected_fixture_sha256`;
the report checks the mapping digest and case membership as well as the retained
case pin. A missing or mismatched input leaves fixture context unverified.
Missing files are unproven. This
initial report intentionally has no authority to promote manual judgments or a
partial journal to complete. It records observed zero-budget violations and
retains available terminal status and separate discovery/materialization
attempt and exception counts even if required artifacts are missing; those
partial observations cannot qualify a cohort rate. It separately reports
whether the saved primary context and related-source fixture
were bound. Related-page trace and probe identities map to fixture labels only
through the validated stable pre/post inventory; unmapped material remains
unknown for positive controls. It leaves the case unproven because the capture environment and
other required boundaries are not yet independently verified.

`fixture_binding.verify_fixture` checks the complete ordered prior dialogue and
clean page against the captured request, then validates the current turn's
native context receipt and joins it to the turn provenance through the product
owner. It rejects pagination, changed history, intervening turns, and page or
receipt mismatches. It accepts either the older native context response or the
current typed pending-Build response; the latter must also match the captured
conversation ID and pointer revision. Unknown response schemas fail closed.
A pending observation is not native source authority. This proves primary
context only; related-page inventory, prior citations, and the capture
environment still need independent binding.
An existing ordinary captured turn passed this verifier read-only; its fixture
was constructed from that same capture and is an adapter smoke, not a frozen
benchmark or model-quality result.

Run the [mounted Build witness](../../apps/live-control-ui/src/agentInteraction/WorldAgentConversation.planPlay.integration.test.tsx)
from the UI package with `node_modules/.bin/vitest run src/agentInteraction/WorldAgentConversation.planPlay.integration.test.tsx -t 'negative retrieval Build inline'`.
It now lives directly in the shared conversation harness. The old generator
depended on a removed test name and rewrote the owner fixture to inject Build.
The witness verifies the question, local answer across remount, one bound send,
a scripted completed turn after a lost HTTP response, and both messages
after another remount. It checks that no page insertion or duplicate send
occurs. The lost response leaves a separate retained request copy in this
scripted fixture. This verifies transcript display, not recovery cleanup.
Use the [HTTP test](../../tests/test_build_retained_conversation.py) for
server admission and replay. Neither substitutes for live provider evidence.

`controller_observations` projects only fixed choice labels and related-page vote
counts from captured *unvalidated* provider decisions, alongside provider/model
names. These are observations of model output, not proof of accepted decisions
or materialized reads; the latter are reported separately. Arbitrary model text
is not copied into the projection or sent to another model. The fixed source
choices include `current_saved_page`; observing it does not prove that the
current page was read or that other acquisition did not occur. In the supplied
failure, the one captured unvalidated opening selected `anchored`, with six
read and thirteen skip votes; the trace separately recorded six related-page
reads. Those observations do not establish why the later acquisition failed.

`build_http_witness.generate` derives an evaluator-only red/green witness from
`tests/test_surface_native_build_ordinary.py`. Its ambiguous-placement case
requires a completed typed question, no related-page materialization, no
proposal, and unchanged primary page through the ordinary HTTP/APP route. The
owner fixture injects synthetic controller votes and an in-memory native
repository; it cannot prove actual model behavior or deployed UI. Do not run
its default `application_state_dsn` fixture: that fixture creates multiple
physical databases and is paused under the current benchmark resource policy.
The generated witness imports an evaluator fixture that refuses anything but
a live, exact-source workstream owner and its pinned App clone. That fixture
performs a read-only identity check and never creates or drops a database; its
owner/worker integration still needs review. Three provider-free runs on the
same owned clone failed the typed-question expectation with HTTP 409
`build_contextual_placement_unresolved`. The latter two checked that the page
was unchanged and no proposal existed before asserting the response; the
instrumented run observed one catalog discovery and four materialization calls
over two related pages. Case 3 additionally retained the serialized synthetic
controller input before its mock transport. The pinned source, owner ledger,
derived witnesses and failed logs are recorded in the
`https://github.com/Drakosfire/DungeonMindBuddy/commit/a2adc933bfb4d17cc22965dc77b78d6536ad566c` provider-free baseline.
These runs are predecessor-source diagnostic evidence, not a live-model cohort,
current-head qualification or deployed UI evidence.

`frozen_placement_witness.generate` derives the separate frozen development
placement witness from the same owner test and a caller-pinned fixture file.
It verifies the related-page inventory around the measured turn and expects
zero discovery or materialization. The generated test requires the verified
owned App clone and scripted provider/in-memory Core fixture. On predecessor
source it intentionally failed that budget after one discovery and two
materializations, with the proposal path completed. The same proposal was
moved through the App review owner, and the moved position was bound into
apply preparation while the page remained unchanged. It is not a live-model
cohort, independent held-out evaluation, or exact-head qualification. The
owner fixture's later page save simulates author action; the owner asserts the
page was unchanged before that action.
The optional `related_page_vote` parameter selects a scripted `read` (default)
or `skip` vote without changing the related-page fixture. On the same
predecessor source, the skip control still discovered the catalog but recorded
no materializations. This comparison diagnoses the host path under scripted
votes; it does not measure a model's decisions.

`native_graph_probe.observe_native_graph_owners` records direct calls to the
native query, selected-read, authored-reference-read, context-reopen and
authored-corpus-source-read owners.
It retains owner and outcome only, never query text or source bodies. The
ordinary capture writes a separate partial probe artifact; the offline report
summarizes it without upgrading acquisition coverage or a cohort rate. Other
owners and other previously captured call aliases can bypass these wrappers, so zero
records do not prove that Graph or source acquisition did not happen.
The scoped source window also records entries to the pinned App single-source and
revision-source repository code, including aliases bound before wrappers were
installed. A recognized, fixture-bound completed turn can use an observed entry
as an unmapped attempt, not proof of a returned source. Unknown source/code or
interpreter fingerprints, unscoped activity and incomplete windows do not grant
that inference. This diagnostic does not cover unknown batch implementations or all
acquisition owners; no-entry remains unknown. For the separately pinned App
batch code, the window also observes the line after its empty-input return,
including prebound aliases. That entry is an attempt, not evidence that the
query returned a body. A failure before that line remains unknown.

An observed App source-body read by revision and a nonempty batch are also unmapped read attempts; empty concrete batches do not query. Old artifacts without that hook and unobserved aliases remain unknown. A returned batch is not source-specific proof of a required read.
An observed selected Graph, authored Graph, or authored corpus read attempt is scored as an unmapped
acquisition, which proves a violation for a case allowing no reads; it cannot
establish which required source was read. Query preparation alone is not scored
as a source read.
The existing preimported `native_authored_references` reader aliases are observed
when it still points to the original owner; independently replaced aliases are
left untouched.

The `dev-mixed-current-page` development control models a signed-in request
that combined an unavailable reminder with a question about the open page.
The request uses “current page” because the fixture provisioner assigns the
primary page a generic title; it does not claim that the synthetic title matches
the historical Shepherd page. The observed production turn searched the World
and opened unrelated session recaps. Its zero Graph-search budget detects that failure even with partial
capture. The current page is supplied as draft context; the assessor does not
yet map an independently verified saved read of that same page, so it cannot
qualify a saved-page citation or count that read as a proven violation. The
`current-page` allowance excludes this case from the zero-allowed-read cohort
aggregate. With verified fixture binding, the report separately counts probe
attempts whose document ID matches the primary ID. This is diagnostic only:
older probes do not bind world or revision, so those attempts remain unmapped.
New probes record the pointer's world, document ID and registry revision; only
an exact match to a verified fixture is labeled `current-page` as an attempt.
Neither form proves a returned body or completed saved-page read. Preserve
that distinction when interpreting this case; it is not an exact historical
replay and does not establish complete capture.

When the pending Build runtime exposes its direct current-page metadata owner,
the related-page probe also records its entries and outcomes. The report shows
observed direct-metadata attempts separately from full catalog discovery and
body reads. No entry remains unknown: older runtimes, old artifacts, aliases,
other processes and work outside the capture window are not covered.


The `dev-explicit-current-required` and `dev-related-coverage-required` cases
were promoted from a separately authored H2 set after failing on serving source
`e50652d27f6b11dbb424f87f0aadff7cacd8645c`. They are now development
regressions, not held-out qualification. In case 251 the controller selected the
current-page-only scope, then skipped its sole eligible page and the turn failed
before writing; the probe witnessed one direct metadata lookup and no catalog
call. In case 254 the required related page was materialized, but the coverage
decision requested native sources and the turn failed when no native source was
settled. The probes witnessed one catalog call and one page materialization.
Both captures were independently assessed, use partial instrumentation, and do
not prove absence of other acquisition. Their elapsed times included manual
prompt-audit pauses and are not product latency measurements. The retained
synthetic fixtures, request-boundary audits and capture artifacts are in the
local private evidence root `/home/drakosfire/Projects/.codex/buddy-check.current-page-owner.ssCukO`
under `heldout-h2` and `owner/case-251` / `owner/case-254`; that root is
machine-local, not a portable benchmark dependency. Fresh independently held-out
controls remain required.

The explicit current-page development control requires the saved current page.
The report can credit a completed read only when the fixture binding verifies the
clean primary snapshot and the observed materializer both received its exact
World, document, and revision and returned the same identity and computed body
digest. An attempted or failed call, mismatched return, label collision, or
legacy record without returned-body evidence does not earn credit. This proof
does not establish that the acquisition journal is complete.

`current-page` is reserved for the primary work: related fixture sources with
that label are rejected at preflight and during retained inventory verification.
This prevents a different page from being classified as an allowed current-page
read. Legacy captures with that collision remain unproven.

`dev-current-page-partial` covers a current-page-only question with one supported
detail and one explicitly open detail. It requires the exact saved current page,
no related catalog discovery or Graph query, a cited tentative price, and a
specific page-scoped explanation of the missing date. A generic limitation is
not sufficient. A synthetic predecessor run reached the partial branch but
gave only a generic limitation; a later run of the reviewed producer supplied
both details with exact page citations. The same question then completed in the
signed-in app after the producer was deployed in PR #4923. Those are individual
observations, not a cohort rate or a complete acquisition journal; the synthetic
wire-audited timings included manual pauses. The case is development material,
not independent held-out qualification.

The native PDF probe wraps the admitted PDF opener used by Graph reads and
the module opener used by rendering. It records only calls that reach the
provided PDF source loader, including failures, with no inputs or PDF bytes.
A locator rejected before the loader is not counted. These are attempts, not
proof of a returned PDF or source-specific support; prebound aliases outside
these paths, other workers and late work remain uncovered. Legacy artifacts
with no PDF observations remain unknown, and the journal is still partial.

The independently authored H4 run, its frozen pins, observed acquisition stages,
latency limitations and remaining native-Core gap are recorded in the
[H4 observation](../../Docs/Benchmarks/OBSERVATION-negative-retrieval-h4.md).

A v6 source-window artifact also monitors the registered Core PostgreSQL PDF
repository method by its code object, including bound aliases captured before
wrappers were installed. A recognized source/code/interpreter fingerprint and
a scoped entry in a completed fixture-bound turn can demonstrate an unmapped
attempt, including a failed transaction or missing row. It does not show that
PDF bytes returned, grant required-source credit, or count distinct reads. The
callback and source-window observations may overlap and are not additive.
Unknown or changed owners, old artifacts, unscoped/late work, other processes
and zero observations remain unproven. No source content is recorded.

A v7 source-window artifact additionally observes a post-validation metadata
query attempt in the pinned Core PDF revision-listing method, including a method
bound before instrumentation. This is discovery, not a PDF body load, returned
metadata, or source-specific support. It contributes at most one conservative
lower-bound discovery alongside the other native discovery and trace observations;
those observations may overlap and are not added together. Unknown code,
unscoped activity, incomplete turns, and older artifacts do not establish absence.
The source window remains a partial journal.

When frozen fixtures are supplied, capture reads the actual committed primary
page before dispatch and again after the turn, outside the acquisition probes.
It retains only the World, document, revision, and computed body digest. A
fixture-bound completed turn whose exact primary page changed can demonstrate
premature mutation. An unchanged primary page does not prove that other state
was unchanged or exclude a transient write that was later reversed, so it does
not pass the global no-mutation check. Failed postflight, unstarted and legacy
captures remain unknown. These fixture reads do not count as turn acquisition
and do not make the acquisition journal complete.

The ordinary Build route also reads the saved primary page when resolving and
validating the current work. New captures record that route-bound reader's
started, returned and failed attempts in `primary-resolution-probe`, separately
from related catalog discovery and selected-page materialization. A returned
snapshot is a physical primary-work read; it is not another related-source
search, proof of citation support, or a distinct-source count. The probe is
partial: prebound aliases, other owners or processes, late activity, and older
captures remain unknown. It stores no arguments, IDs, source text or digest and
does not make the acquisition journal complete.

The optional SQL window inventories selected Python psycopg cursor API calls
during the turn POST. It groups attempted, returned and raised API calls by
App/Core/unknown connection category and host-only static caller fingerprints.
It records no SQL, query arguments, database identities or returned rows; the
fingerprints and line numbers remain in evaluator artifacts and never enter a
product prompt. Counts are API invocations, not a count of executed queries,
distinct sources, discovery, or materialized bodies. Pending calls, unknown
resumed work, missing driver APIs, overflow and observer errors are uncertain.
Other processes, custom/native driver paths and external services remain
uncovered, so an empty inventory is unknown and it never changes a benchmark
budget or proves a complete acquisition journal. New v2 captures record interpreter
provenance and classify a small set of exact pinned App call sites as page
inventory, saved-revision body, or working-copy body attempts. Unmatched calls,
legacy v1 captures and other interpreter versions remain unknown. These counts
are diagnostic lower bounds, do not imply successful reads or evidence support,
and do not establish that a zero count means no acquisition occurred.
Verification of the remaining boundaries is follow-up work.

A provider-free real-owner check (case 357) ran the serving-source Build work
resolver against the exact synthetic App page on the existing read-only clone.
It observed eight returned cursor API calls across seven caller groups. One
caller reads the saved revision's Markdown; another reads the working copy's
Markdown even though the committed snapshot uses only its working-copy revision.
These are observations of that one owner invocation, not an ordinary model turn,
a count of distinct pages, or a general latency measurement.

A provider-free check (case 363) exercised the deployed serving source on the
same synthetic clone. Its Build resolver classified one saved-revision body
attempt and no working-copy body attempt, with seven other calls unclassified.
This was not a complete turn or a complete acquisition measurement.

New v3 SQL artifacts distinguish calls carrying the measured turn's source
window token from unscoped activity, including setup and foreign threads. In a
fixture-bound completed turn with certain capture windows, an exact pinned
scoped App page-inventory SQL attempt proves at least one discovery attempt
against the negative budget. The report takes the maximum with other witnesses
to avoid counting overlaps twice. It remains an attempt, not a returned page,
required-source proof, a complete journal, or proof of zero reads. Legacy v1/v2
and unknown fingerprints remain diagnostic. Unpropagated threads and other
processes are not covered.

An optional `observe_core=True` capture witnesses transaction admissions through
the known synchronous Core `PostgresDatabase` and scoped-read owners. Before
the turn it checks the pinned loopback Core and dedicated non-writing login.
Inside each observed transaction, it compares the actual database, cluster,
effective and session principals, and transaction read-only setting to that
baseline before yielding the connection to product code. A mismatch fails the
transaction and the Core owner controls rollback. A separate cursor performs
the check; its SQL is excluded from the SQL-window counts. The retained
`core-connection-probe.json` contains only scoped/unscoped counts, a source
fingerprint and failure state; it contains no credentials or identity values.

This is a partial witness, not a qualified environment. Connection openings and
transaction admissions can overlap and are not counts of queries or sources.
Pre-existing aliases, direct connection use, other drivers, pools, processes,
late work and changes after admission may escape it. A non-writing login and
read-only session are checked at admission, not continuously. Witness SQL can
affect transaction timing and snapshot acquisition, and preflight adds overhead;
do not compare these captures directly with uninstrumented latency samples.
Zero observations prove neither no Core use nor complete acquisition coverage.
The report retains and validates this artifact but cannot upgrade the environment
or a cohort result on its basis.

`closed_db_gateway.owned_gateway` is a first, deliberately restricted transport
boundary for an already owned App clone. Its policy accepts only the exact
parameter-free `SELECT 1`, `SELECT 17`, `BEGIN`, `COMMIT`, `ROLLBACK`, and
idle `DEALLOCATE ALL`
statements. It rejects other SQL, bound values, COPY, cancellation, replication,
unknown protocol and pipelining across Sync before forwarding. It retains only
query hashes, categories and outcomes, never SQL text, values or credentials.
The gateway binds each backend to the owned clone and refuses a transport seal
if the worker, sessions, protocol or cleanup are unsettled. Its backend has a
three-second statement timeout, so it does not preserve arbitrary production
session settings or latency. It is not an
application-SQL allowlist and cannot run Buddy turns.

The internal gateway constructor also supports an experimental exact
saved-revision query pinned to a trusted host-supplied UUID. Its binary or
canonical-text parameter must equal that UUID; other SQL and bindings are
denied before forwarding. This is not exposed by `owned_gateway`: a caller
would first need to prove that its pin names the intended synthetic fixture.
The database login remains privileged, and this isolated query does not establish
row security, ordinary-turn parity, complete source coverage, or a benchmark
result. Never derive the pin from worker input.

The experimental `clone_role_profile` installs only a host-pinned synthetic
revision read profile on the existing owned App clone. Its immutable private
receipt records clone identity and previewed database states before commit.
After a worker interruption, a later worker under the same exclusive clone
owner can reconcile that receipt: exact baseline and cleaned states are no-ops;
the exact installed state can be removed; any other state is quarantined.
If baseline and cleaned states are identical, recovery reports only `inactive`;
it cannot infer whether installation occurred before a crash.
Recovery refuses other live clone sessions, changed endpoint or database
identity, unexpected grants, policies, owners, role metadata or column ACLs.
The session check is point-in-time, not a connection admission barrier: the
exclusive clone supervisor must prevent another worker or session from starting
throughout installation and recovery.
The retained clone can have a different ACL representation after cleanup;
the receipt records the exact expected post-cleanup state. Do not delete a
receipt while this clone is retained.

This narrowly scoped profile does not validate fixture provenance, secure the
privileged session user from `RESET ROLE`, attest the worker, or authorize an
ordinary-turn run. The caller must validate the synthetic fixture and implement
those boundaries separately. It does not establish complete retrieval evidence.

`profiled_gateway` combines an active fixture profile with the closed gateway.
It checks the profile before listening and again for each backend, then sets
and verifies the restricted effective role before admitting worker SQL. The
closed policy rejects role-changing statements and still accepts only constants,
transaction controls, idle deallocation and the pinned revision query. The session user remains
privileged, so bypassing the gateway would bypass this protection. The owner
must prevent profile changes and other session admission for the full run;
receipt integrity and fixture provenance still depend on the trusted host.
Role admission performs additional SQL, so its timings are not comparable to
uninstrumented production latency. This is not an ordinary-turn runner or a
complete acquisition journal.

Run its client only in a separately verified network-isolated worker with a
read-only mount of the private socket directory and no database credentials,
Docker socket, source data or provider credentials. The host process and its
database credential are trusted. The transport seal does not attest the worker,
container, provider or source coverage; it is not a complete acquisition journal
or a benchmark result. A future integrated runner must enforce and prove those
boundaries, audit any expanded SQL policy and bind fixture source identities.

A provider-free case 364 checked the deployed-source inventory owner against a
single synthetic World on the retained read-only App clone, with a one-row
limit. It classified one scoped page-inventory attempt and two unmatched calls.
This is an owner check, not a model turn or complete benchmark.


### Plan opening scope fence

The Plan navigator and App initial corpus-search grant reject a new lexical
search after an admitted clarification, conversation-only, saved-page-only,
or unresolved opening. The source-needed contrast remains eligible at this
boundary. [Focused owner cases](../../tests/test_native_plan_graph_need.py).
These cases exercise the grant and navigator fence. Ordinary signed-in
telemetry still owns the end-to-end acquisition count.

The registered Lantern Quay different-source case now has a two-turn
[ordinary Plan HTTP control](../../tests/test_plan_authored_references.py).
The first turn reads the First Lantern Quay Record. The follow-up sends the
retained first answer to the decision transport and admits reads of the
Second Lantern Quay Record. The control checks one saved-page catalog discovery
per turn, observes which page the source owner materializes, checks for corpus
search and Graph grants, and reopens the second record's exact revision and text
from the completed reply. The decision and writer responses are scripted at
the provider transport. Live model selection, signed-in browser coverage and
whole-turn acquisition telemetry remain to be verified.
