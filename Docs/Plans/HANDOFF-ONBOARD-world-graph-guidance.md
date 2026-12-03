# ONBOARD: correct new-World Graph guidance

Status: ACTIVE. Alan authorized navigation-readiness improvements. This serial slice follows the delivered Graph and navigation changes, based on `origin/main` at `55c28a01f5`, branch `codex/onboard-world-graph-guidance`. Its write set is the World chooser copy, its focused test, and this handoff. It does not change World creation, authorization, selection, or Graph initialization.

The production World chooser still says a new World cannot set up a Graph, contradicting the deployed new-World Graph flow verified in the trial. Replace this with a concise, accurate next step: add content in Build and explore the Graph. Preserve the separate unavailable-account message and failure states. Verify the rendered chooser copy and relevant unavailable/error cases, obtain independent exact-head review, and confirm the updated guidance after deployment.

Focused chooser checks under the frontend lock, Node 22.23.0: 3 passed for the updated copy, unavailable hosted creation, and list failure/retry. Production confirmation remains pending.
