# Build contributor guide

Build owns the source intake and review UI. Buddy stores source artifacts and
pending reviews. DungeonMind owns published World knowledge and provenance,
with WorldKeeper coordinating governed changes. The
[source-to-World authoring contract](../../../../Docs/Design/DESIGN-source-to-world-authoring-interaction-contract.md)
defines those boundaries.

Start at [BuildSurfacePage](BuildSurfacePage.tsx). Follow the
[recap intake route](../../../live_control_server/routes/recap_ingest.py) for
recap processing and the [source statements route](../../../live_control_server/routes/source_statements.py)
for evidence review. The
[source-ingestion contributor map](../../../../Docs/Guides/GUIDE-source-ingestion-and-evidence.md)
traces storage and governed publication from there.

## Focused checks

Run Vitest from `apps/live-control-ui` with the [frontend dependencies](../../README.md#commands).
Use the [owned PostgreSQL fixture](../../../../Docs/Guides/GUIDE-development-verification.md#focused-postgresql-checks)
for the backend case.

| Behavior | Prerequisite | File and selector |
| --- | --- | --- |
| Recover the original recap launch request | Vitest | [Launch test](BuildRecapLaunch.test.tsx), `-t 'recovers a lost response using the original request'` |
| Preserve the prepared publication across reopen | Vitest | [Publication test](BuildRecapPublication.test.tsx), `-t 'keeps the same prepared proposal'` |
| Check local GM admission before source access | Owned PostgreSQL fixture | [Intake route test](../../../../tests/test_live_recap_ingest_api.py), `test_missing_local_gm_stops_before_source_owner` |
