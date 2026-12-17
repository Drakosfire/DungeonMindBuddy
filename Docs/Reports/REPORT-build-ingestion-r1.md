# Build ingestion R1 recovery checks

The [R0 Session 31 baseline](REPORT-build-ingestion-r0.md) remains historical evidence. Its client scenario now checks for a preserved recap request and a safe HTTP 502 message. The test reloads Build, looks up the same request, and refreshes the exact prepared run. The launch endpoint receives one POST and one GET. A separate test recovers an interrupted run after a failed lookup.

A saved document, a completed extraction and a published fact have separate evidence. The panel labels the operation it can verify. When a saved request remains unresolved, check that request before considering an explicit retry. A check performs a read. A retry submits the original request ID. Setting the request aside retains it in this browser and leaves server execution unchanged.

## Verification

From the locked frontend environment in `apps/live-control-ui`, run the following checks serially.

```sh
flock /tmp/dungeonmind-frontend-verification-$(id -u).lock node_modules/.bin/vitest run src/api/buildRecapApi.test.ts src/api/liveApi.buildRecapAuth.test.ts src/buildSurface/BuildRecapLaunch.test.tsx src/buildSurface/useBuildExtraction.test.tsx src/buildSurface/BuildIngestToolbar.test.tsx
flock /tmp/dungeonmind-frontend-verification-$(id -u).lock npm run typecheck
```

The five suites passed 126 tests, including changed campaign and session selections and malformed handoff and digest fields. TypeScript passed. In isolated Chromium at 1280 and 390 pixels, the rendered toolbar with a synthetic saved request showed a read-only lookup while a delayed response was pending. A simulated HTML gateway failure showed an unknown recap outcome and HTTP 502. Each lookup issued one GET and zero POSTs. The component harness supplied the selected World and synthetic HTTP responses. It did not measure server dispatches or test a hosted campaign. Use the R0 backend checks for execution and publication evidence.

Rollback can revert this frontend change independently. No recovery key, stored request format, server schema or dispatch policy changed.
