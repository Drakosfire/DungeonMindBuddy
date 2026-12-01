# Pin the Core reader for Event passage offers

ACTIVE under the production shared retrieval goal. Serial successor to #5396 at `ad9361e105b88e99bdfa74753b93a4868aff9649` on `codex/shared-retrieval-dogfood-release`. Branch `codex/event-passage-core-reader` uses this isolated checkout. Write scope is `pyproject.toml`, `uv.lock`, and this handoff.

Adopt Core [#322](https://github.com/Drakosfire/DungeonMind/pull/322) at `1907e876cf25d0c24484f76150d8251ef4f7e7fa` so release and rollback candidates can contain a reader for both proof versions. Core package metadata has no changes from the serving pin. Buddy preserves existing retrieval routes and production proofs. Event offer construction and live proof publication follow separately.

Verify lock consistency and the exact Core package, focused Core v1 compatibility and v2 refusal tests, and a short ordinary Buddy source route with exact citation reopening. Independently review the cumulative change. The [consumer handoff](https://github.com/Drakosfire/DungeonMindBuddy/blob/1a2c6eabed/Docs/Plans/HANDOFF-RETRIEVAL-buddy-event-passage-consumer.md) governs the next serial PR. Serving publication still requires deployed rollback compatibility and exact revision receipts.
