# ONBOARD: grant the Graph journal runtime access

Status: DELIVERED. Alan authorized fixing new-World Graph creation and deployment.
Production smoke of merged #5607 found that `dmb_app_runtime` has no privileges
on `application_state.native_graph_explorer_operations`; prepare and recovery
therefore return 503. The journal and ownership checks already exist.

This is parallel-independent of Plan PR #5609: this branch owns only the
Graph-journal grant, its production runbook entry, focused isolated PostgreSQL verification and this handoff;
the Plan branch owns its editor. Neither implementation depends on the other's
unmerged behavior. Production deployment/verification remains serialized.

Create an idempotent, explicitly scoped operator grant for the existing runtime
role and exact journal table. Permit the operations the journal uses; grant no
delete, role management, schema ownership, or other table access. Verify with
an isolated owned PostgreSQL database as the runtime role, including the real
journal's reserve, checkpoint, read, update and denial of deletion. Review the
exact change independently. For the existing host, verify the target and
recovery posture before applying the reviewed permission repair; use Actions
for production image cutovers. Verify the retained live operation afterward.

## Delivery evidence

Merged in [PR #5611](https://github.com/Drakosfire/DungeonMindBuddy/pull/5611). The reviewed grant was applied to production and its allowed and denied privileges verified. The previously pending trial node operation recovered and the created person survived reload.
