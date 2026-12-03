# Sizzek surface experience: deployed comparison

**Observed 2 December 2026**, in one desktop in-app browser at approximately 1280 × 720. The walkthrough selected the signed-in owner's Sizzek World, opened each main surface, opened `Sizzek's Apprentice` in Build and selected Sizzek in Graph. It then signed out and followed the ordinary top-level navigation. No source content was edited. The deployed revision and guest release configuration were not independently established. These are the states observed in this session, not proof of all account states, data inventories, or deployment configuration.

The [onboarding design](../Design/DESIGN-first-world-onboarding.md#aspirational-surface-order-and-visual-quality) describes the target visual quality and navigation order. The generated Lantern Archive mockups are aspirational illustrations with fictional content and controls; they do not prove that the illustrated features exist, nor define Sizzek canon. Compare the quality of hierarchy, legibility, atmosphere and useful actions, rather than transplanting invented sample data or decorative UI.

## Cross-surface findings

- **Signed-out demo is not visible in this observed session.** Home showed the generic “mill at dusk” preview, not Sizzek. Graph showed “The hosted service does not expose the local-only playground graph” and a sign-in link. Build, Plan, Play, Ingest and Combat opened sign-in screens. This contradicts the desired signed-out Sizzek demo in this session; the cause, other deployments and configuration are unverified. Preserve the owner's direction that the whole Sizzek demo is player-safe and intended to be accessible signed out through normal surfaces. Do not infer that private Worlds should be made public.
- **Navigation does not follow the intended journey.** The observed order was Home, Graph, Plan, Play, Ingest, Build, Combat Tracker; the target is Home, Build, Plan, Play, Graph, Ingest, Combat Tracker. The unfinished Start tour control was visible on signed-in workspaces and remains a removal target.
- **Aesthetic is uneven.** Build and Ingest have a coherent dark, parchment and gold foundation; Home in the signed-in selected-World state is a bare heading and link, Graph looks sparse and technical, and Combat's empty state has almost unreadable dark button text. A polished mockup should not be mistaken for a functional specification or evidence of accessibility.
- **Content and interaction are as important as styling.** In the signed-in World, Build contained Sizzek sources, but Plan opened a blank draft, Play reported no sessions, and Combat reported no encounters. These observations refer to the selected signed-in World and its displayed inventories. They do not prove no guest release or other stored plan or encounter exists elsewhere.

## Surface-by-surface

### Home

**Observed:** signed in with Sizzek selected, Home showed only “Sizzek World” and “Open Build workspace.” Signed out, the more polished generic Home showed “Your world, ready for the table,” a mill illustration and a sign-in action. The top navigation was present in both states.

**Meeting:** the signed-out Home has warm imagery, legible editorial typography and a clear sign-in action. **Falling short:** neither observed state introduces the Sizzek one-shot as the interactive example or makes the primary creative path as clear as the concept. The signed-in selected-World Home is especially sparse. **Direction:** make the existing Home invite creation and provide an actual route into the Sizzek example through normal surfaces; identify the source one-shot as `Sizzek's Apprentice` where appropriate and verify the intended public title and content. Preserve links to DungeonMind.net. Do not add another landing page.

### Build

**Observed:** entering Build with Sizzek selected displayed the parchment “Start with a spark” starter rather than a Sizzek document. Open document listed `Sizzek's Apprentice`, `Sizzek's Timeline`, `Carnival Mechanics`, `Izmati Prep`, `Izmati Recap`, `Sizzek’s Winter Wonderland` and other pages. Opening `Sizzek's Apprentice` showed the saved source on a parchment page with controls for source actions, graph linking, images, extraction and Buddy.

**Meeting:** actual adventure text exists, opens in the editor, and uses the established paper aesthetic; the document picker exposes multiple sources. **Falling short:** the example is not loaded on entry; its document reads as long, relatively plain text without the illustrative hierarchy, inline media and visible supporting context in the mockup. Important actions are compact or icon-led and the picker exposes internal World identifiers. **Direction:** start the demo on a relevant real document, make other sources easy to find, improve hierarchy and relevant media while preserving source text and editing. Verify real image placement and save/reopen before presenting it as working. The prior audit's placement failures are historical, not re-tested here.

### Plan

**Observed:** Sizzek-selected Plan opened `New Plan`, an empty parchment draft, with Start Play disabled. The visible Plan selector offered only New Plan in this session.

**Meeting:** a recognizable Plan workspace and document/Markdown modes exist. **Falling short:** the one-shot's prepared scenes, choices, encounter context and clear Start Play path pictured in the mockup were not present in this observed state; a blank page gives no adventure-specific guidance. **Direction:** provide an actual prepared Sizzek one-shot Plan with readable scene navigation and usable choices; ensure saving and playable structure are understandable. Verify the actual selected data and launch path, not merely a visual placeholder.

### Play

**Observed:** Play said “No sessions in this World yet” and offered Open a Plan. It described scenes, read-alouds, images and session notes, but no Sizzek scene loaded.

**Meeting:** the empty state communicates the Plan prerequisite and distinguishes a session copy from its Plan. **Falling short:** the mockup's ready-to-run scene, actionable choices, contextual encounter and notes were not available in this observed state. **Direction:** prepare and open the actual Sizzek Plan in Play, showing a useful scene with table-facing information and an accessible encounter path. Confirm session creation, state and reset behavior in the intended guest and signed-in experiences separately.

### Graph

**Observed:** Sizzek Graph loaded 16 objects and 10 listed relationships, with 11 objects shown. Nodes clustered near the center with truncated labels; the sidebar initially prioritized read-only and partial-native-read information. Selecting Sizzek showed an Overview of “Delphinus works with Sizzek,” a source control and collapsed relationship groups. The sidebar stated object creation and connections were read-only.

**Meeting:** the World has an explorable graph, an object detail panel, relationship groups, search and a supporting-source control. **Falling short:** the selected node does not immediately communicate who Sizzek is; named connections and the graph labels are harder to read than in the mockup. The limitations dominate first impression, and the depicted direct node editing is not available in this observed hosted-owner graph. **Direction:** use a readable initial fit, descriptive source-grounded node summaries and navigable named connections; keep partial-data warnings accurate but secondary to the story. Deliver creation and editing through the supported contract rather than drawing nonfunctional controls.

### Ingest

**Observed:** the Sizzek-selected Ingest screen offered “Bring a source into the story,” linked to Build, and explained that nothing enters Graph until reviewed. It did not open a source review in this entry state.

**Meeting:** the introductory panel uses the visual language and states the review-before-publication boundary. **Falling short:** it does not immediately show the source, proposed people, places, relationships or their evidence as in the mockup. The entry asks the user to navigate away to start the task. **Direction:** make the actual source-to-extraction-to-review path clear and visually coherent; expose source evidence and readable relationship endpoints when a run is available. Do not imply that a review screen exists on this route or that suggestions are trustworthy without verifying the implementation. The prior audit observed incorrect preselected suggestions; correctness and selection safety are functional work, not merely presentation.

### Combat Tracker

**Observed:** with the signed-in Sizzek World selected, Combat showed “No encounters yet,” a system selector and a new-encounter field. The Create and Load sample buttons appeared very dark against dark fills; contrast was not instrumentally measured. No Sizzek encounter appeared in the visible selector.

**Later reproduction, 2 December:** On [production revision `1cc1d2b`](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47015426959), open Combat in the signed-in, empty **Uncoached Navigation Trial** World. The enabled Create and Load sample controls use computed text `rgb(48, 35, 22)` on `rgb(35, 43, 60)`, approximately **1.08:1** contrast. Expected: readable action labels with sufficient contrast, while keeping disabled and enabled states distinct. Owning area: Combat empty-state controls and their theme styling. No encounter was created during this check; other themes and states were not measured.

**Meeting:** the workspace contains encounter selection, creation controls and a statblock area. **Falling short:** the mockup's prepared combat, readable participants, active turn and statblock were absent in this observed state; empty-state action contrast is visibly poor. **Direction:** provide and connect a real prepared one-shot encounter in the intended context, verify its stats and persistence, and fix control contrast and visual hierarchy. Do not claim a scene-linked encounter is absent from every store based on this one standalone selector.

## Recommended order

1. Identify why the deployed signed-out session does not offer Sizzek and restore the intended guest journey through the existing surfaces. Confirm the live release and configuration before changing them.
2. Prepare and connect the real `Sizzek's Apprentice` source, Plan, Play session and encounter in each intended context; verify the user can move among them and distinguish demo state from their own World.
3. Reorder and clarify shared navigation, make Create World visible, remove the unfinished tour, and establish the requested accessible keyboard control explanations.
4. Improve Graph's initial fit and story-first details, source review and Build document presentation. Resolve actual authoring and media gaps with their owning contracts; visual styling alone cannot supply those operations.
5. Apply the visual quality target across Plan, Play, Combat and their empty, loading and error states; check contrast, responsive layouts, keyboard and screen-reader behavior. Use verified, appropriate Sizzek artwork and source content rather than generated mockup lore.
6. Record written guides and captioned short videos against the delivered flows, then observe the commissioned creator completing the actual one-shot assignment with diminishing assistance.

This is a focused visual and navigation walkthrough, not a full functional, accessibility, security or release audit. No full test suites were run. No standalone screenshots were retained; the observed browser states were inspected during the session.
