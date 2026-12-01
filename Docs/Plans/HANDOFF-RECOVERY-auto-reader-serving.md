# Port bounded automatic retry accounting to serving

**ACTIVE stacked serving reader.** Under the operator's recovery-through-production objective, `codex/recovery-auto-reader-serving` is rebased on manual serving retry #5293 at `55447956ec20d751a0b88c8a76a842188f42b3d0`, whose parent #5321 merged at `c0f94606dcb630c77f6a37e27f2f237fa3d0d232`. Publish and verify that parent, then merge #5293, rebase this reader on its actual serving merge and repeat checks and review. Main #5274 merged at `423168a3f87c9fa87b2af1ed1410282d7f6bdd77`. Recheck actual live image and schema before delivery.

Outcome: port #5274's host-only accounting reader and database-enforced one
`automatic_v1` edge per retry root, with `manual` as the old-writer default.
The reader supplies no admission, provider dispatch, no-effect proof, or page
authority. No automatic producer is activated. A later producer requires its
own reviewed serving slice and a qualified compatible rollback floor or fence;
old readers cannot be assumed to enforce the automatic budget.

Exclusive expected writes: this handoff; the accounting reader in
`src/application_state/agent_conversation/retry.py`; one serving migration after
`20261130_0221`; and focused tests in `tests/application_state/test_turn_retry.py`.
This owner serializes with #5293 and main #5274. The previously inspected #5008
serving reader targets the older 0216 lineage; parked #5250 owns separate
retrieval paths. Re-anchor and resolve any later migration or runtime collision
before delivery.

Verify on an owned disposable PostgreSQL App database: migration upgrade and
empty downgrade/upgrade, default manual edges, descendant and foreign-scope
reads, malformed and inconsistent roots, concurrent automatic attempts, rollback,
erasure and refusal to downgrade after a consumed automatic marker. Inspect the
exact parent-to-head diff and obtain independent review. Local tests and this
reader do not establish old-image, mixed-version or production rollback safety.
