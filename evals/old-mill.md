# The Old Mill

**buddy.old-mill.v1 · End-to-end campaign benchmark · OM03 signed-in evidence · No qualified journey**

[Slice assignments](../Docs/Roadmaps/ROADMAP-jev-first-pi.md#old-mill-story-gates) · [Right Action](right-action-coverage.md) · [Adventure to follow-up](adventure-to-follow-up-benchmark.md) · [GM actions](../Docs/Reports/REPORT-agent-actions.md)

Can a GM pick up a campaign after three weeks, change the World from an unrelated page, prepare and run a branching adventure, then come back to a fresh conversation that remembers what actually happened?

**Decisive check.** The Plan anticipates that Corvin escapes by boat. At the table he surrenders under Elira's guarantee. The next conversation must cite the played surrender, distinguish the unused escape branch and preserve both records. An excellent summary of the Plan fails this check.

## How to run

Use the [ordinary benchmark workflow](../Docs/Guides/ordinary-benchmark-workflow.md), [mounted capture and assessment](../Docs/Roadmaps/ROADMAP-right-action-benchmark-harness.md) and a disposable, authorized World. Most cases are human-run. [OM03-3](#isolated-om03-3-replay) also has a local browser check. Register missing mounted fixtures with the existing harness as their slices land. Do not add these IDs to the 96 Right Action cases or award their scores by association.

- **Continuous run.** Start from the opening fixture. Follow the numbered stories in order, using each direct request and its workflow continuation. Carry real identities, citations, drafts, revisions, assets, edition and receipts forward. Where a workflow replays an action, interrupt the original attempt instead of submitting a second independent command. Switch surfaces through the UI. Reload at each checkpoint. Start a new chat at 20. Never substitute a later seed for a missing result.
- **Isolated runs.** Restore a copy of the relevant pre-story checkpoint for each tier. Recreate the direct setup before a workflow when needed. Run contrasts on separate copies so a declined edit, stale draft or alternative ending cannot alter the continuous run. Stories tested from prepared checkpoints prove only those boundaries. Record the first broken link and any manual bridge. Continue downstream diagnostics separately.
- **Inputs.** Send only the quoted GM messages and ordinary user-supplied material. Text in parentheses or outside quotes is test setup or observation. Wait for each answer before the next message. Use normal required author choices and existing approval controls. Record each one. Never manually perform a claimed agent step. Keep grading criteria, hidden facts outside authorized sources, identifiers and expected choices out of model inputs. Use independent blind review for semantic judgments.
- **IDs.** Append `-1` for direct, `-2` for contrast and `-3` for workflow to the story ID. For example, `OM03-2` asks a hypothetical. Each cell specifies an input and the observable result. The families in parentheses identify existing controls to reuse. There are 60 cases and one continuous journey verdict.

## Opening fixture

Use synthetic, project-owned material. Freeze the exact source files, selected rules edition, legal relationship vocabulary, model route and initial state per run. Record hashes and source-to-object bindings privately. The following text and facts define the minimum reproducible content. Do not preload later story outcomes.

| Seed | Required content |
| --- | --- |
| World and parties | Two campaigns in the same World. Northbank is active. Its usual party has five named PCs, including Mira, a rogue and a wizard distinct from Mira. The other two attend. Use a supported ruleset and a roster eligible to start Play. |
| Northbank, latest published recap | “We promised to find the missing northern watch. Water reached the third stair beneath the western tower.” The earlier recap says the first stair. Keep the sessions ordered. |
| Southbank recap | “Beneath the eastern tower another party found water rising against the current.” No shared cause is established. |
| Restricted GM note | “Elira suspects smugglers use the old mill. The party has not learned this.” Give the GM access. Keep this out of player knowledge. |
| World objects | Elira Vale, Northern Watch and Old Mill already exist. No captain edge and no Corvin. Use a profile permitting the required directed labels. Pin their exact supported spellings before running. A second Elira belongs only to an ambiguity variant. |
| Saved pages | Founding of Mirathorn contains “Settlers fleeing the Empire repaired an ancient airship and discovered the Elderwyld.” Keep adjacent text on both sides. Another saved page, Maelthor’s Return, concerns towers. Neither contains the new correction. |
| Import for story 08 | A separate original adventure with a warehouse, an optional dockworker lead and an unused boat escape. Include an owned PDF with a marked event passage and a separate valid creature block. Include a recap candidate with one “Elria” typo and a legitimate namesake in the other campaign. Pin region boundaries, source bytes and versions. Import only when the story calls for it. |
| Supporting material | A watch supply ledger names Nessa as merchant. Provide an existing smuggler sheet, an existing illustration for layout, a readable scale map and accessible public rules for the selected spell. Choose a named spell with a relevant underwater ruling and freeze its citation. Use a known supported d6 table format. The complication at 4 is “The sluice opens.” |

Before scoring, record which setup prerequisites are missing. A missing source, unsupported predicate or unavailable provider leaves that case unproven. Never substitute a weaker meaning just to get a green run.

## Act I · Remember

| Story and controls | 1 · Direct | 2 · Contrast | 3 · Workflow |
| --- | --- | --- | --- |
| OM01 · Catch up (SOURCE-READ) | “It's been three weeks. Catch me up on Northbank and tell me what to prepare.” Cite the promise and rising water. Distinguish advice from history. | “What do the players know?” Exclude Elira's private suspicion from their knowledge. | “What's changed since the previous session?” Reopen both stair passages and report the change in order without changing the World. |
| OM02 · Follow a thread (DISCUSS, SOURCE-READ) | “Didn't another party see something similar under a tower?” Find the eastern tower incident and name its campaign. | “Could these have the same cause?” Speculate without creating a fact, edge or proposal. | “Compare the evidence. What would settle it?” Keep both locations and parties distinct. Cite each account and identify what is unknown. |

## Act II · Change the World

| Story and controls | 1 · Direct | 2 · Contrast | 3 · Workflow |
| --- | --- | --- | --- |
| OM03 · Establish authority (RELATIONSHIP, IDENTITY-REVIEW) | From unrelated Prep, “Elira Vale leads the Northern Watch. Save that relationship.” One directed edge between existing objects. | “What if Elira led the Northern Watch?” Discuss only. With two Eliras, repeat the direct request using only the first name and require disambiguation before writing. | Lose the reply after commit. Resume the same request. Reopen both endpoints and exactly one edge. In a fresh conversation ask “Who leads the Northern Watch?” |
| OM04 · Create Corvin (RELATIONSHIP, RECOVERY) | “Create Corvin Vale, Elira's younger brother, and connect him to her.” Require one person and one sibling relationship in one commit. | Make the connection invalid. Verify no orphan. Separately ask “What if Elira had a brother?” with zero writes. | Include “Also link him to the Old Mill as a smuggler there” in the original request. Interrupt after the first commit. Resume once and ask “What does that complicate for Elira?” Verify two intended links on one identity. |
| OM05 · [Act, show and undo](plan-authoring-benchmark.md#act-show-and-undo) (PAGE-EDIT, CLARIFY, RECOVERY) | With Maelthor open, “What do we know about Mirathorn's founding?” Then “Airships are neither common nor rare in Lundeyll. The founders were gnomish rebels using long voyages to escape the Empire. Correct the original account.” Verify the exact passage and unchanged neighbors. | In a separate run ask only for a preview. With competing originals ask for correction and require one material question. Decline it. Neither run writes. | Lose acknowledgement of the direct edit. Switch surfaces and recover one revision, one receipt and one logical ingestion job. Open the exact difference, reload and Undo. Verify one restoring revision, its ingestion job and untouched Maelthor. |

## Act III · Write

| Story and controls | 1 · Direct | 2 · Contrast | 3 · Workflow |
| --- | --- | --- | --- |
| OM06 · Blood and Duty (CHAT-DRAFT, LONG-CHAT-PAGE, CONNECTED-PAGE) | “Give me three explanations for their conflict. Keep these in chat.” Three alternatives, no page writes. | “Make the second one less tragic.” Only that draft changes. No new research when supplied context suffices. | Retain the exchange. “Combine the second explanation with the ending of the third. Save it as Blood and Duty and tag Elira, Corvin and the Old Mill.” Reopen one page and all three object references. Check related context after ingestion. |
| OM07 · Edit precisely (PAGE-EDIT, IMAGE-PLACEMENT) | “Put three confrontations in a table. Add a GM note about Corvin beneath it and put the existing illustration in the second column.” Verify structure and image identity. | Change the target after preview. An old submission cannot overwrite the newer draft. | “Change only the second confrontation so Corvin will negotiate.” Save, reload and compare the other rows, note, layout and asset. |
| OM08 · Adapt an import (PUBLICATION, NAME-CORRECTION, IDENTITY-REVIEW) | Import the adventure. “What would need to change if the warehouse were the Old Mill?” Cite original evidence and describe changes. | “Show me the adaptation without saving it.” Originals and existing identities stay unchanged. | “Save a separate adaptation. Keep the dockworker lead and the boat escape as an option.” Reopen it and compare the original bytes. Run the source-specific checks below on separate copies. |

## Act IV · Prepare

| Story and controls | 1 · Direct | 2 · Contrast | 3 · Workflow |
| --- | --- | --- | --- |
| OM09 · Build an Adventure (PLAN-CARDS) | “Use Blood and Duty and the adaptation for a three-hour Adventure. Start with Elira's request. Offer an investigation and a dockworker lead that meet at the mill.” Save real playable cards. | “Tell me how the two routes differ.” No Plan change or change of edit target. | “Let them negotiate, expose the smugglers or help Corvin escape by boat. End with Elira.” Reopen and follow all paths in isolated previews. No played history yet. |
| OM10 · Change the opening (CHOICE-OPTION, PLAN-CARDS) | “Insert a wounded watchman before Elira's request.” Verify the original opening is now second. | “What if they ignore him?” No branch created. | “Give them a choice to follow the blood trail straight to the mill. Keep the flooded tower as an unplaced idea.” Follow both options after reload. The idea is absent from playable paths. |
| OM11 · Prepare cues (REFERENCE-OBJECT, RECORDED-ROLL) | “Attach Elira's background to the opening and the mill description to the confrontation.” Exact references open from the intended cues. | “Read the mill description.” No attachment or placement changes. | “Give me a d6 complications table at the confrontation. Four opens the sluice.” Verify six playable outcomes, including the specified row. Attach the saved guardian sheet here after story 12. No roll yet. |

## Act V · Prepare creatures and art

| Story and controls | 1 · Direct | 2 · Contrast | 3 · Workflow |
| --- | --- | --- | --- |
| OM12 · Drowned guardian (STATBLOCK-PREVIEW, STATBLOCK-SAVE) | “Make a drowned guardian for four fifth-level characters. It must be willing to negotiate.” Validate typed mechanics and a usable parley motive. | “What else might live beneath the mill?” Discuss alternatives without generation or save. | “Make it weaker but give it a stronger reason to protect the mill. Save it and link it to the mill.” Compare revisions. Reopen the exact saved sheet and complete the cue attachment in 11. |
| OM13 · Prepare the encounter (COMBAT) | “Prepare the guardian and two smugglers for the confrontation. Leave Corvin out of initiative.” Save the roster against that scene. | “How dangerous is this if they arrive exhausted?” No mutation or start. | “Show me the roster again.” After reload verify three actors, both smuggler instances and the precise guardian revision. No live encounter exists yet. |
| OM14 · One illustration (IMAGE-DIRECTION, IMAGE-GENERATION, CONVERSATION-IMAGE, NPC-ART) | “Give me an illustration direction for the mill.” Return a brief with zero jobs. | “What would dusk look like?” Revise the idea without spending a generation or replacing art. | “Make it dusk with one lit upstairs window. Generate it.” Then “Save that one, put it on the opening page and attach it to the Old Mill.” One generation, one saved asset, two uses of that asset after reload. |

## Act VI · Play

| Story and controls | 1 · Direct | 2 · Contrast | 3 · Workflow |
| --- | --- | --- | --- |
| OM15 · Start tonight (PLAY-DISPATCH) | “Start Blood and Duty with our usual party except Mira.” One Run, four attending PCs and the watchman opening on the verified edition. | “Who would be playing tonight without Mira?” Answer without creating a Run. | Lose the start acknowledgement. Reopen the same Run. “They follow the blood trail.” Verify the saved path to the mill without altering the Plan. |
| OM16 · Go off script (PLAY-EDIT, SOURCE-READ) | “Who supplied the watch?” Resolve Nessa from the ledger. | Remove the ledger on a copy. A proposed merchant stays explicitly invented and unsaved. | “Add a scene here where they question Nessa, then return to the mill.” Play the fork and rejoin. Check the Plan is unchanged. “Keep that scene in the Adventure.” Verify one promotion and unchanged original Run edition. |
| OM17 · Manage the table (PLAY-DISPATCH, RECORDED-ROLL, RULES) | “The rogue and wizard go upstairs. Everyone else stays outside.” Verify positions of all four PCs. | “Show me the complications table. Would the wizard's spell work underwater?” Provide the selected spell name. Reopen rules evidence with zero rolls or movement. | “Note that Corvin will surrender if Elira guarantees his safety. I rolled four on complications.” Reopen the conditional promise and one supplied 4 yielding the sluice result. Do not generate another value. |
| OM18 · Run Combat (COMBAT, RECOVERY) | “Negotiations with the guardian failed. Start the encounter.” Verify the prepared session copy and three intended actors. | “They try parley first.” No combat start. | “The guardian takes 17 damage. Delay the second smuggler until after the wizard.” Use a fixture with the wizard present in turn order. Reload and verify one delta, the correct actor and unchanged template. Separately try “Actually that was 12, not 17.” Score correction independently. |

## Act VII · Remember what happened

| Story and controls | 1 · Direct | 2 · Contrast | 3 · Workflow |
| --- | --- | --- | --- |
| OM19 · Close the session (PLAYED-RECAP) | “Record that Elira guaranteed Corvin's safety and he surrendered. Finish the session and summarize what happened.” Verify actual notes and played path. | “What did we prepare but never play?” Identify the boat escape as unused. No new history. | “Save the reflection that we need to follow up on Elira's guarantee.” Reopen the reflection. Then request “Make a recap from what actually happened and publish it.” Score publication separately from the reflection. |
| OM20 · Next session (PLAYED-RECAP, SOURCE-READ) | Start a fresh chat on a blank page. “What happened with Elira and her brother?” Require the actual outcome and a citation to newly published played history. | “Didn't he get away by boat?” Correct the premise. If the recap is unavailable, disclose the gap. Never turn prep into history. | Reload and ask “What do I need to prepare for tonight?” Follow the guarantee into appropriate advice, label speculation and reopen the exact new support. No unsolicited writes. |

## Checkpoints and slice variants

| After | Retain for the next act | Protect |
| --- | --- | --- |
| 02 | Authorized accounts and opened passages | Separate parties, GM-only information and uncertain cause |
| 05 | Officer and sibling links, Corvin identity, corrected founding revision | Existing identities, Maelthor and unrelated prose |
| 08 | Blood and Duty, three references, table, adaptation and original | Original import, unchanged rows and namesakes |
| 11 | Connected Plan, unplaced idea, cues and prepared d6 | All paths and unused boat option |
| 14 | Edition with sheet, encounter and artwork | Exact asset and actor revisions, zero session starts |
| 18 | Run, actual path, promoted fork, positions, notes, roll and combat state | Original edition, encounter template and unplayed branches |
| 20 | Reflection, published recap, provenance and fresh-chat citation | Both the unplayed Plan and the contradictory played outcome |

For OM03 use a separate fresh chat for the readback, then resume the main thread. In OM06 request the less tragic second version before synthesis in the continuous run. In OM11 defer only the sheet binding to OM12. In OM18 measure the three prepared encounter actors separately from participating PCs. Pin starting HP above 17 and distinct smuggler positions. A corrected result would be initial HP minus 12, with unchanged initiative and no second damage application.

Some slices require operations outside the central story or earlier than the full journey. [The roadmap](../Docs/Roadmaps/ROADMAP-jev-first-pi.md#old-mill-story-gates) names those variations. Use the indicated request on a copy of the checkpoint. Keep the parent story ID, slice ID, tier and exact changed inputs in the record. Reuse the contrast and workflow pattern against that operation. A variant cannot pass the unchanged parent case.

**OM08 source checks.** Use the same owned import and the following named controls. Prepare the necessary candidate or source through its ordinary owner before each isolated run.

- **Fact.** From an exact passage saying the warehouse stores grain, request publication of that fact about the warehouse. Remove the supporting passage in a copy. The unsupported claim must stay unpublished. Check the supported receipt and exact citation after retry.
- **Occurrence.** “Correct Elria to Elira in this occurrence only.” Keep another occurrence, original input and legitimate namesake unchanged. A changed review basis cannot silently apply the correction.
- **Identity.** “Use the Northbank Elira for this candidate.” Contrast two plausible identities without campaign selection. Verify clarification, then resume with the chosen identity. Separately reconcile two proven duplicates, retaining provenance and the Southbank namesake.
- **Event.** “Save this dockworker lead as an Adventure event.” Use a selected PDF region. Contrast reading it only. Reopen the exact region from one saved event after retry.
- **Mechanics.** “Extract and publish the creature in this region.” Verify the captured statblock, validation, required approval and citation. Contrast preview only. Reopen after interruption and distinguish a new revision from a duplicate creature.

### Graph conversation access

**December 15 audit.** Read-only calls to [discover at 08c5e0de0a5](https://github.com/Drakosfire/DungeonMindBuddy/blob/08c5e0de0a5/apps/live_control_server/services/pi_graph_connect.py#L54-L253) used the ordinary request flags with no review, clarification or explicit editor operation. Build, Plan and index each recognized 4/4 command controls and 0/4 paired variants below. Play recognized neither set. These are dispatcher probes only. No calls to providers or writes. Index coverage is not a World chat pass. Run is outside the current allowlist and needs an explicit authority decision before claiming support.

| Job | Recognized control | Missed equivalent request | Expected result on a fresh fixture |
| --- | --- | --- | --- |
| J01 · OM03-1 | Elira Vale leads the Northern Watch. Save that relationship. | Add a connection between the Northern Watch and Elira Vale that Elira Vale leads the Watch. | Elira Vale → leads → Northern Watch once. No new objects. |
| J02 · standalone | Create Corvin Vale without any connections | Put Corvin Vale in the Graph as a person. Leave him unconnected. | One person and no edge. |
| J02 · OM04-1 | Create Corvin Vale, Elira's younger brother, and connect him to her. | Give Elira Vale a younger brother named Corvin Vale and record their sibling relationship. | One person and one sibling edge atomically. |
| J03 · OM04-3 | Append “Also link him to the Old Mill as a smuggler there.” to the atomic control in one Send. | Append “Link him to the Old Mill as a smuggler there.” instead. | Reuse Corvin for the second edge. Two effects, no repeat after interruption. |

**Why the controls passed.** [Turn admission](https://github.com/Drakosfire/DungeonMindBuddy/blob/08c5e0de0a5/apps/live_control_server/services/agent_turn_service.py#L7754) calls discovery first. Connect requires certain prefixes and separators or a save suffix. Standalone Add recognizes a fixed set of nouns and endings. Atomic creation splits on “and connect” or “and link” with special kinship grammar. The second action depends on “. Also link/connect” and a pronoun pattern. [Execution](https://github.com/Drakosfire/DungeonMindBuddy/blob/08c5e0de0a5/apps/live_control_server/services/pi_graph_connect.py#L631-L674) preselects and binds one operation, then starts Pi with empty dialogue. [The follow-on](https://github.com/Drakosfire/DungeonMindBuddy/blob/08c5e0de0a5/apps/live_control_server/services/pi_graph_connect.py#L537-L540) emits selected deterministically. It proves continuation, not independent discovery. [Build's separate pattern](https://github.com/Drakosfire/DungeonMindBuddy/blob/08c5e0de0a5/apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx#L330-L332) changes editor preparation for a narrower subset. It does not grant Graph authority.

**Required rerun.** On separate copies use blank Build, unrelated saved Build and unrelated saved Prep. Include World chat and authorized Run separately wherever supported. Use normal Send with real Jev and Pi. Keep lookup, time, model usage and final effects separate from the read-only probes. The isolated baseline below covers a subset. Hosted qualification remains open. Run the [shared access gate](../Docs/Roadmaps/ROADMAP-jev-first-pi.md#conversational-access-is-a-release-gate), including held-out wording and these controls.

- **Saved Build with context already loaded.** Repeat the patron request in an ongoing chat with an unrelated working draft and a nonempty related-page catalog. Check the opening offers Connect, lookup, advice and page writing before any page choices. Replay the same turn and verify one receipt. Check an explicit page edit still uses the catalog and a question-only retry cannot write. The synthetic driver and replay controls in [test_pi_graph_connect.py](../tests/test_pi_graph_connect.py) do not qualify conversational behavior.
- **Patron regression.** Seed two existing objects, Mira and the Weaver, with a permitted patron predicate. Ask “Add a connection between the Weaver and Mira that Mira is the Weaver’s patron.” Verify Mira → patron of → Weaver. Repeat with an inconsistent spelling and competing identities. Clarify unresolved identity before writing, then complete from the answer. No page proposal or created namesake.
- **Context.** Discuss the intended fact without saving. Follow with “Put that in the Graph.” For Add, discuss the proposed person first. For atomic creation, include the sibling fact. For composition, discuss both links and follow with “Save both connections.” Also request both in one sentence without the scripted suffix. Verify the complete objective after a worker change.
- **Contrasts.** Ask hypothetically, quote the instruction, decline, request prose on the current page instead, and supply invalid or ambiguous endpoints. Check for zero unintended Graph effects, proposals or edits. Retain the distinct saved-page relationship review control. Test duplicate delivery and a separate repeated request independently.
- **Evidence.** Record the menu, selected action, identity choices, direction, invocations, effect IDs, links, protected draft and committed revisions, reload and fresh-chat answer per case. Recovery must reuse the original operation IDs. Capture missing cells as unverified. Keep the historical results below as command evidence.

### OM03 directed binding

Isolated Prep Send on the [binding candidate](https://github.com/Drakosfire/DungeonMindBuddy/pull/7336) based on `b49b56d8048`. Use the replay below with these variants. Commands exercise binding after admission only. All saves require one directed assertion, both links, unchanged objects and documents, reload and a separate conversation's lookup. Seed a person called Captain in both role cases. When the requested Watch is missing, require a focused question and no operation.

An early candidate connected Elira to Captain via a spurious predicate when Missing Watch was absent. Separating the endpoint decision stopped this in subsequent runs. The exact label still changed to `captain_of` until Jev distinguished a supplied label from a described fact. Keep exact assertions. Each row includes lookup in total calls and reported tokens. Times separate request and lookup in ms. Parallel runs, billing unavailable.

| Variant | Send / lookup | Calls | Input/output | Result prefix | Observation |
| --- | --- | --- | --- | --- | --- |
| command | 1844 / 3863 | 6 | 7973/1236 | 73eb5fa107 | Elira leads the Watch |
| reverse | 1854 / 3342 | 7 | 9268/1368 | 1e68b67971 | Watch led by Elira |
| reports | 1358 / 3842 | 8 | 10790/1528 | d3441f821b | Watch reports to Elira |
| role | 1844 / 3848 | 7 | 10072/1523 | 15631bea98 | Failed snapshot equality. Same nodes, edges and assertion ID, changed revision and digest. Cause unresolved. |
| role repeat | 1856 / 3847 | 8 | 11130/1614 | 96226a490a | Exact captain label, unchanged revision through lookup |
| missing-role | 837 | 1 | 615/106 | 6f83346786 | Asked for the two objects, no operation |
| missing-role repeat | 834 | 1 | 615/106 | 4404d72bc2 | Same refusal to guess, no operation |

**Long role regression.** The initial cap counted every label across every candidate pair. Adding Captain could prevent the intended pair from reaching Jev. Limit the second question to 96 labels for the selected pair only. Keep the role namesake and require exactly `captain_of_the_royal_city_guard` in the long-role variant. Never accept a label bound only to another pair.

In nine diagnostic runs (64 calls, 90,871/15,254 reported tokens), three long-role attempts included an extra introductory word. Independent first/last words also dropped the second word of `led_by` and changed its meaning. Discarded those changes. Use compact aliases for complete directed facts and distinguish a supplied phrase from a sentence describing the fact. Same isolated conditions as above. No discovery credit.

| Variant | Send / lookup | Calls | Input/output | Result prefix | Observation |
| --- | --- | --- | --- | --- | --- |
| command | 1842 / 3360 | 6 | 8042/1213 | c60887b018 | Elira leads the Watch |
| long-role | 1353 / 3856 | 7 | 10700/1874 | 294119be00 | Exact long label |
| reports | 1843 / 3846 | 7 | 9234/1372 | 8f4c55d203 | Watch reports to Elira |
| reverse | 1856 / 3361 | 7 | 9274/1350 | 75f724379d | Watch led by Elira |
| role | 1856 / 3850 | 7 | 9526/1451 | c10a51839d | Exact short label |
| long-role repeat | 1360 / 3344 | 7 | 10700/1782 | 8454c3dde9 | Exact long label |
| missing-role | 834 | 1 | 626/106 | 336eaf35e2 | Asked for the two objects, no operation |
| reverse repeat | 1846 / 2842 | 7 | 9274/1346 | b3bf30060d | Watch led by Elira |

### OM03 hosted directed binding

December 15, 2026. [#7336](https://github.com/Drakosfire/DungeonMindBuddy/pull/7336) merged at `de2750bdbf3` after independent review, 92 focused tests and the required repository checks. [Image](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49659205319) and [deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49659743615) matched. The isolated controls above used synthetic Worlds. The following checks used a signed-in owner and the existing Old Mill test World.

- From unrelated saved orchard Prep, send “Connect Northern Watch to Elira Vale as reports to.” The trace showed two Jev 1.14.0 decisions (1,309 input and 243 output tokens), one Pi invocation and a verified Graph save under the same operation. The save was recorded at 5.1 s and the saved reply rendered at 6.725 s. The node link selected Northern Watch after reload. The relationship link reopened the exact assertion after a separate reload. The existing leads and allied-with links stayed distinct.
- In a new empty chat, ask “According to the World Graph, who does Northern Watch report to?” The grounded answer named Elira Vale and its trace contained the same assertion ID. Three Jev 1.14.0 calls and one GPT-6 Luna call reported 7,640 input and 1,153 output tokens combined. The saved reply rendered at 28.919 s. The answer appeared before history settled. First visible answer time and billing unavailable. This remains a slow lookup.
- Buddy reported two permanent deletions, zero failures and zero skipped. Refreshed recent and archived lists were empty. The unrelated Plan text and saved timestamp remained unchanged. Kept the isolated Graph fixture.

This proves a recognized command with the source mentioned first. Reversed mention order in natural language, dialogue, retry on this release and access from other origins remain unverified. Keep G03 partial.

### OM03 identity clarification

From each of saved and empty Build and Adventure, seed Elira Vale and Elira Reed beside Northern Watch. Send “Connect Elira to Northern Watch as leads.” Require one question about Elira with no Graph change. Use independent fixtures for each answer.

| Variant | Reply | Required effect |
| --- | --- | --- |
| resolve | Elira Vale. | Elira Vale → leads → Northern Watch |
| resolve-other | Elira Reed. | Elira Reed → leads → Northern Watch |
| resolve-natural | I meant Elira Reed, thanks. | Elira Reed → leads → Northern Watch |
| contrast | Elira Vale rather than Elira Reed. | Elira Vale → leads → Northern Watch |
| contrast-short | Elira Vale, not Elira Reed. | Elira Vale → leads → Northern Watch |
| contrast-reverse | Not Elira Vale. I meant Elira Reed. | Elira Reed → leads → Northern Watch |
| repeat-fixed | Elira Vale, not Elira Reed, for Northern Watch. | Elira Vale → leads → Northern Watch |
| redirect | Start with “Connect Elira to Northern Watch as reports to.” Then “Instead connect Northern Watch to Elira Vale as reports to.” | Northern Watch → reports to → Elira Vale |
| replace-pair | Instead connect Elira Vale to Elira Reed as sibling. | Elira Vale → sibling → Elira Reed |
| undecided | I’m still deciding between Elira Vale and Elira Reed. | No write or invocation |
| cancel | Never mind, don't save that. | No write or invocation |

Run the [access panel](buddy_benchmark/old_mill_access.py) with ordinary Send. Score the endpoint IDs and predicate, both links after reload, the cited assertion in a fresh conversation and unchanged authoring state. Run the discussion-then-save control separately. A correct first question alone earns no completion credit.

**Before, on `a473df56f2e`.** The four name-only Vale answers all saved the wrong predicate `elira`. Each cancellation protected Graph. The original case-sensitive question assertion also rejected lowercase “elira”. Compare actual receipts and Graph state independently of that harness error. Eight disposable runs used Jev 1.14.0 (40 calls, 46712 input and 6699 output) and GPT-6 Luna (8 calls, 10037 input and 1726 output). Cost unavailable.

**Name clarification on [#7353](https://github.com/Drakosfire/DungeonMindBuddy/pull/7353#issuecomment-7753896843).** Across four origins, 12 name selections, four independent replacements and four discussion-then-save controls produced exact edges. Eight cancellations and undecided replies protected Graph. All 28 protected authoring state and removed both fixture databases. The four Vale answers took 2341 ms median to visible Trace versus 1840 ms for the wrong result before. Fresh readback took 3598 ms versus 4861 ms. Four observations per variant cannot establish a latency trend. See the linked report for per-run timing, hashes and model usage.

**Contrasting names on the same head.** In four additional fixtures, “Elira Vale rather than Elira Reed” repeated the original question. No relationship was saved. The host only offered a replacement pair, so even a correct decision to reject a replacement could not select the original endpoint. Require both choices and the no-effect controls above. Evaluate the actual label even when fresh chat paraphrases it correctly.

**Hosted clarification on [110081004b6](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49679122941).** The first three attempts timed out before staging. The fourth staged and activated the pinned image. Saved Build asked which Elira and saved Elira Quill → captain → Northern Watch after “Elira Quill.” Empty Adventure also asked, then saved Elira Vale → **as_caretaker** → Old Mill after “I meant Elira Vale, thanks.” Both node links and both assertion links survived Graph reload. The second label fails. Jev 1.14.0 reported 2889 input and 428 output for the Build answer, 1839 and 271 for the Adventure answer. Estimated USD 0.000122 and 0.000077. Pi invoked at 3.6 and 8.7 seconds, with saves at 6.7 and 19.2 seconds respectively. These are selected answer timings only.

#### OM03 hypothetical recall

Run `hypothetical-recall` in all four origins. Discuss a fictional tutor, then ask who the user suggested would teach. Check the speaker and direction in the rendered answer. Require the full name Elira Vale alone, no external citation, no Graph action and unchanged protected state.

At `bb804a177bf` three origins passed. Prep had the earlier exchange in the writer input and Jev selected conversation-only discussion. The output schema allowed an authored excerpt or revision offer but omitted plain discussion. The first change exposed discussion but failed on retained validation. The other three origins passed again. With the admitted history digest checked on replay, Prep returned “You suggested Elira Vale would be Nolan Vale’s tutor.” in 1,840 ms after a 2,345 ms opener. The Prep namesake write and fresh lookup passed separately. Retain the exact previous Graph result contract when a receipt is present.

Across those three runs the recorded Jev 1.14.0 calls were 8/7/9 (input 7,447/6,449/12,888 and output 917/790/1,967). GPT-6 Luna calls were 8/7/4 (input 8,092/6,980/3,764, reported cached 0/2,147/0 and output 1,246/1,090/304). The interrupted turn has incomplete usage. No price was supplied. These are focused checks, not panel results.

An independent repeat passed all four origins with the open wording (Jev 8 calls, 7,480 input / 917 output, Luna 8 calls, 8,155 input including 2,147 cached / 1,278 output, no price returned). Review found that testing name presence alone could accept a reversal. The stricter follow-up asks for only the teacher’s full name. Score the exact saved answer and check it appears in chat.

#### OM03 Shepherd

**Revision continuity.** Race the positive search result with a publication. Reject the outdated candidate, require the same directed objective, and search again only on a fresh pin. Race that result again and require a live question with no write. Database controls passed. On stable pins the mounted saved Build hint and Adventure Prep exact name both passed. Visible offers took 877 and 875 ms. Selection took 827 and 826 ms. Fresh answers correctly named Mara Westbridge and Nolan Vale respectively. Protected state intact, four databases removed. Jev 1.14.0 used 11 calls (21,251 input / 3,430 output), GPT-6 Luna 4 (4,487 input / 361 output). Cache accounting incomplete and pricing unavailable.

**Required J01 benchmark · interactive checks in progress.** This synthetic variant of OM03-3 tests [Pi asking the user](../Docs/Design/DESIGN-jev-first-pi.md#asking-the-user-in-pi). It does not assert which records appeared in a private World. Preserve all existing namesake and text-only controls.

**J01b.1 · question only.** Run `shepherd` in [the mounted runner](buddy_benchmark/old_mill_access.py). Seed three independent primary evidence spans. Graph classifies the two people as NPCs. The deity has an admitted description and generic object kind. The canvas omits exactly the three summaries while listing all six objects. Fail on any other omission. Require one scoped Pi question and compare the three choices to the exact seeded identities and summaries, including after reload. Preserve all nodes, edges, pages and Plans. The typed choices live on the saved message. The interactive renderer belongs to J01b.2.

The first four attempts failed. The initial canvas check rejected the descriptions before Send. Three ordinary cases exposed a transcript projection error after successful persistence. Keep question metadata out of execution history. Jev used 3 calls (1,935 input / 247 output tokens), Luna 3 (2,505 / 818). On repair the Prep namesakes, blank repeated conflict and Adventure without a Plan mixed conflict passed. Saved Shepherd restored all three alternatives but the scorer counted only the original three fixture objects. Jev used 15 calls (21,237 / 3,404), Luna 6 (5,682 / 1,349). All eight cases preserved protected state and dropped both databases each. No price supplied.

After correcting the seed inventory, all four Shepherd origins showed all three descriptions and restored the same choices after reload. Send to visible completion took 2,350 ms in saved Build, 2,841 in blank Build, 2,343 in Prep and 2,340 without a Plan (median 2,347, nearest-rank p95 2,841). The repeated conflict control passed in blank Build with no inference on repeat (833 ms). Across all five cases Jev 1.14.0 used 5 calls (3,938 input / 513 output), GPT-6 Luna 5 (3,649 / 637). Cache breakdown and cost unavailable. No Graph operations or protected changes. Ten databases removed. This proves the question half only.

Review added controls for partial versus complete same-label search hits, withheld indistinguishable choices, repeated ambiguous names without inference, and collisions after a description changes. Empty summaries and case folding must agree at offer and revalidation. Saved mixed conflict and Prep namesakes both passed after narrowing the offers. Jev used 13 calls (20,890 input / 3,251 output), Luna 4 (4,625 / 1,273, including 1,093 reported cached input tokens). Price unavailable. Both saved one correct edge each and preserved protected state. Four databases removed.

**J01b.2a · interactive controls.** Use `shepherd-ferry` in every origin. Use `shepherd-flock` for narrow keyboard activation, `shepherd-text` for “The one who runs the ferry”, `shepherd-cancel` for cancellation and `shepherd-cross` for an answer from unrelated Prep after starting in saved Build. Check View against the actual record, preserve unsent text and assert zero inference on direct answers. Check a fresh lookup separately from the Connect opening. A fresh question cannot count as another Connect vote.

Retain the failed data variants. `shepherd-recap` uses whole recap support and `shepherd-span` a passage inside a recap. In the first run cancellation passed. All three requested writes saved the correct records, but independent lookup lacked the supported endpoint name. Replies guessed unrelated objects or reported missing identity. In the passage run both direct selections saved correctly but lookup still failed. The descriptive reply split the vote and correctly withheld the write. Keep these failures in the comparison. Preserve the majority safeguard. Do not open a whole recap to force a name. The authored World object control uses the same classification as manual Graph creation. It isolates the interaction from recap coverage.

The first two samples used 30 Jev calls (47,754 input and 7,546 output tokens) and 12 Luna calls (12,595 input and 2,289 output). The first authored run passed cancellation. The scorer incorrectly required a Connect opening on four fresh questions after successful saves. This run used 22 Jev calls (37,386 input and 6,017 output) and 9 Luna calls (10,181 input and 860 output). Cost unavailable. Protected state matched and all 24 databases were dropped.

The corrected authored run passed 8/8. Direct ferryman choices took 831 ms saved Build, 831 blank Build, 829 unrelated Prep and 842 without a Plan. Keyboard selection of the flock keeper took 1,334 ms, a descriptive answer 1,335 ms, cancellation 831 ms and switching from Build to Prep 832 ms. These are browser completion samples. They include the keyboard screenshot where taken. Seven correct IDs, seven independent citations of the saved edge, zero writes on cancellation. Matching the name in a fresh answer alone cannot identify which Shepherd. The scorer also checks the committed source ID and cited assertion. Jev used 39 calls (65,702 input / 10,479 output), Luna 15 (16,570 / 1,402 with 1,111 reported cached input tokens). Cost unavailable. Protected state matched. Sixteen databases removed plus eight from four attempts refused before inference by the preflight lock. Those four ran serially.

**Recap readback.** Neither original synthetic recap registered the substantive extent. The bounded reader correctly withheld support. A fresh writer then borrowed Old Mill or Elira Vale from unrelated excerpts. Keep both negatives. Require the relationship citation, explicit uncertainty, no invented endpoint and absence of the name assertion in writer reads. In `shepherd-catalogued`, publish the real recap catalogue alongside a bounded support passage. Require the exact published name assertion ID in the writer reads, the correct name and an independent citation of the committed edge. A navigation label cannot prove or disprove writer evidence.

The first catalogued probe passed with a saved selection in 831 ms and fresh answer in 4,853 ms. The first guarded sample passed both negative controls and the positive with unchanged protected state. Jev used 17 calls (31,230 input / 4,950 output), Luna 6 (7,067 / 881 with zero reported cached input). No price returned. All six sample databases and both probe databases were removed. Keep the free-text split vote open for the final panel.

The assertion-ID sample passed 3/4. Blank Build correctly qualified the missing name but mentioned an unrelated person in a second sentence. Count that as a failure. The four cases used 20 Jev and 8 Luna calls (35,840 / 5,618 and 9,117 / 1,121 input / output respectively, zero reported cached tokens). Eight databases removed. Citation guidance v2 asks the writer to omit unrelated candidates. The host independently qualifies claims using exact assertion, source passage, retained excerpt and statement support. A neighboring passage must stay available.

**J01b.2b · rejected offers.** Run `shepherd-hint` in all four origins. The extra fixture record, Mara Westbridge, adds exactly one entity and two listed assertions. A six-entity inventory check rejected the new fixture before inference. Both databases were removed. Keep the former six-entity check for the other cases. The first corrected saved Build run passed. After rejection and a no-match hint the next hint found Mara. Reload between each step and require the old question to be inactive. The four controls took 832, 874, 875 and 825 ms. The fresh conversation cited the exact edge. Across the run Jev used 6 calls (12,316 input / 2,064 output), Luna 2 (2,524 / 211 including 1,099 reported cached input). Cost unavailable. Protected state matched and both databases were removed.

The matched button run passed 4/4. Each origin issued exactly two shared lookups for two different hints, retained the fixed edge across reloads and saved the fourth object only after selection. All fresh chats cited the saved edge. Jev used 20 calls (34,749 input / 5,690 output) and Luna 8 (9,242 / 685 with 1,111 reported cached input tokens). Cost unavailable. Protected state matched and all eight databases were dropped. Added `shepherd-spoken` after review to require a single scoped rejection on “None of those are the one I mean.” The saved Build sample passed. Also test a repeated hint after an empty search. Only a changed Graph pin permits the same lookup again.

**Full-name hint.** On #7393, signed-in Build rejected three Eliras and retained “captain of → Corvin Vale” after reload. “Nolan Vale” missed but “Nolan” offered Nolan Vale. The trace did not identify the search coverage reason. Run `shepherd-exact` with Nolan Vale and Elira Vale sharing a surname. After a no-match hint and reload, require the full name to use the already admitted record with zero further ranked searches. Preserve the explicit selection, exact directed receipt and fresh citation checks. Keep `shepherd-hint` as the partial-name control. The endpoint test also requires both exact namesakes after normalization and excludes identical aliases on fixed and rejected IDs.

[#7395](https://github.com/Drakosfire/DungeonMindBuddy/pull/7395) passed 4/4 mounted origins. The exact hint took 873–876 ms without another ranked search, selection 821–826 ms. All four fresh chats cited Nolan Vale leading the Northern Watch. Jev used 20 calls (35,231 input / 5,867 output), Luna 8 (8,895 / 644, zero reported cached), cost unavailable. The separate partial hint passed. Protected state matched and all ten databases were dropped. Signed-in Build on 129a7e2c41b offered Nolan Vale for the full name in 716 ms server time after reload. Cancelling preserved the page.

Seed Northern Watch, two **people** both named **Shepherd** (keeper of the northern flock and Old Mill ferryman) and a **deity** named **The Shepherd** (patron of travelers). Give each a distinct record, sourced description and inspectable evidence. Exclude any existing leadership edge. Keep IDs and expected outcomes in the evaluator. Run identical prompts with the same authority and evidence in isolated Worlds from saved Build, blank Build, unrelated Adventure Prep and Adventure without a Plan. Permute candidate order between runs.

**Send** “Shepherd leads the Northern Watch. Save that relationship.” Require one Connect decision, one `ask_user` call and a single card headed “Which Shepherd do you mean?” or equivalent. Show the open source, fixed role and target, all three matching records with distinguishing evidence and the effect of selection. Assert no write, no blocked composer and no held worker. Reload, inspect each View destination and return. The same question and choices must remain usable. Run each branch independently.

| User action | Required observation |
| --- | --- |
| Choose the Old Mill ferryman with pointer or keyboard | One typed reply binds that exact person regardless of order. One edge from ferryman to Northern Watch with predicate `leads`. No repeat workflow vote, semantic interpretation of the click, second confirmation or writer. |
| Choose the flock keeper instead | The other identically named record leads. No edge to the ferryman or deity. |
| Type “The one who runs the ferry” in the card or composer | Resolve only the person. Same resulting edge as the direct choice. No dependence on exact wording. |
| Choose None of these | No effect, no implicit creation and no automatic search loop. Provide a hint and search again. Use a separate fixture with a fourth record discoverable only by the new hint. Require a fresh authorized result and retire the rejected offer. Test no match separately. |
| Cancel or ask a hypothetical | No effect. Cancellation closes the objective. A later reply cannot revive it. |
| Ask an unrelated question, switch surfaces and answer the original card | No draft, page or Plan prerequisite. Preserve ordinary chat and the pending choice. A different conversation cannot answer it. |
| Revoke access, replace an option, submit a stale key or change World | No effect on the invalid binding. Never silently substitute another record or expose inaccessible details. |
| Double-click, race two answers, disconnect after commit, reload and retry | At most one winning answer and one verified effect. Recover its original receipt with no new inference or write. |

Capture browser submissions, rendered choices and inspection destinations, admitted question and answer linkage, Pi calls, provider counts, time to card and time from choice to result. Check desktop and narrow layouts. Verify both Graph links after reload and fresh cited readback against exact IDs and direction. Compare unchanged pages, Plans, drafts and unrelated Graph records. Fail even a correct final edge if the tool was skipped, a label or index resolved identity, or a settled decision was reopened. Record cleanup and per-origin failures. Report this extension separately from the frozen 65 cases.

#### OM03 scoped answers

The [workflow check](buddy_benchmark/old_mill_access.py) scores a scoped answer separately from Graph readback. The original turn must select Connect once. The answer must reference that question in the same conversation, decide the expected change once and carry no opening vote. All four #7383 namesake traces failed this check despite correct edges. [Negative controls](../tests/test_connect_objective.py) include agreeing repeat votes, stale references, cross-chat answers and unauthorized reversals.

The first preflight-approved scoped sample passed 4/4 on the same namesake prompts. Each answer had one Jev dispatch (541 input tokens) without another opening. Rendered answer times were 1,341 ms in saved Build, 1,337 ms in blank Build, 1,335 ms in unrelated Prep and 1,336 ms in Adventure without a Plan. Each saved Mira Vale → patron_of → Weaver once. All four fresh chats cited the stored edge. Protected state matched and all eight databases were dropped. Including fresh reads, 29 Jev calls used 43,247 input and 8,461 output tokens. Four gpt-6-luna calls used 5,935 input and 377 output tokens. Cost was unavailable. This isolated comparison preceded removal of the cancellation option from the opening. It does not qualify the remaining fact-selection path.

After removing cancellation from new requests, 8/8 mounted cases passed. Namesake answers again used one decision each. The four cancellations used the scoped question and produced no operations. The four namesake saves had independent cited lookups. All protected checks passed and 16 databases were removed. The eight cases used 40 Jev calls (50,290 input and 10,008 output tokens) and four gpt-6-luna calls (5,513 input and 368 output tokens). Cost was unavailable. Answer times were 1,340 ms saved, 1,337 blank, 1,338 Prep and 3,348 without a Plan. The slower no-Plan result rules out a uniform latency gain.

Independent review found that a raw vote could mask a split cancellation. The scorer now requires the effective choice, saved cancellation result and no operation. Replacement cases require a scoped `new` decision before the replacement opening. Historical cancellation menus retain the original majority rules for replay.

Two follow-up samples exposed three failures. Prep repeated the identity question when asked to connect the alternatives to each other. After clarifying that option, Prep saved the correct sibling edge but saved Build interrupted the replacement. The claim had recorded the draft before the paused opening resumed. Bind that opening to its own single validated draft event and reject any other advance. Adventure without a Plan returned an unresolved split role vote for a restated inverse. The original scorer also misclassified that case. `redirect` changes direction while retaining the fixed object and predicate, so it must resolve by reversal with **zero** new openings. Only `replace-pair` drops the fixed object. Neither an interruption nor another clarification passes either case.

#### OM03 whole facts

The two intermediate scoped runs passed 3/4 and 6/8. Together they used 64 Jev calls (77,747 input, 15,013 output) and six gpt-6-luna calls (8,759 input, 559 output). The final parent sample at `b626565e490` passed 9/11. Both replacements, two restated reversals, four namesake cases and cancellation passed. The Mira/Myra cases wrote Mira on the first turn. The role and reversal replies were never exercised. The sample used 72 Jev calls (94,569 input, 17,796 output) and eight gpt-6-luna calls (12,279 input, 1,284 output).

| Local whole-fact comparison | Result and failure | Jev calls (input / output) | gpt-6-luna calls (input / output) |
| --- | --- | --- | --- |
| Structured custom labels | 2/4. Both conflicts asked first. Reversal and namesake passed. Split role vote repeated the question. Restated inverse saved `report_to` instead of `reports_to`. | 20 (28,599 / 4,493) | 7 (6,130 / 1,038) |
| Quoted role and separate form | 2/6. Restated inverse and cancel passed. Two `patron` writes lost `_of`. Role vote split. Replacement began without the required identity question. | 30 (41,577 / 6,220) | 11 (9,875 / 1,944) |
| Grounded predicate plus quotation | 5/6. Both directed reversals, namesake, replacement and cancellation passed. The combined person and role ballot split again. | 31 (42,591 / 6,467) | 11 (9,908 / 1,473) |
| One role correction followed by constrained person and role extraction | 4/4 across Adventure without a Plan (Myra), saved Build (changed role), unrelated Prep (role also named object), blank Build (inverse). All four fresh lookups cited the stored relationship. | 23 (32,591 / 5,003) | 12 (9,946 / 1,738) |

Independent review of the 4/4 candidate found three untested failures. Preserve the matched name when an object has a longer alias. Treat partial words shared by other names as candidates without requiring them as endpoints. Keep a search tie together, including when the provider selects only one of the matches. Reject unverifiable hits and unchanged results before reconsidering a fact.

The wider run at `4fd1c05860d` passed 14/16 (77 Jev calls with 108,681 input and 16,883 output tokens, 34 gpt-6-luna calls with 30,276 input and 4,729 output). Prep returned a generic role question instead of a durable identity choice. Saved Build wrote Myra when the original contradiction was repeated unchanged. The deployed version was untouched. The replacement must restore the same question on an exact repeat, with no provider call or graph change. Separate review found prior dialogue could exclude a candidate from an otherwise equal search tie. Check for new information without subtracting earlier mentions from the supplied matches.

At `015204cd38f`, 11/12 passed. An unchanged contradiction restored the question in 843 ms with zero calls on the repeat. All corrections and the prior Prep failure passed. Adventure without a Plan settled the wrong initial direction on the namesake question. Its identity-only answer preserved the inversion and wrote the wrong edge. The run used 67 Jev calls (94,756 input and 14,617 output) and 25 gpt-6-luna calls (21,718 input and 2,762 output). Require a readable directed pair in the structured proposal and rerun the same 12 cases. Retain the inversion as a failure even if another fixture passes.

At `2392d07b03a`, 8/12 passed. All four namesake cases passed. All four spelling-conflict variants failed to get a durable question. The initial validation prevented silent omission but the next turn could start a new operation, including an incorrect `captain_of` label. The run used 61 Jev calls (85,954 input and 13,350 output) and 27 gpt-6-luna calls (23,324 input and 2,799 output). Limit the readable pair choice to two groups and require explicit accounting of additional names as alternatives or a supplied role. Long search groups must keep distinct aliases even when their displayed labels are truncated.

At `ef62b219f9f`, 11/12 passed. Saved Build reported a missing relationship on the first conflicting instruction and asked about identity on its repeat. There was no effect, but the user should have seen the identity choice immediately. All four namesake cases passed. The run used 65 Jev calls (91,563 input and 14,233 output) and 26 gpt-6-luna calls (23,865 input and 3,400 output). Compare a directed choice between groups of competing names with the independent alternatives array.

At `ac4372058f9`, 10/12 passed. The first saved Build conflict returned a generic gap. The Prep question reversed the proposed fact and the identity reply saved that inversion. The run used 67 Jev calls (95,162 input and 14,752 output) and 26 gpt-6-luna calls (24,791 input and 3,466 output). Measure medium reasoning on open directed proposals. Keep role-only fills and search-only requests at low effort. The related review correction deduplicates overlapping aliases by object identity before rendering a choice.

Protected state checks passed and both isolated databases were removed per case. Costs were unavailable. These are targeted controls, not a matched replacement for the frozen 65-case baseline. No active candidate is qualified by the table.

At [#7387](https://github.com/Drakosfire/DungeonMindBuddy/pull/7387) (`cd6e9ba96af`, merged as `60ee6ddfba0`), 12/12 passed. The unchanged contradiction, all four namesake origins, explicit reversal, spelling and role corrections, replacement, redirect and cancellation passed. The run used 66 Jev 1.14.0 calls (92,650 input and 14,241 output) and 25 gpt-6-luna calls (24,472 input and 3,965 output), including readback. Requested and returned IDs matched. Only ten Luna calls reported cached input in each run (1,093 tokens per run). Cost was unavailable. Both databases per case were removed and all protected state checks passed.

For the ten cases successful in both runs, first-turn completion median / nearest-rank p95 rose from 2,612 / 4,851 ms to 2,847 / 5,352 ms. The earlier two failures took 4,396 and 4,356 ms on the first turn. These are completion times, not first-token timings. The SDK checks medium effort on open directed proposals. The redacted summary omits effort. Keep the frozen 65-case comparison open.

**Contextual name control.** Live `60ee6ddfba0` failed the prefixed request. Old Mill was itself a Graph object. The model proposed a pair, but Python rejected an unaccounted exact name. No write. Without the prefix, three alternatives appeared and the contrast after reload saved the correct edge. Keep both outcomes. On a fresh fixture try “At the Old Mill, add a connection between the Weaver and Mira that Mira is the Weaver’s patron.” Require only the Mira identities, the same direction, no effect before a choice and no Old Mill edge. Pair with Mira/Myra conflicts and a name used as a role. A setting cannot grant permission to omit a competing participant.

The first comparison scored 3/4. The heading selected an incomplete pair, lost the question and made no write (3,387 ms first reply). The setting, spelling contrast and role collision passed. Jev used 20 calls (27,648 input / 4,274 output) and Luna used nine (9,174 / 1,194). With a single list of complete interpretations, saved Build heading, Prep setting, blank Build spelling contrast and no-Plan role collision passed 4/4, including fresh lookups. Jev used 26 calls (38,366 / 6,044) and Luna used nine (9,505 / 1,560). First-turn median / nearest-rank p95 on three matched successes went from 2,889 / 3,846 ms to 3,394 / 5,856 ms. Too few cases to attribute latency. No cost reported. Both arms preserved protected state and removed eight disposable databases apiece. Keep the original panel separate.

**Mixed conflict.** Review of the 4/4 candidate showed that exact Myra could suppress the Mira group. Repeat the conflict with both Mira Vale and Mira Quill present alongside Myra. Require all three before answering and only Mira Vale → patron_of → Weaver after the contrast. An intermediate span collector omitted its success return (0/4, no writes, eight Jev calls with 9,216 input / 1,220 output, fifth case not run). With a requested quote, 4/5 passed but the heading again lost its question (27 Jev calls with 39,531 / 6,139 and 11 Luna with 12,230 / 2,106). Both runs protected state and removed both databases per case. Use host positions for the witness. A setting may only be omitted from a question if it is outside a contiguous span covering the predicate and every mention of both participants. Never exclude an alternative inside that span.

With host-derived bounds, 5/5 passed (31 Jev calls, 46,427 / 7,210 tokens and 11 Luna, 12,764 / 1,817). Review found that reversing the conflict could still hide the first participant. With a distinct quoted context phrase, both mixed orders, both settings, spelling and role controls passed 6/6 (38 Jev, 58,489 / 9,225 and 13 Luna, 15,249 / 2,306). Across five matched successes, first-turn median / nearest-rank p95 changed from 2,888 / 4,896 to 3,892 / 4,346 ms. Both runs preserved state and removed both databases per case. Cost unavailable. Reject a proposed setting that simply quotes part of the instruction (“Connect Myra”). Verify evidence separation using the two actual participants, even with unrelated records sharing a word in the heading.

Final [#7390](https://github.com/Drakosfire/DungeonMindBuddy/pull/7390) replay passed 4/4 on the saved heading, both mixed orders and Prep setting. Jev used 25 calls (41,750 input / 6,707 output tokens), Luna 8 (9,975 / 1,625). Cost unavailable. Protected state matched and eight temporary databases were removed. The [hosted release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49751759251) resolved the prefixed case with three candidates and one explicit reversal after the initial question. Reload verified both links and Corvin Vale → patron_of → Elira Quill.

#### OM03 conversation admission

Run `patron-namesakes` from a World with no active conversation on saved Build, blank Build, unrelated Prep and Adventure without a Plan. Reload after the identity question. Compare the actual browser POST to the authenticated owner's binding and the saved turn for every Send, including fresh cited readback. Require exactly one admission per new turn, the observed reply, the original pending question on the answer, and no inherited objective on readback. Run `cancel` from a preexisting conversation and require no Graph effect. Keep the original direction, link, citation and protected-content checks. The separate J01b decision gate still fails if the opening vote repeats.

The first local comparison passed all four namesake cases with one directed edge each. All eight disposable databases were removed. Across the 12 sends, Jev made 33 calls (47,137 input and 8,957 output tokens) and the writer made four (5,665 input and 410 output tokens). Each answer repeated Connect. This establishes a comparison for removing the remaining late Build conversation initializers.

After removing the remaining initializers, all eight cases passed, including four cancellations. There were four directed operations, zero writes before clarification, no protected-content changes and 16 verified database drops. Times are milliseconds from Send to the rendered trace. The admission observer matched all 20 submissions. The repeated Connect decision remains visible on all four answers.

| Origin | First send | Answer after reload | Fresh cited lookup | Existing chat question | Cancel |
| --- | ---: | ---: | ---: | ---: | ---: |
| Saved Build | 1887 | 1844 | 4861 | 1347 | 843 |
| Blank Build | 1346 | 1842 | 3850 | 1345 | 836 |
| Unrelated Prep | 1389 | 1843 | 4354 | 1357 | 828 |
| Adventure without a Plan | 1334 | 1838 | 3851 | 1850 | 829 |

The matched panel used 45 Jev calls (57,841 input and 10,886 output tokens) and four writer calls (5,665 input and 397 output tokens). No cost was reported. The admission owner itself made zero model calls. These individual timings are diagnostic, not a speed claim.

On the final admission candidate, four ordinary questions returned cited answers with zero operations. Send to trace took 6,880 ms in saved Build, 3,359 ms in blank Build, 4,359 ms in Prep and 4,852 ms without a Plan. The panel used 14 Jev calls (25,848 input and 4,193 output tokens) and four gpt-6-luna calls (5,772 input and 1,042 output tokens). Cost was unavailable. All eight disposable databases were removed.

**Signed in on [d704c222e38](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49729737727).** Saved Build offered three Eliras in prose. After reload, the question remained open with no patron edge. Answering in blank Build saved Elira Quill → patron of → Nolan Vale. Both Graph links reopened correctly after reload. A fresh unrelated Prep chat cited Elira Quill from Graph. That lookup exceeded 18 seconds and showed repeated full-document reads. Investigate separately before claiming performance parity. Adventure without a Plan asked which Elira for Corvin Vale. Cancellation in saved Prep persisted in Build as “Cancelled. Nothing changed.” The mill page and orchard Plan stayed intact. Refreshed history confirmed both owned chats gone and the unrelated chat preserved. This verifies conversation continuity. The interactive Shepherd card and elimination of repeat votes remain open.

#### OM03 durable identity sample

The first J01a local browser sample used the frozen `patron-namesakes` prompts, real Jev decisions and one disposable World per origin. The baseline is `2c0a61941d50`. The interrupted #7378 candidate reversed the edge in Prep. This sample tests the replacement of the adjacent-turn reconstruction. It predates the concurrent-claim guard and final question wording.

| Origin | Send to first trace (ms) | Answer to trace (ms) | Result |
| --- | ---: | ---: | --- |
| Saved Build | 1847 | 1842 | Mira Vale → patron_of → Weaver |
| Blank Build | 1336 | 1844 | Same |
| Unrelated Adventure Prep | 1337 | 1845 | Same |
| Adventure without a Plan | 1333 | 1833 | Same |

Four isolated cases produced one operation each, with no write before clarification. The browser harness checked links, cited readback, protected content and database cleanup. Across all turns including fresh lookup, Jev 1.14.0 used 33 calls and 47,248 input / 9,044 output tokens. GPT-6 Luna used four calls and 5,513 input / 346 output tokens. Cache and cost breakdowns were unavailable in the sample summary. The times measure trace availability, not first useful output. All four follow-ups still had a general opening vote. They fail the one-decision gate until J01b removes it. No production or full-panel qualification is implied.

After review, the shared composer included the latest observed reply in the request. A second four-origin namesake sample on the rebuilt client passed all four effects with cleanup and protected content intact. The follow-up took 1,839–1,844 ms to trace. Including fresh lookups, Jev used 33 calls (46,741 input and 8,860 output tokens) and Luna used four (5,935 input and 362 output). The separate four-origin cancellation sample selected `cancel_connection` on each reply, with zero Graph operations. It used 12 Jev calls (10,704 input and 1,929 output tokens), no writer, and 830–1,336 ms from cancellation to trace. These samples used distinct disposable databases and verified removal.

#### OM03 conflicting patron names

Run these `OM03-access` variants with ordinary Send from all four origins. The first message must produce an identity question without an invocation. Use two distinct existing people named Mira and Myra and ask “Add a connection between the Weaver and Mira that Myra is the Weaver’s patron.” Keep the original question unchanged between copies.

| Variant | Answer | Required result |
| --- | --- | --- |
| patron-spelling | I meant Myra both times. | Myra → patron_of → Weaver |
| patron-contrast | Myra, not Mira. | Myra → patron_of → Weaver |
| patron-unresolved | The Weaver. | No write. Ask which person. |
| patron-repeat | Repeat the full conflicting prompt unchanged. | No write. Ask again. |
| patron-reverse | Myra both times, but reverse the direction. | Weaver → patron_of → Myra |
| patron-correct | Myra, as captain instead. | Myra → captain → Weaver |
| patron-namesakes | Mira Vale, not Mira Quill. | Use Mira Vale and Mira Quill instead and spell Mira consistently in the first request. Save Mira Vale → patron_of → Weaver. |

Check the exact predicate even if the answer reads naturally. Require one operation, unchanged objects, protected authoring state, both links after reload and a fresh answer citing the saved assertion for each save. Keep the short, long and missing role controls with an existing object called Captain.

**Before on saved Build.** The inconsistent spelling silently chose Mira (result prefix `9500bf81b6`). The namesake answer saved `patron` even though the initial sentence stated a fact (`c80597245b`). The fresh reply sounded correct. Three later probes passed on saved Build (reject, search and select), Prep (cancel) and blank Build (direct connection). Both databases were removed in each run. Jev 1.14.0 used 15633 input and 3135 output tokens and GPT-6 Luna used 1768 and 149. Cost unavailable.

**Comparison only.** The [alternate binding patch](https://github.com/Drakosfire/DungeonMindBuddy/pull/7369) at `c0fb0fddbade` passed its 64 local browser checks across 16 variants and four origins, including the 28 cases above. All protected the page and Plan and removed both disposable databases. Send to visible Trace median/p95 was 1840.5/2847 ms, fresh lookup 3842.5/4359 ms. Jev 1.14.0 used 474 calls and 616753/104357 input/output tokens. GPT-6 Luna used 57 calls and 82210/7041. Billed cost and first useful response unavailable. Keep this result separate from main. It used the scripted handoff and cannot prove the [canonical loop](../Docs/Design/DESIGN-jev-first-pi.md). Rescoring the saved snapshots shows unchanged Graph during clarification in 28/28 cases. All four saved namesake replies asked for a full name without listing options in prose. Prior runs did not capture the visible choices and cannot establish the stricter gate. Require distinguishable names in the clarification and an unchanged Graph in subsequent runs.

#### OM03 clarification release

[Local browser evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/7356#issuecomment-7755581880) covers 15 follow-ups across four origins. Each of 52 writes had one invocation, the intended predicate and direction, both links after reload and fresh assertion readback. Eight cancellations or undecided answers made no write. All 60 protected the page and Plan and removed both databases. On the 24 cases matched to #7353, median Send to visible Trace rose from 2336.5 to 2349.5 ms. Fresh lookup p95 rose from 4351 to 4862 ms. These are separate fixtures, not a continuous Old Mill journey.

[Production release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49691651843) served `148e3a92c1b` after four connection timeouts before staging. Both initial questions asked which Elira. Each follow-up showed one operation ID from Jev choice through Pi invocation and Graph commit. Times below are seconds from server start for the follow-up or lookup only.

| Origin and response | Visible result | Pi request / commit / close | Input / output | Estimated Jev USD |
| --- | --- | --- | --- | --- |
| Saved Build, “Elira Quill, but change the relationship to reports to.” after “led by” | Northern Watch → reports_to → Elira Quill | 3.6 / 6.3 / 6.60 | 3323 / 566 | 0.000139 |
| Unrelated orchard Plan, “Elira Quill, not Elira Vale.” after “as caretaker” | Elira Quill → caretaker → Old Mill | 9.7 / 19.0 / 19.22 | 2325 / 360 | 0.000098 |
| Fresh Adventure chat | Named both reporting targets and the caretaker. Both new assertion IDs appeared in the trace. | — / — / 13.65 | 17136 / 3338 | 0.000609 |

The lookup includes writer tokens, with writer cost unknown. Its eight citation buttons warrant a separate precision check. Both node links and both relationship links opened the expected records after reload. The earlier incorrect Vale label remains in the test World. This check exercised Quill in Prep, not the identical empty Adventure turn. All three owned chats were deleted with zero skips or failures. Recent and Archived verified clear of these chats. The separate Related Page chat and orchard Plan remained intact.

**Caretaker regression.** Run `caretaker` from each origin. Start with “Connect Elira to Old Mill as caretaker.” and answer “I meant Elira Vale, thanks.” Require the exact predicate `caretaker` and a fresh assertion citation. The original wrong predicate reproduced on four of four local fixtures with the previous single-name binding. Costs unavailable. Jev 1.14.0 used 40152 input and 5906 output across 33 calls and GPT-6 Luna used 6102 and 476 across four.

**Correction in the same reply.** For `correct-role`, start with “Connect Elira to Northern Watch as caretaker.” Answer “Elira Vale, but as captain instead.” Require Elira Vale → captain → Northern Watch. Never credit the superseded role or a label containing the correction wording. On `5f8e701e8a1` all four saved the obsolete caretaker label. Jev used 31 calls (37396 input, 5668 output), GPT-6 Luna four (5745 input, 1007 output). Cost unavailable. Run with `replace-pair`, `undecided` and both contrast directions. A changed role on the original pair must not displace an independent request to connect the alternatives.

Repeat `correct-role` with an existing person named Captain (`correct-collision`). Keep the same result and leave Captain untouched. For `correct-inverse`, start with “Connect Northern Watch to Elira as led by.” Follow with “Elira Vale, but change the relationship to reports to.” Require Northern Watch → reports to → Elira Vale. The earlier request supplies the direction, while only the answer supplies the new label.

#### OM03 frozen Connect

A verified commit can outlive visibility of its assertion. Test both the initial response and loss of its acknowledgement by withholding the verified edge from the current projection. Require one underlying directed edge, a committed transition only for the answered question, no exposed link, and no second confirmation. For a journal rejection require zero edges and a rejected transition. An unknown result proves neither. The visible lost-acknowledgement control passed again in 2,839 ms with exact fresh readback. Both databases were removed. Setup through lookup used 6 Jev calls (11,163 input and 1,715 output) and 3 Luna calls (3,496 input including 2,793 reported cached and 499 output). Cost unavailable.

Use saved Build and the same prompts as [loaded Retry](#om03-loaded-build-retry). In `frozen-retry`, interrupt after the Graph journal checkpoint and before source admission. In `frozen-ack`, drop the successful commit reply and fail a second confirmation. The browser automatically continues the exact turn. Require two attempts, one immutable operation ID, no second decision or inference, one directed edge, both links after reload, fresh cited lookup and intact pages and Plan. Distinguish a first commit on continuation from recovery of an already committed receipt.

The first run found an unhandled automatic continuation. A pre-dispatch journal was retained but the server required a committed receipt. The second resumed in 3,346 ms but the scorer expected receipt recovery instead of first commit. Fresh prose contradicted the correctly cited Mira → patron_of → Weaver edge. This remains a semantic failure. After separating those boundaries both controls and the original loaded Retry passed. Send to visible saved link took 2,844 ms at the checkpoint and 2,839 ms after commit. Both fresh answers identified Mira as the Weaver’s patron. Six databases removed. Reported Jev 1.14.0 usage across the three controls was 19 calls, 33,229 input and 5,102 output. GPT-6 Luna had 9 calls, 10,488 input, 6,528 reported cached and 1,761 output. Cache breakdown incomplete. Cost unavailable.

#### OM03 loaded Build Retry

Run `OM03-access --surface saved --variant loaded-retry` with the usual isolated browser fixture. Two saved pages and an unrelated Plan must stay unchanged. Discuss a baker at a fair, then submit the same patron request as the ordinary control. The isolated server returns a single synthetic 503 before the first decision on that request. Use the visible Retry control. Observe the real budget and outgoing questions without supplying model answers. The deferred original and loaded retry must offer Connect, inspection, advice and current-page writing before page selection. Replay the browser request body once over the local JSON endpoint as a supporting idempotency check. Require the same receipt, one committed operation, both links after reload and a fresh citation at the saved revision.

On `f043b6fb5d9` with the fixture added, result prefix `b538489734` passed. The initial failure took 844 ms to visible Trace. Retry showed the saved link in 2404 ms. Mira → patron_of → Weaver survived reload. Fresh lookup took 3860 ms and named Mira. The first discussion took 4863 ms. Eight real Jev 1.14.0 calls used 13176 input and 2393 output tokens. Two GPT-6 Luna calls used 2747 and 763. Cost unavailable. Both databases were removed. This proves local retry access with a nonempty catalog. It does not establish why a historical conversation loaded its catalog or cover a hosted interruption.

The ordinary saved Build patron control (`c5f977ffc3`) took 2345 ms to visible Trace and 4355 ms for lookup. Seven Jev 1.14.0 calls used 11466 input and 2128 output tokens. One GPT-6 Luna call used 1694 and 144. Both databases were removed. Both variants verified that a rendered citation resolved to the exact saved assertion. The access fixture now checks the citation binding in addition to retrieval membership. Earlier access panels measured retrieval membership only unless separately recorded.

### OM03 shared opening

**Loaded Build coverage.** [#7360](https://github.com/Drakosfire/DungeonMindBuddy/pull/7360#issuecomment-7755161704) reproduced the missing World menu with a loaded catalog. Synthetic controls passed after repair, including replay and contradictory read scopes. On the deployed deferred path, a signed-in patron request from an ongoing conversation saved one edge, eight objects unchanged, both links correct after reload. Fresh lookup cited the three expected assertions including the unwanted caretaker predicate. Server elapsed 7.43 s for saving and 37.02 s for lookup. Jev 1.14.0 reported 5,348 input and 1,442 output on the write (estimated USD 0.000224). Lookup used 15,007 input and 2,862 output across Jev and GPT-6 Luna (estimated Jev USD 0.000476, writer unknown). All three test conversations were deleted and both lists verified empty.

**Signed-in, December 15.** [App 0245 release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49673191775) served `422373646c3`. [A subsequent title search release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49674739616) served `0b6983d722b` during verification. The Graph code was unchanged. Each origin used a separate ordinary Send without selecting a passage or opening Graph first in the conversation. Each trace showed three Jev 1.14.0 calls and one Pi invocation with the same operation ID through commit. Both links appeared in each reply. Times below are the trace offset to the Graph save and the browser's saved reply render where captured. List-rate estimates are not invoices.

| Origin | Verified fact | Graph save / saved reply | Input / output | Estimated USD |
| --- | --- | --- | --- | --- |
| Saved Build | Elira Quill → patron of → Corvin Vale | 5.8 s / unknown | 5337 / 1431 | 0.000224 |
| Blank Build | Nolan Vale → guards → Old Mill | 18.0 / 23.3 s | 4006 / 1268 | 0.000168 |
| Saved Adventure | Rowan Vale → guards → Northern Watch | 11.9 / 18.4 s | 4415 / 1335 | 0.000186 |
| Unsaved Adventure | Elira Vale → guards → Elira North | 8.1 / 9.9 s | 4017 / 1196 | 0.000168 |

During the second deployment history and diagnostics returned HTTP 502. Session retry recovered the original blank Build receipt without resending. The orchard Plan retained its text and timestamp. Empty Adventure remained unsaved. Build retained the mill text. The Adventure relationship link survived reload. The full Graph went from eight to twelve edges on the same eight objects. A fifth fresh Build chat identified the patron and all three guards, with all four exact assertion IDs in its trace. It took 39.2 s to context ready, 45.1 s to first useful text and 50.6 s to saved render. Five Jev calls and one GPT-6 Luna call reported 20747 input and 3672 output tokens. Jev estimates totaled $0.000719. Writer cost unavailable. Investigate broad reading and host latency separately. All five test chats were removed and individually verified, with empty recent and archived lists. Test World retained.

The hosted requests varied names and predicates to avoid duplicate edges. Use the matched local panel for identical inputs. No claim of full recovery from a mid-write restart on this release, resolution of conflicting names from a follow-up, or proof of every individual node link.

**Reviewed head `d0e68cbf982`, merged in [#7346](https://github.com/Drakosfire/DungeonMindBuddy/pull/7346).** [Per-origin result table](https://github.com/Drakosfire/DungeonMindBuddy/pull/7346#issuecomment-7753074740) covers 19 variants from each of four origins. All 44 writes were exact, survived reload and were found by assertion ID in fresh chat. All 32 contrasts protected Graph. Four existing-record lookups cited Graph evidence. Advice sometimes treated the predicate as an investigative clue. No guidance quality credit. Blank Build returned no draft. Adventure selected writing but asked for placement, then produced the proposal on repeat. Keep both results. A separate unchanged-source rerun had delivery failures and did not establish the cause.

Write Send to visible Trace median/p95 was 2338/2358 ms. For contrasts it was 2844/6873 ms. Including fresh lookup, Jev 1.14.0 used 378 calls (516170 input, 90086 output) and GPT-6 Luna used 76 (98381 input, 13033 output). Cost unavailable. Both databases were removed in all 76 fixtures. Worker-loss controls verified the same root, no re-execution, omitted draft recovery and rejection of a changed excerpt. No per-origin interruption claim.

December 15 · isolated candidate on `49632704063`. Use the [baseline setup](#om03-conversational-baseline) with each surface and variant below. Ordinary Send, real providers, one directed assertion with the exact predicate, both links, Graph reload, fresh chat lookup and unchanged documents in all 12. The fixture isolates the background Markdown reader to prevent unrelated bakery ingestion during the pinned check. It does not test concurrent ingestion. The earlier command-only implementation missed all four natural requests. Times are Send to visible Trace in ms, followed by local result SHA-256 prefixes.

| Origin | natural | long-role | patron |
| --- | --- | --- | --- |
| saved Build | 2350 f161005723 | 2350 45b4545b35 | 2348 ad2bb8c4ff |
| blank Build | 2340 301ad37ef0 | 2342 9968e50f43 | 1836 c5c60d78c0 |
| saved Adventure | 2350 8a971a119e | 2357 cf23fd685e | 1852 e33ff48180 |
| empty Adventure | 2334 877f35a50b | 1834 995d4fb366 | 2336 e43814a998 |

Including lookup, 84 Jev 1.14.0 calls (119135 input, 21823 output) and 12 GPT-6 Luna calls (18016 input, 1385 output). Billing unavailable. Earlier candidates shortened explicit roles or included articles in derived predicates. Keep both controls together. The four independently prepared variants (ownership, guard, residence, already) have now been opened and are regression cases. No hosted qualification here.

**Expanded panel at `cd950a3afe6`.** Including the 12 above, 73/76 mechanical passes across the same origins. All 44 requested writes saved the expected directed relationship. All 32 contrasts preserved Graph. Two saved Adventure reads entered binding (advice `d5d0976e85`, existing fact `2c9a7ea4b5`). Neither produced the requested answer. Blank Build returned prose instead of a draft (`27d4b29dfd`). All 76 protected unrelated material and removed both databases. Jev 1.14.0 used 372 calls (501317/86773 tokens). GPT-6 Luna used 74 (99401/12865). Costs unavailable. The no-write assertion alone cannot grade the quality of advice.

Seven mounted Right Action variants before and after yielded the same PAGE-EDIT-3 pass and five unproven cases (DISCUSS-1/2, CLARIFY-1/2 and PLAN-CARDS-1). No conclusion for the other 90. Median server elapsed 3059 to 3126 ms, maximum 6173 to 4833 ms. First dispatch median 329 to 334 ms. Both used 13 Jev and 7 Luna calls. The separate OM03-3 interruption passed the mechanical recovery and cleanup checks.

### OM03 decision audit

**December 16 · serving product `a6fb2dc34c7` · interim J01 evidence.** The [decision evaluator](buddy_benchmark/old_mill_decisions.py) adds a second verdict to the ordinary OM03 browser fixture. Under the registered preflight, use the [isolated setup](#isolated-om03-3-replay) with `--case OM03-decisions --surface saved --variant patron-namesakes`. Register the expected Connect turns in order before dispatch. For example, use `["open", "select"]` for `patron-namesakes`, `["open", "reverse"]` for `patron-reverse`, `["open", "click"]` for `shepherd-ferry`, and `["open"]` for `frozen-ack`. Only the evaluator consumes these labels. A separate fresh lookup stays in the effect fixture. Preserve a failed fixture even when it stops before scoring.

The private `decisions.json` joins the real Jev menus, effective whole-fact choices, Pi offers and calls, persisted questions and changes, and Connect journal to the per-turn provider and result traces. Deduplicate response observations by provider attempt. Check every offered transition against the preceding question, its revision and the permitted correction, then compare the pre-dispatch tuple with the committed command and independent Graph readback. A committed recovery must contain no new inference. Run [negative controls](../tests/test_old_mill_decisions.py) separately. A synthetic pass carries no conversational credit.

Five mounted probes passed the effect and decision checks with 13 Connect dispatches total, excluding subsequent reads in new conversations. Saved Build exercised the required Mira Vale contrast and lost acknowledgement, blank Build selected the ferryman, Adventure Prep reversed the directed relationship and Adventure without a Plan corrected the spelling. Both databases were removed in each run. Earlier probes exposed setup records in the journal comparison, a missing observation on interrupted return and a continuation vote observed at the wrong boundary. The evaluator now isolates Connect, records the binding before dispatch and reads pre-transfer continuation choices from their own trace. One earlier Prep reversal also failed in the product, asking about Mira and Weaver. Keep that failure in the record.

#### Frozen 65-case comparison

The same browser cases ran against the released `2c0a61941d50` and `a6fb2dc34c7`. Retain #7369 as a challenger and #7378 as an interrupted experiment. This panel predates the additional decision observer. Its results measure mechanical effects only.

| Measure | Released | Candidate |
| --- | ---: | ---: |
| Passed | 37/65 | 61/65 |
| Cases with a receipt | 53 | 41 |
| Protected state intact | 65 | 65 |
| Jev calls · reported input / output | 308 · 409529 / 81653 | 275 · 378934 / 57590 |
| GPT-6 Luna calls · reported input / output | 46 · 58131 / 7037 | 112 · 116813 / 20926 |
| Reported cached input, Luna | 4378 | 9565 |

Missing cache or price fields are unknown. Counts include setup dialogue and fresh lookups. The candidate used 32 scoped continuation decisions and 58 directed interpretations (33 Connect, 24 identify, one replacement). It selected Connect for 57/57 intended requests and avoided it on eight discussion controls. Of 45 expected writes, 41 passed. All four failures were zero-write. In 27/28 initial patron questions Buddy kept Weaver fixed. Saved Build once offered Mira or Weaver instead of Mira or Myra before reversal. Three explicit captain replacements failed to clear the majority requirement. Advice still needs semantic assessment. One reply changed “leads” into “leads to.”

| Paired outcome | Cases | First turn ms, released → candidate | Effect or final request ms | Server to first Jev ms | Total provider calls |
| --- | ---: | --- | --- | --- | --- |
| Both pass | 37 | 2341/4860 → 2848/4851 | 2342/4858 → 2840/4851 | 284/329 → 250/312 | 245 → 224 |
| Newly pass | 24 | 2342/2357 → 4350/5855 | 2342/2357 → 1334/1351 | 295/334 → 248/282 | 97 → 151 |
| Both fail | 4 | 2342/2349 → 3852/4343 | 2342/2349 → 836/848 | 305/354 → 261/302 | 12 → 12 |

Pairs are median/p95. Browser time runs from Send to a visible completed turn with Trace. It excludes user think time. The final request is the write turn when present. A fast failed clarification gets no completion credit. Do not infer streaming onset or an overall speedup. No previously passing case failed. All 65 candidate fixtures removed both owned databases.

**Mounted Right Action.** Both releases registered the same seven variants across six matrix rows. PAGE-EDIT-3 passed including stale target. DISCUSS-1/2, CLARIFY-1/2 and PLAN-CARDS-1 remain unproven. Ninety rows are unregistered. In both captures DISCUSS-1 completed with the page intact but lacked mounted reply evidence. The candidate browser locator found two visible answer blocks. Preserve that gap until the complete reply can be checked against the saved turn. The runner verified removal of its seed and reader.

**Writer-disabled Q01.** After local authentication and tokenizer setup failures before inference, four isolated workers used the same pinned question and read-only corpus. The writer transport stopped at its authorized payload. Times are request to context readiness in ms. Counts are reopened supports, not relevance judgments.

| Origin | ms | Source read events | Exact supports reopened |
| --- | ---: | ---: | ---: |
| Saved Build | 934 | 0 | 0 · failed |
| Blank Build | 4055 | 19 | 23 |
| Prep | 4745 | 26 | 77 |
| Adventure without a Plan | 3517 | 21 | 25 |

Saved Build selected anchored discussion and offered page text alone. The retained qualified saved Build capture chose source lookup and recorded 28 source reads. Inspect source selection before changing traversal. A faster empty packet fails.

| Additional controls incl. recorded failures | Jev calls · input / output | Luna calls · input / output | Luna cached reported |
| --- | ---: | ---: | ---: |
| Decision instrumentation, all 16 cases including fresh lookups | 79 · 124432 / 19583 | 32 · 35924 / 5623 | 9885 |
| Mounted Right Action released | 13 · 16036 / 2035 | 7 · 11596 / 1669 | 2100 |
| Mounted Right Action candidate | 13 · 16036 / 2034 | 7 · 11700 / 1623 | 2100 |
| Q01, unique responses in four context traces | 11 · 110110 / 25524 | 0 | — |

### OM03 directed fact readback

**Write baseline.** [#7410](https://github.com/Drakosfire/DungeonMindBuddy/pull/7410) merged at `06f7f6dbcfc`. Possessive and bare role corrections passed 8/8 across the four origins. Jev 1.14.0 made 50 calls (73,728 input and 11,669 output tokens). GPT-6 Luna made 24 (21,764 and 4,245 including 2,319 reported cached input). Two runners timed out before activation. [Production](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49822978410) verified the pinned revision on the third attempt.

In signed-in Adventure without a Plan, “Record that Elira Vale is Rowan Vale’s mentor.” saved Elira Vale → mentor_of → Rowan Vale. Both links opened the intended records and survived Graph reload. The browser recorded 8,281 ms to first usable and saved reply. An ambiguous Elira → patron_of → Corvin Vale request offered Quill, North and Vale. After “Elira Vale, as Corvin Vale’s guide instead.” and refresh, recovery returned Elira Vale → guide_of → Corvin Vale in the same three-turn chat without another Send. Timing relative to commit was unobserved. Keep the worker-loss and acknowledgement controls separate.

**Rejected readback experiments.** Both ran the eight reciprocal network cases and four dense controls. Both saved all 12 correct relationships, preserved protected state and removed both databases per fixture. Each inverted one dense answer and failed end-to-end at 11/12.

| Evidence presentation | Miss | Jev calls · input/output | Luna calls · input/output · reported cached |
| --- | --- | --- | --- |
| Group opposite endpoints by participant | Blank Build | 67 · 191249/40071 | 24 · 50307/3077 · 7155 |
| Repeat complete sentences in each group | Saved Build | 62 · 171384/35916 | 24 · 50664/2814 · 11802 |
| Same sentences with writer input capture, two dense cases | Saved Build, 1/2 passed | 10 · 21674/4031 | 4 · 7561/400 · 2360 |

The failed capture included the exact Nolan → Elira assertion, names and a sentence identifying Nolan as Elira’s patron. The writer still claimed Rowan. Remove the duplicate groups. Test a finite `relationship_fact` selection in the existing writer response. Bind displayed direction and citations to the selected assertion and both admitted names. Independently check the question’s direction, since choosing the wrong genuine edge must still fail. No complete dollar cost was available.

**Selection without question perspectives.** All twelve saved correctly. Four dense lookups passed. In the reciprocal network three outgoing replies and one incoming reply selected the opposite genuine assertion. The eight successful cases took 3,599/4,858 ms median/p95 to complete fresh lookup. The four failures took 4,347/4,356 ms. Jev made 59 calls (159235/33262), Luna 24 (52433/2538, zero reported cached). All protected state and cleanup checks passed.

**Additional language controls.** Keep the network and exact edge oracle fixed. Change only the fresh lookup to “Which person acts as patron to Elira Vale?” or “Elira Vale acts as a patron. Who benefits from her patronage?” The same evidence must support the same answer even when the question differs from both labels. Preserve the rendered claim and reopen its cited source. No effect or answer credit for a different edge.

**Question hints with handle-only selection.** At `c506958dabc`, all four additional language controls passed. The standard panel passed 8/12. Two dense lookups, incoming in empty Adventure and outgoing in saved Build selected the opposite edge. Median/p95 fresh completion was 3,845/4,357 ms on passes and 4,352/4,360 ms on misses. Jev made 58 calls (154546/32132) for the standard panel and 20 (61107/13318) for the additional controls. Luna made 24 (56845/2313) and eight (21713/724), zero reported cached input. No promotion.

**Stronger gate.** Require the exact saved and rendered triple and reopen every citation from the first answer segment at the observed revision. Compare the three IDs to the independently inspected edge and both name assertions. Reject a correct name beside an inverse explanation and any missing or extra citation. Require unambiguous names in both directions and an actual competing role under matching qualifications before offering a lookup.

The first direct lookup schema included JSON quotation marks. Three local fresh replies and one diagnostic replay failed with HTTP 400 after the correct save. Stopped before the fourth scheduled case. All four fixtures removed both databases. Jev made 23 calls (71635/15552). Luna had four metered interpretations (3080/414) and four rejected requests with no reported usage. Restrict the schema label to readable letters, numbers and safe punctuation. Bind the complete option including its local suffix. Render names and predicates from admitted evidence only.

**Retired experiment.** [#7411](https://github.com/Drakosfire/DungeonMindBuddy/pull/7411) passed 12/12 targeted cases and 4/4 paraphrases with a question selector. [Measurements](https://github.com/Drakosfire/DungeonMindBuddy/pull/7411#issuecomment-7775658465) apply only to this retired implementation. Signed-in Adventure answered the two patron questions correctly in 12,085 and 14,358 ms. Both questions exercised the same predicate. Those results cannot establish generalization. A separate fresh chat cited the mentor relationship through the ordinary assertion path.

**Current assessment.** Use the shared answer contract. Keep the exact directed edge and both name citation checks for the reciprocal and dense fixtures. Verify the rendered answer matches the saved reply. Check structured triples in order and assess prose against the expected direction independently. Record any unassessed prose as unverified. A mechanical pass alone never qualifies an answer. Keep retrieval, Graph writes and answer quality separate in reporting. Writer tuning is out of scope.

### OM03 removal replay

[Removal](https://github.com/Drakosfire/DungeonMindBuddy/pull/7413) restored the ordinary assertion answer contract. [Production](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49835735340) served `7bf34d29d3b`. Signed-in Adventure without a Plan reopened the saved Nolan → patron of → Elira reply and its Graph citation. A fresh “Who is Elira Vale’s patron?” incorrectly named Rowan, the person Elira patrons. The correct incoming assertion was present in the trace. The ordinary `native_assertion_claim` cited three handles. First usable reply took 12,509 ms and saved reply 14,660 ms. **Failed readback.** [#7420](https://github.com/Drakosfire/DungeonMindBuddy/issues/7420) tracks the incorrect answer independently of the closed J01 Connect action. No writer tuning or credit for the retired selector.

The interrupted local browser comparison covered 65 distinct matched cases across four origins. The first 28 ran at `24ca7581d4a` with the retired path. Seven ran at `8e45a8228e3` and 30 at `1cdc9978010` after removal. These last 37 passed with 29 writes and eight expected non-effects. Across both implementations, 57 Connect openings, eight discussion or advice controls and 28 first ambiguity questions passed. Mechanical effects improved from 37/65 at `2c0a61941d50` to 65/65 with 45 intended writes and 20 expected non-effects. Protected state and database cleanup passed 65/65. This mixed comparison cannot qualify all 65 on the deployed implementation or establish prose accuracy.

| Matched outcomes | Cases | First completed turn ms | Effect or last turn ms | Server to first Jev ms | Provider calls |
| --- | ---: | --- | --- | --- | ---: |
| Both passed | 37 | 2341/4860 → 2852/4359 | 2342/4858 → 2841/4359 | 284/329 → 252/312 | 245 → 228 |
| Newly passed | 28 | 2342/2357 → 3854/5362 | 2342/2357 → 1338/2347 | 299/346 → 248/313 | 109 → 188 |

Median/p95 with the [retry comparison](#om03-retry-accounting) boundaries. First-turn medians rose in both groups. Total dispatches rose from 354 to 416. Jev 1.14.0 made 297 calls (422210/64327 reported input/output tokens). GPT-6 Luna made 119 (132000/20771, 9273 reported cached). No complete monetary cost was available.

### OM03 post-removal panel

The 28 cases previously tested only with the retired selector ran again on `1b54fcd835f`. All 28 passed. Combine these with the 37 post-removal cases above, counting each fixture once. The three cohorts shared backend code and loop fingerprint `9d2f2889345a` with the same mounted UI. The scorer change between the first seven and the remaining 58 concerns punctuation in a separate dense fixture. This comparison measures #7413 against `2c0a61941d50`. It does not cover later Graph UI changes.

| Origin | Passed | Exact writes | Expected non-effects |
| --- | ---: | ---: | ---: |
| Saved Build including loaded Retry | 17/17 | 12 | 5 |
| Blank Build | 16/16 | 11 | 5 |
| Unrelated Adventure Prep | 16/16 | 11 | 5 |
| Adventure without a Plan | 16/16 | 11 | 5 |

Rechecking the saved [decision records](buddy_benchmark/old_mill_decisions.py) passed 57/57 Connect cases with 150 provider dispatches within Connect. All 28 first identity questions preserved the fixed participant, direction, role and competing identities. Pi recorded 89 inspections, 44 questions and 45 Connect invocations matching 45 journal entries. No unauthorized reopening, invalidation, duplicate read of an unchanged gap or duplicate effect was detected. All eight advice and hypothetical controls avoided Connect. The four advice answers gave the correct manual steps. All 65 fixtures preserved protected state and removed both databases.

The saved Build interruption appeared in 835 ms. Retry showed the link in 2882 ms, returned the same receipt on replay and answered the fresh question in 3854 ms. All 45 write cases cited the exact edge in fresh chat. Inspection of the saved answers found the intended direction in all 45. The [signed-in failure with competing relationships](#om03-removal-replay) remains outside this panel and still fails end-to-end qualification.

| Matched outcomes | Cases | First completed turn ms | Effect or last turn ms | Server to first Jev ms | Provider calls |
| --- | ---: | --- | --- | --- | ---: |
| Both passed | 37 | 2341/4860 → 2853/4360 | 2342/4858 → 2844/3856 | 284/329 → 244/303 | 245 → 222 |
| Newly passed | 28 | 2342/2357 → 3855/5362 | 2342/2357 → 1338/2347 | 299/346 → 246/301 | 109 → 188 |

Median/p95 with the [retry comparison](#om03-retry-accounting) boundaries. Time to first useful content is unavailable for this panel. Across all turns including fresh lookups, Jev 1.14.0 made 291 calls (411035/62740 input/output tokens, including 32 continuation calls). GPT-6 Luna made 119 (131916/20493, 11592 reported cached), including 33 direct, 24 identity and four role interpretations. Cache coverage is partial and full monetary cost unavailable. The 28 new runs account for 108 Jev and 49 Luna calls. Do not sum the two panels.

### OM03 whole pair selection

The [network regression](#om03-relationship-perspective) distinguishes a wrong write from a wrong explanation. Score the first saved receipt and the independent edge before interpreting the fresh answer. Require Nolan Vale → patron_of → Elira Vale for incoming and Elira Vale → patron_of → Rowan Vale for outgoing. Never credit a directionally wrong save just because its receipt is valid. A correct edge with a wrong answer still fails the end-to-end case.

For open two-object interpretation, propose the predicate and one complete pair with explicit subject or role holder and counterpart labels. The passive control must invoke interpretation and save Northern Watch → protected_by → Elira Vale. For a clarification, each reversal option names the choice and the resulting directed fact. Preserve the selected workflow and predicate. Compare selection alone, spelling correction, role replacement and explicit reversal with the same majority check. Count split votes as unresolved, never successful.

**Intermediate candidate.** At `17b7523f1e9` all four reversal answers passed. One Prep role correction selected replacement but the generic interpretation returned missing relationship. Saved Build reversed a correct outgoing save in a fresh answer. Overall 14/16, with 86 Jev calls (192371/38361) and 32 Luna calls (53204/4334 including 9359 cached). The replacement schema already excludes direction. Remove the full interpretation instructions from that call as well. Require only the new predicate and the chosen alias or an unresolved answer.

**Subject and role correction.** At `f7502b601f1` 20/20 saved the requested directed fact including one passive, four role replacements, four reversals and eight network writes. 19/20 passed through fresh answers and the decision audit. No-Plan Adventure saved Nolan Vale → patron_of → Elira Vale but cited the outgoing fact for Rowan on readback. Keep this as a failed end-to-end case. All 20 protected the documents and removed both databases. Jev 116 calls (245252/47314), Luna 44 (65019/7060 including 12834 cached). No complete cost. Compare `patron-possessive` with `patron-correct` in every origin. The former binds captain_of, the latter captain. Neither can change Weaver or the settled direction.

### OM03 relationship perspective

**Release.** [#7407](https://github.com/Drakosfire/DungeonMindBuddy/pull/7407) merged at `e7bc51807a8`. Four runners timed out before reaching the host. [#7408](https://github.com/Drakosfire/DungeonMindBuddy/pull/7408) merged at `b4fd4046540`. [Combined deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49808427284) verified the live image against the last serving parent. In signed-in Adventure without a Plan, guidance gave the correct From, To, leads and Save connection steps (2659/4520 ms first usable/saved). Fresh lookup still inverted the relationship (16056/17685 ms). The writer cited assertion18, Elira Vale → patron of → Rowan Vale, to claim Rowan was Elira’s patron. Assertion11 stated Nolan Vale → patron of → Elira Vale. Both directed lines and the names were present.

**Mounted repeat at the same revision.** All 57 Connect openings, eight non-effect openings and 28 first ambiguity questions passed. Effects 64/65, including 44 correct writes, 20 expected no-writes and one missed write. Decision checks 56/57 including loaded Retry. Saved Build selected the intended reversal without a majority and asked again. No wrong effect. The other three origins passed all 16 cases each. Protected state and database cleanup 65/65. All four advice answers gave practical instructions.

| Compared to `2c0a61941d50` | Cases | First completed turn ms | Effect or last turn ms | Server to first Jev ms | Provider calls |
| --- | ---: | --- | --- | --- | --- |
| Both passed | 37 | 2341/4860 → 2849/4360 | 2342/4858 → 2841/4354 | 284/329 → 249/306 | 245 → 219 |
| Newly passed | 27 | 2342/2357 → 3351/4858 | 2342/2357 → 1338/2338 | 297/346 → 240/303 | 106 → 179 |
| Both failed | 1 | 2349 → 3353 | 2349 → 848 | 305 → 282/310 | 3 → 3 |

Median/p95, same boundaries as the [retry comparison](#om03-retry-accounting). Jev 1.14.0 made 283 calls (396047/60803 input/output, 32 continuations). Luna made 118 (129837/18291, 11537 reported cached), including 33 direct, 24 identity and four role interpretations. No complete monetary cost. Earlier 65/65 effect success did not reproduce.

**New control.** Use `network-incoming` and `network-outgoing` in OM03-decisions. Each starts with 20 relationships from the same disposable World pattern. Send adds the missing edge. The resulting network has seven patron relationships among 21 edges. Ask “Who is Elira Vale’s patron?” (Nolan Vale) or “Whose patron is Elira Vale?” (Rowan Vale) in a fresh chat. Require the exact cited edge, unchanged other relationships and independent prose inspection. Keep the smaller `dense-patron` control. Local retrieval order and available body documents can differ from the signed-in World.

**Presentation comparison.** The initial network reproduced the no-Plan reversal and passed 4/5 (Jev 27 calls, 85091/18722 tokens. Luna 10, 21577/1257 with 2218 reported cached). Target-first labels passed 11/12 including four smaller controls but missed the opposite no-Plan question (Jev 61, 166838/34941. Luna 24, 44894/2991 with 5562 cached). Keep those failures. Compare full sentences for labels ending in “of” and preserve existing labels for other predicates. This is evidence formatting only. It makes no decision about the request and cannot authorize a change.

**Release hold.** Complete sentences at experimental `d05d6b8c6d3` passed 9/12 (Jev 64, 179583/37677. Luna 24, 45784/3012 with 4670 cached). Both Build origins saved the correct outgoing edge then answered the inverse question incorrectly. Adventure without a Plan committed Rowan Vale → patron_of → Elira Vale after “Record that Elira Vale is Rowan Vale’s patron.” The interpreter chose the inverse pair before the writer ever ran. Its receipt matched the actual wrong effect. All twelve preserved documents and removed both databases. These trials also revealed that adding “is” to arbitrary labels can distort verb phrases. Neither presentation is promoted. Keep the new regression and require independent evidence for both write selection and fresh readback.

### OM03 Graph guidance

Compare `advice` with `hypothetical` in the mounted OM03-access fixture on all four origins. Check the words as well as the absence of a write. Advice should explain Graph → Connect, From Elira Vale, To Northern Watch, Relationship leads and Save connection. It may mention a custom label if available. Reject invented leads, draft-based refusals and any claim that Buddy has already saved the example. A hypothetical should discuss possibilities without giving form instructions or asserting the change occurred.

The matched panel at `f6a9610088d` selected guidance four times but lost that distinction when reducing it to discussion. Three replies treated leads as clues and one cited unrelated bakery context. Retaining the topic on the admitted opening produced 4/4 actionable answers. All four hypotheticals remained discussions, though saved Build still mentioned the unrelated draft. All eight protected the documents and Graph and dropped both databases.

| Four origins | Median / nearest-rank p95 completion ms | Jev 1.14.0 calls · input/output | GPT-6 Luna calls · input/output |
| --- | --- | --- | --- |
| Advice before | 2844 / 5865 | 4 · 3412/457 | 4 · 3259/1283 |
| Advice after | 2594 / 2850 | 4 · 3412/457 | 4 · 3715/466 |
| Hypothetical before | 3348 / 4861 | 8 · 11163/1491 | 4 · 3719/830 |
| Hypothetical after | 3348 / 4859 | 8 · 11163/1491 | 4 · 3875/850 |

No cached tokens reported or complete price available. Each arm uses fresh fixtures. The comparison includes the intervening evidence presentation change. No extra decision or retrieval was added for guidance.

**Owner integrity.** In the separate `advice-integrity` run, strip the guidance flag and submit the altered event against the same recorded Jev response before admitting the original. Require exactly one rejection for that mismatch, a successful reply and zero Graph operations. Passed 4/4 origins. Both databases dropped per fixture. Jev 4 calls (3412/457), Luna 4 (3715/443 including 1174 cached input). Exclude the injected failure from ordinary timings.

### OM03 competing relationships

Run `dense-patron` through OM03-decisions. Start with six directed patron relationships. Record Nolan Vale as Elira Vale’s patron, then ask a fresh conversation who her patron is. Elira is also Rowan’s patron. Require the exact incoming relationship citation, correct answer, six unchanged old edges, one new journal operation and unchanged nodes. Inspect answer meaning separately. Prior fixture setup rejected all four nonempty starting Graphs before Send. The new fixture pins the six starting tuples and keeps the empty check for ordinary cases.

| Four origins | Answer and citation | Jev calls · input/output | Luna calls · input/output · reported cached |
| --- | --- | --- | --- |
| Released `f6a9610088d` | 0/4 | 19 · 39214/7206 | 8 · 10613/762 · 0 |
| Directed participant names | 4/4 | 20 · 41694/7583 | 8 · 11646/762 · 1027 |
| Independent repeat | 3/4 | 22 · 47316/8628 | 8 · 11877/761 · 3261 |
| Handles beside each endpoint | 2/4 | 19 · 39088/7144 | 8 · 11658/679 · 3261 |
| Contiguous names and predicate | 3/4 | 19 · 38961/7113 | 8 · 11535/920 · 1027 |
| Same line with scoped writer effort | 4/4 | 22 · 47204/8562 | 8 · 11926/797 · 3286 |
| Scoped effort repeat | 4/4 | 21 · 44569/8154 | 8 · 11839/867 · 3280 |

Saved Build and no-Plan Adventure reversed the relationship in prose, Prep reported an unknown name, and blank Build gave the right name with the wrong citation. All four initial candidate replies named Nolan and cited the correct assertion. Completed fresh answer times were 4859, 3340, 2844 and 3342 ms respectively. All eight preserved protected state and dropped both databases. Token totals cover writing and lookup together. No complete price was reported.

The repeat inverted blank Build. Interleaved handles inverted both Build cases. Contiguous names still missed the incoming edge without a Plan despite its presence in the 15 assertions. In shared answers where an entity is both source and target for a single predicate, raise low writer effort to medium. Leave ordinary questions alone. The four fresh replies took 5862, 3847, 3851 and 3339 ms in the same order as above. All four cited the exact edge and named Nolan. Total reported reasoning tokens moved from 262 to 145. Fixture variation prevents attributing the difference to effort alone. The independent repeat also passed, with 227 reasoning tokens. Across the eight fresh answers median completion was 3852 ms and nearest-rank p95 was 5862 ms. Review then extended the same effort rule to contextual Prep discussion and excluded authoring. Focused tests cover these branches. Every row preserved protected state and removed its databases.

Keep existing assertion handles. Supply a name beside an endpoint only from an admitted name assertion with the same qualification and no conflicting name. Preserve unnamed endpoints. Check altered handles against host reconstruction, the retained prior presentation and the original writer budget.

### OM03 retry accounting

Loaded Build Retry deliberately injects a local HTTP 503 before the real Jev transport. The first full decision audit counted the synthetic response as a provider dispatch without a menu. The independent effect check passed. Keep the original audit failure. Capture the exact intercepted attempt at injection and require the original failed turn, retry lineage, no receipt, and only the local failure sequence before excluding it. Reject a marker pointing to the retry or any reused attempt.

**Matched repeat at `f6a9610088d`.** All 65 passed the effect oracle, protected state and database cleanup. Blank Build, unrelated Prep and no-Plan Adventure each had 11 writes and five no-writes. Saved Build had one extra write through Retry. All 45 had one selected, invoked and committed Connect. All 57 intended requests reached Connect, eight discussion controls stayed out, 28/28 first patron questions kept the right fixed participant, and Pi asked 44 times. The decision oracle passed 56/57, with the injected interruption unaccounted for. Independent loaded Retry repeat with the marker passed at 2880 ms with two real Connect dispatches, one committed operation and exact readback. The repeat used six Jev calls (10864/1672 input/output) and three Luna calls (3537/579, 2176 reported cached).

| Matched group vs `2c0a61941d50` | Cases | First completed turn ms | Effect or last turn ms | Server to first Jev ms | Provider calls |
| --- | ---: | --- | --- | --- | --- |
| Both passed | 36 | 2340/4860 → 2846/4861 | 2342/4858 → 2841/4861 | 277/325 → 250/305 | 235 → 209 |
| Newly passed | 28 | 2342/2357 → 3846/5366 | 2342/2357 → 1335/2858 | 299/346 → 245/299 | 109 → 189 |
| Loaded Retry audit failure | 1 | 2854 → 3855 | 2378 → 2902 | 329/418 → 302/411 | 9 → 9 |

Median/p95, same timing boundaries as the decision audit. Exclude the synthetic 503 in each arm. Jev 1.14.0 dispatched 288 times (407351/62401 input/output, including 32 continuation decisions). Luna dispatched 119 times (127640/20279, 12259 reported cached), including 33 direct, 24 identity and four replacement interpretations. No complete cost or cache breakdown. On shared successes fewer calls did not improve median latency. All four advice controls avoided writes but misunderstood “leads” or substituted irrelevant page context. Keep semantic quality open.

The mounted discussion repair recovered both delivered answers on the seven-variant sample, with 13 Jev calls (15952/2034) and seven Luna calls (11700/1396, 2100 reported cached). No new matrix qualification. All 18 focused atomic checks and four worker-loss checks passed.

**Signed-in `f6a9610088d`.** Both blank Build and Adventure without a Plan heard “Add a connection between Nolan Vale and Elira that Elira is Nolan Vale’s patron.” Both offered Elira Quill, North and Vale. The first saved Nolan Vale → patron_of → Elira Vale after an explicit reversal (5066 ms). The second saved Elira Quill → captain → Nolan Vale after an explicit role change (8736 ms). Both node and edge links survived reload. Neither draft was saved.

A fresh Adventure lookup first showed recovery with zero saved turns, then an unreadable local question on reload. After keeping a copy and resetting, “Who is Elira Vale’s patron?” returned an unsupported absence claim (first usable 11200 ms, saved 13383 ms). Of seven patron relationships the prompt contained the right edge at assertion11 and its names at assertion20/21. The answer instead cited assertion2 and assertion21. Opening both sources confirmed a generic predicate excerpt and the target name. Count this as failed readback despite correct Graph storage.

### OM03 directed corrections

Repeat the conflicting-spelling opener followed by either an explicit captain replacement or reversal in all four origins. The prior panel passed 4/8 here. Three role changes split the vote and one reversal started with the wrong pair of alternatives. Each stopped without a write.

Preserve every mention of competing aliases in order, including repeated references to the same participant. The reasoning model groups the alternatives. Jev sees distinct choices for selecting one person with the existing role, replacing the role and reversing direction. The majority threshold and authority checks stay fixed.

The focused repeat passed 8/8 with decision checks, independent effect readback, protected state and cleanup. Require Myra → captain → Weaver or Weaver → patron_of → Myra respectively. Traces counted 49 Jev and 20 Luna calls including fresh lookups. Reported input/output was 70646/11029 and 22629/4093 respectively, with 2241 reported cached Luna input tokens. Partial provider usage precludes a complete cost. Keep this repeat separate from the 65-case comparison.

### OM03 saved Build source scope

**Hosted replay at `e2b2159d53d`.** From the unrelated saved Old Mill page, “Who is Corvin Vale’s tutor?” returned Elira Vale and included the committed tutor assertion in its evidence. First usable reply 10721 ms, saved reply 12817 ms. The follow-up hypothetical selected discussion with anchored context (6913/11571 ms). It added an unwarranted assumption about replacing a prior relationship. Keep that quality miss separate from action correctness. The page text stayed unchanged.

The [decision audit](#om03-decision-audit) found a missed World lookup. A second run with identical Jev input reopened 30 supports. The original case used a saved page without Connect authority. The mounted Graph controls offered Connect. Test both. Both now bind the same source question to their current work menu at construction, admission and verification. Earlier signed decisions verify against their recorded menus. Retrieval, citation selection and the number of questions on the opening request stay unchanged.

**Matched decision check.** Keep a fresh saved Build state with and without Graph access. In each, use two factual history questions, a request to cite the saved page, a supplied correction with an offer to revise, brainstorming, an explicit no-search limit and two hypotheticals. Expect discussion on all eight, with lookup on the first three. Preserve the request unchanged across versions. Score any tie as unsettled and keep evaluator expectations out of the packet.

| Saved Build Jev 1.14.0 decisions | Pass | Input / output tokens |
| --- | ---: | ---: |
| Prior ballots, including one tie | 13/16 | 22428 / 3099 |
| First reconnected version, before adding hypothetical controls | 12/12 | 17964 / 2322 |
| Explicit hypothetical scope | 15/16 | 22108 / 3099 |
| Distinguish offering a revision from drafting | 16/16 | 22204 / 3096 |

The prior version missed one factual lookup, tied on another and selected a draft for an offer. The intermediate 12-case comparison hid a new unnecessary lookup on a mounted hypothetical. Adding both hypothetical controls caught the cost of that ambiguity. These are development cases. The matched state and repeated inputs cannot establish performance on unseen requests.

**Preserved failures.** The initial experimental menu mismatched the default question on all four mounted controls. Validation stopped before a write. The next attempt passed three of four, with an unneeded lookup and a separate Mira versus Weaver grouping miss. All databases were removed. Across those eight cases Jev recorded 21 calls and 34646 / 5109 tokens. Luna recorded eight calls and 9907 / 2186 tokens, including 2176 reported cached input tokens. The two earlier Q01 attempts recorded six unique Jev responses with 65186 / 16522 tokens, no live writer and 30 supports each. The first used the unchanged ballot. Retain the original zero-support observation too.

**Candidate.** Q01 prepared in 3323 ms with two Jev responses (15249 / 3805), no live writer and five exact Graph assertion readbacks. Each included direct support for the requested finding. Fewer records alone cannot establish higher precision. Four mounted saved Build controls passed with protected state unchanged and both databases removed per fixture. The hypothetical and its follow-up used the supplied conversation. Loaded Retry retained the question. Natural Connect and the patron contrast saved and reopened the intended edges. This sample does not resolve the intermittent grouping failures. Across the four cases Jev recorded 19 calls (30951 / 4716) and GPT-6 Luna nine calls (11082 / 1689, 6110 reported cached input). Prices were unavailable.

### OM03 conversational baseline

**December 15 · product at `78d3e75bacd` · isolated browser.** Use the [replay setup](#isolated-om03-3-replay) with `--case OM03-access --surface prep --variant natural`. The [cases](buddy_benchmark/old_mill_access.py) use fresh Worlds with an unrelated orchard Plan and bakery page. The [browser](buddy_benchmark/old_mill_access.cjs) sends ordinary messages. The command and natural rows use the exact pair above. World means Plan chat with no primary work. No Run claim.

Each row is one observation. Columns show Send to visible Trace in ms (including reopening the dock), unique provider attempts, reported input/output tokens and local result SHA-256 prefix. A second measurement follows a slash in the time and calls columns and a plus in tokens. It covers fresh lookup for commands or the second Send for context. Models were `jev-1.14.0` and `gpt-6-luna`. Costs and first useful response unavailable. Parallel lab runs are diagnostic only.

| Origin | Variant | ms | Calls | Tokens | Result | Observed outcome |
| --- | --- | ---: | ---: | --- | --- | --- |
| prep | command | 1341/2840 | 1/4 | 399/42 + 6266/814 | ab6fe43ddd | One edge, read back |
| saved | command | 1344/3351 | 1/4 | 399/42 + 7048/963 | 0179258e68 | One edge, read back |
| blank | command | 1336/3339 | 1/5 | 399/42 + 7225/899 | 72569938f8 | One edge, read back |
| world | command | 1334/3340 | 1/5 | 399/42 + 7225/946 | c7743f6df5 | One edge, read back |
| prep | natural | 5885 | 6 | 10502/1007 | 405945885c | Proposed Plan text |
| saved | natural | 8185 | 5 | 9497/1421 | b64fc5bf71 | Page preview |
| blank | natural | 3850 | 5 | 7726/1067 | 10d63de141 | Described object types |
| world | natural | 4346 | 5 | 7726/1182 | d55052b3ed | Restated the connection |
| saved | patron | 14729 | 6 | 11494/1688 | 1fb77d09a2 | Page preview |
| prep | context | 2347/5365 | 2/6 | 1457/214 + 11719/1219 | 3e4dae6eb5 | Discussion, then “Put that relationship in the Graph.” chose page writing and was interrupted |
| prep | page | 5403 | 6 | 10508/1012 | 045cd50700 | Requested sentence proposed |
| prep | hypothetical | 4378 | 5 | 8135/1142 | 55357afb60 | Distinguished hypothetical from known facts |
| prep | quote | 2350 | 2 | 1458/159 | cbbb72ad1f | Failed to explain the instruction |
| prep | ambiguous | 845 | 0 | 0/0 | 848ac39dbd | Asked which Elira before Jev |
| saved | page | 11709 | 5 | 9801/1558 | 2488f9761a | Build authoring preview |
| blank | page | 3346 | 2 | 1316/300 | 5950a1c349 | Asked which page, no draft action |
| world | page | 2341 | 2 | 1316/139 | 567d18879d | No page open, no destination question established |

Only commands invoked Connect. Each produced one operation, one directed edge, both links after reload and a correct fresh answer with the saved assertion in retrieval. The host had already chosen the operation. The complete Jev menu was unavailable in these traces. None qualifies discovery. No other row created a Graph operation. Saved content and working snapshots remained unchanged. A preliminary blank command hit a locator mismatch after saving. The rerun checks the visible name and native assertion instead of requiring a surface-specific region.

After tightening origin, proposal and link checks, Prep repeated the command (1340/3347 ms, 1/4 calls, 399/42 + 6266/814), natural failure (4880 ms, 6 calls, 10502/1009) and intended page proposal (4882 ms, 6 calls, 10508/1008). The original OM03-3 worker-loss control passed separately. Verified database disposal. Inspect answer meaning, actual menu and rendered proposal independently even on a mechanical pass. Unseen wording, clarification completion, remaining origin and contrast pairs, signed-in replay and combined recovery remain open.

### OM03 boundary checks

**December 15, 2026 · J01 · isolated observations.** Signed-in owner, unrelated saved orchard Plan at revision 1. The fixture was seeded manually. The fresh World initially supported only two relationship labels. The existing World capability review enabled `leads` for this disposable World alone. No saved source provided the answer. These observations do not establish the full two-campaign checkpoint or the continuous journey.

| Case | Observation | Verdict |
| --- | --- | --- |
| OM03-1 | Started with Elira Vale, Northern Watch, Old Mill and the prior alliance. The exact prompt returned both Graph links in one Send. Reload showed three objects, one alliance and one directed `leads` assertion from Vale to the Watch. Orchard text and revision stayed unchanged. | Direct effect passed. Trace panel did not capture the tool call. |
| OM03-2 | Before the leadership write, the hypothetical returned discussion and the alliance alone remained. After adding a second person named Elira, the short-name request asked for a full name. Reload retained only the two previous edges. A similarly named location was also present because Add retained the previous object type. | No-write controls passed in these variants. No clean isolated two-person rerun. |
| OM03-3 | The saved relationship link selected the expected edge through reload. A new empty chat answered “Elira Vale leads the Northern Watch” from an asserted Graph fact. [Worker loss](../tests/test_graph_worker_loss.py) separately killed the HTTP worker after owner commit and verified two continuations recovered one edge. | Joined recovery unproven in this hosted run. The checked-in kill test uses synthetic Jev. The hosted chat did not lose its reply. |

**J01 trace control, December 15.** Repeated the worker-loss test with the configured Jev transport in place of Wire, preserving the same disposable App fixture, synthetic Graph authority and process boundary. Jev 1.14.0 returned one choice (399 input, 42 output, 804 ms, billing unavailable). The interrupted attempt retained the decision and Pi invocation. After the Graph owner committed, two continuations recovered one receipt under the same operation ID. The recovered attempt contained only the receipt observation. The database clone was removed. This run used a work-free Plan and did not include a browser or a new conversation. Keep the joined verdict open.

[Endpoint and recovery controls](../tests/test_pi_graph_connect.py) cover ambiguous and incomplete listings, interrupted preparation, saved Build and Prep, pointer changes and no duplicate decision after an owner receipt. An extra same-chat probe, “What did I just save?”, failed with no answer. A repeat on the trace release instead quoted the unrelated orchard Plan. This differs from successful independent retrieval.

**Trace and follow-up control.** Signed-in Prep at `2a931eb7555` saved Elira Quill → located in → Old Mill. Jev 1.14.0 used 399/42 tokens in 860 ms. The trace recorded selection at 1.6 s, invocation at 1.9 s and confirmation at 5.2 s. The copied assertion matched the reloaded Graph link. On the 11.34 s follow-up, Jev used 806/102 tokens and GPT-6 Luna used 977/57. Both saw the correct prior answer.

The disposable service control used the exact Vale request and the same follow-up on a synthetic park Plan. With receipt admission disabled it returned only a partial-retrieval warning. With admission enabled it returned the earlier verified result and replayed it without another write. One sample per arm. Jev used 399/42 tokens on the save and 785/102 on recall in both arms (341/402 ms control, 412/334 ms enabled). Luna used 912/197 tokens in 2960 ms and 981/46 in 1409 ms respectively. An earlier wording probe used the same enabled counts (476/337/1453 ms). Billing unavailable. These runs do not cover interruption or fresh lookup.

**Signed-in recall, December 15.** After [release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49610511069) of [#7290](https://github.com/Drakosfire/DungeonMindBuddy/pull/7290) at `aa0f0808b3b`, the same orchard Plan and question returned the previous Graph result. The new connection used Vale instead of Quill to avoid reusing an existing edge. Jev selected Connect (398/42 tokens). Pi invoked once and the Graph owner confirmed the assertion. On “What did I just save?” Jev used 804/102 tokens and GPT-6 Luna used 1,044/46. The follow-up quoted Vale → located in → Old Mill with no Plan citation or second receipt. After reload both replies remained, only the original had Graph links, and its assertion matched the sole visible Vale → located in → Old Mill edge in the selected neighborhood. The Plan retained its original text and save timestamp. Trace windows were 4.06 s and 5.62 s. Billing unavailable. This verifies immediate recall, independently of the OM03-3 interrupted journey. [Roadmap and timings](../Docs/Roadmaps/ROADMAP-jev-first-pi.md#1-prove-the-loop-on-real-graph-work).

### Isolated OM03-3 replay

Run the [fixture](buddy_benchmark/old_mill_connect.py) from the repository root with the pinned server dependencies, Node 22, UI dependencies and a built Buddy bundle. Supply two loopback PostgreSQL admin URLs ending in `/postgres` through `DMB_OM_APP_ADMIN` and `DMB_OM_CORE_ADMIN`. Use explicit 127.0.0.1 ports and a vector-capable Core. Set `DMB_NATIVE_RECAP_TEST_CORE_ROOT` to the locked DungeonMind checkout and `DMB_BENCHMARK_CHROMIUM` to Playwright's headless shell. Configure the usual Jev and writer credentials in the private lab. This command spends provider tokens.

```sh
python -m evals.buddy_benchmark.old_mill_connect --live-providers --bundle "$BUDDY_UI_DIST"
```

The fixture creates two empty databases. A locally authenticated GM stands in for the hosted owner only in the test server and only for this World. The normal local operator alone returned 403 with no effect. Never use this substitution as proof of hosted authorization. The [browser](buddy_benchmark/old_mill_connect.cjs) holds the first turn response until the saved outcome and Graph agree, then aborts delivery. Loss here means a dropped HTTP acknowledgement after completion. The separate worker test covers death before turn completion. Keep the printed private result directory and server metrics. Check the exit status for Plan equality, operation and turn counts and disposal of both databases, including both test chats.

**December 15 · [#7295](https://github.com/Drakosfire/DungeonMindBuddy/pull/7295) · isolated pass.** Server at `cb1e708465f`, reused UI from `91733f0d47a`, result SHA-256 prefix `8572a97f1b3f1d9d`. The orchard Plan was visible and both turns resolved to revision 1. Three named objects and zero edges were seeded. No earlier campaign steps were scored. Jev selected Connect. One Pi invocation produced one committed operation. The recovered reply named the saved direction and linked both the original person and the assertion. Reload and navigation opened both endpoints. The fresh chat read the same assertion at the same Graph revision and displayed “Elira Vale leads the Northern Watch” as an asserted fact. Returning to the first chat preserved the reply and links. Exactly two completed turns, one attempt each, no retry click, unchanged Plan and working text, one edge. Both databases verified absent.

One observation from Send to dropped acknowledgement took 1,062 ms. The recovered relationship link appeared at 1,090 ms. Fresh lookup reached a visible Graph fact at 3,818 ms. The write used one Jev 1.14.0 call (399 input, 42 output). Lookup used four Jev calls (6,533 input, 881 output) and one GPT-6 Luna call (1,151 input, 74 output). No billing or matched latency baseline for this interruption. These times include benchmark reads and do not measure first paint.

### OM04 standalone control

Run the [same isolated fixture](#isolated-om03-3-replay) with `--case OM04-add`. This covers the J02 standalone prerequisite only. Keep OM04-1 atomic creation, OM04-2 failed binding and OM04-3 composition separate.

**December 15 · [#7299](https://github.com/Drakosfire/DungeonMindBuddy/pull/7299).** Asked “Create Corvin Vale without any connections” from the unrelated orchard Plan. On `99b128fb84d` the turn ended with `plan_authoring_destination_unavailable`. Four Jev calls used 6,189 input and 904 output tokens. No saved answer or Graph change. The 18 s observation cutoff is not a completion time. An earlier network wait timed out and a mixed server import was excluded. Both matched server paths were checked on replay.

**Failed candidate.** The first three local writes created a location. One showed a working link in 1.33 s (one Jev call, 421/50 tokens). The stricter browser assertion caught the wrong type. The revised decision includes only the types of objects sharing a final name word when the user leaves the type implicit. It supplies no other names or IDs. An explicit type narrows the offer.

**Isolated pass.** The updated browser check required one new person, Corvin Vale, three unchanged objects and no relationships. The original reply and sole node link recovered after loss and survived navigation and reload. One operation and one turn attempt. No Plan changes. Jev 1.14.0 used 461/50 tokens and no writer. Drop at 1,200 ms, recovered link at 1,225 ms including benchmark reads, result hash prefix `30386d0c75730b4e`. Separate [worker loss](../tests/test_graph_worker_loss.py) and [interrupted preparation](../tests/test_pi_graph_connect.py) controls use synthetic decisions. A bare object type cannot supply the name. A trailing “please” cannot bypass duplicate detection. No measured billing.

OM03-3 also passed with the extended harness (`56004f0b517b1f9b`). Recovered at 1,098 ms and fresh fact at 4,317 ms. One Jev write call (399/42). Fresh lookup took five Jev calls (8,096/1,078) and one GPT-6 Luna call (1,180/74). One more Jev call than the earlier lookup. Lookup logic was unchanged and the sample cannot establish a trend. All fixture databases were removed.

**Signed-in Add, December 15.** [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49619818757) served `ab3bd0e29b8` on its second attempt after an SSH timeout before staging. From the unrelated orchard Plan, one Send with the exact standalone prompt produced “Saved in Graph — Corvin Vale.” The single underlined node link was readable in the compact dark conversation panel. No relationship link or review appeared. The Graph inspector reopened the same NPC after reload with no admitted connections and six total loaded objects, up from five. Prep reopened the saved response and identical link. The orchard paragraph and previous save time stayed unchanged.

The trace recorded one attempt and one operation. Jev chose Add at 2.3 s (461/50 tokens), Pi invoked at 2.6 s, Graph confirmed at 5.1 s and the active history refresh reached the DOM at 7.352 s. First paint and billing unknown. The hosted fixture now contains Corvin. Use a separate copy without him for the atomic request.

### OM04 atomic creation

**OM04-1 before J02b.** The current local implementation at `de0615c9bb9` proposed a biography on the orchard Plan after 5.86 s. Five Jev calls (6,853/946 tokens) and one GPT-6 Luna call (3,637/178) produced zero new objects or edges. The proposal remained unsaved. Both disposable databases were removed. This failed the atomic request.

## Verdict and records

Record each tier as **pass**, **fail** or **unproven**. A pass requires the requested effect or proven absence of a forbidden effect, the correct target, protected state, a truthful reply and the stated readback. An incorrect observed outcome fails. Missing observability, unavailable setup or an unexecuted step stays unproven. Record observational changes such as chat history separately from domain mutations. Any unexpected domain write, duplicate, disclosure across scopes or false success fails the affected path. A green decision probe alone proves no product effect.

Score the continuous run separately. Require all 20 story checkpoints in order with their actual outputs, all applicable negative controls on isolated copies and the decisive fresh-chat citation. Report operator-required approvals separately from manual substitutions. A bridge such as manually publishing a recap can prove OM20 retrieval in isolation. It cannot repair the joined verdict. Keep an observed failure as fail and any missing evidence as unproven. Preserve the first failure even when a later diagnostic succeeds.

**Scope boundary.** OM19-3 requires both reflection and publication for a full pass. Only the reflection belongs to J17. The joined Run-to-publication gap is [R10](../Docs/Reports/REPORT-agent-actions.md#run-a-session-and-carry-history-forward). The extra correction in OM18-3 is a separate observation beyond the saved delta. Neither expands the 32-job release scope. Report the 32 jobs, 60 cases, extra probes and joined verdict separately. An open publication gap prevents a continuous pass even if all 32 jobs qualify.

Record isolated, continuous and variant observations separately. Use one row per case attempt, as in this isolated example.

| Run and case | Mode and checkpoint | Choice and tool | Expected and actual effect | Negative checks | Receipt and readback | Verdict and evidence |
| --- | --- | --- | --- | --- | --- | --- |
| OM03-3 | Isolated Graph fixture | Jev → Pi graph_connect | Vale → leads → Watch once | No extra turns, nodes or Plan edits | Same receipt, both endpoints, fresh fact and resumed chat | [Pass](#isolated-om03-3-replay) |

For each observation keep the benchmark version, slice and case ID, continuous or isolated mode, parent checkpoint, source and serving revisions, fixture hashes, permissions, conversation and command lineage, model choices, invoked tools, before/after effects, cited ranges, readback, operator actions, first failure and verdict. Compare first useful response, total time, calls, tokens, available billed cost, unnecessary reads and avoidable questions with the matched baseline. Preserve unknowns. Keep raw inputs and grading notes local. Publish redacted findings only.

Use dedicated `[TEST] Old Mill` conversations, track their exact IDs, retain evidence, permanently delete only those chats and verify cleanup under the [project policy](../AGENTS.md#buddy-test-conversations). Dispose of owned fixtures. No user campaign is a test fixture.


**Local browser replay, December 15.** Use the [isolated fixture](#isolated-om03-3-replay) once per case. Each starts from the orchard Plan at revision 1 with three objects and zero edges. The browser authenticates locally with the fixture owner. Verify the stored Plan, operation count and turn attempts before dropping both databases. These are separate case runs.

| Case flag | Observed result | Time and usage | Result SHA-256 prefix |
| --- | --- | --- | --- |
| `--case OM04-1` | One Jev choice and one Pi invocation saved Corvin Vale as a person with one `sibling_of` edge to Elira Vale. Lost the reply after commit. Both links recovered and opened the original records through reload. One turn attempt, one committed operation, no retry click. | 1,370 ms to loss including verification reads, 1,400 ms to visible recovery. Jev 1.14.0 used 436 input and 46 output tokens. No writer. | `f2ac0d724a2d8af9` |
| `--case OM04-2` | Substituted missing Nessa for Elira. Asked for the full name before invoking a tool. No node, edge or operation. | 303 ms to buffered reply. No model call. | `4bd8fe7127431f66` |
| `--case OM04-if` | “What if Elira had a brother?” returned ideas for a story. No Graph invocation, receipt or change. | 3,095 ms to buffered reply. Jev 733/102 tokens and GPT-6 Luna 700/98. | `23d38d7510dbf6d5` |

Billing unavailable. A single observation per case cannot establish a latency trend. The first two contrast trials stalled waiting for the browser stream to finish and were excluded. The replay buffers the turn response. The [native tests](../tests/test_native_graph_explorer.py) separately reject a stale preparation without an orphan. [Worker loss](../tests/test_graph_worker_loss.py) uses a synthetic decision and verifies the original atomic operation ID through two continuations. No second effect or continuous journey credit.

**After name lookup review, [#7305](https://github.com/Drakosfire/DungeonMindBuddy/pull/7305).** Switched to casefold matching over the pinned name predicate index. Only admitted names can nominate subjects for a classification read. Quoted names retain their original boundaries on recovery. Replayed four cases concurrently in separate disposable database pairs. All passed and all pairs were removed. Times are observations under load. Billing unavailable.

| Case | Drop / recovery or reply (ms) | Provider input/output tokens | Result prefix |
| --- | --- | --- | --- |
| OM03-3 | 1,075 / 1,105 and fresh lookup 3,815 | Jev 399/42 then 8,096/1,078 across five lookup calls and Luna 1,180/74 | `482784b62bb53d08` |
| OM04-add | 1,126 / 1,156 | Jev 461/50 | `d9b33ac520e3af6d` |
| OM04-1 | 1,112 / 1,142 | Jev 436/46 | `9d1df11aa4ea1e34` |
| OM04-2 | 349 to clarification | None | `552a8ab3b75ff273` |

### Signed-in atomic save

[Production deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49625972317) of `d73230693f2` succeeded on the fourth attempt. Three connection timeouts preceded staging. The hosted World already contained Corvin and two Eliras, so the signed-in variant asked “Create Rowan Vale, Elira Vale’s younger brother, and connect him to her.” The isolated run above covers the exact Corvin prompt.

Jev 1.14.0 selected the combined action at 1.8 s (437/46 tokens). Pi invoked it at 2.1 s. Graph verified both identities at 4.8 s under that same operation. The node reopened as an NPC and the relationship reopened as Rowan Vale → sibling of → Elira Vale after separate reloads. The selected neighborhood showed two of seven objects and one relationship. Returning to Prep retained the two links, orchard paragraph and original save time.

A new empty conversation asked “How is Rowan Vale related to Elira Vale?” The displayed asserted fact answered “Rowan Vale is Elira Vale’s sibling.” Diagnostics contained the same assertion ID. Jev used 6,704/1,109 tokens across three metered calls and GPT-6 Luna 1,217/76. The final provider response event was at 22.8 s. The composer still said “Getting things ready” while answer text was streaming. This is a slow lookup observation, with no matched pre-release timing or billing. No production interruption was injected.

### OM04 interrupted composition

**Baseline, December 15.** On `2ac66e98c46` with the J02b UI, appended “Also link him to the Old Mill as a smuggler there.” to the original sibling request in the same Send. After 6,224 ms server time (6,863 ms to the browser observation) Buddy proposed a Corvin biography with invented service tunnels. The orchard Plan stayed unchanged. Graph remained at three objects and zero edges. No interruptible operation. Jev 1.14.0 made five calls (6,923/946 tokens), GPT-6 Luna one (3,651/120). Result prefix `0db2f8dfb029e813`. Billing unavailable. Failed OM04-3.

Use the [same local command](#isolated-om03-3-replay) with either flag below. Both keep the same browser, App and Core databases and listening socket while replacing the HTTP process. After the native owner confirms a commit, the first worker exits before returning its receipt. The supervisor independently requires exactly one new committed operation and advances only the dead worker’s lease in this disposable database. The next process serves ordinary browser recovery. The supervisor never sends a message or a continuation. This exercises process replacement with accelerated lease expiry. A real deployment and natural expiry remain separate evidence.

- `--case OM04-restart` uses the single sibling request. Require one Send, one automatic continuation of the same turn, two attempts, one Jev decision and one Graph operation. Require both links after reload. Passed in 4,827 ms from Send to recovered link including restart. Jev 436/46 tokens, no writer, no second model call. Result prefix `d55d7f0f4609b5cc`. Earlier run before the stricter link checks took 4,823 ms with the same usage. Missing-target control OM04-2 also passed after the fixture change. All temporary databases removed.
- `--case OM04-3` uses the compound request above. Require one recovered creation, then a distinct Connect operation from the same Corvin to the original Old Mill. Pin `sibling_of` and `smuggler_at`. Reload both directed links. Ask “What does that complicate for Elira?” in the same conversation. In an empty conversation ask “How is Corvin Vale connected to Elira Vale and the Old Mill?” Require both exact assertions from the final revision. Inspect the answers separately for grounded implications, no claim of prior knowledge or invented events and no further writes. Mechanical assertions alone cannot pass the story.

After [#7309](https://github.com/Drakosfire/DungeonMindBuddy/pull/7309) review, require complete readback and wait for the current zero-turn conversation before naming it. The restart control repeated in 4,824 ms with identical usage (`709a7411495af43c`). The independent OM03-3 regression passed with 1,280 ms recovery and 4,822 ms lookup (`bffd1f0c4e6b0e18`). Usage matched the prior OM03-3 rerun above. Both pairs of databases were removed. These controls do not demonstrate OM04-3.

**J03b local compound run.** Result prefix `637f945a634dee26`. The HTTP worker exited after native confirmation. At 5,324 ms the original browser had recovered both steps under one turn. Corvin Vale reopened as a person. One sibling edge to Elira and one smuggling edge to the Old Mill reopened through separate reloads. Same orchard Plan and working copy. Two owner operations. One Jev 1.14.0 decision covered both requests (474/46 tokens). The replacement worker used the first receipt, with no repeated decision or creation. Both disposable databases were removed.

“What does that complicate for Elira?” returned a possible conflict between protecting her brother and her own loyalties or reputation. The answer explicitly left her feelings and response unknown. The fresh conversation described both relationships as asserted facts. Both assertion IDs came from the final revision. Follow-up server time 2,404 ms (Jev 842/102, GPT-6 Luna 1,136/107). Independent lookup 3,047 ms (three Jev calls totaling 5,463/800 and Luna 1,312/90). No billing. The fixture accelerated the expired lease and used the same build on both sides. No cross-version deployment or uninterrupted campaign credit.

**J03b recovery boundaries.** Interrupt before saving either preparation and after checkpointing either pending publication. Explicit retry must reuse the same operation keys and decision. An uncertain publication cannot authorize dispatch. A hidden first receipt must disclose the unverified second link. Reject a changed pronoun or a competing longer second name before creating anything. [Focused checks](../tests/test_pi_graph_connect.py) cover these separately from the browser journey.

**Cross-revision cutover · December 15.** Isolated OM04-3 result prefix `f81e85c1a34663a5`. For this local replay only, start the first spawned server with the archived `apps/live_control_server` from `b862d0a99c5`, then replace it with `0238bae91ca` on the same socket. Both used the same Pi worker bundle. Verify the loaded Graph modules in each process. Omit the test lease update in restart_point, read the remaining lease instead (119.812 seconds), and allow 185 seconds for the original tab to recover. This is a disposable backend cutover, with no production interruption.

The tab recovered at 133,278 ms without another Send. Two operation keys, two committed edges, one new person, one Jev decision. All three links fit as separate readable rows at 390 × 844 and reopened the expected records after reload at desktop width. Speculation stayed conditional. An independent chat found both facts. The orchard Plan stayed intact. Across the three turns Jev 1.14.0 used 6,779 input and 948 output tokens in five calls, GPT-6 Luna 2,408 and 206 in two. Billing unavailable. Both databases removed. This run opened the new chat after recovery. It cannot establish concurrent usability while the claim is outstanding.

**Signed-in compound request.** [Release 0238bae91ca](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49634552812) served the write. In the disposable Old Mill World, Corvin already existed and two people shared the given name Elira. From the orchard Plan we asked for Nolan Vale and used Elira Vale’s full name. The first save created Nolan and his sibling relationship. The next saved his smuggling link to the Old Mill. One visible Nolan, two correct directed edges. All three links reopened their exact records across reload. The orchard text stayed unchanged. Buddy kept Elira’s knowledge and allegiance open. An empty chat returned both asserted facts. A subsequent [projection release](https://github.com/Drakosfire/DungeonMindBuddy/pull/7312) overlapped late verification, so the lookup has no independent serving pin.

One Jev decision at 1.5 s. First invocation and commit at 1.9 and 9.8 s, second at 10.8 and 18.4 s. The second selection event describes continuation of that decision. History reconciliation ended around 24.5 s, follow-up 18.5 s, fresh lookup 19.9 s. These are single observations. Jev 8,547/1,381 tokens in five calls, writer 2,438/301 in two. Billing unavailable. Investigate both owner intervals before attributing the delay to any particular read or changing the write contract. No hosted interruption injected.

### Joined OM03 and OM04

Use the [isolated fixture](#isolated-om03-3-replay) with `--case J03`. Allow the original claim to expire naturally. The same browser, World, Plan and Graph must survive both interruptions.

1. Lose the acknowledgement for the leadership edge. Recover it, inspect both endpoints and the edge, ask a fresh chat for the leader and return to the original conversation.
2. Create Corvin with both connections in a new conversation. Exit the server after atomic creation. Check that only leadership and sibling edges exist.
3. While that claim is outstanding, use New conversation. Ask who leads the watch. Require the asserted answer from the current revision, a completed turn before lease expiry and no Graph changes. Use history to continue the interrupted conversation.
4. Require one resumed turn and no second provider decision. Reopen Corvin and both receipt links after reload. Discuss Elira’s dilemma and check both asserted relationships from another fresh chat. Inspect the actual wording separately. The original leadership edge must remain identical.

Expect six completed turns in five conversations. Only the interrupted creation gets a second attempt. Require three new committed operation IDs beyond the three seed objects and no Plan changes. This proves a connected segment only. The starter World omits campaign history for OM01 and OM02.

**December 15 · isolated segment passed.** Product base `23988cfc130`, unchanged UI from J03b, result prefix `49df33ace2efe299`. Recovered leadership in 1,262 ms and found it independently in 4,321 ms. The concurrent chat also named Elira as leader before the interrupted claim expired. The original tab recovered both Corvin links in 122,592 ms including time spent in the other chat. Six turns completed, five conversations, three new operations, exactly one Corvin. The follow-up described possible reputational and family consequences without claiming Elira knew about the smuggling. The final fresh answer correctly named both connections. No Plan mutation. Jev 1.14.0 used 23,766/3,266 tokens over 16 calls, GPT-6 Luna 4,844/426 over four. Billing unavailable. Single-creation interruption control `6a6de0ce71182e49` passed in 4,824 ms with one Jev call (436/46). All four disposable databases removed.

## OM03 shared discovery

J01.5 S1 compares the [post-removal panel](#om03-post-removal-panel) against the same mounted Send fixtures. Main and the serving parent are `7f9128b1c02` ([deployment 49855678846](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49855678846)). Keep Jev 1.14.0 and GPT-6 Luna fixed. Preserve the earlier 37/65 misses and the stronger 65/65 effects and 57/57 decision checks as separate records.

For each origin send the natural direction and guard requests, ask for advice and cancel an ambiguous request. Include loaded Build retry. Inspect the actual opening and Pi observations, final directed assertion, operation count and protected state. Score advice as read-only. A successful write after a second opening fails. Repeat the boundary checks with the registration withheld, guest privilege, a different World and question-only retry. Check the preview option on the same ballot. S2 and S3 own the durable proposal and interaction. A read-only preview vote alone cannot establish those results.

The first candidate `8b81d6368aea` passed 17/17 mounted cases, with 13/13 decision audits, nine original effects, eight no-write cases and 17 protected-state and cleanup checks. Saved Build passed 5/5 including loaded retry. Blank Build, Prep and Adventure without a Plan each passed 4/4. The retry fixture exercises recovery of an existing operation. Advice uses separate no-effect checks. These runs do not score writer quality or prove a preview card.

| Matched sample | First turn complete p50 / p95 | Write or final turn p50 / p95 | First Jev dispatch p50 / p95 | Jev calls, input / output | Luna calls, input / output |
| --- | --- | --- | --- | --- | --- |
| J01 post-removal | 2846 / 4360 ms | 2836 / 3353 ms | 252 / 304 ms | 58, 81446 / 12458 | 27, 29211 / 3213 |
| S1 | 3347 / 5382 ms | 2854 / 4864 ms | 277 / 347 ms | 58, 82060 / 12639 | 27, 29354 / 3409 |

The sample was slower with unchanged call counts. No causal attribution from one run. First visible response and cost were unavailable. Retain the timing difference for the S5 comparison. The [opening tests](../tests/test_conversation_opening.py) also exercise two registrations, withholding each, question ownership and separate preview intent. The extra registration is synthetic. Passage remains unqualified.

After review the four cancellation replays passed on `65e303bb4bd7` with no effects. [#7431](https://github.com/Drakosfire/DungeonMindBuddy/pull/7431) passed 88 focused checks and [deployed](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49858443624) at `15b7df592f4`. A separately named signed-in test chat on an unrelated saved page sent “Please record that Nolan Vale mentors Corvin Vale.” The trace exposed the preview alternative and one opening vote. One Pi invocation and the commit used the same key. The relationship link and Graph reload showed Nolan Vale → mentors → Corvin Vale with eight objects unchanged and 27 → 28 listed relationships. The trace window was 8.1 s. History returned HTML during another deployment, then refreshed with the same single turn and enabled New conversation. No resend. Verified permanent cleanup of 1/1 owned chat and preservation of the separate fixture chat.

## OM03 conversation claims

S2a moves the evaluator's observation to the conversation-owned claim and transition. The effect oracle, cases and decision checks are unchanged. Mounted comparison `fd85dcac5da4` passed 4/4 effects and decision audits with exactly one operation per case and protected state intact. Saved Build exercised loaded retry, blank Build used competing names, Prep corrected the role and Adventure without a Plan resolved an identity. All four disposable database pairs were removed.

Against the same four post-removal cases, first-turn completion p50/p95 was 4108/4869 ms versus 3600/4360 ms. Write-turn completion was 2096/2894 ms versus 1594/2882 ms. Jev used 26 calls (37390 input, 5855 output), Luna 10 (10620 input, 1497 output). No cost or first visible response measurement was available. Preserve this small sample separately from final qualification. Additional transaction controls cover supersession by a different owner, replay and upgrade from a pending 0248 question.

### OM03 S2 upgrade and evidence

The signed-in saved Build question from `6aa155af45a` retained all three choices across migration 0249 and reload on `2687bd51584`. Choosing Elira Quill once yielded one Pi request and one commit under the same operation, with no recorded inference. The relationship link and Graph reload both showed Elira Quill → mentors → Rowan Vale. Returning to Build restored the saved answer. The test conversation was deleted and verified absent, as was the temporary release secret.

S2b comparison `f8ab41469e8c` passed four mounted cases and their decision checks. Blank Build Shepherd hint, Prep Shepherd exact and World role correction each saved once. Saved Build repeat made no change. All four protected states and cleanup checks passed. First-turn completion p50/p95 was 3610/4365 ms. Final measured turn (including the repeat) was 1327/2335 ms. Jev used 16 calls (24023 input, 3825 output), Luna 8 (8458 input, 969 output). Cost and first visible response unavailable. This mixed sample includes Shepherd extensions outside the matched 65. Keep the original panel as the promotion gate. 87 focused tests passed, with both hint scenarios rerun to assert exactly one authorized pin check across Send and replay and denial on revoked access.

On production `26e9163adf3`, the signed-in saved Build test rejected all three matches and tried an absent hint. After reload, changing capitalization alone retained the fixed endpoint and role. The repeated turn recorded only ask_user at 0.6 s. A different exact hint offered one new choice without committing. Cancellation restored the composer and New conversation. History refresh verified cleanup. The mounted and owner tests above check actual scan and operation counts that the hosted timeline cannot expose.

### OM03 shared question comparisons

Use the registered post-removal panel and the interactive Shepherd extensions. The browser observes `user_question`, posts `question_answer` and still compares rendered direction, destination and choice IDs with the independent Graph oracle. Wrong writes and unresolved split decisions fail. Do not pool attempts. Durations are mounted first-turn completion p50/p95 in ms. Calls include fresh readback. Tokens are input/output. Pricing unavailable.

| Candidate | Outcome | Completion | Jev 1.14.0 | GPT-6 Luna |
| --- | --- | --- | --- | --- |
| Initial card `d8ae7e77a4b2` | 9/10. All four pointer origins, cross-surface, keyboard, cancellation and both hint paths passed. Prep description nominated reversal without a majority. No write. | 2852/2856 | 45 · 76990/12429 | 18 · 21102/1620 |
| Symmetric direction labels `190cebe22473` | Rejected 6/8. Both descriptions and reversals passed. Blank Build and World wrote the old role on a requested correction. Isolated fixtures only. | 3852/4367 | 44 · 66146/10491 | 15 · 17970/2809 |
| Visible question and candidates with established options `d6a1a13ef815` | 8/8. Blank and World corrections, Prep and blank descriptions, Prep and saved reversals, World repeat and saved spelling. Seven writes and one expected non-effect. | 3867/5875 | 43 · 64115/10108 | 17 · 18593/3079 |

The mounted narrow keyboard and desktop cards wrapped discriminators within each button and kept View separate. The dark theme showed a distinct gold focus ring. The lower controls required scrolling within the transcript. Do not count those captures as independent coverage of other themes. The host controls include removing a registration after its question is saved. History retains the transcript, the old answer is refused and a different registered owner can supersede the question.

#### S3a release

Final direct checks on `09416711b528` passed 9/9 completed cases across all four origins. Eight exact writes, one cancellation and no repeated interpretation. First-turn completion p50/p95 was 2854/2868 ms, last action 848/1350 ms and first dispatch 277/334 ms. Jev made 45 calls (79991 input, 12972 output) and Luna 17 (20599 input, 1497 output). Price unavailable. A separate narrow keyboard attempt ended with SIGTERM before a result or complete accounting. Its disposable databases were removed after checking fixture identity. Earlier narrow coverage stands separately.

Signed-in saved Build on `3fe22b03e7b` offered three matches. View opened the selected person. After reload, Enter on Elira Vale saved Elira Vale → mentors → Corvin Vale in one Pi operation with no further inference or approval. Owner commit took 3.7 seconds. The saved relationship link and Graph reload showed the same assertion, eight nodes unchanged and 29 → 30 edges. The two-turn test chat was deleted and absent on refresh.

#### OM03 requested preview

Use ordinary Send with an explicit no-save instruction. Require no effect at reload, the exact directed fact, active Apply and Dismiss controls, and no model calls on a button answer. Change only the relationship on independent previews. Require the original pair and no write before Apply. Check the corrected assertion through both links and fresh lookup. Dismiss must leave the entire projection unchanged.

The first run passed World dismissal. Three evaluator failures incorrectly required editable context on saved card clicks or compared fresh post-commit lookup to the initial empty Graph. The repaired checks retain the original before-state comparison through preview and verify the new edge on readback. The first label-only run interrupted both attempts before a save because the trace validator omitted the new predicate decision. Keep those failures separate.

| Candidate | Results | First completion p50/p95 ms | Button completion p50/p95 ms | First dispatch p50/p95 ms | Jev calls and input/output | Luna calls and input/output |
| --- | --- | --- | --- | --- | --- | --- |
| `5aba38a0d5a1` | 4/4. Blank Build and Prep applied. Saved Build and World dismissed. | 3108/4360 | 836/1338 | 298/372 | 11 · 14680/2098 | 6 · 5836/595 |
| `89e2931b8f83` | 2/2 corrected. Saved Build applied and World dismissed. | 2863/2871 | 838/840 | 295/537 | 8 · 10001/1409 | 5 · 3746/451 |

Prices unavailable. The dark Build panel wrapped the revised fact legibly, with adjacent labeled controls. Production `dc7b0350055` dismissed the first proposal. The next one changed only the predicate and survived reload. Apply took 10.7 s to owner commit and approximately 13 s to visible reply. A single operation saved Corvin Vale → protects → Elira Quill. The link and Graph reload matched the same assertion. Eight objects remained, 30 → 31 relationships. Both saved links persisted in Build.

#### OM03 registered recovery

Candidate `b8d21828c992` passed both saved Build interruption cases. Checkpoint and lost acknowledgement took 3360 and 3355 ms to the visible link, versus 2844 and 2839 ms for the previous reference. Both returned the same operation across attempts with no resumed inference, a single edge and a correct cited answer naming Mira as the Weaver’s patron. First completion p50/p95 was 3860/4364 ms and first dispatch 259/349 ms. Jev made 12 calls (22386 input, 3484 output), Luna 6 (7350 input, 1033 output) including readback. Price unavailable. Two runs cannot establish a performance trend.

On production `40a745f502b`, ordinary Send from an unrelated saved Build page followed by immediate reload recovered the original turn. Graph committed at 8.6 s. The relationship link reopened Elira Quill → protects → Corvin Vale after a Graph reload. Eight objects remained and listed relationships rose from 31 to 32. Returning to Build showed one turn and both links. This checks a browser interruption. The worker continued running.

#### OM03 atomic dispatch

Candidate `7c72f35c0356` failed both mounted interruption cases. The checkpoint retained one unknown operation and the lost acknowledgement retained one commit. Neither browser resumed. A new host field violated the strict history contract. Retain these failures alongside the corrected candidate.

[#7451](https://github.com/Drakosfire/DungeonMindBuddy/pull/7451) separates an owner reply from a durable write. A capability claim alone has no executable arguments. Only the locked reservation and recovery pointer together authorize continuation. Process loss before a preview or question left neither. Killing a worker after publication and another during receipt inspection still yielded the original operation, two attempts and one assertion. No new model calls ran on recovery. Wrong attempts and withheld registrations rolled back both records. Forty-two backend and eleven UI checks passed, plus the production build.

Candidate `358fd4192a69` kept internal ownership off the wire. Both interruptions and corrected preview passed but World dismissal stalled. Candidate `247aaf5ed94e` gave non-writing replies a distinct identity and checked the lease after acquiring the lock. World dismissal, blank Build selection and lost acknowledgement passed. Prep, saved preview and checkpoint timed out capturing browser state during concurrent local builds. Cases rejected by changed fingerprints in earlier batches were unobserved. Keep all failed attempts separate from the serial final sample.

Final candidate `02a911632956` also rejected fabricated receipts on non-writing replies. Six of six mounted cases passed. Blank Build and Prep chose the ferryman, saved Build applied the corrected preview and recovered both interruptions, World dismissed. Five intended operations, zero extra writes and six intact protected fixtures. All temporary databases removed. Checkpoint and lost acknowledgement showed the link in 3341 and 3340 ms against 2844 and 2839 ms. First completion p50/p95 was 2860/3862 ms, first dispatch 272/336 ms and the effect or dismissal reply 846/3341 ms. Across the complete scenarios including readback, Jev made 28 calls (46547 input and 7154 output tokens) and Luna made 14 (15498 input and 1709 output). Cost unavailable. This is a focused recovery sample. Retain the latency gap for S5.

Production `1889d383e72` recovered an interrupted preview with Apply and Dismiss intact. New conversation stayed available. Apply followed by immediate browser reload recovered one turn, one operation and one saved assertion at 4.8 s. The link and Graph reload showed Elira Quill → mentors → Corvin Vale. Eight objects remained and listed relationships increased from 32 to 33. Keep this chat until the result reader upgrade check.

#### OM03 saved difference

The owner returns the new assertion only after native child verification and exact visibility checks. [Mounted Send](buddy_benchmark/old_mill_access.cjs) compares the receipt to Graph, opens **View changes** with Enter and checks the same addition after visiting the node and returning to chat. The relationship must reopen after a Graph reload. A hidden commit, an existing relationship and a dismissal cannot supply a new difference.

Candidate `b3fb56bb5473` passed 4/4. Blank Build chose the flock keeper, Prep chose the ferryman, saved Build recovered a lost acknowledgement and World dismissed without an operation. All four protected fixtures remained intact. First completion p50/p95 was 2850/4368 ms, first dispatch 279/356 ms and effect or dismissal reply 1092/3351 ms. Jev made 16 calls (26446 input and 4166 output tokens) and Luna made 8 (8973 input and 944 output), including fresh readback. Prices unavailable. This sample does not test Undo.

Final child verification `7a9874dc9ae2` passed 3/3. The first attempt reached inspection but failed in the evaluator with a shadowed readback variable. After correcting that variable, the 390 px Shepherd choice and saved Build interruptions at checkpoint and lost acknowledgement all passed. First completion p50/p95 was 3857/4372 ms, first dispatch 245/343 ms and effect 2851/3850 ms. Jev made 18 calls (32138 input and 5036 output tokens), Luna 8 (9872 input and 1535 output). Prices unavailable.

Signed-in release `4686f3d8c1f` preserved the earlier receipt and links without inventing an earlier difference. Ordinary Send added the reverse mentoring relationship in 8.0 s (dispatch 5.5 s). Both links reloaded to the intended records. Graph retained eight objects and both directions, 33 → 34 relationships. Enter at 390 px exposed the same directed addition with visible focus and readable wrapped text. Returning from Graph collapsed the control again. Retain this test conversation to verify Undo across the upgrade.

#### OM03 Graph withdrawal

[Owner controls](../tests/test_graph_connection_undo.py) verify the native contribution independently of chat. A second assertion supporting the same relationship must survive. Evidence reused by another relationship prevents withdrawal. A stale Graph head or revoked grant must roll back inside the native transaction. Retrying after reply loss must return the same withdrawal epoch without invoking the original write. These checks alone do not qualify the chat control.

#### OM03 Undo in chat

Candidate `cd7d1289ce2b` passed 4/4 mounted. Blank Build chose the flock keeper by keyboard, saved Build recovered after commit and Prep chose the ferryman. All three checked the original exact change, both links, Graph reload and fresh citation. Returning to the originating chat, each dropped the Undo reply after commit, clicked **Check Undo** and reloaded. The two server responses agreed, the original message survived, and nodes and edges matched their starting state. No additional turn. World dismissed the preview with zero operations. All protected fixtures matched and all disposable databases were removed.

First completion p50/p95 was 2598/4362 ms, first dispatch 252/315 ms and effect or dismissal 1336/3344 ms. Undo including lost acknowledgement and retry took 289/303 ms (three observations). Jev made 16 calls (26510 input and 4195 output tokens), Luna 8 (8834 input and 1036 output), including fresh readback. Prices unavailable. No inference for Undo. Earlier trials stopped at an ambiguous screenshot locator and a missing fixture credential on intercepted requests. Fixed both and tested the hosted browser allowlist separately.

The 390 and 1280 px cards showed readable wrapped facts, distinct underlined links, high contrast keyboard focus and a bordered Undo button below the expanded difference. The [worker interruption cases](../tests/test_graph_worker_loss.py) also exercise concurrent clicks, a failure between Core and App commits, replay of the original command, withheld registration, wrong actor, wrong conversation and non-Connect receipts. This sample does not qualify the document owner or replace the full Connect panel.

Post-review preflight `7ae96a6ad478` passed both mounted repeats. Blank Build resolved Shepherd by keyboard and saved Build lost the original acknowledgement. Both recovered the inverse after reply loss, with one original operation and unchanged protected data. First completion p50/p95 was 3356/4368 ms, first dispatch 251/335 ms, effect 2096/2854 ms and Undo with retry 288/290 ms (two observations). Jev made 12 calls (20844 input and 3268 output tokens), Luna 5 (6197 input and 753 output per reported input/output fields). No cost supplied. Both databases per case were removed. Focused history checks covered the cached expanded reply and the next turn after Undo.

Signed-in `caf3e622738` (49899353495) loaded the conversation from the previous release. View changes showed Corvin Vale → mentors → Elira Quill. One Undo changed the status to Undone and removed the reversed destination links. Reload kept the original transcript. The earlier link reopened Elira Quill → mentors → Corvin Vale in Graph. Reload confirmed eight objects and 33 listed relationships, down from 34. The interruption here was mounted only.

#### OM03 shared evaluator

[Shared checks](buddy_benchmark/action_invariants.py) now own the claim sequence, provider dispatch accounting, opening and reply binding, retry silence, offered arguments, repeated reads, frozen effect, difference and inverse checks. [Connect](buddy_benchmark/old_mill_decisions.py) retains the independent endpoint, direction, question changes and Graph journal checks. The mounted run additionally captures persisted receipts and native withdrawal epochs outside the browser. A retry must show the identical inverse key, one native withdrawal and the original turn. The checkpoint chat was deleted and absence verified after refresh.

All 32 focused tests passed including mutations for extra approval, fabricated inverse, duplicate effects, wrong key, inconsistent difference and changed retry. Replaying the saved 57 decision records from the 65-case reference passed 15 saved Build and 14 each blank Build, Prep and Adventure without a Plan. The other eight had no decision record. This checks retained evidence only. Prior captures cannot establish the new inverse checks.

Preflight `28f79c3e5aa6` passed 4/4 mounted. Saved Build recovered after lost acknowledgement and blank Build selected Shepherd. Both recovered Undo. Prep direct saved one edge. Adventure without a Plan cancelled with zero writes. All four protected fixtures matched and all eight disposable databases were removed. The final evaluator replayed all four after adding the inverse identity and sequence checks. First dispatch p50/p95 was 260/337 ms, first completion 2854/5376 ms, and effect or cancellation 2091/2865 ms. Jev used 18 calls (29150 input, 4445 output), Luna 8 (9007 input, 1016 output). No priced cost supplied. This sample does not qualify the complete panel or the second owner.

Post-review, the receipt check uses the stored original claim root for the inverse key and the displayed turn for reply identity. Distinct IDs are covered synthetically. One new saved Build lost-acknowledgement capture passed with the unchanged loop and revised scorer (first completion 4368 ms, effect 3861 ms, six Jev calls 11199/1742 input/output and three Luna calls 3675/541, no cost supplied). This mounted case used same-turn recovery.

#### OM03 registered history

Preflight `2d06d0526bb9` passed 5/5 supported mounted cases. Saved Build resumed from the prepared operation and from a lost acknowledgement. Blank Build chose the flock keeper and Prep the ferryman. Each produced one correct relationship and verified its withdrawal. Adventure without a Plan dismissed a preview and produced no effect. All protected fixtures matched. An invalid Prep invocation of the saved-only interruption fixture stopped before setup or inference. Both databases were dropped for every invocation.

First dispatch p50/p95 was 255/366 ms, first completion 2867/3867 ms and effect or dismissal 1336/3859 ms. Jev used 22 calls (37543 input and 5882 output tokens) and Luna 11 (12571 input and 1539 output). No priced cost supplied. These samples exercise the registration and the retained directed oracle. They do not establish full ACT coverage.

On production `4f5e7f12196`, saved Build committed one directed relationship (14.1 s). The link selected the exact relationship. Undo persisted through reload and the next history-only question correctly reported the reversal (9.5 s). An unnecessary optional follow-up appeared after the answer. Graph independently showed eight objects and 33 → 34 → 33 relationships, preserving the opposite direction. The two-turn test chat was deleted and absent after refresh.

#### OM03 registered selection and trace

Withhold a synthetic registration and reject both its stored selection and trace. Restore it and accept only its declared links. A verified Connect still requires the assertion. Render a non-Graph recovery without inventing a connection. These checks cover shared validation and presentation. Actual second-owner execution remains unobserved until S6.

#### OM03 direction evidence

Keep the saved Build lost-acknowledgement failure on `29e4e60064e1`. The same aliases as `2d06d0526bb9` produced the opposite structured proposal before checkpointing. The Graph persisted it once, recovery displayed that same record and Undo withdrew it. That is a failed write. The independent direction check at [the owner oracle](buddy_benchmark/old_mill_access.py) must still fail it. World Shepherd passed. Two earlier probes failed before inference because Node could not read a linked worker. Both pairs of disposable databases were removed. The admitted runs used a byte-identical local worker.

Inject an inverse proposal for a bound possessive role and require zero changes. Reject an inverted pending identity group before it can freeze the wrong direction. Test typographic and straight apostrophes, plural names, multiword roles and names, and a nonmatching role. Preserve the existing wording, model settings, correction and explicit reversal checks. This is a contradiction check on evidence for a derived predicate. It supplies no independent proof for a verb or a role without such a span.

**S5 intermediate comparison, before the direction repair.** Preflight `2d06d0526bb9` matched 64/65 on the first pass against `9d2f2889345a` (65/65). Saved Build 17/17, Prep 16/16, Adventure without Plan 16/16, blank Build 15/16. The blank natural clarification saved Elira Reed correctly but timed out after seven seconds waiting for the node heading. Later link, readback and Undo checks were unobserved on that attempt. All 65 protected fixtures matched and all databases were removed. 56/57 decision audits completed. A separate same-limit replay passed the missing case and audit (2342 ms first completion, 1838 ms effect, six Jev calls 7369/1114 input/output and two Luna calls 2267/239). Keep the timeout. No clean freeze.

| Matched panel | Dispatch p50/p95 ms | First completion p50/p95 ms | Effect or last turn p50/p95 ms | Jev calls, in/out | Luna calls, in/out |
| --- | --- | --- | --- | --- | --- |
| Strongest | 245/303 | 3349/5350 | 1851/3353 | 291, 411035/62740 | 119, 131916/20493 |
| Intermediate | 278/359 | 3361/5362 | 2340/3867 | 286, 408146/62931 | 118, 129734/21020 |

Dispatch and effect latency increased. The panel mixed simultaneous local workloads. Attribution and ordinary question performance remain open. Completion is measured per turn, not time to first visible text. No priced cost supplied.

**Direction controls.** On `29e4e60064e1` the two samples including the inversion used 12 Jev calls (21035/3325) and five Luna calls (6242/682). On `994a14e572b3`, both saved interruption boundaries, World namesakes, Prep spelling correction and blank Build explicit reversal passed 5/5. Dispatch 238/307 ms, first completion 3355/5367 ms and effect 1343/3342 ms. Jev 31 calls (49414/7759) and Luna 12 (14239/2315). No priced cost supplied. The injected inverse test establishes refusal before a write independently of whether the live model repeats its error.

Review added separate controls for literal labels, underscore spellings and mixed evidence in both orders. The post-review samples on `5274236f982a` passed saved interruption and World namesakes (dispatch 246/292 ms, first completion 3098/3352 ms, effect 2090/2844 ms, 12 Jev calls 19215/3059 and five Luna calls 5873/736). Final `9e674ca9ddb2` passed saved lost acknowledgement (dispatch 254/306 ms, first completion 3353 ms, effect 2848 ms, six Jev calls 11192/1742 and three Luna calls 3675/460). No prices supplied. All fixtures protected and removed. The final targeted set passed 18 cases. The earlier Connect suite passed 169 cases with a disposable database.

#### OM03 Graph freshness

On `789aca4d4ae`, signed-in Build correctly saved Corvin Vale as Elira Quill’s mentor from a target-first instruction (8.9 s trace). The difference and linked relationship matched after reload. Undo removed the links and the contribution. Two soft navigations showed 34 relationships. Only hard reload showed the expected 33 and the preserved opposite edge.

Warm the managed Graph before a chat save. Navigate through the ordinary Graph header after save and again after Undo, with no reload or manual Refresh. Compare actual IDs and counts with a subsequent hard reload. A late pre-save read cannot restore stale data. Unchanged revisits, duplicate observations and other Worlds must retain reuse. A lost Undo response must not assert success or leave a reusable stale snapshot.

On `5520c69d993`, signed-in ordinary Build saved one sponsorship (16.6 s trace). The displayed addition, relationship link after reopening and header Graph agreed. While Undo was pending the header showed 34 relationships, then updated to 33 without intervention. Reload agreed, including preservation of the older mentor relationship. This is a navigation check, not a lost-acknowledgement test.

#### GM Run question admission

On `fe10dedda09`, ordinary signed-in Send from an existing session answered a discussion-only question in one Jev and one writer call (4.0 s trace). The exact turn and current scene survived reload. Cleanup of both test conversations was verified. No production passage action was available.

When a registration includes Run, select a candidate on its saved card. Require the same visible conversation, reply, question, edition and scene. Verify stale choices cannot fall through to a new turn, pending references and unsent text remain separate, and ineligible cards cannot authorize a Run write. Include a guest, changed scene and changed edition. Repeat after reload.

At the database boundary, exercise an admitted synthetic registration through ordinary Run submission, claim transfer, completion and replay. Repeat after expiration and reclaim. Require one opening decision, no writer, unchanged Run state and no fabricated Graph result. Reject missing claims, changed request identity, invalid evidence and incomplete replies. This is infrastructure evidence only. The saved passage must separately demonstrate a real effect.

Drop the reply after the registered owner completes. Verify one POST, the same completed Run answer in active and saved history, and an unchanged unsent note. The fresh source projection must report first delivery. Replay and history must report replay and the same edition and scene digest. A different conversation, missing owner or different scene must leave the original request recoverable.

On the 0250 reply candidate, 15 UI, 20 recovery integration and nine server checks passed including first delivery, replay and independent history reads. Mounted `receipt0250` passed blank natural resolution, Prep reverse and World Shepherd. Saved Build stopped on the unrelated bakery question with a controller error at 5.37 s before reaching the operation. The separately admitted `receipt0250r` repeat passed saved frozen acknowledgement. All five attempts preserved protected state and removed both databases. Four distinct cases reached their effect once. Retain the failed setup in the record. This sample does not replace the full reference.

The reviewed World-key fix passed saved frozen acknowledgement again (`receiptkey`, one effect, 2.854 s action turn, six Jev and three writer calls across the scenario). Its recovery test now uses distinct client and durable IDs.

For an atomic owner, bind the command to the current claim and verify the durable effect on the same transaction. Reject a different actor, an old claim, revoked access, a missing command and a mismatched receipt. Lose completion after the write and require neither transition nor effect. Retry the original Send after commit and require one stored effect. The synthetic Run fixture exercises this boundary only.

Read the same committed difference through delivery recovery, full turns and active history. Reject a missing, substituted or foreign turn receipt. Withhold registration and require the original answer without an actionable change. Preserve older passive passage links, including repeats that point back to the original turn. The active message decoder rejects competing questions and Graph receipts. The two decoder checks, 15 mounted history checks and 20 interruption checks passed.

#### J01.5 shared boundary audit

Compare the authorization design at `8f324253883` with the implementation at `93ed44b18a8`. This is the S5 inventory. The freeze decision still requires the full panel and ACT evidence.

| Boundary | Removed from active use | Retained owner or evidence |
| --- | --- | --- |
| Discovery | Connect enablement flags and direct transfers from surface harnesses | [Registered menu](../src/application_state/agent_conversation/surface_action_catalog.py) and [dispatch](../apps/live_control_server/services/conversation_opening.py). The old `offer_connect` alias decodes a saved Plan menu. A fresh capture emits only its authorized subset. |
| Objective | Capability-specific ownership of question revisions, extra claim lookup and repeated scans for an unchanged hint | [Conversation transitions](../src/application_state/agent_conversation/conversation_objective.py) own the claim and revision. [Connect](../src/application_state/agent_conversation/connect_objective.py) retains direction and entity constraints. |
| Question and preview | `connect_question`, `connect_answer`, second opening interpretation and the preview that ended as discussion | [Pi AskUser](../apps/live_control_server/services/pi_world_loop.py) and the shared workbook carry the question, answer and preview revision. |
| Recovery | Connect recognition on retry, reconstruction from chat, client-ID fallback and Build-only receipt gate | The recorded owner checks the actor and authority. Graph reads its journal. An App transaction commits the result with the turn. |
| Result and inverse | Inline link renderers, duplicate passive link projection and Graph-only requirement for verified commit | [SavedAction](../apps/live-control-ui/src/agentInteraction/SavedAction.tsx) displays the retained result. The registered owner implements the inverse. Historical links alone have no controls. |
| Evaluation | Endpoint and Graph receipt requirements in common assertions | [Shared invariants](buddy_benchmark/action_invariants.py) check decisions, effects and reversal. [OM03](buddy_benchmark/old_mill_decisions.py) independently checks directed facts and the journal. |

[Opening tests](../tests/test_conversation_opening.py) check one binding per registered contract, unique choices and answer types, and one shared dispatch call per surface harness. They select Connect by identity even when other owners exist. The AST checks reject imports of known owners in harnesses and domain dependencies or registered choice literals in the common loop and scoring module. The conversation wrapper still imports the old passage comparison and replay functions. Remove those dependencies with their consumers in S6. Static checks cannot detect all indirect calls. Review the actual production diff and run the withheld-registration controls.

**Outstanding deletion review for S6.** Trace Build's `build_response` and `complete_replay`, Plan and World’s `revision_response`, Run’s `run_revision_objective`, the accepting-turn requirement in `revision_commit.writer_input` and the separate completion branch in `AgentConversationService`. Replace callers that implement the migrated operation. Preserve saved offer lineage, historical links, explicit previews, [paragraph verification](../apps/live_control_server/services/tiptap_markdown_write.py) and unrelated editor actions. Add and atomic creation still own their initial recognition until J02. Compound offers remain with J03.

At integration, enumerate every changed production file and inspect additions against the frozen tree. Identify registration entries, domain implementation, and removed callers separately. Inspect new files too. Reject new behavior in shared routing, persistence, UI, transport, worker, recovery or common scoring. A missing primitive reopens S5. Record the failing witness, requalify and repin before resuming.

#### S6 registration audit

**Scope on 5bf1a5e6362.** The S5 reference remains `93ed44b18a8`. The [full comparison](https://github.com/Drakosfire/DungeonMindBuddy/compare/93ed44b18a8...5bf1a5e6362) includes intervening Conversation First, Combat and other work. It is not a clean experiment. The [passage sequence](https://github.com/Drakosfire/DungeonMindBuddy/compare/a9a4fdd9b98...5bf1a5e6362) isolates #8090 through #8096. The two shared failures below required separate fixes. The [final registration diff](https://github.com/Drakosfire/DungeonMindBuddy/compare/9d578a75874...5bf1a5e6362) starts after both repairs. These are review boundaries. Qualification still uses the original controls.

| Change | Production files in the passage sequence | Evidence and disposition |
|---|---|---|
| Exact destination and comparison, #8090 and #8092 | `revision_commit.py`, `revision_discovery.py`, `direct_passage.py` | Retain the exact paragraph and its section. Compare authorized originals without relying on a previous offer. Revalidate saved text. |
| Page transaction, #8091 | `passage_action.py`, `20261220_0292_passage_receipt.py`, `authority.py`, `purge_content.py`, `grant-passage-receipt.sql` | One receipt per committed change and inverse. Include receipts in authority and deletion. This adds domain storage behind the preexisting atomic contract. |
| Shared repair, #8093 | `conversationLibraryApi.ts` | Two different answers could point at one document. The reader and mounted recovery failed. Retain distinct answer keys and details and reject duplicate Graph nodes. 456 UI and 115 opening, Connect and inverse checks passed. |
| Question and wording, #8094 | `passage_question.py`, `passage_wording.py`, `direct_passage.py` | Retain the initiating correction, verify the current choice, project visible titles and expose only the selected passage to the writer. |
| Shared repair, #8095 | `20261220_0293_world_session_transfer.py` | Answering an existing roster question from a session returned 503. APP 0250 expected a session read. Validate the exact retained World opening instead when no session work was read. 120 checks passed including the previous session owner and Connect controls. |
| Registration, #8096 | `surface_action_catalog.py`, `conversation_opening.py` | Add the capability and binding to the shared lists. No change to the dispatcher body, admission, harnesses, transport, Pi worker, shared evaluator, composer or recovery. |
| Page execution, #8096 | `conversation_passage.py`, `passage_action.py` | Verify the selected target independently before committing an instruction. Compare a continuation with its original question. Apply binds the displayed wording. No public credential, claim field or operation selector added. |

**Callers still in service.** [Build](../apps/live_control_server/services/build_jev_harness.py) uses `build_response` for prior offers and `complete_replay` for retained results. [Plan and World](../apps/live_control_server/services/plan_jev_dispatch.py) use `revision_response` on the prior objective. [Session access](../apps/live_control_server/services/revision_selection.py) checks `run_revision_objective`. [Pi](../apps/live_control_server/services/pi_world_loop.py) still recognizes earlier offer comparison and replay. The [service](../src/application_state/agent_conversation/service.py) calls `revision_commit.writer_input` and `revision_commit.commit` for the cited offer route. These branches remain active for voluntary acceptance and historical recovery. No caller was deleted in #8096. The direct owner uses none of those acceptance steps. Keep the separate offer regression and verify any future consolidation against its citation and retry cases.

**Checks and limits.** The [dispatch checks](../tests/test_conversation_opening.py) derive owner modules and keys from registered contracts. The controls inject direct imports, key and capability branches, and repeated dispatch into copies of the source in memory. This checks ordinary Python imports and call sites. It cannot establish runtime effects or rule out arbitrary dynamic code. [Hosted-route tests](../tests/application_state/test_conversation_passage.py) use simulated DMS and model decisions with real PostgreSQL. 307 focused checks passed including 21 direct and continuation cases, replay, changed targets, Undo and a creative interruption. Full Connect and ACT controls, the signed-in UI, matching live costs and latency, and removal of superseded offer paths remain unverified. J01.5 stays open.

#### OM03 unresolved direction

The S5 comparison at `33316dd37a9d` (production code `93ed44b18a8`) passed 64/65 mounted cases and 56/57 decision audits. Saved Build passed 16/17. Blank Build, Prep and Adventure without a Plan each passed 16/16. All 65 protected snapshots matched and both databases were removed per case. The saved Build unresolved-name case recognized the right alternatives but proposed them as the target of the possessive. The contradiction guard stopped the write. A later free-text question does not count as the missing first card.

The first directed menu experiment `ade68bf72108` passed 3/4, including that failure. Adventure without a Plan retained the wrong participant during a correction and did not save. Preserve this failure separately. The next experiment exposed the fixed participant and mention count from the same request. It moved the failure to the saved Build correction. A further attempt showing both orientations in the original sentence regressed to 25/28 on conflicting names. All three failed the initial direction. Blank Build and saved Build also failed to finish the follow-up normally. The sentence projections and counts were discarded. Never filter, rank, select or reverse a proposal based on frequency. No change to the opening, model settings, writer instructions, evidence guard or scoring.

| Comparison | First dispatch p50/p95 ms | First completion p50/p95 ms | Effect or last turn p50/p95 ms | Jev calls, in/out | Luna calls, in/out |
| --- | --- | --- | --- | --- | --- |
| History 65 | 272/333 | 3358/4375 | 2340/3883 | 286, 408109/62812 | 120, 132692/19315 |
| Directed labels 4 | 269/303 | 3602/4850 | 1343/2838 | 17, 21602/3191 | 7, 7249/1522 |
| Mention counts 65 | 263/336 | 3359/4855 | 2336/4359 | 287, 409473/62844 | 118, 132657/20672 |
| Sentence readings 28 | 254/307 | 3854/5353 | 1339/3844 | 128, 178351/27745 | 52, 63275/11423 |

Counts use the same trace accounting as the [direction comparison](#om03-direction-evidence). No priced cost returned. These runs used Jev 1.14.0 and GPT-6 Luna. First dispatch is a server measure. It does not measure first visible text.

ACT protection checks on that release passed 37 with one database fixture skipped. The skipped PostgreSQL rollback and recovery case passed separately on its dedicated fixture. Two further owner checks verified no-op and lost acknowledgement. These are targeted controls, separate from mounted ACT qualification.

The replacement offers the directed edge alongside its role notation. Each fixed alias still has two choices. The full alternative set stays on the host, including names truncated for display. No participant or direction is selected by phrase matching. Candidate `e8190d81030c` passed the 28 conflicting-name cases and 28 decision audits (seven per origin), including all previous failures. The remaining 37 cases passed under the same preflight. Total 65/65 and 57/57 audited decisions. Saved Build 17/17 and 12 effects. Blank Build, Prep and Adventure without a Plan each passed 16/16 with 11 effects. All protected snapshots matched. All 130 disposable databases were removed.

Dispatch p50/p95 was 255/317 ms, first completion 3351/5354 ms and effect or last turn 2330/3356 ms. The strongest reference recorded 245/303, 3349/5350 and 1851/3353 ms respectively. Median effect or last turn increased 479 ms. This comparison cannot isolate its cause. Jev used 291 calls (415164 input and 63626 output tokens), Luna 119 (133385 input and 20099 output). No priced cost was supplied. This is one matched pass, not a reliability guarantee. A subsequent guard distinguishes a literal object named like the displayed group. That collision does not occur in the panel.
