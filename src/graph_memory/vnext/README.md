# Buddy Graph domain contributor guide

This module declares Buddy's World domain and semantic profiles. It builds
projection requests that carry the selected World, revision, scope, and
audience. DungeonMind owns durable World identity, revisions, source evidence
and publication. WorldKeeper coordinates governed changes. See the
[World ownership map](../../../Docs/Design/ARCHITECTURE-campaign-supergraph.md#01-post-cutover-ownership-re-anchor)
and the [action grants contract](../../../Docs/Design/DESIGN-world-ownership-and-action-grants-core.md).

Start at [domain_runtime.py](domain_runtime.py) and the checked-in
[domain and profile descriptors](../../../Docs/Contracts/vnext/).
The [native inspection route](../../../apps/live_control_server/routes/native_graph_inspection.py)
calls the [inspection service](../../../apps/live_control_server/services/native_graph_inspection.py)
to resolve descriptors for reads. Follow the
[native Graph explorer route](../../../apps/live_control_server/routes/native_graph_explorer.py)
for scoped operations and the [World storage guide](../../../Docs/Guides/GUIDE-local-world-storage.md)
for persistence and recovery.

## Focused checks

Run Python-only checks from the repository root using the
[locked quick start](../../../README.md#python-only-checks). For storage
checks, use the [owned PostgreSQL fixture](../../../Docs/Guides/GUIDE-development-verification.md#focused-postgresql-checks).

| Behavior | Prerequisite | File and selector |
| --- | --- | --- |
| Preserve canonical domain and profile identity | Python-only | [Domain runtime test](../../../tests/test_v6_1_dungeonbuddy_vnext_domain_runtime.py), `test_runtime_descriptors_match_checked_in_canonical_identity` |
| Reject a stale revision before reserving an operation | Python-only | [Explorer test](../../../tests/test_native_graph_explorer.py), `test_stale_expected_revision_is_rejected_before_operation_reservation` |
| Keep the operation lock scoped to its World | Owned PostgreSQL fixture | [Explorer storage test](../../../tests/test_native_graph_explorer_storage.py), `test_session_advisory_lock_survives_checkpoint_and_is_world_scoped` |
