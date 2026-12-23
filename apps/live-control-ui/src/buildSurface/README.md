# Build contributor guide

Build owns the source intake and review UI. Buddy stores source artifacts and
pending reviews. DungeonMind owns published World knowledge and provenance,
with WorldKeeper coordinating governed changes. The
[accepted ownership boundary](../../../../Docs/Design/DESIGN-source-to-world-authoring-interaction-contract.md#accepted-ownership-boundary)
assigns those roles. The
[prepare, confirm, and result contract](../../../../Docs/Design/DESIGN-source-to-world-authoring-interaction-contract.md#prepare-confirm-and-result)
defines review and publication.

Start at [BuildSurfacePage](BuildSurfacePage.tsx). Follow the
[recap intake route](../../../live_control_server/routes/recap_ingest.py) for
recap processing and the [source statements route](../../../live_control_server/routes/source_statements.py)
for evidence review. The
[source-ingestion contributor map](../../../../Docs/Guides/GUIDE-source-ingestion-and-evidence.md)
traces storage and governed publication from there.

## Recap publication paths

[BuildRecapPublication](BuildRecapPublication.tsx) opens
[NativeRecapPublication](NativeRecapPublication.tsx) for a new review. The
[native API client](../api/nativeRecapPublicationApi.ts) calls the
[native prepare handler](../../../live_control_server/routes/extract_promote.py#L838)
and [native confirm handler](../../../live_control_server/routes/extract_promote.py#L850).

For a validated saved compatibility request, the same entry opens
`RetainedRecapPublication` on its original review. The
[compatibility API client](../api/extractPromoteApi.ts) calls the
[compatibility prepare handler](../../../live_control_server/routes/extract_promote.py#L479)
and [compatibility confirm handler](../../../live_control_server/routes/extract_promote.py#L764).

## Frontend-only mocked API tests

Install locked frontend dependencies with `npm --prefix apps/live-control-ui ci`
if needed. Run either command from the repository root.

**Native confirmation recovery** exercises readback after an uncertain confirm.

```sh
npm --prefix apps/live-control-ui test -- src/buildSurface/NativeRecapPublication.test.tsx \
  -t 'recovers unknown confirmation'
```

**Retained compatibility reopen** exercises keeping the same prepared proposal
through close, reopen, and remount.

```sh
npm --prefix apps/live-control-ui test -- src/buildSurface/BuildRecapPublication.test.tsx \
  -t 'keeps the same prepared proposal'
```

## Other focused checks

- The [launch test](BuildRecapLaunch.test.tsx) uses a mocked API to recover the
  original recap launch request. Select `-t 'recovers a lost response using the original request'`.
- The [intake route test](../../../../tests/test_live_recap_ingest_api.py)
  `test_missing_local_gm_stops_before_source_owner` checks local GM admission
  before source access with an
  [owned PostgreSQL fixture](../../../../Docs/Guides/GUIDE-development-verification.md#focused-postgresql-checks).
