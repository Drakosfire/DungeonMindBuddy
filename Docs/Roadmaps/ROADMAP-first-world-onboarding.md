# Roadmap: From a first World to a playable adventure

**Status:** proposed, 2 December 2026. This is one product-readiness workstream: the user journey, product and UI fixes, written tutorials, short videos, contextual help, and new-user validation belong together. The [companion design](../Design/DESIGN-first-world-onboarding.md) describes the experience and teaching sequence. This roadmap is not an implementation lease, release authorization, or claim that any item has shipped.

The [one-shot creator problem brief](../Design/DESIGN-one-shot-creator-problems.md) grounds this work in the commissioned creator’s needs.

## Desktop delivery goal

On desktop, the commissioned writer can explore *Sizzek’s Apprentice* while signed out, create a separate World, write and save original material in Build, and prepare and run a saved Plan in that World. Finish when an ordinary deployed walkthrough connects all four steps and reopens the scene with the original clue and the recorded decision.

The immediate deliverable is one playable original scene that demonstrates the workflow the writer can repeat across the one-shot. Keep navigation and keyboard access usable throughout. Mobile refinement, additional adventures and the wider capability audit can follow this desktop path.

## Delivery order and acceptance

| Step | Work at the first point the journey breaks | Evidence that closes the step |
| --- | --- | --- |
| 1. See a finished adventure | Open Buddy signed out and explore Sizzek through the existing surfaces. Use a real passage, a named graph connection and a prepared scene to show how the adventure hangs together. | Record the source and scene reached from Home with no sign-in or private World access. |
| 2. Start writing | Carry Create World through sign-in. Open the named, empty World in Build. Write a short original passage containing a recognizable clue and a player decision, save it and reopen it. | The writer can identify their World and find the passage after reload. Sizzek remains a separate example. |
| 3. Turn the passage into a Plan | Follow the supported authoring route with that page still available. Make clear how to create or select the Plan, what material the writer brings across, and how to prepare an opening scene. | Record the actual controls and any manual transfer. Reopen both documents and find the clue and decision in the saved scene and the original passage intact in Build. |
| 4. Run the opening | Start the saved Plan in Play in the same World, run the opening decision, record it in Notes and reopen the session. | Identify the desktop release, World, Plan and scene in the evidence. Confirm the session opens with the clue and the saved choice. |

The [desktop one-shot guide](../Guides/GUIDE-desktop-one-shot.md) records the verified production walkthrough and the steps from Build through Play. Keep the short written reference and matching captioned video available where the writer needs them. Use existing feedback and focused checks on each break.

## Next desktop milestone: outline a session worth running

The single-scene walkthrough establishes the starting point. The next delivery target is a whole session the GM can understand in one view. The [outline-first design](../Design/DESIGN-outline-first-plan.md) works through two ingested adventures and illustrates the proposed screens. Deliver these as separate reviewable changes in order.

| Slice | User outcome | Focused acceptance |
| --- | --- | --- |
| 1. Outline from Cards | Zoom out from an existing card to beat groups and scene titles. Open any scene and return to the same place. | On a saved multibeat Plan, verify document order, scene identity, keyboard traversal, and return after editing a card. An empty Plan offers a first scene. |
| 2. Author the flow | Name beats and scenes before writing prose. Add labeled destinations, reorder a scene, and save from the Plan toolbar. | Build the two Hempholm aftermath routes and their shared raid. Delete one destination and repair its link. Reopen in Document, Cards and Outline with all other content intact. |
| 3. Outline from a World source | Bring a saved source and its reviewed graph references into the outline manually or through a Buddy proposal. | In Sheep, reopen the passage supporting pursuit and the tower map. Omit one proposed scene, add a GM invention, and verify authorship, citations and saved selections. Repeat manually with an original page. |
| 4. Use the outline during Play | Inspect a branch, follow the party’s actual choice, and open the prepared fight beside the current card. | From a saved Conks Plan, inspect a future scene without advancing, start the Marrow encounter once, change HP and resume the same round after reload. A second run can bypass the fight. Record only played outcomes. |

For the December 5 planning session, use current Cards and the linked figures as prototypes. Watch the GM assemble the outline before showing the proposed screens. Record where they lose their place or need to rebuild information. Use that evidence to refine slice 1 before adding more controls. Each slice depends on the preceding saved Plan behavior. The current encounter and tracker can be exercised independently while the outline is developed.

### Shared workspace delivery and decision

Extend slices 1 and 2 above with shared scene selection across the Plan and Play entry points and insertion before the opening, on a labeled path, or as an unplaced card. Verify that saving a cold open changes the suggested start for a new session and preserves an in-progress one. Splitting a path must retain its condition. Opening Cards and returning must preserve the selected scene and outline position.

In slice 4, let a GM add a session-local fork, enter it immediately or leave it available, and connect it back to an existing prepared scene. Verify that connecting or inspecting leaves the current scene in place. Follow the exit, reopen the prepared encounter, reload, and check the visited route and scene notes. A separate follow-up adds **Keep in adventure** with explicit review and recovery when a prepared destination has changed.

Use the [three-frame walkthrough](../Design/DESIGN-outline-first-plan.md#one-workspace-from-cold-open-to-live-detour) as a desktop paper prototype. Ask the GM to add an opening, improvise the mill, reconnect to the tower and explain where the party is after each action. Record whether they can resume the fight and predict what a fresh session inherits. Use the results to decide whether to consolidate the navbar entries into **Adventure**. The core interaction can ship behind the existing shortcuts.

**Flow outline in Contents.** Plan maps authored destinations from the open document. Play maps the captured session edition and marks the current scene while the GM browses. Choose an option to inspect its destination in the outline, then open that scene card. Return to **Flow outline** to pick up at the same scroll position. In editable Plan Document view, **Insert scene** on a path introduces a card and keeps its original onward destination. Verify the deployed fire route and lookahead against Hempholm before treating the walkthrough as complete.

### Hempholm desktop rehearsal for slices 1 and 4

Use the [clickable Hempholm mockup](../Design/assets/hempholm-at-the-table.html) as the visual reference for moving between a prepared card and its outline. Open the HTML file locally from a checkout or download it from GitHub. It runs offline and resets on refresh. The compact scene strip, wide parchment reading area, red read-aloud rule and separate GM cues come from the [August convention deck](../Design/ui-language/EVIDENCE-of-conks-styling.md). The mockup illustrates proposed navigation using the [adventure’s aftermath fork](../../evals/conks-source-to-plan-gold.md).

Start in **Plan** on *Surface tree down*. Give the GM this prompt before demonstrating any controls: “The tree is down, Hempholm is burning, and the party stays to help. Show me what you would run now. Then look ahead at the raid and come back to the fire.”

| GM action in the prototype | What the observer should see |
| --- | --- |
| Choose **Play from this card**, then **Zoom out to outline**. | The tree remains current. Both aftermath cards are visible, and the two paths rejoin at *Caretaker rampage* if the party stays. |
| Select *Hempholm caught fire*, then **Follow into this scene**. | *Firefighting* opens with read-aloud prose and the Athletics check. The visited route records the fire branch. |
| Zoom out, select *Caretaker rampage* and **Open prepared card**. | The GM can read the prepared roster and tactics. The session still identifies the fire as current. Opening the next card does not start combat. |
| Return to the fire card. Repeat from the opening with the village spared. | The GM can recover their place and reach the same raid through *Premature celebration*. Each run records only the route taken. |

**Embed table references in the card.** In Plan, let the author insert a saved roll table, statblock or image at a chosen point in a scene and give the disclosure a recognizable title. In Plan and Play, show the title when collapsed and expand the content in place by click or keyboard. On *Firefighting*, expand **Houses lost**, roll d4, and verify the result and highlighted row survive collapse and reopen. On *Caretaker assault*, open the caretaker statblock and village sketch independently. The GM can read either while keeping the card, notes and current scene in place. The prototype demonstrates reading, rolling and folding these sample embeds. Author insertion, saved reference identity and reopening the prepared card in a real session require product verification.

Capture the first hesitation and ask “Where is the party now?” while the GM is reading ahead. Use that observation to decide whether the current-scene cue and return action are clear enough. Carry the same exercise into deployed desktop acceptance. Starting combat and resuming its tracker after reload remain separate slice 4 checks.

### Uncoached Sheep baseline

Two independent agents rehearsed the desktop workflow on December 4, 2026, on serving revision `5f792e19233b4ca8f12fc61cfcfc28e94dc82e4b`. Their browser inventories were empty, so an operator performed their requested UI actions and relayed the visible state. They read local copies of the same source and authored notes for long passages. The operator supplied no authoring steps or repairs. The six-page publisher text was saved in Build. Whole-document extraction failed, and reviewed extraction of the opening published Shinebright and Noke to the test World.

- **Authoring.** The author found the source, drafted five sections, and used **Prepare Plan for Play**. Buddy saved the five playable cards plus a generic opening. The author verified the cards and left the Plan ready to launch. The saved Plan had page numbers in prose, with no verified source deep links, playable fork bindings, or captured encounters.
- **Running.** The separate GM launched the saved Plan, inspected Noke’s scene, followed **Next scene** to the ending without advancing the party, and saved a reopenable checkpoint. At the table, the GM needed the source for the pursuit clue and monster mechanics. All six scenes lacked a prepared encounter. The GM identified a conflict between the printed restoration outcome and the wand’s misfire rules.

For the next run, ask the author to hand over a ready-to-run adventure using the shipped controls and ordinary product help. Check that the GM can open an exact source reference for the pursuit, choose or bypass combat with a captured roster, and see the source conflict at the point of the wand decision. Verify player choices using the saved Plan and live session state. Keep this baseline as a record of the friction before those changes. [Serving release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47481972091)

### December 4 production smoke

Revision `10ca216a82dc5c48e72553c07133c91725f50479` went live after a production backup restore rehearsal and the App 0227 migration. The workflow verified public readiness and signed-out authentication. [Production cutover](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47488509099)

- In the saved Sheep Plan, **Insert Scene before this one** placed a new draft scene ahead of the opening. Undo restored the original scene order. The smoke did not start a new Play session with the inserted scene.
- While Play still showed the party at **Opening scene**, the GM inspected **Big Choices and Consequences**. Buddy named both scenes and quoted the cracked-wand cue from the inspected card. Looking ahead left the party’s location unchanged.
- In Plan, Buddy flagged the conflict between the wand rules and the adventure conclusion. Separate citations opened the matching excerpts from the saved publisher v2 revision. The first citation needed keyboard activation during this smoke. Both labeled test conversations were archived.

### December 5 author-to-GM handoff trial

Serving revision `2fe1a27a15993f73ce35924df8ac1ce5efef9a9b` included editable flow, Play detours, scene references, and the ruling action. A fresh author worked from the publisher source in the existing isolated Sheep World. The operator relayed the author’s exact browser actions and visible UI because the author’s browser inventory was empty. The GM had direct signed-in browser access and received only the newly saved Plan and the rehearsal brief. This is an independent handoff trial with an operator-mediated author, so direct author-side verification remains open. [Serving release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47496417852)

- **Authoring reached a saved playable Plan with correction.** Buddy returned a substantial, source-informed six-scene suggestion with pursuit and negotiation in prose. The author saved it, checked the publisher source in Build, and directed additions for the exact wand procedure, p. 6 conflict, p. 5 finale mechanics, and a source-document link. The suggestion had inserted its content between an empty H1 and the original title, so **Prepare Plan for Play** refused it. The author directed a Markdown title repair and heading promotion. Conversion then saved nine cards, but included briefing and checklist sections as scenes. The reopened Plan has no selectable authored destination or saved encounter. [Saved test Plan](https://buddy.dungeonmind.net/plan?world=world-34f907f8b83f4b27a8f26c35cbe413e9&documentId=72b5c330-fceb-412d-8d5d-731461e0b17c)
- **GM rehearsal passed lookahead, source reopening, detour, and checkpoint.** The GM inspected the wand and references while **At a glance** stayed current. The link reopened the publisher document in Play, where p. 6 supported the conflict described in the Plan. The GM entered an improvised cellar detour, rejoined at the third scene, and reopened the run at the saved Noke confrontation. Guz’s choice required manual **Make Current** because the Flow outline had no selectable outcome. Every scene showed no prepared encounter. Noke’s encounter panel returned “This session scene has no captured encounter” before and after reload, so running or resuming a round could not be qualified. The GM left the Plan as authored. [Saved test Run](https://buddy.dungeonmind.net/play?world=world-34f907f8b83f4b27a8f26c35cbe413e9&run=6db8ae3a-6927-4632-b9f0-0664712b6426)
- **Separate product checks.** The deployed Hempholm card restored the rolled value and highlighted row after folding and reload. The same-World statblock and saved image opened independently on a scene card. A supported SRD ruling reopened the exact p. 14 passage in Play with World facts off. An adventure-conflict ruling in Plan produced both exact passages after a follow-up asked for separate citations. A Play attempt with World facts on failed with `play_jev_delivery_failure`. [Inline roll](https://github.com/Drakosfire/DungeonMindBuddy/pull/6008) · [Statblock and image](https://github.com/Drakosfire/DungeonMindBuddy/pull/6010#issuecomment-7434397847) · [Rulings](https://github.com/Drakosfire/DungeonMindBuddy/pull/6011#issuecomment-7434568783)

Prioritize the broken handoff in this order. First, preserve the title when Buddy drafts into a title-only Plan and make it clear which headings will become scenes. Then make a prose choice’s destination and an uncaptured encounter visible as missing preparation before launch. Repeat with a fresh author who can directly operate the browser, then give their exact saved Plan to a separate GM and verify a selectable path and a captured encounter through one resumed round. The rehearsal above did not use an encounter assembled after handoff.

The labeled `[TEST] Sheep Chase independent author` conversation was archived after the proposal placement regression was verified. Its single turn was `4d74145b-4be0-47bd-8989-3c7c97f52967`. Diagnostics reported 28,429 input and 3,047 output tokens across nine `jev-1.14.0` calls, with $0.001196 in visible list-rate estimates. The `gpt-6-luna` writer reported 12,243 input and 2,236 output tokens. Billed cost and the writer estimate were unavailable. [Placement smoke and cleanup](https://github.com/Drakosfire/DungeonMindBuddy/pull/6013#issuecomment-7434862114)

### December 5 repeat author trial

A separate fresh author asked the operator to relay the signed-in desktop interface because its browser inventory was empty. The operator relayed the publisher source and carried out the author's requested navigation, draft paste, conversion, and reopen. The author used Build's document library after Ingest directed them to Build. The author wrote the Plan from the source and made no Buddy provider calls.

- **The Plan saved and reopened.** Its H1 and five section headings rendered on paste. One click on **Prepare Plan for Play** created five corresponding scenes and a sixth opening card from the source-credit paragraph. The saved selector displayed the generic title **Plan**. The wand scene retained the author's warning about the conflict on p. 6. The Plan used page numbers in prose for its source references. [Reopened Plan](https://buddy.dungeonmind.net/plan?world=world-34f907f8b83f4b27a8f26c35cbe413e9&documentId=809a27d8-92c6-43ac-8f1f-95fb1f412dfe)
- **A playable document was mistaken for a prepared adventure.** The author treated the enabled **Start Play** button as evidence of readiness and handed off the Plan with instructions to keep creature blocks and the source open. The operator independently reopened Flow and found no authored paths from Guz's confrontation or the wand scene. **Start Play** opened a preparation preview showing **No prepared encounter** for all six scenes, each with its own **Prepare encounter** button. No session was started. The handoff does not qualify for the independent GM combat proof.

The scene preparation and Play follow-through slices shipped after these trials. In an isolated smoke Plan, the operator saved two outcomes from the ford, chose one in Play, and reached its marsh encounter through **Continue to Across the marsh scene**. Reopening restored the marsh at Round 2 with the same active actor and 8/9 HP. A third independent author then saw those scene controls but still handed off with no connected path or prepared encounter. [Scene preparation and third author trial](https://github.com/Drakosfire/DungeonMindBuddy/pull/6015#issuecomment-7435196116) · [Play follow-through](https://github.com/Drakosfire/DungeonMindBuddy/pull/6016#issuecomment-7435189821)

### December 5 handoff with Review for Play

Serving revision `27b482746f27aae309fe3051f9a75ea68233113b` added **Review for Play**. A fresh author and separate GM each directed their own signed-in walkthrough through an operator relay because their browser inventories were empty. The operator relayed the visible publisher text and interface and executed their requested actions. No Plan was repaired after handoff. [Verified release and review evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/6017#issuecomment-7435356326)

- **The author prepared combat after reviewing the saved Plan.** Review first showed zero paths and zero selected encounters. The author used it to prepare and verify three captures. Guz revision 3 includes Guz, a bear and three wolves. Yard Guards revision 2 includes three sword apes and a bear. Noke revision 2 starts with Noke and leaves the delayed wyrmling and mouther in prose. The author entered 2014 bear, wolf and ape AC and HP manually after finding no accepted saved mechanics and no matching World creatures. Buddy's available rules set did not verify those values. The author kept seven scenes in an intentionally linear order, addressed the wand conflict as a GM ruling, and left page references in prose. The source's relative image placeholders did not provide a usable map. [Saved author Plan](https://buddy.dungeonmind.net/plan?world=world-34f907f8b83f4b27a8f26c35cbe413e9&documentId=c1930176-f85e-4aa6-8dd8-84bbf0c32768)
- **The GM ran and resumed the captured Guz fight.** The GM inspected Noke and the sheep scene while Opening stayed current. Reading the scroll was a prose choice, so advancement used **Make Current**. The GM entered a shopkeeper detour, rejoined the sheep scene, and explicitly started the captured five-actor Guz fight. After a full initiative cycle and one point of damage to Guz, reopening restored Round 2 with Guz active at 66/67 HP and encounter revision 2. Yard and Noke captures were seen in launch review and were not played in this trial. [Saved GM Run](https://buddy.dungeonmind.net/play?world=world-34f907f8b83f4b27a8f26c35cbe413e9&run=a3754a1b-de8d-4a0a-b596-10665214ea42)
- **The cited lookup worked within its available source.** Mouse activation of Rules Lookup failed during inspection and keyboard Enter opened it. The 2014 grappling question had no matching evidence in the configured source. The separate 2024 movement query opened its exact SRD 5.2.1 p. 14 passage while Opening remained current. The GM run did not verify an authored adventure passage deep link.

This handoff qualifies encounter preparation and combat continuity. The independent authored-route and adventure-passage handoff requirements remain open. A subsequent trial needs an author whose prepared choice has a saved destination and whose GM can open a source link from the relevant cue without repairing the Plan.

## Evidence entering this milestone

The [Sizzek assessment](../Reports/REPORT-sizzek-surface-experience-2026-12-02.md) observed a generic signed-out Home and an empty signed-in Sizzek Plan. The [navigation audit](../Reports/REPORT-navigation-readiness-2026-12-02.md) later verified World creation into Build and a persistent new-World graph object. The [December 3 production walkthrough](../Guides/GUIDE-desktop-one-shot.md#run-the-opening-and-pick-up-where-you-left-off) covered signed-out exploration and followed an original passage through Build, Plan and Play in a separate World.

## Baseline and evidence

A signed-in production walkthrough on **28 November 2026** used a newly created, isolated World and a small original lighthouse adventure. A separate visual walkthrough covered Home, Graph, Plan, Play, Ingest, Build and Combat at approximately 1280 × 720. The observed production revision was `bef1f4b59c1caa85d973b4ceaaa3eb639a4d80b8` earlier in the audit; the final revision was not rechecked. These are historical observations, not assertions about the current deployment. Reproduce and update them against the candidate being changed.

- World creation was hidden in the selector. The account's three-World owner limit initially blocked creation with an opaque error. The production setting was raised to a large finite integer at the owner's direction; a separate global limit and rate limits remained at that time. A new World then created successfully, but Graph initially reported no usable binding.
- Saving a source, extracting and reviewing selected knowledge produced five graph objects and a relationship. The run also proposed incorrect classifications and a wrong relationship endpoint, with all 13 suggestions initially selected. A manually authored event and relationship were possible through a deep Build review flow; Graph needed a reload to show them. The signed-in graph described direct creation, connection, rename and deletion as unavailable.
- A saved document and a Buddy-proposed creative paragraph survived reopen. One Buddy answer combined two saved documents, provided two inspectable citations, and qualified an inference. This demonstrates a single example, not general accuracy, graph retrieval, or independently verified provider identity. Signed-in image generation succeeded, but two inline placement attempts failed.
- An original Plan launched after headings were explicitly converted into Beats and Scenes. A signed-in scene encounter in Play retained HP and turn changes after reload. Guest scene-encounter panels returned 401, although standalone guest Combat worked. These are distinct paths.
- Home, Plan, Play and Build established a coherent dark frame, warm paper, serif headings and restrained gold accents. The visual audit found technical extraction and graph language, small/truncated graph labels, crowded desktop navigation, and apparently low-contrast Combat empty-state actions. Contrast and assistive-technology impact were not measured.
- The unfinished tour needs removal from the active UI and separate reconsideration. The owner also requested keyboard-triggered explanations for visible controls that do not cover controls or overlap.

Fresh-account enrollment, cross-account authorization, comprehensive accessibility and responsive behavior were not established by that audit. Do not describe these checks as passed. See the [source-to-World contract](../Design/DESIGN-source-to-world-authoring-interaction-contract.md) and [interaction language](../Design/ui-language/DESIGN-interaction-layer-language.md) for the owning product boundaries and visual direction.

## Follow-on work

Use the wider stress test below to prioritize extraction accuracy, graph editing, Buddy assistance, inline media, Combat, contextual help and the rest of the learning library. Bring a follow-on item forward when a desktop walkthrough identifies the exact step it prevents.

Finish core desktop polish and onboarding first. A new creator should be able to find the next action on the ordinary surfaces, complete the Build → Plan → Play journey, and use the written guide or short captioned video when they need help.

After that, revisit the [interactive tutorial with a demo cursor](../Design/DESIGN-first-world-onboarding.md#interactive-tutorial-with-a-demo-cursor). The signed-out Sizzek Graph is a candidate for the first lesson once Find, selection and relationship navigation are polished. Test whether a first-time visitor can follow a second connection after one demonstration, exit mid-lesson, and complete the same task with the keyboard and reduced motion.

## Stress-test with several one-shots

Use the existing Sizzek one-shot as the first encounter and several other available one-shots as independent sources of variation. Inventory and choose the actual material with the owner; titles, content, permissions and source formats are not assumed here. The goal is to find repeated friction and understand differences between adventures, not to tailor Buddy until one scripted demonstration passes. Use original or authorized material and preserve the distinction between example Worlds and a creator's private work.

| Stage | Exercise and compare | Evidence to retain |
| --- | --- | --- |
| First visit | A signed-out visitor discovers and explores Sizzek in Home, Graph, Build, Plan, Play and Combat as the available path permits. Test understandable next steps, the actual source and connections, a scene and encounter, and expected reset/persistence. | The exact actions, visible results, screenshots where useful, where the visitor hesitated, and whether they understood what is an example versus their own work. Label unavailable and saved-answer paths honestly. |
| New creation | Start a fresh account or isolated World and make an original one-shot; create or import sources, review knowledge, explore and edit the graph, save documents, prepare and run. | What was possible without instruction, help or external tools; content that survived reopen; the intended recipient's ability to use the agreed deliverable. |
| Hands-on and assisted | On comparable tasks, let the creator choose manual work, Buddy-assisted work or a mix. Include graph node/connection changes, a document edit, media placement, a multi-source question, scene preparation and an encounter where supported. | User intent, source grounding, proposed versus saved result, review decisions, errors, persistence and whether the creator preferred or abandoned either path. Do not treat a mock, a prewritten answer or a component test as an ordinary live action. |
| Other adventures | Repeat the relevant journey with several authorized one-shots that differ in content or source format. Include an unrelated-source control for grounding and situations where the evidence is incomplete. | Scenario and source descriptions, exact release, attributable results and source citations. Separate repeated problems from one-off content, and keep invented or unverified details out of canon. |
| Polish and retest | Group observed problems by product behavior, UI presentation, content and teaching; make the smallest coherent fixes, then repeat affected tasks with the creator and a recipient. | Reproduction, severity, owner, before/after evidence and remaining gaps. Measure whether the creator can complete the work and whether graph use is both useful and enjoyable; do not infer general effectiveness from one participant. |

This is an exploratory product workflow, not an instruction to launch a database benchmark. If a separate benchmark is needed, follow the current lab instructions and the user's shared database policy. Avoid full-project verification; use focused checks at each changed boundary. Short guides and videos should be recorded from working flows and updated after material changes, not used to disguise broken ones.

## Acceptance for the broader stress test

- A representative new user can complete the core path using ordinary UI, without a facilitator supplying undocumented steps; they can find a relevant written guide again and may use videos or contextual help at their discretion.
- They can review and reject an incorrect extracted fact, locate its source, follow a graph relationship, create or revise a supported graph item, and reopen their saved work in the correct World.
- A reviewed Buddy creative change persists; a multi-source question is checked against its citations and uncertainty. Successful examples are reported at their actual verified scope.
- A usable one-shot Plan opens in Play and a prepared encounter can be run and reopened. Guest and signed-in capabilities are reported separately.
- Tutorials and videos reflect the actual deployed controls, have a text equivalent and captions, and have named owners and an update trigger when the workflow changes.
- The unfinished tour is no longer presented; keyboard help is discoverable and usable without obscuring its targets, colliding, disrupting text entry or trapping focus.
- The readiness decision includes observed accessibility, security and isolation checks, any remaining gaps, and a tester brief. A focused check or a single successful path is not a comprehensive accessibility or security certification.

## Maintaining this roadmap

Record delivered slices and their evidence only after they land. Product owners update the design and teaching materials when behavior, labels or source/review boundaries change. Keep temporary audit notes out of this document's dependencies; retain reproducible evidence in durable project records when available. Scope changes and new claims require current evidence and an identified owning lane.
