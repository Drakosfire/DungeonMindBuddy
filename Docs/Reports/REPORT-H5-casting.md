# H5 — Casting from the pinned Combat sheet

## What the player sees

Open a saved standard encounter. Use the document icon on a player row,
expand the spell and choose **Cast · SRD 5.2.1**. Confirm a selected
feature only if it applies. Assign attacks in order with + and −. Use
Modifiers & defenses for situational rolls or an adjudicated damage
interaction. Enter individual die faces. A miss skips damage. An
interrupted cast resumes from the same entry in the same browser tab.
Cancel discards the transcript. Undo cast appears in the turn rail until
the next encounter edit. Cantrips do not consume a slot.

## What each layer owns

- [Goal](https://github.com/Drakosfire/DungeonOverMind/pull/259).
  [Rules Ingestion](https://github.com/Drakosfire/RulesIngestion/pull/130)
  releases two source anchors from the reviewed H4 control. Copy the
  exported catalog identically into the UI and server. The six unchanged
  artifacts include evidence fingerprints and locators. PHB pages identify
  occurrences. The explicit SRD choice authorizes this casting only.
- [RulesEngine](https://github.com/Drakosfire/RulesEngine/pull/17)
  loads once per process over a serialized private pipe. No agent, search
  or ingestion runs during play. The trusted server sends the current
  snapshot and complete answers every time. Only the next question or
  the completed outcome leaves the evaluator.
- [Binding](https://github.com/Drakosfire/DungeonMindBuddy/pull/8492)
  checks the managed World, private accepted reading, exact occurrence,
  grant, printed hit bonus and scaled dice. A printed flat modifier cannot
  prove feature selection. The session remembers a GM selection on the
  pinned occurrence. Change feature reopens that decision.
- [Application](https://github.com/Drakosfire/DungeonMindBuddy/pull/8494)
  binds replies to revision and prior answers. One compare-and-swap saves
  HP, temporary HP, end ticks, dependent effects, summon review and the
  latest receipt. Replaying the exact final request recovers that save.
  A changed transcript or stale revision cannot reapply it. Undo restores
  affected fields and the previous effect history at a new revision.
- [Interaction](https://github.com/Drakosfire/DungeonMindBuddy/pull/8497)
  uses the same component for both scaling axes. Test the full tracker.
  A sheet-only test missed the defeat-only placement of undo and an
  unnecessary turn-resolution dialog.

## Evidence and limits

The two-target fixture showed distinct order and counts on desktop and
at 375 px. Narrow roll controls fit without horizontal scrolling. Both
spell journeys resumed after remount. Focused tests include loss of
Bless before the second attack, temporary state, duplicate and changed
submissions, older effects without recorded start ticks, linked summons
at zero, access recheck failure, CAS loss and undo. H4 reproduced its
33 case digest with 10 rejected transcripts.

In 100 warmed synthetic final-answer evaluations per spell, median local
binding and worker time was 0.50 ms for two beams and 0.44 ms for a single
two-die hit. P95 was 0.66 and 0.58 ms. This excludes HTTP, database,
authorization, initial worker startup and rendering.

The GM adjudicates eligibility, order, situational flags, unrecorded
defenses, scope and concentration bonuses. Recognized contributions
are Bless and Bane. Choose no modifier only when the effect contributes
none. Unrelated effects remain untouched. Other interacting rules, staged
damage triggers, unresolved conditions, missing facts, repeat hits after
zero, manual profiles and scene runs stay manual. Existing slot-based
Sleep and summon actions remain separate. This slice cannot infer all
character grants, validate spatial legality or run arbitrary spell text.

## Release and recovery

The serving branch lacked the three offline snapshot adapters. Port them
with their tests before enabling casts. The first image (#8496) rejects
both commit and undo while reading the new optional receipt. After the
first cast, use that compatible reader or a later compatible build for
recovery. Earlier readers reject the extra field. No database migration.

[Reader deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51206207461)
activated `335c7d4ec974cc801efe0455572c403f5b19d99a` on attempt four.
The first three attempts stopped at registry push with an unknown blob.
Check that activation was skipped before retrying a publish. Preserve the
reader image ID `sha256:79f5749159ecdd9137d5b0374c3dc02a0aad619d9ab1a01c6b312a7449b58545`.
[Serving change](https://github.com/Drakosfire/DungeonMindBuddy/pull/8499)
enables writes and the spellbook controls together.
