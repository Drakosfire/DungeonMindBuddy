# Combat Tracker

**Surface roadmap · December 22, 2026** · Standalone Combat, Adventure preparation and Play encounters. Use this page to decide what to build next. The [effects roadmap](ROADMAP-combat-ongoing-effects.md) owns the detailed mechanical time goal. See [release evidence](ROADMAP-combat-ongoing-effects.md#mechanical-time-verification) for measured latency and scope.

**[Mechanical time deployed](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50712246855)** — Combat now records fictional boundaries. Add a recurring step to preview its first check. Use **Began now** for a correction and **World history** in the global Effects panel for a GM-only view of the saved revision.

**Sleep and concentration** · [SL3 and SL4 passed offline for Sleep](#sl3-and-sl4). The live self-target bug is still open.

## Rules graph and Combat

[Cross-repository decisions](https://github.com/Drakosfire/DungeonOverMind/blob/main/Docs/roadmaps/ROADMAP-rules-source-and-retrieval.md#rules-foundation) · [Source, RB and SL register](https://github.com/Drakosfire/RulesIngestion/blob/main/Docs/Roadmaps/ROADMAP-SRD-Rules-Ingestion.md#current-decisions-for-rules-work)

Combat is the first intended consumer of mechanical decisions from the reviewed rules graph. Today a GM can already ask a cited question, inspect a pinned sheet, run curated actions or enter an effect manually. The general RulesEngine connection is **offline design work**. The live SRD and PHB paths serve different purposes.

| GM action | Current owner and source | What must survive integration |
|---|---|---|
| Ask during play, building or planning | [Global Rules Lawyer](ROADMAP-global-rules-lawyer.md) in the navbar. Reviewed Precision L for SRD, published hybrid evidence for five other books, Buddy Writer for the answer. | Preserve source selection, uncertainty, citations and follow-up. Neither chat nor an evidence card spends a resource. |
| Read a PC, spell or creature | [Players](../Plans/ROADMAP-players.md), [character interpretation](ROADMAP-semantic-character-interpretation.md), [sheet binding](../../apps/live_control_server/services/character_binding.py) and [statblock acceptance](../../apps/live_control_server/services/statblock_mechanics_acceptance.py). | Preserve the exact accepted sheet or creature revision, source, grant instance, ability, choices and cost. Separate inspection from available actions. Never deduplicate grants by display name. |
| Bring a creature into combat | [Mechanics adoption](../../apps/live_control_server/services/combat_mechanics.py), [companion provider](../../apps/live_control_server/services/companion_provider.py), [summon](../../apps/live-control-ui/src/combat/summon.ts). C1–C2 and RB1–5 cover manual minions and the reviewed PHB example. | Keep the saved creature, controller, target, concentration owner and encounter instance distinct. Ogonob is an encounter companion. C3 persistence is separate. |
| Cast and spend | [Staged cast](../../apps/live-control-ui/src/combat/stagedSave.ts) and [server validation](../../apps/live_control_server/services/live_pool.py) use the curated [PHB profile](../../apps/live_control_server/services/staged_save.json). RB6–7 provide identity and inspection. RB8 enables the specific action. | Select a grant, eligible targets and legal resource. Recheck authorization, pin, remaining uses and prior state on save. Printed capacity cannot supply current uses. A failed save decision is different from a failed transaction. |
| Resolve an effect | [Ongoing effects](ROADMAP-combat-ongoing-effects.md), [resolution](../../apps/live-control-ui/src/combat/effectResolution.ts), [time](../Design/DESIGN-mechanical-fictional-time.md) and [saved state](../../src/application_state/combat_encounters/effects.py). | Keep GM-authored conditions, progressive options, separate target removal, ending the parent, due checks before advancing, correction, undo and reload. A plain label creates no inferred rule. |
| Resume across surfaces | Standalone, Adventure setup and Play share [encounter links](../Guides/GUIDE-combat-encounter-links.md). [Time projection](../../apps/live_control_server/services/combat_time_projection.py) reads saved history. | Preserve prepared versus live state, permissions and GM-only projection. The World graph records fictional context. A rules graph describes reusable definitions. Neither replaces the encounter save. |

### Criteria for replacing a curated action

1. Compare read-only inputs from a pinned encounter with a reviewed artifact for the **same edition**. Require explicit current facts, grant choices, actor IDs, event and tick. A missing dependency leaves a visible reason and manual controls available. No implicit cast.
2. Compare the returned decision, provenance and proposed changes without committing. Mira's two casting sources test eligibility and save DC. The 14 SRD Sleep cases test consequences separately. Summon Fey tests construction and lifetime. An occupancy legality check tests a different action. No one result qualifies the rest.
3. Test the live gap in isolation. When a caster fails their own Sleep save, resolve concentration loss and owned effects in the same tick under the applicable reviewed rules. Preserve the spent slot and unrelated conditions. Check multi-target removal, linked summons, prompt cancellation and turn advancement. Record policy where the source leaves a choice.
4. Before enabling writes, prove authorization, stale-version rejection, replay, retry without duplicate spend, recovery, undo and rollback. Review the exact supported cohort and keep a manual fallback. Retire the matching provider only when no saved encounter or supported edition depends on it.

## Shipped baseline

The [pre-mechanical-time deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50701739518) reported live commit [0954445e2523](https://github.com/Drakosfire/DungeonMindBuddy/commit/0954445e2523a99c7da0e0b465332a2f4a3b4d42). Compared with main at 27f390483434, the Combat UI directory, CombatRosterModule and encounter application state match exactly. This comparison covers the earlier baseline. Signed-in checks below cover specific journeys only.

| GM task | Available today | Evidence |
| --- | --- | --- |
| Open a fight | Standalone Tracker, World encounter selection, direct open, resume last available encounter, create a standard or custom encounter, load a sample and use compact encounter options | [Resume](https://github.com/Drakosfire/DungeonMindBuddy/pull/7582) · [Direct open](https://github.com/Drakosfire/DungeonMindBuddy/pull/7651) |
| Prepare in Adventure | Prepare or revise a roster from saved card sources. Open the bound tracker from the card. Keep the prepared encounter distinct from live play | [Card link](https://github.com/Drakosfire/DungeonMindBuddy/pull/7820) · [Roster](https://github.com/Drakosfire/DungeonMindBuddy/pull/7828) · [Conversation commit](https://github.com/Drakosfire/DungeonMindBuddy/pull/8024) |
| Run a scene | Preview captured preparation, start a separate encounter for the run and resume its state. Respect read-only sessions. Stage late entrants and bring them in explicitly | [Run flow](../../apps/live-control-ui/src/combat/RunSceneEncounter.tsx) · [Waiting](https://github.com/Drakosfire/DungeonMindBuddy/pull/6045) |
| Assemble a roster | Search player sheets, saved creatures and World entries, add missing party members or custom enemies, choose quantities, duplicate, reorder or remove rows. Copies have independent tracker values | [Picker](../../apps/live-control-ui/src/combat/CombatPicker.tsx) · [Duplicate](https://github.com/Drakosfire/DungeonMindBuddy/pull/7630) |
| Use sheets and statblocks | Open a pinned player reference, jump between available creature action sections and retain reading position. Inspect exact mechanics, choose AC and HP policies when adopting revisions and recover interrupted adoption | [Player](https://github.com/Drakosfire/DungeonMindBuddy/pull/7621) · [Sections](https://github.com/Drakosfire/DungeonMindBuddy/pull/7880) · [Adoption](../../apps/live-control-ui/src/combat/CombatMechanicsAdoption.tsx) |
| Run standard turns | Flat editable rows, current and next actor, round, enemy initiative roll and sort, manual order correction, Back and Next. Edit AC, HP, temporary HP and notes. Apply damage or healing. Collapse defeated rows, undo or restore | [Roster](../../apps/live-control-ui/src/surface/modules/CombatRosterModule.tsx) · [Initiative](https://github.com/Drakosfire/DungeonMindBuddy/pull/7663) · [Defeat](https://github.com/Drakosfire/DungeonMindBuddy/pull/7883) |
| Run a custom system | Manual profiles, custom resources, ordered turns with or without rounds, sides and spotlight. Support explicit round close where needed. Standard row shortcuts vary by profile | [Manual editor](../../apps/live-control-ui/src/combat/ManualCombatEditor.tsx) |
| Keep changes | Quiet autosave, revision conflict and reload controls, local draft recovery, explicit revert and scoped undo. Encounter edits leave pinned source sheets intact | [Autosave](https://github.com/Drakosfire/DungeonMindBuddy/pull/7604) · [Recovery](../../apps/live-control-ui/src/combat/combatRecovery.ts) |
| Track conditions | Standard rows default to a plain condition with an independent red ×. Expand options for recurring steps. The selected actor defaults as recipient for those steps. The brain beside the skull toggles concentration | [Condition entry](https://github.com/Drakosfire/DungeonMindBuddy/pull/8156) · [Recipient](https://github.com/Drakosfire/DungeonMindBuddy/pull/8161) · [Brain](https://github.com/Drakosfire/DungeonMindBuddy/pull/8126) |
| Resolve effects | Start/end and round prompts, damage, healing, saves, reminders, duration, dependent effects, concentration checks and summon review. Due work holds advancement across dismissal and reload. Next turn opens due checks and advances once after the last resolution or explicit skip | [Turn hold](https://github.com/Drakosfire/DungeonMindBuddy/pull/8165) · [Verification](ROADMAP-combat-ongoing-effects.md#delivery-evidence) |
| Consult rules | Global navbar Toolbox keeps Combat open. Choose a book and ask for a cited ruling and table example. The GM configures mechanics separately | [Rules Lawyer](ROADMAP-global-rules-lawyer.md) · shipped and parked |

Session 32 feedback closed for concentration #7680, recurring effects #7684, action navigation #7690, defeated rows #7693 and Toolbox access #7687. Preserve these journeys in regression checks. The [demo roadmap](ROADMAP-demo.md) owns broader session continuity and recorded roll work.

## Outstanding and sequencing

| Priority | Gap | Exit test |
| --- | --- | --- |
| Deferred by GM · World publication | The graph view is derived from saved Combat state. The current World admission contract pins revision 2 | Review a separate migration with DungeonMind and WorldKeeper before permanent publication. Preserve existing temporal scopes and historical evidence |
| Later · C3 | [Player-controlled companions #7678](https://github.com/Drakosfire/DungeonMindBuddy/issues/7678) remains open. Encounter companions shipped. Character-level persistence and preparation remain | Bring a companion from a character through preparation into Play with controller identity and usable creature details. Preserve its own turn and independent removal |
| Open · self-target concentration | The live staged action lacks the full interruption chain | Verify the owner, target and tick cases above before rollout |
| Offline · GE1–GE3 | Qualify graph-backed decisions | Follow the [rules foundation](https://github.com/Drakosfire/DungeonOverMind/blob/main/Docs/roadmaps/ROADMAP-rules-source-and-retrieval.md#rules-foundation). No live substitution |
| Deferred · RB9–11 | Hex, contextual events and cross-encounter duration | Qualify each separate resource, event and time contract before expanding |

## Delivery record

### Rules bridge delivery goal

[RB1–2](https://github.com/Drakosfire/RulesIngestion/tree/main/mechanical_definitions) delivered the reviewed companion definition and PHB Fey example. RB3–5 brought the pinned action to Combat. Keep a second summon and another system as separate portability tests.

### Companion delivery goal · C1 and C2 shipped

The standard Tracker supports companions in standalone and Play encounters. Any top-level combatant can control creatures. Save a one-level controller link separately from group membership and summon duration. Preserve flat encounters, recovery, and independent combatant identity.

- **C1.** Add a named companion from a row, create several copies, or attach an existing participant including a creature added through the statblock picker. Collapse compact sub-rows. Edit HP, conditions and notes independently. Duplicate, detach or dismiss without changing siblings.
- **C2.** Default to consecutive real turns after the controller. Allow independent initiative with a controller reference. Preserve order through sorting and manual moves. Reveal the active companion, resolve its own checks and survive controller defeat. Ending a linked summon queues GM review without deleting creatures.
- **Exit.** Verify a summoned ally, a second companion and a batch of enemy minions. Check save, reload, turn boundaries, linked dismissal and independent removal. Review the release and test signed in using disposable data only.
- **Later · C3.** Persistent character associations, automatic preparation and reuse across sessions remain in #7678. Manual turn profiles, permissions, rule execution and permanent graph writes are outside this release.

**How to use it.** Right-click the controller or open its turn and HP editor, then choose **Add companion**. Use **Quick create** for 1–20 copies, **Find creature** for a saved or World creature, or **Attach existing** for a participant already present. Choose **Independent initiative** to place a creature separately and enter its score on the roster. Open the companion’s controller marker to change modes or detach. For a new summon, start the source effect first and choose **Summon duration**. Ending the effect offers a review. Dismiss only after resolving other active effects involving that creature.

**Release evidence.** [Contract #8206](https://github.com/Drakosfire/DungeonMindBuddy/pull/8206), [roster #8208](https://github.com/Drakosfire/DungeonMindBuddy/pull/8208) and [turns #8209](https://github.com/Drakosfire/DungeonMindBuddy/pull/8209) shipped together in [#8211](https://github.com/Drakosfire/DungeonMindBuddy/pull/8211). [Image](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50724596533) and [activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50724883181) confirmed 3538f329aef1. Use forward recovery after saving companion links.

Signed-in standalone verification covered six enemy avatars, distinct HP through reload, automatic reveal on turn entry, detachment through reload, an allied summon linked to concentration, explicit dismissal and an independent sprite retaining initiative 19. The disposable roster was restored at revision 40. Standard roster tests cover sorting, moving, attachment, controller defeat and a follower save. Live Play was not separately exercised. On the release head 102 focused server cases and 640 frontend cases passed, plus three mechanics display cases with the cold-load retry isolated. The broader local run lacked an assigned CI database for 48 setup cases.

### Fictional time in play

The [contract proposal](../Design/DESIGN-mechanical-fictional-time.md) adds mechanical positions under fictional time. Combat produces application, turn start, turn end and round end ticks locally. Subscriptions select recipients and required decisions. A saved revision records when the GM entered a correction. Its fictional interval records when the condition applied. The GM requests the projection separately from saving. On failure, retry without blocking play.

**Acceptance example** — During Caelynn's R7 turn, adding plain Grappled never blocks. A configured start save begun now previews her next start. A correction to the Hybrid's R4 turn checks recorded starts. Given R5–R7, assume still active acknowledges two historical checks and holds R7. Resolving an earlier escape removes later obligations. No automatic damage replay. [Delivery goal and performance budget](ROADMAP-combat-ongoing-effects.md#mechanical-time-delivery-goal).

## Older work and decisions

The [June plan](../Plans/PLAN-command-board-combat-statblock-generator-roadmap.md) is historical. Its domain, interactive roster and reusable viewer goals now live in the Tracker and shared sheets. Generator APIs, authoring and revision belong to the [statblock workbench](../Design/DESIGN-statblock-lifecycle-agentic-workbench.md). Inline reinforcement generation, terrain panels and automatic corpus promotion remain uncommitted ideas. The [September projection plan](ROADMAP-play-world-object-combat-projection.md) remains historical.

Open branches need a fresh comparison before reuse. [Quiet roster overlay #7607](https://github.com/Drakosfire/DungeonMindBuddy/pull/7607) overlaps shipped controls. [Optional proficiency #3668](https://github.com/Drakosfire/DungeonMindBuddy/pull/3668), [saved encounter attachments #4411](https://github.com/Drakosfire/DungeonMindBuddy/pull/4411) and [authored statblocks #4441](https://github.com/Drakosfire/DungeonMindBuddy/pull/4441) need owner disposition against current adoption, conversation and authoring paths. None is a prerequisite for MT1.

Update this page when a Combat capability lands. Identify the merge, serving commit and actual verification separately. Keep proposed work here until its acceptance evidence exists.

### RB3 · Character capability binding

Goal for December 21, 2026. Given a Combat sheet pin and authorized Players
reading, resolve a reviewed capability without a model or game-specific code.
Use the [Players projection](../Plans/ROADMAP-players.md#rb3--bind-accepted-capabilities)
and a digest-pinned RulesIngestion profile. Return source identity, typed
inputs with evidence, outstanding choices and specific gaps. Keep the result
read-only and scoped to this revision and accepted interpretation version.

Verify the private level-five case against the 2024 Summon Fey definition.
Expect attack +7, DC 15, proficiency +3, supported slot 3 and three unselected
moods. Exercise another rules vocabulary through the same path. Reject ambiguous
matches, stale revisions and conflicting evidence. RB4 owns preview, RB5 the
button, confirmation and encounter changes. No graph admission or spending.

### RB4 and RB5 · Summon from the pinned sheet

Deliver and deploy together. Reuse the document icon for pinned PCs. Open
the Players sheet beside the encounter or in its existing dialog. Summon Fey
opens name and mood controls directly with an optional statblock disclosure.
Use a replaceable provider pinned to reviewed RulesIngestion data until
graph admission. RB4 constructs the companion without a model. RB5 confirms
once into the existing draft, preserves turn selection and groups the ally
after the caster. Persist its reference and track concentration, duration,
zero HP and ending through existing effect and GM dismissal controls.

Verify a named summon, all moods, save and reload, turn order, end handling,
source drift and cancel. Preserve ordinary creature sheets. No automatic
slot spending, permanent World writes or generated statblock publication.

Implementation uses the [RulesIngestion card export](https://github.com/Drakosfire/RulesIngestion/pull/60).
The optional companion card is a bounded plain-text encounter reference,
never an authority for Players or World reads. Standard Save and recovery
preserve it. The creation effect uses 600 round boundaries. Zero HP ends the
link, and ending the effect queues the linked creature for GM review.
An explicit dismissal ends its own creation effect. Use forward repair once
cards have been saved because older readers reject the new field.

### RB6 and RB7 · Inspect every spell in place

Deliver one milestone through Players and both structured creature layouts.
RB6 preserves individual spell occurrences, group usage and source context.
RB7 relates each occurrence to a reviewed book and entry when evidence is
sufficient. Show printed facts or supplied text even if identification fails.
Disclose alternatives and unknown references. Never silently substitute a
different edition. Opening a spell makes no changes and calls no model.

Replace the separate summon button with the existing controls inside the
resolved spell. Only the authorized, pinned Combat sheet can confirm a cast.
Verify repeated grants, ambiguous references, missing sources, both creature
layouts, pinned identity and the working summon. Keep conversation available
when a sheet or source is unavailable. Deploy and verify signed in.

### Spellbook · Before RB8

Show effects before sheet metadata. Distinguish the three Misty Step grants
using verified source context. Label SRD comparisons, retain supplied text
and acknowledge missing descriptions. Use the shared Players spellbook, with
existing summon controls inside the entry. Verify inspection and cancellation
without changing the encounter.

RB8 delivered Sleep. SL1–SL3 established an offline reference. SL4 reproduced the reference from automatic SRD evidence. RB9–11 remain deferred as listed above.
A second summon and another ruleset remain required for portability.

### RB8 · Sleep and live resources

Start from a saved standard encounter and the accepted player revision.
Review eligible creatures, the supported slot, DC and concentration change.
Show only the supported casting level. Check one box per remaining slot or choose None left when setting an empty pool.
Commit the expenditure with initial Wisdom prompts in one save. Each failed
first save incapacitates until that target's next turn ends. A second failure
makes that target unconscious. Damage, waking, duration and concentration
loss remove the appropriate effects. The GM adjudicates range and immunity.
Hex follows separately. No new graph writes. After new state is saved use
forward repair, since earlier readers reject new draft fields.

### SL1 and SL2 · Can independent rules explain self-cancellation?

Current defect in RB8 — a caster who fails their own first save can remain
concentrating. The multi-target test in SummonAction.test.tsx preserves
that behavior. Keep this open until a separate runtime change verifies cleanup in Combat.

[Rules Ingestion](https://github.com/Drakosfire/RulesIngestion/blob/main/Docs/Roadmaps/ROADMAP-SRD-Rules-Ingestion.md)
owns the offline experiment. SL1 lifts source-backed relations from separate
2024 PHB entries and records what needed interpretation. SL2 resolves actor
identity, maintenance and condition ownership within one fictional time tick.
The simulator must distinguish ending maintenance from removing a condition
with a separately specified duration. Show both rulings if that link is open.

Check self-failure, another target failing, that target maintaining its own
effect, interruption of a summon, overlapping causes, removal without
restoring focus and referral to the GM for missing support. Preserve spent
slots and unrelated effects. Require the same behavior after renaming concepts.

Runtime integration needs separate review before changing saves, the turn modal,
undo or linked summons. No runtime inference or graph admission in SL1–SL2.

**SL1 and SL2 completed offline.** The [experiment results](https://github.com/Drakosfire/RulesIngestion/pull/65)
support ending the affected actor's maintenance, including self-interruption.
Seven scenarios passed again under renamed concepts. The grammar was fitted
to these passages. Early removal of a condition with its own deadline remains
unresolved in that PHB experiment. The SRD precedent below addresses this specific cast.

<a id="sl3-and-sl4"></a>
### SL3 and SL4 · Sleep execution and automatic recovery

**Start with the [SRD replay handoff](https://github.com/Drakosfire/RulesIngestion/blob/main/evals/semantic_lifting/srd_effects/README.md).**
It records the exact release, archive paths, audit, reproduction commands,
failed attempt, verified receipt and Precision L boundary. The directory
named PHB also holds the SRD. The PHB document index is a different input.

**SL3 complete offline** · [RulesIngestion #66](https://github.com/Drakosfire/RulesIngestion/pull/66)
interprets the reviewed SRD 5.2.1 candidate graph. All 14 fixed snapshots
matched again with anonymous concept IDs. For the original precedent see
`rules_graph/sleep-effects-replay-cases.json`, case
`self_target_breaks_concentration`, in `srd-gold-f262116c.zip`.

A failed save grants Incapacitated to the affected creature. Its own
concentration ends. If it maintains this cast, remove only this cast's
grants and cancel its repeats. Preserve independent sources and residual
Prone. A successful repeat ends the initial condition but leaves the
remaining spell lifecycle unspecified. Automatic success takes precedence
over voluntary failure. These are supplied-event development checks.

**SL4 complete offline for Sleep** · [Results and reproducible handoff](https://github.com/Drakosfire/RulesIngestion/blob/05b3491/evals/semantic_lifting/srd_effects/SL4.md).
Sleep alone seeded discovery from saved 3B proposals. The reviewer
abstained on priority. Composing the cited exception principle with
specific automatic success and general voluntary failure recovered
both decisions. The unchanged SL3 resolver matched 14/14 snapshots
and 14/14 renamed controls twice. Six prompt revisions make this a
development result. Test unfamiliar entries and conflicting scopes
before admission. Eligibility still comes from supplied events.

Precision L demonstrates retrieval of an entailed condition consequence.
Its saved questions do not establish direct Sleep execution.

**Live integration still open** · Preserve the slot already spent. Bind
grants to actor, cast and target IDs. Resolve consequences within one
fictional tick before advancing or asking for another save. Check remaining
prompts, undo, independent conditions and summon review. Neither research
milestone changes saved encounters or authorizes production execution.

### SL6 · Bounded dependency discovery and evidence selection

**Complete offline · no promotion.** [SL6 results and reproducible notes](https://github.com/Drakosfire/RulesIngestion/blob/main/evals/semantic_lifting/srd_effects/SL6-results.md).
After the 24-case comparison, printed references recovered 68/72 available
requirements on twelve reserves, up from 62. Both completed eight packets.
Unchanged lifting fell from 57 to 38 supported requirements out of 74.
Cross-class retrieval bypassed owner boundaries. Test compact delivery
with explicit ownership before considering another qualification.
Both panels are now closed. Preserve source, graph and execution holds.

[SL6 uncapped replay](https://github.com/Drakosfire/RulesIngestion/blob/0a2177a/evals/semantic_lifting/srd_effects/SL6-uncapped.md)
recovered all 58 rejected requirements. Preserve that control for SL7.

### SL7 · Reconcile source identity before lifting

**Milestone · Reviewing prior work changed the result.** At the user's
insistence, the team revisited 4F ownership research and 2M evidence
binding before changing models. Reconnecting both to existing 3B claims
raised Animal Friendship from 2/5 to 5/5 supported mechanics with the
same model, reasoning setting and lifting prompts.

**Animal Friendship passed offline. Broader admission remains held.**
[Findings and replay](https://github.com/Drakosfire/RulesIngestion/blob/main/evals/semantic_lifting/srd_effects/SL7-results.md).
Both page fragments and the scaling clause were already in 3B.
Provisional native paths recovered all five requirements with 15 valid
references and no invented consequences. The stress list delivered 72
claims instead of 2,477. No creature Actions or Animal Messenger leaked.
Across 36 exposed cases, sixteen evidence requirements returned and ten
were lost to ambiguous titles. On twelve, lifting rose from 57 to 64 of
74 with two unsupported consequences. Test role-specific resolution of
repeated titles and relevance of unique matches separately. Require new
blind qualification. No authority to execute or change saved encounters.

### Before extending rules automation

Read the [Goal 3 discovery record](https://github.com/Drakosfire/RulesIngestion/blob/53a2b036a5d5c3adf098dd4d3cfed3d331d5bbc3/evals/semantic_lifting/srd_effects/PRIOR-WORK.md)
before adding another model pass or evaluator. The archived SRD graph already
has Animal Friendship, Darkvision, Heroism and Hex replays. Some behavior
comes from handwritten code, caller facts or GM rulings. Preserve those
distinctions when comparing automatic construction. Buddy's live Sleep
definition is curated from the PHB. The SRD replay remains offline.
The original reconstruction capstone covers Sleep, Mira and compound
retrieval. It remains deferred pending the original acceptance decisions.

### SL11 · Casting sources verified offline

[Mira results and replay](https://github.com/Drakosfire/RulesIngestion/blob/main/evals/semantic_lifting/srd_effects/SL11-results.md)
matched all four development cases and 45 controls without new inference.
Sleep retained Wizard INT DC 13 and Magic Initiate WIS DC 11 together.
An invalid preparation left the feat available.
Combat should carry the chosen source and DC into resolution.
Limited to the level-one profile. Live binding, spending and promotion remain held.

### SL10 · Offline diagnostic complete, execution held

[Findings and replay](https://github.com/Drakosfire/RulesIngestion/blob/main/evals/semantic_lifting/srd_effects/SL10-results.md)
and [archive recovery](https://github.com/Drakosfire/RulesIngestion/blob/main/evals/semantic_lifting/srd_effects/PRIOR-WORK.md).
Native rows lifted mapped availability from 84 to 92 of 97 groups. Reviewed
L delivered 91 and automatic H delivered 64. All 28 losses had locations
after row recovery. Investigate selection, relationship direction and scope
before re-extracting. No new inference. Sleep preserved 14 cases using
cached extraction and composition. Mira's reviewed cases replayed but
automatic validation lacks typed bindings. The three spell packets retain
22/22 evidence requirements. Keep full Goal 3, promotion and execution
on hold. SL9a remains a screening result.

### SL9a · Extraction smoke complete

[Masked review and receipts](https://github.com/Drakosfire/RulesIngestion/blob/main/evals/semantic_lifting/srd_effects/SL9a-results.md)
cover 13 configurations on three spells, including Animal Friendship
twice. $4.9172 of $5 spent. 102 calls, two failed audits, two unfunded
audits. Five configurations completed all four trials safely. Terra low
was fastest among them and Luna high cheapest. Terra high lost the caster
damage rule in both audits. Check every citation span before scoring.

Proposed full comparison awaits approval. Carry Terra low, Luna high,
Sonnet high and DeepSeek Pro high alongside Flash without reasoning.
Helium also swept. Keep it in reserve. Validate spending enforcement and
preserve separate proposal and audit scores. No production promotion,
graph admission or Combat execution. SL7 remains the comparison control.

### SL8 · Resolve a repeated name by its role

**Darkvision passed offline. Animal Friendship regressed. Hold promotion.**
[SL8 findings and replay](https://github.com/Drakosfire/RulesIngestion/blob/main/evals/semantic_lifting/srd_effects/SL8-results.md).
Spell and sense resolved separately with 6/6 supported requirements.
All 233 previous evidence hits survived and all ten lost to repeated
titles returned. Twelve fresh role requests resolved correctly. On the
original twelve spells, extraction stayed at 64/74. Animal Friendship
retained all evidence but fell from 5/5 to 2/5 lifted. Preserve this
failure for fixed-packet lifting tests. No Combat or graph admission
changes. Lookup timing excludes casting, persistence and UI.
