# ONBOARD: Start fresh after a guest session expires

Scope: Buddy’s signed-out desktop journey on `codex/onboard-guest-expired-recovery`
from main `0e5d2cd0e32`. No competing guest recovery PR was open at start.

An expired guest session offers Start a fresh guest session on Graph, Build,
Plan and Play. The guest explicitly chooses it. The existing same-origin
bootstrap verifies that the old credential expired before issuing a fresh one.
An active, unknown or ambiguous credential cannot authorize replacement.
Existing guest storage stays in place. The browser reopens the ordinary
surface with the new session and its released Sizzek material.

This slice includes the bootstrap, its focused boundary tests and the
shared expired-session presentation. Verify that ordinary requests continue
to fail closed, the recovery path mints a fresh session with the existing
cookie policy, and the button appears only for explicit expiry. After cutover,
verify the expired-browser route and start and reopen the prepared scene.
