# ONBOARD: Preserve World name space on narrow screens

Status: ACTIVE under the navigation-readiness goal. Serial follow-up to merged [#5673](https://github.com/Drakosfire/DungeonMindBuddy/pull/5673), based on `origin/main` at `f022525b8f8` on `codex/onboard-world-context-mobile`. Open World/navigation PRs were checked for overlap; no production data or service is leased.

The deployed 320px header leaves only one letter of a long selected World name after adding **World:**. Allow its controls to wrap with enough room to identify the World while preserving creation and selection order, keyboard access, arrow, accessible label and responsive containment. Own `CompactAppNavigation.css`, this handoff, the preceding World-context handoff and navigation report. Verify desktop and narrow real header layout, long and short names, menu/keyboard behavior and absence of horizontal overflow; obtain independent exact-head review and verify production without mutating Worlds.
