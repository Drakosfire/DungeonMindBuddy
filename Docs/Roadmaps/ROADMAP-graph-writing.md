# Graph writing and automatic corpus ingestion

**Roadmap closed, 2026-12-12.** Graph writing, chat receipt recovery,
automatic Markdown and recap publication, and explicit private depictions are
deployed. The disposable World has both C6 campaigns and their saved recaps.
C6 publication, cross-session reuse, and campaign namesake isolation are
verified in Graph, including explicit recap chronology after reload. Fresh chat
recovered the recap lookup and opened citations from both campaigns.
C7–C10 and the fresh-chat relationship citation are verified. The same-World
readback now includes an untagged import and a recap on one Graph identity, with
separate citations in a fresh conversation. Test conversation cleanup is
verified.
[Delivery evidence](#delivery-evidence-through-2026-12-12)

## Corpus ingestion v1.1 · production replacement in progress

The GM should be able to process one saved page and see qualified claims
with the correct sources, including earlier campaign events. Preserve
existing manual edits, campaign isolation, held proposals and historical reads.

1. **Reader and admission.** [The reader](../../src/graph_memory/extraction/corpus_reader/reader.py)
   receives already authorized immutable Markdown revisions. It checks World,
   campaign, source digest and order before dispatch. Recaps use current-only
   questions followed by one extraction with earlier same-campaign sources.
   References use one extraction with whole earlier sections selected newest
   first within the frozen 32 KiB history allowance. This reproduces the tested
   reference budget. Older sections may be absent. It does not limit the current
   source or imply completeness. The reader keeps visible link labels and
   excludes imported metadata headers, HTML comments, inline destinations
   and Markdown link definitions. The source owner still opens the original
   line bytes. This is not a filter for private text pasted into visible prose.
   Revisit the allowance if a production source
   needs an omitted section.
2. **Saved-document processing and publication.** Supply exact revisions under
   the existing processing lease. Verify the provider wire, retry recovery,
   evidence registration, target freshness and readback through the product.
   [Document support](../../apps/live_control_server/services/corpus_support.py)
   binds an ordered set of admitted pages to one graph revision. Callers select
   eligible history. The fence checks each page’s storage owner independently,
   then requires earlier, distinct sessions from the same narrative campaign
   for recaps. It locks all selected pages in document order for first
   dispatch. An acknowledged graph write can replay without a second dispatch.
   A single withdrawn receipt cannot recover a multi-page write. Keep an
   unresolved packet for reconciliation in that case. The
   [two-store regression](../../tests/test_automatic_record_document.py) covers
   edits between preparation and commit, missing pages and lost replies.
   [Claim preparation](../../apps/live_control_server/services/corpus_claim_writer.py)
   takes the admitted finding and its cited pages. It checks each line
   against the immutable input, then uses the actual registered evidence IDs
   to distinguish current and earlier support. The GM-visible statement
   carries its typed fields in the summary’s World context. The unmodified
   response, question answers and blocked links stay with the reader.
   A report records what the source reports. Hypotheses and proposals use
   belief and plan modes. Only observed events get an occurrence anchor.
   A history claim is separate from the events it compares. Approved local
   reference links remain scoped to the source. They are not durable entity
   IDs. Claim preparation neither resolves identities nor places events on
   a timeline. The caller must journal the exact packet before dispatch.
   Production defaults to Terra for newly requested signed processing on
   record-backed Worlds. Set `DMB_CORPUS_READER=legacy` to roll back new
   requests. Snapshot Worlds retain the previous route and retries retain
   the original reservation, including after rollback.
   The worker reads earlier eligible recaps in the same campaign, omitting
   ambiguous duplicate sessions. Reference pages currently run independently.
   Each reply is retained before the next stage. A lost provider acknowledgement
   requires inspection. A lost graph acknowledgement reopens the journal.
   Anonymous imports, existing pages and the historical migration remain separate.
3. **Existing World cutover.** Reconcile saved pages, duplicate recaps,
   existing identities, manual relationships and source visibility on an
   isolated copy. Require paired recovery, a verified parent and signed-in
   acceptance before replacing the serving graph.

Step 1 changes no live worker. Its [focused tests](../../tests/test_corpus_reader.py)
exercise the request and response boundary. The private replay decoded 172
saved responses. All 3,866 admitted records, their evidence sets and 1,623
related assertion pairs matched. The same 18 records and one edge stayed held.
The response remains available for audit. Only qualified findings and their
validated related IDs are eligible for translation. Never use raw model links
or treat name equality as proof of identity.

Fresh requests keep revision hashes, storage paths and run IDs off the model
wire. The cue stage selects local line IDs instead of transcribing quotes.
This changes the production request. Replay establishes admission parity only.

## Current follow-up · vocabulary consistency

**Migrated and verified 2026-12-28.** [World vocabulary results and recovery](../Reports/REPORT-world-vocabulary.md#production-cutover) cover canonical producers, Core 0055, profile 5, the live copy comparison, history and signed-in inventory. Zero current terms still need replacement. Preserve the 209 historical endpoint exceptions until narrower evidence supports a decision. Old descriptors remain for historical reads and receipt verification only.

## PostgreSQL document publication

The automatic worker can register several exact passages under the saved
page lock. It keeps a typed document proof and the whole operation in its
existing candidate journal. On retry, it checks the original operation ID
before attempting a new write. A withdrawn source permits historical
settlement only. This result is internal and grants no current source access.
The isolated checks cover converted and new documents, a lost journal reply
and a mismatched candidate. This work has no live activation.

On record storage, automatic ingestion nominates names through the word
index and rechecks exact names and corroboration within the campaign.
Relationship checks open the two endpoints and follow relevant precedence
links for cycle detection. Observed events reuse the same session and
passage witnesses. Placement requires a unique admitted timeline and a
profile that declares the relationship. The worker still saves the observed
event on a profile without that optional relationship.

For a linked map, the worker checks the exact label against indexed
candidates across campaigns. It holds ambiguous matches, rechecks the
selected World place after admitting the label and publishes one supported
summary. Removing the depiction removes access to the map evidence.

If a save committed before storage conversion and the journal reply was
lost, retry the original operation. Core reopens the sealed v1 result.
WorldKeeper verifies the historical parent and child. This exceptional
recovery can reconstruct those revisions. An unpublished snapshot packet
needs fresh preparation on the current records.

Connected pages use the same saved document support. Each authored
declaration keeps its own byte interval. The signed review covers the
specific record parent and prepared operations. A first save rechecks the
operator, selected identities and current page under the page lock. After
a lost reply, retry with the same operation to verify the saved child even
if the author has continued writing. A stale unpublished review requires
fresh confirmation. The HTTP response still carries the page, connection
IDs and publication receipt.

A creature draft with saved mechanics and no PDF regions uses the exact
draft body as its evidence. The GM confirms a signed plan. Retry with the
original token to recover a committed result after a lost reply. After
storage conversion a saved snapshot review can recover, while an unsaved
one needs fresh confirmation. Record storage still needs PDF region
registration before activation. For now it refuses those drafts before
admitting the body, so the PDF evidence cannot silently disappear.

Manual World page and Recap review screens look up intervals for the
selected admission only. They compare the exact saved source and each
quote with Core’s verified digests. Only support passages are selectable.
Context evidence and evidence from other sources stay out of the list.
Opening the review does not create an admission or advance the graph.

A manual save checks selected facts against the reviewed source and
keeps the signed record parent with the original operation. Confirmation
checks the current page before its first write. Recap chronology uses the
selected events and admitted campaign timeline. Keep the original packet
on lookup failure. Retry it to recover a verified child without publishing
again. An unsaved pre-conversion packet requires fresh review.

Delivery sequence proposed 2026-12-06. Evidence reconciled 2026-12-11.

A GM can create a place, tell Buddy who lives there, then import notes and a map.
Graph and conversation should agree about the place, its residents and the
sources behind each claim. Saving or importing is the last routine user action.

## Delivery order

Use serial PRs from freshly fetched main. Merge each before branching for the
next. Each row links to the PR scopes, exclusions and tests. Check the evidence
below before selecting the next slice.

| Order | Outcome | Exit condition |
| --- | --- | --- |
| [G1–G2](../Plans/PLAN-shared-graph-writing.md#shared-writes) | Shared writer | One commit creates a named object and connects it to an existing object. Replay returns the same IDs. |
| [G3–G4](../Plans/PLAN-shared-graph-writing.md#manual-authoring) | Manual authoring | From a place, connect an existing person or create one inline. Both survive reload. |
| [G5–G6](../Plans/PLAN-shared-graph-writing.md#conversation) | Conversational writes | A direct command persists once. Brainstorming never writes. |
| [C1–C3](../Plans/PLAN-automatic-corpus.md#saved-documents) | Automatic saved context | A saved tag is discoverable from the object without extraction. Editing removes stale support. |
| [C4–C6](../Plans/PLAN-automatic-corpus.md#text-and-recaps) | Automatic text ingestion | An untagged import and a recap enrich the same identity with separate citations. |
| [C7–C9](../Plans/PLAN-automatic-corpus.md#images-and-maps) | Visual sources | A depiction and a map region open from that object's evidence. |
| [C10](../Plans/PLAN-automatic-corpus.md#retirement) | Simplification | Retire redundant entry points individually after replacement and recovery proof. |

### Delivery evidence through 2026-12-12

| Slice | Verified progress |
| --- | --- |
| G1–G2 | Shared writer and atomic create-and-connect merged. Signed-in Graph readback after reload showed one new object and one directed edge. [Shared writer #6458](https://github.com/Drakosfire/DungeonMindBuddy/pull/6458) · [Atomic write #6463](https://github.com/Drakosfire/DungeonMindBuddy/pull/6463) · [Hosted inline readback #6468](https://github.com/Drakosfire/DungeonMindBuddy/pull/6468) |
| G3–G4 | Managed Graph uses one deliberate Save for Add, Connect and Create and connect. Hosted keyboard saves and narrow-layout checks passed, and objects and edges survived reload. [One-Save acceptance #6474](https://github.com/Drakosfire/DungeonMindBuddy/pull/6474) |
| G5–G6 | Signed-in Build chat recovered the saved reply after reload, opened both records and found the directed relationship from a fresh chat. The controlled regression proved retry after a lost post-commit response returns the same records. The user waived separate browser interception. [G6 production evidence #6515](https://github.com/Drakosfire/DungeonMindBuddy/pull/6515) |
| C1 | Production startup recovered a pre-release document revision. Signed-in content and tag-only saves each scheduled one durable job, and only the latest revision was eligible. A focused PostgreSQL test proved an older completion waiting on the source lock cannot apply after a newer save commits. [C1 production evidence #6533](https://github.com/Drakosfire/DungeonMindBuddy/pull/6533) |
| C2 | Deployed. Saved document tags appear as Related context on the linked Graph object and open the source at its tag. [Related context #6544](https://github.com/Drakosfire/DungeonMindBuddy/pull/6544) · [Production deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48854395071) |
| C3 | Signed-in production Graph and fresh chat agreed on the surviving citation after a source edit. Source-only objects disappeared, while the independently supported object and a manual NPC remained. [Cutover and acceptance #6564](https://github.com/Drakosfire/DungeonMindBuddy/pull/6564) |
| C4 | A signed-in Markdown import opened immediately, extracted automatically, and retained completed extraction status across reload. [Reader and acceptance #6573](https://github.com/Drakosfire/DungeonMindBuddy/pull/6573) · [Production deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48884424410) |
| C5 | Signed-in Graph reload showed a cited fact and relationship from imported Markdown. Editing that source withdrew its fact and relationship while preserving the other import's relationship. Eligible authored prose uses the same reader. When a passage already has an incompatible evidence role, the affected candidate is skipped and independent groups can publish. [Authored prose #6590](https://github.com/Drakosfire/DungeonMindBuddy/pull/6590) · [Production acceptance](https://github.com/Drakosfire/DungeonMindBuddy/pull/6594#issuecomment-7639101190) |
| C6 source settings | Live and verified. Signed-in Build denied a campaign outside the selected World and restored saved campaign and session settings after reload. Verified with App 0237. [Saved settings #6599](https://github.com/Drakosfire/DungeonMindBuddy/pull/6599) · [App deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48903647640) · [Native campaign check #6605](https://github.com/Drakosfire/DungeonMindBuddy/pull/6605) |
| C6 automatic publication | Deployed with App 0238. Saved recaps in two registered campaigns published without review. Signed-in checks verified session chronology, exact receipts, reuse, and campaign isolation. Focused checks cover retry. [Automatic publication #6608](https://github.com/Drakosfire/DungeonMindBuddy/pull/6608) · [App deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48908554182) · [Hosted chronology #6825](https://github.com/Drakosfire/DungeonMindBuddy/pull/6825) |
| C6 campaign setup | Verified. The owner created both fixture campaigns from Recap settings. An ordinary save reused the Harrow Gate campaign for session two, and source settings survived reload. [Campaign setup #6805](https://github.com/Drakosfire/DungeonMindBuddy/pull/6805) · [Production rollout](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49013480360) |
| C6 exact Ingest readback | Verified. Signed-in Ingest opened Harrow Gate session one from its exact retained run. Source prose, assertions and evidence were visible, and preparation controls were absent. Focused checks cover a foreign World mismatch. [Readback fix #6809](https://github.com/Drakosfire/DungeonMindBuddy/pull/6809) · [Production rollout](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49014930534) |
| C6 publication receipts | Verified. Signed-in owner readback showed grouped outcomes for the current runs in both campaigns. The first Harrow Gate and Copper Fen recaps completed; Harrow Gate session two published some candidates and held others. [Receipt diagnostics #6814](https://github.com/Drakosfire/DungeonMindBuddy/pull/6814) · [Production rollout](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49016912339) |
| C6 worker cleanup | Deployed. The focused regression reproduced blocked cleanup after a recorded provider response and verified that the worker can return that response and continue with the next pass. Nine focused checks passed. The Copper Fen chronology reader completed before activation, so the hosted Graph readback verifies chronology and does not attribute recovery to this fix. [Worker fix #6822](https://github.com/Drakosfire/DungeonMindBuddy/pull/6822) · [Production rollout](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49019496871/attempts/2) |
| C7 visual originals and depictions | Verified with App 0239. In the signed-in disposable World, a private generated portrait opened on its selected Graph object after reload. Replacement rendered a different image and kept one link. Removing the link left both originals available in the picker. Focused hosted tests cover private file import, byte-identical reuse, original readback, and foreign-owner denial. The live file chooser did not complete. [Depictions #6617](https://github.com/Drakosfire/DungeonMindBuddy/pull/6617) · [App deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48911189289) |
| C8 visual evidence | Verified with App 0240. A signed-in Graph link started reading a retained private portrait automatically. After reload, Graph rendered the same portrait and showed the visible nameplate text alongside separate observations about clothing and background. Focused checks cover oriented pixels, transparency, interrupted work, repeated use and original access after reader failure. [Automatic visual reader #6624](https://github.com/Drakosfire/DungeonMindBuddy/pull/6624) · [App deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48998135283) |
| C9 addressable regions | Verified. Signed-in Graph opened the **HARROW GATE** label on an authorized retained map and zoomed to its cited pixels. After the map was detached and Graph reloaded, the old citation stayed unavailable. Focused tests cover oriented raster coordinates and authenticated original retrieval. [Region viewer #6774](https://github.com/Drakosfire/DungeonMindBuddy/pull/6774) · [Production rollout](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48998952728) |
| C9 automatic place links | Verified with App 0241. A private map linked to Harrow Gate published its visible label without review. The Graph citation opened and zoomed to the original pixels. Removing the map withdrew the label after reload and preserved Rowan Testvale's separate relationship. Focused checks cover campaign namesakes, import reuse, owner visibility, and commit receipt recovery. [Map publication #6778](https://github.com/Drakosfire/DungeonMindBuddy/pull/6778) · [App deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49001168347/attempts/2) |
| C10 routine text controls | Verified. A signed-in Markdown import began automatic extraction in Build with the routine Extract button and approach selector absent. Gazetteer remained visible. [Production deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49002155399). [Text controls #6780](https://github.com/Drakosfire/DungeonMindBuddy/pull/6780) |
| C10 automatic text review | Verified. After a signed-in reload, the imported document reported Automatic extraction complete and exposed no routine review action. Focused checks cover exact automatic run URLs and historical manual recovery. [Production deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49002659413). [Automatic review entry #6784](https://github.com/Drakosfire/DungeonMindBuddy/pull/6784) |
| C10 duplicate publication preparation | Server guard verified. In signed-in Ingest, the exact automatic Markdown run retained its source and assertions. The old Prepare selected facts form still rendered, and submitting it returned `manual_prepare_requires_manual_run`. Focused checks cover the second preparation route and historical confirmation replay. [Preparation retirement #6787](https://github.com/Drakosfire/DungeonMindBuddy/pull/6787) · [Production rollout](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49003168645/attempts/2) |
| C10 obsolete Ingest form | Verified. Signed-in Ingest reopened the same exact automatic Markdown run with its source prose, assertions, and evidence visible. The native preparation form was absent. Focused tests cover saved confirmation and obsolete-plan recovery. [Ingest form #6791](https://github.com/Drakosfire/DungeonMindBuddy/pull/6791) · [Production rollout](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49005680191/attempts/2) |

Update this table as each slice closes. Record its merged PR, applicable
production evidence, remaining limitations, and the next open slice. Track
each C10 workflow retirement separately as it lands.

## Release acceptance

The disposable World retained Rowan Testvale and the directed relationship to
Harrow Gate after Graph reload. The first fresh-chat run cited the relationship
but received only an alias for its destination. After [the endpoint evidence
fix](https://github.com/Drakosfire/DungeonMindBuddy/pull/6794), the same question
in a new signed-in conversation named Harrow Gate. Both the relationship
support and the destination-name support opened from the reply.
[Production rollout](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49006586674)

All three C6 recaps automatically extracted and published event evidence in
Graph. Harrow Gate session one showed its cited gate-raising event as
unplaced. All three current revisions reported held publication. The
fixture reused the name of the pre-existing World-wide Rowan Testvale. Use
a fresh shared name for the positive campaign namesake check, and retain
this run as evidence of partial publication. Cross-session identity reuse,
campaign isolation were subsequently verified using Tamsin Reedvale. The
[hosted recap fixture](../Plans/PLAN-automatic-corpus.md#disposable-hosted-recap-fixture)
runs use the
`roadmap-harrow-gate` and `roadmap-copper-fen` campaigns.

The revised Copper Fen recap completed automatic publication. Signed-in Graph
showed Tamsin Reedvale as a campaign-scoped lighthouse keeper and displayed the
separately cited relationship to Copper Fen. Its retained run was
`1f292553-05c1-5273-9121-e2d5ab53f2b4` and its character object was
`ent:856a9cb89a095692facc7d206d43507c`. Harrow Gate's first extraction of the
revised recap was retired as `interrupted_reader` after a deployment. The
worker retired two interrupted runs and published source-backed claims from
the replacement run `aaaf1006-8543-5f1b-a93f-016f6cc55d06` without another
save. Graph showed the Harrow Gate courier as
`ent:f20fc2ce801e62ef0316ef58415c452e`, with a cited relationship to Lantern
County. The Copper Fen lighthouse keeper retained its separate object and
relationship. The first Harrow Gate revision completed. Session two used a
saved object link to the Harrow Gate courier. After Graph reload, the same
object showed the first session's red ledger and the second session's sealed
letter with separate sources in the Harrow Gate campaign. The second run
`5894914d-28ff-5b17-8901-ef89136aecd2` remains held for other candidates.
The fixture World's active semantic profile does not admit the recap
`precedes` predicate. The signed-in owner used the existing World capability
adoption workflow to enable the additive profile in the disposable World.
Copper Fen session two was then saved as revision 4 of
`a371c11e-e02c-43e9-b6c6-f159bd7c9826` with two played events, an explicit
ordering, and a future plan. The first extraction was interrupted during the
[production rollout](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49017974383).
Buddy started replacement run `12a703a7-91be-5cd4-a35a-7e4da07563cb`
from the same saved revision. The reader completed in 11m 47s. Its publication
receipt recorded one published edge and held other candidates. Signed-in Graph
Chronology showed the beacon lighting recorded before the Silverwake docking,
with the reverse display reading recorded after and both marked Source Session
2. Reload preserved the ordering. The docking evidence opened the exact
ordering sentence for `roadmap-copper-fen`. The future lighthouse inspection
did not appear among the played events in Chronology.

For this run, OpenRouter reported eight provider attempts, 2,076 uncached
input tokens, 9,728 cached input tokens, 148,805 output tokens, and
US$0.04398. The object pass accounted for 131,778 of the reported output
tokens across two attempts.

In a fresh signed-in test conversation, Buddy distinguished the Harrow Gate
courier from the Copper Fen lighthouse keeper. The initial submission left
an unconfirmed local copy and zero saved turns. Retrying the exact retained
request saved one turn in conversation `a3e7a493-a05a-488e-88f3-2f999093b017`.
After reload, its citations opened the first Harrow Gate recap, the second
session's sealed-letter Graph assertion, and the Copper Fen recap. Evidence
read directly from a source can describe ordering independently of whether
Graph published a chronology edge.

An anonymous request for the exact first Harrow Gate run returned
`401 authentication_required` with no source data. Three focused checks with
Buddy's pinned DungeonMind dependency verified that player projection excludes
claims supported only by a GM source, owner projection retains the claims,
withdrawal removes the source proof, and a source change between audience reads
invalidates the selection. Hosted verification covered signed-in owner readback
and anonymous denial. The player projection check used a local governed source.

### Same-World release readback

After a signed-in Graph reload in `[TEST] Graph Corpus Roadmap`:

- Harrow Gate (`ent:711dfb04256d13822d9d9d2167df7d4f`) and Rowan Testvale
  (`ent:d315a4bb724fde4e3cdfff9cac6b98a1`) still showed the directed
  `located_in` relationship created in chat.
- Related context on the Harrow Gate Tamsin opened the saved second-session
  excerpt at its typed node link. Graph showed separate first- and
  second-session claims on that same object.
- The untagged Bellweather import had no World references in Build. Its Graph
  object (`ent:267e7121441c7d19e981ceb68623dd17`) retained the cited blue-ledger
  courier fact. Harrow Gate session three linked the same ID and added the
  brass-compass delivery. Signed-in Graph opened the exact imported location
  sentence and the separate recap delivery sentence after reload. The
  revision 7 run `1944ba57-c06b-5ac8-9051-d036a43b455d` completed automatically
  with four published node candidates and one published relationship
  candidate. The older saved revision's retained extraction did not add the
  delivery to Graph before revision 7 published.
- Mira Testvale's saved private portrait rendered with the `MIRA TESTVALE`
  nameplate and separate observations for glasses, scarf, and background.
- Relinking the retained private map to Harrow Gate restored its label claim
  and exact region citation after reload. The citation opened the highlighted
  original region, and Zoom to region showed its crop. Rowan's separate
  relationship remained visible.

The fresh signed-in conversation `500d9c4e-533b-4216-bf26-54c399560eb7` was
opened from the artwork page. Buddy attributed the blue ledger and Bellweather
Court location to the import, and the brass compass delivery to session three.
After reload, both exact Graph excerpts opened from the saved reply. The
post-rollout recap reader took 2m 00s. OpenRouter reported seven attempts,
1,639 uncached input tokens, 8,576 cached input tokens, 14,288 output tokens,
and US$0.00439 for the run.

Earlier conversation cleanup removed the three recorded IDs with zero failures
or skips. Buddy also confirmed permanent deletion of the later Aster
(`500d9c4e-533b-4216-bf26-54c399560eb7`) and Tamsin
(`a3e7a493-a05a-488e-88f3-2f999093b017`) lookup conversations, with zero
failures or skips. Both IDs were absent from the authenticated disposable
World inventory after deletion.

## Product decision and ownership

The [accepted source contract](../Design/DESIGN-source-to-world-authoring-interaction-contract.md)
still governs current confirmation. Amend it in G3 for explicit manual saves,
G5 for explicit conversation commands and C2 for automatic source associations.
C5 extends it to eligible extracted claims. Each amendment ships with enforcement
and denial tests. Preserve internal preparation, authorization and recovery.
No blanket approval of old proposals, merges, destructive edits or promotion
to World canon. No silent backfill of existing Worlds.

Buddy owns intent, permission, presentation and orchestration. Reuse WorldKeeper
for atomic graph publication and DungeonMind for durable evidence. Escalate any
missing external contract through DungeonOverMind before depending on it.
Keep Plan and Play read checkpoints independent of this work.

## Release demonstration

Use one disposable World. Create Mirathorn manually. Ask Buddy to create Varyn
and connect them to Mirathorn. Tag Varyn in a saved page. Import untagged prose
adding an affiliation, then a second session mentioning it. Add a portrait and
mark Mirathorn on a map. Reload Graph and ask a fresh conversation for the
affiliation and its sources. Verify durable IDs, directed edges, audience and
exact citations. Remove one supporting passage and check the other survives.

Repeat with a namesake in a second campaign, a private source, a hypothetical
event and an interrupted commit. Expect no false merge, leakage, invented fact
or duplicate. Count durable edges separately from filtered canvas edges.
Use unseen fixtures alongside retained Elderwyld regression examples. Never
use evaluator answers as runtime inputs.

For every executable PR run focused owner tests, independent exact-head review,
required checks, deployment and signed-in workflow verification. Record failures
and recovery in the PR. Check UI changes on desktop and narrow layouts with
keyboard and supported themes. Use disposable test conversations and clean up
per repository policy. Measure latency, catalogue reads, model calls, token cost,
duplicate writes and unresolved claims by source type before optimizing.
