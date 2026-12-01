# Port bounded automatic retry accounting to serving

ACTIVE under the operator's recovery-through-production objective. Branch
`codex/recovery-auto-reader-serving` is stacked on manual retry serving
[#5293](https://github.com/Drakosfire/DungeonMindBuddy/pull/5293) at
`dab97971c8fe90d8455299fdc80c62d2a832deec`, itself stacked on source-offer
[#5321](https://github.com/Drakosfire/DungeonMindBuddy/pull/5321) at
`e36935aea8a362c38c71186ce4f91048f0d967c7`. Merge #5321, rebase and merge
#5293, then rebase this reader on the actual serving parent and repeat review
and checks. Reconcile the merged main reader #5274 and manual parent #5282
before delivery; actual live image and schema must be rechecked.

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
