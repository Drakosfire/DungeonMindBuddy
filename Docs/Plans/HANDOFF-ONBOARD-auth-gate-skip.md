# ONBOARD: Skip signed-out navigation

Status: ACTIVE under the navigation readiness goal. This serial slice starts at `origin/main` on `codex/auth-gate-skip-navigation`. Its write set is the hosted auth gate, focused auth-gate tests, and this handoff; it does not change authentication, identity, authorization, or return-target rules.

Protected signed-out routes and the authentication-unavailable state use a separate navigation shell from AppChrome. Provide the same first-Tab skip link there and focus the existing main region without changing the current URL or sign-in return target. Verify keyboard order and focus in both states and retain existing fail-closed behavior. Browser-check the sign-in screen, obtain independent exact-head review, and follow the normal release gates.

Local evidence: four focused tests passed for keyboard order and focus in signed-out and unavailable states, return-target preservation, and fail-closed behavior. In a 320 × 700 browser with an isolated signed-out mock, first Tab revealed the skip link, Enter focused the sign-in main region, and the next Tab focused sign-in; the original path, query and fragment remained in its return target. Local checks used Node 24 rather than the declared Node 22 runtime. Screen-reader and deployed verification remain outstanding.
