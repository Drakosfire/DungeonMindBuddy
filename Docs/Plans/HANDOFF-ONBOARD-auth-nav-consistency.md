# ONBOARD: consistent navigation during sign-in states

Status: LIVE; production error-state presentation remains unverified. Authorized under Alan's navigation-readiness goal. This serial slice follows merged #5620, based on `origin/main` at `f71d9014ce`, on `codex/onboard-auth-nav-consistency`. Write lease: the shared destination link presentation, compact navigation and signed-out/error header, their CSS and focused tests, and this handoff. No session admission, guest authorization, World selection, or protected content changes are authorized.

A live authentication timeout exposed a separate header with different branding and type styling. Render destination links through one shared presentation and align their typography and interaction styling in normal, signed-out, and authentication-unavailable headers. Keep sign-in and retry, direct links, active-route indication, skip link, keyboard navigation, and private-child denial intact. World/account controls remain conditional on known session state. Verify both 401 and 503, return-to behavior and protected-child denial at the auth boundary; verify route order, World-qualified links and navigation guards at the workspace boundary. Independently review exact head and verify signed-out and error presentation at desktop and narrow widths before considering this slice delivered.

Focused Node 22.23.0 tests under the frontend lock: 13 passed across authentication and compact navigation, covering 401/503, skip, retry, denied children, expired session refresh, creation priority, World-qualified destinations and Escape. Browser verification of the actual states at both widths remains required.

## Delivery evidence

Merged in [#5621](https://github.com/Drakosfire/DungeonMindBuddy/pull/5621) and deployed in [Actions](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47005511383). Signed-out Plan showed all destination links at 390 × 844 with Plan marked current; sign-in returned to Plan. Auth-outage denial was tested locally rather than induced in production.
