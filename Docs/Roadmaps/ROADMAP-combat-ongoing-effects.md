# Combat — Ongoing Effects

**Shipped · December 19, 2026** · [Concentration #7680](https://github.com/Drakosfire/DungeonMindBuddy/issues/7680) and [recurring effects #7684](https://github.com/Drakosfire/DungeonMindBuddy/issues/7684) share one encounter lifecycle. [Rules Lawyer](ROADMAP-global-rules-lawyer.md) is parked.

## At the table

From a combatant row, start a named effect. The row shows the effect name. Hover for timing or open the effect for the next trigger on touch screens. Open the name for source, affected creatures, linked summons, instructions and end conditions. Use the existing turn controls and keep the roster visible. Surface each due decision once, with explicit GM actions. Next turn holds the current actor and round while end-of-turn and round-close decisions are due. Resolve or explicitly skip each occurrence, then press Next turn again. Closing the dialog keeps the decisions available under the due count, including after reopening. Start-of-turn and concentration checks also block forward progress until resolved. Plain labels never block play.

Concentration belongs to its caster. An effect can require concentration, recur, or do both. A caster may sustain several dependent effects. Confirm replacement with a preview of everything that would end. End dependent effects together, cancel their pending prompts and show linked creatures for GM cleanup. Never delete a creature or end unrelated effects by inference. A summon has its own turn, even if its controller concentrates.

## Delivery order and proof

1. **Shared lifecycle and persistence.** Reuse encounter actor IDs, draft saves, conflict handling and undo. Cover standard and manual drafts, saved encounters without effects, stale links, invalid ownership and interrupted saves. Distinguish an actual damage event from editing HP. Give each timing boundary a stable identity across correction and reload. Undo restores resources, effect state and pending decisions together.
2. **Concentration.** Start, inspect, replace and end from the row. Record separate damage checks. Allow manual DC and explicit success or failure. Suggest a DC only with verified support for the selected ruleset. Prove that success keeps concentration, failure ends dependents and reopening preserves outstanding checks.
3. **Recurring instructions.** Attach fixed or dice damage, healing, save/check or a reminder to one or more targets. Schedule start or end of target, source or every combatant turn. Once per round is separate. Where pacing lacks a boundary, let the GM mark it explicitly. Resolve, edit or skip individual occurrences. Support a round limit, successful save, owner ending and manual end.
4. **Integrated release.** Test start-turn damage and an end-turn save on one effect. Reopen pending and completed occurrences, correct the turn and undo. Verify no duplicate damage or healing and no future prompts after a successful ending save. Repeat with a concentrating target and unrelated effects. Review wide and narrow layouts, deploy the reviewed release and record signed-in disposable encounter evidence here before closing either issue.

## Ownership

Buddy owns encounter state and GM decisions. RulesIngestion Stage B binds evidence. Its optional A-prime trigger and duration annotations support retrieval. They do not establish executable timing or authorize changing combat. Keep automatic ingestion promotion and rules execution out of scope. Use explicit GM inputs and preserve links to available source details.

## Delivery evidence

The six reviewed changes cover [ownership](https://github.com/Drakosfire/DungeonMindBuddy/pull/8033), [persistence](https://github.com/Drakosfire/DungeonMindBuddy/pull/8036), [decisions](https://github.com/Drakosfire/DungeonMindBuddy/pull/8039), [turn timing](https://github.com/Drakosfire/DungeonMindBuddy/pull/8042), [the panel](https://github.com/Drakosfire/DungeonMindBuddy/pull/8046) and [both rosters](https://github.com/Drakosfire/DungeonMindBuddy/pull/8047).

[Serving overlay #8049](https://github.com/Drakosfire/DungeonMindBuddy/pull/8049) passed 134 focused frontend tests, both TypeScript projects and 83 backend tests including an isolated PostgreSQL save conflict and reopen. The broader Combat run passed 296 of 297. The saved mechanics retry test also failed on unchanged 590bb008 and passed in isolation.

[Publication](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50590269484) and [forward-only activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50590517288) succeeded. BUDDY_LIVE confirmed f2dc44b65b9730153346e20ba92cd40f503f4c23. Preserve forward recovery because the predecessor rejects drafts containing effects.

Signed-in production checks used the separate encounter [TEST] Ongoing Effects 8047 in the published C5 test World. Both widths used the standard roster. Manual profiles were exercised in automated tests.

| Scenario | 1440 × 900 | 390 × 844 |
| --- | --- | --- |
| Concentration | Reopened a pending check for 2 damage. DC 10 success kept Moon Ward and Ember. A second hit and failure ended both. Wolf stayed for review. | Repeated the two hits, reopen, success, failure and summon review. |
| Recurring damage | Ash took 3 at turn start. Undo restored 20 HP and the decision. Reapplication, reload and Back then Next left 17 HP. | A deferred ending save and the next damage were both visible. A failed save kept Burn. Undo restored 17 HP and the decision. Reapplication and replay left 14 HP. |
| Ending save | Success at turn end stopped prompts on the next affected turn. | Success stopped prompts on the next affected turn. Reopening preserved 14 HP. |

Replacing Moon Ward previewed Ember, Ash and Wolf. Sun Ward replaced it and Wolf’s unrelated Scout effect survived. The GM ended Sun Ward explicitly.

The GM enters DCs and dice totals. For damage tracked outside the standard HP control, use the concentration detail to queue a check without changing a resource twice. Undo applies to the latest effect change before another edit or reload.
