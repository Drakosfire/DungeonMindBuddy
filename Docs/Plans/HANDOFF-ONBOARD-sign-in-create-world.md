# ONBOARD: Continue World creation after sign-in

Status: ACTIVE for the desktop authoring journey. Base: `origin/main` at
`0bf4a795339`. Branch: `codex/onboard-sign-in-create-world` in the Buddy
tour-help worktree. The guest Home change in #5681 has merged. The separate
guest image already published from #5682 keeps its pinned source.

A new writer chooses Sign in to create a World on Buddy Home and returns
to the existing World creation form. They enter a name and confirm creation.
The form opens the created World in Build and honors the existing account
capability and retry behavior. A normal sign-in link still opens its usual
destination. This uses the existing sign-in, World API and Build route.

Write lease: the Home links, App entry and App guest-entry tests,
WorldSelector, its navigation helper, and this handoff. No server, production
configuration, data, or database ownership. Open PRs #5081 and #5005 edit the
backlog, and #3664 concerns PDF review navigation.

Focused checks cover the encoded sign-in return, confirmed creation into
Build, creation unavailable, no automatic create and ordinary Home entry.
Independently review the exact PR head. Verify the identity-provider return
and Build landing separately in the desktop production walkthrough.
