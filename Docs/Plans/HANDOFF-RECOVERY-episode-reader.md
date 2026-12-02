# Recovery episode reader

**ACTIVE stacked reader; PRIME owns design and implementation under the user's recovery goal.**
[App lineage bridge #5462](https://github.com/Drakosfire/DungeonMindBuddy/pull/5462)
merged as `9c0a2415bbff781f6a12d27b79d2d1ad41520061`. This slice is rebased
on current main and adds a successor migration without changing
parent-owned files. Re-anchor and repeat checks if main changes.

Base `43f1d99dfbf37f3bb1429fd8ed105ebafa1f5edc`; branch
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

Before fixing the schema, the design must address these independently reviewed
identity and compatibility cases:

- A Build retry root is only a first-consumer correlation input. Any operation
  discriminator is host-owned and immutable for the original intent, not a
  strategy name that creates another allowance. Bind the episode to the
  original submission and effect/target scope; explicitly distinguish equivalent
  capability recapture from changed question, references or target. New intents
  need their own owner linkage without erasing unresolved prior effects.
- Define authorized bootstrap for old roots rather than treating absence as a
  new full allowance. Account for existing automatic edges, grants (including
  expired), manual descendants and unknown outcomes, or leave old roots manual
  only. A reader returns no dispatch authorization.
- Scope and authorize before exposing existence or accounting. Require one
  episode and an absolute shared bound across principal changes and strategies;
  lock reservation and uniquely identify attempts without crash/denial refunds.
  Conversation and guest erasure must preserve the owning erasure guarantees.
- Do not delete expired grant identity while a surviving submission might fall
  through the existing grant lookup as a manual retry. Prove an atomic lineage
  erasure or a safe tombstone/retention rule before any grant cleanup.
- Test the old App schema-head behavior even when the new tables are empty;
  adding a migration can itself fence an older deployment. Unknown versions and
  rollback must fail closed. Cross-surface adoption requires an owner-issued
  episode linkage, not an assumed Build root or model-visible metadata.

Exclusive expected write set: this handoff; one additive App migration and its
scoped reader module; narrowly focused owning tests and CI test classification; and, only if necessary,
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

The current App authority fingerprint does not include recovery episodes or
attempts. Before any producer writes records, its delivery must add and verify
an owner-compatible backup/restore fingerprint for both tables, including old
archive and forward-recovery behavior. The reader's existing protected-domain
checks are not evidence that these new records survive a restore.
