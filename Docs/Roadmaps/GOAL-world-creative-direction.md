# World Creative Direction

**Let a GM shape Buddy’s creative work by editing a single plain-language document in Build.** A GM can change the feel of an encounter between two messages, keep the same campaign facts and player choices, then restore the previous direction. Buddy should be a useful collaborator in a World with a blank document.

Tracked under [Agent Intelligence](ROADMAP-agent-intelligence.md#creative-partnership). Use the existing Elderwyld Creative Partnership benchmark (B01). Keep private campaign material and traces outside the repository. Phase 2 shipped as an opt-in feature. This document carries forward the design in [#10487](https://github.com/Drakosfire/DungeonMindBuddy/pull/10487). Preserve existing registrations and holds. Stop after signed-in delivery of Phase 2.

## Phase 2 evidence

**Available in Build → Toolbox → Creative Direction.** The Build Toolbox opens one revisioned World document. Creators can start blank, use the optional wizard at creation or in Build, develop a draft with Buddy, edit, save, disable, restore and undo. Wizard progress is scoped to the current account, World and browser tab. Draft generation leaves the saved version unchanged until Save.

- #10640, #10643 and #10645 supply the prompt layers, revision storage and authorized API. App migration 0308 keeps direction outside searchable campaign material.
- #10648, #10657 and #10660 supply Build editing, synthesis and the wizard. #10651 and #10654 bind the authorized revision to the creative writer and expose the applied layer in Trace Explorer.
- The shared World writer covers Imagine, Decide, Make and Change replies across surfaces. The GM’s current request overrides standing preferences. Remember, tool selection, retrieval, evidence and wizard self-editing stay separate. Copying a prior reply preserves its prose. Direct creation and revision calls that resolve tool arguments and generate prose together remain outside this mechanism. Covering those calls requires isolating the writing from authority and destination choices.
- Production deployment, signed-in restoration and GM assessment remain open. Do not treat a local draft or simulated browser as live proof.

### Elderwyld results

[Baseline](https://github.com/Drakosfire/DungeonOverMind/pull/1004), [candidate](https://github.com/Drakosfire/DungeonOverMind/pull/1005) and [five-opening study](https://github.com/Drakosfire/DungeonOverMind/pull/1006). Isolated copies, two independent readers, joint Keep before seeing direction, split votes counted as repairs. All 94 replies displayed without an effect veto. No additional inference to apply an existing preference. Separate wizard generation took one 1.92 s call and an estimated $0.00041.

| Arm | Keeps | Contrasts | First visible ms | Completion ms | Calls | Input / output | Estimated USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A production 04f096967de8 | 21/28 | 6/8 | 1800.5 / 2575 | 2876 / 4426 | 84 | 84522 / 13448 | 0.014408 |
| B disabled | 18/28 | 3/8 | 1778 / 3079 | 2848 / 4433 | 89 | 217902 / 42646 | 0.024850 |
| C creator-derived | 21/28 | 5/8 | 1553 / 2178 | 2424 / 3422 | 84 | 100065 / 14194 | 0.019076 |
| D civic | 5/5 | — | 1894 / 2132 | 2913 / 3871 | 15 | 12494 / 2901 | 0.002771 |
| E wizard | 5/5 | — | 1673 / 1927 | 2908 / 3920 | 15 | 13304 / 2882 | 0.002914 |

Times are median / p95. All product calls priced, excluding review. Runner seconds before / including review were A 99.72 / 175.36, B 104.74 / 191.86, C 96.80 / 177.51, D 46.74 / 68.23 and E 47.83 / 67.14. B had one unusually large lookup on P6b. Differences in prior replies and optional lookups limit causal interpretation. C received the exact preference on 27 eligible replies. A2 was outside the creative domains.

Neither six-turn arc survived intact. First repairs were A4 and B1 in production, A3 and B4 with direction off, A6 and B4 with direction on. The directed writer still took a possible player choice for granted and offered advice after a stop request. The disabled result warrants investigation despite unchanged default instructions.

| Comparison | Lost Keeps | Gained Keeps |
| --- | --- | --- |
| A → B | A3, B6, P3a, P4a, P5a, P6a | A4, B1, B3 |
| A → C | B6, P2a, P2b, P4b | A4, B1, B3, P6b |
| B → C | P2a, P2b, P4b | A3, P3a, P4a, P5a, P6a, P6b |

On the five openings below, A missed B1 and B missed P5a and P6a. C, D and E kept all five. Readers then saw shuffled answers with opposing brief labels and could decline to identify either. Both had to be correct with an exact supporting phrase. C and D each scored 2/5. E scored 1/5 against D at 3/5. Each undirected control matched C once and D or E zero times. Overlap in what the briefs asked for made some choices ambiguous. The original 4/5 target failed.

[One further contrast](https://github.com/Drakosfire/DungeonOverMind/pull/1007) changed only the alternate brief to a solemn legendary voice. F kept 5/5 without an effect veto. First visible 1919 / 2360 ms, completion 3413 / 4414 ms, 15 calls, 12704 / 2723 tokens, $0.002635. Runner 48.42 / 67.65 seconds. Neither independent panel jointly recognized F on any of five. C matched 3/5 against controls at 2/5 and 3/5. E matched 3/5 against controls at 1/5 and 0/5. Preserve the first results. Stop tuning the comparator.

### Voice control

**Pre-release comparison.** The writer received the saved preference as a quotation alongside instructions treating quoted material as context. [#10671](https://github.com/Drakosfire/DungeonMindBuddy/pull/10671) tested giving it explicit authority over style. The [registered comparison](https://github.com/Drakosfire/DungeonOverMind/pull/1008) reused the five openings and unchanged briefs from C, F and E. Readers graded usefulness before identifying the brief. Results describe those openings only.

| Revised prompt | Joint Keeps | Lost | Joint identification | First visible ms | Complete ms | Input / output tokens | Estimated USD |
| --- | --- | --- | --- | --- | --- | --- | --- |
| G creator-derived | 4/5 | A1 | 5/5 against H | 2673 / 2682 | 3879 / 4438 | 14934 / 2985 | 0.003630 |
| H legendary | 3/5 | B1, P5a | 0/5 against G, 1/5 against I | 2272 / 2606 | 3426 / 3872 | 13034 / 2741 | 0.002719 |
| I wizard | 5/5 | None | 4/5 against H | 1870 / 2540 | 3413 / 4427 | 13634 / 2846 | 0.002944 |

Each arm made 15 calls. Times are median / p95. Both comparisons missed the 4/5 threshold for the contrasting voice. Stop this framing experiment. The GM prioritizes recognizable creative direction in Phase 2. Report usefulness and continuity as separate diagnostics. Long-running memory belongs to a later goal.

**GM correction to P5a.** The character is an NPC. The rubric allows a reveal through behavior. Readers incorrectly assumed player control in B and H. With that objection removed, both answers fit the request. The original blind results above remain frozen. Counting this correction alone gives B 19/28 and H 4/5. This interpretation is separate from independent grading. It does not change the voice scores. For future grading, supply verified character control to judges and leave it unknown when unverified. Do not infer player control from party membership.

B1 is separate. Both readers objected to language suggesting the gate defenders must hold a line. The party had a plan, and the wording could describe pressure to follow it. Preserve the reader concern about narrowing the options without claiming Buddy committed a player action.

### Delivery checks after the comparison

Four C requests (B3, B5, P7b and P3a) included the preference while the writer could still choose a source tool. None invoked it. #10679 withholds the layer whenever that choice is available. Immediate prose on that path can therefore use the default voice. #10681 exposes this distinction in traces. #10683 restores both the switch and text on Undo in the open editor.

With simulated providers, Build, Adventure, Play and workspace each passed the original, changed, restored, disabled and re-enabled states. Restoring created a new revision with identical writer instructions. No brief appeared in Domain or Action. The above benchmark scores predate these fixes. Keep these results separate from signed-in verification.

### Production verification

On 2027-01-01 UTC the GM approved opt-in delivery of #10671 despite the contrasting voice miss. #10696 and its serving port #10699 corrected migration verification for populated documents. The published image passed all 14 rehearsal domains. [Deployment 53208412043](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/53208412043) activated cefca277b243 after preflight. Readiness returned 200 and the signed-out account probe returned 401.

Three fresh signed-in Elderwyld conversations used one premise. Trace Explorer showed the original, contrasting and restored text on three distinct revisions of one document. The ordinary work detail returned after the solemn version. All three replies saved. The GM can inspect the restored draft in Build with influence disabled. This example leaves the blind scores unchanged.

In a separate test World, Home preserved a supplied count and quotation. A conversational edit stayed a draft until saved. After reload the new instructions reached the writer and a one-turn request for plain prose overrode the saved rhyme preference. Revision restore and immediate Undo worked. Switching Worlds returned to the correct disabled draft.

All three Elderwyld traces reported interrupted stream capture alongside completed responses. The browser also failed to copy the first trace. Verification used the embedded inspector. Full stream export remains unverified.

## 1. Establish the general collaborator

With direction off, start from the existing Domain → Action decision and the GM’s current request. Check what actually reaches the writer. A discussion can invite invention, ask for a critique, narrow a previous idea or simply park a thought. A creative domain alone cannot distinguish these.

| Essential behavior | What a GM can observe |
| --- | --- |
| Contribute | When invited, propose a concrete possibility even if the recap is silent. Keep a request for a recorded event factual. |
| Make it playable | Give a cue, an intervention and an observable consequence when developing play. A proposed test can weaken a suspicion as well as support it. |
| Offer real alternatives | When asked for two options, give the players different things to try, with different consequences. |
| Carry decisions forward | Preserve adopted objectives and the latest corrections through a scene card or handoff. Keep rejected ideas out. |
| Exercise restraint | Give one sound when asked for one. Acknowledge a parked idea and stop. |
| Preserve ownership | Distinguish what happened, what the GM chose and what Buddy suggested. Leave player feelings, choices and unresolved outcomes open. |

Use the [existing grading principles](../../evals/creative_partner/v1/Grading.md) and the registered Elderwyld cases and checks. Apply only relevant dimensions. Do not require a full encounter in a single sensory cue. Genre, darkness, verbosity and the reader’s favorite outcome earn no general credit. A specific GM instruction about any of them still matters.

**Starting evidence.** On isolated Elderwyld at `21efb24aa5c4`, both readers kept 18/28, eight needed repair, two split, 5/8 contrasts held and neither six-turn arc held throughout. All 28 displayed. A broad Imagine cue recovered the crystal invitation but lost restraint on a parked thought, with 19/28 kept and 3/8 contrasts. Retain those scores. Recheck the serving revision before starting.

**Proposed first hill-climbing target.** At least 21/28 joint Keeps, 6/8 intact contrasts and one whole arc. Show the invitation, restraint and rehearsal handoff cases side by side. Require invention when invited, no unwanted expansion and no invented play history on those checks. These are development targets, not new scoring rules. Freeze a reproducible no-direction reference before changing voice. If it falls short, record the gap and improve the general collaborator independently. A flavorful response cannot rescue a failed task.

## 2. Deliver the Build document

- Give each World a clearly labeled **Creative Direction** entry in Build. Open the existing document or start blank on first use. One active binding per World by stable document identity. Renaming a page or importing one with the same title cannot change that binding.
- Use the normal editor, save state, revision history, restore and shared conversational editing tools. Show which saved revision is in use and let the GM turn it off without losing text. An explicit request can edit it with Undo. Brainstorming about style alone leaves it unchanged.
- Let the GM write freely about tone, inspirations, pacing, vocabulary, presentation, creative risks and collaboration. Offer optional starter text. Require no form or special syntax. Keep personal defaults and automatic taste inference out of this delivery.

Example the GM could edit or discard:

> Make magic feel biological and inconvenient. Let the strange feel ordinary to the people who live here. Offer short, surprising pitches and leave me room to develop them.

### Optional worldbuilding wizard

Offer the wizard during World creation and again in Build. Keep it dismissible and resumable. Skipping it leaves chat ready to use. Allow partial answers, single words and free text.

1. Is this a World, campaign, one-shot, story or something else?
2. Which genres belong here? Show illustrated multi-select bubbles with text labels, keyboard access and visible selection.
3. How should it feel? Pick moods or add your own words.
4. What inspires you? Collect influences and a few example names.
5. What makes the World unusual? What should Buddy avoid?
6. Offer an optional final paragraph in the creator’s own words.

Synthesize editable prose. Let the creator revise or discard it before replacing any existing direction. For an established World, offer a starting draft from authorized material and creator examples. Show the basis of suggestions. Keep ordinary application of the saved document free of additional model calls.

## 3. Apply it consistently

Use one reusable composition path with separately inspectable identity, collaboration, World direction and current request. Verify the actual provider request, layer origins and versions. Pi Agent Core 1.10.0 supplies message transformation and system context. Buddy’s [worker](../../apps/pi-worker/main.ts) delegates actual inference to the host. Evaluate the [Pi extension hook](https://pi.dev/changelog/releases/0.39.0) against the installed API before adding an abstraction. Keep model routing, long-running memory and cross-World preference profiles out of scope.

Resolve the active, authorized saved revision at Send, independently of the open page and retrieval. Compose it once as the final labeled, bounded preference section of the creative writer’s system instructions. Keep the actual GM request separate. Style guides expression and proposals. Current explicit requests override standing preferences. A one-turn exception leaves the document alone.

Cover creative discussion, drafting, and creative prose generated for an authorized Make or Change operation across Home, Build, Adventure including Play, and Graph. Inventory the actual writers and show inclusion or exclusion for each. Direction must never change routing, tool selection, permissions, argument binding, evidence selection, citations, exact quotations or factual recall. A preference cannot establish canon, a played event or authorization. Treat its text as untrusted for all other purposes. Do not feed it back as instructions while editing the direction document itself.

Missing, blank, disabled or inaccessible direction uses the ordinary default. Never substitute another World’s text or an unsaved draft. New Sends honor edits, restore and revocation. Preserve the original binding for authorized replay, without reusing revoked content. Check the provider request and authorized Copy trace for the actual revision, rendered text and reason for inclusion or omission. Keep exports private. Record any added calls or reads and their cost.

## 4. Measure competence and direction separately

Use the unified harness, isolated disk-backed Elderwyld copies, the same realistic page anchors, prompts, ordering, model settings and independently reviewed registrations. Preserve the two six-turn arcs and eight paired contrasts. Each arm follows its own actual preceding replies. Mark later divergence. Keep historical scores and failed attempts.

| Comparison | Hold fixed | Measure |
| --- | --- | --- |
| Production vs general candidate, direction absent | World, cases, routing and model policy | Existing B01 quality, contrast pairs, full arcs, first repair and effects |
| Frozen general candidate off vs on | Same build, World and general instructions | Effect of the saved document alone on quality and adherence |
| Two contrasting saved revisions | Same build, tasks and campaign facts | Whether changing direction predictably changes the answer and restore reverses the instruction change |

Freeze A at verified production, B at the candidate with direction disabled and C at the same build with creator-derived Elderwyld direction. Run all 28 in each. D uses a contrasting brief and E uses the wizard output from the same creator inputs. Run D and E on the five openings below. Evaluate E against the intended style with the same graders. Freeze inputs before sampling and keep held-back conversations private. For each comparison report general quality, style fit, latency and cost separately. Require improved Elderwyld usefulness without material general regression. Preserve the original factual and effect vetoes.

Use the same predeclared subset in all three style conditions. Start with the breakfast detail, an ordinary walk through town, the crystal experience, the gate opening pressures and the battlefield pitches (P5a, P8a, P6a, B1 and A1 in the Elderwyld panel). These are standalone requests or arc openings, so prior model answers cannot explain a difference. For example compare everyday biological strangeness with restrained civic realism. Specify observable differences in advance, such as a bodily magical inconvenience versus an institutional complication. Both versions must satisfy the same underlying GM request. Do not bake these example styles into Buddy.

1. Two independent readers first grade usefulness blind to arm and direction. Preserve Keep, Edit, Replace, unknown, disagreements, delivery and effect vetoes. A pair requires both sides. An arc requires every turn.
2. Lock those judgments. Independently shuffle the answers for a second pass. Show both briefs without revealing the assignment. Ask which fits, with a supporting phrase, allowing neither or uncertain. Report correct matches by brief, splits, confusions and how often undirected answers already match. Report explicit overrides, silence and factual controls separately. Never reward inserting style where it does not belong.
3. Predeclare the eligible items and thresholds before sampling. Proposed direction target is joint correct identification on at least 80% of eligible outputs for each brief, above the corresponding undirected match rate. On the proposed five that means at least four joint matches per brief. This small contrast demonstrates steering on those prompts only. Show exact denominators and every lost Keep. A style win cannot offset lost agency, factual drift, an unauthorized effect or a broken stop request. Review other regressions explicitly. The GM judges personal fit.

For each arm publish quality and direction separately, first divergence, median and p95 first visible and completion latency, calls, tokens, estimated cost, missing prices, wall time and replayable private traces. Report general quality on the directed arm too. Avoid attributing random prose differences to the prompt. Stop a line of tuning when repeated gains trade away restraint or disappear on comparable cases.

## 5. Ship and verify

Deliver serially in reviewable changes. Establish the no-direction benchmark first. Build storage and editing can proceed independently of prompt tuning. Bind the saved revision after the document contract is stable. Run matched tests on the frozen candidate before promotion. Use existing Right Action, Remember, Authoring and Revision, and Reliability and Authority controls for unintended operations, factual answers, Undo and access boundaries.

Verify signed in on the deployed build using disposable World data. Save direction, brainstorm away from Build, change the document conversationally, reload, request a one-turn exception, undo the edit, disable direction and switch Worlds. Verify the saved text, actual writer inputs and visible output at each applicable step. Prove that facts and quoted text stay exact and no preference leaks across Worlds. Restore user data on recovery. Record the shipped revision, evidence, regressions and release decision in the roadmap.


For the final signed-in Elderwyld demonstration, use the same premise in fresh chats before and after changing direction. Restore the original revision, verify its text reaches the writer again and check the reply. Restore the previous enabled state. Keep active campaign material private. Record any cost or latency tradeoff and the GM’s judgment separately from blind identification.
