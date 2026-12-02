# ONBOARD: show the first Graph nodes

Status: ACTIVE. Alan authorized fixing the new-World Graph. Production smoke
of merged #5605/#5607 confirmed node creation and reload, then exposed that
the default view hides the lone saved node. Serial follow-up from current main,
branch `codex/show-new-world-nodes` in this checkout.

Show unconnected objects by default in small managed Graphs so newly created
objects remain visible after reload. Keep the existing explicit visibility
control and the bounded connected-first default for larger Graphs. Write lease:
native Graph presentation, its focused component tests and this handoff.
Verify single-node reload, user toggle and large-Graph default with focused UI
tests; review exact head before merge and deploy through Actions.
