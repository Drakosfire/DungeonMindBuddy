# ONBOARD: Make creator actions legible

Status: ACTIVE under the user's navigation-readiness goal. Serial slice based on `origin/main` at `9520d748f19b1d161f788c34394793fc0ce510c8`, on branch `codex/onboard-visible-creator-actions` in the existing isolated checkout. Open PRs were checked; none owns this navigation change. No production runtime or data is leased.

The deployed Build and Plan toolbars show a plus icon for creating a page or Plan, with the name only exposed to assistive technology or on hover. Show the existing names beside those icons, preserving callbacks, disabled states and accessible names in both Plan paths. The write set is the shared icon button and its styles, the three creator control call sites, focused tests, the navigation audit and this handoff. This single change covers the same creator affordance across both surfaces; it has no unmerged prerequisite.

Verify the rendered actions and their behavior with focused component tests and inspect desktop and narrow layouts, then obtain independent exact-head review and follow the applicable merge and deployment gates. Typography across the body of each surface remains a broader UI audit concern; this slice does not claim to unify it.
