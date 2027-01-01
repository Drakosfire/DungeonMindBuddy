# Players inventory

The owner-only GET and POST endpoints under Players use the same World
authorization as sheet access. The current sheet, active binding and
admitted graph pin are checked on each request. GET with a campaign and
positive through-session reads history. Blank campaign selects World
evidence only. A single available campaign is selected if omitted.
Only exact item classifications with PC links produce Graph candidates.
Sheet lines and GM-only observations have distinct keys.

A GM observation records an entire stack at a session. Transfer or
consumption marks that stack gone. For partial consumption record the
remaining count and explain the change. A plan is evidence only. Neither
missing sheet lines nor later mentions imply an acquisition or loss.
The inventory reader is session-granular. Non-point intervals are shown
as unconfirmed on latest reads and excluded from historical reads.
A review binds the item and PC witnesses and the relevant evidence.
A changed witness retains the decision in history and disables its effects.
A new sheet occurrence cannot silently inherit a previous row's decision.

Migration 0303 stores only private observations, attached to the exact
source revision. World cleanup cascades from protected sheet deletion.
Writes serialize with sheet changes. A stale version or duplicate operation
requires refresh. The graph and App database do not share a transaction.
A concurrent graph publication invalidates changed evidence on the next
read. Use the App reader fence for rollout and forward recovery.

## What the controls established

The private replay used manually reviewed assertions and source pins. It
checked an acquisition, an offer two sessions later, an unrelated cultivation
report, a trapped creature and another bottle in the next campaign. The
sheet extraction named neither example. This is evidence about the sources
reviewed, not a claim that every assertion exists in the hosted World.

- A stack of unknown weight and count stays unknown. The weight on a card
  describes one specimen. An offer to exchange some proves no subtraction.
- A bottle can be held without its contents becoming a controlled creature.
  Similar names, lore and an unrelated summon grant no action.
- No cross-campaign continuity follows from a repeated label. Distinct
  occurrences remain separate even if a person believes they refer to the
  same item. A GM note can record that judgment. Graph identity resolution
  remains a separate World edit.
- The earlier session identifier is meaningful only inside its campaign.
  The session filter uses the latest admitted evidence about that time,
  not an archival copy of the entire graph at an earlier wall-clock date.

## Offline illumination handoff

The item port accepts a freshly authorized projection and host-observed
distances in feet. Use one scope per World, native binding, campaign and
actor. Never accept a client-supplied inventory or reuse a projection after
a relevant edit. A sheet line alone supplies no light. A graph or GM item
needs reviewed carrying, a positive radius, intensity, origin, exposure
and an in-range sample. Unknown, covered, transferred, consumed, stored
or stale items contribute nothing. Suppression, priority and darkvision
remain with the existing RulesEngine observer. No spell is cast by an item.

The original five-foot description lacks intensity and whether the light
is magical. The positive tests use explicit hypothetical GM answers. At
five feet a dim source contributes Dim Light, perceived as Bright Light
within darkvision. At six feet it contributes nothing. No luminosity
is inferred from artwork or narrative effects.

Reproduce from the [H4 equipment artifacts](https://github.com/Drakosfire/RulesIngestion/tree/6b23efb6431a15b42f60ec26d8aed9993bbc3c0f/evals/semantic_lifting/srd_effects/composition/equipment)
using the environment and build in that README. Use the exact admitted
transfer export, RulesEngine 347c01a and Buddy's allocation, subscription
and life policies. This earlier replay uses a spell scene. The live reader
below calls the independent observer. Neither path registers items.

    packages=$(mktemp -d)
    ln -s "$BU/apps" "$packages/apps"
    cd "$RI"
    PYTHONPATH="$RI:$packages:$BU/src" python "$BU/scripts/verify_inventory_light.py" \
      "$EQ/transfer17.gold" "$D/target/debug/composition-probe" \
      "$BU/apps/live_control_server/services/attack_bundle"

The isolated apps path avoids the repositories' conflicting evals
packages. The first attempt looked for brightness on the action. The
actual roles belong to the rule nodes reached through has_rule. The
control compiles Gold, verifies those links, then samples the external
source beyond the separate control lamp's reach. The test action identity
belongs only to that fixture.

## Future item producer contract (design only)

A producer may offer a definition revision. A World author decides
whether to associate it with a particular instance. The minimal proposal
has these fields.

| Field | Meaning |
| --- | --- |
| producer, definition_id, revision_id, sha256 | Immutable definition and integrity pin, separate from the World instance key |
| name, description, unit_weight | Display facts, with units explicit. No implied stack count |
| depiction | Optional existing media reference, digest, attribution and rights. Authorize the World association separately |
| provenance | Source artifact, revision and supporting passage or region for each claim, with visibility |
| properties | Optional typed value, unit, evidence and proposed Gold role for each property. Unreviewed or unsupported values stay descriptive |

A new definition revision requires fresh review. Supplying a card cannot
create possession, merge two items, publish hidden artwork, assign a
creature or execute code. Generation, card import and automatic rules
extraction are deferred.

### Reviewed player identities

A direct, campaign-scoped, timeless `dungeonbuddy.custom:same_as` assertion
from one PC to one recap character can contribute that character's history.
Require admitted evidence, the exact reviewed player identity in World
context metadata and unique compatible classifications. A matching name,
an ordinary custom edge or another identity hop never establishes custody.
The original holder stays on the observation and both citations remain
visible. An ambiguous link stops contributing. Re-evaluate GM corrections
when the supporting identity changes. Do not connect similar item names
or treat a container as a creature grant.

## Descriptive item properties

Keep possession distinct from carrying. A GM can record the radius and
descriptive effects of a card on an existing possession without asserting
that the item is in use. Keep unknown intensity, exposure, count and
origin unset or unknown. Possession can continue across an explicit
campaign boundary. Only carried sources qualify for Sight. The session
citation supports custody, while the GM observation supplies card facts.
Test both paths with the disposable encounter in test_combat_inventory.py.

## Saved Combat sight

The authorized saved encounter route accepts a read-only illumination
query. Match current World binding, PC, sheet operation and revision.
Prefer the saved campaign and session. An unbound encounter can select
an observed campaign and session for this check. An unscoped reading
has ambient light and live sense grants only. Reload the graph only
when an applicable review contains a light property. Bind the reply
to its sources and evidence, and check encounter revision, permissions,
sources and observations again on each sample.

A carried, exposed stack contributes one source. The GM supplies a
distance from each source to a point and the observer's separate
distance to that point. Null temporarily covers a source. A bright
radius can have an additional dim band. The second length starts at
the edge of the bright radius. No fuel use, spatial inference, automatic
roll change, innate senses from prose or consumption follows.

Run tests/test_combat_illumination.py with BUDDY_ATTACK_WORKER set to
the controls build of RulesEngine 5897d617. Rebuild and verify the
illumination.json pin with RulesIngestion scripts.verify_point_light.
The five-foot dim, nonmagical, exposed mushroom is a hypothetical GM
review. Possession and a card describing a glow leave those choices open.

### Verification and lessons

- [Engine extraction](https://github.com/Drakosfire/RulesEngine/pull/89) and
  [observer](https://github.com/Drakosfire/RulesEngine/pull/90) passed
  86 controls tests. The old eight-sample scene still passes. The new
  [Gold verification](https://github.com/Drakosfire/RulesIngestion/pull/341)
  passed 19 samples including two refusals. The same worker rejected a
  modified policy. No item ID is a dispatch key.
- [Server](https://github.com/Drakosfire/DungeonMindBuddy/pull/9752)
  passed 105 focused tests with the worker enabled. Run the illumination,
  player inventory, paid attack and roll cast suites. A missing worker
  leaves coverage gaps. Check that the release tests actually ran.
- [Tracker and Players](https://github.com/Drakosfire/DungeonMindBuddy/pull/9753)
  passed type checking and 108 tests across CombatLight, EffectPanel,
  CombatRosterModule and Inventory. The [serving port](https://github.com/Drakosfire/DungeonMindBuddy/pull/9754)
  repeated those UI checks and 18 inventory and illumination tests.
  Both test registrations are present. Three unrelated tests were
  unregistered on the serving baseline and remain so.
- Check source authority even when the graph head is unchanged. A
  withdrawal can leave the same graph revision in place. Include unlit
  carriers in duplicate checks. Only the saved encounter roster participates.
  A new review changes source identity so old cover choices cannot move
  silently to another review.
- The compact row marker reflects the last projection. Reopen Sight to
  refresh. Each sample rechecks authorization, graph evidence, sheet,
  review and encounter. No graph read runs on each HP edit. An active
  inventory review can still incur the admitted graph read cost.
- A session is required for carried lights. A saved campaign with no
  session still supports ambient sight. The GM supplies any magical
  darkness at the point. This check does not model walls, visual cover,
  every cause of blindness, lamp fuel or every actor's innate senses.

### Production receipt · 2026-12-28

The image published successfully. The initial activation and a staged
retry stopped when the old service failed readiness. The rollback ID
was correct. Long Graph reads and session 503s coincided with the
timeouts. Causality remains open. A graceful drain and restart of
that exact container restored readiness. [Activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52232204350)
passed with the original image, rollback and document pins. Both
public checks passed. Deployment gates remained enabled throughout.

Five synthetic worker samples covered ordinary dim, an overlapping
bright source, Darkvision at 150 and 151 feet, and no sources. Nine
adapter samples covered the five-foot fixture, lowered lantern, open
lantern boundaries and two sources together. All passed inside the
deployed image. In signed-in Combat, a reload after the update opened
the saved encounter. The observer had no applicable inventory light.
The five-foot ambient dim check displayed the expected sight penalty.
The saved revision was unchanged. This verifies the signed-in read and
the deployed mechanics separately. No campaign light ruling was written.

## Using items in Combat

1. In Players, open Inventory and select the exact sheet or World item.
   Use **Update item → Link a rule → Use as**. For a GM item use **+ Item**.
   Record the actual session, evidence, carried state and count. Mark active
   equipment and its ammunition **Ready in Combat**. A printed name can
   suggest a comparison. Only a reviewed binding grants an action.
2. For a Light Crossbow, review ability and proficiency. Link a separate
   stack to its Bolt ammunition. For a Potion of Healing, select its grade.
   For a custom weapon, an extra on-hit die uses the weapon damage type.
   Add light independently only when supported by evidence. An observed
   glow alone supplies neither attack permission nor a Sight ruling.
3. Open a saved, placed encounter on the reviewed sheet revision. On the
   owner's turn, expand the item. **Attack**, **Throw** and **Administer**
   target a tracker row. **Drink** targets the owner. Administer requires
   distance. Choosing a weapon assumes a usable grip and ordinary range.
   For an omitted distance the adapter uses the Gold reach or normal range
   boundary for the worker only. It records no World position. Explicit
   hands and distances still constrain execution. Use **Attack options**
   for range, modifiers or a larger uncounted thrown stack. Throwing an
   uncounted sheet occurrence starts that row at one unless overridden.
   Melee never initializes that count. Enter the die faces. A miss spends
   a bolt. A thrown dagger spends one dagger. Drinking spends one dose.
   Confirm zero HP is the only cause of unconsciousness before waking
   a living target. A weapon user can keep the plain concentration toggle on.
   A pending decision takes priority. Open Effects for the named check.
   If the target is concentrating or a linked effect has other mechanics,
   adjudicate the item at the table. Keep valid effects in place.
4. Reopen the encounter to check the saved HP and stock. **Undo item**
   reverses the latest unchanged result. A newer inventory entry blocks
   refund. Retry the original operation after a lost response. The server
   checks the operation receipt and recomputes eligibility from saved facts.

### What transferred

[H4 replay](https://github.com/Drakosfire/RulesIngestion/tree/main/evals/semantic_lifting/srd_effects/composition/items)
keeps control and transfer evidence together. The [single catalog](https://github.com/Drakosfire/RulesIngestion/blob/main/evals/semantic_lifting/srd_effects/catalog.csv)
records 82 gear decisions alongside the previous 339 spell and 38 weapon
decisions. Only Potion of Healing is complete among gear. Four sources
have partial emission coverage. The other 77 are held. Paying ammunition
during a weapon attack does not implement the entire ammunition rule.
Weapon variants and potion grades were already in the control graph.
The frozen graph changes added four emission definitions.

For a combined control, use the Light Crossbow setup in
`tests/test_item_actions.py` with Dexterity 18, proficiency +3 and a d4
rider. Give the same synthetic item an exposed, nonmagical, dim 5 ft
property. In darkness with ordinary sight, observe dim at 5 ft and dark
at 6 ft. Against AC 14, enter 16, then 4 and 2. A target at 12 HP ends
at 2 HP and the stack loses one bolt. Changing the display name does
not select a different program. Caelynn's mushrooms have a reported
radius and consumption description. Intensity, exposure, origin and
quantity remain unresolved. Do not give them a dose, attack or light
setting by analogy.

### Verification and boundaries

- Run `tests/test_item_actions.py` with BUDDY_ATTACK_WORKER set to the
  pinned RulesEngine attacks binary. Run `tests/test_combat_inventory.py`
  for time and custody. With the disposable App database, run
  `tests/application_state/test_player_inventory_postgres.py::test_item_transaction`.
  This last test isolates settlement with a controlled worker response.
  A failure after stock append rolled back both writes. Retry, reload
  and repeated undo preserved exactly one debit and one refund.
- Check Inventory and AttackCast in the UI suite (77 tests) plus type
  checking. The serving branch passed 33 focused server tests. Its CI
  inventory still lacks three unrelated test classifications inherited
  from the previous release.
- A new count is an observation. An item use is a debit against a specific
  observation. Keep both in the same inventory history. Apply an ordered
  debit even at session start. Exclude an unordered same-session custody
  change until placement establishes the sequence. A prior campaign
  requires explicit continuation. Never debit a later or disputed stack.
- [Turn allowances](../../../../Docs/Roadmaps/ROADMAP-combat.md#turn-allowances)
  now govern attacks, item recovery and supported casts together. Stock
  events are still authoritative for quantity and legacy round spending.
  Keep the two records atomic. Mastery, fuel and directional lighting
  still need GM input.

### Production check · 2026-12-28

[Release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52392896001)
activated `e131571d29ba` after [Players](https://github.com/Drakosfire/DungeonMindBuddy/pull/9897)
and [Combat](https://github.com/Drakosfire/DungeonMindBuddy/pull/9900).
Both public health checks returned 200. Replaying the exact synthetic
worker input in the production image matched all 18 local replies. These
were nine roll requests, six settlements, two sight observations and one
out-of-range refusal. The worker replay has no access to a saved encounter.

In signed-in Players, open the v2 sheet, then **↓ Inventory → Filters**
and select the acquisition campaign. The crossbow editor showed Dexterity,
proficiency, extra piercing damage and readiness. The potion offered four
grades. Cancel without saving. In Combat, the Session 32 placement
recovered five World items and 27 printed rows, including two separate
daggers and the crossbow. The same mushrooms showed 5 ft of light and
the tongue sensation. No action was granted from a printed name.
The encounter stayed at revision 290. Test writes, rollback and undo
were verified separately on disposable records.

### Missing ammunition at attack time

A printed attack establishes its ammunition requirement independently of
supply. When the sheet and known stock records have no corresponding stack,
the saved encounter can offer an explicit GM count. Use only the server's
offer, a positive count and a current stock pin. An existing, exhausted,
held or previously tracked stack must be reconciled in Players instead.
Session-start views withhold new observations.

Prompts and cancellation do not create items. On settlement record a GM
observation in this encounter, then debit it under the same transaction.
A miss also pays. Undo refunds the debit and retains the GM's count.
Another encounter with unclear order in the same session cannot spend that
stack. Refresh or correct it in Players with the appropriate campaign.

For a single inventory read, reuse the same projection facts for eligibility
and custody at the same cutoff. A prior campaign and a session-start boundary
still require separate evidence. After authorization, immutable PDF counts
can be reused for the exact World pair, PC, sheet revision, operation and
digest. The process retains only recognized names and numeric counts from
successful layout reads. Payment history, ownership and turn eligibility
are always checked again.

For a quiescent replacement, require_inventory_continuity compares complete
owner-admitted inventory rows at every point where session facts can change
and on the unbounded read. Include all sheet PC IDs and all campaign choices,
including observation-only campaigns. It rejects changed classification and
custody witnesses even if display names match. Independently verify stable
PC identity and sheet history before carrying private data across a binding.
It does not certify permissions or authorize an import.

### Private history transfer

Use transfer_verified_players only in trusted maintenance while writes and
user access are stopped. Capture player history and complete owner-admitted
inventory rows before switching. Independently verify unchanged ownership,
PC IDs, permissions and current graph pins. Supply all campaigns and both
sets of admitted rows. Keep the original available for rollback. The
transfer refuses changed inventory facts, stale source history or a
conflicting target. A graph ID change copies all six private tables into
an empty target scope. A version-only change copies observations only.
Rechecking the same target is safe. A changed witness requires a separate
review. Never rewrite observation bases to force a match.

Exercise tests/test_ingest_player_transfer.py on the isolated App fixture.
This internal operation is not called by the public binding API. It assumes
the same storage schema and stable native identities. It cannot create
missing PC classifications or ownership evidence from corpus mentions.

### Graph dependencies for a replacement

player_records takes a complete owner-admitted snapshot and reports assertion,
entity and evidence IDs for the active inventory roots and endpoint details.
The display query and maintenance comparison share the same predicates.
Keep competing holders and identity claims, even when they prevent a match.
The private transfer requires identical admitted assertion IDs and bodies
for these dependencies in addition to comparing projected inventory facts.
An unchanged display name cannot replace its original evidence.

This is a conservative dependency list, not a graph import. Verify the
underlying native entities, source availability and policies separately.
It excludes combat-specific placement inputs and does not infer any new
PC or custody claims. See tests/test_player_dependencies.py.

Character reading history pins the native World ID inside the source,
draft digest and accepted decision chain. Keep that ID stable for any
replacement with readings. The transfer refuses to copy such history
to a different native ID, even if the PC IDs match. The regression stages
and publishes a reading and reopens it after a same-ID binding change.

## Individual item references

The optional **Identify a single item** disclosure in a World item's
Players editor loads the [generated source release](https://github.com/Drakosfire/RulesIngestion/pull/557).
Both hosts show the selected title and page on the same item card. The
picker never runs in Combat or while preloading sheets. The existing
action binding remains independent. The reference cannot attest to an
active bond, current capacity, recipient qualification or benefits.

The existing private observation stores the source key, evidence and
sheet digest as a separate optional field in its JSON payload. Earlier
readers ignore the field. Existing rows need no migration. An explicit
choice identifies one individual with a count of one, dated consistent
custody and a reviewed held state. Removing the reference records a new
observation without it. A future transfer, split, correction, unordered
boundary or changed sheet can prevent reuse. Resolve the evidence and
review the item again in Players. Historical observations remain intact.

The instance token depends on the native World binding and graph
entity. The token alone never proves continuity. Recheck both parties'
observations before any future transfer of mechanical authority.
Verify the generated SHA against RulesIngestion's published summary.
Regenerate the file from its replay. Never maintain a list of labels
here.

### Comparing attunement prerequisites

Expanding a restricted reference on either sheet or selecting one
in the Players editor checks the exact saved revision against the source.
The owner-only GET at /inventory/recipient accepts a World binding,
PC, revision, operation, source and evidence. It receives no class
claims from the browser. It does not require a saved observation to
compare a tentative selection. It cannot read or change ownership,
attunement, resources or permissions.

Only a manual revision or an accepted and undisputed class field
matching the snapshot supplies printed membership. Verify the ranks
with the installed progression table. Never treat the class list as a
complete set of recipient facts. The worker can return multiple matches.
A missing match asks the GM to check the source. It cannot rule out
traits, another bond, species or other qualifying evidence. The card
does not start an attunement or apply a benefit.

Install the unchanged recipient_requirements.json from the
[recipient comparison](https://github.com/Drakosfire/RulesIngestion/tree/941ce59/evals/semantic_lifting/srd_effects/composition/foundations/rank_qualification_worker).
Check it against the recipient_requirements digest in item_references.json.
Use RulesEngine 9505d80. This release adds only the optional recipient
program. The following sections describe the later advisory checks. Exercise
tests/test_inventory_references.py with BUDDY_ATTACK_WORKER pointing
to the built controls binary.

### Observed attunement capacity

With RulesEngine 12b844c, install the verified instance_limits.json
from the [capacity replay](https://github.com/Drakosfire/RulesIngestion/pull/560).
The existing progression and recipient artifacts match byte for byte.
A capacity response is advisory.

A dated Players inventory or placed Combat view can include active_view.
The owner submits this token, the instance in question, an array of
active instance tokens and an explicit completeness flag. In Players
use POST inventory/capacity with the same query as the dated read.
In Combat repeat the placed inventory POST with item_check. Neither
request saves anything. The owner read must resolve the same actor,
saved revision, World binding, inventory history, and time. Clients
cannot submit source IDs, class facts, limits, overrides or interval IDs.
A stale selection requires a fresh read. An unplaced sheet or latest
undated view supplies no time for this comparison.

The active list is an observation independent of possession. An
incomplete list can establish a duplicate or another positive limit,
but it cannot prove free capacity. The worker checks earned exceptions
and conflicts. A free slot does not establish qualification or active
benefits. Compare only on demand. Never replay a declaration on refresh.

### Placement after a World binding change

A saved time can still name the same World while pinning an older
binding version. Retry alone cannot repair it. Review the position in
Event and fictional time. Confirm the campaign, event or session,
location and any earlier inventory cutoff before using Set time.
Changing placement saves a new encounter revision. Never silently
rewrite historical placements or infer identity from labels.

The hosted record reader selects every visible campaign, event and
location classification, including all names, competing classifications
and timeline links on those subjects. The same catalog rules apply to
the full and selected reads. A fresh authorized query is required on
submission. Never reuse the inventory display cache as write authority.
When record reads are unsupported the original listing still applies.
A failed projection or changed binding must stop the operation.

### Focused attunement checks

The optional check on the same two reads uses the pinned
[interval program](https://github.com/Drakosfire/RulesIngestion/pull/562)
and the existing instance limits. Use a single instance_lifecycle call.
Its embedded capacity follows the same validation as a slot check.
The server supplies the reviewed actor, focused copy, rule clock and
correlation digest. The digest does not order events or identify a
persisted rest. Inventory preload still runs neither check.

Submit begin for an inactive copy or observe or release for an active
one. A rest refers exclusively to that copy. Use observed start HP,
minutes, activity and interruptions. Report contact and identification
when beginning. A voluntary release requires a known block status.
Report only continuous separation, never an estimate from endpoints.
Missing facts remain unknown. Only a confirmed absence of replacement
can be declared. The UI cannot establish a second actor's identity.
Death and sustained separation can still end an observed bond.
No check writes history, spends a rest, grants benefits or changes
the attuned list. Use manual tracking for actual changes.

### Positive evidence on restricted items

[The earned comparison](https://github.com/Drakosfire/RulesIngestion/pull/563)
connects the feature spell and active item selectors to observations.
Use the existing rank and fixed list reader on demand for a relevant
selector. Cite one example of the earned feature and its spell.
Manual revisions can supply an explicit subclass. A PDF reading here
establishes printed class ranks only. Do not infer a subclass, trait
or spell origin from a name, spell list, payment route or slot.
No fixed grant leaves this evidence unresolved.

Only the dated slot check binds another active item. It uses reviewed
instances selected in the same observation and excludes the focused
copy. Custody alone cannot qualify. The card names the observed
support only while it remains selected. Neither check grants an item,
authorizes spending or establishes a durable bond.

### Reading dated attunement observations

Install this reader before a writer can add bond_event rows to
player_inventory_observation. Roll back a future writer only to an
image that understands those rows. No row of this kind is a change
to custody, quantity, description or equipment. It advances the same
inventory version and must never mask another character's custody
claim. The journal still belongs to one World binding, PC and campaign.

The event records a complete list reported by the GM before a check
and the worker's start or end result. The recorded list after the
check is evidence at the stated session. It is never authority for a
benefit or a future operation. Keep the original submission for audit.
Validate the actor and review pins independently of the original
view token. An undo refers to the latest decision at that same time.
A changed item or sheet, an unordered boundary or a broken chain
requires review. Never substitute a different copy by name.

Players uses the end of the selected session. Combat uses its own
placed boundary. A start excludes the session's later observations.
An unordered encounter in that session cannot use the new list.
Earlier campaigns may contribute custody evidence only. Keep the
attunement history local to the campaign. No additional worker call
is needed on sheet preload.

### Saving a dated check

Owner-only POST /inventory/attunement accepts the saved sheet and
World binding, campaign, session, graph revision, inventory version,
operation ID and exactly one complete observation or Undo target.
The comparison route remains read only. A successful check is never
a save command. The writer rebuilds the dated inventory from an
admitted read, checks the original view and asks the same worker.
It accepts only a verified start or end. The request cannot supply
an outcome or recipient facts. The previously active list is the
GM's report for this check, including any corrections to earlier
reports. Recording a list does not approve independent benefits.

Store the report, worker witnesses and instance pins together under
the existing Players lock. Check competing claims for all copies.
An exact retry returns its prior version, even after Undo. Changing
the body while reusing an operation fails. Graph publication and
the App transaction are separate. A later custody or evidence change
withholds the observation on reload. Undo appends a correction for
the latest decision in the same session and sheet revision. It does
not rewrite an earlier report, reverse a rest or refund resources.

### Comparing conditional bonuses

[The four supported grants](https://github.com/Drakosfire/RulesIngestion/pull/566)
extend the installed item port. The complete worker also pins items through
binding.json. Keep the manifest and RulesEngine revision together. Test
both cross-paired artifacts for rejection before deployment.

Only an explicit, complete selection that includes the current copy
can offer the bonus comparison. The existing capacity routes return
benefit_options when every selected source supplies a reviewed grant.
Send benefits.observed keyed by those current instance identifiers and
benefits.included keyed by property. For each property, include the exact
copies already reflected in the sheet, or an empty array for a known
unadjusted basis. Omit unknowns. The host supplies printed AC and requests
a delta for checks and saves. A printed bonus is never assumed to be zero.
The installed worker owns decisions and numeric composition.

The comparison has no writes. A rest decision cannot include these
observations. A missing property basis or unknown condition must stay
unresolved. A dated list can preselect copies but does not establish wear.
Recheck both the authorized inventory view and current sheet before use.

### Placed equipment observations

POST to the saved standard encounter's equipment endpoint with the actor,
revision, operation UUID and equipment set to apply. Send the same complete
observation used for comparison. A clear operation needs no observation.
Use undo with the previous operation UUID and the current revision before
any further change. Retrying an identical operation returns the saved record.
A different request cannot reuse that operation. Players and Run encounters
do not write here.

The server stores the observation and proof in the existing mechanical
history. No amount is accepted from the client or written into the row.
A read must reconstruct the source set through the authorized placed
inventory, check the current sheet, reject competing custody and match the
proof again. A spent bolt can change the stock token without changing the
observed equipment. A changed source, attunement record, position or printed
basis requires review. A previous turn cannot borrow a later observation.
Clear remains available to discard a stale set.

Armor reads now use this evidence for a relevant target. Choose between
the unadjusted AC and any alternative base, include each eligible source
once and pass that value to the existing spell armor rules. This preserves
an item's contribution even when the character uses a different base.
The tracker, weapon attacks, unarmed strikes, funded attacks and spell
attacks share the calculation. Recheck the same contributions at payment
when a quote was prepared outside the final transaction. An unrelated
actor's item history does not need a lookup to resolve a single attack.
