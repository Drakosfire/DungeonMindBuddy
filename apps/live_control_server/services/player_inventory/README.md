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
