# Plan passage selection for ordinary Build retrieval

Base: serving source `5a5ff8f95ee195444f51fca7e959da481a193c4f` (#5247).
Lane: `codex/plan-first-shared-retrieval`. Serial successor to #5247.
Authority: the active unified retrieval goal and the Plan-first direction in this chat.

## Outcome

A Build request that needs corpus evidence uses Plan's existing Jev passage
discovery, selection and finish behavior under Build's own access scope. The
selected exact passages reach the writer with verified citations in one
retrieval loop. Remove the ordinary native Build call to WriterSelectionDriver
and its now-unused dispatch plumbing in this slice. Retain historical readers
for persisted ballots and any still-live callers until their own migration.

## Ownership and boundaries

Own the NativeBodyNavigation subsection offer and coverage rules, the shared
Jev driver's Build adapter, native Build completion orchestration, and the
application-state authorization and readback it exercises. Own focused tests
and existing harness support for those boundaries. Preserve Build intent,
targeted navigation, saved-statblock and saved-work access, provider identity,
claim checks, checkpoints, and settled-batch recovery. A new producing
contract must be distinguished from historical persisted requests at readback.
Keep #5250 and the #5258 preview experiments parked.

## Qualification

Replay retained Build Q13. Require 3/3 Gold, exact citation reopening, and the
same 25 rejected units excluded. Use Q14 to check admission of bounded played
and prep passages with their distinct roles. Verify rejection of unauthorized
or unselected passages, historical ballot readback, and interruption recovery
using the retained Stafl inputs where applicable. Run the minimum focused
boundary checks. Record the removed symbols and callers and link their proof.

The subsequent slices remove the remaining surface-local loop and renderer
paths. The goal's one-build gate remains 15/15 writer-ready, 72/72 Gold,
exact reopening of every delivered citation, and at most 6.54 seconds median.
Use the existing writer-off harness, keep Gold local and primary data unchanged,
and reuse and tear down one owned disposable App clone if one is needed.

## Local evidence

With pinned Core, GenerationEngine and WorldKeeper dependencies, seven focused
direct-source and Rules-closure cases passed. Earlier checks passed for policy
binding, retrieval-free fallback, mixed-source readback and final-batch recovery.
The ordinary Build checkpoint test now asserts absence of both the ballot and
its provider authorization. It reached fixture setup and requires an explicitly
owned disposable CI App database. The mixed-source writer check was interrupted
and carries no pass claim. Q13/Q14 and cohort qualification remain open.

The ordinary Build checkpoint then passed with the disposable App fixture and
a controller that selects an exact passage after exploration. Clone teardown
was verified. The first ordinary Q13 candidate retained 3/3 Gold and 46 reopened
handles in 33.57 seconds. Comparing actual selected byte extents, five of the
25 control-rejected units were fully reintroduced and 22 overlapped. The first
readback exporter recorded a covering document's extent for subsection
selections. Rechecking the exact subsection against the reopened bytes
corrected that overcount. The candidate fails the rejection gate.

| Retained candidate | Q13 Gold | Exact citations | Writer-ready | Rejected units reintroduced |
| --- | ---: | ---: | ---: | ---: |
| Shared passage guidance | 3/3 | 42 | 32.89 s | 4 complete, 20 overlapping |
| Build-specific opening ranking | 0/3 | 21 | 20.98 s | 1 complete, 6 overlapping |

The ranked Q14 captured 4/4 Gold and reopened 303 handles in 50.13 s. That
candidate is rejected. Build's forced ranking applied after content keyword
selection, where the retained Plan route had preserved the broader offer.
The Build-only ranking condition was removed. The exact passage readback
verifier was used for both captures. Ten focused authorization protocol tests
pass with a current Jev role and transaction fixture.

## Durable append evidence

Retained Q13 traces measured 0.82 s over 12 native source appends on
Plan and 8.48 s over 16 on Build. Materialization went in the other
direction, 2.81 s on Plan and 1.52 s on Build. These are cumulative
spans and overlap other measurements. The distinction is the persistence
owner, not Core fetch time. Plan opens the guarded NativePlanSession
after its committed work selection. Build calls the pending-access
service path and exports the updated turn after each append.

For the shared-loop slice, port that same session owner after Build's
durable source settlement. Keep Build's pointer/access checks in each
transaction and preserve the exact grant/observation commits. Switching
the navigator alone cannot activate the session: the claim fence starts
it only for admitted read-only Plan work, and pending Build operations
must carry their own per-call access check. Compare resumed execution
from the persisted prefix and the exact writer packet on the same inputs
before deleting the full-turn retrieval append path.

The shared marginal-evidence questions improved both writer-off cases on
the same clone. Q13 covered 3/3, reopened 33 exact handles, and reached
writer-ready in 26.69 s with a 174,413-byte request. It fully reintroduced
one previously rejected 5,104-byte Session 1 passage and overlapped 13
rejected units, so it still fails the rejection gate. Q14 covered 4/4,
reopened seven exact passages, and reached writer-ready in 23.98 s with
a 59,609-byte request. No Graph assertion handles were admitted for Q14.
The clone was removed. Retained run: plan-shared-relevance-q13-q14.j4h84W.

## Reader compatibility

The passage-admission marker now lives on the durable corpus settlement event.
New source-free turns keep their original policy and event shape. Existing
settlements without the marker use the historical ballot contract. The earlier
isolated captures that placed the marker on the root policy are readable at
their recorded source pins. A compatible serving and rollback reader remains
required before enabling the settlement producer in production.

A retained cross-campaign counterfactual used the actual Q13 prefix with 12
Campaign 2 passages and 13 Campaign 1 Graph assertions. Both packet projection
and citation reconstruction preserved all 13 assertions. The previous Plan-only
campaign filter would have dropped all of them. The ordinary Build checkpoint
test passed after moving the marker to settlement, with verified App teardown.

## Recap passage boundary defect

The retained ordinary Plan cohort selected 24 passages whose headings end
in the YAML key `source_class:`, across ten questions. Fifteen of those
extents ran through the end of the document. None contained a pinned Gold
witness for its question. This is a shared catalog defect: the frontmatter
closing delimiter is parsed as a Setext underline, and the resulting extent
can wrap the entire prose body. It explains why the remaining rejected Q13
unit is 5,104 bytes and still looks like an exact subsection to the writer.

Correct this at catalog production with a versioned body boundary. Keep
raw coordinates authoritative for reopening and preserve the old catalog
reader. For recaps without authored headings, the prose body needs bounded
selection before it can serve as evidence. Test both *an actual prose
heading after YAML* and *a heading-free recap* against the retained witnesses.
Do not use an allowlist of questions, rejected handles or Gold terms.

Source-derived lead labels were rejected. `88095ad68e` reduced Q13 to
60,199 request bytes and 21.77 s, with 20 exact reopenings and zero complete
reintroductions, but covered only 1/3 Gold. Generic labels at `3953fd00229b`
covered 2/3 and also excluded all 25 rejected extents in full. The pair before
the stricter mixed-batch rule covered 3/3 but admitted one rejected extent.
All attempts stay pinned in the isolated capture manifests. Clone teardown was
verified. Lead labels were removed and indivisible whole-recap coverage status
was retained. Further prompt-label iterations are unsupported by these results.

The shared storage owner now reuses the inserted or fetched complete checkpoint
row when verifying activation. This removes a duplicate checkpoint SELECT
without changing transaction boundaries or the revision, attempt and count
checks. The scope is checkpoint activation in the App repository. The ordinary
Build checkpoint and Stafl post-observation recovery controls passed on one
disposable App clone with verified teardown. The larger session port and
its latency qualification remain open.

Build's contiguous read batches now use the same guarded session owner as
Plan. The session retains the validated prefix across grants and observations.
Build's existing transaction still checks the pointer, World and page access,
lease, and detached Core grant. The access callback gets detached coordinates.
The session exports only requested source events during the batch and hands
back the latest claim without clearing the durable checkpoint. The ordinary
Build test witnessed the guarded owner persist a body observation and reopened
its exact writer citation. Claim-loss and changed-scope controls on the final
head, end-to-end timing, and extension to the full retrieval loop are open.

On `11697a1d2d`, guarded Q13 covered 3/3 Gold and reopened 38 exact
handles, with zero fully reintroduced rejected units and 13 overlaps.
Writer-ready was 28.20 s, up from 25.82 s in the preceding capture.
Four source appends fell from 4.11 s to 3.81 s. Guard, binding and storage
acknowledgement totaled 0.52 s inside the guarded appends, leaving most
time elsewhere in those operations. This was a fresh selection, so the
two packets differ and the difference is not a causal latency estimate.
Investigate complete-prefix validation inside the APP read producer, which
still reparses pending Build work even when the guarded session already
owns and guards the validated prefix. The disposable clone was removed.

The guarded source producer now reuses its exact privately owned Turn and
source binding by object identity. The scope is reset on exit, and changed
or external objects still pass through their ordinary codecs. Checkpoint,
interrupted observation and Stafl recovery passed on one disposable App
clone. A retained Q13 helper check measured source-owner resolution at
26.0 ms outside the guard and 0.6 ms inside it. This does not establish an
end-to-end latency gain.

Independent review of `70153e9b0` verified frozen source authority and
failed-renewal cleanup. It found that explicit finish after full recap
exploration could label the packet complete even when no passage from that
recap reached the writer. Build now compares explored recap catalogs with
the actual passage supports. An uncovered recap marks the packet partial
and its full text remains exploration-only. The ordinary multi-section recap
case passed through the provider-free transport with the renderer follow-on
parked. Its terminal writer request omitted the explored recap text.

The follow-up uses artifact ID, revision ID, and content digest for the
coverage join, the same identity used by prospective batch closure. The
catalog hash also includes capture authority and can differ across epochs
for the same exact text.
