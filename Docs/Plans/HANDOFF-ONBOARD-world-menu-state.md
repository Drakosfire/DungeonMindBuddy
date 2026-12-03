# ONBOARD: Correct World menu expanded states

Status: ACTIVE under the navigation-readiness goal. Serial slice based on `origin/main` at `a71d94aba46` on `codex/onboard-world-menu-state`. Open World and navigation PRs were checked for overlap; no production data or service is leased.

In compact navigation, opening Create World hides the selection list but incorrectly announces the separate World switcher as expanded. Reflect the active creation or selection mode on the respective control, preserving the shared panel, focus, retry and switching behavior. Own `WorldSelector.tsx`, its focused tests, this handoff and the navigation report. Verify both modes, transitions, Escape and the non-compact selector, obtain independent exact-head review, and check the deployed accessibility tree without creating or switching a World.
