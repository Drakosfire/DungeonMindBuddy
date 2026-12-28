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
