# ONBOARD: make prepared notes usable as a Scene

Status: DELIVERED. Alan authorized fixing the new-user Plan and Play journey.
At dispatch, the deployed trial could start and reopen, but its prepared notes were only
an Opening Beat, leaving scene notes and scene-specific tools unavailable.
Serial follow-up to #5609 and #5613, based on current main, branch
`codex/plan-opening-scene` in this checkout.

Prepare ordinary one-shot notes with a first Scene as well as a Beat, retaining
every authored content node and existing save/Play revision protections. Offer
the same explicit preparation to the already-prepared single-Beat trial Plan;
never rewrite existing Scenes, Choices, malformed structures or other authors'
Plans silently. No backend grammar or session contract change. Write lease:
Plan playable authoring, Plan UI and focused tests, action catalog and this
handoff. Verify text and media preservation, safe refusal, save and session
preparation. Review exact head, deploy through Actions, and verify a new live
trial session selects the Scene and survives reopen.

## Delivery evidence

Merged in [PR #5615](https://github.com/Drakosfire/DungeonMindBuddy/pull/5615) and deployed in [Actions](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47001004647). In the trial, adding an opening Scene preserved the notes; save, Play and reload showed the same Scene and content. The Scene contains the original notes; encounter preparation was not tested.
