# ONBOARD: Carry a saved Build page into Plan

Status: ACTIVE on the desktop authoring journey as the serial successor to
#5684. Base `aa57b7083edddd0ebd985b2229773de4d4eccf73`. Branch
`codex/onboard-build-to-plan` in the Buddy tour-help worktree. The open
onboarding backlog #5081 has no Build toolbar lease.

In a selected managed World, the writer chooses Copy for Plan on a saved
Build page, opens Plan in that World and pastes the copied Markdown into
a new Plan. The existing Plan preparation and save flow owns the next
step. The transfer is a snapshot copy. It does not mutate either document
or create a live link. The writer can continue to revise the original.

Write lease: BuildSurfaceContext, the copy action and its focused test, this
handoff and the action catalog entry. No server, auth, schema, database or
provider changes. Verify the committed body is copied only from the matching
World and active saved page. Check disabled behavior and clipboard failure.
Review independently at the exact head. Verify the paste, Plan save, Build
reopen and Play session on the intended desktop release.
