# Combat — Ongoing Effects

[Combat surface roadmap](ROADMAP-combat.md)

**Shipped December 19 · updated December 20, 2026** · [Concentration #7680](https://github.com/Drakosfire/DungeonMindBuddy/issues/7680) and [recurring effects #7684](https://github.com/Drakosfire/DungeonMindBuddy/issues/7684) share one encounter lifecycle. [Rules Lawyer](ROADMAP-global-rules-lawyer.md) is parked.

**Next** · [Mechanical time delivery goal](#mechanical-time-delivery-goal) · proposed, implementation paused.

## At the table

On a standard row, Add creates a plain condition by default. Remove one pill with its red ×. Use the brain beside the skull for concentration. Expand Effect options for recurring work. A recurring step defaults to the selected row unless the GM changes the targets. The row shows the effect name. Hover for timing or open the effect for the next trigger on touch screens. Open the name for source, affected creatures, linked summons, instructions and end conditions. Use the existing turn controls and keep the roster visible. Surface each due decision once, with explicit GM actions. Next turn holds the current actor and round while end-of-turn and round-close decisions are due. Resolve or explicitly skip each occurrence, then press Next turn again. Closing the dialog keeps the decisions available under the due count, including after reopening. Start-of-turn and concentration checks also block forward progress until resolved. Plain labels never block play.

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

### December 20 follow-up

[Individual removal](https://github.com/Drakosfire/DungeonMindBuddy/pull/8142), [simple effect ending](https://github.com/Drakosfire/DungeonMindBuddy/pull/8149), [condition-first entry](https://github.com/Drakosfire/DungeonMindBuddy/pull/8156), [row targeting](https://github.com/Drakosfire/DungeonMindBuddy/pull/8161) and [turn holds](https://github.com/Drakosfire/DungeonMindBuddy/pull/8165) extend the initial release.

After [activation of 32e0ff302849](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50681994531), a signed-in disposable standard encounter held Iris in round 1 through dismissal and reload. Failure allowed one advance without a duplicate save. Round 2 prompted again and success cleared Stunned. This exercised an end save. Backdating a missed start remains proposed. See the [surface baseline](ROADMAP-combat.md#shipped-baseline) for the subsequent serving commit.

## Mechanical time delivery goal

**Proposed · 20 December 2026 · implementation paused.** The shipped lifecycle above remains the baseline. Follow the [mechanical tick and subscription design](../Design/DESIGN-mechanical-fictional-time.md).

**Goal** — Deliver Combat as the first consumer of fictional mechanical time. A GM can apply an effect now or correct when it began, see the first due check, resolve each obligation exactly once and recover the resulting relationship in World history. Keep normal play local and fast, with no dependency on graph availability or model calls.

Deliver serially from Buddy main. Each slice follows its merged predecessor. Keep runtime activation behind compatibility checks until the integrated release.

| Slice | Outcome and proof |
| --- | --- |
| MT1 · Time | Version the shared position, tick, interval and subscription contracts. Prove deterministic identity, optional parents, distinct extra turns, insertion, unrelated streams and session-only compatibility with shared fixtures |
| MT2 · Encounter storage | Persist phases, history, occurrences and correction receipts. Round-trip both draft versions, old pending decisions and queued markers. Test stale writes, limits, recovery and fresh runs. Establish reader compatibility and rollback before enabling writes |
| MT3 · Combat | Route ordered and manual progression through the local evaluator. Prove start, end, round close and application order, multi-target cancellation, concentration, Back, undo, defeat and pass. Assert no duplicate changes after reload |
| MT4 · GM interaction | Show the first trigger, separate source from recipient, disclose Began now and reconcile missed checks. Exercise all four Caelynn cases, early success, missing history, cancellation and no retroactive damage on narrow and wide screens |
| MT5 · World history | Register and verify the sibling temporal schema, existing World reads and approved projection. Prove visibility, provenance, retry, correction and before/after escape queries. Route any required external contract change through its owner before activation |
| MT6 · Release | Compare baseline and candidate on identical fixtures. Verify signed-in disposable encounters and World history on the reviewed deployment. Record release and recovery evidence here |

**Acceptance** — Measure input to visible feedback across 100 warmed actions on a documented device with 24 actors and 50 active effects. Proposed p95 budget is 100 ms for Add, Next and resolving one check. Report history preview separately for three missed rounds. Verify zero blocking network, model or graph calls with projection unavailable. Save conflicts must remain visible. Use focused contract, persistence and UI checks plus independent review of each executable PR. No live campaign edits, automatic Rules Ingestion execution or deployment under this planning change.
