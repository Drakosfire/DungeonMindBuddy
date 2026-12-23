# Adventure authoring contributor guide

Adventure is the authoring surface at `/plan`. This directory owns the editor
and save UI for Plan documents. Buddy Content owns saved document identities
and revisions under the [workspace identity contract](../../../../Docs/Design/CONTRACT-workspace-document-identity-v1.md).

Start at [PlanSurfacePage](PlanSurfacePage.tsx). Follow
[live document transport](../api/liveApi.ts) to the
[workspace document routes](../../../live_control_server/routes/workspace_documents.py)
for identity and reopen, and the [prepare and commit service](../../../live_control_server/services/tiptap_markdown_write.py)
for writes. The [Content service](../../../../src/application_state/content/service.py)
commits the document revision and current pointer together.
The [source-to-World authoring contract](../../../../Docs/Design/DESIGN-source-to-world-authoring-interaction-contract.md)
owns governed publication.

## Focused checks

Run Vitest from `apps/live-control-ui` with the [frontend dependencies](../../README.md#commands).
Use the [owned PostgreSQL fixture](../../../../Docs/Guides/GUIDE-development-verification.md#focused-postgresql-checks)
for the backend case.

| Behavior | Prerequisite | File and selector |
| --- | --- | --- |
| Save and reopen the exact committed Plan | Vitest | [Plan Cards integration test](WorldPlanCardProjection.integration.test.tsx), `-t 'ordinary Save and fresh reopen'` |
| Bind prepare and commit to the selected World | Owned PostgreSQL fixture | [Writer test](../../../../tests/test_live_tiptap_markdown_write.py), `test_world_plan_write_is_bound_to_exact_world_before_prepare_and_commit` |
