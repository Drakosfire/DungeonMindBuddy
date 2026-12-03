# ONBOARD: consistent toolbar typography

Status: LIVE; production alternate-theme acceptance remains unverified. Alan authorized improving shared navigation and observed differing fonts between surfaces. This is the first serial slice, based on `origin/main` at `eb659f5273`, branch `codex/onboard-toolbar-typography`. The write set is shared navigation and surface toolbar CSS and this handoff. The next independent slice will address Build actions in the primary navigation; this slice does not move controls or alter behavior.

The shared navigation and surface toolbar should use the active theme's body typeface. The externally hosted Graph controls must inherit the same toolbar text size: on the deployed Graph, Fit graph renders at 16px while adjacent controls render at 12.48px because the Graph control rule resets its font from its parent. Preserve theme choices, surface actions, focus, responsive behavior, and editor/navigation guards. Verify computed styles and usability at desktop and narrow widths on Graph and authoring surfaces, including an alternate theme if available; inspect the cumulative diff and request independent exact-head review before merge.

A local Chromium fixture loading the changed styles showed Find, Fit graph, and Graph at 12.48px with the same font; at 390px all three remained within the viewport. A Wayfinder fixture computed IBM Plex Sans for both navigation and controls. The fixture does not exercise real surface layout, loading, keyboard behavior, font-file loading, or deployment; those remain for browser acceptance.

## Delivery evidence

Merged in [#5618](https://github.com/Drakosfire/DungeonMindBuddy/pull/5618) and deployed in [Actions](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47004094867). The live Graph controls Find, Fit graph and Graph each computed to 12.48px after reloading, and each fit within the 390px viewport.

A later local Wayfinder fixture loaded the bundled IBM Plex Sans font and rendered the shared navigation and context action with that font. All seven links fit within a 320px viewport; Tab after Combat Tracker reached Trash with a visible outline. This static fixture did not exercise the deployed app or assistive technology.
