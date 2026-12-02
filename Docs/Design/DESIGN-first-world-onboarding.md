# Design: Learn Buddy by creating a first World

**Status:** proposed product and learning design, 2 December 2026. Companion: [first World onboarding roadmap](../Roadmaps/ROADMAP-first-world-onboarding.md). The design describes the intended experience; it does not claim that current production supports every action. Implementation must respect the [source-to-World authoring contract](DESIGN-source-to-world-authoring-interaction-contract.md) and the existing [interaction language](ui-language/DESIGN-interaction-layer-language.md).

The [one-shot creator problem brief](DESIGN-one-shot-creator-problems.md) defines the immediate commissioned creator, the intended deliverable, and the assumptions to validate with them.

## Design intent

A new user should learn Buddy by making a small piece of their own adventure. The UI makes the next useful action visible, tutorials explain goals in context, and short videos demonstrate real workflows. Teaching follows **demonstrate → do together → try independently**: show one example, invite a small action with support, then let the learner apply the same idea to their own material. Users may skip any lesson, return later, or begin with existing notes.

Use the product's established visual language: dark framing, warm paper, readable serif headings and restrained gold accents. Help should feel like part of the workspaces. Do not add another boutique landing page or replace ordinary Buddy surfaces with a special onboarding application.

## The journey

| Stage | User intent and expected visible result | First lesson and gradual release |
| --- | --- | --- |
| Discover | Understand what Buddy does; explore the existing signed-out Sizzek example in normal surfaces; choose to sign in or continue exploring. | Show a graph connection and source, then invite exploration. Do not present demo edits as the user's own World. |
| Create a World | Select a clearly labeled Create World action, name it and arrive at an immediately usable empty graph with an obvious first action. | Demonstrate one World, guide creation of the learner's World, then ask what they want to make. |
| Make a source | Open Build, create or import a document, enter a premise, save and reopen. Explain that saved source text and graph knowledge are related but distinct. | Show one short paragraph, guide creation of a page, then ask the learner to add a detail of their own. |
| Add to the graph | Start extraction from the source; compare proposed people, places and relationships with their evidence; reject or correct mistakes; confirm; see the accepted graph. | Model accepting one correct suggestion and rejecting a wrong one; guide the learner through their review; ask them to explain one accepted relationship. |
| Explore and extend | Find an object, read a useful description, follow a relationship and open its source. Add or revise an object and connection using the supported authoring path; reopen and see the result. | Model one connection; have the learner follow another; invite an independent addition. Never fill missing facts with invented summaries. |
| Work with Buddy | Ask for a small creative addition, review the proposed change, accept or reject it, save and reopen. Ask a question connecting facts from two sources, inspect citations and distinguish inference from fact. | Show the request and decision, support the learner's own edit, then ask them to check a multi-source answer independently. |
| Prepare and run | Create a Plan with recognizable Beats and Scenes, launch it into Play, prepare and run a Combat encounter, then reopen and continue. | Demonstrate one scene, guide a playable scene and encounter, then let the learner run and revise their own. |

The first teaching release focuses on the first World through graph and Buddy. Plan, Play, Combat and inline media extend the same journey when their particular paths have been verified. Do not teach a workaround as the intended final experience without naming it and its limits.

## A consistent example

Use a small original example across the materials: a rising tide threatens the Lantern Archive; Mira the archivist knows a brass ward seals the lighthouse door; Tovin the ferryman carries a silver clapper that quiets the ward. This supports identifiable people, places and a relationship that can be checked against its source. Provide it as optional text, never silently populate a user's World. A deliberately incorrect proposed relationship is useful for teaching review, but label it as an example and do not add it to the World.

## Written guides and short videos

Create a searchable, persistent Help entry and link the relevant guide from the surface or empty state where a user needs it. Guides and videos are optional and revisitable; the basic workflow must remain discoverable without them.

| Guide | Written reference | Video demonstration |
| --- | --- | --- |
| Create your first World | Prerequisites, create/name/open steps, what an empty graph means, and recovery for a failed creation. | One successful run from the create action to the empty graph. |
| Write and save a source | Create or import, name, write, save and reopen; explain the difference between the page and graph. | Blank page to reopened source. |
| Turn a source into a graph | Start extraction, inspect source evidence and relationship endpoints, reject/correct errors, confirm and find the results. | Saved page through review and graph; include an incorrect suggestion being rejected. |
| Explore and grow your graph | Find and open objects, follow links and source evidence, add or revise supported content and reopen it. | Follow a relationship and make a verified change. Record direct editing only after it exists. |
| Create and ask with Buddy | Example creative prompt, proposal review, save/reopen, multi-source question, citation and uncertainty checks. | Review and save a suggestion; a separate short demonstration shows the cited answer. |
| Prepare and run a scene | Make playable structure, start Play, prepare an encounter and reopen it. | One scene through a prepared encounter after the flow is verified. |

Every guide states the starting point, numbered actions, expected result and an actionable recovery path. Each video covers one task using the actual shipped interface, has captions and an equivalent written procedure, and shows the beginning and successful end. Keep clips concise; do not promise a fixed duration or record a changing flow as final. Give each guide/video a named owner, a verified product version or date, and a review trigger for changes to controls, behavior or safety boundaries. Never imply that a mock or prepared answer is a live provider result.

## Contextual control help

A discoverable keyboard shortcut toggles explanations for visible buttons and other relevant controls; provide a visible entry point and a clear way to dismiss it. Describe what an action does in plain language, including meaningful disabled-state reasons where available. Position labels adjacent to their targets without obscuring targets or overlapping one another. Reposition for viewport changes, scroll and dynamic content. Where a dense layout cannot fit every label simultaneously, provide a clearly associated, keyboard-navigable, non-overlapping alternative rather than silently dropping explanations.

Do not intercept shortcuts while a user is typing, override browser or assistive-technology commands, trap focus, or make essential information available only on hover or by color. Escape closes help and focus remains predictable. Descriptions must be available to assistive technology and tested at representative widths and zoom levels. The shortcut, control inventory and exact layout are design decisions to validate; this design does not assert they are implemented.

The existing unfinished tour is to be removed from active use and reconsidered separately. Written guides, videos and the contextual help layer do not depend on automatically starting a replacement tour.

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
