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
