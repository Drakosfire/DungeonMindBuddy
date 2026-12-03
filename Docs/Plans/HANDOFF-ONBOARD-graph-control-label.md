# ONBOARD: clarify the Graph control's accessible name

Status: DELIVERED under Alan's navigation-readiness goal. This serial slice starts from `origin/main` `f7e4268a09e`, branch `codex/onboard-graph-control-label`. Its write set is the shared Graph explorer's accessible labels, affected focused tests, this handoff, and the navigation audit. No Graph access, loading, selection, or document behavior changes.

With Sizzek selected, the header announced “Explore Sizzek World World graph” because it appended “World graph” to a World name already ending in World. Use natural, unambiguous “Explore graph for [name]” and “Graph for [name]” or “Sources for [name]” labels for the launcher and dialog. Preserve the existing non-compact launcher and focus return. Verify a name that ends in World, another that does not, graph and recap dialog names, unavailable-authority handling and focus; obtain independent exact-head review and check the deployed accessibility tree.

Seven focused Node 22.23.0 checks passed under the frontend lock: the Sizzek-style name, explorer opening, authority failure, focus return, World switch, recap dialog, and demand-only native Graph loading. Production accessibility-tree confirmation remains pending.

## Delivery evidence

Merged in [#5629](https://github.com/Drakosfire/DungeonMindBuddy/pull/5629) and deployed in [Actions](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47010071588). The live Sizzek Build header announced “Explore graph for Sizzek World”; its opened dialog was named “Graph for Sizzek World,” and Escape returned focus to the launcher. This is an accessibility-tree and keyboard check, not a screen-reader study.
