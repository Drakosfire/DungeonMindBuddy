# Combat — Ongoing Effects

**Active · December 19, 2026** · [Concentration #7680](https://github.com/Drakosfire/DungeonMindBuddy/issues/7680) and [recurring effects #7684](https://github.com/Drakosfire/DungeonMindBuddy/issues/7684) share one encounter lifecycle. [Rules Lawyer](ROADMAP-global-rules-lawyer.md) is parked.

## At the table

From a combatant row, start a named effect. Show the name and next trigger in the row only while relevant. Open the name for source, affected creatures, linked summons, instructions and end conditions. Use the existing turn controls and keep the roster visible. Surface each due decision once, with explicit GM actions. The GM may defer a decision and recover it after reopening.

Concentration belongs to its caster. An effect can require concentration, recur, or do both. A caster may sustain several dependent effects. Confirm replacement with a preview of everything that would end. End dependent effects together, cancel their pending prompts and show linked creatures for GM cleanup. Never delete a creature or end unrelated effects by inference. A summon has its own turn, even if its controller concentrates.

## Delivery order and proof

1. **Shared lifecycle and persistence.** Reuse encounter actor IDs, draft saves, conflict handling and undo. Cover standard and manual drafts, saved encounters without effects, stale links, invalid ownership and interrupted saves. Distinguish an actual damage event from editing HP. Give each timing boundary a stable identity across correction and reload. Undo restores resources, effect state and pending decisions together.
2. **Concentration.** Start, inspect, replace and end from the row. Record separate damage checks. Allow manual DC and explicit success or failure. Suggest a DC only with verified support for the selected ruleset. Prove that success keeps concentration, failure ends dependents and reopening preserves outstanding checks.
3. **Recurring instructions.** Attach fixed or dice damage, healing, save/check or a reminder to one or more targets. Schedule start or end of target, source or every combatant turn. Once per round is separate. Where pacing lacks a boundary, let the GM mark it explicitly. Resolve, edit or skip individual occurrences. Support a round limit, successful save, owner ending and manual end.
4. **Integrated release.** Test start-turn damage and an end-turn save on one effect. Reopen pending and completed occurrences, correct the turn and undo. Verify no duplicate damage or healing and no future prompts after a successful ending save. Repeat with a concentrating target and unrelated effects. Review wide and narrow layouts, deploy the reviewed release and record signed-in disposable encounter evidence here before closing either issue.

## Ownership

Buddy owns encounter state and GM decisions. RulesIngestion Stage B binds evidence. Its optional A-prime trigger and duration annotations support retrieval. They do not establish executable timing or authorize changing combat. Keep automatic ingestion promotion and rules execution out of scope. Use explicit GM inputs and preserve links to available source details.
