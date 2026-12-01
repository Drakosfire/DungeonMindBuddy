# Recovery: start writing on an empty current page

**ACTIVE for serial release.** #5253 is live at
`1c30d78f68a64fad8bc45b3f659d9cefc8d50bd2` via
[deployment run 145](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46555899160),
with matching staged/live receipts and passing public readiness/auth checks.
This branch incorporates that exact live revision and targets the dedicated
`codex/recovery-live-release` branch. Its runtime/test tree is unchanged from
reviewed `df955c1644e48af599b928736cfac9eb1182f3a0`; only the predecessor's
release handoff changed. Recheck exact-head independent review, applicable
checks, current live parent and compatible rollback before release. The #5261
successor follows after this release and must be requalified against its actual
live parent. Automatic placement and signed-in Stafl acceptance remain open.
Use the same bounded publisher configuration procedure as the predecessor and
restore the prior selection after verified source selection; preserve any
independent intervening configuration change. The newer retrieval branch is
not part of this release and must later reconcile against the live source.

**Earlier stack state (superseded by the serial release above).** Parent
[#5253](https://github.com/Drakosfire/DungeonMindBuddy/pull/5253) is pinned at
`76e3eeb0b7ed231efd82a2eed73d3b087be6eaa2`; this branch merges that exact
parent without rewriting the prior draft. The parent passed source review and
focused integration checks but is not merged or deployed. This child requires
fresh exact-head review and verification. The user authorized the empty-page
workflow and review of page-target choice. Extend the current capture to offer
and apply captured, whole-page and page-end targets on genuinely empty pages,
keeping numeric positions host-side and preserving no-op, stale and unsupported
controls. The parent is independently source-reviewed but held pending serving
parent reconciliation. Merge order is requalified #5253, then this PR after its
own rebase and review. Verify candidate-specific prompt exposure and compatible
rollback; inherited legacy exposure is a separate required successor. The
serving parent and publisher constraints remain unresolved.
Automatic placement and signed-in production acceptance follow separately.

**Stacked successor and lease transfer.** The authorized automatic-placement
successor may start on this reviewed branch before this PR lands. This lane
transfers `BuildComposeProposal.tsx`, its focused test,
`BuildPageProposal.test.tsx`, `tests/test_native_build_work_view.py`, and the
affected action/benchmark entry to
`codex/recovery-auto-blank-placement`; it will not edit them while that successor
is active. The test-file transfer permits a focused real App page-owner conflict
case for distinct simultaneous blank-page proposals. The successor additionally owns
`BuildPageProposal.tsx` and its own handoff. The parent has settled its
action/benchmark entry. Scope is fresh-send automatic
placement into a captured truly blank page using existing review and save
owners. No shared conversation controller, server schema, provider or retrieval
file is transferred. Its pinned handoff must define exact authority, lifecycle,
validation and remaining reload/recovery gaps before code changes. The parent
is this PR at the commit containing this transfer; the merge/rebase order is
#5253, this PR, then the automatic-placement successor, with exact-head review
and the actual serving/publisher/rollback gates re-established at each step.
The child cannot merge or activate in production before both predecessors land.

Exclusive expected writes: this handoff; `buildComposeBridge.ts` and its test;
a test-only
`apps/live-control-ui/tests/fixtures/blankBridgeWitness.ts` for the joined
editor/App ownership check, with the shared ordinary HTTP fixture read-only while the successor owns the
focused synthetic HTTP test file.
Reconcile the prior standalone HTTP test with the existing classified owner
without dropping its coverage. Do not edit #5250-leased files or activate a new
server contract. Use the frontend verification lock and one owned disposable App
clone if DB checks are needed. Prove empty/whitespace, structured/nonempty,
read-only and stale controls, each offered target's exact apply, reference
preservation, replay, Save/reopen and no duplicate insertion at the real owning
boundary. Record scripted and actual-provider evidence separately. Review the
exact cumulative head independently. The production workflow remains incomplete.
The review/save test file was added to verify this same page-placement outcome;
the changed-file lists of #5243, #5244, #5245, #5241, #5250, #3824 and #3867
show no overlap at the time of this extension. Recheck before integration.
The uniquely named fixture may only receive synthetic data; run it under the
frontend lock and the same owned App clone, and remove its scratch output.

The user's one-shot question about current `main`, the governing `AGENTS.md`,
lessons and shipped work was answered after fetching `ea7cd997fa55`; do not
repeat it on continuation without new evidence or another request.

## Historical hold and evidence

The previous hold is superseded for bounded implementation, not release. Independent review
of `9cfbeaf763f4` found that the captured-caret route itself projects the
host-owned numeric caret into the native writer's model-visible `edit_target`.
This violates the prompt-context boundary. A privacy-safe, historical-reader
and rollback-compatible writer projection must be qualified before release.
The production recovery goal remains active.

The former serial bounded assignment was: the user authorized the
general recovery objective through production and clarified that a blank active
page is a usable writing destination without another placement question. This
lane is `codex/recovery-blank-page-serving`, based on observed serving source
`ebf542fa23a71a537d7c3b8b45fba56302669722`, in the current isolated checkout.
Recheck the actual serving parent and active leases before integration or release.
The reader-only clarification draft #5245 is held with its lease released.

## Outcome and boundary

On ordinary Build Send from an editable truly empty page, a request to write on
that page can use the existing captured insertion, source acquisition, proposal
and editor owners without asking the author to choose a location. The user's
direction also requires starting the writing without further input. Existing
Build Review requires a separate action, so this first slice alone does not
complete that outcome. A serial follow-on must assess automatic draft placement,
including the existing Write/Propose backlog and receipt, Undo, stale-target and
Save boundaries, and establish its own ownership and delivery plan. Explicit
discussion remains discussion; a nonempty, structured, stale, read-only,
foreign, or changed page must not gain
empty-page authority. Do not make a corpus-specific or utterance-specific rule.
The failed turn's private retained snapshot contains one whitespace character;
its write capability was absent. The old capture eligibility rejects root empty
paragraphs and the prose catalog has no passage to select on a blank page.

**Review HOLD on the reviewed head:** Independent review of `fbe684156ed1` found that explicit
whole-page and page-end requests remain unavailable because blank Markdown does
not produce those offers. It also found that multiple empty paragraphs were
excluded; the current unreviewed work addresses that second case. An attempted
offer expansion was not retained: for a non-contextual capability the native
writer currently includes `page_body_offer`/`page_end_offer` objects containing
numeric editor offsets in the serialized model packet. That conflicts with the
prompt-context boundary. The writer owner and its existing persisted request
proof/readback must be audited before enabling those offers; do not add offsets
to a model-visible request or weaken historical checks. This is an implementation
and review gate, not a completed blank-page fix. The earlier proposal split off
explicit page-end and whole-page instructions. That split is superseded by the
current bounded stack above, which includes them and requires fresh review.

The subsequent `9cfbeaf763f4` review found the captured-caret alternative also
leaks `basis.caret` through `native_build_work_view.semantic_frame`, even without
page-wide offers. The previous proposal to deliver this producer first is not
safe. Replan the serial chain around a compatible model projection reader and
writer prerequisite before any producer activation; include exact serialized
requests, nested state, historical replay and rollback in its proof.

## Earlier ownership and sequence (superseded)

The following describes the earlier serial assignment. The active write lease
and stacked parent at the top of this document replace any conflicting scope,
fixture ownership or order below.

Own the non-image empty-page eligibility and capture transport in
`apps/live-control-ui/src/buildSurface/buildComposeBridge.ts` and
`apps/live-control-ui/src/planSurface/components/BuildComposeProposal.tsx`,
their focused tests, the relevant action catalog and benchmark coverage, and this
handoff. Image operations and the shared conversation controller remain outside
the lease. Current #3867's latest pinned continuation leases only its handoff
and `evals/inline_prose_targeting/**`; its prior isolated prose work is reference
material, not a dependency. #5241 owns source-append persistence. Recheck active
PRs and splits before any additional path is touched. If the change needs a new
durable wire, server behavior, another capability or shared controller edit,
checkpoint its ownership and compatibility before expanding the assignment.

The same slice also owns a new standalone
`tests/test_recovery_blank_page_http.py` adapter for the proved synthetic HTTP
boundary. The shared `test_surface_native_build_ordinary.py` remains read-only
because other active assignments use it. The adapter must guard its exact
fixture-source substitutions, preserve the real auth and database owners, and
label scripted decisions and writer output. #5241 and #5247 do not write the new
test path; recheck other active leases before any further expansion.

Use the existing snapshot-bound insertion capability only if the real editor
and server contracts prove it safe for an actually empty page; do not forge a
selection or invent a paragraph. Test ordinary Send through the actual bridge,
server decision and proposal receiver, including blank/whitespace controls,
discussion, populated and unsupported pages, concurrent edits, and wrong or
read-only contexts. Prove source-backed generation, review/apply, Save and cold
reopen through the owning workflow using disposable state; distinguish model
routing evidence from scripted controls. Audit prompt context, replay and old
reader compatibility. Collect focused exact-head checks, independent review,
required hosted checks, compatible rollback, and signed-in production evidence.
The earlier plan assumed one serial PR and no unmerged parent. The active plan
uses the pinned stack above; reconcile the serving parent before delivery. This slice is not completion of
the broader recovery-loop goal.

The following proposed successor sequence is superseded by the writer-projection
prerequisite above and is retained only as a review map. The automatic-placement
successor was proposed as serial after #5249 has been reviewed,
merged and qualified at its actual serving revision. Base its eventual branch
on that serving revision, not the unmerged PR head. The existing review `keep`
path prepares a receipt, applies the editor transaction and then saves and
confirms it; merely invoking that button automatically would also trigger a
Save. The successor must decide and verify the intended draft/save lifecycle,
reconcile an unknown apply or save result on reload, preserve Undo and other
content, and fence changed pages and concurrent tabs. Do not dispatch it under
this lane's current write lease.

Then address explicit whole-page and page-end requests with a separately pinned
serial writer/offer successor based on the actual serving revision produced by
the automatic-placement slice. Determine whether its prompt-projection and
historical-reader changes require a reader-first stack, naming any parents and
rollout order before implementation. Preserve current page-body reference and
page-end prefix checks and prove existing nonblank and blank cases, source
access, exact offsets held only by the host, old-record readback and rollback.

## Initial component evidence

On the initial uncommitted implementation, five selected Vitest cases passed
(114 filtered): the real editor capture/insertion and its stale, populated,
structured and read-only controls; empty capture transport and discussion; and
three existing contextual Send controls. The run used Node 24.22.3 and a
dependency tree with a matching package-lock, linked into a temporary local
node_modules directory and removed afterward. A first attempt failed before
test collection because Vite tried to write through a read-only shared
dependency link; the successful run used local temporary Vite state. These are
component results, not exact-head, Node 22, ordinary HTTP, model, persisted Save,
or deployment evidence. The empty capture uses the already supported captured
caret wire, not a new paragraph catalog or durable schema.

An isolated Python 3.13.12 schema probe with the locked Core `85d8835`,
WorldKeeper `1eeb283` and GenerationEngine `bd4abcd` source pins accepted a
one-newline draft through both `BuildWriteCapability` and the existing
`BuildDocumentProposalRequest`, preserving the captured caret. The disposable
source export was removed. A prior attempt using an older installed Core failed
to import `AssertionV2`; it is not counted as evidence. Schema validation does
not prove the ordinary route, model decision, persistence, or application.

The application TypeScript project passed at code-identical head `a979fb8ee282`
with Node 24.22.3 and the matching-lock dependency tree. Its first invocation
could not write a build-info symlink in the read-only shared dependencies; the
successful retry used a separate temporary build-info path. The temporary links
and build info were removed. The required Node 22 environment is not established.

A synthetic ordinary-harness check at `f1658d12323f` used one freshly created
disposable PostgreSQL 16 App clone and the locked Python source pins. It failed
before provider dispatch with `Plan source inspection requires GM authority`:
the reused harness did not supply the now-required native GM principal. No
ordinary blank-page claim follows. The clone/container stopped; its data was
root-owned and the first scratch cleanup failed, then the exact verified owned
directory was removed using a temporary root container. A retry must use the
actual authenticated HTTP fixture and preserve the GM/source authorization,
not bypass the gate or treat this failure as a blank-page regression.

An authenticated synthetic HTTP fixture then returned 503
`build_jev_delivery_failure` before a proposal. This second disposable
container and its scratch were removed. Allocating a second clone after tearing
down the first did not follow the workstream's single-clone retry rule. Further
database checks must retain one explicitly owned clone across cases and retries;
do not silently treat either failed run as positive evidence.

A one-clone comparison then showed the blank request failed in the synthetic
writer while the populated control passed. The test had changed the request
after the fixture froze its expected populated draft, so its fake writer
assertion rejected the actual blank context. A corrected temporary adapter
created the blank draft at fixture setup and adjusted only a nonempty substring
count assertion; the writer still checked exact `current_draft.markdown`.
Blank and populated cases then both passed through authenticated ordinary HTTP
to a persisted proposal (2 passed, 2 Pydantic serializer warnings), using one
disposable App clone, in-memory synthetic Core, locked source pins and scripted
decision/writer transports. The captured blank digest reached the reservation;
the proposal remained unapplied. The clone, container and temporary adapter were
removed. This is not real-model, source citation, frontend-to-HTTP, automatic
placement, Save/reopen, or production proof. The fixture comparison explains
the synthetic 503 and does not explain any separate production failure.

The equivalent checked-in `tests/test_recovery_blank_page_http.py` adapter
subsequently passed both cases (2 passed, 2 serializer warnings) against one
fresh isolated App clone at the code-identical `002360891ec4` plus the new test
and handoff edits. Its PostgreSQL container, clone, and temporary files were
removed after the run. The shared fixture and production authorization paths
were not edited. This proves the same scripted HTTP boundary described above;
the remaining live and product claims are unchanged.

After adding a joined real-editor-bridge to Send-preparation case, six focused
Vitest cases passed (114 filtered) using Node 24.22.3 and matching-lock
dependencies. This checks the actual bridge-to-transport capture, but still
does not join the browser to HTTP or execute a provider.

After the first review, the scoped capture was expanded to multiple unmarked
empty paragraphs, and the test explicitly records that page-body and page-end
offers remain absent. Six selected Vitest cases passed (114 filtered), including
real insertion into a multi-paragraph empty draft. A short-lived attempt to add
those offers passed focused editor tests but was removed before commit when the
model-visible offset issue was found; that attempt is not delivery evidence.

## Current stacked development evidence

On the uncommitted stacked candidate, 16 focused UI cases passed (159 filtered)
with Node 24.22.3 and the lockfile's dependencies. They cover blank, whitespace,
multiple-paragraph and plain block-ID captures; body/end preparation and apply;
sidecar arrival; concurrent edits; existing nonblank/reference controls; and
real Send preparation. Three mounted review cases execute `saveBuildProposal`
with mocked Save and committed readback, construct a fresh editor from the mocked
saved Markdown, and check a second review does not save again. They do not prove
a real backend commit, durable review receipt or duplicate prevention after a
cold session. Presentation sidecars are excluded from blank-page authority.

The UI app TypeScript project passed. An extra ad hoc test-file type check remains
red with diagnostics throughout existing tests; new test-line diagnostics were
corrected, but this custom check is not claimed green. Initial setup attempts
failed because `npm` was absent from PATH, peer resolution needed the existing
legacy mode, Vite's cache was outside sandbox write access, and the first TypeScript
invocation disabled required incremental compilation. The successful locked
run used disposable scratch. The CI inventory check remains red: three
unclassified image tests and one duplicate classification were all present at
the pinned parent. The blank HTTP regression was moved intact into the already
classified `test_native_build_work_view.py`, avoiding a new inventory entry.

Five focused synthetic authenticated HTTP cases passed, with five existing
fixture serializer warnings: the original blank/populated comparison and
captured, body and end target results. These inject offers into the request and
script decisions; their actual nested and top-level writer packets contain
semantic choices rather than host positions. They do not join the frontend to
HTTP, establish real-model target choice or prove source citations. A later
development run extended the three target cases through the real page commit
and review owners: all three passed, reopening the committed page and review
through fresh calls and replaying the same prepare/confirmation without a second
writer call. The editor postimage digest is synthetic, so this does not prove a
joined editor transaction or cold browser/session recovery. The App clone and
frontend scratch remain owned until final exact-head checks. Actual joined Send,
cold browser/session replay, retained-sidecar
behavior, automatic placement, real providers and signed-in production
acceptance remain unproven. No current-head or release claim follows yet.

Three additional development cases passed on the same owned clone with a
test-only jsdom witness using the real editor bridge. The witness's captured
basis and offers entered authenticated synthetic HTTP; after the scripted
target result, its actual editor postimage hashes and Markdown entered the
real review and page commit owners. A fresh witness process reopened committed
Markdown and recognized the retained postimage before idempotent confirmation.
Python coordinates the seams; this is not the ordinary browser Send, actual
review UI recovery or real-model choice. The joined test explicitly skips when
locked frontend dependencies or `flock` are unavailable; a skip is missing
evidence, not a pass. Final exact-head checks and independent review remain.

An additional bridge review found that programmatic transactions did not check
TipTap's own editability flag independently of the surrounding `canEdit` state.
No production shell mismatch was demonstrated. The candidate now requires both
for writable capture, restore and apply; read-only context capture and inspection
of an already-applied result remain available. Nineteen focused UI cases plus
one mounted read-only recovery case passed on the uncommitted correction.
