# Design: Learn Buddy by creating a first World

**Status:** proposed product and learning design, 2 December 2026. Companion: [first World onboarding roadmap](../Roadmaps/ROADMAP-first-world-onboarding.md). The design describes the intended experience; it does not claim that current production supports every action. Implementation must respect the [source-to-World authoring contract](DESIGN-source-to-world-authoring-interaction-contract.md) and the existing [interaction language](ui-language/DESIGN-interaction-layer-language.md).

The [one-shot creator problem brief](DESIGN-one-shot-creator-problems.md) defines the immediate commissioned creator, the intended deliverable, and the assumptions to validate with them.

## Design intent

A new user should learn Buddy by making a small piece of their own adventure. The UI makes the next useful action visible, tutorials explain goals in context, and short videos demonstrate real workflows. Teaching follows **demonstrate → do together → try independently**: show one example, invite a small action with support, then let the learner apply the same idea to their own material. Users may skip any lesson, return later, or begin with existing notes.

Use the product's established visual language: dark framing, warm paper, readable serif headings and restrained gold accents. Help should feel like part of the workspaces. Do not add another boutique landing page or replace ordinary Buddy surfaces with a special onboarding application.

## Aspirational surface order and visual quality

Arrange the primary navigation in the order **Home → Build → Plan → Play → Graph → Ingest → Combat Tracker**. Build, Plan and Play should be the first and most prominent working surfaces; the remaining destinations stay easy to discover and use throughout the journey. Preserve direct access, keyboard navigation, clear active state and usable overflow at narrow widths. The [navigation readiness report](../Reports/REPORT-navigation-readiness-2026-12-02.md) records the order and related behavior observed in production, along with remaining first-World and guest gaps.

The creator's mockups set an aspirational quality bar across the existing surfaces: warm, inviting fantasy atmosphere; legible parchment workspaces within a dark shell; meaningful character, place and adventure imagery where available; strong typography; clearly named actions; and source-backed details that make the World feel alive. Each surface must still prioritize its real task, readable content, accessible contrast, actual user control and responsive layout. The mockup's Lantern Archive, characters and mechanics are illustrative placeholders, not Sizzek canon or implementation specifications. Do not copy invented sidebar items, mandatory imagery, false relationships, or unverified capabilities from the mockups. Their buttons depict intended interactions, not evidence those interactions currently work.

The [Sizzek surface assessment](../Reports/REPORT-sizzek-surface-experience-2026-12-02.md) compares the deployed signed-in and signed-out views against that direction, with observations and limitations separated from proposed work.

## First open: an invitation to make an adventure

The first visit should answer three questions at a glance: **What can I make? Can I see it in action? Where do I begin?** The immediate audience is the friend commissioned to create a one-shot, so the page speaks to that job while remaining useful to other visitors. This is a design proposal, not a description of currently deployed behavior or a claim that every action works today.

Use the existing Buddy Home and the normal Graph, Build, Plan, Play and Combat surfaces. Preserve the established ink, parchment and gold visual language, with evocative adventure content and a clear reading order. Avoid another landing page, a blocking wizard, setup questionnaire or compulsory tour. The desired experience has as little friction as practical; sign-in remains necessary for an owned World, and review remains necessary before publishing extracted knowledge.

### Signed out: show the destination and let them try it

The existing Home introduces the task in the first viewport:

> **Make your next one-shot.**
> Bring an idea to life: build the people and places, connect your notes, and prepare an adventure for the table.

Present two clearly labeled actions together:

- **Create your World** is the primary action. If signed out, explain that sign-in is needed to save a personal World, then return the creator to World creation after sign-in. Do not create or modify a World until the user confirms its name.
- **Explore the example** opens the existing player-safe Sizzek one-shot in ordinary Buddy surfaces without signing in. Use the verified one-shot title when it is known; do not invent one. Give a concise orientation to the example and a clear route back to creating a World.

A small, real example from that one-shot should reveal the product's value: select a character or place in Graph, see a meaningful description and a named connection, open the supporting source, and move into a prepared scene. Present Graph, Build, Plan, Play and Combat as ways to explore the same adventure, using normal navigation. Include a short, optional “See how Buddy helps” explanation where a cited answer or creative suggestion is available; accurately label a saved answer, and do not depict unverified live actions as available. Do not fill this preview with another invented adventure or imply the visitor's edits are the author's private content.

The entry should feel inviting through a particular piece of the adventure, useful copy and the existing visual craft. Avoid a wall of feature names, internal system terms, or a checklist that must be completed before exploration. Offer a quiet, persistent link to written help and a short captioned introduction for those who want them. The demo must not require the tutorial or the video.

### Signed in: move directly into making

If the user has no selected World, keep **Create your World** prominent and retain a secondary route to the example. Ask only for the World name needed to create it; defer optional choices. On success, open Build in the newly named World. Keep New page visible beside the option to bring existing notes. Graph is available from the same World when the author wants to explore people and places. Suggested first-page prompt:

> **Your World starts here.**
> Write the moment the players arrive. What do they notice, and what can they choose?

Offer direct paths to write a first page and bring existing notes into Build, alongside graph creation/editing when those actions are supported. A compact optional “How to begin” reference and matching short video should be reachable here. Do not automatically write example text, create objects, or make a user watch a video. Treat provisioning, failure and retry states honestly, preserving entered work.

For a returning user, make it easy to continue their last relevant World or select another, while keeping Create World visible. Do not assume an unverified ability to recover a particular last document. Help should be accessible from the workspace when needed, not only on Home.

### First useful loop: source to graph to Buddy

1. **Start with a small idea.** In Build, create or import a source, add a short premise, save it and see a clear saved state. Offer an optional original example and a written guide; the friend can use their own material.
2. **See what Buddy found.** From the saved source, start extraction. Show suggested people, places and relationships in readable language with supporting excerpts. The user can reject or correct mistakes and explicitly confirm what enters the World.
3. **Explore the result.** Open Graph with the accepted objects visible and legible. Select a node, follow a named relationship and check its source. Offer a direct supported path to add or revise an object or connection, then show the saved change.
4. **Ask for useful help.** Offer an example creative request and a separate question connecting two sources. Distinguish a proposed edit from an answer; show citations and uncertainty, let the creator accept or reject changes, and make saving and reopening clear.
5. **Bring it to the table.** From the creator's own material, make a playable Plan, open it in Play and prepare an encounter. Teach beats by grouping scenes the GM expects to run together. Carry the saved opening into Play in the same World.

Use **demonstrate → guided attempt → independent action** throughout. The first demonstration is brief and dismissible; the written guide and short captioned video remain available. The learner should be able to skip guidance, move between surfaces and return to it without losing their place or work. The tutorial should never claim completion based on a button click alone: a saved page, reviewed graph item or playable scene is the visible outcome.

### A worked first visit

The friend opens Buddy on desktop while signed out. In *Sizzek’s Apprentice*, they read a passage in Build, follow a sourced connection in Graph and open a prepared scene to see what the GM will have at the table. Create World takes them through sign-in and into Build with their own World name visible.

They write a scene in which a ferryman offers the party a crossing if they return a stolen bell. After saving, they reopen the page and recognize their wording. They can keep writing, explore a connection in Graph, or prepare this passage for play. Graph review and Buddy suggestions are optional here.

### From the writer’s page to a playable scene

| Moment | What the desktop experience should make clear |
| --- | --- |
| Leave Build with a saved page | Identify the page and its World. Give the writer a discoverable next action or nearby guide for preparing this material in Plan. |
| Choose a Plan | Show how to create or open a Plan in that World and bring the selected passage into it. Explain the actual behavior: if the writer copies text manually, show both endpoints and the steps to return to the source. If a supported action copies or links material, explain what a later source edit will affect. Verify the behavior before naming the control in a tutorial. |
| Prepare the opening | Keep the ferryman’s offer visible as the author shapes it into an opening scene with a decision. Explain any required structure at the point of preparation. Let the author save, reopen the Plan and check that the Build page still contains their original prose. |
| Run the scene in Play | In the same World, start the saved Plan, run the decision and record the party’s choice in the scene notes. Reopen the session and check that the choice persisted. |

The [desktop guide](../Guides/GUIDE-desktop-one-shot.md) records the production walkthrough from Build through Play in one World. The ferryman example is original teaching material for the writer’s World.

### For the GM who thinks in outlines

Let the writer start with names. In the proposed Plan outline, three scene titles and one decision make a useful first draft. Zoom from the whole evening to a beat, open its scene card, add a clue or an encounter, and return to the same spot. Use the authored scene names throughout Plan and Play. The ordinary Build-to-Plan guide remains the reference for today’s controls.

Teach this in three passes. Demonstrate the celebration and fire routes in Hempholm, invite the writer to outline what happens if Guz captures the sheep, then let them build a fork for their own adventure unaided. Pair a one-page reference with a short captioned recording of that same zoom, edit, launch and return sequence once it ships. The recording should show the cursor selecting a prepared encounter and the GM deciding when it starts. [Worked outlines and proposed interaction](DESIGN-outline-first-plan.md)

### Plan and Play in one adventure workspace

An outline is useful all evening. In **Plan**, the GM shapes the prepared adventure. In **Play**, the same outline follows one session. Keep the adventure title, scene identities, selected card and zoom position across mode changes. Keep the current session scene visible even while the GM inspects another card. **Back to current scene** returns to its notes and encounter. Retain the existing Plan and Play navigation shortcuts as entry points during evaluation. The mockups show the possible consolidated **Adventure** tab. Decide its navbar placement after observing the walkthrough.

**Make a card anywhere.** The card menu offers **Insert scene before** and **Add path**. Inserting before the opening creates a new suggested start for future sessions. Inserting on an existing connector splits that path and keeps its original condition on the first leg. The toolbar’s **+ Scene** also accepts a title alone and keeps it under **Unplaced scenes** until connected. All operations have keyboard actions, including choosing an existing destination by title.

**Improvise at the table.** From the current card, **Add path** offers a new scene or an existing one. **Enter scene now** saves the session fork and moves play. **Add path only** saves the possibility and keeps the party where it is. Connecting a fork back to a prepared card reuses its identity, references and captured encounter. Following that connection is a separate decision. Session additions survive reopening. Afterward **Keep in adventure** previews the scenes and paths to add to the prepared Plan for future sessions.

Teach this with one continuous example. Insert a cold open, let a player invent a shortcut through a mill, then link the mill back to the tower. Ask the learner to point out the current scene and predict which changes another session will see. [Three desktop mockups and walkthrough](DESIGN-outline-first-plan.md#one-workspace-from-cold-open-to-live-detour)

**Keep table references on the scene card.** Let the author embed a roll table, statblock or image alongside the cue that uses it. A collapsed summary identifies the type and name. Opening one reference leaves the others as the GM set them. Roll inside the expanded table, highlight the result, and preserve it when the GM folds the table. Give images meaningful alternative text and keep statblock mechanics legible at desktop reading size. [Hempholm desktop rehearsal](../Roadmaps/ROADMAP-first-world-onboarding.md#hempholm-desktop-rehearsal-for-slices-1-and-4)

### Learn from Sizzek, then create something original

The first experience is a real adventure to explore, followed by the creator's own project. The user can move among normal Buddy surfaces instead of completing a separate demonstration application. The whole intended Sizzek example is player-safe, per the owner; selecting or filtering individual facts as a condition of demonstrating it is not the goal. Signed-out actions should have clear, verified persistence and reset behavior, and the user should be able to tell example work from their own World.

**Explore an adventure.** On first opening Buddy, the visitor can immediately enter the Sizzek example without signing in. They encounter the one-shot in context: read a real source in Build, open an informative character or place in Graph, follow a named connection and inspect its source, then move to its prepared Plan, a scene in Play and an encounter. Offer a concise invitation to make a choice, explore a connection or ask a question; do not force a sequence or obstruct existing navigation. If an action is a saved answer rather than live Buddy, label it. Show actual available content and real capabilities; do not invent Sizzek facts, artwork, or one-shot mechanics to match a concept image.

**Start a World.** When the visitor is ready, make Create World an obvious next step. Explain the sign-in needed to save their own work, return them to creation, and open Build with a new-page action and an import option, and keep the empty graph accessible. The example stays separate and never silently seeds their World. The creator can use a written guide or short captioned video, or begin without either.

**Choose how to work.** Make both paths legitimate and easy to mix in the same World. In the hands-on path, the creator writes, imports, reviews extracted material, creates or edits supported graph objects and relationships, and prepares scenes and an encounter themselves. In the Buddy-assisted path, they can request creative suggestions, an edit in the right place, a source-grounded answer spanning multiple facts or documents, and help preparing material for the table. In both paths, the creator can inspect evidence, decide what to keep, correct errors, and save and reopen work. Agent proposals must make their target, effect and review or confirmation state clear; an idea is not established World knowledge merely because Buddy generated it.

**Make ambitious capabilities tangible.** As verified for the relevant context, demonstrate a graph edit or new node, inline media creation and placement in Build, a cited multi-hop answer, an actionable Plan, Play with choices, and Combat. Each is a real task on the existing surface, not a static promise or a fabricated success screen. Show accurate loading, empty, unavailable and recovery states while a capability is incomplete. User confirmation, provenance, World isolation and persistence are part of the experience, not optional polish.

**Learn by doing.** Demonstrate a small action in Sizzek, provide an optional written guide and short captioned video, then invite the creator to perform a corresponding task with their own content. Gradually withdraw help; let them choose manual, assisted or mixed work and return to references at any point. Record whether the graph is useful and enjoyable, not merely whether it loaded.

### Interaction and trust checks

- Make the primary action obvious at desktop and narrow widths, with readable contrast, visible focus and keyboard access. Keep secondary options available without competing for attention.
- Keep demo content and the creator's World visibly distinct. Explain what Buddy saves, what is a suggestion and what guests can see.
- The requested keyboard help mode explains visible controls without covering them or overlapping other explanations. If simultaneous labels cannot fit, provide an associated, keyboard-navigable fallback. Written guides and videos remain discoverable without the shortcut.
- Never force a tour, ask unnecessary questions before the user can begin, or equate guidance with a functioning product. Avoid friction by removing unnecessary steps, not by removing source review, authentication or meaningful user choice.
- Treat “zero friction” as the design ambition to test, not a measured result. Observe the commissioned creator completing the actual agreed work, including what they do outside Buddy, where they need help and whether the result is useful to the recipient.

### Reference patterns and limits

[Weavy's web onboarding](https://mobbin.com/flows/47bd11f5-9c11-4d8d-a1f8-a16ec6e09178?tab=screens) places a create action and tutorial library in its workspace. [Miro's web tutorial](https://mobbin.com/flows/8b9e6af8-0a9c-422f-9285-73e5c96183fb?tab=screens) places explanations beside canvas controls. [beehiiv's web tutorial](https://mobbin.com/flows/2e01960d-3001-4150-9de1-f4e1fa95a825?tab=screens) presents a task sequence toward publishing. These are observed interface patterns, not evidence of effectiveness for Buddy; validate the proposed first visit with its creator rather than copying a tour.

## The journey

| Stage | User intent and expected visible result | First lesson and gradual release |
| --- | --- | --- |
| Discover | Understand what Buddy does; explore the existing signed-out Sizzek example in normal surfaces; choose to sign in or continue exploring. | Show a graph connection and source, then invite exploration. Do not present demo edits as the user's own World. |
| Create a World | Select a clearly labeled Create World action, name it and arrive in Build with New page visible and the empty graph available. | Demonstrate one World, guide creation of the learner's World, then ask what they want to make. |
| Make a source | Open Build, create or import a document, enter a premise, save and reopen. Explain that saved source text and graph knowledge are related but distinct. | Show one short paragraph, guide creation of a page, then ask the learner to add a detail of their own. |
| Add to the graph | Start extraction from the source; compare proposed people, places and relationships with their evidence; reject or correct mistakes; confirm; see the accepted graph. | Model accepting one correct suggestion and rejecting a wrong one; guide the learner through their review; ask them to explain one accepted relationship. |
| Explore and extend | Find an object, read a useful description, follow a relationship and open its source. Add or revise an object and connection using the supported authoring path; reopen and see the result. | Model one connection; have the learner follow another; invite an independent addition. Never fill missing facts with invented summaries. |
| Work with Buddy | Ask for a small creative addition, review the proposed change, accept or reject it, save and reopen. Ask a question connecting facts from two sources, inspect citations and distinguish inference from fact. | Show the request and decision, support the learner's own edit, then ask them to check a multi-source answer independently. |
| Prepare and run | Create a Plan with recognizable Beats and Scenes, launch it into Play, prepare and run a Combat encounter, then reopen and continue. | Demonstrate one scene, guide a playable scene and encounter, then let the learner run and revise their own. |

Teach the desktop path through a runnable scene first. Lead with a short written reference and captioned video that follow the same original passage from Build through Plan to Play. Expand the library as graph, Buddy, Combat and media workflows are verified. Do not teach a workaround as the intended final experience without naming it and its limits.

## A consistent example

Use a small original example across the materials: a rising tide threatens the Lantern Archive; Mira the archivist knows a brass ward seals the lighthouse door; Tovin the ferryman carries a silver clapper that quiets the ward. This supports identifiable people, places and a relationship that can be checked against its source. Provide it as optional text, never silently populate a user's World. A deliberately incorrect proposed relationship is useful for teaching review, but label it as an example and do not add it to the World.

## Written guides and short videos

Create a searchable, persistent Help entry and link the relevant guide from the surface or empty state where a user needs it. Guides and videos are optional and revisitable; the basic workflow must remain discoverable without them.

| Guide | Written reference | Video demonstration |
| --- | --- | --- |
| Create your first World | Prerequisites, create/name/open steps, what an empty graph means, and recovery for a failed creation. | One successful run from Create World to the first page in Build. |
| Write and save a source | Create or import, name, write, save and reopen; explain the difference between the page and graph. | Blank page to reopened source. |
| Turn a source into a graph | Start extraction, inspect source evidence and relationship endpoints, reject/correct errors, confirm and find the results. | Saved page through review and graph; include an incorrect suggestion being rejected. |
| Explore and grow your graph | Find and open objects, follow links and source evidence, add or revise supported content and reopen it. | Follow a relationship and make a verified change. Record direct editing only after it exists. |
| Create and ask with Buddy | Example creative prompt, proposal review, save/reopen, multi-source question, citation and uncertainty checks. | Review and save a suggestion; a separate short demonstration shows the cited answer. |
| Turn your page into a playable scene (first release) | Reopen the Build page, bring its passage into a Plan, prepare and save the opening, start Play and reopen the session. | Follow the same passage from the Build page to the opening decision in Play in the same World. |

Every guide states the starting point, numbered actions, expected result and an actionable recovery path. Each video covers one task using the actual shipped interface, has captions and an equivalent written procedure, and shows the beginning and successful end. Keep clips concise; do not promise a fixed duration or record a changing flow as final. Give each guide/video a named owner, a verified product version or date, and a review trigger for changes to controls, behavior or safety boundaries. Never imply that a mock or prepared answer is a live provider result.

## Contextual control help

A discoverable keyboard shortcut toggles explanations for visible buttons and other relevant controls; provide a visible entry point and a clear way to dismiss it. Describe what an action does in plain language, including meaningful disabled-state reasons where available. Position labels adjacent to their targets without obscuring targets or overlapping one another. Reposition for viewport changes, scroll and dynamic content. Where a dense layout cannot fit every label simultaneously, provide a clearly associated, keyboard-navigable, non-overlapping alternative rather than silently dropping explanations.

Do not intercept shortcuts while a user is typing, override browser or assistive-technology commands, trap focus, or make essential information available only on hover or by color. Escape closes help and focus remains predictable. Descriptions must be available to assistive technology and tested at representative widths and zoom levels. The shortcut, control inventory and exact layout are design decisions to validate; this design does not assert they are implemented.

The existing unfinished tour is to be removed from active use. The interactive tutorial below is an optional lesson that users can start when they want to learn a task.

## Interactive tutorial with a demo cursor

This is optional polish after the core desktop experience and onboarding are ready. Revisit it once a new creator can complete the ordinary journey with the written guide and short video available for reference.

**Watch Buddy do it** starts a short lesson in the existing workspace. A clearly labeled demo cursor moves to the actual control, and Buddy pans or scrolls its own view to keep the action visible. The cursor shows where the action happens. Buddy uses the same application action a person would use, and the lesson waits for the resulting UI state before going on. The learner’s pointer stays free.

For the first lesson, start in the signed-out Sizzek Graph. Buddy opens **Find**, selects Sizzek and shows **owns → Sizzek’s Carnival** in the details panel. Then the cursor disappears and Buddy asks the learner to open the Carnival and find **Eldham** through its **near** relationship. The lesson completes when the learner opens Eldham from that connection. Verify the available relationship direction and navigation in the guest graph before scripting the task. Offer a replay or a small hint if the learner gets stuck.

Keep **Pause**, **Replay** and **Exit** reachable throughout playback. Escape exits the lesson and returns focus to a sensible control. Show a static callout and an equivalent keyboard path when reduced motion is enabled. If the expected target or result is unavailable, stop at that step and offer the corresponding written help. Navigation and selection can run in the guest example. Future lessons that demonstrate edits use a resettable practice copy, and the creator chooses when to make changes in their own World.

In Mobbin, Fey shows a search tooltip beside the control and a keyboard cue during onboarding. Arcade’s editor shows a hotspot and a callout anchored to a search field. ClassDojo pairs a pointer illustration with a keyboard instruction. These are references for pointing out one action at a time. The captures do not establish live view control or automatic actions. [Fey](https://mobbin.com/screens/ace18208-9dad-458e-bb1d-fda35761d37a) · [Arcade](https://mobbin.com/screens/155798ab-23e8-4662-9854-32fe21adc33d) · [ClassDojo](https://mobbin.com/screens/51fd6c87-6cb6-49ed-97eb-8f43abeac886)

## Product and UI requirements

- **World entry:** Create World must be obvious; a newly created World needs a usable graph, an inviting empty state and a next action. Errors explain what happened and how to recover.
- **Source and review:** Keep source text visible or easy to inspect while reviewing. Describe suggestions as proposals, show readable endpoints and supporting excerpts, and make selection and confirmation clear. Do not hide uncertainty, partial graph coverage or security boundaries to make a screen cleaner.
- **Graph:** Make names and connections legible at the initial fit. Lead node details with useful story information and navigable relationships; place identity and diagnostic details behind secondary disclosure. Avoid technical revision and contract language as the first experience.
- **Buddy:** Explain whether a response is an answer or a proposed edit, show sources and uncertainty, and let the user review before applying a change. Show save and recovery status truthfully.
- **Plan and Play:** Make scene structure understandable before launch; use consistent primary actions and actionable errors. Combat controls and empty states need legible text, consistent fields and clear context for where an encounter is stored.
- **Shared shell:** Keep navigation and World selection usable for long names and narrow screens; avoid clipped essential actions and competing scroll areas. Use consistent loading, empty and error states while preserving useful diagnostics on demand.
- **Media:** Teach inline creation and placement only once a real signed-in save/reopen path works. Generated media remaining in a library is not proof of successful insertion.

## Test the learning, not only the interface

Observe a new user with a fresh account or an isolated World, using their own small original adventure. Ask them to create the World, write and reopen a source, review an incorrect suggestion, find and explain a graph relationship, make an addition, use Buddy with two sources, and prepare and run a scene. Let them choose whether to consult written help or video; record each prompt or intervention and gradually withdraw assistance. Capture where they hesitate, mistaken assumptions, whether they find the help again, recovery after an error, and whether results persist in the intended World. Include keyboard and assistive-technology participants and relevant isolation checks; report the limits of each session.

The November 2026 audit found that several desired steps were incomplete or hard to discover. Recheck current behavior before writing final instructions or recording, and use the roadmap's dated baseline rather than describing those observations as current production facts.


### Plan and Play at the table

Put card navigation and the Play triangle in the Plan toolbar. Give each
action one control. The Play triangle opens a session directly from the
saved Plan. Keep edits available in context and surface problems where the
author can fix them.

Use Plan context for references that matter across the session. Use Scene
context for the location, people, and other references specific to that
scene. Show both in Play and keep the scopes visible when changing scenes.

#### One workspace for prep and live play

The December 6 Session 31 dogfood exposed gaps where Build documents and
Graph nodes should support a live scene. The GM could not reliably open
those references during play or use Buddy for questions beyond the current
scene. In Plan, the conversation experience felt limited to finding
sources. Editing a live card interrupted the work. The GM switched to
PRIMUS for the Tower Salvage Exchange design conversation.

Use one adventure workspace with **Prep** and **Run** modes. Both use the
same scene cards, outline, context rail, and conversation. Run adds the
active scene, party position, choices, session forks, and encounters.
Let the GM edit the current card directly, insert a fork, and reconnect
it to a prepared card. Make the edit destination clear during play.
Keep live party state and choices with the run so a fresh session starts
from the intended prep.

From either mode, one click on a node or saved document reference opens
its viewer beside the card. A document reference shows the actual saved
Build document. A node shows its useful details and linked evidence.
The GM can also look up material beyond the attached references. Closing
the viewer preserves the card, scroll position, and active scene.

Use the same Buddy composer in Prep and Run. The current card and session
give Buddy a starting point. The question determines whether it needs a
saved World document, Graph evidence, or neither. Cite established World
facts, label invented material, and keep general questions and follow-up
corrections available in the same conversation. Keep discussion, media
generation, and document edits explicit actions.
