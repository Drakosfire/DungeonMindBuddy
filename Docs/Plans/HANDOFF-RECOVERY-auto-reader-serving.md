# Port bounded automatic retry accounting to serving

## Current live-parent re-anchor

ACTIVE serial serving reader on `codex/recovery-auto-32-accounting`, based on
`codex/recovery-auto-serving-32-base` at deployed `32a16598e172fa64eac0409939bc3054c940511d`
(image `sha256:ff93c3d613a5cef808653260b722dd6c8b6813048d4afacac575e507067704bf`,
App schema 0221). This re-ports reviewed #5435 while preserving the current
serving image. Admission and editor continuation follow serially on the actual
merged predecessor. Do not activate the producer in this reader slice. Repeat
focused owner checks and exact-head independent review; the subsequent App
reader-fence and signed-in acceptance remain separate delivery gates.

## Historical 849-based serving assignment

Previously ACTIVE serial serving reader on `codex/recovery-serving-849-accounting`, based on `codex/recovery-serving-849-base` at the verified live source `849bac84263c1d45f1e1f2c389477359919c171d` (image `sha256:feecd51ead79cd850fd805a831583c91065b4f54e06f1411f5f460d6db11a3d9`, App schema 0221). The shared serving branch has separate active retrieval work, outside this lane. This slice carries the previously reviewed #5330 accounting reader and 0222 migration; the 0223 grant/admission and merged #5311 editor port follow serially on the actual merged predecessor. Do not activate an automatic producer at this reader stage.

Run focused real-PostgreSQL accounting, concurrent edge, scope, erasure and downgrade tests on one owned synthetic App database; compare the exact live-parent diff with the prior reviewed serving reader, independently review the exact head, and pass applicable checks. The later reader-fence release must separately qualify drain, backup, migration, compatible forward recovery and signed-in production behavior. These checks are not authority to deploy this migration alone or to use an old schema-incompatible image for rollback.

**Historical assignment:** Under the operator's recovery-through-production objective, `codex/recovery-auto-reader-serving` was rebased on manual serving retry #5293, merged and deployed at `77c5dc486900723224cd1eabefd4a272563c08fc` ([deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46670207094)). Repeat focused checks and independent review at the rebased head. Main #5274 merged at `423168a3f87c9fa87b2af1ed1410282d7f6bdd77`. Recheck actual live image and schema before delivery.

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
