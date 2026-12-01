# Shared retrieval checkpoint

This is the serial contract after #5091. The user authorized one retrieval system across Build, Plan, and Play. The placement gate merged as `6a650b40b6bde01588bd3351ff7a229397ecb016`. The exact utterances and retained editor projection are in the [Stafl fixture](../Experiments/FIXTURE-Stafl-retrieval-continuation.md).

## Delivery order

1. Make the existing App checkpoint lifecycle follow checkpoint ownership. Keep one set of append-only rows, one ordered reconstruction, and one retirement mechanism. Verify normal renewal, stale claims, interruption, takeover, rollback, and reset before activating any additional surface. A turn with no checkpoint keeps its established storage behavior.
2. Wire the ordinary source-required Build and Play paths to that owner alongside Plan. Keep the existing surface-specific intent, principal, page and scene authorization. In particular, the pending Build World → conversation → turn lock order and live page-access checks before and after materialization remain in force. Remove superseded retrieval writes when all callers use the shared owner.
3. Make the common retrieval result distinguish terminal completion from a final selected read batch. A batch finishes once its reads settle. Complete the isolated Stafl and cross-surface checks after integration.

## Checkpoint contract

The permanent [durable append requirements](../Design/DECISION-action-and-retrieval.md#keep-durable-append-work-proportional-to-the-new-events) govern every successor and surface port. The full-history requirement below applies to the first storage slice. Later slices must remove duplicate work once the owning boundary proves the same invariant.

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

### Resume a settled Stafl continuation

The serial successor to #5121 is `codex/prove-stafl-settled-worker-resume`,
based on `5a6239e43936`. It owns the existing ordinary Stafl fixture and this
record. Stop after the selected source observation commits. Reload the
ordered turn through the real App owner, replace the fence and rebind the trace collector,
and resume the existing retrieval runtime. Require one additional conclusion
event and then the writer, exact citation and confirmed Save checks. Forbid
another navigator or Jev ballot during retrieval resume. This is an
in-process worker simulation with the active attempt and the existing
surface adapter. It does not simulate process loss or expired-claim takeover.

## Integrated qualification

Ten selected local cases passed on `a67a7b6b4d934b51704b3c589452748bcfa903f3`.
They cover the ordinary Build clarification, exact “Fill the page”
continuation and anchored insertion; ordinary source-required Plan and Play;
mixed Plan Graph and source reads; and the shared checkpoint recovery cases.
Both disposable App databases used for the sequential verification runs were
released.

- Shared runtime dispatch, native Graph grant and observation, and final
  batch completion landed in #5115, #5110 and #5113. Build, Plan and Play
  use the shared checkpoint lifecycle from #5095, #5097 and #5099. Historical
  receipt readers remain available for retained conversation data.
- The opening made zero new reads and left the saved page unchanged. Both
  preview destinations saved only through review and explicit confirmation.
  The insertion preserved adjacent content; duplicate confirmation preserved
  the saved revision. The exact recap citation reopened before and after Save.
  Plan and Play independently reached the ordinary writer with source support.
- Retrying the committed grant or observation with a stale revision failed.
  An exact retry recovered the ordered execution without another append or
  an extra source read. Revoked or expired access cases were verified in #5110.
  A replacement fence resumed the settled Stafl batch under the same active
  attempt and appended one conclusion without another navigator or Jev call.
  Unknown in-flight reads continue to fail closed.
- The explicit finish and final batch arms delivered identical writer request
  bytes and reopened identical source text. The final batch used six Jev calls
  compared with seven for the explicit finish arm.
- The 46-recap pass reached clarification in 1.649 s with two Jev calls and
  no new reads. The continuation reached writer transport in 3.874 s after
  six Jev calls, one search, one section read and no whole-document reads.
  Source materialization totaled 11.4 ms; source append totaled 275.5 ms
  inclusive. Independent validation and SQL intervals were unavailable.
  Retained timings and the local comparison limits are in the
  [Stafl evidence record](../Experiments/FIXTURE-Stafl-retrieval-continuation.md).

The verification used fixed provider responses and isolated data. Live
provider latency, production selection quality and abrupt process-loss
continuation are outside the observed evidence. Primary data was unchanged.
