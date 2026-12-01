# Shared retrieval checkpoint

This is the serial contract after #5091. The user authorized one retrieval system across Build, Plan, and Play. The placement gate merged as `6a650b40b6bde01588bd3351ff7a229397ecb016`. The exact utterances and retained editor projection are in the [Stafl fixture](../Experiments/FIXTURE-Stafl-retrieval-continuation.md).

## Delivery order

1. Make the existing App checkpoint lifecycle follow checkpoint ownership. Keep one set of append-only rows, one ordered reconstruction, and one retirement mechanism. Verify normal renewal, stale claims, interruption, takeover, rollback, and reset before activating any additional surface. A turn with no checkpoint keeps its established storage behavior.
2. Wire the ordinary source-required Build and Play paths to that owner alongside Plan. Keep the existing surface-specific intent, principal, page and scene authorization. In particular, the pending Build World → conversation → turn lock order and live page-access checks before and after materialization remain in force. Remove superseded retrieval writes when all callers use the shared owner.
3. Make the common retrieval result distinguish terminal completion from a final selected read batch. A batch finishes once its reads settle. Complete the isolated Stafl and cross-surface checks after integration.

## Checkpoint contract

- The durable claim key includes the World, conversation, turn, revision, and attempt. Advance the ordered checkpoint and turn revision atomically. Check expiry at the same boundaries as today.
- A source grant commits before materialization. The corresponding observation commits separately. After a crash, reconstruct the exact prefix and suffix. An unresolved grant remains visible. An acknowledged observation appears once. A stale attempt, revoked access, or rolled-back transaction cannot publish an observation.
- Keep all full-history semantic checks and authority binding in the first storage slice. Moving incremental validation into a later slice allows the effect of storage to be measured separately.
- Audit object reads, retry/takeover, expired Graph and Rules interruption, claim failure, claim renewal, conversation reset and erasure, and the writer handoff. In the current repository, renewal, canonical settlement and expired Graph interruption have explicit Plan surface checks. Canonical settlement must prove the exact ordered execution before retiring its suffix. The database must refuse competing writes to the inline execution while the checkpoint is live.
- Reuse the existing checkpoint protocol only after proving exact packet bytes and source spans from equivalent frozen inputs. Run the two exact Stafl utterances with the historical editor projection and one explicit-anchor companion. Also qualify ordinary source-required Plan and Play with surface authorization denials. Report measured source materialization, validation, persistence, reads, calls, and latency. Keep primary data unchanged.

## Lane boundary

The first runtime slice owns App checkpoint lifecycle and its focused owner tests. It depends on this contract and must be settled before Build or Play activates checkpoint storage. The Plan hot-path drafts or proposals #4551 and #4540 overlap the repository or session and must be checked before leasing those paths. Application-state connection pooling in #4550 is independent and outside this delivery. This document grants no concurrent write lease. Before each slice, pin its exact branch/base, affected paths, verification cases and owned disposable evaluator database. Use one clone per workstream, close workers before dropping it, and retain the teardown proof.

### Build final batch

The serial successor to #5099 is `codex/build-final-retrieval-batch`, based on
`03ce7f20fe25`. Its write set is the pending Build retrieval driver, the App
native retrieval contract, batch closure, pending execution codec, source-free
binding and service, the two existing Build verification files, and this handoff.
The new pending Build decision version records the post-read plan. A successful
batch closes through the same proof and event as Plan, under Build's live claim
and page access fence. Existing decision versions keep their exact wire semantics.
Run the focused tests in an owned disposable App clone using retained synthetic
provider and source fixtures. Verify interruption after grant and observation,
exact writer handoff and source reopening, and no controller call after a settled
final batch. The complete Stafl and Play qualification follows this slice.

Before enabling producers on a mixed deployment, every concurrent and rollback
reader must accept the new Build selection and conclusion events. Otherwise
drain the affected work and retain a compatible reader for completed turns.
An unresolved Rules grant blocks both explicit finish and final-batch closure.

### Play final batch

The serial successor to #5100 is `codex/play-final-retrieval-batch`, based on
`76bec68d92d9`. It owns Play's versioned retrieval ballot, the shared closure
admission and locked Rules check, the ordinary Play test and this handoff.
The persisted Play intent must authorize source reads before a prospective
ballot can be issued or accepted. The existing driver and App closure settle
successful reads. Unsupported or incomplete selections stay in review.
Verify ordinary source and Graph selections, a Rules selection that still
requires review, source-free turns and rejected proof. Reopen the exact Play
citation as GM and verify denial as player. Run the focused checks on one
disposable App clone. Concurrent and rollback readers need the new Play
decision codec and must accept Play’s stored V2 selection events.

### Stafl ordinary replay

The serial successor to #5101 is `codex/stafl-shared-retrieval-replay`, based on
`542c871cd2d0`. It owns the existing ordinary Build fixture, the Stafl evidence
record, and this handoff. Use the same HTTP entry point for the original
placement question, the whole-page continuation, and an explicit insertion
companion. The synthetic provider transport verifies runtime routing and
boundaries. It does not measure live model quality or latency. Count historical
source operations and distinct attempts from the two retained trace exports.
A separate verified proposal citation owner is required if native recap
evidence cannot currently be selected and reopened from an authoring proposal.

### Build recap citations

The serial successor to #5102 is `codex/build-proposal-recap-citations`, based
on `0b1e367ce3e3`. It owns the Build proposal citation contract, its view,
the existing native-body reopen boundary, and focused component and Stafl
verification. The proposal can cite exact offered sections. Its immutable result
binds the read ID, section ID and excerpt digest. Reopening starts from the
completed authoring turn and uses the existing Core access and extent checks.
The recap grammar is versioned so retained proposal requests keep their original
page-only citation schema. Whole recaps and carried prior claims are not offered.
Check the saved-page citation control, the Stafl preview and exact reopened
bytes, and player denial. Concurrent and rollback readers must support the
optional recap citation field before it is written.

### Stafl confirmed save

The serial successor to #5103 is `codex/stafl-confirmed-save`, based on
`d08d37e0079d`. Scope covers the ordinary Stafl fixture, action catalog and
pinned evidence documents. The test uses the existing Build review HTTP
boundary, workspace page commit and citation reopen. Check that prepare
requires the bound target and leaves the committed page unchanged, Save
produces one revision, confirmation is idempotent, and citations remain
exact after reopening. Use synthetic provider transports and one disposable
App clone. This slice changes verification only.

### Shared Graph object navigation

The serial successor to #5104 is `codex/shared-native-object-selection`, based
on `8f57d98a5fa1`. It owns Graph offer and examined-state assembly in the
pending Build driver and shared Plan/Play driver. One host projector reads
durable grants and observations and one formats object choices. Keep each
driver's validation and access boundary. Verify the existing fanout ballot,
ordinary Build and Play citation creation, and the Plan mixed Graph/source batch
in one disposable App clone. The Build reopen probe reached the existing
assertion route and got a 409. That route reads the shared receipt query, which
a pending Build receipt does not carry. Fix this separately at the query
resolution owner and verify reopening. The older deferred Build fixture's
response envelope mismatch reproduces on the parent.

### Reopen pending Build Graph evidence

The serial successor to #5105 is `codex/pending-build-graph-citation-reopen`,
based on `c2fca724a93f`. It owns exact settled query resolution for Graph
read admission, citation opening and assertion trace replay. Scope covers
the effective query and trace projection owners, the existing assertion
replay adapter, and the focused pending Build HTTP fixture. Reuse the
validated pending source settlement, preserving historical query readers,
attempt fences and current Core access. Verify byte-exact source reopening,
player refusal and replay of the exact retained assertion on a disposable App
clone.

### Frozen Stafl completion comparison

The serial successor to #5107 is `codex/stafl-frozen-writer-parity`, based on
`452668a4d2c7`. It owns the existing Stafl test and its evidence record.
Reuse the same isolated App clone for two equivalent source fixtures. Compare
the ordinary Build explicit-finish and final-batch paths with frozen decisions.
Require byte-identical outgoing writer requests, exact source reopening, and
one fewer Jev call in the continuation. Report timing from the same run and
label the local provider-free evidence.

### Shared selected Graph reads

The serial successor to #5109 is `codex/shared-selected-graph-reads`, based
on `169b2c2df245`. It owns the Graph tools dispatch in the pending Build and
Plan/Play drivers and their common Graph navigation module. Both drivers
commit a grant before materializing the exact selected records, then commit
the observation using the same host implementation. Build retains the
locked access callback, and Plan/Play retain the measured append fence.
Verify ordinary Build, Plan and Play Graph acquisition plus the focused
pending Graph recovery, revoked access and expiry cases. This slice does
not change persisted shapes.

### Shared final-batch dispatch

The serial successor to #5110 is `codex/shared-retrieval-completion`, based
on `4e36c4dedab9`. It owns the host final-batch dispatch and the two existing
retrieval driver call sites. Both use the same closure predicate and durably
commit before declaring retrieval finished. Keep the existing Build access
callback and Plan/Play claim path. Verify exact Stafl writer bytes, ordinary
Play Graph retrieval and the Plan closure failure controls.

### Shared outer retrieval loop

The serial successor to #5113 is `codex/shared-retrieval-loop`, based on
`71eb1fb4c569`. It owns the two retrieval run loops and the renamed shared
runtime module. The runtime advances from a recovered or just-acknowledged
selection, supplies one next dispatch, and terminates when advancement yields
no dispatch. The surface callbacks retain their existing ballot preparation,
access, recovery checks and provider lifecycle. Verify exact frozen Stafl
requests, ordinary Play Graph and clarification, and mixed Plan Graph and
source reads in the shared isolated evaluator.

### Stafl recap corpus scale

The serial successor to #5115 is `codex/stafl-corpus-scale-replay`, based on
`4d54406d8300`. It owns the existing Stafl test and evidence record. In the
ordinary Build fixture, admit the original top-level tracked Longmont recap
Markdown once per unique body. Keep normalized and archived versions outside
the admission set. The complete Session 3 source replaces the small excerpt
fixture for this run. Use the existing provider-free transports and one
disposable App clone. Check the real selected citation, save, and readback.
Report actual local read and call counts and timing, separate from the
retained hosted reference.

### Stafl host-stage evidence

The serial successor to #5116 is `codex/stafl-host-stage-evidence`, based on
`91f1bbfc3c15`. It owns the existing Stafl replay fixture and continuity
evidence record. Use the existing host span observer during both ordinary
HTTP submissions, with a single owned disposable App clone and pinned recap
inventory. Report inclusive intervals separately from end-to-end elapsed
time. This slice changes verification only.

### Durable retry after a source append

The serial successor to #5117 is `codex/verify-retrieval-checkpoint-retry`,
based on `bab54daab69c`. It owns the two interruption arms of the existing
ordinary Build test. After committing a source grant or observation, load
the suffix on a new database connection and retry the same append with a
fresh service instance. A stale revision must fail. The current revision
must return the same ordered execution without a second event or source
read. The test then interrupts the worker and verifies checkpoint retirement.
Both isolated cases passed. No runtime change.

### Finish a recovered settled batch

The serial successor to #5120 is `codex/recover-settled-retrieval-batch`,
based on `53dd39e0c109`. It owns the pending Build driver and its focused
recovery ordering test. On restart, attempt the existing fenced final-batch
proof before rebuilding source offers. Failed or incomplete proof continues
through the existing read owner. A proven closure commits once and goes to
the writer without a new source offer or Jev dispatch. No persisted shape
changes. The regression isolates the driver ordering from the APP closure,
which remains covered by the ordinary checkpoint cases.

### Hosted serving cutovers

The serving parent for this overlay is `854be61f9c68`. The first release
ports the shared checkpoint and citation readers and retains the existing
Build and Play producers. The previous serving image cannot decode new Build
selection and batch-conclusion records or proposals with bound citations.
Draining alone leaves completed records on disk, so it cannot establish
rollback compatibility.

Independently verify and deploy the reader release through the ordinary image
publisher and deploy workflow. Confirm the healthy live image and use it as
the rollback pin for the producer release. The producer release restores the
qualified Stafl implementation at `8be7514f6759` against the reader release.
Verify the two Stafl turns, interrupted settled-batch recovery and exact
reopening using isolated App state. Validate reader access to completed
producer records and recovery ownership of interrupted work before activation.
No migration or edits to primary data are part of these overlays.

### Single construction of admitted source members

The authorized serial successor to #5325 is
`codex/native-discovery-member-once` at base `051a9a47cea5c7244d31b12206ee46551642a305`.
It owns this section and `native_corpus_source.py` in the Buddy DungeonMind
integration. Construct the final immutable source member directly, deleting
the temporary member dump and second complete validation. Keep the exact
artifact, revision, section bytes, original access interval, and registry
checks. Use the existing native capture and source navigation cases for
foreign labels, corrupt source, changed binding, and exact labelled wire
identity. The wire case uses one isolated App fixture clone and tears it down.

### Resolve the body batch selection once

The serial successor to #5326 is `codex/native-body-batch-selection-once`
based on `fc77584731`. It owns the shared APP native-read producer and this
handoff. Resolve the current typed selection once per transaction instead of
once per passage. Preserve exact handles, one controller, contiguous order,
unresolved-grant recovery, and serialized grant and observation events. The
retained release cohort includes 35 Q01, 103 Q04, and 104 Q09 section
observations. Use the existing focused selected-batch and interrupted
ordinary recovery cases on one disposable App clone before merging.

### Verify the retained body catalog directly

The serial successor to #5327 is `codex/verify-retained-body-catalog-directly`
based on `137d79b130`. It owns native corpus catalog verification and this
handoff. Delete reconstruction of a second validated catalog at passage
settlement. Verify the body and original access interval, compare the exact
selector-derived geometry and lengths, and verify the retained digest and
proof epoch. Existing retained selectors and serialized catalog commitments
are unchanged. Verify exact UTF-8 offsets, forged boundaries, and the
ordinary interrupted batch and Stafl recovery checks.

### Check prior reads before resolving coverage catalogs

The serial successor to #5328 is `codex/source-coverage-require-prior-read`
at `df3c003f85`. It owns the shared source coverage check and this handoff.
Delete catalog reconstruction from queries with no eligible prior read.
Keep the exact-revision, extent, selection, historical inspection, and
before-sequence checks on the surviving reads. Verify retained ordinary
Build, covered full-source selection, interruption, and Stafl recovery.

### Batch issued passage progress across the durable group

The serial successor to #5329 is `codex/batch-issued-passage-progress` at
`661bbd1f5d`. It owns shared corpus navigation, its diagnostic progress formatter, the
UI activity projection, and this handoff. Mark multi-body requests as
queued to distinguish them from a read currently in progress. Publish
the exact ordered issued requests together after committing their grants.
Delete one diagnostic transaction per distinct body within that group. On
interruption, distinguish issued grants from the prefix that settled. Keep
the source grant and observation commit boundaries and full-document scope.
Check ordinary passage progress, failure-prefix recovery, and Stafl.

### Reuse the locked Turn for writer admission

The serial successor to #5331 is `codex/reuse-locked-writer-admission-turn`
at `b4bb7ba88c`. It owns the pending Build writer admission call site and
this handoff. Delete a second reconstruction of the same running Turn
while the authorization transaction holds its original lock. Use the
existing append owner's locked-Turn contract. Preserve access checks,
claim expiry, Rules admission, exact writer frontier settlement and recovery.
Verify ordinary checkpoint writer parity and Stafl recovery in isolation.

### Compact writer frontier acknowledgement

The serial successor to #5333 is `codex/compact-writer-frontier-ack` at
`65b7824d6a`. It owns the shared APP writer frontier acknowledgement and
this handoff. Keep the atomic inline update and retirement. Delete the
full expected execution response, full after-image execution transfer and
redundant Turn reload. Compare the exact write inside PostgreSQL and verify
a digest from the post-retirement locked image, with every other root and
owner field still compared. Return the validated execution with the
acknowledged revision and clock. Verify ordinary writer parity, Plan Rules
authorization, and Stafl recovery in one disposable App clone.

### Route corpus reads from the admitted ballot

The serial successor to #5334 is `codex/route-admitted-corpus-handles` at
`750dc1e964`. It owns the shared decision driver, corpus read routing,
and this handoff. Delete a full source menu reconstruction used solely
to dispatch an already admitted handle to its owner. The selected
parent and the source reader's live offer and App grants still gate
every physical read. Verify mixed selections, exact writer settlement,
interruption and Stafl recovery on an isolated App clone.

### Reuse registry transport through wrapped resolvers

The serial successor to #5335 is `codex/reuse-wrapped-source-registry-read`
at `c40c401a0b`. It owns shared corpus capture and this handoff. Delete
the raw-callable identity gate on the existing lazy App read lease.
The pending Build identity wrapper must reuse the same transport while
every registry lookup still executes under its own transaction. Verify
binding-change rejection, batch source identity, and snapshot freshness.

### Reuse World registry transport across selected reads

The serial successor to #5336 is `codex/reuse-selected-read-registry-transport`
at `8a1017bde9`. It owns the shared corpus reader and this handoff. Reuse
one lazy APP registry connection across a selected batch while retaining
fresh transaction snapshots per lookup. Delete connection setup between
reads. Keep source freshness, access checks, grant and observation order.
Verify selected read freshness, ordinary mixed settlement, and Stafl recovery.

### Continue shared retrieval after saved-page coverage

The serial successor to #5337 is `codex/follow-saved-page-coverage-to-shared-retrieval`
at `e163524303`. It owns the pending Build source route and the existing
coverage verdict fixture. Delete the redundant undefined host call after a
native-sources-required verdict. The APP settlement owner still validates
unique acknowledged work, the coverage verdict, live access and the claim
before materialization. Verify source continuation versus sufficient saved
pages, and exact retained source settlement and recovery.

### Reuse the guarded session for selected Graph reads

The serial successor to #5340 is `codex/shared-session-for-selected-graph-reads`
at `5735a88543`. It owns the shared Graph object executor, the existing APP
session's closed command list and source-event return, and this handoff.
Delete reconstruction of the whole committed Turn at each pending Build
Graph grant and observation. The existing session validates and guards the
prefix. Both commits remain separate and Core opens only committed grants.
Verify owned Graph support, scoped mixed acquisition, and Stafl recovery.

### Share session setup across mixed native reads

The serial successor to #5341 is `codex/one-session-for-mixed-native-reads`
at `8b898fc648`. It owns the ordinary pending Build driver and this handoff.
Delete the second checkpoint session startup and detach when the same
acknowledged selection includes Graph and passage reads. Retain Graph-first
order, separate grant and observation commits, original access checks,
and the existing independent page, Rules and statblock owners. Verify a
mixed ordinary turn with exact citations and Stafl settlement and recovery.

### Route fresh Build reads from the admitted ballot

The serial successor to #5342 is `codex/reuse-admitted-build-ballot`
at `80ee8986b5`. It owns the shared driver's fresh Build route and existing
ordinary mixed-read proof. Delete the source menu rebuild used only to route
a freshly acknowledged selection. Bind the cached parent and selection by
request and digest. Keep the live source offer verification at the physical
read owner and the existing recovery behavior without an in-memory parent.
Verify one menu check at the selected-read boundary and Stafl recovery.

### Verify Rules from the actual Plan opening selection

The serial successor to #5343 is `codex/accept-exact-plan-opening-rules-offer`
at `eeac0ba537`. It owns the Plan Rules offer admission and this handoff.
Use the same requested-work scope digest recorded on the combined Plan
opening, while keeping the settled-source digest for subsequent ballots. Preserve
the separate Rules ledger, question, operation, scope, exact envelope,
and existing claim checks. Verify ordinary mixed Plan and Play and the
focused Rules forgery refusals.

### Prove Plan stops before reads when its native query is missing

The serial successor to #5344 is `codex/verify-plan-missing-query-after-intent`
at `c9fc29918a`. It owns the ordinary Plan missing-query fixture and this
handoff. Replace the pre-intent no-claim expectation with proof of the Plan intent
and Graph-need decisions, an interrupted turn, no selected source reads or writer
dispatch, and no change to the World head. Runtime remains unchanged.

### Reuse the locked writer settlement image

The serial successor to #5345 is `codex/reuse-locked-writer-settlement-image`
at `37d53aa197`. It owns the shared checkpoint repository and this handoff.
Delete the redundant pre-write root, provenance, and Rules image read from
the non-session shared append route. Keep the guarded session comparison
since Rules may advance inside that transaction before settlement. Preserve the exact committed prefix comparison, post-write image
check and transaction ordering. Verify ordinary writer authorization at its
PostgreSQL boundary with before-commit rollback, after-commit recovery, and
rejection of an unexpected checkpoint suffix.

### Reuse the acknowledged Turn for the final batch precheck

The serial successor to #5346 is `codex/reuse-acknowledged-final-batch` at
`52ebd7c8d7`. It owns the shared retrieval runtime helper and this handoff.
Delete duplicate full Build owner reconstruction before the final batch
precheck. The existing locked App operation remains the durable closure
owner. Verify ordinary mixed Build and both Stafl final-batch placements.
The retained #5337 captures reproduced all ten recorded closure read sets
in local prefix replay. The duplicate owner reconstruction took 32–62 ms
per batch in that replay. This is a host CPU observation, not wall-time proof.

### Settle a mixed read batch inside its existing guarded session

The serial successor to #5348 is `codex/settle-mixed-read-inside-session` at
`604249a1a4`. It owns the shared driver's mixed Build acquisition, its ordinary fixture,
and this handoff. Delete the detach plus ordinary full Turn reload before recording
the mixed batch conclusion. Keep separate observation and conclusion commits.
Rules and statblock selections still require their own processing and cannot
satisfy the shared closure predicate. Verify ordinary mixed Build, mixed
continuation, and Stafl recovery from the last committed observation.

### Omit the overwritten execution payload from a running Turn lock

The serial successor to #5350 is `codex/omit-overwritten-locked-turn-execution`
at `8c023b51bf`. It owns the repository Turn lock and this handoff.
Use the existing lock projection so the first SELECT skips the inline
execution for running turns. The post-lock query remains the only execution
materialization for running turns, including rows that have no suffix.
Retain inline readback for terminal turns and the fresh snapshot required
when an append commits while a lock waiter is blocked. Verify concurrent
suffix reconstruction, interruption and ordinary mixed Build.

### Compact the live checkpoint storage image

The serial successor to #5351 is `codex/compact-checkpoint-storage-image`
at `08008e404c`. It owns the checkpoint storage image, the existing image
mutation test and this handoff.
Delete the full inline execution transfer from live image guards and append
acknowledgements. Reuse the PostgreSQL SHA-256 of the binary JSONB representation
already used by writer settlement. Keep receipt, provenance, Rules, claim,
checkpoint continuity and writer settlement checks. Terminal restoration
retains its exact byte comparison. Verify mutated storage rejection, writer
rollback and recovery, and ordinary mixed Build.

### Load the pinned writer SDK resources at API startup

The serial successor to #5352 is `codex/load-responses-sdk-at-startup` at
`61dadacf25`. It owns the API lifespan and this handoff. Move the one-time
Responses resource import out of first-turn writer setup. Buddy already pins
the OpenAI SDK in its installed runtime. Startup loads definitions without
a client, credentials, or provider traffic. Each writer retains its own
dispatch gate, transport and capture. Verify the API lifespan and guarded
writer path and check cold construction in an isolated process.

### Event-backed exact passage nomination

Status: BLOCKED on a supported, bounded Core read. This records the
dependency and grants no Core implementation lease. Buddy owns offer
construction and selection. Core owns graph membership, visibility,
source proof, and revision-bound read access.

The #5348 cohort reached writer-ready on 15/15 cases at 8.82 s median,
with 70/72 local Gold items and 2,389 exactly reopened citations. Q04
did not offer the passage that contains Lysandra's later request. Q09
offered the relevant recap section under a generic heading and Jev did
not choose it. The existing Event names have exact supporting spans
in those original source revisions. Historic Plan covered the same
items by sending whole recaps.

The #5376 merged-build cohort at `9e8b344b4b` reproduced both misses
with 15/15 writer-ready, 70/72 local Gold items, 3,139 exactly reopened
citations, and 7.87 s median. The retained
`merged-5376-full-q15.j_i4zgjj/missing-evidence-offer-read-audit.md`
separates the two requirements for the new projection:

- It must nominate authorized exact sections with no lexical match when
  cited Event support falls in those sections. Q04 read the prior
  paragraph, but the adjacent paragraph containing the assignment
  detail had no offer in any dispatched ballot.
- It must carry an Event name usable as a navigation label when an
  already eligible section has a generic heading. Q09's relevant
  section was offered on ten dispatched ballots and never selected.
  Repeating its existing offer does not address this failure.

Core main `85d8835c` and the open Core drafts #294, #295 and #298
were checked against this contract. The drafts cover the source
directory, batched opens, and exact identity resolution, respectively.
Existing exact evidence lookup runs in the opposite direction: given
an evidence reference, it finds admitted supporting assertions. The
missing projection starts with an exact source revision and extent,
so the caller does not need to know the evidence reference in advance.

Existing query anchors can reach the Lysandra and prison Events through
participant edges, but expanding the retained Q04 and Q09 anchors would
visit 1,157 and 1,135 Events. Campaign 1 has 385 observed placements. Its
session anchors reduce the relevant sessions to 12 and 10 Events when
scope is known. The ordinary offer sets span 47 and 46 campaign/session
pairs, and the relevant pairs appear 23rd and 44th. Neither broad
participant expansion nor a small prefix of current offers is a suitable
default. This evidence comes from retained captures and read-only Core
queries, without Gold in product inputs.

1. Core supplies a scoped read over an exact Graph revision and exact
   source revision digests. It returns lightweight navigation metadata
   and original cited byte extents for verified Event names with observed
   timeline placement. The owner applies the same visibility, audience
   and source membership checks as existing Core reads. The result must
   have deterministic order, a measured bound, and an explicit incomplete
   disposition. Cache immutable projection data by revision and scope
   identity. Recheck current access before reuse. Do not materialize every
   Event entity or source body on the turn path.
2. Buddy uses those spans to nominate existing passage handles or label
   already eligible passages at the one shared offer builder. Join only
   by exact artifact, revision, content digest and extent containment.
   Record the projection used for dispatch so recovery can reconstruct
   that ballot without a new Core read. Keep identifiers and proofs
   host-side. Let Jev select the exact passages, then use the existing
   grant, observation, closure, and writer citation owners. Whole recaps
   remain out of the writer packet and the projection adds no Jev round.
3. Qualify the Core read before any Buddy implementation that depends on
   it. Verify scope and revision refusal, exact support spans, bounded
   cold and warm work, and existing citation reopening. Then qualify
   the shared Buddy projection with exact historical replay, zero reads
   on anchored turns, both Stafl cases, Q01 acquisition and Q13
   productive continuation. The final writer-off gate stays at 15/15,
   72/72, every delivered citation reopened, and 6.54 s median or less.

Retained local evidence is under the shared-retrieval run directory in
`merged-5337-full-q15.trn34aai` and `merged-5348-full-q15.q193vzag`.
The most direct records are `retained-event-source-bindings.json`,
`retained-event-participant-fanout.json`,
`retained-event-session-scope.json`, `historical-coverage-mechanism.json`,
and the #5348 `qualification.json`. Keep the Gold mapping and exact
benchmark payload bytes local.

### Check passage extents before decoding source identities

Serial after #5356, base `cc891364bc`, branch
`codex/check-passage-extents-before-source-identities`. Owns the shared
coverage proof in native_corpus.py and this handoff. Remove repeated
source identity decoding for observations whose exact byte ranges
cannot contain the selected passage. Keep prior-attempt exclusions,
catalog lookup, exact source identity, passage eligibility and selected
event order. Verify exact retained proof parity, ordinary mixed
retrieval and both Stafl recovery placements.

### Reuse the guarded session's prepared source authority

Serial after #5357, base `8f185f8418`, branch
`codex/reuse-guarded-source-authority`. Owns the session authority
accessor and this handoff. Delete repeated full execution validation
when projecting the exact source pin from the session's validated
committed Turn. Only the detached authority leaves the session lock.
Keep durable source grants, independent source access and Core proof,
identity checks, and the historical unguarded paths. Verify ordinary
mixed Build and interruption after the last source observation.

### Reuse the guarded pin for live source navigation

Serial after #5358, base `d7d7a331cd`, branch
`codex/use-session-pin-for-live-source-navigation`. Owns the shared
navigator, its claim-fence bridge, the existing settlement parity fixture
and this handoff. Remove the full Turn
export and revalidation when the navigator asks its active session for
the current source pin. Keep the explicit-Turn and unguarded readers,
the original native source context match, and the live grant and Core
checks. Verify ordinary selected acquisition, changed source epoch and
recovery after a committed observation.

### Send only the writer authorization at the final append

Serial after #5359, base `ed51f7a21f`, branch
`codex/compact-writer-append-input`. Owns the shared App repository writer
frontier, its ordinary checkpoint settlement tests and this handoff.
Remove the full outbound writer execution on integer-only prefixes whose
host serialization matches the freshly reconstructed PostgreSQL JSONB
bytes. Retain the existing full comparison when the proof is unavailable
or disagrees. The SQL owns final image construction, exact acknowledgement,
and claim expiry enforcement. Retire the checkpoint in the same transaction.
The retained 15-case SQL proof compared the binary final images and showed
that the byte comparison distinguishes JSONB numeric scale. Qualify the
ordinary Build and Play writer paths, exact old-path parity and interrupted
source recovery in the disposable App evaluator.

### Reuse the validated Graph settlement in guarded retrieval appends

Serial after #5360, base `42c7c6fd4c`, branch
`codex/reuse-validated-settlement-catalog`. Owns the shared session
binding call and Build's settlement join. Delete the second strict
decode of the Graph catalog when the exact settlement event is already
in the guarded session's validated append-only prefix. Preserve the
receipt, source authority and revision joins, full prefix predicates,
new event decoding and the full admission and recovery codecs. Retained
Q01 and Q13 profiles measured 8 and 7 ms respectively in the settlement
join on sampled appends. Verify existing ordinary Build checkpoint and
recovery, saved source refusal, and mixed Play writer fixtures locally.

### Resolve Build selection from the validated retrieval prefix

Serial after #5362, base `8e9d825952`, branch
`codex/reuse-validated-build-selection-prefix`. Owns the Build handoff
within the shared Jev driver and this record. Delete the second full Turn
decode when resolving the existing selection. The same validated
execution now owns both the unresolved-dispatch check and the current
selection check. Keep original-batch matching, the existing claim and
durable read checks, and terminal handling. Verify the ordinary Build
checkpoint fixtures, both source interruption placements, and the
Stafl final-observation recovery. Retained #5360 Q06 and Q09 each reached
eight selections, so this removes repeated decoding on a proven
ordinary continuation path without altering which sources can be selected.

### Keep the prepared source from the shared Build owner

Serial after #5363, base `561cd97c67`, branch
`codex/reuse-build-source-owner-result`. Owns the Build handoff in the
shared driver and this record. Delete the second binding pass on initial
and resumed Build retrieval by retaining the exact prepared source returned
with the validated execution. Keep the original query identity comparison,
selection checks, live read grants and recovery. Verify ordinary Build
checkpoint and Stafl final-observation recovery locally.

### Partition Graph offers and examined objects once

Serial after #5364, base `e9906bceb7`, branch
`codex/share-graph-offer-projection`. Owns the shared runtime object
projection, its driver callers and related existing assertions. Delete
the duplicate traversal of object membership when building the next
ballot. Keep original catalog order and exact candidate bytes, append
ownership, surface scope and refusal of unsettled observations. Verify
offer/observation ordering and exact support in ordinary Build and Plan
fixtures, including a changed Graph binding.

### Resolve fresh Build source coordinates after intent

Serial after #5365. The Build part of the shared retrieval goal requires
deleting `observe_build_source_pointer` from the ordinary fresh opening
in `agent_turn_service.py`. The runtime slice must include its receipt
and admission readers together. Reading the Core binding and head before
Jev is observable even when the accepted scope is anchored. The existing
startup fixture explicitly asserts that ordering. Build's early check
still owns App access and the active conversation.

Use a distinct unresolved source observation for a fresh request. Bind
the managed World and the explicitly requested revision if supplied.
An unresolved observation has no native binding or observed head. It
must not satisfy the historical unobserved-source partial terminal.
After committed source intent, resolve the public Core binding and
revision under the current App claim and record the outcome exactly
once. The recorded outcome is either resolved coordinates or verified
missing scope. Check the original pointer, work and explicit revision
during admission. A changed binding or revoked claim is a refusal.
The existing source grant, evidence reads, and writer seal consume the
resolved coordinates. An anchored turn produces neither outcome and
does not call Core.

After resolution, retries reopen the recorded coordinates rather than
consulting the current head. If resolution was never committed, retry
may resolve it from the original request, subject to the same intent
and access. Keep readers for all existing observed-head and
missing-scope receipts. Qualify new receipt readers before production
activation of the producer where older workers could reopen new rows.

The runtime owners are the Build opening and source-preparation
adapters, App State receipt and settlement validation, terminal
projection and citation readback. The owning tests prove zero Core
callbacks before intent and for an anchored turn, zero preparation on
refusal, exact pinned and unpinned source reads, unavailable scope
without false completeness, and recovery after the recorded head moves.
Verify both Stafl boundaries and exact citations after reopening. The
15-case coverage and latency gate remains as stated above. This design
settles the proposed flow, without qualifying a new producer.

#### Reader for an unresolved Build source

Serial after #5366, base `2d0f7a4361`, branch
`codex/read-unresolved-build-source`. Owns the existing observation
codec and the historical missing-scope terminal guard. Add a distinct
unresolved reader and prevent it from satisfying verified missing scope.
Keep the original serialized bytes for old observations. No runtime
producer or source authorization changes in this slice. Verify strict
shape, explicit pin retention, the old codec, and existing missing-scope
and recovery behavior before consuming the reader from a new producer.

#### Bind the source settlement to the unresolved receipt

Serial after #5367, base `3749818e6f`, branch
`codex/bind-deferred-build-source-settlement`. Owns App State's
source-settlement binding and its existing routing tests. Validate
the managed World and explicit revision against the fresh unresolved
receipt. Keep exact binding comparison for historical observations.
The existing live owner still rejects unresolved preparation until
activation. Browser citation projection needs a settled binding and
revision because the unresolved receipt has no native coordinates.
That response change and durable unavailable outcomes belong with
the producer qualification. Verify both pin modes and refusal of
foreign World or changed explicit revision.

#### Read deferred Build citations from the settled pin

Serial after #5368, base `c87e965366`, branch
`codex/read-deferred-build-citation-pins`. Owns the response membership,
strict browser reader and their targeted protocol fixtures. Accept an
unresolved Build receipt without Core coordinates and join completed
Graph citations to the exact committed query's World and revision.
Require any explicit pin and reject absent or foreign settlement pins
for Graph citations. Preserve the historical observed binding path.
No fresh producer is enabled here. Verify strict browser protocol and
the existing server citation projection before qualification.

#### Read verified unavailable deferred Build scope

Serial after #5369, base `60a1d22359`, branch
`codex/read-unavailable-deferred-build-source`. Owns App's shared
Build execution decode and source outcome validation. Distinguish a
verified missing binding or head from an unresolved opening. Join the
outcome to the exact request receipt and acknowledged source work.
Reject further acquisition and preserve historical readers. Verify
the stored-row round trip and refusal of a substituted or repeated
outcome. The producer and writer disposition must be qualified before
enabling the new outcome in an ordinary turn.

#### Seal verified unavailable Build work at the writer

Serial after #5370, base `b5bf9c0427`, branch
`codex/seal-unavailable-build-writer`. Owns terminal projection and
the existing Build writer gate. A verified unavailable result closes
retrieval and reaches the existing partial frame without an evidence
reselection. Preserve source support from separately reviewed pages,
the exact writer authorization and Rules boundary, and historical
selection readers. An unresolved receipt alone cannot take this path.
Verify the stored outcome and writer authorization with the focused
protocol fixtures. No fresh outcome producer is enabled here.

#### Produce intent-first source outcomes in ordinary Build

Serial after #5371, base `c969b58511`, branch
`codex/resolve-build-source-after-intent`. Owns the ordinary Build
opening and source preparation adapters, App settlement and their
focused boundary tests. Delete pre-intent Core binding and head
resolution. Resolve the source only under the existing acknowledged
work, pointer and claim boundary. Record exact scope or verified lack
of scope. Retained observed receipts and settled retry coordinates
keep their existing behavior. Verify anchored zero Core access,
available and unavailable lookup, exact citations, and Stafl recovery.

### Check the App World around initial source capture

Serial after #5372, base `9a6601755e`, branch
`codex/check-world-binding-once-per-source-batch`. Owns shared Core
source capture and its focused access tests. Delete the identical App
World binding lookup after every available source in a coherent batch.
Check the prepared binding before entering Core and after source
provenance and exact member validation. Keep per-source Core current
access, exact bytes and witness fallback. Verify source parity, the
two-bracket ordering, failure on binding drift, and provenance refusal.

### Check the App World once after an exact selected source read

Active serial successor to #5374 at `8240a2f22e`, branch
`codex/selected-source-binding-bracket`. Write set is the shared
`native_corpus_source.py` integration, its focused access tests, and
this handoff. Delete one duplicate binding lookup per successful selected
member and reuse the artifact and revision IDs within that read. The
same prepared binding is checked before refreshed Core access and once
after the outcome and any exact bytes are validated. Check drift on
available and unavailable outcomes, stale binding before I/O, access
epoch advancement, exact bytes and integrity failure. Retained #5374
evidence remains the qualification reference. This slice changes
neither durable claims nor checkpoint boundaries.

### Reuse acknowledged source ballot for reads

Active serial successor to #5375, base `c34cac7001`, branch
`codex/reuse-acknowledged-source-ballot`. Owns the shared source
navigator, shared batch runtime, ordinary Build tests, and this handoff.
Delete the full live offer reconstruction inside the reader when the
shared batch driver already filtered handles against the admitted
selection. Preserve unresolved grant and discovery barriers, exact
App selection and extent checks, recovery, and the legacy caller.
Retained #5374 shows 186 first-ballot Q01 passage options and eleven Q09
ballots. Verify ordinary selection and Stafl recovery locally.

### Reuse exact source identities within one offer projection

Active serial successor to #5376 at `9e8b344b4b`, branch
`codex/reuse-source-identity-in-offers`. Owns the shared source
navigator and this handoff. Delete repeated JSON decoding of immutable
source metadata for containment checks within the same offer projection.
Retain the same exact artifact, revision and digest lookup, scoped offer
order, admission and read grants. The retained #5376 pairs show Q04
never offered its adjacent witness and Q09 offered its missing witness
ten times. This change preserves those presentation semantics. Verify
candidate scope and ordinary exact citation reopening.

### Hosted shared retrieval dogfood

The user authorized hosted dogfooding while formal benchmark acceptance
remains open. This serial serving integration uses live revision
`b7f6eebb270d2be3f60f93d917eb5d03d4ce9185` as its first parent and retrieval
branch tip `4f13806541ebedd0f5f14e5f67366814795af9b3` as its source. The
write scope is their reviewed integration and the conflicting ordinary Build
fixture, preserving both live blank-page recovery and shared source cases.
Verify ordinary Build, Plan and Play, exact reopening, and Stafl recovery in
isolation. Require exact-tree independent review and compatible rollback
before the Actions cutover. The intentionally unresolved 70/72 coverage and
7.87 s median are disclosed dogfood limitations. No production session writes
or primary data refresh are part of this release.
