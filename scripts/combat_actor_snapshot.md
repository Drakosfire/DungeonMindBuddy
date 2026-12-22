# H4 · offline Combat facts

Call project with a trusted, JSON-shaped saved CombatEncounterRecord and
a separate review tied to its complete digest. No server route or write.
The record digest is a stale-input guard, not authorization. Use private
storage for projections. Fixtures in test_combat_actor_snapshot.py create
synthetic records using the existing schema.

The encounter owns pools, current roster and active effect membership
at the processed boundary. A holder is the concentrating source. The
owner_id on an effect links a parent effect. Display text, team, notes,
condition labels and defeated status never authorize mechanics.

Saved statblocks contribute typed interactions with a snapshot digest.
Players owns the sheet revision, represented by a pin digest. A reviewed
side input supplies qualified feature identities, overrides, active
effect identities and choices, and explicit coverage per actor for this
bounded question. Neither a missing pin nor an empty list establishes
absence. Reviewers must account for every relevant source before declaring
a category complete. Editing the encounter invalidates the review. Store
the review digest with results. The consumer must verify the expected
record, ruleset and review before using a projection.

Only settled current snapshots are supported. No clock reconstruction,
character eligibility, spatial tests, or automatic reading of free text.

## Interaction projection

Use combat_interactions.interaction_snapshot for current settled snapshots.
The separate context binds to both record and review. Supply reviewed
condition identities by row position and comparable potency only where
known. An explicit cast order can settle a true tie. Never use the order
of entering effects as the fictional cast order. A legacy effect without
an interval has no known start. Current active membership owns expiry.
No reconstruction of historical rosters, text interpretation or writes.

The offline combat_attacks adapter binds AC and separately reviewed
grant facts to an interaction digest. Numeric AC only. Sheet totals
are consistency checks, never proof of a specific feature. The host
authenticates all reviews, remaining balances and turn counters.
