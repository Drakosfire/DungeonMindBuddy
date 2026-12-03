# ONBOARD: keep navigation destinations visible at medium widths

Status: DELIVERED under Alan's navigation-readiness goal. Serial slice based on `origin/main` `ab0a5a7ba3`, branch `codex/onboard-medium-nav-wrap`; write set is compact navigation CSS and this handoff. No route, account, World selection, or persistence logic changes.

At the deployed browser's approximately 1036px width, the signed-in Graph header puts the destination links in a horizontally scrolling strip, hiding Combat Tracker while the World and account controls occupy the row. Let the primary row wrap as space requires and keep route links visible and in their existing keyboard order. Preserve collapse, focus, active state, selected World and menu access; check wide and medium desktop, 390px and 320px, long World names and signed-out navigation in a real browser. Inspect exact diff and obtain independent review before merge; verify actual deployment.

A browser fixture using the shared CSS and a long World name kept all seven destinations within the header at 1036px without horizontal scrolling; the 1440px header fit in one row, and 320px kept Create World and destinations visible. The fixture did not run the real app or exercise its controls. Five focused compact-navigation checks passed under the frontend lock on Node 22.23.0, covering order, collapse, World links, click and Escape. Deployed signed-in and signed-out acceptance remains pending.

## Delivery evidence

Merged in [#5627](https://github.com/Drakosfire/DungeonMindBuddy/pull/5627) and deployed in [Actions](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47008282264). In the signed-in trial World, all seven destinations were visible at 1036px without horizontal scrolling; at 320px all destinations and Create World were visible, and Tab after Combat Tracker focused Trash. Signed-out Home at 1036px and protected Plan at 320px showed the destination links. Sign-in succeeded on a second attempt. This was a browser check, not an assistive-technology study.
