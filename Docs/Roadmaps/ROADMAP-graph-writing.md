# Graph writing and automatic corpus ingestion

Proposed delivery sequence · 2026-12-06 · All slices pending

A GM can create a place, tell Buddy who lives there, then import notes and a map.
Graph and conversation should agree about the place, its residents and the
sources behind each claim. Saving or importing is the last routine user action.

## Delivery order

Use serial PRs from freshly fetched main. Merge each before branching for the
next. Each row links to the PR scopes, exclusions and tests. Start with G1.
Track the merged PR, deployed revision and acceptance evidence beside each ID.

| Order | Outcome | Exit condition |
| --- | --- | --- |
| [G1–G2](../Plans/PLAN-shared-graph-writing.md#shared-writes) | Shared writer | One commit creates a named object and connects it to an existing object. Replay returns the same IDs. |
| [G3–G4](../Plans/PLAN-shared-graph-writing.md#manual-authoring) | Manual authoring | From a place, connect an existing person or create one inline. Both survive reload. |
| [G5–G6](../Plans/PLAN-shared-graph-writing.md#conversation) | Conversational writes | A direct command persists once. Brainstorming never writes. |
| [C1–C3](../Plans/PLAN-automatic-corpus.md#saved-documents) | Automatic saved context | A saved tag is discoverable from the object without extraction. Editing removes stale support. |
| [C4–C6](../Plans/PLAN-automatic-corpus.md#text-and-recaps) | Automatic text ingestion | An untagged import and a recap enrich the same identity with separate citations. |
| [C7–C9](../Plans/PLAN-automatic-corpus.md#images-and-maps) | Visual sources | A depiction and a map region open from that object's evidence. |
| [C10](../Plans/PLAN-automatic-corpus.md#retirement) | Simplification | Retire redundant entry points individually after replacement and recovery proof. |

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
