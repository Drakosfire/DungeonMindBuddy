# ONBOARD: Open new Worlds in Build

Status: DELIVERED by [#5574](https://github.com/Drakosfire/DungeonMindBuddy/pull/5574). Its selected-World destination choice was later superseded by [#5652](https://github.com/Drakosfire/DungeonMindBuddy/pull/5652); see [the successor handoff](HANDOFF-ONBOARD-created-world-build.md).

The first-World slice sent authenticated creators with no World selected to Build. The successor extends that destination to signed-in creators who already have a World selected. Local-operator behavior and other selector entry points retain their own destinations. The later Graph binding fix is recorded in the navigation audit.

Independent review identified a pre-existing gap outside this bounded first-World change: creating or switching a World from an active Build workspace can unmount an in-memory PDF statblock review whose loss confirmation is attached only to its own Back action. Ordinary drafts use local recovery but pending or failed persistence on this exact transition was not verified. This slice does not claim to fix or validate those cases; the shared World-switch/draft-loss boundary needs its own owning Build and navigation work.
