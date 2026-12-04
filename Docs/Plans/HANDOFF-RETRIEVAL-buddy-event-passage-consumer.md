# Buddy Event-backed passage consumer

**Implementation landed on main. Activation remains gated.** Core delivered the
read and limits below. Buddy landed the Event consumer in #5405 and shared
preparation for Plan, Build and Play through #5407 and #5411. The original
release pin for the implementation plan was `38912a0d304fff88641f7514d3d4dee441e36c78`.
Re-anchor at activation. This brief grants no release write lane.

## Ordinary route and write boundary

In ordinary Build, Plan and Play the user sends a source-required request. After intent and source scope are settled, verified Event support can nominate an eligible bounded passage or label an existing eligible passage. Jev can select that handle and the eventual citation reopens the exact text.

The existing corpus navigation owner in `apps/live_control_server/services/corpus_source_navigation.py` constructs passage offers through `NativeBodyNavigation.offered`. The driver consumes those offers in `plan_jev_driver.py`. Acquire the Core metadata through the authorized source discovery boundary before constructing the ballot. Bind the result to the existing discovery record or an explicitly reviewed compatible record revision. Recovery reconstructs offers from the committed projection and its existing selection record. Keep metadata in Core and App owners and send only the resulting human-readable label and the existing model-facing handle alias.

Join by artifact, revision, digest and containment of the cited byte extent in an eligible passage. Missing, truncated or mismatched metadata supplies no unsupported offer. Apply the same source scope, deduplication, closure and writer admission on all three surfaces. Keep work to the existing Core adapter, discovery receipt and replay, shared offer construction, and focused tests. Confirm the exact write set and reader compatibility once the Core contract lands.

## Core work bounds and incomplete results

Before activation, verify the numeric limits pinned by MIND on the exact reviewed Core revision for admitted source pins per request, postings or rows examined (including rejected rows), and returned Event/span records and bytes. A returned-row limit alone leaves scan work unbounded. Specify what enforces each limit, the stable order of results, and the disposition when each limit is reached. Measure cold and warm latency and actual work at typical scope and the maximum supported scope. Include the retained broad-scope shape of 46–47 campaign/session pairs, using the exact source-pin counts from the captures. If the work cap cuts off that shape, show explicitly what coverage remains. Core owns the numeric limits and qualification. Buddy binds them to the activation pin before relying on them.

- **Complete, including empty.** Core finished the requested bounded scope. An empty result means this projection supplied no eligible support in that scope.
- **Truncated.** Core inspected only part of the scope or reached its output cap. Buddy may use individually verified returned records and persists the incomplete disposition with them. It treats omitted sources and extents as unexplored. The same ballot retains ordinary eligible offers. Truncation alone triggers neither another Core request nor another Jev round. A later round still requires a specific unresolved need and a useful eligible step under the existing budget.
- **Unavailable or invalid.** Missing proof, stale scope, or failed authority or identity validation supplies no Event-derived offers from the invalid result. Preserve the existing authorized retrieval path and report unavailable metadata separately from a complete empty result.

MIND’s draft requires version 2 selective-read proofs. Before enabling the consumer, verify proof availability for the exact serving Graph revisions, the Core publication receipt, and compatibility of both serving and rollback readers. On interruption replay the recorded projection and disposition under the original binding. Recheck current access and claim before a new acquisition or effect.

## Checks before release qualification

Capture the actual dispatched ordinary Build ballot with the existing fixture transport. Use paired controls with identical authorized scope, catalog and lexical matches. Vary only the verified Event projection.

1. **Nomination of a nonlexical passage (Q04 shape).** The control ballot lacks the target passage handle. Provide verified Event support wholly contained in that passage, with exact artifact, revision and digest. The ballot must now contain that exact existing passage handle once, even though the section still has no lexical match. Selecting it must use the existing passage grant and observation and reopen the exact citation.
2. **Label an already eligible passage (Q09 shape).** The control ballot contains one target handle under a generic heading. Provide verified Event support within that passage. The ballot must offer the same handle exactly once with the verified Event name in its label. Selecting it must use the same scoped read and reopen the same exact citation. This check proves what Jev sees. The registered ordinary cohort proves whether it selects the support.

Exercise out-of-scope source, mismatched revision or digest, and an extent crossing the passage boundary through the same dispatched ballot checks. Verify complete-empty, truncated and unavailable results. A truncated positive may supply its verified offer. A truncated omission must preserve ordinary eligibility and cannot be recorded as evidence absence.

- Select and reopen a resulting citation byte for byte. Interrupt after discovery acknowledgement and replay with a Core observer. Require the same ballot and incomplete disposition without a second metadata read. Compare existing records and the candidate with the rollback reader before enabling a new receipt format.
- Use existing checks for both Stafl paths, Q01 acquisition and a productive Q13 continuation. Check ordinary Plan and Play at the same offer boundary. Verify zero new acquisition on anchored controls and bound confirmation.
- On one integrated candidate, run the registered cohort with Gold local. Require 15/15 writer-ready, 72/72 required items, every citation reopened and median dispatch-to-writer-ready at or below 6.54 s. Remove already admitted passages from subsequent offers while preserving productive subsection promotion. In a fixed-selection check require one grant and one outcome commit per ordinary batch and count redundant full-prefix decodes or storage image transfers. Record the slowest case, packet sizes, Jev calls, batches and durable commits against the serving parent and qualified baseline. If a witness still fails, trace its first missing boundary before another cohort.
- After activation, link the serving and rollback revisions, deployment receipt and signed-in Build, Plan and Play traces from the retrieval evidence record. Include a no-read draft, bound confirmation and a successful second hop.


## Dependency for passage-only recap acquisition

Buddy #5863 pins Core `ab1758df4a`, with an exact published span opener
and bounded literal search. New recap intake publishes exact geometry.
Ordinary discovery still opens whole bodies for lexical priorities before
an optional Event read. The selected-read and writer paths still need
the shared passage cutover.
[Serving receipt](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47269506298) · [Core contract](https://github.com/Drakosfire/DungeonMind/blob/ab1758df4aa18c1af2e4e138e71ba2cc8a99742e/Docs/Handoffs/HANDOFF-RETRIEVAL-core-event-passage-read.md) · [Current discovery caller](../../apps/live_control_server/integrations/dungeonmind/native_corpus_source.py)

MIND and Core own the selective source contract. Reuse the existing exact source pins, admitted Graph evidence, and Event projection wherever they suffice. Buddy owns proof ranking before the bounded read and the ordinary ballot. The retained Q04/Q09 ballots have existing containing proofs for all four checked historical witness occurrences. A fixed-order literal read missed them at its candidate and result limits. The prior broad Event outputs also contained no complete witness occurrence. Preserve the qualified Graph route, and publish additional ranges only for demonstrated gaps. [Retained coverage](../Reports/REPORT-retrieval-rebuilds.md#retained-recap-passages-already-exist-for-the-two-historical-misses)

Buddy needs metadata-first nominations and an ordered exact-range reopen under current World, audience, revision and source authority. Return only the selected UTF-8 bytes, original start and end, source revision digest and slice digest. Revoked, unavailable or invalid members return no text. Preserve the accepted prefix in a batch. Return no full-body fallback. Show how ordinary lexical evidence outside Event nominations, including source-only recap admissions, gets an eligible bounded offer or an explicit partial result. Keep authored recap references as search scope. The document viewer keeps its own explicit full-text read.

Pin the work and return limits independently. Show rows and bytes examined, bytes crossing into Buddy, first and repeat timings, deterministic order, and when omitted evidence stays unexplored. Verify a sparse match, two ranges from different revisions with a failure after the first, and the exact Q04 and Q09 witnesses against the candidate. Keep source text and Gold out of any exported witness receipt. Existing Event limits still apply to its nomination call. Buddy must verify actual first-ballot, grant, physical read, and provider packet bounds on ordinary Build, Plan and Play before retiring the current fallback.

## Intent order and preparation timing

Two ordinary Build fixtures passed on the release candidate runtime using disposable PostgreSQL 16, synthetic source and provider boundaries, and temporary timing wrappers. The probe required the recorded opening intent at each placement check. The Stafl edit asked for placement before retrieval. The anchored discussion asked no placement question and made zero Core source resolutions, Graph query preparations or source settlements.

| Source-required Stafl preparation | Observed time |
|---|---:|
| Build entry policy checks | 3.0 ms |
| Source owner work outside App settlement | 5.3 ms |
| Source observation and preparation, including identity checks | 0.7 ms |
| Graph query preparation | 2.0 ms |
| Access callbacks | 0.1 ms |
| App settlement outside the measured callbacks | 69.8 ms |
| Total | 80.9 ms |

The anchored control exited in 0.8 ms. These are rounded exclusive buckets from one fresh fixture run. App settlement took 72.5 ms inclusive and its residual has no separate lock, codec, write or commit attribution. The earlier 747 ms Build cohort median remains unallocated by these fixtures. Three identity resolutions occurred inside fresh preparation and were negligible with the fixture source. The probe did not time recovery.

For an affected preparation change, verify through the ordinary turn entry point:

- Assert that the acknowledged opening intent precedes the placement gate. Require clarification before retrieval for a placement-dependent edit with an unresolved target. Verify that an anchored discussion asks no placement question and invokes zero source or Graph preparation or settlement.
- For a source-required Build turn, preserve the admitted scope and prove that shared preparation leads to an exact reopenable citation. On retry, reuse the committed query binding and prove that changed authority or claim still refuses new acquisition. Check the same source-preparation owner on affected Plan and Play routes.
- Measure the same source-required and anchored controls on the parent and candidate. Break the App residual down into locked load, codec and validation, write and commit, preserving nested-span attribution. Count repeated identity resolutions and reads. Remove a repeated operation only when the surviving proof covers the same revision, scope and access obligation.

## Serial delivery and Core handback

Finish [deferred Plan and Play preparation](https://github.com/Drakosfire/DungeonMindBuddy/pull/5394) first. Require clean ordinary Plan and Play coverage, zero preparation on anchored controls, preserved settlement and retry, and matched parent and candidate timings. Move Build in the next slice after [missing-target recovery](https://github.com/Drakosfire/DungeonMindBuddy/pull/5392) clears its lease. Prove the same preparation owner, intent before placement, zero anchored preparation and exact recovery. Then consume Event-backed passage offers. After that, retire superseded fresh producers and remove measured redundant operations in individually verified slices. Keep the existing integrated cohort and signed-in production gates.

[Core #322](https://github.com/Drakosfire/DungeonMind/pull/322) landed at `1907e876cf25d0c24484f76150d8251ef4f7e7fa`. Use `read_selective_event_passages` against opt-in proof v2 with the same Event terms used at publication. The contract allows 48 exact source pins, 2,048 admitted postings and 32 returned Event/span records or 32 KiB. The built-in path checks up to 64 pages of 32 postings. The custom path admits up to 16,384 candidate members per qualified wave. Use the full limits, ordering and authority contract from the [Core handoff](https://github.com/Drakosfire/DungeonMind/blob/1907e876cf25d0c24484f76150d8251ef4f7e7fa/Docs/Handoffs/HANDOFF-RETRIEVAL-core-event-passage-read.md).

On the isolated synthetic fixture, restart-first/repeat timings were 24.50/22.34 ms for one pin and 85.71/84.14 ms for 48 dense pins. Each returned two exactly reopened spans and the dense case truncated. Separate SQL profiles saw 41 and 9,912 relation scan row visits respectively, including 2 and 7,323 filtered or rechecked visits. Both issued 33 SELECTs. Integrity hashing still processes stored Graph and selected source bytes. [Timing evidence](https://github.com/Drakosfire/DungeonMind/pull/322#issuecomment-7321058604) · [SQL work evidence](https://github.com/Drakosfire/DungeonMind/pull/322#issuecomment-7321083809)

Retained broad-scope runs took 210–219 ms warm and truncated at 32 exactly reopened spans each. Witness survival at the cap and the unmatched session-30 source remain open. Verify serving proof publication and dual-format serving and rollback readers before publishing v2 on serving. [Retained qualification](https://github.com/Drakosfire/DungeonMind/pull/322#issuecomment-7320681526)

### Landed-pin witness diagnosis

On the isolated evaluator restore, Buddy's Core pin `1907e876cf25`
reproduced activation digest
`ffce154e00de798c7632600b7feff708009a28a709b2ac3da58c0aa619103d49`
for Graph `rev:5293c1b237a0064bd16fffd080bfa6b1`. The current recap-origin
join resolved session 30. The full requests contained 47 Q04 pins and 46 Q09
pins, including the exact witness sources. Each read returned 32 rows and
reopened them all exactly. Both reads were already incomplete upstream of
the final output cap. Q04 had 136 eligible passages before that cap and Q09
had 138. Neither pre-cap set contained a passage from its witness source.

In local source-only controls, Q04 returned 14 rows and Q09 returned 12.
Both controls were complete and supplied Event support inside both required
Buddy sections for their case. The broad failure is upstream of final
output selection. Increasing only the 32-row return limit cannot recover
these witnesses. A second two-read trace at the same landed pin and digest
identified the first exclusion. Both broad requests reached 251 placement
subjects from 265 Q04 and 266 Q09 source postings. Core kept the first 128
subjects sorted by identifier before checking labels and passage extents.
Q04's witness source had one eligible placement subject at that boundary and
Q09's had three. None reached the retained subject set.

Core owns the subject and result budgets. Buddy owns any ordinary request
signals used to prioritize within authorized scope. Changing input pin order
alone cannot fix the landed implementation because Core sorts source keys and
placement subjects. A successor must demonstrate both required sections in
the bounded results and then on ordinary ballots, with the existing work
limits, one read per discovery and the same truncation behavior. Keep Gold
out of runtime prioritization. Requalify the broad route before activation.

No baseline or provider was rerun. The disposable Core fixture was removed.
The ordered broad result export contains source and Graph identities only,
with SHA-256 `693ac9868afd36afecd6a6eda7edb383c9a62d3d8c4448a4439f50ef95488107`.
Keep witness-selected pins and Gold local.

### Bounded priority handback

The ordinary Q04 and Q09 requests produced no preferred source subset from
Buddy's existing explicit name, campaign, session, or cutoff hints. On the
exact captured bytes, ranking each source by its best existing lexical
section score put Q04's required source first of 47 and Q09's fifth of 46,
both without ties. The score used only the ordinary requests and captured
source bytes. Gold was used locally to check the resulting ranks. This is a
signal qualification. It does not establish that any priority policy returns
the required passages.

The corresponding durable Build observations each contain 71 source catalogs.
The 47 and 46 pins above describe visible ballot sources. Across the full
observations, the existing lexical scores rank the required source first for
Q04 and fourth for Q09. When the authorized capture exceeds Core's 48-pin
limit, use up to 48 ranked pins for the optional Event read and mark its
coverage incomplete. Keep the entire capture available to ordinary lexical
offers. Empty priority cannot select a subset, so an over-limit capture
without ranked sources performs no Event read.

MIND owns the next Core change. Accept priority over exact authorized pins
and apply it before both the subject and returned-passage selection limits.
Use stable tie-breaking and keep the returned identity order deterministic.
An absent priority preserves the existing behavior. Explicitly reject
priority outside the exact request scope. Preserve the same proof validation,
work ceilings and complete, truncated and unavailable dispositions. Return
the reviewed Core SHA, request semantics, and proof reader compatibility.

Buddy adopts the landed contract in a dependent slice. Reuse the existing
section scores for host-only source priority, avoiding a second scoring pass
or a second Core call. The ordinary lexical offers must survive unchanged
when Event processing truncates. Qualify broad and source-only controls
without provider calls first, then verify the two ordinary dispatched
ballots and exact citation reopening. Preserve the integrated cohort and
serving and rollback gates. The release owner still owns activation.

### Ordinary ballot qualification and current witnesses

On exact Buddy head `3e9490862722927a665156b7e7a55cc1ecf95988` with Core
`2206af191f2b494b70f89e6fcbe6e541ced1d428`, a restored Event-enabled fixture
returned 32 truncated rows per registered question. All 64 reopened exactly.
The paired ordinary Build HTTP captures used local Jev decisions. Q04 kept
188 offers, with six relabeled by Event data. Q09 kept 192 offers, with nine
relabeled. Neither displaced any ordinary offers. The original Q09 question
reopened four exact sections, including its required extent in both modes.
A separate Q04-shaped control added seven nonlexical offers and reopened one
of them exactly. That control proves nomination and reopening. The registered
questions prove relabeling under controlled selection. [Exact-head fixture evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5445)

On the later serving tree `3bea8d80f9fc`, the isolated ordinary writer-off
Q04 and Q09 turns with live Jev and Event offers off covered all 12 required
items and reopened all 714 offered citations. Native Graph assertions covered
the former Q04 miss and an exact passage covered the former Q09 miss. The
current read-only evaluator authenticated its activation on the retained Graph
revision, which carries no Event terms. These receipts establish a current
Event-off baseline. A decision to activate needs a demonstrated incremental
benefit on ordinary turns and the existing production acceptance evidence.
Use a qualified isolated Event projection for any incremental comparison and
keep witness scoring local. [Current baseline, costs and limitations](../Reports/REPORT-retrieval-rebuilds.md#current-q04-and-q09-on-the-ordinary-build-route)

## Serving and rollback reader cutover

The [focused Plan recovery fixture](../../tests/application_state/test_surface_native_acquisition.py)
reopens a committed truncated Event projection in a new host and reconstructs
the same ballot without a second Core capture. It uses a synthetic Core
response and a disposable App database. The interrupted-grant case verifies
refusal when acquisition started without a committed observation.

### Pinned starting state

The [December 1 deployment receipt](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46772941696/job/143090925978)
activated `61d657eb98e5a1eda076ec4f3065fa5507d0217b`, image
`sha256:903aa326a00c101ec4a9c8f714de64a20d38db54cb85d35369b64047e36a1141`,
with approved rollback `88cc63423b985c16406a01a7752441fd23c096c6`, image
`sha256:9ef64c0fde3809d29948fe72b7a0e6648c888bef1b78409c6a417239c8c1021b`.
Public production readiness passed. The running revision compares the observed
App stamp against its sole migration head, `20261130_0221`. This establishes
the stamp at the receipt time. Both images pin Core
`85d8835c886aae7ecae08604397f5095f1a47cb0` and lack the App Event reader.
The release owner refreshes the image and stamp evidence before selecting
the actual cutover parent.

Buddy [#5445](https://github.com/Drakosfire/DungeonMindBuddy/pull/5445) merged
the Event priority consumer and Core `2206af191f2b494b70f89e6fcbe6e541ced1d428`
onto main. Event offers default off. Main at
`8a5119aedf3f147ee5926baa7ae9f9866d5b25cf` ends at `20261130_0210`.
One disposable App clone was migrated to the exact serving schema, reset
from the same `0189` evaluator template with its identity preserved, then
migrated to the exact main schema. The clone was dropped and its absence
verified. The `agent`, `application_state` and `workspace` comparison
found four serving-only turn CHECK constraints, two main-only write triggers,
one main-only trigger function, changed pending Build and Plan clarification
storage-shape functions, and main-only automatic retry storage. The
name-only evidence digest is recorded in #5445. This fixture establishes
endpoint schema differences. Production row compatibility remains open.

Recovery [#5452](https://github.com/Drakosfire/DungeonMindBuddy/pull/5452)
packaged a separate `0221` to `0223` serving cutover. Its retry migrations
have the same SQL as main's `0209` and `0210`. Re-anchor if that cutover
supersedes the source pin. An `0223` source already contains the retry DDL.

### Forward bridge slice

The bridge is based on main `327df0b711aa29e3aecb7b02ff7103eae65c3d8b`
and the `0221` serving migration graph at
`f2fa2aa7cc5d87636d3c6b1561049d9af4e11c8a`.
[Deployment receipt](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46773547899)
PostgreSQL parsed the serving CHECKs and canonical trigger predicates on
the same table shape with identical expressions and column dependencies.
The two called storage functions still need replacement. The bridge joins
main immediately before its retry migrations and upgrades to a new forward
head in the same transaction. Its recognized source is `0221`. A serving
head change requires a fresh qualification of the actual source.

Use one App-owned PR rooted on fetched `origin/main`. Pin the exact confirmed
source image and schema and the target main parent in that PR. Scope writes
to App migration admission, the schema reconciliation, its focused fixtures,
and this handoff. Keep deployment and Event activation in their existing
release lane.

1. Validate the source stamp and relevant catalog shape under the migration
   transaction. Converge the serving CHECKs and both storage-shape functions
   on the canonical final-row guards. Preserve each Graph dependency and
   validate retained rows against the resulting predicates. Apply missing
   retry storage once. Verify the resulting schema before advancing to a
   single new forward head. Preserve the existing main upgrade path.
2. Qualify in an owned disposable App clone from the exact source schema.
   Compare the resulting catalog with a canonical main upgrade. Check
   protected row fingerprints, readiness, allowed and rejected guard
   transitions, unknown source stamp or shape refusal, and transaction
   rollback on failure. Reuse the same clone with a verified reset when
   comparing paths. Clean up the clone and retain the exact source and
   target receipts.
3. Verify ordinary Build, Plan and Play retained and interrupted turns under
   the target reader and the intended recovery reader. Include Core v1 and
   v2 proofs, legacy and Event-bearing App observations, and deferred Play
   started and settled records. Require exact citation reopening and stable
   replay. Use the [App reader-fence procedure](../Runbooks/RUNBOOK-buddy-actions-cutover.md#app-reader-fence-releases)
   for the protected backup, drain, migration, and forward recovery
   boundary. The existing image rollback approval applies to the old stamp.
4. Before enabling Event offers, capture proof publication for the exact
   serving Graph revision, a compatible recovery receipt, and the signed-in
   and registered cohort acceptance evidence above. Recheck both capped
   witnesses locally and keep Gold local.

## Shared opening ballot rollout

Broad source lookup should use the shared retrieval ballot with the sources
each surface is authorized to offer. Build can contribute saved-page pointers
without first running separate page-selection and sufficiency votes. Anchored
turns and explicit page scope keep their existing access behavior.

Deploy the compatible reader with `DMB_SHARED_RETRIEVAL_SAVED_PAGES` unset.
Verify it can reopen both old turns and turns from the enabled path. Make that
reader the rollback image before setting the variable to `1` in the serving
container. Disabling the flag stops new shared-page records while preserving
the reader. Keep any image that lacks the reader out of rollback after
activation. Remeasure ordinary signed-in Build, Plan and Play from Send to
the first retrieval ballot. Record each decision and exact citation reopening.
