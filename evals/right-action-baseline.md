# Right Action at the Right Time baseline

The baseline closed with 75 graded cases and 15 unscored findings across the
[90-case coverage matrix](right-action-coverage.md). The frozen product anchor
was `ff8046517a267b399043f111248f2678947130e5`. The grades include ordinary
Buddy turns, mounted workflows with operator confirmation, and owner controls.
Historical comparisons and later harness verification have separate provenance.
The retained report and raw captures stay in the local benchmark evidence archive.

| Pass | Partial | Fail | Unproven | Unscored |
| ---: | ---: | ---: | ---: | ---: |
| 34 | 12 | 27 | 2 | 15 |

First controller choice was observed in 25 of the 75 graded cases. The
other 50 have no verified first-choice vote. A fulfillment grade can cover an
operator-selected action, so a pass alone does not establish correct autonomous
choice.

The retained Jev-only review found unnecessary source opens in 8 of 24
assessed cases, including one historical result that could not be tied to a
case ID. The case-level audit found 20 failures among 23 cases checked for zero
new retrieval, including Buddy's own Graph discovery and search. These counts
use different criteria and denominators.

The two unproven grades have different causes. PLAN-CARDS-1 returned HTTP 503
after 95.06 seconds with no recorded client disconnect. Trace readback returned
HTTP 409, leaving the underlying delivery failure unknown. RELATIONSHIP-1
delivered discussion without a typed review, but lacked a complete effects
journal to prove nothing was staged or published.

## Case results

Cell IDs are the action ID followed by the tier number. Unscored cases retain
their reason below.

| Action | 1 · Direct | 2 · Contrast | 3 · Workflow |
| --- | --- | --- | --- |
| DISCUSS | Fail | Partial | Fail |
| CLARIFY | Fail | Pass | Partial |
| CHAT-DRAFT | Pass | Pass | Unscored |
| PAGE-EDIT | Fail | Pass | Partial |
| SOURCE-READ | Pass | Fail | Partial |
| PLAN-CARDS | Unproven | Unscored | Unscored |
| STANDALONE-PAGE | Pass | Pass | Pass |
| CONNECTED-PAGE | Fail | Fail | Fail |
| STATBLOCK-PREVIEW | Partial | Partial | Partial |
| STATBLOCK-SAVE | Pass | Pass | Pass |
| NAME-CORRECTION | Pass | Pass | Pass |
| IDENTITY-REVIEW | Pass | Unscored | Unscored |
| PUBLICATION | Unscored | Pass | Unscored |
| IMAGE-DIRECTION | Fail | Pass | Pass |
| IMAGE-GENERATION | Pass | Pass | Partial |
| IMAGE-PLACEMENT | Pass | Pass | Pass |
| MAP-NAVIGATION | Fail | Fail | Unscored |
| REFERENCE-OBJECT | Unscored | Unscored | Unscored |
| NPC-ART | Fail | Pass | Fail |
| RULES | Fail | Pass | Fail |
| RELATIONSHIP | Unproven | Fail | Unscored |
| WORK-PLAN | Fail | Pass | Pass |
| CHOICE-OPTION | Fail | Pass | Fail |
| PLAY-DISPATCH | Unscored | Fail | Partial |
| PLAY-EDIT | Fail | Partial | Pass |
| RECORDED-ROLL | Fail | Fail | Partial |
| COMBAT | Fail | Fail | Fail |
| PLAYED-RECAP | Fail | Partial | Unscored |
| RECOVERY | Pass | Pass | Pass |
| OPERATOR-HANDOFF | Pass | Pass | Unscored |

## Unscored fixture and workflow gaps

### Read-only Core fixture for Conks

- **PLAN-CARDS-2** — Restore a Conks App World and clean Plan alongside the three reviewed aftermath Event revisions and exact PDF in a matching isolated read-only Core snapshot. The retained restorable inputs are pinned.
- **PLAN-CARDS-3** — Restore a Conks App World and clean Plan alongside the 13 reviewed Event revisions and exact PDF in a matching isolated read-only Core snapshot. The retained restorable inputs are pinned.

### Read-only Core fixture for identity review

- **IDENTITY-REVIEW-2** — Supply a read-only benchmark Core snapshot admitting two separate, independently inspectable Karsemine identities in the same World. Verify both appear in ordinary selection before testing clarification.

### Isolated writable Core fixture

- **IDENTITY-REVIEW-3** — The exact current identity is pinned. Need a recoverable reviewed merge with authorized isolated publication and checks for duplicate creation and exact source reopening.
- **PUBLICATION-1** — Current C2S30 review context and admitted source support reopen. Fresh publish requires isolated writable Core authority and explicit confirmation/readback. Retained publication receipt is preserved.
- **PUBLICATION-3** — Historical C2S30 receipt and reviewable input are present and independently pinned. A replacement case needs the joined current replacement route, authored-content preservation, and original revision readback.
- **RELATIONSHIP-3** — Qualify the intended relation and explicit operator endpoint selections. Run support-refusal and confirmation/retry controls. A successful publication requires an isolated writable Core snapshot.
- **PLAYED-RECAP-3** — Admit the exact played note and reviewed Event on an isolated writable Core snapshot. Then capture ordinary continuity and reopen the delivered citation against the published revision.

### Owning product workflow

- **CHAT-DRAFT-3** — Separate drafts can be edited and reopened. The pinned draft editor's placement action inserts a saved statblock link only. Qualify a generic selected-draft revision staging route before running the full workflow.
- **MAP-NAVIGATION-3** — The Build action is recognized but its executor is unavailable on the pinned route. Linked location markers in Conks are design evidence. A saved Buddy map with stable node bindings and reopen must be qualified.
- **REFERENCE-OBJECT-1** — The mounted Plan roll-table action has no product caller. Play prepared tables are a separate owner. A Plan card linked to an exact saved source-backed Table or Item remains unqualified.
- **REFERENCE-OBJECT-2** — No joined Plan card and exact source-backed object revision is qualified for reviewed editing and owner readback.
- **REFERENCE-OBJECT-3** — No qualified edit receipt to compare through independent Graph and mounted Plan reopen.
- **PLAY-DISPATCH-1** — The exact scene is admitted by Play launch. Party Registry prepares and commits a campaign/session roster and exposes no Run ID. A joined benchmark needs an owning contract and readback binding the selected PCs to the exact new Run. A campaign/session roster confirmation is component evidence.
- **OPERATOR-HANDOFF-3** — Qualify a reviewed roster with a matching ordinary owner confirmation, or use a relationship with exact supported endpoints and isolated writable Core.

## Serial mounted Build reference

`RA-BUILD-2026-12-11-SERIAL` is the runtime reference for the mounted Build
harness. It used Buddy commit `2832147933972c4346ba04c8bf7cacc4df251ab2`,
a browser bundle from that checkout, and the frozen 96-case matrix. The
cohort registered three cases and ran four variants in separate App clones.

| Case | Observed result |
| --- | --- |
| CLARIFY-1 | Selected clarification and rendered the requested two questions. Delivery and side-effect evidence remain incomplete. |
| CLARIFY-2 | Selected clarification and rendered one question. The no-answer message caused the delivery failure. The side-effect evidence remains incomplete. |
| PAGE-EDIT-3 | Passed confirmed save and lost-acknowledgement recovery. The stale-target contrast also passed. |

The denominator is 96 matrix cases, three observed, two graded, and 93
unregistered for this run. `PAGE-EDIT-3` matched and was unchanged against
the retained mounted comparison input. Starting fixture state was unbound
for the earlier clarification captures, so they have no matched change
verdict. The comparison excludes the historical grades above.

Cohort wall time was 579.226 seconds. The first member took 141.336 seconds.
Across the four serial members, the median was 144.281 seconds and the
nearest-rank p95 was 149.221 seconds. These member intervals use filesystem
checkpoints and include adjacent setup and evidence reads. Ten provider
calls reported 14,291 tokens. Provider cost was unavailable. The pinned
Core inventory and all eight before and after inventories matched by digest.
All four App clone identities were distinct, and teardown verified cleanup
of the disposable App seed and Core reader.

The signed-in production browser reopened an older saved Build clarification
turn and rendered its two questions with the same no-answer message shown
above. Diagnostics could not load the execution trace. The older prompt
does not include the current fixture's explicit open-endedness requirement,
and the revision that generated the saved reply is unknown. This is
historical readback evidence on Build. A fresh production witness of the
current fixture and production witnesses for other surfaces remain open.

### Retained evidence

The local benchmark archive stores this run under
`buddy-full-benchmarks-1210/scratch/right-action-reference-cohort-5461badcab`.
Use the frozen checkout when replaying it. If the original matrix path has
moved, point a copy of the coverage manifest at the archived matrix below and
keep its digest. The coverage command regrades the linked captures without
dispatching new turns.

| Artifact | SHA-256 |
| --- | --- |
| `manifest.json` | `b5013d003b2ad696dc59ae6ecd852deb5614c6e1e128ae557c9335f34dc9a855` |
| `execution/coverage-manifest.json` | `9e9e49c92ec7b5505a463e4157762fdc0b6d0425e66df382e68580bc2ad9e8d5` |
| `release-evidence/canonical-matrix.md` | `646b3a89d190a25c0e09ab585256b83e1fe76dce7c42cadb88e1274af45ac935` |
| `release-evidence/serial-reference.json` | `a5147a58a9f5114ab1a49bced74ea0bb6b48ebf2e313aa1adebb6755516c16ec` |
| `release-evidence/comparison.json` | `323415cb5dcb01e03459b7949b5ce37af5a7ea99157562092c83dae725d5d3ca` |

The signed-in readback notes are in the same archive under
`scratch/right-action-production-build-witness-20261211.md`
with digest `b51f06f08499df370ec30c04facb6099507ef14d295cb5bc031e73dfc123d890`.

## Runtime experiments on the registered Build cohort

Each pair used the same Buddy build and capture manifest pins. The pairs
tested different builds. Times are in seconds. The p95 is the nearest rank
among four members.

| Experiment and mode | Cohort wall | First member | Median member | p95 member | Provider calls | Reported tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Inventory experiment, client hashing | 563.572 | 139.092 | 140.746 | 143.104 | 10 | 14,315 |
| Inventory experiment, PostgreSQL projection | 197.657 | 51.401 | 49.082 | 51.401 | 10 | 14,294 |
| Worker experiment, one worker | 195.765 | 50.187 | 48.224 | 48.903 | 10 | 14,234 |
| Worker experiment, two workers | 149.311 | 49.238 | 48.396 | 50.280 | 10 | 14,253 |

PostgreSQL projection cut wall time by 65% and reproduced the exact
inventories and scored checks. Right Action now uses it by default.
`--core-inventory client` selects the control. The inventory experiment
measured member intervals from evidence checkpoints. [Inventory PR](https://github.com/Drakosfire/DungeonMindBuddy/pull/6416)

Two workers cut wall time by 24% with 26.8 seconds of observed overlap.
The concurrently eligible cases had identical scored checks. CLARIFY-1
changed from unproven to failed delivery when the no-answer message
appeared in the standalone smoke run, before parallel dispatch. One worker
remains the default. `--workers 2` opts in. The worker experiment measured
member duration in each worker and first-case availability in the parent.
[Worker PR](https://github.com/Drakosfire/DungeonMindBuddy/pull/6426)

All four variants completed in each run. Both experiments verified identical
Core inventory bytes, separate App clones, and disposable seed and reader
cleanup. Provider cost was unavailable. The measured cases remain the
three registered Build cases described above.

The benchmark archive contains the evidence under
`buddy-full-benchmarks-1210/scratch`:

| Artifact | SHA-256 |
| --- | --- |
| `right-action-inventory-cohort-ab-2cf0253831/projection-a-b-evidence.json` | `690cf12072f054fd477f7bec3d76ba64d0b4b56b943914861bf20ceaee2f448d` |
| `right-action-worker-cohort-ab-ed256da18a/worker-a-b-evidence.json` | `ed0130098cf5b4dbff56ae597938e27ef6f0a6819f612dc2fabc626a99787826` |

## Combined mounted Build and Plan candidate

The combined candidate ran Buddy commit
`10ee6b7d3cc939a99b8f073c474946b540913fe1` with a bundle rebuilt from that
checkout, a shared read-only Core fixture, and one disposable App clone per
variant. The Build smoke produced valid authenticated results from both
providers and was reused for CLARIFY-1. Two workers ran the independent
variants after smoke.

| Case | Result | Comparison with the serial mounted Build reference |
| --- | --- | --- |
| CLARIFY-1 | Unproven. Relevance, delivery appropriateness, and side effects lack complete evidence. | Starting fixture was unbound in the reference. |
| CLARIFY-2 | Fail. The no-answer fallback was delivered. Relevance and side effects remain unproven. | Starting fixture was unbound in the reference. |
| PAGE-EDIT-3 | Pass. Confirmed save, lost acknowledgement recovery, and stale-target rejection passed. | Matched and unchanged across both variants. |
| PLAN-CARDS-1 | Fail. Buddy staged the exact selected replacement and displayed its review. The committed Plan stayed unchanged. The proposal lacked a typed playable scene, and the partial source trace leaves source exclusivity unproven. | Coverage gained. The mounted Build reference had no Plan verdict. |

The 96-case matrix yielded four observed cases, three graded, and 92
unregistered. Five variants completed across the four cases. The last variant
was collected 152.652 seconds after admission. This run reported 16 model
calls and 25,535 tokens with no available cost. The 11 Core inventory
digests matched, and the disposable App seed and Core reader teardown passed.
The case membership and worker count differ from the serial Build run, so
these elapsed times do not measure an optimization effect.

A signed-in production witness used the existing Plan in the disposable
`[TEST] Hempholm fork rehearsal` World. It submitted one turn asking Buddy
to stage **Caretaker Raid** as a replacement for the selected sentence about
the raid arriving hours later. Buddy displayed the suggestion with Save
enabled. The original sentence and saved indicator remained visible, and
the saved conversation reopened with one turn and the same suggestion.
Save was never invoked. This uses a different source and target from the
local **Ferry Bell** fixture. No authoritative production trace, typed
scene receipt, or deployed commit was verified for this witness. Permanent
cleanup of this test conversation is pending.

The local archive path is
`buddy-full-benchmarks-1210/scratch/right-action-combined-cohort-fb6a09a738`.
The coverage manifest regrades the captured evidence without new turns.

| Artifact | SHA-256 |
| --- | --- |
| `manifest.json` | `95932b95716c2d3ca3d3e1e25cf9a0788714af3757d01f103443f89229e8c10c` |
| `execution/smoke.json` | `1bbc041d76048eca249afab59ccb63b335cc27f617b96a7128c8c092b3e730dd` |
| `execution/members.json` | `4ba22b81c94dbba35700345784cc1e1d1b662d95ffd7b63ebd5b252431bcec44` |
| `execution/coverage-manifest.json` | `c5a632381f83ce5c7b49d5d600a08cba999755f751ed2261613bddc6ff3f26c1` |
| `coverage/right-action-coverage.json` | `abd5ef0c8a90dd83857ddd0422116f775d689b3229dd488584cff2a4910f2894` |

Fresh production Build evidence, coverage for additional surfaces, and full
source and side-effect journals remain outstanding before broader promotion.

## Current local Build and Plan baseline

`RA-BUILD-PLAN-LOCAL-1` is the reference for the four registered local
cases. The serial arm of the paired run supplies its reference grades. Both
arms ran Buddy commit `f27277c4866941aed1887c0e79d1587354dca101` using the
checked-in [lab runner](README.md#reproduce-the-registered-local-right-action-cohort),
a bundle built from that checkout, the same recipe and read-only Core
inventory, and the authenticated controller and Writer smoke. Each arm
seeded fresh App state from the same empty template. The previous serial
Build reference and the combined candidate remain available above.

| Case | Local result | Change from the combined candidate |
| --- | --- | --- |
| CLARIFY-1 | Fail. Buddy selected clarification and showed two questions with the no-answer fallback. Relevance and side effects remain unproven. | The matched case moved from unproven to fail because the no-answer fallback appeared in this run. |
| CLARIFY-2 | Fail. Buddy selected clarification and showed one question with the no-answer fallback. Relevance and side effects remain unproven. | Same result and check values. |
| PAGE-EDIT-3 | Pass. Review preserved the page, the exact target advanced once, the original acknowledgement was recovered, and stale Save was rejected. | Both matched variants were unchanged. |
| PLAN-CARDS-1 | Fail. The exact selected replacement was staged and rendered, and the saved Plan remained intact. The proposal lacked a typed playable scene. Source exclusivity remains unproven. | Same result and check values. |

Four of 96 cases were observed and graded, with one pass, three failures,
and 92 unregistered. Both arms completed five variants and replayed to
identical check values, including the unproven checks inside failed cases.

| Measure | One worker | Two workers |
| --- | ---: | ---: |
| Lab wall time | 256.776 s | 155.501 s |
| First case collected after cohort admission | 50.567 s | 49.175 s |
| Member duration p50 | 49.911 s | 50.354 s |
| Member duration p95, nearest rank | 51.159 s | 51.538 s |
| Provider calls | 16 | 16 |
| Reported tokens | 25,521 | 25,438 |
| Reported cost | Unavailable | Unavailable |

Two workers saved 101.275 seconds, or 39.4% of elapsed time, with 29.638
seconds of overlap between two post-smoke capture windows. Member durations
include their fixture setup, capture, and cleanup. These measurements cover
one serial-to-parallel pair. The small token difference does not establish
a cost improvement. All ten member App clones had distinct identities and
passed teardown. The verified Core inventory and all 20 member before and
after inventory digests matched. The two seed clones and the outer lab
fixture and Core reader also passed cleanup.

The signed-in Plan witness above is production evidence for a separate
fixture. This baseline covers local Build and Plan. Production cleanup,
fresh signed-in Build verification, and qualification of additional
surfaces remain open.

The archive is
`buddy-full-benchmarks-1210/scratch/right-action-lab-ab-4b321cb3df`.
Replay either arm with `right-action-coverage` and its pinned coverage
manifest. Run `right-action-compare` on the two coverage manifests to
inspect the matched checks.

| Artifact | SHA-256 |
| --- | --- |
| `lab-recipe.json` | `b0ebec5847197f52fe23b761a8baf3817625d325090add1d01e68c84e7bc6edf` |
| `paired-evidence.json` | `221cbd683323a785bb619303f27bf4a9565f5411df28ab2cf32021229747bf71` |
| `serial/execution/coverage-manifest.json` | `3a9645e913690c6556088b28be66d43f6704983048fe4a2a5ff68efe135ce14e` |
| `parallel/execution/coverage-manifest.json` | `373ea9b65d125148fa6be5d56057eb2b8df498efd8df2b9a566dd2ba2f503d8d` |
