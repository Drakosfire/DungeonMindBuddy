# ONBOARD: explain an unavailable Graph canvas

Status: DELIVERED under Alan's navigation-readiness goal. This serial slice follows merged #5634, based on `origin/main` `687a871c078`, branch `codex/onboard-graph-focus-feedback`. Write set: the shared Graph focus control, its styles and focused tests, this handoff, and the navigation audit. It does not change Graph loading, authority, routing, data, or World selection.

Focus graph is visible while its canvas is loading or unavailable; an early click currently does nothing. Explain that the canvas could not be focused and point to the Graph page's loading or error state. Keep the message visible and available to assistive technology, reset it when the selected World changes, and clear it on a successful focus. Preserve existing focus behavior when the canvas is present. Verify absent and available canvas, World changes, no-World behavior, responsive layout and keyboard access; independently review exact head and check the deployed behavior where practical.

Five focused Node 22.23.0 checks passed under the frontend lock for unavailable and available canvas, World changes and unverified World states. The unavailable-to-ready check was repeated after correcting the test harness to preserve the mounted component. An isolated 320px browser fixture showed the full notice within the viewport; it did not exercise the real app or screen-reader speech. Deployed verification is pending.

## Delivery evidence

Merged in [#5636](https://github.com/Drakosfire/DungeonMindBuddy/pull/5636) and deployed in [Actions](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47013520764). The live trial World focused its loaded canvas without showing the notice. The absent-canvas and recovery paths were checked in focused tests; the notice layout was checked in a local fixture. A production failure was not induced.
