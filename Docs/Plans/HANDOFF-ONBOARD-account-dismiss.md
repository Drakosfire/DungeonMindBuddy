# ONBOARD: Dismiss account menu when moving on

Status: ACTIVE, serial successor to delivered [#5646](https://github.com/Drakosfire/DungeonMindBuddy/pull/5646), starting from fetched `origin/main` on `codex/onboard-account-dismiss`. No overlapping active navigation PR was found. No production runtime or data is leased.

On deployed Play, open the account menu and choose Build: the persistent shared navigation leaves the menu open over the next surface's controls. Close it when a pointer or keyboard focus moves outside, or the active surface changes. Keep it open while the sign-out modal owns focus, so a failed sign-out remains visible; preserve Escape focus return and all unsaved-review safeguards. Own only the compact navigation, focused tests, this handoff and the navigation report. Verify dismissal at its mounted boundary and the existing failure/guard paths, obtain independent exact-head review, and smoke the live route change after deployment.
