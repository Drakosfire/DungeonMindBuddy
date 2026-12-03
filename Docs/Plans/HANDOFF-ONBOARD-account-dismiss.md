# ONBOARD: Dismiss account menu when moving on

Status: DELIVERED, serial successor to [#5646](https://github.com/Drakosfire/DungeonMindBuddy/pull/5646). [#5649](https://github.com/Drakosfire/DungeonMindBuddy/pull/5649) merged as `60af110a884c94e932be999bc97c0835a72f5f00` and was [deployed](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47020831936).

Previously, opening the account menu on Play and choosing Build left it open over the next surface's controls. The change dismisses it when pointer or keyboard focus moves outside or the surface changes; it stays open while the sign-out modal owns focus so failure feedback remains visible. Three focused tests passed for dismissal, modal protection, sign-out failure and unsaved-review guarding; independent review approved the exact head. The live check confirmed Play-to-Build dismissal and keyboard focus moving through Sign out to Open document. It did not invoke production sign-out.
