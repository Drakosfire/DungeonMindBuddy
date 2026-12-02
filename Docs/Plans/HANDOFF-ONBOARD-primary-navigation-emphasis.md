# ONBOARD: Make the working surfaces easier to spot

Status: ACTIVE under the user's navigation-readiness goal. Serial successor to the shipped shared navigation and chooser changes, based on fetched `origin/main`; branch `codex/navigation-primary-emphasis`. Own the compact navigation route styling, its focused test, and this handoff. No route, authorization, World, or persistence behavior changes.

The deployed header orders Build, Plan and Play early but gives them the same visual weight as every other route. Give these three labels stronger emphasis using existing theme tokens while keeping the active-page treatment and `aria-current` distinct. Preserve route order, focus indicators, and responsive wrapping. Verify the three labels and current-page semantics in a focused test, and inspect desktop and narrow layouts and an alternate theme. Obtain independent exact-head review before merge.
