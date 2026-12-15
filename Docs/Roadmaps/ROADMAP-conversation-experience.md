# Conversation experience roadmap

**Open · 2026-12-14.** [Pi Agent Core is selected](../Design/DECISION-agent-runtime-and-semantic-adjudication.md#3-pi-direction). Milestone 4 requires **all existing benchmarks plus [DO-IT](../../evals/plan-authoring-benchmark.md#do-it) to pass**. [Recovery](ROADMAP-conversation-recovery.md) closed through D12. Historical requests must leave new conversations and newer replies usable. [Play streaming](#play-milestone-acceptance) continues independently under [#3838](https://github.com/Drakosfire/DungeonMindBuddy/issues/3838).

The product goals define what counts as success. The experience and architecture guide maps the turn lifecycle and delivery owners. The existing hosted reply issue tracks the streaming work. Graph crawl design and implementation remain with their separate owner. Play delivery can proceed independently of crawl changes. [Product goals](../Design/GOALS-conversation-experience.md) · [Experience and architecture](../Design/DESIGN-conversation-experience.md) · [Hosted reply issue](https://github.com/Drakosfire/DungeonMindBuddy/issues/3838)

## Pi and cross-document editing

**DO-IT benchmark scenario.** I am working on *Maelthor’s return*, or running an Adventure. I ask about Mirathorn's founding. Buddy finds the original account and distinguishes it from recap evidence. I explain that airships are neither common nor rare in Lundeyll, and the founding crew were gnomish rebels using long-haul voyages to look for refuge. Buddy names the source and offers that specific revision. I say **“Do it.”** Buddy saves the revision once and links to the changed passage. I never have to open the target, quote a paragraph, choose before or after, switch modes or confirm again.

Also test the harder exchange where Buddy offered to update the story **without naming a page**. After “Do it,” recover the intended revision from the exchange, follow the earlier evidence and find the unique editable source. Asking the GM to locate an identifiable document fails. If the original evidence came from a recap or Graph assertion alone, trace its provenance before claiming an original exists.

Use a disposable World with a distinct editable founding account, a recap, and a distracting page about the Wizard Towers with references to anchors, gnomes and Mirathorn. Reproduce the [observed conversation failure](#failure-to-prevent) with synthetic material. Never replay the historical user write.

### Failure to prevent

The writer promised an update while assigned discussion. A later “Do it” became a current-page insertion. A placement question survived as a structured object but reached one writer history as empty assistant text. The custom answer repeated “Do it” as the entire original request. “Re anchor, what are we talking about?” then produced choices about changing tower lore.

The expected response explains the placement term in the context of the founding account, leaves the revision pending and makes **zero writes**. A later “Yes, update the original account” resolves the same offer. If the user instead asks about the towers, answer that question without treating it as approval to edit either document.

### Execution contract

```mermaid
flowchart TD
    A[Message and optional reply reference] --> B[Buddy admits the turn and binds conversation context]
    B --> C[Pi loop with Jev decisions and Buddy tools]
    C --> D{What is the user asking now?}
    D -->|Question or correction| E[Explain or amend the objective]
    D -->|Authorized edit| F[Resolve the source and exact passage]
    F -->|Missing evidence| R[Read or compare within the authorized scope]
    R -->|New evidence| F
    R -->|Material choice remains| G[Ask one focused question]
    R -->|No progress possible| S[Preserve the objective and explain the blocker]
    F -->|Unique editable target| H[Prepare a bounded revision]
    H -->|Confirmed no wording| R
    H -->|Validated replacement| I[Document owner checks access and revision, then commits once]
    I -->|Changed revision before write| R
    I -->|Unknown effect| U[Reconcile the original operation]
    U -->|Verified commit| J
    U -->|Still uncertain| S
    S --> L
    I -->|Committed| J[Saved receipt and link in chat]
    I -->|Committed| K[Normal corpus ingestion]
    E --> L[Persist turn and pending objective]
    G --> L
    J --> L
```

- **Continuity.** Project an active objective from validated turn records. Store the purpose, author decisions, specific offer, unresolved choices, supporting turns and any verified destination with the completion. Freeze that context at admission. Preserve it across reload, sign-in and surface changes in the same authorized conversation. Distinguish continue, explain, amend, redirect, cancel and new work. Superseded offers cannot silently reactivate. A completed operation resolves to its receipt.
- **Authority.** A direct edit instruction or explicit acceptance of one outstanding revision can authorize that change. A model promise, quoted text, generated preview, question or old receipt cannot. Honor preview-only requests. A correction that materially changes an offer invalidates the old acceptance. Retain separate policies for actions requiring review. Never make the user decide details Buddy can establish itself.
- **Destination before placement.** Resolve an explicit override first, then an established target, then trace the relevant citation or Graph support to its source. Use existing authorized retrieval for missing context. A matching name, current tab, cursor, high score or single search hit alone cannot establish the destination. Distinguish an editable original from its mentions, copies, read-only imports and played history. Only resolve the passage after the document is known. Never silently create a page or substitute the open editor.
- **Scope.** First delivery edits an existing saved Buddy Markdown page, including an editable imported page. World chat, blank and saved Build, Adventure Prep and authorized GM Run can originate it. Current surface limits and target write access both apply. Respect player visibility and immutable editions. Unsupported targets get a precise explanation and an authorized next action. New document types, batch edits and direct Graph mutation are separate work.
- **Concurrency.** Preserve both object and working-copy revisions. Stale, conflicting, ambiguous, lossy or unauthorized changes stop before commit. Keep local unsaved drafts intact, including a target open in another tab. Detect stale saves and offer reconciliation. Resolve an uncertain commit by its original operation before attempting further work. A saved page and completed Graph ingestion are distinct states.

### Objective recovery before P12

[Build placement](../Reports/REPORT-pi-conversation.md#ordinary-build-messages-without-prose-placement) is optional on ordinary Send. Test the first message after creating a page as well as a reloaded page.

Buddy owns an accepted objective until the user changes direction, the intended result is verified or a specific blocker remains. Passing a transport check or producing prose does not satisfy an edit. Keep the same conversation and operation. Use the existing Pi loop and host ledger. No second planner, retry queue or session store.

| Observation | Next action | Boundary |
| --- | --- | --- |
| Insufficient citation, repeated name or unresolved placement | Reopen support, inspect the source and compare relevant passages | Ask only when the remaining choice changes the result. Two passages on one page cannot be disambiguated by its title. |
| Writer returned no replacement | Distinguish an already satisfied correction from missing context or a genuine conflict. Replan once with a changed input if the correction still applies. | A null response alone proves none of these. Verify no effect before continuing. Never repeat an identical request. |
| Stale basis before commit | Read the latest authorized revision and rebind the same correction if its meaning and scope are unchanged | Preserve dirty work, intervening edits and protected history. Stop on a material conflict. |
| Lost reply, unknown provider outcome or possible commit | Inspect the original durable operation and receipt | Never redispatch an uncertain effect. Return a verified saved link or explain what is still unknown. |
| Cancellation, superseding work, revoked access, immutable target or exhausted budget | End this attempt with the narrow reason and retain only permitted context | No authority expansion, hidden source disclosure, background retry or block on a newer request. |

Deliver serially through the existing milestones. Each change removes the terminal branch it supersedes and runs the [DO-IT recovery checks](../../evals/plan-authoring-benchmark.md#objective-recovery) alongside matched mounted samples.

1. Pin [the observed failures](../Reports/REPORT-pi-conversation.md#objective-recovery-audit), one successful control and one uncertain outcome before changing execution.
2. Enable the shared writer handoff only with durable replay proof. [Pi handoff #7172](https://github.com/Drakosfire/DungeonMindBuddy/pull/7172) merged. The controlled Build benchmark now passes the five writer outcomes locally. Live proof and semantic conflict handling remain open. Record a confirmed non-effect separately from the single producing response. Stop turning an empty replacement into a completed objective. Prove no additional calls for the ordinary success case.
3. Return recoverable source and placement failures to the existing read and comparison tools. Carry forward accepted constraints, require new information for each step and bound work by the admitted budget. Remove mandatory title questions when only passage identity is unresolved.
4. Prove the complete flows at each origin, including worker loss at the new boundary. Require one revision, receipt, ingestion job and usable link. Keep P12 open for every original gate.

### Reviewable delivery

Land serially on main in the order below. Each PR depends on the previous merged slice. Remove the superseded implementation on each migrated route. Keep tests, action catalog changes and the evidence for each slice with that PR. These are implementation and release gates. No framework comparison phase.

| PR | Outcome and code to change | Required proof |
| --- | --- | --- |
| P1 | Make the [runtime port](../../apps/live_control_server/services/agent_runtime.py) carry governed execution events, budget checks and host callbacks. Move direct harness branching for the first route out of [turn admission](../../apps/live_control_server/services/agent_turn_service.py). Freeze the complete benchmark inventory and capture the pre-Pi results under the gate below. | Existing World question, cancellation and interrupted writer keep one authorized execution and unchanged evidence. Inventory remaining runtime callers and ownership. |
| P2 | Ship a pinned Pi Agent Core worker for read-only World conversation behind that port. Pi runs the loop. Buddy supplies validated context, existing retrieval, Jev and the writer through GenerationEngine. Replace the World loop. | Trace a signed-in World answer to Pi. Verify request capture, citations, first visible prose, cancellation and worker loss. No provider fallback or second session store. |
| P3 | Give decisions and writer one typed history projection. Extend [retained conversation](../../src/application_state/agent_conversation/retained_conversation.py) with the objective and grounded offer. Remove text-only reconstruction for structured messages. | A question with empty prose survives reload. Both consumers see the same proposal, decisions and question. No cross-thread leakage or assumed completion. |
| P4 | Bind options and custom replies to the saved question under the existing [choice checks](../../src/application_state/agent_conversation/build_clarification_choice.py). Accept ordinary typed follow-ups too. Delete generated continuation prose, literal English parsing and word-count gating as routes migrate. | Explain “anchor” correctly. Test longer corrections, cancellation, a stale option, two competing offers and a topic change. No unnecessary source call or partial-retrieval warning on dialogue-only turns. |
| P5 | Move saved and draft Build to Pi. Add a read-only destination resolver using [page discovery](../../apps/live_control_server/services/build_pending_app_pages.py), source lineage and existing passage reads. Separate finding the target from editor placement. | From the distractor and a blank page, identify the founding document and exact passage. Disambiguate two editable originals. Reject inaccessible or unsupported targets. Record source revision and passage identity privately. |
| P6 | Implement a server-side revision of the identified passage through the [Markdown write owner](../../apps/live_control_server/services/tiptap_markdown_write.py). Bind authorization, intended replacement, before-state and operation identity. Persist a durable receipt atomically with the edit and normal ingestion scheduling. | One changed passage, one new revision, one logical ingestion job. Preserve titles, tags, links, media, layout and protected blocks. Race another writer, revoke access, retry after later changes and kill the worker after commit before acknowledgement. No duplicate effect. |
| P7 | Connect Build chat to the write tool. Replace the instruction to open another page for supported edits. Return the verified title, change summary and passage link. Keep preview and local draft editing available. | Signed-in “Do it” saves without another click. Open the link after reload and inspect the actual diff. The unrelated page and unsent draft remain untouched. A repeated acceptance returns the existing result. |
| P8 | Move Adventure Prep to the same Pi path. Use the same resolver and write tool without creating a Plan or redirecting to its editor. | Start in Build, continue in Prep and reverse the direction. Check a fresh tab, dirty Plan, citations, one target revision and no change to the Plan. |
| P9 | Move Run to Pi with the original edition, audience and GM permissions. Keep the viewed scene independent of the authoring target. | Edit the founding page from a signed-in GM Run. Verify unchanged scene, session history and playable edition. Refuse unauthorized writes without disclosing hidden sources. |
| P10 | Move remaining Hermes Graph query callers to Pi or delete unreachable routes. | Verify authorized query, source opening and World isolation. Confirm no live Graph path dispatches Hermes. |
| P11 | Move consulted Adventure edits to Pi or retire unreachable callers. Keep existing review and action receipt semantics. | Verify accepted, stale and interrupted consultations with one operation per intent. |
| P12 | Remove unused fallback dispatch, Hermes patch, package, installer, image steps and duplicate loops after the last consumer moves. Preserve readers needed for saved receipts. | Rebuild the production image, verify historical conversations, show no remaining Hermes runtime dependency and complete the release evidence below. |

### Benchmark gate

**Pass every existing Buddy benchmark AND every [DO-IT case](../../evals/plan-authoring-benchmark.md#do-it).** This applies to the cumulative Pi release. A successful demo or an improved aggregate cannot compensate for a failing benchmark. Keep the general conversation and action paths free of phrase, fixture and lore-specific exceptions.

- **P1:** Pin a complete inventory at the pre-Pi revision. Start with the [evaluation index](../../evals/README.md), [action catalog](../../evals/plan-authoring-benchmark.md#action-catalog), [Right Action matrix](../../evals/right-action-coverage.md) and each owning benchmark, including suites outside the index. Record suite and case IDs, routes, fixture and rubric versions, required thresholds and run instructions. Preserve the original denominators. Track DO-IT separately.
- **During migration:** Run focused gates for each changed route. Retain existing action selection, clarification, authoring, images, maps, Graph, ingestion, retrieval, citation, rules, Adventure, performance and recovery obligations. Port a displaced runner to the ordinary Pi path with the same assertions before retiring it. Keep failures visible and fix them at their owner.
- **Before final cutover and closure:** Run the full inventory on the integrated candidate under each suite's prescribed conditions. Publish per-suite and per-route baseline, candidate, threshold, counts, verdict and evidence links. Include benchmarks added since P1. A pre-existing failure, unavailable fixture, skipped case, provider error or unverified result keeps the gate open. Do not lower thresholds, omit cases or count a successful runner exit as proof.
- **Known gap:** [Shared retrieval](../Reports/REPORT-shared-retrieval-qualification.md) measured 71/72 on each of four routes. Require 15/15 questions and 72/72 evidence items on **each** route, including Q06 escape with Ephanna. Retain precision, exact reopening, scope and latency gates. Matching the prior miss fails. The [fresh saved Build replay](../Reports/REPORT-pi-conversation.md#q06-saved-build-replay) reproduced 7/8 on Q06. The [continuation replay](../Reports/REPORT-pi-conversation.md#q06-continuation) reached 8/8 on all four paths. Keep the full qualification open.

**Current status** — [P1a runtime port and matched sample](../Reports/REPORT-pi-conversation.md) covers four mounted cases. The [P1b register](../../evals/pre-pi-inventory.md) pins 85 groups and the retained four-route results. The pre-Pi [control ledger](../../evals/pre-pi-inventory.md#p1e-route-controls) records the remaining unverified historical pairs and unrun suites. They stay open for qualification.

### P1 delivery record

- [P1a](https://github.com/Drakosfire/DungeonMindBuddy/pull/7029) shipped in [928166bb99e](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49188081879). From an empty Build page in the disposable Graph Corpus World, the signed-in test received one Veiled Star answer. The full-document citation opened the supporting sentence. Reopening chat after reload showed one turn and the page remained empty. The server recorded one attempt, 9,249 ms, four model calls, 16,470 input and 3,079 output tokens. Pricing was unavailable. [Focused checks and known failures](../Reports/REPORT-pi-conversation.md).

- [P1c decision evidence](../Reports/REPORT-pre-pi-decisions.md) records the fresh standalone, surface and synthetic controller runs. The scoped Run menu missed both held-out cross-document edits. Preserve these as destination controls before executing writes. The full-context, mounted and signed-in workflow gates remain open.

- [P1d full-context replay](../../evals/right-action-short-followup.md#pre-pi-full-context-replay) preserved all 54 dialogues on the wire. Jev chose 45/54 correct routes and resolved two ambiguous inputs without asking. Preserve objective, offer and clarification identity through the Pi migration. This remains a decision-only baseline.

- [P1e route controls](../../evals/pre-pi-inventory.md#p1e-route-controls) pin the archived surface arms, historical grades, decision experiments and loss cases. The [signed-in baseline](../Reports/REPORT-pi-conversation.md#p1e-signed-in-world-baseline--2026-12-14-utc) retained six replies after reload.

### P2 delivery record

- [P2a](https://github.com/Drakosfire/DungeonMindBuddy/pull/7035) isolates the [Pi 1.10.0 worker](../../apps/pi-worker/README.md). Four process tests cover multi-round selection, writer handoff, warm reuse, cancellation, failures and malformed input.
- [P2b](https://github.com/Drakosfire/DungeonMindBuddy/pull/7036) shipped in [2817e0690da](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49194246634/attempts/2). [Verification](../Reports/REPORT-pi-conversation.md#p2-verification--2026-12-14-utc) traced all six unsaved Build and Prep questions to Pi. All replies survived reload. Post-commit worker loss on both origins preserved the saved answer. Build exposed six Graph citations for two distinct snippets. Keep the citation and mounted gaps open.

### P3 delivery record

- [P3a](https://github.com/Drakosfire/DungeonMindBuddy/pull/7038) shipped in [8a2f5b866b1](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49198024681/attempts/3). It carries validated questions, options and proposals through [shared dialogue](../../src/application_state/agent_conversation/dialogue_projection.py), including replies without prose. [Evidence](../Reports/REPORT-pi-conversation.md#p3a--structured-dialogue) tracks route checks and outstanding baseline failures.
- Signed-in Build identified the second option after reload and left the unrelated page unchanged. All ten P1a, P1e, P2b and P3a test conversation IDs and their turns are absent. See [verification and cleanup](../Reports/REPORT-pi-conversation.md#p3a-hosted-verification).
- [P3b](https://github.com/Drakosfire/DungeonMindBuddy/pull/7040) shipped in [8590e7fe577](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49201042065). Signed-in blank Build preserved the [specific World revision offer](../Reports/REPORT-pi-conversation.md#p3b--revision-offers) through reload and explained both changes without altering the source.
- [P3c](https://github.com/Drakosfire/DungeonMindBuddy/pull/7041) shipped in [6140f3fb8ba](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49202869254/attempts/3). It connects the offer to matching cited accounts in the governed history window. [Source support](../Reports/REPORT-pi-conversation.md#p3c--cited-accounts) stays distinct from the editable original.
- [P3d](https://github.com/Drakosfire/DungeonMindBuddy/pull/7043) shipped in [4595854a68c](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49205527342). It keeps competing [cited accounts](../Reports/REPORT-pi-conversation.md#p3d--history-windows) for a visible offer when earlier support leaves the six-slot Build or 50-slot World window.
- [P3e](https://github.com/Drakosfire/DungeonMindBuddy/pull/7044) shipped in [744383a168e](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49208114246). It binds the [World response](../Reports/REPORT-pi-conversation.md#p3e--world-revision-decisions) to a specific revision in the existing opening decision. Preserve the proposal through explanations. Declining, redirecting or starting new work closes it. Acceptance alone cannot perform a write.
- [P3f](https://github.com/Drakosfire/DungeonMindBuddy/pull/7045) shipped in [69c1e881877](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49211163038). It carries the [same offer and response](../Reports/REPORT-pi-conversation.md#p3f--saved-build-revision-decisions) through the saved Build opening and retained history. Keep an accepted change away from an unrelated editor. P4 handles choices and custom replies. P5–P7 verify the target and save.

- [#7046](https://github.com/Drakosfire/DungeonMindBuddy/pull/7046) restored anchored chat drafts on saved pages. Signed-in Build reopened the editable draft after reload with the saved page still at revision 2.
- [P3g](https://github.com/Drakosfire/DungeonMindBuddy/pull/7047) shipped in [5eede1eabd8](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49214585379). Saved Build cited the right sentence and preserved the offer after reload. The [stored explanation was misclassified as acceptance](../Reports/REPORT-pi-conversation.md#p3g-live-verification-and-p3h-reply-decisions).
- [P3h](https://github.com/Drakosfire/DungeonMindBuddy/pull/7048) shipped in [0bf0be8b58a](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49216336400/attempts/2). [Two signed-in exchanges](../Reports/REPORT-pi-conversation.md#p3h-live-continuity) preserved the correct offer across explanation and cancellation, including an offer made before deployment and a newer one alongside a historical offer. Test chat cleanup remains pending.

### P4 delivery record

- [P4a](https://github.com/Drakosfire/DungeonMindBuddy/pull/7049) shipped in [cbfca539471](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49218513020). [Signed-in readback](../Reports/REPORT-pi-conversation.md#p4a-live-draft-and-clarification) confirmed a clean, editable draft without a false retrieval warning. The saved page stayed at revision 2.
- [P4b1](https://github.com/Drakosfire/DungeonMindBuddy/pull/7050) shipped in [c1a0202e09e](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49220468348/attempts/2). [Both questions and unsent answers survived reload](../Reports/REPORT-pi-conversation.md#p4b1-question-display). The mounted clarification cases still need complete owner and qualitative evidence.
- [P4b2 options](https://github.com/Drakosfire/DungeonMindBuddy/pull/7051) shipped in [f18335e2622](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49222260512). The [signed-in option](../Reports/REPORT-pi-conversation.md#p4b2-option-admission) continued a pre-release request exactly once.
- [P4b2 written answers](https://github.com/Drakosfire/DungeonMindBuddy/pull/7052) shipped in [03bed95a0fb](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49224202485). [Both saved answers](../Reports/REPORT-pi-conversation.md#p4b2-written-answers) produced one shop scene. The unrelated composer note survived reload.
- [P4c1](https://github.com/Drakosfire/DungeonMindBuddy/pull/7053) shipped in [8d5efbce2a1](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49226869594). [Long recall and a new cited lookup](../Reports/REPORT-pi-conversation.md#p4c1-release-and-signed-in-contrast) survived reload. Correct the paraphrased question presented as a quote.
- [P4c2](https://github.com/Drakosfire/DungeonMindBuddy/pull/7054) shipped in [198f275dab7](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49229659936). [Plain East selected the right saved paragraph](../Reports/REPORT-pi-conversation.md#p4c2-signed-in-placement) despite the West caret. The identical local draft stopped at acknowledgment. Require a working edit on the draft in P5–P7.
- [P4c3](https://github.com/Drakosfire/DungeonMindBuddy/pull/7055) shipped in [ba3da74009d](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49233728432). [Signed-in Build](../Reports/REPORT-pi-conversation.md#p4c3-live-source-continuity) used the original request and “Quote it” once, cited the right saved page and left the open page unchanged.
- [P4c4](https://github.com/Drakosfire/DungeonMindBuddy/pull/7056) shipped in [4ac0e4c5e95](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49237814600). [Elderwyld readback](../Reports/REPORT-pi-conversation.md#p4c4-live-recap-readback) opened the cited Session 3 paragraph before and after reload. Both placement variants passed on 46 recaps with simulated providers.
- [P4d](https://github.com/Drakosfire/DungeonMindBuddy/pull/7057) shipped in [127bb170b24](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49240683062). [Signed-in recall](../Reports/REPORT-pi-conversation.md#p4d-dialogue-quotations) matched the second question after a topic change with zero searches. The subsequent factual turn cited the saved source. World history required one refresh. Keep the founding detour and competing offers in acceptance.

### P5 delivery record

- [P5a](https://github.com/Drakosfire/DungeonMindBuddy/pull/7058) shipped in [4a03b250793](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49243554527). [Saved text, a live draft and a separate cited page](../Reports/REPORT-pi-conversation.md#p5a-build-discussion) all survived signed-in chat reload. The disposable page was restored.
- [P5b](https://github.com/Drakosfire/DungeonMindBuddy/pull/7059) shipped in [a7a44d059ae](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49246823482). [Live verification](../Reports/REPORT-pi-conversation.md#p5b-signed-in-authoring) reopened the East-only suggestion and prepared illustration direction after reload. Build remained at clean revision 7. Existing opening and action authority stay with Buddy.
- [All five outstanding proposal and recovery controls](../Reports/REPORT-pi-conversation.md#p5b-proposal-fixture-repair) now pass on the authenticated Build route. Next, resolve editable destinations independently of editor placement. P5 remains open until the distractor, blank page, competing originals and access boundaries pass.
- [P5c1](https://github.com/Drakosfire/DungeonMindBuddy/pull/7061) shipped at f40d67c427e. [Signed-in verification](../Reports/REPORT-pi-conversation.md#p5c1-signed-in-handoff) traced an explanation after reload back to the separate cited page.
- [P5c2](https://github.com/Drakosfire/DungeonMindBuddy/pull/7062) shipped at bdcc93d4996. [Live acceptance](../Reports/REPORT-pi-conversation.md#p5c2-signed-in-acceptance) identified the exact cited paragraph after deployment without writing either page.
- [P5c3](https://github.com/Drakosfire/DungeonMindBuddy/pull/7063) shipped at 38d4e3517db. The native citation reached the correct page but included a separate Graph tag, blocking paragraph selection.
- [P5c4](https://github.com/Drakosfire/DungeonMindBuddy/pull/7064) shipped at e7c74c7d679. [Signed-in readback](../Reports/REPORT-pi-conversation.md#p5c4-signed-in-readback) isolated the original paragraph beside a Graph reference. Repeating an accepted offer still reached the legacy different-page restriction. Track repeat handling under P7.
- [P5c5](https://github.com/Drakosfire/DungeonMindBuddy/pull/7065) shipped at 0fac8fe3c44. [Live Graph evidence](../Reports/REPORT-pi-conversation.md#p5c5-signed-in-graph-readback) resolved two spans to one original paragraph and kept a second account with recap support unresolved.
- [P5d](https://github.com/Drakosfire/DungeonMindBuddy/pull/7066) shipped at f621c5e1c8f. [Signed-in “Do it”](../Reports/REPORT-pi-conversation.md#p5d-signed-in-source-choice) selected the original Bellweather passage and preserved the later session recap.
- [P5e](https://github.com/Drakosfire/DungeonMindBuddy/pull/7067) shipped at 470c99ce160. [Live evidence](../Reports/REPORT-pi-conversation.md#p5e-signed-in-passage-resolution) traced two full-document citations to one paragraph.
- [P5f](https://github.com/Drakosfire/DungeonMindBuddy/pull/7068) shipped at c082605a875. [Blank Build](../Reports/REPORT-pi-conversation.md#p5f-world-and-empty-build) accepted the offer but bound the only cited retelling. No pages changed.
- [P5g](https://github.com/Drakosfire/DungeonMindBuddy/pull/7069) shipped at 230f606de6a. [Live replay](../Reports/REPORT-pi-conversation.md#p5g-recap-only-evidence) rejected the same lone session recap.
- [P5h](https://github.com/Drakosfire/DungeonMindBuddy/pull/7070) shipped at 1fe0c7ce75c. [Signed-in readback](../Reports/REPORT-pi-conversation.md#p5h-signed-in-candidate-readback) found the uncited original and a tower mention from earlier searches.
- [P5i](https://github.com/Drakosfire/DungeonMindBuddy/pull/7071) shipped at e808e25c62c. [Signed-in acceptance](../Reports/REPORT-pi-conversation.md#p5i-signed-in-original-selection) chose the exact chronicle paragraph and preserved the author's correction without saving.
- [P5j](../Reports/REPORT-pi-conversation.md#p5j-signed-in-passage-readback) shipped in [d3a89712d36](https://github.com/Drakosfire/DungeonMindBuddy/pull/7072). The first answer found the original account and reopened the right paragraph after reload. The correction failed validation despite a verbatim source quote.
- [P5k](../Reports/REPORT-pi-conversation.md#p5k-signed-in-correction-and-acceptance) shipped in [da00b1d603b](https://github.com/Drakosfire/DungeonMindBuddy/pull/7073). The correction and acceptance retained the exact original paragraph across reload. The unsaved suggestion weakened membership to alignment. Require fidelity before P6–P7 saves. Explicit redirection, competing-target clarification and specific offer naming remain open.
- [P5l](../Reports/REPORT-pi-conversation.md#p5l-signed-in-passage-label) shipped in [3f537d2ec42](https://github.com/Drakosfire/DungeonMindBuddy/pull/7074). The original correction now opens only lines 3–4 and labels them accurately.
- [P5m](../Reports/REPORT-pi-conversation.md#p5m-find-a-saved-original-without-prior-search-hits) searches committed World pages only on acceptance without a resolved citation or retained hits. [Signed-in verification](../Reports/REPORT-pi-conversation.md#p5m-signed-in-discovery) passed on [19efe16ae97](https://github.com/Drakosfire/DungeonMindBuddy/pull/7075) from blank Build without changing either document.
- [P5n](../Reports/REPORT-pi-conversation.md#p5n-clarify-competing-originals) retains a correction when originals compete. [Live test](../Reports/REPORT-pi-conversation.md#p5n-signed-in-title-response) on [0cb5104b7fc](https://github.com/Drakosfire/DungeonMindBuddy/pull/7076) asked the right question but lost the title reply to new_topic.
- [P5o](../Reports/REPORT-pi-conversation.md#p5o-interpret-the-title-as-an-answer) shares a dedicated title question between World and Build. [Signed-in verification](../Reports/REPORT-pi-conversation.md#p5o-signed-in-comparison) on [68668a18d40](https://github.com/Drakosfire/DungeonMindBuddy/pull/7077) accepted the title but compared every original and asked again.
- [P5p](../Reports/REPORT-pi-conversation.md#p5p-scope-comparison-to-the-named-original) limits comparison to the verified page. [Live verification](../Reports/REPORT-pi-conversation.md#p5p-signed-in-named-selection) on [fd307a99c06](https://github.com/Drakosfire/DungeonMindBuddy/pull/7078) selected the correct original after reload. A bare title in the previous thread selected it too, but the writer reported the earlier question as missing and the reply failed validation.
- [P5q](../Reports/REPORT-pi-conversation.md#p5q-preserve-a-resolved-title-reply) preserves discussion after a verified title answer. [Live](../Reports/REPORT-pi-conversation.md#p5q-signed-in-bare-title), a bare title survived reload but failed to select the page.
- [P5r](../Reports/REPORT-pi-conversation.md#p5r-separate-page-choice-from-approval) gives a title its own answer type. [Signed-in verification](../Reports/REPORT-pi-conversation.md#p5r-signed-in-bare-title) still returned unclear after reload.
- [P5s](../Reports/REPORT-pi-conversation.md#p5s-exact-title-after-an-uncertain-vote) checks a whole-title answer against revalidated candidates. [Both signed-in conversations](../Reports/REPORT-pi-conversation.md#p5s-signed-in-title-selection) selected the exact passage after reload, including the fresh unclear vote.
- [P5t](../Reports/REPORT-pi-conversation.md#p5t-explicit-redirection) scopes a redirected request to one authorized named page. [Live verification](../Reports/REPORT-pi-conversation.md#p5t-signed-in-redirect) selected the revised ledger from the tower page without changing any of the three documents.

### P6 delivery record

- [P6a](https://github.com/Drakosfire/DungeonMindBuddy/pull/7083) [shipped](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49332735127/attempts/2). [Atomic passage checks](../Reports/REPORT-pi-conversation.md#p6a-atomic-passage-commit) cover rollback, races and loss after commit. The signed-in redirect survived deployment with its origin unchanged. Chat does not invoke the private save yet.

### P7 delivery record

- [P7a](https://github.com/Drakosfire/DungeonMindBuddy/pull/7084) [shipped](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49335961677). The [writer input](../Reports/REPORT-pi-conversation.md#p7a-writer-input) contains the exact accepted correction, offer and original paragraph.
- [P7b](../Reports/REPORT-pi-conversation.md#p7b-one-writer-and-one-commit) connects World and Build to the verified writer. The final completion binding owns the receipt. Commit the edit, ingestion job and completed turn together. Remove the standalone save command. [Shipped #7085](https://github.com/Drakosfire/DungeonMindBuddy/pull/7085). [Signed-in evidence](../Reports/REPORT-pi-conversation.md#p7b-signed-in-save-and-readback) confirms one saved edit from unrelated Build and eventual fresh-chat readback. The first fresh lookup missed the revision.
- [P7c lookup](https://github.com/Drakosfire/DungeonMindBuddy/pull/7088) resolves the accepting turn. The [shared chat link](../Reports/REPORT-pi-conversation.md#p7c-saved-passage-link) opens Build at verified saved lines. [Shipped #7089](https://github.com/Drakosfire/DungeonMindBuddy/pull/7089). [Signed-in link checks](../Reports/REPORT-pi-conversation.md#p7c-signed-in-link-checks) verified both passages after reload. Repeating approval suggested an unrelated insertion.
- [P7d](../Reports/REPORT-pi-conversation.md#p7d-repeated-approval) returns the original passage on repeated approval. [Live proof](../Reports/REPORT-pi-conversation.md#p7d-production-verification) shows one receipt after repeated approval, one ingestion job, the original link after reload and a new question answered normally. A separate read survived deployment mid-turn. Keep lost write acknowledgement, concurrent observers, the full DO-IT matrix and cleanup open. Cross-surface acceptance depends on P8 and P9.
- [Build baseline](../Reports/REPORT-pi-conversation.md#ordinary-build-controls) has 41 failures on main. Reconcile obsolete assertions against the owning behavior and fix actual regressions before final acceptance.

### P8 delivery record

- [P8a](../Reports/REPORT-pi-conversation.md#p8a-prep-loop) moves retrieval rounds, anchored answers and recovered writer handoffs on an open Plan to Pi. Keep the opening and placement checks with Buddy.
  Signed-in [#7094](https://github.com/Drakosfire/DungeonMindBuddy/pull/7094#issuecomment-7709579137) verified Plan and World answers, reload and the original citation. The mounted scene-card failure remains open.
- [P8b.1](../Reports/REPORT-pi-conversation.md#p8b1-saved-revision-recall) checks for a completed offer in the existing Prep decision and returns the original link on repeat.
  [Signed-in replay](https://github.com/Drakosfire/DungeonMindBuddy/pull/7095#issuecomment-7710174721) verified the original link after deployment and reload, one save and no second writer. Indirect lookup missed the silver bell account.
- [P8b.2](../Reports/REPORT-pi-conversation.md#p8b2-accept-an-offer-in-prep) carries pending offers into saved Prep and uses the shared paragraph writer. Verify an unrelated Plan, a fresh tab, stale targets, original citations and retry.
  [Signed-in acceptance and history repair](../Reports/REPORT-pi-conversation.md#p8b2-prep-history-repair) verified the save. [#7097](https://github.com/Drakosfire/DungeonMindBuddy/pull/7097#issuecomment-7710852986) restored the composer and verified repeat acceptance after reload with zero additional writes.
- [P8b.3](../Reports/REPORT-pi-conversation.md#p8b3-offer-a-revision-in-prep) enables grounded offers in saved Prep. Verify acceptance from unrelated Build and fresh readback. Keep the refusal for unrelated destinations without a verified target.

  [Production #7098](https://github.com/Drakosfire/DungeonMindBuddy/pull/7098#issuecomment-7711316488) verified an amended Prep offer saved once from unrelated Build and reopened by title from fresh chat. Discovery by description remains open.

### P9 delivery record

- [P9a](../Reports/REPORT-pi-conversation.md#p9a-run-discussion) moves Run discussion and recovery to the shared Pi loop. [Verified](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49375773839) an answer and reload in signed-in Run. GM source edits and edition isolation remain to prove.
- [P9a.2](../Reports/REPORT-pi-conversation.md#p9a2-run-work-bounds) removes a full turn copy from Run provider dispatch. Both P1 work bounds now pass locally.
  [Live continuation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49377878098) retained both answers and the unchanged Run after reload.
- [P9b.1](../Reports/REPORT-pi-conversation.md#p9b1-accept-a-correction-in-run) accepts a pending source correction from GM Run. Verify a single founding-page save, original passage link and unchanged session after reload. Starting a new offer from Run remains separate.
  [Live attempt](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49381061750) recognized acceptance but could not locate a paraphrased passage within a full-page citation. No save.
- [P9b.2](../Reports/REPORT-pi-conversation.md#p9b2-compare-a-paraphrased-source) reuses comparison inside a verified broad citation. Repeat the unnamed founding account test from unrelated Build into GM Run.
  [Live proof](https://github.com/Drakosfire/DungeonMindBuddy/pull/7103#issuecomment-7712994719) saved the intended paragraph once. Repeat returned its link and a fresh Run quoted revision 4. Ingestion completion remains open.
- [P9b.3](../Reports/REPORT-pi-conversation.md#p9b3-offer-a-correction-from-gm-run) starts and amends corrections in GM Run. Verify acceptance from unrelated Build and an unchanged Run.

  [Activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49388527642) succeeded. The runner timed out resolving the public hostname. Independent checks returned 200 ready and 401 signed out. Reverse signed-in verification awaits restored account access.

### P10 delivery record

- [P10a](../Reports/REPORT-pi-conversation.md#p10a-retire-the-live-query-transport) removes the unreachable Graph request from the session client and HTTP dispatcher. Preserve the authorization check and retired response.
  [Production 4432c909b2d](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49391268082/attempts/2) passed activation and both public checks after a connection timeout before staging.
- [P10b](../Reports/REPORT-pi-conversation.md#p10b-remove-session-dispatch) removes the obsolete internal dispatch. Shipped in [#7112](https://github.com/Drakosfire/DungeonMindBuddy/pull/7112). Verified Graph loading and Build citation opening in the disposable World.
- [P10c.1](../Reports/REPORT-pi-conversation.md#p10c1-longmont-evidence-boundary) excludes request echoes and stops on scope or source drift.
- [P10c.2](../Reports/REPORT-pi-conversation.md#p10c2-historical-fixture-recovery) verifies the restored chain and exact historical graph before evaluation. Source coverage and Agent answerability remain open.
- [P10c.3a](../Reports/REPORT-pi-conversation.md#p10c3a-original-recap-paragraphs) verifies 127 historical paragraph bindings from ten original recaps. Native source opening remains unproven.
- [P10c.3b](../Reports/REPORT-pi-conversation.md#p10c3b-campaign-exclusion-diagnosis) isolated a source-domain conflict. Restoring 11/11 source pairs still admitted zero objects. Preserve the accepted pin and strict source validation. Historical answerability remains blocked.
- P10c.3 moves the [Longmont gauntlet](../../evals/graph_benchmark/run_current_corpus_question_gauntlet.py) off the retired endpoint. Preserve campaign isolation and the sealed revision, fresh conversations, no gold in prompts, observed provider calls and independent scoring. Do not substitute current World head for the pinned corpus.

### P11 delivery record

- [P11a](../Reports/REPORT-pi-conversation.md#p11a-saved-clarification-identity) resolves the exact saved clarification and rechecks it before dispatch. This is independent of P10c.3.
  [#7116](https://github.com/Drakosfire/DungeonMindBuddy/pull/7116) deployed and passed signed-in Prep access.
- [P11b.1](../Reports/REPORT-pi-conversation.md#p11b1-plan-turn-handoff) admits the saved question on the ordinary Pi Plan turn. Revalidate before reserving a single proposal.
- [P11b.2](../Reports/REPORT-pi-conversation.md#p11b2-editor-handoff) routes local replies through the Plan composer and retains historical evidence. [#7118](https://github.com/Drakosfire/DungeonMindBuddy/pull/7118) passed local selection, suggestion, save and reload and signed-in hosted Prep access.
- [P11c](../Reports/REPORT-pi-conversation.md#p11c-retire-world-plan-submission) shipped in #7119 at `20fca6cf340` and removes the displaced World Plan endpoint, Hermes writer and client. Keep historical proposal, citation and diagnostic reads. P12 still depends on P10 and P11.

### Cutover findings

- [Amended founding account](../Reports/REPORT-pi-conversation.md#amended-founding-account) covers an amended offer quoting the prior proposal and a sentence split across cited blocks. Verify a signed-in save on disposable data. [Retry without selecting text](../Reports/REPORT-pi-conversation.md#retry-without-selecting-text) covers the interrupted request. Verify recovery independently of a new edit.
- [Full-document founding account](../Reports/REPORT-pi-conversation.md#full-document-founding-account) extends the same comparison to a single covering read. Check the signed-in save and both neighbors after reload.

- [Mounted discussion comparison](../Reports/REPORT-pi-conversation.md#mounted-discussion-comparison) in #7155 covers six cases. Both runs met the discussion and clarification meaning checks. Pi passed the playable scene check the control missed. Only PAGE-EDIT-3 fully passed. Complete the side-effect journals and source isolation evidence. Track the higher median latency.

- [#7121](https://github.com/Drakosfire/DungeonMindBuddy/pull/7121) records which Python paths ran on mounted clarification and scene-card turns. Keep the independent journal and meaning checks.
- [Saved Build input](../Reports/REPORT-pi-conversation.md#saved-build-input) shipped in #7123 and removes unused session lookup and generic message assembly for the Pi route with deferred source selection. Verify the saved basis separately. The current resolver still reads the page.
- Check the 16 saved Build checkpoint variants against the Pi writer authorization and current source transactions. Track the separate deployment interruption gate independently.
- [Playable scene review](../Reports/REPORT-pi-conversation.md#playable-scene-review) covers a complete final paragraph on a plain Plan. #7129 and #7134 shipped. Signed-in Save and reload preserved one Scene. Expose retained review outside Trace. [Selection-only Plan writing #7138](../Reports/REPORT-pi-conversation.md#selection-only-release-proof) shipped. Signed-in Prep and the verified writer request showed one selected passage. Fix the transient wrong-page message during review loading. The [mounted writer check](../Reports/REPORT-pi-conversation.md#mounted-plan-writer-messages) detects earlier context leaks. Check [request-scoped reader starts](../Reports/REPORT-pi-conversation.md#plan-source-attempts). [Deferred session reads](../Reports/REPORT-pi-conversation.md#deferred-prep-session-reads) bind recent reviews to the source decision. [#7147 shipped](../Reports/REPORT-pi-conversation.md#prep-release-7147). Two mounted samples recorded zero reader attempts and signed-in Prep sent only the selection. Keep independent proof of source isolation open.

### Release evidence

1. Replay the founding scenario and unseen cases with different wording, lore and document order. Include a clarification detour, unrelated working text, multiple plausible sources, a revoked target, a preview, a decline and an explicit redirect. Score destination accuracy, wrong actions, unnecessary questions, lost constraints and unsupported claims. Any wrong-document write fails.
2. Run existing [action benchmarks](../../evals/plan-authoring-benchmark.md) and [shared retrieval baselines](archive/ROADMAP-shared-retrieval.md) before and after. Keep gold out of model inputs. Report precision, coverage, time to first visible status and prose, elapsed time, calls, tokens and cost. No extra mandatory model pass, history read, editor serialization or document fetch for an ordinary World question.
3. Verify the real signed-in Send on each origin with owned fixtures. Reload the saved target independently, compare its content and revision, check the original workspace, then verify the new source in fresh chat and Graph after [corpus reconciliation](ROADMAP-graph-writing.md). Preserve unrelated support and manual claims. Never claim publication from a save receipt.
4. Repeat the [recovery gates](ROADMAP-conversation-recovery.md#closure-gates) through Pi. Include deployment mid-turn, forced worker loss, concurrent observers and a lost reply after saving. Count actual dispatches, logical operations, document revisions, receipts and visible answers. Never retry an ambiguous provider call.
5. Record release, PR, focused checks, browser observations, remaining gaps and verified cleanup of exact owned chat IDs here as each slice lands. Keep the roadmap open until the complete benchmark gate passes and the signed-in edit succeeds without navigating to the target first.

## Earlier checkpoint — December 4, 2026

Cross-surface recovery is complete. The live Play transport-drop check and
spoken screen-reader verification were waived. The 54-case baseline, mixed
regression tuning, and paired qualification of the new opening route are recorded. The
signed-in Exchange citation and one-click choice continuation both passed.
The milestone stays open for broader routing and fresh benchmark qualification. [Recovery evidence](#cross-surface-recovery-acceptance) · [Paired qualification](../../evals/jev-clarify-hill-climb.md#paired-qualification-of-the-contextual-opening)

- **Recovery UI.** While uncertain recovery runs, Send and Trace remain accessible. When Buddy has a verified browser recovery copy and the reply outcome is uncertain, the notice now identifies the copy as kept on the device. [Composer and Trace](https://github.com/Drakosfire/DungeonMindBuddy/pull/5948) · [Recovery wording](https://github.com/Drakosfire/DungeonMindBuddy/pull/5966)
- **Reply presentation.** Saved cards fit their content. Send reveals the new turn, and later scrollback is respected. Preview updates combine text that arrives in the same paint interval. Signed-in Build verified an in-viewport preview growing in one card and settling to one saved reply. [Compact cards](https://github.com/Drakosfire/DungeonMindBuddy/pull/5949) · [Send position](https://github.com/Drakosfire/DungeonMindBuddy/pull/5955) · [Stream rendering](https://github.com/Drakosfire/DungeonMindBuddy/pull/5957)
- **Contextual research.** A fresh signed-in Elderwyld Build chat took the exact “Check again” follow-up from the draft-title exchange to played evidence. Buddy returned **Tower Salvage Exchange** and cited Session 30. Clicking the citation opened the recap’s warehouse passage inline. The earlier replay had searched the entire handoff and cited an Edge location page. [Corpus research regression](../../evals/plan-authoring-benchmark.md#build-corpus-research-1) · [Source lookup change](https://github.com/Drakosfire/DungeonMindBuddy/pull/5981) · [Verified release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47480289237)
- **Structured clarification.** Signed-in Build showed two distinct choices. Selecting one continued the same conversation with one saved follow-up and one reply after reload. A focused regression proves a saved question remains recoverable if the response is lost. The paired replay reached the structured-choice route in four of twelve cases that needed it. After the App completion repair deployed, “Go ahead” presented two read-only choices. Selecting the saved-draft option produced one continuation and one answer in the same conversation. Both remained after reload, and the selected choice was disabled. [Choice continuation](https://github.com/Drakosfire/DungeonMindBuddy/pull/5974) · [Saved clarification recovery](https://github.com/Drakosfire/DungeonMindBuddy/pull/5979) · [App completion repair](https://github.com/Drakosfire/DungeonMindBuddy/pull/5988)

## Shipped and verified

| Work | Evidence and remaining limits |
|---|---|
| **Build prose streaming** | An ordinary signed-in saved-page question showed successive readable updates in Side, Bottom, and Float. The same assistant message settled in place in each dock. In a separate follow-up, the earlier exchange held its position. A streamed pilot reply’s saved citation opened its supporting passage. Focused tests covered both history and terminal arrival orders, disconnect after partial prose, and recovery without an automatic resend. [Build acceptance evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5913) · [Interrupted delivery recovery](https://github.com/Drakosfire/DungeonMindBuddy/pull/5910) |
| **Plan prose streaming** | A signed-in Elderwyld Ask showed a complete sentence at **25.98 s** and visible growth in the same message at **26.07 s**. The terminal response arrived at **34.22 s** and one saved answer rendered at **35.48 s**. The first line stayed visible and returned to its original position on save after a brief shift. A separate Ask preserved the older turn’s position, and a saved citation opened the exact supporting recap passage. Focused checks covered both arrival orders, disconnect without resend, switching surfaces, Plan edit review, and complete-only delivery for rules assembly. [Plan delivery](https://github.com/Drakosfire/DungeonMindBuddy/pull/5922) · [Hosted acceptance](https://github.com/Drakosfire/DungeonMindBuddy/pull/5923) · [Production release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47393220103) |
| **Play prose streaming** | Shipped ordered, run-scoped Ask replies in the shared dock. [Play delivery](https://github.com/Drakosfire/DungeonMindBuddy/pull/5926) |
| **Direct conversation deletion** | One confirmation is available in Recent, Archived, and Trash. Deleting the active conversation clears its pointer. Focused database and route checks proved rollback with an in-flight reply and replay after deferred cleanup. Signed-in production verified the confirmation opened from Recent. The irreversible smoke test on the named empty fixture was left awaiting approval. [Direct deletion and verification](https://github.com/Drakosfire/DungeonMindBuddy/pull/5917) |
| **Build retry feedback** | After saved history verifies neither action is available, Buddy replaces both retry buttons with one status. The current-page Retry stays available when only the original context is unavailable. Focused tests covered rejection from either button. Production Build loaded, while the screenshot’s exact failed turn was not replayed. [Retry repair and verification](https://github.com/Drakosfire/DungeonMindBuddy/pull/5918) |
| **Movable Float** | The conversation header has a visible Move handle with pointer drag, arrow keys, and Home to reset. Signed-in Build verified two-axis drag, keyboard movement, and vertical movement in a narrow dock. [Float acceptance evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5919) |

The three Build dock runs showed a first readable sentence in **8.2–10.6 seconds** and a saved answer in **10.5–13.0 seconds**. These are observations from three runs of the same ordinary saved-page question, one per dock. Some graph-backed pilot turns showed an invalid Graph-context receipt and shifted during reconciliation. Some older conversations also failed before writing because the current reader rejected stored turn data. Keep both cases visible when qualifying recovery on subsequent surfaces. [Browser measurements and caveats](https://github.com/Drakosfire/DungeonMindBuddy/pull/5913) · [Older Build turn compatibility](https://github.com/Drakosfire/DungeonMindBuddy/issues/4001)

## Delivery sequence

Each row is an independently reviewable outcome. Build, Plan, and Play share the conversation controller. Use Index as the complete-only control. Guests have no AI access.

| Slice | Scope and dependency | Exit evidence |
|---|---|---|
| **1. Stream ordinary Plan discussion** | Shipped. Connected the shared transport and transcript to ordered Plan prose while keeping Plan edits in review. | Signed-in delivery, citation reopening, viewport behavior, and focused recovery checks are recorded above. |
| **2. Stream ordinary Play discussion** | Shipped. Reused the Build and Plan contract for ordered, run-scoped replies. Keep scene edit proposals in review and deliver structured replies that can reorder only after assembly. | A hosted source-backed Ask shows a readable sentence and a later update in the same message before terminal receipt. Record first readable prose, terminal receipt, and saved render separately. |
| **3. Verify continuity and recovery across routes** | Cover scope and recovery in each adopting PR. After Plan and Play ship, close remaining reproducible cross-surface gaps. Include the Index control, keyboard focus, and assistive-technology announcements. | Check both history and terminal arrival orders, disconnect after partial text, reload before terminal, reopen an older exchange, and send a follow-up. Verify one saved outcome or an accurate recovery state, no silent resend, and no stale preview in another conversation. Retest the graph-backed receipt case when the owning receipt behavior is corrected. |
| **4. Make short follow-ups work in context** | Expanded into [P1–P12](#pi-and-cross-document-editing). Preserve the source handoff and explicit action, scope and review choices. | Signed-in Exchange recheck cites the Session 30 passage and opens it. A separate ambiguous exchange continues once from a visible choice. Fresh independent evaluation measures unnecessary questions, wrong actions, source-scope changes, and behavior after the user declines further work. |

## Cross-surface recovery acceptance

- Signed-in hosted Play recovered one saved answer after a reload during the reply. A follow-up stayed in the original run, and a separate hosted replay kept the older exchange in view through completion. Hosted keyboard checks moved focus into the dock and back to its launcher. [Reload recovery](https://github.com/Drakosfire/DungeonMindBuddy/pull/5934) · [Keyboard focus](https://github.com/Drakosfire/DungeonMindBuddy/pull/5935) · [Scrollback](https://github.com/Drakosfire/DungeonMindBuddy/pull/5936)
- Focused checks cover both terminal and history arrival orders, failure after partial prose, and recovery without resending. When checking pauses, the dock explains the state and offers a history-only check. Broader exact-retry and reference checks also reproduced failures on the pre-milestone baseline. [Interrupted replies](https://github.com/Drakosfire/DungeonMindBuddy/pull/5932) · [Paused recovery](https://github.com/Drakosfire/DungeonMindBuddy/pull/5937)
- A keyboard-only smoke test in the disposable signed-in Build World kept focus in the composer from pending through reply. One request and one answer remained after reloading and reopening the dock. The tested production revision was `6f78751ec109ebcb4c72cf8927bca5b7329e1f6a`. [Production activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47467687856)
- The operator waived two hosted checks when closing the goal. They were a transport drop after visible Play prose with saved-history recovery on the same page, and screen-reader playback for pending, interrupted, and saved states. Focused checks exercised the complete-only Index control.

## Play milestone acceptance

- Send an ordinary Ask from a signed-in hosted run with source evidence. Watch the first useful sentence and a later visible update in the same message. Verify it becomes one saved reply and open a citation to the supporting passage.
- Follow one streamed reply through settlement and verify the first line stays readable across the handoff. In a separate Ask, keep an older turn in view and verify its position holds.
- Switch surfaces during a reply. Confirm the saved answer stays tied to its originating conversation and run, with no stale preview elsewhere. Cover both terminal and history arrival orders and a disconnect after partial prose in focused checks. Expect one saved answer or an accurate recovery state without an automatic resend.
- Confirm scene edit proposals still require review and structured replies that can reorder show the complete answer after assembly.

## Performance work that can run in parallel

For comparable source-backed questions, separate send-to-writer readiness, readiness-to-first-readable-prose, and terminal-to-saved presentation. Correlate browser and server measurements to the same turn. Route pre-writer delays to the owning backend workstream. If prose arrives promptly but stays outside the viewport, investigate transcript placement. If most of the delay is after terminal receipt, inspect history refresh and reconciliation. Re-run the matched question and reopen its citation after a change.

Keep the release revision, focused checks, and observed browser outcome on each implementing PR. Maintain separate evidence for Build, Plan, and Play.
