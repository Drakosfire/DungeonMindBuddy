# What a GM can delegate to Buddy

[Filter the action matrix](agent-actions.csv) · [Implementation inventory](REPORT-buddy-operation-inventory.md) · [Pi execution audit](REPORT-pi-operation-access.md) · December 15, 2026 · [Baseline](https://github.com/Drakosfire/DungeonMindBuddy/tree/46cbdee826e)

The [Jev-first Pi roadmap](../Roadmaps/ROADMAP-jev-first-pi.md) tracks delivery against the frozen 32 app-supported requests. This report records current availability.

**Buddy can research and draft across the World. Its ability to change the World, prepare playable material and run a session is much narrower.** Of 72 selected GM requests, chat can deliver 17 within the stated scope, help with 17 and cannot carry out 38. Of those 38, **30 already work through the app**, four have some underlying pieces and four remain ideas. In the CSV filter App to Yes and Chat to No.

The [Graph access audit](../../evals/old-mill.md#graph-conversation-access) found sentence gates on G01–G03. Connect now uses the shared World opening. G01 and G02 still require recognized commands. G02 and G03 remain in the frozen 32. G01 was an existing command and remains a required preservation check. Consider one prep session using the recognized wording. A GM can ask about a place, have Buddy create a person connected to it and ask about the connection in a fresh conversation. If both objects already exist, the GM can name them and ask Buddy to save the relationship directly from Prep. Buddy can draft the next scene, but the GM still wires its choices, prepares the encounter and starts the session. Those are separate decisions about agent access.

## How to read the matrix

Each row names an outcome the GM could delegate. **App** includes the ordinary product, including chat. **Chat** measures what a request can accomplish, regardless of which service handles it. Read the verb literally. A draft counts as success when the GM asked for a draft. A draft alone is partial when the GM asked for a saved change.

| Status | App | Chat |
| --- | --- | --- |
| Yes | An implemented path exists within the stated scope. | Buddy can deliver the requested outcome in conversation under the stated conditions. |
| Partial | Components exist, but the whole outcome is incomplete or unproven. | Buddy performs a meaningful step. A person must finish, or there is a known coverage gap. |
| No | No delivered path found for this outcome. | No matching conversational execution found. Advice, unrelated prose and instructions to use a control do not count. |

**Route** identifies the path for the conversational part. **Pi** means Buddy uses the Pi conversation loop with host-selected actions. **Handler** means a separate command or service. **Mixed** means a combination of conversation and host or client logic. **Review** means a review workflow exists but Pi selection is unverified. **None** means no qualifying conversational action. The [runtime trace](REPORT-pi-operation-access.md#trace-from-the-user-to-the-result) explains why an answer, a proposal and a verified commit carry different evidence.

The **Basis** column pairs a source with operation IDs in the inventory. IDs on incomplete rows identify the nearest existing pieces. An idea or historical story explains the requested outcome. Current owners, [release evidence](../Roadmaps/README.md), the [action catalog](../../evals/plan-authoring-benchmark.md#action-catalog) and the Pi audit determine availability. These are implementation judgments, not pass rates or fresh live tests of every row.

## Chat coverage by outcome

| Area | Yes | Partial | No | Total |
| --- | ---: | ---: | ---: | ---: |
| Research and conversation | 9 | 3 | 1 | 13 |
| Write and revise sources | 3 | 5 | 3 | 11 |
| World memory and sources | 0 | 4 | 7 | 11 |
| Prepare an Adventure | 1 | 2 | 8 | 11 |
| Creatures and encounters | 2 | 1 | 5 | 8 |
| Images and maps | 1 | 2 | 5 | 8 |
| Run a session and carry history forward | 1 | 0 | 9 | 10 |
| Total | 17 | 17 | 38 | 72 |

## Research and conversation

| ID | What the GM asks Buddy to do | App | Chat | Route | What happens today | Basis |
| --- | --- | --- | --- | --- | --- | --- |
| Q01 | Discuss ideas without changing anything | Yes | **Yes** | Pi | Blank Build and Prep work. No save required. | [World](../Roadmaps/ROADMAP-world-first-authoring.md) · C1.2, C1.3 |
| Q02 | Read the current draft alongside a saved reference | Yes | **Yes** | Pi | Uses supplied working text and authorized evidence. Reading leaves the edit target alone. | [Read](../Design/DECISION-action-and-retrieval.md) · C2.1, C2.2 |
| Q03 | Find a saved account by description and cite the supporting paragraph | Yes | **Partial** | Pi | Source selection can miss and citations can cover the whole document. | [Proof](https://github.com/Drakosfire/DungeonMindBuddy/blob/46cbdee826e/Docs/Reports/REPORT-pi-conversation.md#L1766) · B5.1, C6.1 |
| Q04 | Explain a person, place or threat and its relationships | Yes | **Yes** | Pi | Answers from admitted evidence. No guarantee of exhaustive Graph traversal. | [Stories](../Design/UX-STORIES-hermes-campaign-authoring-foundation.md) · G2.1, G2.6, G5.1 |
| Q05 | Find a newly saved connection in a fresh conversation | Yes | **Yes** | Pi | A fresh chat found the directed relationship after reload. Exact source granularity varies. | [Graph](../Roadmaps/ROADMAP-graph-writing.md) · G5.1, G2.6 |
| Q06 | Explain what changed across sessions and what still needs prep | Partial | **Partial** | Pi | Recap lookup and chronology exist. A complete change report with unresolved threads is unproven. | [Stories](../Design/UX-STORIES-hermes-campaign-authoring-foundation.md) · G2.2, G2.3, I1.9 |
| Q07 | Trace a moving location across campaigns without merging namesakes | Partial | **Partial** | Pi | Cross-campaign retrieval exists. Following every role, event and gap in the arc remains open. | [Arc](../Backlog/IDEA-connected-campaign-arcs.md) [Graph](../Roadmaps/ROADMAP-graph-writing.md) · G2.2, G2.3 |
| Q08 | Answer a rules question in the context of this scene | Yes | **Yes** | Pi | Combines admitted rules passages with World or scene evidence where available. | [Read](../Design/DECISION-action-and-retrieval.md) · C8.4, C8.5, R2.8 |
| Q09 | Ask about an exact PDF capture | Yes | **Yes** | Handler | The user supplies the region. The capture handler reads it separately from Pi. | [Audit](REPORT-pi-operation-access.md) · D1.3, D1.5, D1.6 |
| Q10 | Ask one focused question and resume the intended change | Yes | **Yes** | Mixed | Choice and free text paths exist. Some clarification occurs before Pi. Terse replies depend on retained context. | [Goals](../Design/GOALS-conversation-experience.md) · C2.3, C2.4, B5.2 |
| Q11 | Draft alternative versions in conversation | Yes | **Yes** | Pi | A chat draft can persist without editing a page. Independent editing of every prior draft remains unverified. | [Workflow](../Backlog/IDEA-aw-workflow-capabilities.md) · C1.4, C2.5 |
| Q12 | Propose a checklist for a larger job | Yes | **Yes** | Pi | The author can change and continue a selected discussion or insertion step. | [Audit](REPORT-pi-operation-access.md) · C5.1, C5.4 |
| Q13 | Execute the checklist across tools and resume from the last saved result | Partial | **No** | None | Continuation is user-selected. No general chain consumes each saved identity to choose the next action. | [Shared](../../Backlog.md#idea-shared-agent-actions-across-surfaces) · C5.4, C4.3 |

## Write and revise sources

| ID | What the GM asks Buddy to do | App | Chat | Route | What happens today | Basis |
| --- | --- | --- | --- | --- | --- | --- |
| B01 | Start the first passage on an unsaved page or Adventure | Yes | **Yes** | Mixed | A valid local draft can receive text before first save. The author still owns persistence. | [World](../Roadmaps/ROADMAP-world-first-authoring.md) · B1.1, B4.2, P1.1, P1.5 |
| B02 | Propose a targeted rewrite or insertion on the current Build page | Yes | **Yes** | Pi | Produces a suggestion for a valid target. A missing selection can still block a replacement. | [Goals](../Design/GOALS-conversation-experience.md) · B4.1, B4.2 |
| B03 | Apply and save that ordinary suggestion to the current page | Yes | **Partial** | Pi | The editor applies the proposal and owns save. A chat request alone cannot generally persist the page. | [Shared](../../Backlog.md#idea-shared-agent-actions-across-surfaces) · B4.4, B1.8 |
| B04 | Accept an offered correction to another saved source from here | Yes | **Yes** | Mixed | One eligible paragraph can commit once and return a link after revalidation. Fresh targeting outside the retained offer is a separate problem. | [Proof](https://github.com/Drakosfire/DungeonMindBuddy/blob/46cbdee826e/Docs/Reports/REPORT-pi-conversation.md#L1766) · B5.1, B5.3, B5.4 |
| B05 | Turn this discussion into a new saved lore page | Yes | **Partial** | Mixed | A draft and save review exist. Confirmation owns persistence. | [Workflow](../Backlog/IDEA-aw-workflow-capabilities.md) · B4.7, B4.8 |
| B06 | Rework a long discussion into a page while preserving exact citations | Yes | **Partial** | Mixed | Historical save exists. Three carryover checks failed before proving source continuity. | [Audit](REPORT-pi-operation-access.md) [Catalog](../../evals/plan-authoring-benchmark.md#action-catalog) · B4.7, B4.8 |
| B07 | Create a connected page from this saved location | Yes | **Partial** | Pi | Buddy can stage the page and connection. A person confirms the pair. | [Catalog](../../evals/plan-authoring-benchmark.md#action-catalog) · B4.9, B4.10 |
| B08 | Change only one table row and preserve its neighbors | Yes | **Partial** | Pi | Markdown drafting and a controlled row save exist. Reliable ordinary chat targeting and persistence remain open. | [Workflow](../Backlog/IDEA-aw-workflow-capabilities.md) · B2.4, B4.2 |
| B09 | Lay out a page with columns, callouts and artwork | Yes | **No** | None | The composer owns layout. Markdown alone cannot issue layout operations. | [Shared](../../Backlog.md#idea-shared-agent-actions-across-surfaces) · B2.3, B2.8, M3.3 |
| B10 | Tag this page with an existing World object | Yes | **No** | None | A reference placement review is not evidence that chat applies a persistent context tag. | [Graph](../Roadmaps/ROADMAP-graph-writing.md) · B3.2, B3.4 |
| B11 | Copy this saved page into an Adventure | Yes | **No** | None | The copy control creates separate Adventure work. No equivalent chat dispatch found. | [Catalog](../../evals/plan-authoring-benchmark.md#action-catalog) · B3.5 |

## World memory and sources

| ID | What the GM asks Buddy to do | App | Chat | Route | What happens today | Basis |
| --- | --- | --- | --- | --- | --- | --- |
| G01 | Create a named person or location and connect it in one commit | Yes | **Partial** | Pi | Recognized commands saved a person and sibling edge atomically. A second link survived recovery, but discovery depends on fixed creation and follow-on wording. | [Contract](../Design/DESIGN-source-to-world-authoring-interaction-contract.md#explicit-create-and-connect-commands-in-chat) [Old Mill](../../evals/old-mill.md#om04-interrupted-composition) · G3.3, G5.2 |
| G02 | Create a standalone World object | Yes | **Partial** | Pi | Recognized commands saved one standalone object. Equivalent ordinary wording missed discovery before Jev. | [Old Mill](../../evals/old-mill.md#om04-standalone-control) · G3.1 |
| G03 | Connect two existing objects with a directed relationship | Yes | **Partial** | Pi | Signed-in natural requests from saved and empty Build and Adventure saved four directed relationships. Reload and fresh chat verified all four. Signed-in clarification preserved caretaker in Adventure and corrected the role and direction in Build. Both links survived reload for each save. Local Build Retry with a loaded catalog saved the patron edge once. Conflicting spellings and hosted loaded catalogs still require verification. | [Old Mill](../../evals/old-mill.md#om03-shared-opening) · G3.2, G3.4 |
| G04 | Publish a supported relationship from a saved document | Yes | **Partial** | Review | A review path exists. Direct publication from an ordinary Build decision is unavailable. | [Catalog](../../evals/plan-authoring-benchmark.md#action-catalog) · G5.3, G5.4 |
| G05 | Record a deliberate fact with its supporting passage | Yes | **No** | None | Manual knowledge publication has its own evidence and confirmation flow. | [Stories](../Design/UX-STORIES-hermes-campaign-authoring-foundation.md) · B7.1, B7.3 |
| G06 | Correct a misspelled name in one recap occurrence | Yes | **No** | None | The review workbench owns occurrence changes. General prose replacement does not correct extracted identity. | [Workflow](../Backlog/IDEA-aw-workflow-capabilities.md) · I2.4, I3.3 |
| G07 | Resolve a candidate to an existing identity or reconcile duplicates | Yes | **No** | None | Review and merge provenance exist. No conversational identity commit found. | [Workflow](../Backlog/IDEA-aw-workflow-capabilities.md) · I3.4, I5.8, I5.9 |
| G08 | Replace a disputed published claim and retain prior evidence | Partial | **No** | None | Automatic source withdrawal handles some changes. Arbitrary governed replacement and historical inspection remain open. | [Workflow](../Backlog/IDEA-aw-workflow-capabilities.md) [Graph](../Roadmaps/ROADMAP-graph-writing.md) · I3.5, I3.9 |
| G09 | Find missing relationships proactively and explain the support | No | **No** | None | Deferred background suggestion idea. On-demand discussion and automatic source extraction solve narrower tasks. | [Ideas](../../Backlog.md) · G5.1 |
| G10 | Turn a PDF region into a saved Adventure event | Yes | **No** | None | Capture, event review and commit exist separately from asking about the region. | [Catalog](../../evals/plan-authoring-benchmark.md#action-catalog) · D2.2, D2.3 |
| G11 | Extract a creature from a PDF and publish its mechanics | Yes | **No** | None | The dedicated workflow validates the interpretation and saves a creature or revision. | [Inventory](REPORT-buddy-operation-inventory.md) · D3.1, D3.6, D3.7 |

## Prepare an Adventure

| ID | What the GM asks Buddy to do | App | Chat | Route | What happens today | Basis |
| --- | --- | --- | --- | --- | --- | --- |
| P01 | Explain this Plan and read another card without changing focus | Partial | **Partial** | Pi | Focused context and a visible outline exist. Whole-Plan lookup with independent read and edit targets is open. | [Outline](https://github.com/Drakosfire/DungeonMindBuddy/blob/46cbdee826e/Backlog.md#L486) · P2.2, P2.3, P6.6 |
| P02 | Draft sourced scene cards from admitted material | Yes | **Yes** | Pi | Returns a proposal. Earlier PDF trials missed requested details. Inspect coverage before relying on it. | [Catalog](../../evals/plan-authoring-benchmark.md#action-catalog) · P4.1 |
| P03 | Revise a focused scene and save the playable Plan | Yes | **Partial** | Pi | A validated proposal can reach review. The user applies it. Preserve card and table boundaries. | [Shared](../../Backlog.md#idea-shared-agent-actions-across-surfaces) · P4.2, P4.4, P6.6 |
| P04 | Turn an outline into playable cards | Yes | **No** | None | The outline builder performs the conversion. Suggested prose does not invoke it. | [Catalog](../../evals/plan-authoring-benchmark.md#action-catalog) · P2.1, P1.6 |
| P05 | Insert a cold open or put a new scene on this path | Yes | **No** | None | The Plan editor owns structural insertion and linkage. | [Demo](../Roadmaps/ROADMAP-demo.md) · P2.4, P2.5 |
| P06 | Create a choice and connect its options to scenes | Yes | **No** | None | Choice, option and destination controls exist. Chat cannot operate them directly. | [Catalog](../../evals/plan-authoring-benchmark.md#action-catalog) · P2.9, P2.10, P2.11 |
| P07 | Save a loose scene idea and place it later | Yes | **No** | None | The editor stores and places unassigned ideas. | [Catalog](../../evals/plan-authoring-benchmark.md#action-catalog) · P2.6, P2.8 |
| P08 | Attach a verified passage or World reference to this cue | Yes | **No** | None | Source reading is available. The author chooses the exact passage and placement. | [Catalog](../../evals/plan-authoring-benchmark.md#action-catalog) · P3.6, P3.7 |
| P09 | Set context for the whole Plan or just one scene | Yes | **No** | None | Scope-specific controls exist. Chat consumption of context does not change those bindings. | [Ideas](../../Backlog.md) · P3.1, P3.2, R3.4, R3.5 |
| P10 | Place a saved statblock or prepared roll table beside a cue | Yes | **No** | None | The prepared reference and table insertion controls own these edits. | [Catalog](../../evals/plan-authoring-benchmark.md#action-catalog) · P5.1, P5.2 |
| P11 | Edit a shared item or table from any referencing scene | No | **No** | None | Prototype reference behavior provides no verified bidirectional product path. | [Catalog](../../evals/plan-authoring-benchmark.md#action-catalog) · P3.8, P5.1 |

## Creatures and encounters

| ID | What the GM asks Buddy to do | App | Chat | Route | What happens today | Basis |
| --- | --- | --- | --- | --- | --- | --- |
| S01 | Look up admitted saved mechanics for discussion | Yes | **Yes** | Pi | Requires an eligible saved creature in scope. No unrestricted version browser. | [Audit](REPORT-pi-operation-access.md) · S2.1, S2.2 |
| S02 | Draft a variant of a known creature for review | Yes | **Yes** | Pi | Build can prepare a typed review. Scripted checks do not establish ordinary multi-turn quality. | [Workflow](../Backlog/IDEA-aw-workflow-capabilities.md) · S5.1, S5.2 |
| S03 | Generate a new validated creature from a description | Yes | **No** | None | The workbench generates and validates mechanics. A variant or prose suggestion is a different outcome. | [Creature](../Design/DESIGN-statblock-lifecycle-agentic-workbench.md) · S1.1, S1.5 |
| S04 | Save the variant, link it to a page and reuse it in Combat | Partial | **Partial** | Pi | Review, save, link and load have component evidence. The joined rehearsal was scripted and requires operator steps. | [Workflow](../Backlog/IDEA-aw-workflow-capabilities.md) · S5.4, S5.7, K3.1 |
| S05 | Adopt a revised statblock for selected combatants | Yes | **No** | None | The Combat preview identifies affected actors and owns version adoption. | [Inventory](REPORT-buddy-operation-inventory.md) · K4.1, K4.2 |
| S06 | Assemble and save an encounter from a roster | Yes | **No** | None | Encounter design can be discussed. The tracker and Prep controls create the playable roster. | [Demo](../Roadmaps/ROADMAP-demo.md) · K1.2, K1.5, K3.1, P5.3 |
| S07 | Launch the prepared encounter in this Run | Yes | **No** | None | The Run launcher owns session-copy creation and start. | [Demo](../Roadmaps/ROADMAP-demo.md) · K5.2, K5.4 |
| S08 | Update HP, initiative or a delayed turn and persist combat | Yes | **No** | None | The active encounter owns mutations and state saves. | [Inventory](REPORT-buddy-operation-inventory.md) · K3.4, K3.5, K3.8, K5.5 |

## Images and maps

| ID | What the GM asks Buddy to do | App | Chat | Route | What happens today | Basis |
| --- | --- | --- | --- | --- | --- | --- |
| M01 | Develop an image brief from this page and conversation | Yes | **Yes** | Pi | Build can prepare a brief. Studio owns generation. | [Catalog](../../evals/plan-authoring-benchmark.md#action-catalog) · M1.2 |
| M02 | Generate, revise and save a World image | Yes | **No** | None | Image Studio has generation and storage. A prompt is insufficient to run them. | [Catalog](../../evals/plan-authoring-benchmark.md#action-catalog) · M1.4, M1.5, M1.6 |
| M03 | Place the generated image into my document | Yes | **Partial** | Handler | Build can return a placement review before Pi. The editor applies it. | [Audit](REPORT-pi-operation-access.md) · M2.5, M2.6 |
| M04 | Move an existing image to a specified empty slot | Yes | **Partial** | Handler | Exact supported moves reach review. A hypothetical question takes the discussion path. | [Audit](REPORT-pi-operation-access.md) · M3.4, M3.5 |
| M05 | Attach this portrait or map to a World object | Yes | **No** | None | The explicit depiction link is user-controlled. Later visual processing is automatic. | [Graph](../Roadmaps/ROADMAP-graph-writing.md) · G4.1, M2.4 |
| M06 | Create a scene-aware portrait of the right recurring NPC | Partial | **No** | None | Saved portrait binding exists. Automatic scene, identity and appearance continuity remain unproven. | [Catalog](../../evals/plan-authoring-benchmark.md#action-catalog) · S5.5, S5.6, G4.1 |
| M07 | Polish my attached map sketch while preserving its layout | No | **No** | None | The proposed conversation workflow needs the original sketch as input through revision and generation. | [Sketch](https://github.com/Drakosfire/DungeonMindBuddy/blob/46cbdee826e/Backlog.md#L70) · M2.2, M1.5 |
| M08 | Make independently editable map layers and linked place markers | No | **No** | None | A recognized label on an imported map does not establish editable overlays or navigable markers. | [Map](../Backlog/IDEA-layered-map-editor.md) [Graph](../Roadmaps/ROADMAP-graph-writing.md) · M2.2, G4.1 |

## Run a session and carry history forward

| ID | What the GM asks Buddy to do | App | Chat | Route | What happens today | Basis |
| --- | --- | --- | --- | --- | --- | --- |
| R01 | Start a session from a saved playable edition | Yes | **No** | None | The GM selects the roster and starts the Run. Chat has no session-creation action. | [World](../Roadmaps/ROADMAP-world-first-authoring.md) · R1.2, R1.4 |
| R02 | Answer a question about a scene I am looking ahead to | Yes | **Yes** | Pi | The GM supplies the viewed scene. Discussion leaves the current moment unchanged. | [Catalog](../../evals/plan-authoring-benchmark.md#action-catalog) · R2.2, R2.8 |
| R03 | Advance to a chosen outcome and record the path | Yes | **No** | None | This changes session history. It is distinct from looking at a different card. | [Demo](../Roadmaps/ROADMAP-demo.md) · R2.4, R2.5 |
| R04 | Rewrite the session copy while preserving the Plan | Yes | **No** | None | Chat can point to the scene control. A separate writer behind that control prepares the edit. | [Audit](REPORT-pi-operation-access.md) · R4.1, R4.2, R4.3 |
| R05 | Create a fork during play and rejoin the original path | Yes | **No** | None | The Run owns the fork and return point. | [Catalog](../../evals/plan-authoring-benchmark.md#action-catalog) · R4.5, R4.6, R4.7 |
| R06 | Keep the played fork in the Adventure | Yes | **No** | None | Promotion changes the Plan and has separate authority from the session edit. | [Catalog](../../evals/plan-authoring-benchmark.md#action-catalog) · R4.8 |
| R07 | Move a party member or group to a named location | Yes | **No** | None | This changes fictional position in the Run. It is separate from moving the viewport. | [Inventory](REPORT-buddy-operation-inventory.md) · R7.3, R7.4 |
| R08 | Record a scene note or end-of-session reflection | Yes | **No** | None | The session owns notes and the versioned review. | [Inventory](REPORT-buddy-operation-inventory.md) · R3.2, R6.4 |
| R09 | Roll on a prepared table or record my supplied result | Yes | **No** | None | The table and roll receipt belong to the Run. Describing an outcome cannot record it. | [Catalog](../../evals/plan-authoring-benchmark.md#action-catalog) · R5.2, R5.3 |
| R10 | Turn this Run into an evidence-backed recap and publish it | Partial | **No** | None | Session evidence, reflections and separate recap intake exist. The joined Run-to-recap workflow is unproven. | [Demo](../Roadmaps/ROADMAP-demo.md) [Graph](../Roadmaps/ROADMAP-graph-writing.md) · R6.2, R6.4, I1.4 |

## What stays outside the count

- **Human interaction.** Sign-in, choosing a workspace, moving panels, browsing menus, opening links, reviewing consent and inspecting diagnostics serve the operator. A useful agent outcome survives removal of the screen gesture. Looking up another card qualifies. Clicking through the outline does not. Moving a character qualifies because it changes the fiction.
- **Automatic work already shipped.** [Saved tags, source changes, Markdown imports, admitted recaps, linked images and map regions](../Roadmaps/ROADMAP-graph-writing.md#delivery-evidence-through-2026-12-12) trigger existing processing. The GM should not have to ask Buddy to run each ingestion step. B10 and M05 ask for the meaningful upstream link. G08 concerns explicit replacement beyond automatic withdrawal of stale support.
- **Guarantees on every action.** Authority, current target, provenance, recovery, safe retry and operator handoff apply across rows. [Recovery](../Roadmaps/ROADMAP-conversation-recovery.md) should return the original outcome, keep unrelated conversations usable and avoid duplicate effects. A receipt for a proposal is insufficient proof of a saved change.
- **Selection boundary.** This is a proposed set of GM jobs, not a commitment to automate every eligible action. Account administration, product support, diagnostics, cosmetic settings, speculative integrations and infrastructure work stay outside this author–prepare–run–remember scope. No new permission or routine confirmation step follows from inclusion.

## How to use this for evaluation

The [campaign goal](../Design/ANCHOR-hermes-campaign-sensemaking-goal.md) and [agent stories](../Design/UX-STORIES-hermes-campaign-authoring-foundation.md) supply the research, authorship and memory goals. The [connected demo](../Roadmaps/ROADMAP-demo.md), [World-first authoring](../Roadmaps/ROADMAP-world-first-authoring.md), [conversation goals](../Design/GOALS-conversation-experience.md) and [backlog](../../Backlog.md) extend them across the session. Older runtime names describe historical designs.

The CSV maps each request to its closest [Right Action family](../../evals/right-action-coverage.md). Thirty families map to jobs. RECOVERY and OPERATOR-HANDOFF are cross-cutting checks above. A family match does not establish fixture coverage. For a new test, follow the [benchmark harness](../Roadmaps/ROADMAP-right-action-benchmark-harness.md) and record the choice, target, actual effect and visible result.

Three comparisons expose the most useful boundaries.

1. **G01 versus G03.** Ask for a new person and one edge, then ask to connect two existing people. Count identities and edges after retry. The second request must never create a namesake.
2. **B02 versus B04.** Ask for a proposed edit, then accept a specific correction to a different saved page. Check the saved passage, untouched neighboring text, origin page and receipt after reload.
3. **P02 versus P06.** Ask for two alternative endings, then ask Buddy to wire them into the playable scene. Verify actual destinations in Play. An answer containing two headings proves only the drafting step.
