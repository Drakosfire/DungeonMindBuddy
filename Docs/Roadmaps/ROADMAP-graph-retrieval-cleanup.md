# Graph retrieval cleanup

**Status: Implementation shipped. Qualification remains open at 71/72.**
The reader changes and Explorer projection shipped. Build, Prep and Run
live Sends, exact citation reopening, recap limits and the latency gate
passed. Q08 is still one required item short in the integrated cohort.
[Integrated qualification](#integrated-qualification-result) · [Live Sends and cleanup](#signed-in-send-and-cleanup-receipt)

Build, Adventure Prep, and Adventure Run share a retrieval scheduler. Keep that scheduler and its evidence-admission guarantees. Bound seeded search, replace repeated reads underneath the scheduler, and document which reader serves each action. Change internal contracts directly when that simplifies the read path.

The serial runtime changes are **seed bounds → batched entity reads → evidence indexing → integrated qualification**. Land each independently from main. Start the reader map and the Prep timing baseline alongside the search work. The [shared retrieval roadmap](archive/ROADMAP-shared-retrieval.md) and [qualified release measurements](../Reports/REPORT-retrieval-rebuilds.md#qualified-release-and-production-proof) establish the baseline.

## Wave 1 — Map the readers and bound search

1. **Complete the reader map.** Trace ordinary Sends, direct search, object, neighborhood and evidence reads, Explorer, authoring selectors, citation reopen, and recovery from their UI or API entry through Buddy, App, and Core. In the [retrieval decision](../Design/DECISION-action-and-retrieval.md), record each action's reader, authority check, bounds, owning test, and whether it serves fresh or historical work. Complete the relevant row before replacing a reader. For each deletion, identify its replacement or establish that it has no callers. Coordinate frontend wrapper deletions with [PR #2405](https://github.com/Drakosfire/DungeonMindBuddy/pull/2405).
2. **Enforce the seeded-search budget.** Deduplicate seeds and reject a request whose distinct seeds exceed its node budget before Graph I/O. Preserve accepted ordering and missing-seed reporting. Apply the same contract at direct API and broker boundaries. Cover zero seeds, duplicates, exactly at budget, one over budget, and missing seeds. Verify zero Graph reads on rejection and at most the requested node count on success.
3. **Attribute the Prep delay.** Before reader changes land, replay the pinned source turn with matching selected work and evidence pins. Use the existing trace from first Jev dispatch to writer-ready, counting overlapping App and provider spans once. Record the expensive operation, its owner, and its elapsed contribution if reproducible. Otherwise record the result and close the investigation. Add timing only when it distinguishes remaining causes.

[Reader map PR #6337](https://github.com/Drakosfire/DungeonMindBuddy/pull/6337) and the [paired Prep timing finding](../Reports/REPORT-retrieval-rebuilds.md#wave-1-adventure-prep-replay) record the baseline work. The [reader map](../Design/DECISION-action-and-retrieval.md#graph-reader-map) records the fresh and historical paths. [PR #6336](https://github.com/Drakosfire/DungeonMindBuddy/pull/6336) implements the seeded-search admission contract and records its focused verification.

**Release evidence.** The [paired replay PR](https://github.com/Drakosfire/DungeonMindBuddy/pull/6338) compares matching source revision and excerpt digests. The [published image](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48579310833) and [production deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48580020593) delivered `74b9ede70ec`. Public live and ready checks passed. The production listener keeps local-operator authentication disabled. A separate loopback HTTP test worker inside the healthy serving container exercised the deployed route, normal local-operator authentication, and live Elderwyld Core reads. Two distinct seeds at a one-node budget returned 422. Zero seeds, duplicate seeds and an absent seed returned 200, preserved the node cap and reported the absent ID. The focused route and broker tests verify rejection before Graph I/O.

## Wave 2 — Remove repeated work

4. **Batch selected-entity reads** after slice 2. Use Core's existing batch APIs, preserving the distinction between subject-only and complete reads with incoming relationships. Delete the superseded loops. On fixed multi-entity search inputs, compare individual and batch calls, ordered nodes, incoming edges, visibility, misses, and exact source pins.
5. **Index evidence supporters once** after slice 4. Build the reference-to-assertion lookup in one traversal. Match reviewed observations against the first readable emitted anchor, preserving order and the output cap. Verify one index build per projection and identical ordered citations with shared evidence, multiple supporters, and a truncated anchor list.
6. **Simplify direct HTTP routes** independently after mapping their contracts. Resolve the GM principal once per handler and consolidate identical exception translations. Verify one authentication per request and preserve success, denial, malformed-request, and persistence-error responses.
7. **Open one inspected entity directly.** Replace catalog enumeration with an exact authorized lookup. Verify zero catalog listings for an admitted entity, existing hidden and missing responses, pinned reads and stale bindings. Open the entity through the rendered inspection surface. Land serially with slices 4–5 when edits overlap.

### Wave 2 delivery and verification

| Outcome | Fixed-input comparison | Evidence |
| --- | --- | --- |
| Batch search and navigation reads | Search changed from six complete and four subject lookups to two complete batches and one subject batch. Provenance reads fell from 11 to 5. Navigation changed from four subject lookups to one batch, with provenance reads falling from 5 to 2. The same initialized Core graph produced identical ordered results, incoming edges, missing IDs, visibility and exact pins. | [Batching PR and focused tests](https://github.com/Drakosfire/DungeonMindBuddy/pull/6341) · [Independent review](https://github.com/Drakosfire/DungeonMindBuddy/pull/6341#issuecomment-7591454791) |
| Index selected evidence | Search assertion visits fell from 7 to 4, object visits from 6 to 3 and reviewed-anchor visits from 7 to 3. One subject-qualified supporter index was built per object or search projection. Reviewed assertions share the first readable emitted anchor; unreadable or truncated anchors cannot win. Mounted controls compared shared references and multiple supporters at caps of two and one, and reopened the selected citation. | [Indexing PR and focused tests](https://github.com/Drakosfire/DungeonMindBuddy/pull/6343) · [Independent review](https://github.com/Drakosfire/DungeonMindBuddy/pull/6343#issuecomment-7591536107) |
| Authenticate direct routes once | All six successful reads went from two authentications to one. On the same disposable Core fixture, 36 comparisons retained identical status and body bytes across success, denial, malformed body, query-parameter rejection, and persistence failures. | [HTTP PR and focused tests](https://github.com/Drakosfire/DungeonMindBuddy/pull/6340) · [Independent review](https://github.com/Drakosfire/DungeonMindBuddy/pull/6340#issuecomment-7591448197) |
| Inspect one entity | Both an admitted subject and an incoming-only endpoint went from one catalog listing plus one exact lookup to a single exact lookup. Hidden, isolated and missing entities retained their 409 response. Stale binding reached neither reader. The six historical-pin comparisons matched status and response payload. | [Exact lookup PR and focused tests](https://github.com/Drakosfire/DungeonMindBuddy/pull/6345) · [Independent review](https://github.com/Drakosfire/DungeonMindBuddy/pull/6345#issuecomment-7591613134) |

Production activated revision `258ee115b2a` after the PostgreSQL 19 migration to App schema 0228. The running image matched the published candidate and reported healthy. [Image publication](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48584576729/attempts/2) · [0228 migration](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48592548585) · [Production deployment and readiness](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48596532980)

On the pinned Elderwyld revision, production-image probes matched baseline status and response hashes for search, campaign complete-object denial, World complete-object success, and citation reopen. Each route authenticated once, down from twice. The matched search changed from four complete and four subject lookups to one batch of each. One supporter index was built and assertion visits fell from 21,535 to 640. Entity inspection kept the same response hash with one exact read and zero catalog listings. In the signed-in managed Graph, Find → Explore opened Yorrik Grent in Selected object details. These read-only checks created zero test conversations.

## Wave 3 — Resolve measured costs and qualify the release

8. **Decide whether Explorer needs its intermediate catalog.** On a populated World, measure catalog construction and projection separately during an Explorer open. If the intermediate records materially contribute to elapsed time or allocation, replace that step with direct presentation projection. Compare visible nodes, edges, completeness, revision binding, and access behavior. Otherwise retain it and record the measurement.
9. **Resolve the Prep finding.** If slice 3 isolated an expensive operation, replay the pinned turn after the relevant Wave 2 change. If the cost persists, change its identified owner in a separate PR. Verify reduced operation cost with identical selected evidence and citation reopens. Close with the recorded result if the original delay did not reproduce.
10. **Qualify the integrated release.** Use focused checks per PR and run the registered writer-off cohort once on the integrated candidate. Require 15/15 verified packets, 72/72 required evidence items, exact reopening of every offered citation, zero whole or over-cap recaps, and median writer-ready at or below 6.54 seconds. Compare median and slowest case to the qualified 5.016 and 10.617 seconds respectively. Verify anchored and source-required Sends across Build, Prep, and Run, and exercise the changed inspection and Explorer actions. Preserve evidence, delete the owned test conversations, verify cleanup, and update the reader map with surviving paths and release receipts. Follow the [release gates](archive/ROADMAP-shared-retrieval.md#remaining-delivery-order).

### Adventure Prep timing decision

Closed without a reader change. The matched Wave 1 replay preserved the selected work, exact source revision and excerpt, and successful citation reopen. Host time outside Jev fell from 8.944 s to 6.118 s. The largest historical source materialization fell from 2.156 s to 0.729 s, and the turn acquired no Graph evidence. The replay did not reproduce the original delay at its recorded magnitude or isolate a persistent cost owned by a Wave 2 reader. The integrated qualification still includes Adventure Prep. [Matched replay and span accounting](../Reports/REPORT-retrieval-rebuilds.md#wave-1-adventure-prep-replay)

### Explorer catalog measurement

The initial latency measurement supported retaining the intermediate catalog. The signed-in managed Elderwyld Graph rendered 3,012 objects. An isolated worker using the production image timed four reads of `rev:131d7f948ea7d8b88dec0b7a27fbc912` through the Explorer graph-envelope service. Timings exclude browser rendering and network transport.

| Read | Envelope (ms) | Catalog incl. admission (ms) | Pin and Core listing (ms) | Remaining catalog work (ms) | Presentation projection (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| First | 4439.93 | 3650.73 | 3586.85 | 63.88 | 70.01 |
| Repeat 1 | 1883.12 | 1772.51 | 1709.84 | 62.67 | 82.56 |
| Repeat 2 | 1296.75 | 1184.35 | 1116.22 | 68.13 | 87.81 |
| Repeat 3 | 1482.19 | 1380.94 | 1309.29 | 71.65 | 74.25 |

The remaining catalog work includes intermediate record construction and the catalog response binding check. Even eliminating the entire remainder would save at most 5.3% of the measured envelope time. Revision resolution and Core admission account for most of the cost and are required with either projection. The initial pass did not measure allocation.

A follow-up allocation measurement superseded the retention decision. In one isolated production-image worker, the shipped and direct implementations returned identical canonical graph bytes for the same pinned revision (3,012 nodes and 5,456 edges). Peak traced Python allocation after Core listing fell from 22,119,554 to 15,389,495 bytes, a 30.4% reduction. The direct implementation consumes admitted typed records and streams assertions into presentation projection. The explicit inspection catalog still serializes its API response. The private graph response SHA-256 for both arms was `27f7a5607d56b238e15a7716c9822f920d991643ed3a40af661297d14b8c4438`.

Buddy deployed direct projection from merge `e83feb98549`. In the signed-in production browser, Elderwyld Explorer reported 3,012 loaded objects. Selecting “Laughing” Yorrik Grent through Find opened the selected-object details and showed two objects and one relationship. This browser check covers Explorer. The Build, Prep, and Run Send checks are separate. [Projection PR](https://github.com/Drakosfire/DungeonMindBuddy/pull/6362) · [Production deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48664063001)

A follow-up browser check on the subsequent Home release let the revision-bound entity read finish. Yorrik’s details showed the Overview, one connection, and the Campaign 2 source summary while the Explorer view remained marked partial. **Read supporting source** opened the exact Campaign 2 excerpt that identifies Yorrik as a member of the Steel Fangs. [Serving deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48664890616)

### Integrated qualification fixture

The candidate diagnostic on `41dcd6f4de6` reached writer-ready for nine registered Build questions before the run stopped. The retained request template matched the case list and Build route, but the Q02 authority receipt showed Graph `rev:5293c1b237a0064bd16fffd080bfa6b1` and acquisition epoch 194. These captures do not qualify the release. Their disposable App database was removed, and the read-only Core inventory matched before and after.

The registered run requires Graph `rev:5c052d7d5bd8e97bfa06fcf161278905` and source epoch 388. The prior run removed both disposable database fixtures. A read-only production lookup also reported that the requested revision was missing. Recover a retained source fixture or reproduce the exact derived revision and source epoch, then verify both from the candidate's mounted authority before dispatch. [Qualified release pins and cleanup receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/6330#issuecomment-7575628043)

### Fresh-snapshot qualification result

The epoch-388 fixture remains the historical comparison. A fresh disposable restore pinned Elderwyld Graph `rev:131d7f948ea7d8b88dec0b7a27fbc912` at source epoch 1441 before dispatch. Buddy `41dcd6f4de6` ran the registered 15 Build cases once at the writer-off transport boundary.

| Gate | Result |
| --- | --- |
| Writer-ready packets | 15/15 |
| Required evidence | 71/72 |
| Exact citation reopens | 3,509, all offered citations |
| Whole or over-cap recaps | Zero violations across 4,534 captured recap ranges, including the per-range and substantive-union checks |
| Median and slowest writer-ready | 5.003 s median versus 5.016 s historically. Q09 was slowest at 12.012 s versus 10.617 s historically. The median met the 6.54 s gate. |

The epoch changed, so the historical times are context for the gate, rather than a matched estimate of the code change. All 75 Jev calls were metered (888,128 input and 203,483 output tokens). Writer provider calls were zero. The disposable App database was verified absent. The Core inventories matched before and after the run, and the local Core container and data volume were removed. The private candidate manifest digest is `a5fe9d4c744a2e281fe4048001db1ef86e3a9ed3b04068a5e147175ad86c1eed` and the scored receipt digest is `65baba7ecf90efb9d6a66f732ec39ddb7fa16861497cd17b717aacaa43fe9b69`.

Q08 covered 4/5 items. The exact 130-byte witness has eight covering references and 48 supporting assertions in the pinned Graph. The frozen query admitted six of those assertions across three Graph object offers. The retained Jev votes explicitly excluded all three offers, so none of the six assertions was authorized. The offers conveyed object labels and a generic action description. The selection trace establishes where the witness was lost. It does not establish why the model excluded the offers or that a presentation change would recover them. All 306 offered Q08 citations reopened exactly. The bounded search and direct-source catalogs omitted a section containing that witness. The evidence gate remains open. [Historical qualification receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/6330#issuecomment-7575628043)

Two focused Q08 ballot comparisons did not support a runtime change. The correctly decoded repeat of an earlier ballot selected one of three witness-bearing offers in the original arm and zero when eligible objects included bounded assertion labels. The registered run excluded all three, so the original replay also demonstrates selection variance. On the exact retained last ballot (wire SHA prefix `cb66cead902b42`), the original and a variant asking Jev to check each requested detail before finishing both returned `finish_with_gaps` and selected zero witness-bearing offers. These comparisons made no Graph acquisitions or writer calls and do not change the registered score. The first label pair was excluded from scoring because the replay script had read the wrong SDK response field. The replay Core container and its data volume were removed.

### Integrated qualification result

The registered writer-off cohort ran once after the Explorer change, pinned to Buddy `968b6368d32`. Its server, application state, and evaluation code matched the Explorer merge `e83feb98549`. The isolated restore mounted Elderwyld Graph `rev:131d7f948ea7d8b88dec0b7a27fbc912` at source epoch 1441.

| Gate | Integrated result |
| --- | --- |
| Writer-ready packets | 15/15 verified |
| Required evidence | 71/72. Q08 recovered four of five items. All other cases recovered every required item. |
| Exact citation reopening | All 3,400 offered citations reopened exactly. |
| Whole or over-cap recaps | Zero violations across 4,406 ranges, including both individual ranges and their substantive union. |
| Writer-ready median | 5.074 s versus 5.016 s historically, within the 6.54 s gate. |
| Slowest writer-ready | Q02 at 10.382 s versus the historical slowest of 10.617 s. |

The historical timings used epoch 388 and serve as reference values. Jev metered all 68 calls with 741,823 input and 175,729 output tokens. There were zero writer provider calls. The App clone was verified absent, the Core inventory matched before and after, and the disposable Core container and volume were removed. The private per-case receipt SHA-256 is `fad94566f89a2af10d1b334ea49729d6590b3f74eeb99d3ba89a7aaf6e211626`. The evidence gate remains open at 71/72.

### Signed-in Send and cleanup receipt

In Elderwyld, the Build anchor answered from the saved Tower Salvage Exchange page. The Adventure Prep and Run anchors quoted their committed scenes. All three reached the writer without a fresh evidence read. The source-required Sends in Build, Prep, and Run acquired published recap excerpts and reopened them through the rendered citation controls. The first Build source probe found recap evidence without locating the separately requested Fellinor page. A follow-up named the published Session 29 recap and reopened its exact cellar passage. The Prep anchor and Run source Send used the composer's suggested source and ruling modes, respectively.

The initial Build pair ran on `e83feb98549`. The Adventure pair on each surface and the final Build source check ran on `f0c2e2168ff`, the subsequent Home release containing the Explorer change. Buddy's conversation erasure service deleted both owned conversations and evidence. Exact-ID lookups confirmed both conversation IDs and all seven Turn IDs were absent. The private Turn event and cleanup receipt SHA-256 is `40fcf0ce83e18c686b11bd7b69a1c3a0a4ceba8e27ae1123ce6f6eabba88730a`. [Explorer deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48664063001) · [Subsequent production deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48664890616)
