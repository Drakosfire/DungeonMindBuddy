# Adventure authoring contributor guide

Adventure is the authoring surface at `/plan`. This directory owns the editor
and save UI for Plan documents. Buddy Content owns saved document identities
and revisions under the [workspace identity contract](../../../../Docs/Design/CONTRACT-workspace-document-identity-v1.md).

Start at [PlanSurfacePage](PlanSurfacePage.tsx). Follow
[live document transport](../api/liveApi.ts) to the
[workspace document routes](../../../live_control_server/routes/workspace_documents.py)
for identity and reopen. For saves, follow the
[prepare handler](../../../live_control_server/routes/live.py#L724)
and [commit handler](../../../live_control_server/routes/live.py#L752)
to the [writer service](../../../live_control_server/services/tiptap_markdown_write.py).
The [Content service](../../../../src/application_state/content/service.py)
commits the document revision and current pointer together.
The [source-to-World authoring contract](../../../../Docs/Design/DESIGN-source-to-world-authoring-interaction-contract.md)
owns governed publication.

## Focused checks

### Frontend-only save and reopen

The [Plan Cards test](WorldPlanCardProjection.integration.test.tsx) uses a mocked
API to exercise Save and reopening the exact committed Plan revision. Frontend
dependencies are sufficient. Run `npm ci` in `apps/live-control-ui` if they
need installation. Run the focused check from the repository root.

```sh
cd apps/live-control-ui
npm test -- src/planSurface/WorldPlanCardProjection.integration.test.tsx \
  -t 'ordinary Save and fresh reopen'
```

### Server-side World binding

The [writer test](../../../../tests/test_live_tiptap_markdown_write.py)
`test_world_plan_write_is_bound_to_exact_world_before_prepare_and_commit`
exercises the selected World boundary. It uses an
[owned PostgreSQL fixture](../../../../Docs/Guides/GUIDE-development-verification.md#focused-postgresql-checks).
