# Stage compatible shared Build history readers on serving

ACTIVE on `codex/shared-build-rollback-reader-serving` in the shared-build-serving-reader
checkout. Serial after the merged main producer [#5227](https://github.com/Drakosfire/DungeonMindBuddy/pull/5227).
Serving base `21ec4ff946267275ee3ff5452802c5a1b8429df9` on
`codex/conversation-image-8ab-base`. Use the
[action and retrieval decision](https://github.com/Drakosfire/DungeonMindBuddy/blob/4dc45cd1aaca4eac5d3459adf2aabdd2e34eab63/Docs/Design/DECISION-action-and-retrieval.md)
and preserve the signed-in and guest serving contracts.

Port reading only. This includes shared Build receipt and completion codecs,
retained context and exact source membership, History, Details prompt authorization,
source opening adapters, TypeScript presentation, and their existing focused fixtures.
Retain the serving producer, schema migration chain, provider configuration,
selected-source receipts, and old stored readings. The port draws on #5219 through
#5223 and the Details reader changes in #5227.

Verify old and new history and trace authorization, the exact retained source
pins, browser presentation, and refusal of changed World, citation, or prompt
bindings. Use local focused checks and independent exact-head review. A
reader-first release must succeed before deploying a producer that emits the
new receipt. Qualify the current production pins through the approved image
workflow. No benchmark provider calls, primary content writes, or migrations
are required for this reader release.

An interrupted shared Build request remains viewable on rollback. Recovery,
completion, and question-only Retry require the newer producer, so the old
serving image must refuse those mutations without dispatch.
