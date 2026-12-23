# Play contributor guide

Play owns the UI for starting, running and reopening a session. The
[Run architecture](../../../../Docs/Design/ARCHITECTURE-playable-material-and-runtime.md)
defines how a saved Run pins its Runbook and receives runtime edits. Buddy App
owns that Run and its session state. The [Combat guide](../combat/README.md)
covers saved encounters and their own revisions.

Start at [PlaySurfacePage](PlaySurfacePage.tsx) and [StartRunPanel](StartRunPanel.tsx).
Follow the [World Run API](../../../live_control_server/routes/play_runs.py)
to the [Play domain service](../../../../src/application_state/play/service.py)
and its saved record. The
[encounter links guide](../../../../Docs/Guides/GUIDE-combat-encounter-links.md)
covers opening the bound encounter from Play.

## Focused checks

Run Vitest from `apps/live-control-ui` with the [frontend dependencies](../../README.md#commands).
Use the [owned PostgreSQL fixture](../../../../Docs/Guides/GUIDE-development-verification.md#focused-postgresql-checks)
for the backend case.

| Behavior | Prerequisite | File and selector |
| --- | --- | --- |
| Start only from the selected saved Adventure Plan | Vitest | [Start Run test](StartRunPanel.test.tsx), `-t 'starts only from the exact saved World Plan'` |
| Reopen the exact saved Run pin | Owned PostgreSQL fixture | [World Run API test](../../../../tests/test_world_play_runs_v2.py), `test_world_plan_http_run_reopens_exact_pin_after_save_and_discard` |
