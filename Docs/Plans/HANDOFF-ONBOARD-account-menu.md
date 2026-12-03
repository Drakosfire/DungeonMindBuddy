# ONBOARD: Make account navigation consistent

Status: ACTIVE under the navigation-readiness goal. Serial slice on `codex/onboard-account-menu` from fetched `origin/main` at `868375aad76`; no overlapping active navigation PR or runtime lease was found.

On production, opening the unstyled account disclosure increases the height of the header, and Escape leaves it open. Style the existing account control in the shared navigation and place its menu without reflowing the header. Escape closes the menu and returns focus to its summary. Preserve native disclosure behavior, the existing sign-out guard, request, failure alert and modal. Write scope: the compact navigation component and styles, focused tests, this handoff and the navigation audit.

Verify Escape and focus, sign-out failure and guarded sign-out with focused tests, plus desktop and narrow layout in the browser. Obtain independent exact-head review and follow applicable merge and release gates. This does not implement the planned global keyboard-help mode.
