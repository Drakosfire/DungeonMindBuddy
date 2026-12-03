# ONBOARD: keep Build actions in its surface toolbar

Status: DELIVERED. Alan authorized navigation consistency across surfaces. This serial successor to merged #5618 starts at `origin/main` (`6ed2d8b018`), branch `codex/onboard-build-toolbar-placement`. The write set is Build surface context, its owning page and focused tests, and this handoff. Existing open #3664 concerns PDF navigation; retain its relevant control availability and review-state behavior.

The shared primary navigation should keep the same destinations and World controls across surfaces. Place Build's existing document picker, New page, and Import source with Build's contextual controls below it, like Plan's document controls, while retaining their existing actions, popovers, disabled states, draft protections and PDF behavior. Preserve the statblock toolbar's separate existing host. Verify the rendered app boundary for normal and empty Build, retained PDF, and document selection/create actions; use the existing focused draft-loss checks if affected. Check the exact cumulative diff and obtain independent exact-head review. Deployed acceptance must check keyboard access and narrow layout as well as the ordinary desktop experience.

Focused Node 22.23.0 page tests under the shared frontend lock: four passed, covering empty Build placement, create, retained PDF, and dirty-draft recovery on switching. This is mounted-component evidence; the real browser desktop/narrow and keyboard checks remain for acceptance.

## Delivery evidence

Merged in [#5620](https://github.com/Drakosfire/DungeonMindBuddy/pull/5620) and deployed in [Actions](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47004779171). The signed-in trial showed document controls below primary navigation. At 390 × 844 New page opened and canceled; desktop Enter/Escape closed it.
