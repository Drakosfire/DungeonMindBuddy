# ONBOARD: Keep the World switcher recognizable

Status: ACTIVE under the navigation-readiness goal. Serial slice based on `origin/main` at `7376f4f1617` on `codex/onboard-world-selector-arrow`; open World and navigation PRs were checked for overlap. No production data or service is leased.

On the live header, a long World name is truncated together with the dropdown arrow, obscuring that the control opens a chooser. Keep the arrow visible and truncate the name instead, including at narrow widths. Preserve the full accessible label, current chooser behavior and the separate Create World action. Own `WorldSelector.tsx`, its focused tests, `CompactAppNavigation.css`, this handoff and the navigation readiness report. Verify the chooser and accessible name, inspect long and short names at desktop and narrow widths, obtain independent exact-head review, and verify the deployed header. No World changes are necessary for the smoke check.
