# Recovery episode reader

**BLOCKED for migration implementation; PRIME owns design under the user's recovery goal.**
The active [App lineage bridge #5462](https://github.com/Drakosfire/DungeonMindBuddy/pull/5462)
changes migration discovery, historical revision files and the shared graph
from this same base. Do not edit the migration graph until its owning lane is
settled or an explicit compatible split is agreed; re-anchor the eventual
reader on the resulting parent. Continue independent reader design.

Original base `327df0b711aa29e3aecb7b02ff7103eae65c3d8b`; branch
`codex/recovery-episode-reader`; checkout is the existing Buddy lane. This is a
serial, independently reviewable reader prerequisite. The pending serving
release may be qualified independently; do not activate the later budget
producer before the actual compatible reader/forward-recovery floor is deployed.
The cross-owner [proposal](https://github.com/Drakosfire/DungeonOverMind/pull/117)
is design context, not an adopted contract or a prerequisite merge.

Outcome: the App owner can read a scoped, versioned recovery episode and its
attempt accounting without granting a retry or changing existing user-visible
behavior. Existing historical turns remain readable and do not acquire an
invented budget. Unsupported or inconsistent records fail closed. The reader
must accommodate, rather than silently reset, a shared episode across authorized
identities and retries; a principal is authorization/attribution, not a fresh
allowance. Define the record and the actual first consumer's identity against
existing owners before finalizing storage. The first intended producer is the
Build automatic-grant route; this reader is not a general recovery loop.

Exclusive expected write set: this handoff; one additive App migration and its
scoped reader module; narrowly focused owning tests and, only if necessary,
the existing App-state authority-domain listing needed for erasure or backup
verification. No route, UI, producer, model prompt, retrieval implementation,
production database, deployment, or shared service changes in this slice.
Before adding shared files or changing another owner's contract, checkpoint and
amend the assignment. Inspect actual active PR changed-file leases and current
migration head before selecting the migration revision.

Qualify at real PostgreSQL: empty/legacy behavior; correct and foreign scope;
unknown or inconsistent version and lineage; duplicate and concurrent reads;
conversation/guest deletion and erasure; migration upgrade, old readers and
writers, and guarded downgrade when records exist. The record cannot imply that
an effect was unsent or authorize dispatch. Include tests demonstrating
historical data and exact requests survive. Inspect cumulative base-to-head
diff, independent-review exact head and required hosted checks before merge.
No numeric production budget, producer, rollout, or signed-in recovery claim is
authorized by this reader alone. Successor slices own durable reservation,
authorization and effect rechecks, user-visible exhaustion, measured limits,
and obsolete path removal; preserve the full user goal across them.
