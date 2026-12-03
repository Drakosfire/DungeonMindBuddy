# ONBOARD: prepare a prose Plan for Play

Status: DELIVERED. Alan authorized fixing the Play blocker seen when a new user
saved an ordinary one-shot Plan and tried to start it. Serial successor to
merged Graph #5605 and #5607; branch `codex/prepare-prose-plan-for-play`, based
on `origin/main` at `5df2b743c9`.

Give the author a clear in-Plan action to prepare unstructured notes for Play.
Preserve authored text, media, ordering and existing content boundaries; save
through the existing Plan owner and use the existing exact-revision session
creation path. Do not rewrite or silently reinterpret already-structured or
invalid documents. Explain anything that needs manual structure rather than
allowing an empty session or losing content. The user's trial Plan must be
playable after this action. No new Play grammar, Run manifest or database
contract is in scope.

Write lease: Plan playable authoring and entry UI, focused tests, the action
catalog, this handoff and any affected test inventory. Verify preserved prose,
headings, unsafe/mixed structure, dirty or changed World/document, existing
autosave/recovery, and starting from the saved revision at the owning boundary.
No shared runtime or database is leased. Independently review exact head; merge
and deploy after the required checks, then smoke the actual trial journey.

## Delivery evidence

Merged in [PR #5609](https://github.com/Drakosfire/DungeonMindBuddy/pull/5609). The trial prose was prepared and saved in production. The subsequent opening-Scene slice enabled the trial Plan to start and reopen as a Scene-based session.
