# ONBOARD: Place World controls before secondary actions

Status: ACTIVE under the navigation-readiness goal. Serial follow-up to [#5674](https://github.com/Drakosfire/DungeonMindBuddy/pull/5674), based on `origin/main` at `3d15d214cd3` on `codex/onboard-world-controls-order`. Open World/navigation PRs were checked for overlap; no production data or service is leased.

The 320px live header wraps Trash onto a row by itself before Create World and the World switcher. Move the existing World selector before Trash in the DOM, keeping keyboard and visual order aligned and retaining the same controls and World context. Check the compact header with and without a selected World, long names, keyboard order, chooser behavior and desktop/narrow containment. Own `CompactAppNavigation.tsx`, its focused tests, this handoff and the navigation report. Obtain independent exact-head review and verify the live header without creating or switching Worlds.
