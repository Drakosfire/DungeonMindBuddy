# Pin the Core reader for Event passage offers

ACTIVE for the authorized serial port to `main` at `96fc06636ccb55cf9ff8118750d533e40ea17a14`, using isolated branch `codex/reconcile-shared-retrieval-main`. The release implementation landed in [#5398](https://github.com/Drakosfire/DungeonMindBuddy/pull/5398). Write scope is `pyproject.toml`, `uv.lock`, and this handoff. Merge this pin before porting the App Event observation reader.

Adopt Core [#322](https://github.com/Drakosfire/DungeonMind/pull/322) at `1907e876cf25d0c24484f76150d8251ef4f7e7fa` so release and rollback candidates can contain a reader for both proof versions. Core package metadata has no changes from the serving pin. Buddy preserves existing retrieval routes and production proofs. Event offer construction and live proof publication follow separately.

Verify lock consistency and the exact Core package, focused Core v1 compatibility and v2 refusal tests, and a short ordinary Buddy source route with exact citation reopening. Independently review the cumulative change. The [consumer handoff](https://github.com/Drakosfire/DungeonMindBuddy/blob/1a2c6eabed/Docs/Plans/HANDOFF-RETRIEVAL-buddy-event-passage-consumer.md) governs the next serial PR. Serving publication still requires deployed rollback compatibility and exact revision receipts.
