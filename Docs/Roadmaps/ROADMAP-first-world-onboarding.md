# Roadmap: From a first World to a playable adventure

**Status: Desktop path demonstrated. Broader onboarding remains open.** The
December 3 production walkthrough went from guest Sizzek exploration to
original Build material, a saved Plan and a reopened Play session with the
recorded decision. The broader new-user validation and teaching materials
still have separate acceptance. [Desktop walkthrough](../Guides/GUIDE-desktop-one-shot.md#run-the-opening-and-pick-up-where-you-left-off) · [Broader acceptance](#acceptance-for-the-broader-stress-test) · [Companion design](../Design/DESIGN-first-world-onboarding.md)

The [one-shot creator problem brief](../Design/DESIGN-one-shot-creator-problems.md) grounds this work in the commissioned creator’s needs.

## Desktop delivery goal

On desktop, the commissioned writer can explore *Sizzek’s Apprentice* while signed out, create a separate World, write and save original material in Build, and prepare and run a saved Plan in that World. Finish when an ordinary deployed walkthrough connects all four steps and reopens the scene with the original clue and the recorded decision.

The immediate deliverable is one playable original scene that demonstrates the workflow the writer can repeat across the one-shot. Keep navigation and keyboard access usable throughout. Mobile refinement, additional adventures and the wider capability audit can follow this desktop path.

## Current delivery priorities

1. **Unify Plan and Play as one surface.** Bring scene preparation, editing,
   inspection, branching, and live session controls into the same workspace.
   Treat actions from either surface as available in the unified workspace by
   default. Bring any proposed exception to the user for discussion when a
   concrete workflow shows why the action belongs apart. Keep the same card,
   outline position, and party state as the GM moves between prep and live work.
   Make the scope of a change clear and verify what an existing run and a fresh
   run each inherit.
2. **Make saved documents easy to open in that workspace.** Open a linked
   document in one action and let the GM find and open any saved World document
   by name, including pages that were never attached to a scene. Read the actual
   saved page in place, with its relevant passage, maps, images, and statblocks
   where present. Closing the reader takes one action and returns to the same
   scene, scroll position, and pending work. Use the Exchange rehearsal to test
   both entry points, including whether a second Build window is still faster.
   Follow the [cross-surface document window roadmap](ROADMAP-document-window.md) for implementation and acceptance.

Seamlessness applies across Buddy. People may need to read, prepare, edit,
inspect, improvise, or check a rule from whichever surface they are using. Use
the action and its target to decide what controls to show, and preserve the work
in progress when the user opens or returns from another view.

## Onboarding walkthrough and acceptance

| Step | Work at the first point the journey breaks | Evidence that closes the step |
| --- | --- | --- |
| 1. See a finished adventure | Open Buddy signed out and explore Sizzek through the existing surfaces. Use a real passage, a named graph connection and a prepared scene to show how the adventure hangs together. | Record the source and scene reached from Home with no sign-in or private World access. |
| 2. Start writing | Carry Create World through sign-in. Open the named, empty World in Build. Write a short original passage containing a recognizable clue and a player decision, save it and reopen it. | The writer can identify their World and find the passage after reload. Sizzek remains a separate example. |
| 3. Turn the passage into a Plan | Follow the supported authoring route with that page still available. Make clear how to create or select the Plan, what material the writer brings across, and how to prepare an opening scene. | Record the actual controls and any manual transfer. Reopen both documents and find the clue and decision in the saved scene and the original passage intact in Build. |
| 4. Run the opening | Start the saved Plan in Play in the same World, run the opening decision, record it in Notes and reopen the session. | Identify the desktop release, World, Plan and scene in the evidence. Confirm the session opens with the clue and the saved choice. |

The [desktop one-shot guide](../Guides/GUIDE-desktop-one-shot.md) records the verified production walkthrough and the steps from Build through Play. Keep the short written reference and matching captioned video available where the writer needs them. Use existing feedback and focused checks on each break.

## Outline and scene workflow

The single-scene walkthrough establishes the starting point for a whole session the GM can understand in one view. The [outline-first design](../Design/DESIGN-outline-first-plan.md) works through two ingested adventures and illustrates the proposed screens. Use these slices to qualify the outline within the unified workspace.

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

Use the [three-frame walkthrough](../Design/DESIGN-outline-first-plan.md#one-workspace-from-cold-open-to-live-detour) as a desktop paper prototype. Ask the GM to add an opening, improvise the mill, reconnect to the tower and explain where the party is after each action. Record whether they can resume the fight and predict what a fresh session inherits. Use the results to test how the entry points lead into the single workspace.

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

On December 5, an operator used the retained Hempholm Plan on serving revision `bde71229b04155c2d503e826c524bf6bb0de37c6`. **Village on fire** led to *Firefighting* through **Continue to Firefighting**. Inspecting *Caretaker rampage* left *Firefighting* current, and **Return to current** restored its card. A separate run followed **Village spared** to *Premature celebration*, looked ahead at the raid, and returned to celebration before advancing. The retained Plan has no authored onward choice from either aftermath scene, so the operator entered the raid with **Make Current**. Its captured roster had five caretakers. After one complete round and one point of damage to Caretaker 1, reopening restored the raid as current, Round 2, Caretaker 1 active at 3/4 HP, and encounter revision 2. No edits were made to the Hempholm Plan. [Fire route run](https://buddy.dungeonmind.net/play?world=world-af77df6a2018403e8d629d0a5878dab4&run=26ee7a45-0fa5-42c2-95d1-2a4a21cef561) · [Celebration and raid run](https://buddy.dungeonmind.net/play?world=world-af77df6a2018403e8d629d0a5878dab4&run=c9ae43d0-d135-4008-8af9-7c8889aa2ccd) · [Production release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47505271837)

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

Two subsequent operator checks establish the remaining UI paths. An exact publisher wand excerpt opened from an editable Plan card and from a saved Play run. Opening and closing it did not change the Plan. On the ford test Plan, a choice created an optional scene with a rejoin to the marsh. The two routes and the rejoin survived reopening. Play followed the new scene and entered the marsh through its authored rejoin, with the existing encounter capture available. These are product checks on isolated fixtures. The latest independent author used document-level links and intentionally left choices and encounters in prose, so the independent Sheep handoff remains open. [Play passage](https://github.com/Drakosfire/DungeonMindBuddy/pull/6019#issuecomment-7435600349) · [Editable passage](https://github.com/Drakosfire/DungeonMindBuddy/pull/6020#issuecomment-7435715504) · [New branch and rejoin](https://github.com/Drakosfire/DungeonMindBuddy/pull/6021#issuecomment-7435851817)

### December 5 paired trial on the citation release

The paired trial ran on revision `a1aac896fae7fce224f69b4333fe4edc43a7f981`. A fresh author and a separate GM directed a signed-in browser operator because neither participant had a browser surface. The operator relayed requested UI states and paraphrased source sections for the author. The operator withheld prior Plans and made no direct data repairs. [Serving release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47508185010)

- **Authoring.** The author read the publisher extraction in Build, wrote and saved a Plan, then used **Prepare Plan for Play** to create six playable scenes. The conversion included the introductory text and combat reference. Review for Play showed zero connected paths and one selected encounter. Guz had AC 14 and 67 HP. The author used the source to add three wolves, a brown bear and Shinebright, with their AC and HP left open because the saved-mechanics picker offered no entries. The author considered the result runnable from notes because the review said linear scenes and scenes without combat could run as they were. They supplied the publisher title and page numbers in prose and did not discover a scene-level source action. [Reopened author Plan](https://buddy.dungeonmind.net/plan?world=world-34f907f8b83f4b27a8f26c35cbe413e9&documentId=a764c8d8-fdd5-4d9e-aae9-8e9d5c4262b9)
- **Running.** The GM used **Make Current** to follow the first prose decision because there were no connected outcomes. Looking ahead to the wand left Opening current. Rules Lookup opened SRD 5.2.1 p. 14 for ending movement in an occupied space. The result left moving through hostile Guz unresolved, so the GM chose a clear route around him. The captured encounter advanced through all six actors, and reload restored Round 2 with Guz active at 60/67 HP, saved revision 2. The GM tracked PCs and missing mechanics verbally. The GM entered the session-only *Cooper’s alley* fork, rejoined at *Follow Shinebright or follow the tracks*, and reopened to that scene. The Plan retained its original save time and encounter version. [Reopened GM Run](https://buddy.dungeonmind.net/play?world=world-34f907f8b83f4b27a8f26c35cbe413e9&run=47c8cba5-b2f5-4e91-885a-0a73549bdbe8)
- **Product smoke.** In a separate test card, **Ask Buddy for sources**, **Find source passages**, and **Copy Plan citation** produced a saved link that reopened to the exact publisher excerpt after reload. The paired author did not use this path. [Citation smoke](https://github.com/Drakosfire/DungeonMindBuddy/pull/6025#issuecomment-7436297274)

The paired result proves a saved prose handoff, lookahead, a cited rules read, a session detour and combat persistence. The acceptance trial still needs an author to save a connected outcome and a one-click adventure passage, then a separate GM to use that same Plan. **Review for Play** is the next place to connect the existing scene choice and source actions. Keep linear scenes launchable and explain what a receiving GM will handle manually when the authored routes or source links are absent. Record roster mechanics separately because the missing catalog content was visible and the author successfully saved the source-confirmed roster.

### December 5 paired trial with connected review actions

A new author and a separate GM worked on serving revision `b829c3e81c99fc055777edca036d935e7c900a61`. Both directed a signed-in browser operator because their browser inventories were empty. The operator relayed requested UI states and summarized the visible publisher extraction. The operator withheld earlier Plans and made no direct data repairs. [Serving release and smoke](https://github.com/Drakosfire/DungeonMindBuddy/pull/6027#issuecomment-7436536548)

- **Authoring.** The author saved six scenes, used **Connect a choice** from Review for Play to create two decisions with four destinations, and prepared the Guz and Noke encounters. Both encounter versions and all four paths survived reopen. The saved mechanics list was empty, and World searches found no matching bear, wolf or pony. Except for Guz and Noke, the starting rosters omit AC and HP. The author opened **Find source passages** for Town and expected a targeted question might reveal an attach action after the answer. The composer gave no visible way to attach a passage at that point. The author prioritized encounter setup and used page references in prose. [Reopened author Plan](https://buddy.dungeonmind.net/plan?world=world-34f907f8b83f4b27a8f26c35cbe413e9&documentId=28694618-4228-43af-b024-4c57d9db10b4)
- **Running.** The GM inspected Town while Opening stayed current, then made Town current and ran the captured encounter. Reload restored Round 2 with Guz active at 66/67 HP, saved revision 2. The GM followed **Keep Shinebright free and hear his story** into *After the Dust Settles* using the prepared **Continue to** control. A session-only creek fork rejoined at *House in the Woods*. Rules Lookup found no lock-picking evidence for the tower's DC 12 check. A second lookup opened SRD 5.2.1 p. 14 on ending movement in occupied space, which left the question of moving through hostile space unresolved. The GM left the Plan as authored. [GM Run](https://buddy.dungeonmind.net/play?world=world-34f907f8b83f4b27a8f26c35cbe413e9&run=f21dff4c-03b2-4e4e-acb2-7ee0da8b601c)

The prepared path now survived an independent handoff and live traversal. The adventure passage requirement remains open. Make the next step visible when source search opens, and let the author add a verified passage directly to the intended scene. Keep the scoped reader and explicit user action. Verify the citation opens from the reopened Plan and from Play, then repeat the independent author and GM handoff. Keep the limited rules coverage and missing creature mechanics visible in the readiness decision.

### December 5 fresh author after direct passage attachment

On revision `13f8a1124a013fa037adc17f297f6467c5da5701`, another fresh author directed a signed-in browser operator and worked from the visible publisher extraction. The Plan reopened with six scenes, two outcomes sharing the tower as a destination, and two selected encounters. The town capture contains only Guz because the saved mechanics picker had no entries. The tower capture contains Noke and the wyrmling, with the delayed arrival described in the scene. No session was started for this Plan. [Reopened Plan](https://buddy.dungeonmind.net/plan?world=world-34f907f8b83f4b27a8f26c35cbe413e9&documentId=4d6629c5-f3df-4a92-a537-9eb4f72d5196)

The author saw the composer’s exact attachment guidance and chose to skip the query, expecting the GM to open Build and find the cited pages manually. This trial therefore exercises discovery of the source search and repeats the connected preparation proof. Direct attachment and exact Play readback were verified separately in the smoke Plan. Make the difference between a saved passage link and a prose page reference visible at review. [Attachment smoke](https://github.com/Drakosfire/DungeonMindBuddy/pull/6029#issuecomment-7436786812)

### December 5 exact handoff with passage coverage in Review

On `328243db845410d179db928ac91db015ac4290fc`, a fresh author and a separate GM directed a signed-in browser operator. Both agents had empty browser inventories. The operator relayed visible source material and UI and performed their requested clicks, with no Plan repair between participants. [Serving release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47512858474)

- **Authoring.** Six scenes reopened with four connected paths and two selected encounters. The town roster held Guz. The tower roster held Noke and the wyrmling. The author flagged absent creatures and images, the wyrmling's delayed entrance, and inconsistent failure wording in the publisher extraction. Review showed zero saved passage links. The author used **Find source passages** with the publisher source selected to request the ending and wand rules; retrieval exceeded 100 seconds and left no answer or attachable passage. The retained `[TEST] A Wild Sheep Chase 3282 source links` turn `27915021-9a05-40de-a068-d35cab65f5bc` is the diagnostic evidence. Call usage and cost were unavailable. Retain the test conversation until the failure has been diagnosed. [Author Plan](https://buddy.dungeonmind.net/plan?world=world-34f907f8b83f4b27a8f26c35cbe413e9&documentId=96ea9a0d-6594-457d-897c-a9c80d8df0e2)
- **Running.** Global Play initially opened a different existing run. The GM returned to the exact Plan and started a fresh run using Review for Play. Inspecting House left Opening current. Next scene previewed Town and **Make Current** moved the party there. The GM followed the authored keep-Shinebright outcome to *After the Dust Settles*, entered the session-only *False Trail at the Creek* detour, and rejoined at *House in the Woods*. Rules Lookup opened the exact occupancy passage (SRD 5.2.1 p. 14), but returned that same irrelevant citation for Disengage without signaling that this question fell outside the admitted rules coverage. [GM Run](https://buddy.dungeonmind.net/play?world=world-34f907f8b83f4b27a8f26c35cbe413e9&run=5cd47cf1-9592-4c65-9cbc-985e8d54b0a5)
- **Combat.** The captured tower roster put the wyrmling into initiative in round 1 despite the delayed-entry cue. The GM advanced through both actors to Round 2 with Noke active at 54/55 HP. Reload before saving retained a recoverable local draft. The Next turn control looked enabled while recovery blocked edits. Recover restored the exact round, actor, and HP. Explicit Save committed revision 2. A second reload reopened the same encounter at that revision with House still current.

The prepared route and saved combat passed the handoff. The one-click publisher passage requirement is open. Inspect the failed turn and reuse the scoped source reader to give authors a dependable path to attach a known passage. Separately, check lookup relevance at the rules evidence boundary so generic wording cannot turn an unsupported question into an apparently supported result. The roster and draft-recovery findings remain table friction.

### December 5 paired Sheep trial with a reopened publisher citation

The fresh author and separate GM directed a signed-in browser operator on serving revision `9e719255d3f3750a7c3ddfe899bbf46801af2e60` because their tool inventories exposed no browser. The operator reported visible controls, summarized the requested saved publisher text, and used only ordinary product actions at each participant’s direction. The GM received the exact Plan with no repairs. [Serving deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47515393095)

- **Authoring.** The author saved a new draft, prepared six scenes, authored four paths, and selected two encounter versions. The saved Plan kept an internal adventure title while the workspace title displayed **Plan**. The author’s targeted Buddy question returned an exact publisher v2 passage from *Shepherds, Crooks*. The author chose to attach it to Guz. The link survived reopening and the scene showed one of six scenes with saved links. Keep `[TEST] Sheep 9e719 Guz source` while the Plan references turn `1e4dfe1a-903c-413f-a063-31ea59d5bb3d`. The product view did not expose model usage or cost for this call. The author flagged the conflicting wand/ending text, missing full creature mechanics, and need to handle the wyrmling’s delayed arrival during play. [Saved Plan](https://buddy.dungeonmind.net/plan?world=world-34f907f8b83f4b27a8f26c35cbe413e9&documentId=95a41f0c-c136-49c5-b453-ad53ea571ea1)
- **Running.** The GM inspected House while Opening stayed current, made Town current, then inspected Guz and reopened the same publisher source on the wolves’ capture attempt while Town remained current. After making Guz current, the GM ran the selected fight through Round 2, saved, reloaded, and reopened the same fight with Guz active at 60/67 HP, revision 2. The prepared keep-Shinebright outcome led to House. The GM entered the session-only *Follow the millrace* fork and rejoined House without adopting the fork into prep. The tracker contained Guz alone, so the round verifies turn and HP continuity with a single actor. [Saved Play session](https://buddy.dungeonmind.net/play?world=world-34f907f8b83f4b27a8f26c35cbe413e9&run=a110d954-edd7-4829-88d4-6ee0a26cb803)
- **Rules.** Rules Lookup returned the occupancy excerpt for a query about standing while grappled without saying the requested rule was missing. On a separate question about moving through an ally’s space and ending a turn there, that exact SRD 5.2.1 p. 14 passage covered the occupied destination and left passage through the ally unanswered. The GM could close the reader and continue the same scene. Next scene previewed the card and required an explicit **Make Current** to commit the move.

The paired trial proves that the author can attach a publisher passage and a separate GM can read it from the same saved adventure, run the authored route, and resume a captured fight. The standalone source picker also opened both wand-related passages in a separate smoke Plan and Play session. The limited rules results and roster omissions still require GM work. [Manual picker smoke](https://github.com/Drakosfire/DungeonMindBuddy/pull/6032#issuecomment-7437353224)

### December 5 exact Play ruling and page visibility

On `fe7dc94b53b8775866a207b735baafeff3372838`, Rules Lookup returned no matching evidence for opportunity attacks and standing while grappled. A paraphrase about ending a move where another creature is standing opened the applicable SRD 5.2.1 p. 14 passage. Closing it left House current. [Live Rules Lookup evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/6034#issuecomment-7437649532) · [Serving deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47517443941)

In the same Sheep session, ordinary Send identified the inspected wand card, the current House scene, and a concrete detail from the inspected card. An earlier ruling request with a whole-document reference identified the publisher conflict and opened the full source. With **@ Reference → Sources → Read passage → Include passage**, the operator selected *Consequences* and *Modified Wand of True Polymorph* separately. **Ask for a ruling** then distinguished the two publisher outcomes, left precedence to the GM, and produced links that each opened the exact selected excerpt. Closing the excerpts left the wand card visible and House current. Both section references were explicitly selected, so this verifies section-backed rulings in Play. Automatic section discovery from a whole-document reference still has a full-document fallback. [Sheep Play session](https://buddy.dungeonmind.net/play?world=world-34f907f8b83f4b27a8f26c35cbe413e9&run=a110d954-edd7-4829-88d4-6ee0a26cb803)

The exact ruling turn was `62fb24ac-8b39-454d-aa10-72507de0d2af`. The labeled `[TEST] Sheep Play page awareness` conversation was archived and verified absent from the active library. The retained trial Plan uses a different conversation for its saved Guz citation. The transcript exposed no model usage or cost.

### December 5 outline editing across saved sessions

On serving revision `fe7dc94b53b8775866a207b735baafeff3372838`, a separate signed-in test Plan used title cards for Arrival and the wheel room. The operator saved two conditional outcomes from Arrival that converged at the wheel room. The first Play session captured that edition. [Serving deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47517443941)

- **Reuse as shipped.** From Contents, **Insert scene** on the brass-key path added *Turn the brass key*. The outcome text stayed intact and the new card had a continuation to the original destination. The window outcome still went directly to the same destination. A new Play session followed the brass-key choice through the inserted card to the wheel room, and reload retained the wheel room as current. [Saved Plan](https://buddy.dungeonmind.net/plan?world=world-34f907f8b83f4b27a8f26c35cbe413e9&documentId=22398058-6ef5-4a95-a4e0-cdcf13a845d5) · [Edited-edition run](https://buddy.dungeonmind.net/play?world=world-34f907f8b83f4b27a8f26c35cbe413e9&run=b27a577a-bcb9-4c96-9cfd-5057486c4ff1)
- **Connect or expose.** In Document, placing the cursor in the first scene heading exposed **Insert Scene before this one** in Edit. It added the cold open before Arrival. Review initially retained Arrival as the selected **Begin at** scene. Explicitly choosing the new scene started the later session at the cold open. Reopening the original run retained Arrival as current and the original two-scene edition. The launch suggestion still needs to account for an inserted cold open. [Original-edition run](https://buddy.dungeonmind.net/play?world=world-34f907f8b83f4b27a8f26c35cbe413e9&run=079623a1-ac37-4d83-8bd8-ab94c2aa6e5e)
- **Verified gap.** A connected choice requires a destination for each outcome. **Leave unconnected for now** applies to the exit from a new scene that is already linked from the choice. **Add Scene to this Beat** puts the scene in the Plan’s playable scene order. Editors can keep ideas in prose. An author needs a visible way to save a titled scene idea outside the playable route and place it when ready.

### December 5 session-only fork and adoption

On `fea0a1458247555b88a48c62d0261f1fda2d2dc3`, an operator used **Add session fork** then **Save for this session** to make *Check the signal lantern* available while the party stayed at the cold open. The operator entered it, saved a scene note, rejoined the watchhouse, and reloaded. Play kept the watchhouse current and marked the fork visited. [Serving release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47519813786)

**Keep in adventure** opened the Plan preview with the original departure, GM cue, and rejoin. The fork was absent from the Plan scene list before **Add fork to Plan**. After that explicit action, saving and reopening retained the new route and its continuation to the watchhouse. A fresh session followed both links. The original session still used its old prepared edition and reopened the saved note on its session fork. [Original run](https://buddy.dungeonmind.net/play?world=world-34f907f8b83f4b27a8f26c35cbe413e9&run=acc59547-06ee-4850-b742-526536daa345) · [New run with the adopted route](https://buddy.dungeonmind.net/play?world=world-34f907f8b83f4b27a8f26c35cbe413e9&run=f28196ed-3760-42cc-8255-1aba3af88304)

### December 5 deployed Plan-to-Play evidence

The World-reference release merged in [#6043](https://github.com/Drakosfire/DungeonMindBuddy/pull/6043), with `a0ca4838eb4a752dc1b4ba825ba5f342e52f49b7` staged and serving. The deployment passed public readiness and the signed-out authentication probe. In Plan, the operator placed the cursor in the lantern cue and used **Edit → Insert blocks → Insert World reference** to add Finethir Shinebright. The link survived Save and reload. In a new session, the operator inspected *Check the signal lantern* while *A lantern in the rain #* remained current. **Read supporting source** opened the exact excerpt where the sheep introduces itself as Finethir Shinebright. Closing the passage and preview returned keyboard focus to the reference on the inspected card. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47521729671) · [Saved test Plan](https://buddy.dungeonmind.net/plan?world=world-34f907f8b83f4b27a8f26c35cbe413e9&documentId=a2272ce0-9a41-47fb-9a8c-a38443def90c) · [Captured test session](https://buddy.dungeonmind.net/play?world=world-34f907f8b83f4b27a8f26c35cbe413e9&run=9cdf9a0c-d039-41f5-bbd3-a5c6c50b4063)

| GM action | Disposition and owning area | Verified behavior and remaining limits |
| --- | --- | --- |
| Put down titles, keep an idea aside, and connect the route | Connect or expose · Plan document and scene structure | A Plan idea saved and reopened outside the route, then became a cold open. Inserting on a path kept its condition and shared rejoin. New runs take the saved opening and earlier runs retain their captured editions. The idea shelf is available in standard editable Document view. [Idea placement](https://github.com/Drakosfire/DungeonMindBuddy/pull/6039) · [Opening review label](https://github.com/Drakosfire/DungeonMindBuddy/pull/6040) |
| Zoom from a card, look ahead, and return | Connect or expose · Plan and Play Contents and card readers | In Play, the operator set the outline to 105%, inspected the signal lantern, opened its card, and reopened the outline with the same selection and zoom. Watchhouse remained current in the [adopted-fork run](https://buddy.dungeonmind.net/play?world=world-34f907f8b83f4b27a8f26c35cbe413e9&run=f28196ed-3760-42cc-8255-1aba3af88304). The retained Hempholm trial used **Make Current** to enter the raid because its Plan lacked an authored onward path. |
| Put a table, statblock, image, or fight by a cue | Connect or expose · Plan insert actions, shared card readers, Play combat | A rolled table restored its highlighted result, the saved statblock and image opened independently, and the five-caretaker fight restored saved HP and active turn. Sheep still exposed manual roster preparation and delayed reinforcement friction. [Roll evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/6008#issuecomment-7434130699) · [Statblock and image evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/6010#issuecomment-7434397847) |
| Follow a cue to its source or reviewed World object | Connect or expose · Plan source picker and shared reference readers | Publisher passages reopen from a saved card. The deployed check above verifies graph-object insertion, save, captured Play, source reading, and return focus. |
| Ask for a ruling with the scene in view | Connect or expose · Rules Lookup and Buddy | An occupancy ruling opened its SRD passage. An underdetermined wand outcome opened both publisher excerpts after explicit section selection. A whole-document request can open the full document. |
| Improvise, rejoin, and optionally adopt | Connect or expose · Play progress and Plan fork adoption | Session notes and visited state survived reload. The fork only entered a future session after explicit adoption. The original session retained its edition and note. |
| Ask Buddy about an inspected card | Reuse as shipped · Play conversation context | The real send distinguished the inspected wand card from the current House scene and cited a visible detail from the inspected card. |

**Independent trial limits.** The paired Sheep trial proves pass-off of the unchanged saved Plan, a connected route, an exact publisher passage and a resumed fight. Author and GM used an operator because their browser inventories were empty. Their run still required GM prep for absent creatures and delayed arrival. A direct-browser repeat with a usable roster remains the stronger test of whether a new user can sit down and run the entire adventure. Successful operator smokes above verify individual product capabilities.

### December 5 Sheep trial with reinforcements

On serving revision `64c5a2670e394c54176a0e237e511fee86a68d5c`, a fresh author and a separate GM directed an operator through the signed-in desktop interface because both agents had empty browser inventories. The operator relayed visible product output, summarized publisher sections at the author’s request, and entered the author’s content and scene choices. The GM received the unchanged saved Plan. [Serving deploy](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47522929193) · [Reinforcement implementation](https://github.com/Drakosfire/DungeonMindBuddy/pull/6045)

- **Authoring.** Buddy’s direct-edit request first asked where to place the material. The follow-up continued retrieval without a usable proposal before the author proceeded manually. The saved result reopened with five scene-bound passages, both Guz outcomes linked to the tower, and two selected encounter versions. The Guz roster had six actors. The tower started with Noke and three apes, with the bear, wyrmling and mouther waiting. Launch review defaulted to the prep card. The GM chose the downtime scene at session start. [Saved author Plan](https://buddy.dungeonmind.net/plan?world=world-34f907f8b83f4b27a8f26c35cbe413e9&documentId=122ca997-e34e-4499-98d5-eef9b13aa5e6)
- **Running.** The GM previewed the tower roster while downtime stayed current. At Guz they read the exact publisher passage, selected the prepared outcome, then made a session-only shepherd’s hut detour and used its explicit rejoin to get to the tower. They ran four opening actor turns and entered the bear in Round 2, then saved Noke at 48 HP. Reopening the same fight retained Round 2, Sword-bearing Ape 1 active, Noke at 48 HP, five active actors including the bear, and the wyrmling and mouther waiting. [Saved Play session](https://buddy.dungeonmind.net/play?world=world-34f907f8b83f4b27a8f26c35cbe413e9&run=a796dc7f-1283-4f1c-836b-7a9161c28eed)
- **GM verdict.** The story and turn order were runnable. Unset HP disabled damage on the apes, bear and mouther. The GM could open the exact SRD 5.2.1 p. 14 occupancy passage and return to the same fight. That citation addressed ending movement and left hostile-space traversal unanswered. Rules Lookup gave an explicit source gap for the asked *Enlarge/Reduce* concentration and damage ruling. The retained SRD extraction contains verified evidence for the spell on PDF pages 127–128, but the deployed lookup did not include it. The adventure refers out to the Monster Manual for several creatures. Preparing supported mechanics requires explicit source/edition selection.

The deployed trial demonstrates author-to-GM continuity, an improvised rejoin, and a saved reinforcement joining the captured roster. The separate GM would bring a rules reference and fill missing combat stats before running the tower as a self-contained fight.

### December 5 Sheep follow-up with sourced combat values

The author approved using the earlier rules era’s SRD 5.1 for AC and HP missing from the adventure extract. The operator entered the approved numbers and cited the PDF in actor notes. The revised tower has Ape AC 12/HP 19 (p. 366), Brown Bear AC 11/HP 34 (p. 369), and Gibbering Mouther AC 9/HP 67 (p. 314). The Guz roster also uses Wolf AC 13/HP 11 (p. 393) and Pony AC 10/HP 11 (p. 386), with the adventure’s INT/WIS override for Shinebright. Initiative remains unrolled. Launch review selected both revision 3 encounters; the previous session reopened its revision 2 fight with Noke at 48 HP and unset ape HP. [Saved Plan](https://buddy.dungeonmind.net/plan?world=world-34f907f8b83f4b27a8f26c35cbe413e9&documentId=122ca997-e34e-4499-98d5-eef9b13aa5e6) · [Wizards’ Creative Commons SRD 5.1](https://media.dndbeyond.com/compendium-images/srd/5.1/SRD_CC_v5.1.pdf)

A fresh GM directed an operator after its own browser inventory returned empty. They opened the Guz passage, followed **Keep Shinebright safe and head to the tower** through **Continue**, and started the captured fight with the three reinforcements waiting. Applying ten damage to the first ape saved it at 9 HP. Reload retained all three ape values (9, 19, 19), Round 1 with no selected actor, four active actors, and three waiting. The GM found the fight runnable from the same Plan. The earlier trial separately verified resuming a selected actor in Round 2 and entering the bear. [Follow-up GM session](https://buddy.dungeonmind.net/play?world=world-34f907f8b83f4b27a8f26c35cbe413e9&run=53483f4e-bd46-4d6d-9e7d-e5dc912f38d6)

The author approved a citation-only revision after the GM found that *The House in the Woods* ended before the tactics. Two additional publisher *Actions* excerpts now cover the bear emergence, ape flee threshold, Noke retreat, mounted return three rounds afterward, reversion, and desperate self-cast. The ending has the exact *Modified Wand of True Polymorph* activation and failure bands alongside *Consequences*. A new Play session opened all four exact excerpts and returned to the tower. The source and encounter checks used serving revision `b19be28c40272bce5e23747db4f75f906678a5bf`. The same release also returned the exact SRD 5.2.1 spell passages on concentration and enlarged damage, with Round 2, the active actor, and Noke’s HP unchanged after closing. The rules source is explicitly the 2024 edition; the roster sources are the earlier SRD 5.1. [Citation verification session](https://buddy.dungeonmind.net/play?world=world-34f907f8b83f4b27a8f26c35cbe413e9&run=2c1bc579-7572-4fc6-ad31-03165298ce41) · [Spell source deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47525940971)

On `8958014f48d9642fb50bd8c318c483f7e9034227`, a disposable Plan verified that the two publisher *Actions* sections show preceding-heading context when picked and retain two distinct labels in a captured Play card. Each label opened the intended excerpt and closing it returned to the same card. This check used newly attached citations. [Label deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47527679529) · [Label smoke session](https://buddy.dungeonmind.net/play?world=world-34f907f8b83f4b27a8f26c35cbe413e9&run=967a3b17-7c7a-4583-a290-73855507ce0b)

On that release, the operator selected Noke’s tower in Plan Cards and sent a read-only question without supplying the title or scene facts. Buddy described the authored workspace, identified the focused tower confrontation, and read the distinction between the bear’s discretionary entry and Noke’s three-round timer from the card. The user-facing reply did not use the exact surface name **Plan**. The completed one-turn conversation was labeled `[TEST] Sheep Plan page awareness` and archived, then verified absent from the active library. The served UI did not expose provider usage or cost for the turn.

**Remaining trial limitation.** The fresh author and GMs controlled decisions, with the operator executing UI actions and relaying material. No direct-browser independent trial was recorded. The saved test conversation `[TEST] Sheep author direct-edit timeout` shows that the broad authoring request asked where to place the result and the follow-up did not finish. It is retained for diagnosis until the incomplete turn can be traced, then it can be archived. The product trace reader reported no execution trace for that turn, so its terminal cause and provider usage were unverified.

## December 6 live-session dogfood

In Session 31, the GM reported three breaks in the Build → Graph → Plan →
Play workflow. Saved Build documents and Graph nodes were hard to open at
the table, Buddy in Plan felt limited to source lookup and could not
reliably answer beyond the active scene in Play, and editing a live card
interrupted the session. The GM switched to PRIMUS for the Exchange map
description, safe puzzle, loot table, and quartz weight follow-up. This is
user-reported live-session evidence. Combat was not exercised in this
session. Earlier encounter rehearsals establish specific paths but leave
the same live-session handoff to be tested.

Use the [shared workspace design](../Design/DESIGN-first-world-onboarding.md#one-workspace-for-prep-and-live-play)
as the delivery target. Follow the [current delivery priorities](#current-delivery-priorities)
and use these checks to qualify the experience in the ordinary desktop UI.

1. Prepare and run from the same workspace. Edit one read-aloud line in
   place, add an improvised fork, and reconnect it to a prepared card.
   Reopen and verify the edit, fork, and party position. Start a fresh run
   and verify it uses the intended prep with fresh party state.
2. Open the saved Exchange page from the card and find a separate unattached
   document by name. In production, use **Read matching Build page: Tower
   Salvage Exchange** on the Exchange card and **Open document** in the
   toolbar for the unattached map. Read the directions, inspect the map,
   then close with the window control or Escape to resume the same scene.
   Edit a disposable saved page from the window and reopen it independently
   to confirm the change. Use the same return behavior to verify an embedded
   Graph node and a node found through search. The [document window evidence
   log](ROADMAP-document-window.md#production-rehearsal-evidence) records the
   deployed revision, measured timings, and remaining rehearsal checks.
3. Use the same Buddy conversation while preparing and running. Ask what Fellinor told
   Bonogo, develop a puzzle and roll table from the Exchange, then correct
   the quartz dimensions in a follow-up. Check that evidence opens, authored
   facts are distinguishable from suggestions, and the conversation survives
   switching modes.
4. Exercise Combat in the same flow. Open the scene's prepared encounter,
   start it once, make a turn or HP change, reopen it, then return to the
   same scene and party position. Record any friction and repeat the
   affected part after fixing it.

### Signed-in Session 31 rehearsal baseline

The rehearsal used the original Session 31 Plan for inspection and a fresh
run from the existing exact-recovery test Plan for writes. The original
Plan, Build page, and Graph data were inspected without edits.

- **Prep.** Opened Flow outline and selected Exchange. Closing and
  reopening the outline reset its selected item to the prologue.
- **References.** In the test run, Next scene previewed the cold open,
  Make Current activated it, and selecting then confirming Exchange
  followed the prepared branch. Fellinor's attached reference opened the
  Graph viewer in one action. Exchange's attached reference opened the
  Graph object in one action, and its matching-page link opened the saved
  Build page in a second action. This left Play. One browser Back restored
  Exchange and the saved edits. Inspecting Bath House and returning to the
  current Exchange took one action each without committing a group move.
  Exact scroll position and unattached World search remain to be checked.
- **Buddy.** The safe reply cited Graph evidence and reported that it
  lacked exact instructions. The saved Exchange Build page had a passage
  with those instructions. The creative reply produced a labeled puzzle
  and d6 table, but missed the Build page's Inventory and Concrete stock
  examples sections. The quartz answer used 2.65 g/cm³ and estimated
  331 lb. A follow-up with only corrected dimensions returned 248 lb.
  The conversation showed pending status and reopened with saved replies.
- **Run edits.** Editing the Exchange card body and creating a session fork
  that rejoined the next prepared Exchange card both survived reload.
  Opening the editor took one keyboard action. Typing and leaving the editor
  initiated autosave. The change was a GM cue in the test copy. A second
  fresh run started at the prologue and its Exchange card lacked both
  session changes. The rehearsal did not exercise a read-aloud correction.
- **Combat and interruption.** The test copy's active Bath House card
  mentioned a prepared encounter but offered no launch control. The
  Combat round trip and controlled conversation failure remain open.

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

### December 5 scene ruling without a selected passage

On the deployed Sheep tower card, **Ask for a ruling** identified the sword-bearing apes’ adventure-specific replacement attack (10 [2d6 + 3] slashing damage) and flee trigger (below half HP) with no passage selected in the composer. The response quoted the relevant publisher text. Both citations opened the full document. The same question with the exact publisher passage selected opened the cited excerpt. Closing the source kept the tower card current. [Retained Sheep Play run](https://buddy.dungeonmind.net/play?world=world-34f907f8b83f4b27a8f26c35cbe413e9&run=2c1bc579-7572-4fc6-ad31-03165298ce41)

**Verified gap:** A GM can have an exact source link on the card and still get a full-document citation when asking about it. Play submits explicit source references from the composer. Saved card links use a separate reference format. Exact citations should use the existing same-World resolution boundary, with a labeled full-document fallback when a passage cannot be resolved. The labeled test conversation was archived and verified absent from the active library. The UI exposed no provider usage or cost.

### December 5 independent desktop author and GM trial

Both agents controlled their own signed-in browser tabs. The author received the ordinary assignment and isolated World link. The separate GM received the saved Plan and run brief. Neither used an operator relay, and the Plan was handed over unchanged. Both used a background in-app browser tab. [Serving deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47530612369)

- **Authoring.** The author found the publisher source in Build, prepared five scenes and two encounters, and saved the Plan. Review for Play enabled Start with zero connected paths and no saved passage links. Choices were written in prose. Four standard creatures in the town encounter lacked AC and HP, since saved mechanics returned no match and the adventure only referred to an external statblock. The guide stated a GM ruling for the conflicting wand outcomes. [Saved Plan](https://buddy.dungeonmind.net/plan?world=world-34f907f8b83f4b27a8f26c35cbe413e9&documentId=28af9a86-a0c3-466d-b534-5ee46a1c1fc1)
- **Running.** The GM inspected the resolution with Opening still current, added an inn detour, and rejoined Town. They ran through the prepared Guz round, explicitly saved, and reopened at Round 2 with Guz active and Wolf 1 next. Blank HP disabled damage on the wolves and bear. The GM could not follow a prepared branch and found the cited page manually through World Atlas. This run verified independent handoff and recovery, with consequential gaps in prep. [Saved GM run](https://buddy.dungeonmind.net/play?world=world-34f907f8b83f4b27a8f26c35cbe413e9&run=c58ff2c7-c40b-49b8-86f1-6070e7f93bb6)
- **Separate ruling smoke.** On the same release, an ordinary tower ruling with no passage selected opened the exact publisher Actions section. The excerpt contained the adventure-specific attack and flee trigger. Closing the citation left the tower current. [Ruling evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/6056)

**Gap from this trial:** The next author needed connected routes, accessible evidence, and a usable combat roster for the separate GM to follow a prepared branch and exercise damage and recovery.

### December 5 edition-matched combat reference for the next replay

On serving revision `8a917b755071577f9d2600dd0542daeda8f3b6cc`, Review for Play identified four town and five woods combatants without starting HP on the original independent Plan. **Edit encounter** opened the town roster, where the corresponding damage controls were disabled. The original Plan and encounters were left as evidence. [Deployed advisory](https://github.com/Drakosfire/DungeonMindBuddy/pull/6060)

For the next replay, the operator added one new Build document to the isolated Sheep World through the ordinary New page and Save page controls. It lists the five applicable SRD 5.1 creatures' AC and starting HP, with edition, page numbers and attribution, and was reopened from its saved link. This is disclosed World setup using the official rules source. It contains no Plan, path choices, or encounter assignments. The fresh author receives the ordinary task and World link and must discover and use the material through the product. [Saved SRD reference](https://buddy.dungeonmind.net/build?world=world-34f907f8b83f4b27a8f26c35cbe413e9&documentId=16f226ea-2999-45d4-9d6d-587b94008af4) · [Wizards’ SRD 5.1](https://media.dndbeyond.com/compendium-images/srd/5.1/SRD_CC_v5.1.pdf)

The next independent author found the rules reference and used it in a five-scene written run sheet. The author verified persistence and stopped before creating playable scene markers or saved encounter versions. They reported seeing the prior Review for Play control and the heading promotion guidance, but treated the written table reference as the finished artifact. [Reopened run sheet](https://buddy.dungeonmind.net/plan?world=world-34f907f8b83f4b27a8f26c35cbe413e9&documentId=1940949a-3639-4d9d-8132-4d5e6e8fd5a7)

The production successor `81c5897c0ebe9ac1231a38e524d3176259a6fe3c` exposes **Prepare for Play** in the same navbar slot where structured Plans show **Review for Play**. Signed-in verification observed each state on its corresponding retained Plan. Focused mounted verification exercised the conversion, committed save, and review sequence. The retained Plans were not modified for this smoke. [Preparation release](https://github.com/Drakosfire/DungeonMindBuddy/pull/6072)

### December 5 independent Sheep handoff with no Plan repair

On serving revision `81c5897c0ebe9ac1231a38e524d3176259a6fe3c`, fresh author and GM agents each operated the signed-in desktop browser directly. The author received the ordinary brief and isolated World link. The previously documented SRD reference was the additional World setup. No prior Plan, implementation steps, or answer key were supplied to the author. No test operator edited the saved Plan before or after handoff. [Production cutover](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47535992339)

- **Authoring passed for this handoff.** The reopened *Hooves at the Door* Plan contains seven playable scenes and a tower scouting choice with two connected paths. Review selected version 2 of the Guz, tower guards, and Bed Dragon encounters and enabled Start. None of the selected encounters displayed an unrecorded starting HP warning. The author used the saved publisher source for adventure cues and the SRD 5.1 reference for standard creature AC and HP. The guide marks the conflicting wand outcomes as a table ruling. It contains World document links and page references in prose. Review reported zero attached passage links. [Saved Plan](https://buddy.dungeonmind.net/plan?world=world-34f907f8b83f4b27a8f26c35cbe413e9&documentId=8cb431c9-330c-4fab-83ac-530fb2f41dad)
- **Running passed on the unchanged Plan.** The separate GM previewed *The cracked oak wand* while *The sheep with the scroll* stayed current. They played through Guz and the trail, improvised *Millstream detour*, rejoined *Scout the living-oak tower*, and took **The guards engage → Fight on the lawn and platforms**. The prepared five-combatant roster opened without changes. The GM dealt one damage to Greatsword Ape 1, finished the five turns in Round 1, then saved and reloaded. After advancing and saving again, reload reopened encounter revision 4 with Round 2, Greatsword Ape 2 active, Greatsword Ape 3 next, and Ape 1 at 18/19 HP. [Independent GM run](https://buddy.dungeonmind.net/play?world=world-34f907f8b83f4b27a8f26c35cbe413e9&run=6bec64de-1f2f-4af2-a3fb-7ff974c22ee0)
- **Rulings and citation provenance.** The GM opened the exact *Enlarge/Reduce · Duration* excerpt in the 2024 SRD. That established citation navigation and exposed the edition mismatch with the 2014 Plan. The broader size-and-damage question returned no match. The GM’s follow-up browser inventory was empty, so the operator repeated only the read-only publisher ruling in the same run. **Ask for a ruling** opened the exact publisher v2 *Actions* excerpt for the sword-bearing apes without a selected passage. Dismissing it left the fight current with Round 2, Ape 2 active, and Ape 1 at 18/19 HP. The labeled test chat was archived and verified absent from the active library. Model usage and cost were not exposed in the UI. The underdetermined wand question and inspected-scene visibility were verified in the earlier Play ruling smoke above.
- **Remaining friction.** Rules Lookup did not supply full edition-matched standard creature and spell rules. The author supplied the optional Mouther's AC and HP in its scene notes for manual entry, flagged missing Noke abilities, and made a stated wand ruling. The publisher material had no usable map. These gaps did not require repairing the Plan to run the prepared route or resume the selected encounter.

The independent handoff verifies authoring and running together. The earlier deployed evidence table verifies the other workflow boundaries: Hempholm branch inspection and prepared combat, outline insertion and exact saves, card embeds and folded roll state, saved passages and accepted graph references, genuinely underdetermined rulings, and explicit adoption of a session fork. The exact publisher ruling in the final run is an operator verification, while the authoring and GM gameplay checks were performed independently.
