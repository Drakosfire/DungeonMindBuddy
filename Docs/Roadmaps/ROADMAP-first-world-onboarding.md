# Roadmap: From a first World to a playable adventure

**Status:** proposed, 2 December 2026. This is one product-readiness workstream: the user journey, product and UI fixes, written tutorials, short videos, contextual help, and new-user validation belong together. The [companion design](../Design/DESIGN-first-world-onboarding.md) describes the experience and teaching sequence. This roadmap is not an implementation lease, release authorization, or claim that any item has shipped.

The [one-shot creator problem brief](../Design/DESIGN-one-shot-creator-problems.md) grounds this work in the commissioned creator’s needs and proposed handoff.

## Outcome

A new user can arrive at Buddy, create their own World, start with an immediately usable empty graph, write or import a source, review what Buddy extracts, explore and extend the resulting graph, ask Buddy for grounded and creative help, and prepare and run a small one-shot. They can learn progressively through concise written references, short captioned workflow videos, and in-context control explanations, then return to those materials when needed.

The signed-out Sizzek experience should use Buddy's normal surfaces to show an existing example and invite exploration. The first-World journey teaches creation in the user's own World. Do not invent additional landing pages or confuse the public demo with the learner's authored World.

## First-open direction

The [first-open design](../Design/DESIGN-first-world-onboarding.md#first-open-an-invitation-to-make-an-adventure) invites the commissioned creator to make a one-shot, explore the existing Sizzek example or create their own World, and progress from a source to reviewed graph knowledge and a playable scene. Present this through the existing Home and product surfaces, with optional written guides, captioned videos and contextual help. Do not claim the desired flow is live until its relevant signed-out and signed-in actions have been verified.

The target navigation order is Home, **Build, Plan, Play**, Graph, Ingest and Combat Tracker, with the three main working surfaces prominent. The [design quality target](../Design/DESIGN-first-world-onboarding.md#aspirational-surface-order-and-visual-quality) and [dated Sizzek surface assessment](../Reports/REPORT-sizzek-surface-experience-2026-12-02.md) connect the mockups to concrete product and presentation gaps.

## Baseline and evidence

A signed-in production walkthrough on **28 November 2026** used a newly created, isolated World and a small original lighthouse adventure. A separate visual walkthrough covered Home, Graph, Plan, Play, Ingest, Build and Combat at approximately 1280 × 720. The observed production revision was `bef1f4b59c1caa85d973b4ceaaa3eb639a4d80b8` earlier in the audit; the final revision was not rechecked. These are historical observations, not assertions about the current deployment. Reproduce and update them against the candidate being changed.

- World creation was hidden in the selector. The account's three-World owner limit initially blocked creation with an opaque error. The production setting was raised to a large finite integer at the owner's direction; a separate global limit and rate limits remained at that time. A new World then created successfully, but Graph initially reported no usable binding.
- Saving a source, extracting and reviewing selected knowledge produced five graph objects and a relationship. The run also proposed incorrect classifications and a wrong relationship endpoint, with all 13 suggestions initially selected. A manually authored event and relationship were possible through a deep Build review flow; Graph needed a reload to show them. The signed-in graph described direct creation, connection, rename and deletion as unavailable.
- A saved document and a Buddy-proposed creative paragraph survived reopen. One Buddy answer combined two saved documents, provided two inspectable citations, and qualified an inference. This demonstrates a single example, not general accuracy, graph retrieval, or independently verified provider identity. Signed-in image generation succeeded, but two inline placement attempts failed.
- An original Plan launched after headings were explicitly converted into Beats and Scenes. A signed-in scene encounter in Play retained HP and turn changes after reload. Guest scene-encounter panels returned 401, although standalone guest Combat worked. These are distinct paths.
- Home, Plan, Play and Build established a coherent dark frame, warm paper, serif headings and restrained gold accents. The visual audit found technical extraction and graph language, small/truncated graph labels, crowded desktop navigation, and apparently low-contrast Combat empty-state actions. Contrast and assistive-technology impact were not measured.
- The unfinished tour needs removal from the active UI and separate reconsideration. The owner also requested keyboard-triggered explanations for visible controls that do not cover controls or overlap.

Fresh-account enrollment, cross-account authorization, comprehensive accessibility and responsive behavior were not established by that audit. Do not describe these checks as passed. See the [source-to-World contract](../Design/DESIGN-source-to-world-authoring-interaction-contract.md) and [interaction language](../Design/ui-language/DESIGN-interaction-layer-language.md) for the owning product boundaries and visual direction.

## Delivery slices and dependencies

The sequence expresses dependencies, not permission to change leased files or bypass review. Re-anchor on current product behavior and open work before each slice. Keep independently useful capabilities in reviewable PRs, with their relevant tests and documentation.

1. **Map and recheck the real journey.** Follow signed-out entry and sign-in, then create a fresh or isolated World and attempt the original-adventure journey. Record current screenshots, exact routes, failure states and changes since the November baseline. Identify owners and existing work for the remaining gaps. This is the foundation for accurate design and teaching content; do not require every later feature to work before starting it.
2. **Create a World with a usable graph.** Expose a clear Create World action and take the user to a useful empty World and graph with an obvious next step. Keep World isolation and authorization with the implementation. Verify creation, opening, persistence and relevant failure cases. Graph authoring and data-contract dependencies may require separate slices.
3. **Make sources and graph review trustworthy.** Make writing/importing and saving a source discoverable; provide a comprehensible extraction and review path with source support, readable relationships, safe selection and error correction. Address observed misclassification and endpoint errors at their owning boundary. Verify save/reopen, correct and incorrect proposals, confirmation and isolation. Preserve honest partial-data states.
4. **Make Graph useful to explore and extend.** Improve legible layout, story-first node details, relationship navigation and source access; support the authorized path for adding and revising nodes and relationships, with visible refresh after a committed change. Verify empty, sparse and populated Worlds, long labels, persistence and relevant authorization failures. Coordinate with the graph operation contract rather than presenting unavailable edits as shipped.
5. **Make Buddy assistance understandable.** Support a reviewable creative edit and a grounded answer combining multiple sources, with clear citations, uncertainty, user approval and durable save. Verify ordinary user actions, failure/recovery and World isolation; do not claim general reasoning reliability from one example. Restore or fix inline media insertion and verify save/reopen before teaching it as a successful workflow.
6. **Prepare and run.** Make playable Beats and Scenes discoverable; provide actionable launch errors; connect Plan, Play and Combat, with a prepared encounter and persistence. Verify the signed-in journey and separately address intended guest behavior, including any still-reproducible guest authorization failure.
7. **Unify help and presentation.** Remove the unfinished tour entry points now and reconsider any future tour separately. Provide a discoverable keyboard help mode with meaningful descriptions and non-overlapping, non-obscuring placement or an accessible dense-layout fallback. Polish shared navigation, fields, status, loading and error patterns in the established visual language. Verify keyboard, focus, responsive layout, readable contrast and representative surfaces. These changes can be sliced independently where no behavioral dependency exists.
8. **Deliver and validate the teaching materials.** Once each workflow is stable enough to demonstrate, publish its searchable written guide and captioned short video together, reachable from the relevant surface and persistent Help. Use the same small example and gradual release described in the design. Test the written path without requiring video; run a new-user observation from an empty World and revise product and materials from observed difficulties.

## Acceptance

- A representative new user can complete the core path using ordinary UI, without a facilitator supplying undocumented steps; they can find a relevant written guide again and may use videos or contextual help at their discretion.
- They can review and reject an incorrect extracted fact, locate its source, follow a graph relationship, create or revise a supported graph item, and reopen their saved work in the correct World.
- A reviewed Buddy creative change persists; a multi-source question is checked against its citations and uncertainty. Successful examples are reported at their actual verified scope.
- A usable one-shot Plan opens in Play and a prepared encounter can be run and reopened. Guest and signed-in capabilities are reported separately.
- Tutorials and videos reflect the actual deployed controls, have a text equivalent and captions, and have named owners and an update trigger when the workflow changes.
- The unfinished tour is no longer presented; keyboard help is discoverable and usable without obscuring its targets, colliding, disrupting text entry or trapping focus.
- The readiness decision includes observed accessibility, security and isolation checks, any remaining gaps, and a tester brief. A focused check or a single successful path is not a comprehensive accessibility or security certification.

## Maintaining this roadmap

Record delivered slices and their evidence only after they land. Product owners update the design and teaching materials when behavior, labels or source/review boundaries change. Keep temporary audit notes out of this document's dependencies; retain reproducible evidence in durable project records when available. Scope changes and new claims require current evidence and an identified owning lane.
