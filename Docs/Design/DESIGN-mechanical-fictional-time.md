# Mechanical ticks in fictional time

**Design and implementation notes · 20 December 2026** · [Combat delivery goal](../Roadmaps/ROADMAP-combat.md#mechanical-time-delivery-goal)

A GM should see exactly when the first check will happen before adding an effect. A routine Add takes one click after entering the name. Correcting the past takes one extra disclosure. Advancing a turn never waits for graph retrieval, AI or a rules service.

## Release scope

The GM selected a read-only World projection for this release. The later publication design below remains deferred. The immutable revision 2 descriptor continues to govern existing Worlds. Buddy checks the revision 3 projection descriptor independently. It never submits a revision 3 write against a revision 2 parent.

Combat stores the stream ID once and uses append order for position, the recorded boundary UUID for tick identity and the immutable instruction index for step identity. A decision key within that stream uses the lifetime, instruction, tick index and actor. A historical stop immediately after an earlier decision is separate from the later recording tick. Timeline positions in the projection are one-based. Saved revisions retain existing permission checks. No separate graph publication queue runs.

The first editor supports required checks, acknowledgements and passive labels. Additional response modes, independent per-recipient termination, arbitrary mid-turn insertion and external rules execution remain design extensions. A GM can export history and explicitly restart recording near storage limits. That preserves current effects and required decisions and starts a new history window.

## Encounter parent

The parent is an occurrence in the selected World, distinct from the
encounter title, a location, the session in which a report was written,
the Play run and the mechanical stream. Derive a GM-only event from the saved encounter
with its own stable identity and optional position relative to an admitted
event. Project new
events under the same publication hold as mechanical intervals. Do not
publish speculative events as permanent lore. Revalidate the selected
timeline, event and location when reading dependent facts. Reopening,
renaming and correcting a turn must preserve identity.

Old Bath House is a location name shared across multiple preparations and
runs. The active standalone record has no placement evidence of its own.
Bathhouse events in a second campaign and a mushroom report in the first
share an actor. Neither the common actor nor the numbering proves succession.
Keep the GM choice of prior timeline and cutoff explicit. A session-level
report does not prove whether an item changed hands before a particular
turn. Do not promote a recap order edge into an absolute calendar.

## Where time lives

Keep the [three clocks](EXPLORATION-tick-ledger-and-temporal-adjudication.md) distinct. A mechanical tick marks a meaningful occurrence in fiction. A save revision orders edits. A scene or beat locates play. A single edit can record several past moments. Saving, sorting, opening a panel and changing narrative position emit zero mechanical ticks.

Buddy owns local fictional positions and GM decisions. WorldKeeper carries typed temporal scopes. The [current domain](../Contracts/vnext/dungeonbuddy_world_domain_contract_v2.json) registers fictional_anchor_v1. [Recap placement](../../apps/live_control_server/services/native_recap_preparation.py) accepts only session bounds, and [chronology](../../apps/live-control-ui/src/nativeGraphDemo/graphChronologyModel.ts) reads that shape. Preserve those readers, existing episode references and assertion identities.

Propose a sibling domain reference `dungeonbuddy.time:mechanical_anchor_v1` in the next Buddy domain revision. Extend the [runtime descriptor](../../src/graph_memory/vnext/domain_runtime.py) and pinned contract together. Check admission and existing World compatibility before publishing. Leave wall-clock validity fields empty. A session link is optional context, never a fabricated date.

| Scope payload | Meaning |
| --- | --- |
| stream_id, start, kind = point | One event at a position in a single runtime |
| stream_id, start, kind = interval, stop? | True from start up to but excluding stop. Omitted stop means open |
| parent? | Reference to a known campaign timeline placement, subject to access checks |

A position references a stable tick ID plus an optional ordered insertion after it. Use a stable insertion ID and persisted local order for multiple corrections in one gap. Publish enough ordering data to compare positions without fetching the live roster. Reject reversed bounds and unrelated streams. Never compare independent encounters by round number. Standalone encounters can acquire a parent later.

## Shared contracts, version 1

| Record | Required meaning |
| --- | --- |
| Tick | stream_id, tick_id, ordered position, kind, cause_id, optional subject_id and typed context. One stream per run of an encounter, including fresh runs of the same template |
| Effect instance | Stable instance ID, definition ID and version, effective interval, optional source, recipient IDs, optional parent effect, recording revision and provenance. Snapshot the chosen instructions and GM overrides |
| Subscription | Stable step ID, tick kind, subject selector, recipients, first occurrence policy, response mode, instruction and termination scope |
| Occurrence | Keyed by stream, effect instance, step, tick and recipient. Persist status and any decision, resulting changes and recording revision together |

The producer assigns identity once per logical event. Retrying a cause reuses its tick IDs by kind and ordinal. Distinct damage events stay distinct. Position order comes from the recorded sequence, never the clock, initiative rank or display name. A correction inserts a position without renumbering keys. Preserve both effective position and recording revision.

Combat supplies turn ID, actor ID and optional round ID. A repeated turn by the same actor gets a new turn ID. Other consumers can define their own context and namespaced kinds without inventing turns.

| Initial kind | Producer and matching rule |
| --- | --- |
| effect.applied | Once per activation. Only the new instance's application steps match |
| turn.start | Once upon entering a real turn |
| turn.end | Once when requesting departure, while the actor is still active |
| round.end | After departure decisions, before duration expiry and the next start. Explicit GM close for roundless play |

For turn ticks, match each affected actor to itself, source to all selected recipients, or every turn to all selected recipients. Round and application steps run once per recipient. Deduplicate recipients by ID. Keep damage-triggered concentration on its existing explicit event path with the same blocking queue. HP edits produce no check.

Response modes are passive display, optional action, advisory reminder and required decision. Only unresolved required decisions block. Preserve existing prompts requiring acknowledgement as required on import. Allow configured check, damage, healing or acknowledgement. Default success has no termination unless configured. Distinguish releasing one recipient from ending the entire linked effect. Preserve existing whole-effect success, concentration loss and dependent cleanup. Plain Grappled carries no inferred save.

### Example binding

Illustrative IDs are local to one stream. The instance binds the Hybrid as source and Caelynn as recipient. The tick below comes from the recorded history, even if the GM creates the subscription later.

```json
{
  "version": 1,
  "tick": {"stream_id":"bath-run","tick_id":"t71","position":71,"cause_id":"advance-35","kind":"turn.start","subject_id":"caelynn","context":{"round_id":"r7","turn_id":"c7"}},
  "instance": {"id":"g1","definition_id":"gm-grapple","version":1,"source":"hybrid","recipients":["caelynn"],"effective":{"stream_id":"bath-run","kind":"interval","start":{"tick_id":"t64","position":64,"after":"application-g1","order":1}},"recorded_revision":90,"provenance":"manual"},
  "subscription": {"step_id":"escape","kind":"turn.start","selector":"affected","recipients":"matching","first":"next_match","mode":"required","instruction":"save","on_success":"end_instance"},
  "occurrence": {"key":["bath-run","g1","escape","t71","caelynn"],"status":"pending","recorded_revision":90}
}
```

A required occurrence moves from pending to resolved, skipped or cancelled. Historical assumption is a separate terminal status. A second submission against a terminal key cannot mutate resources. Changing instructions preserves past receipts and starts a new step version with its own ID.

## Fast path and recovery

1. Index active steps by kind and subject. Evaluate only matching buckets in stable application, step and recipient order. Match only inside the effective interval. Default to the first matching tick at or after activation. “Also check now” adds one application occurrence without shifting recurrence or doubling an application step.
2. Prepare turn end, drain required work, then prepare round close if wrapping. Drain again, decrement configured round counters once, expire effects, enter the next turn and evaluate start. A round counter counts closes, including the current round. Preview that expiry. Never infer seconds per round.
3. Hold departure on any required work, including follow-up concentration. Dismissal preserves the count. Recheck eligibility after each decision. Cancel outstanding work invalidated by termination. Preserve the shipped explicit Next turn after resolution. Never repeat a completed phase. If a new end step is added during a hold, reconcile it against that open boundary once.
4. Commit phase, keys, pending work, resources and receipts in one encounter change using existing save and conflict handling. Reject stale decisions. Recover interrupted saves before retry. Back and replay reuse recorded positions. Undo restores the whole change. A new run clears prior execution markers. Disable unsupported definitions with an explanation, preserving readable evidence.

Keep the live path local. Persist compact boundary history separately from the bounded recent display list. Keep deduplication evidence across compaction. Respect existing size and prompt limits. Reject overflow before partial application. If historical positions are unavailable, show the known range and offer a GM-attested starting state. Never extrapolate missed checks from today's initiative order.

## Caelynn at the table

Example uses a GM-configured required start save with success ending Grappled. The Hybrid is the source. Caelynn is the recipient. The initiating row defaults the recipient. Source and parent effect are separate choices.

| Added halfway through Caelynn's R7 turn | Preview and result |
| --- | --- |
| Began now | Active now. First save at Caelynn's next turn start. Offer “Also check now” |
| End trigger instead | First save at this turn's end |
| Began on Hybrid's R6 turn | One missed R7 start. Resolve now, record an actual outcome or skip |
| Began on Hybrid's R4 turn, after Caelynn | Recorded starts R5, R6 and R7. Show “3 missed · Assume still active · Review 3” |

Hide history under **Began now**. Offer recent turns, then earlier positions. Preview counts without writes. Assume still active acknowledges R5 and R6 as historical assumptions, preserving R7 as due. Never fabricate failed rolls. Review walks occurrences in order, supports recorded outcomes and explicit skips, and stops at the first terminating result. If already expired, show the historical interval without reviving it. Require explicit adjudication for uncertain dependencies. Never replay previous actions or automatically charge historical damage. A cancelled preview changes nothing.

## Graph projection and future rules

After durable save, project an application event, a scoped relationship and any closing event through Buddy's governed graph write path. Use stable stream, instance and occurrence references for retry and supersession. A corrected interval supersedes the open assertion with traceable evidence. Preserve previous evidence and visibility. Resolve roster IDs through verified World bindings only. Unbound or unapproved material stays local. Projection failure is retryable and cannot stall play. Never publish every cursor move as campaign lore.

For Caelynn, link the Hybrid's application to the Grappled instance and recipient. A successful R7 escape closes the interval at that decision. A query immediately before escape returns active, one at escape returns inactive. The GM's later recording time remains discoverable.

Manual, World and future reviewed rules definitions use the same subscription schema. Capture book, edition, passage, definition version and overrides when available. Retrieval annotations alone cannot execute. Defer cross-stream conversion, autonomous rules promotion and other time consumers.

### Recorded event and mechanical history

The saved GM history projects a combat event from the managed World and
encounter IDs, even before its first tick. Its on_timeline anchor has
session precision. The optional occurs_at target is a place. A relative
event and its witness remain in the saved placement. A fight during
Session 32 can therefore share a location with a Session 31 visit without
being that visit. The parent belongs on the projected interval only.
Renaming, correcting placement or replacing the recording window leaves
the event identity intact. Never use recorded labels as current evidence.
Cross-campaign or rebound actors remain local. Replay keys, recorded
ticks and interval IDs do not incorporate this parent.

### Old Bath House verification and lessons

A place is reusable. The Session 31 visit does not date the fight.
“During Session 32” is a complete session-level placement, even without
a recap. Reopening at round 8 does not backdate the fight to the first
instant of Session 32. The GM separately confirmed continuity through
Session 17 of the first campaign. Never sort session numbers across
campaigns to infer this.

Replay with the disposable App database using
`tests/test_combat_placement.py`, `tests/test_combat_inventory.py`,
`tests/test_combat_illumination.py` and the session inheritance test in
`tests/application_state/test_run_scene_encounters_postgres.py`.
Run the UI tests for EncounterTime, RunSceneEncounter, Inventory, CombatLight
and combatApi. For a private rehearsal, decode a read-only copy of the
standalone encounter, apply the resolved placement to a second copy and
compare complete drafts. Project the same PC with and without continuation.
Use only the admitted owner view for live reads. Keep production records
and evidence out of test fixtures and logs.

Start excludes that session. End includes it. Within a session, an
unsequenced change stays uncertain even when the fight has an event
witness. A later claim on a previously classified item can prevent
carryover even when its classification exists only on the prior timeline.
The earlier evidence remains visible for review. Sight requires a current
pinned sheet and an eligible reviewed light. No time selector in the
sheet can override the saved event. No record migration runs on startup.
After writing placements, preserve the reader for the reserved encounter
field during any forward recovery.

### Production verification · December 28

The signed-in tracker lost the placement response after revision 289
had committed as 290. A read before any retry showed the selected
timeline, place and cutoff. The JSON draft with the reserved event field
excluded had the same checksum before and after. Reopening showed
round 8 and all 25 actors. Caelynn's two printed dagger entries remained
distinct. The mushrooms appeared once, possessed, citing Session 5.
Sight used Session 32 with no inventory light. No GM observation was added.

Treat a lost reply as an unknown outcome. Re-read the same saved encounter
once in its original scope. Accept only the immediate next revision with
the same draft, ruleset digest and exact requested position including
continuation. Never retry the placement write automatically.
