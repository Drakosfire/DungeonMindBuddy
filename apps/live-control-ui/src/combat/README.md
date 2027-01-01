# Combat contributor guide

Start at the [H5 resume record](../../../../Docs/Roadmaps/ROADMAP-combat.md#h5-resume)
for live statblock casting. The [Combat roadmap](../../../../Docs/Roadmaps/ROADMAP-combat.md)
owns delivery across standalone Combat, Adventure preparation and Play.
[Encounter links](../../../../Docs/Guides/GUIDE-combat-encounter-links.md) explain
how those surfaces reopen their respective saved state.

## Live cast path

1. [AttackCast](AttackCast.tsx) shows the next decision for an accepted
   occurrence and submits the GM's answers.
2. The [Combat API](../../../live_control_server/routes/combat_encounters.py)
   routes cast and undo through [hosted access](../../../live_control_server/services/hosted_native_graph_access.py)
   and the [cast service](../../../live_control_server/services/combat_cast.py).
3. [Cast commit](../../../live_control_server/services/cast_commit.py) prepares
   the resulting changes and receipt. The [encounter state service](../../../../src/application_state/combat_encounters/service.py)
   owns the saved revision. [Cast recovery](../../../../Docs/Roadmaps/ROADMAP-combat.md#h5--cast-recovery)
   describes retry, undo and reader compatibility.

Use the [cast UI tests](AttackCast.test.tsx), [live attack tests](../../../../tests/test_live_attack.py)
and [hosted access tests](../../../../tests/test_hosted_native_graph_access.py)
for focused checks. Follow the [local Play runbook](../../../../Docs/Runbooks/RUNBOOK-local-play-dogfood.md)
for a disposable encounter. The [H4 attack replay](https://github.com/Drakosfire/RulesIngestion/blob/main/evals/semantic_lifting/srd_effects/attacks/README.md)
owns the offline rules proof.

### Simultaneous saves

The generated saveCatalog mirrors the pinned server saves.json. A Wizard
cantrip with a matching accepted grant and verified DC uses the same Cast
dialog. Choose all area members on the tracker once, enter each save bonus
(including explicit zero), then one damage roll and the requested saves.
RulesEngine evaluates one batch. Only the completed proposal enters the
existing revision-checked cast and undo transaction. The receipt holds four
recipients. Track larger groups, external advantage/disadvantage, unreviewed
conditions and unsupported consequences manually. Unqualified grants remain
inspection only. Keep geometry with the GM.

### Paid saves

The reviewed Rust factory quotes the damage dice, eligible slots and
proposed payment from a bound grant. Combat confirms range and components
with the GM and uses the same locked pool sequences as paid attacks.
An accepted class source and printed capacities are required. Blank higher
slot headers contribute no capacity. Balances stay unknown until set.
A single recipient uses the same save flow as a group but rejects a second
target. Verify with tests/test_paid_attack.py and AttackCast.test.tsx.

### Area consequences

A factory quote binds the shape and the separate object consequence to
the same damage program as the catalog. Show the GM's object instruction
before the shared roll and beside the current saved cast, even if every
creature saved. Use the receipt artifact to recover the instruction after
reload. Undo only changes tracked participants and resources. The GM
determines membership, tracks objects and reverses external changes.

For save catalog refreshes compare the shape fields with the worker quote
before targeting. Lines require length (extent) and width, in feet. The
GM picks direction and affected rows. Never infer an object consequence.
When program IDs rotate, append displaced object notices from the previous
catalog to priorAreaReceipts.json for display only. Keep that history out
of grant matching, worker admission and current cast requests.

For recovery casts, ask the GM for one injured, living recipient, confirmation
of range, action availability, components and no extra healing modifiers,
then the faces. Never submit a total or edit a shared pool outside the
existing transaction. Use the receipt before-image to display the actual HP
regained after capping. Leave zero HP, uncertain HP, competing conditions,
affected actors and multiple recipients manual. Healing does not cause a hit.

A timed hit prohibition names an operation and a turn boundary. Only
the recipient shows the restriction. Apply it on a hit even if defense
absorbs all damage. Do not treat it as a general condition or a roll
modifier. HP prevention excludes pure healing and leaves independent
condition removal and temporary HP available. Opportunity Attacks are
adjudicated by the GM. Never suppress other reactions. Activate a compatible
reader before writing new effect terms and retain that reader for rollback.

## H5 · Class permission boundary

CombatPlayerSheet requests offers from the existing GM-only cast endpoint
with the encounter revision, actor and accepted reading version. The
server loads the pin and binds each occurrence. The browser no longer
decides eligibility by matching the generated catalogs itself. Cast
repeats binding with the current encounter and resource locks.

RulesIngestion #204 exports permissions.json from the Gold class overlay
in DungeonOverMind #416. RulesEngine #48 admits its digest and verifies
both installed catalogs. The worker qualifies additional class sources.
Existing class and invocation profiles stay on their original binding
path. An offer means source qualification only. Payment, pending effects,
turn and target eligibility are still checked during play.

Run tests/test_cast_permissions.py with BUDDY_ATTACK_WORKER pointing at
the pinned attacks binary. The transaction harness uses synthetic pinned
readings, a real worker and isolated storage. The four Sorcerer examples
exercise two cantrips and slots at levels 1 and 3, with repeat requests
and Undo. This does not establish production sheet acceptance.

### SRD creatures in standard Combat

In a saved D&D 5e encounter, use **Add combatant** and search for the
creature. Choose the SRD entry to use the printed AC, HP and supported
attacks. Each copy has its own identity and action. The custom entry
still adds a plain row, even if the name matches exactly.

Open the document on the creature's row. On its turn choose the attack,
then a target. Supply range band and defenses when relevant. Enter the
tabletop die faces. The engine can offer printed average damage for
an ordinary hit. A hit with several damage types lists them together.
Open the roll options to change defenses independently. Enter one roll
or choose the offered average for each requested amount. Fixed damage
is automatic. Only the final settlement spends an action. Use **Undo attack**
before the next change to restore both HP and payment.

The encounter caches one roster across turn changes. Selection uses the
exact release and definition. Older roster entries retain only the
actions verified for that release. A turn change refreshes the allowance
quote. The actor, encounter and revision scope the open roll form.
Keep traits and complex actions at the table. See the
[server contract](../../../live_control_server/services/attack_bundle/owned_attacks.md).
