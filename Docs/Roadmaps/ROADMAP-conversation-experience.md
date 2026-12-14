# Conversation experience roadmap

**Open · 2026-12-13.** [Pi Agent Core is selected](../Design/DECISION-agent-runtime-and-semantic-adjudication.md#3-pi-direction). Milestone 4 requires **all existing benchmarks plus [DO-IT](../../evals/plan-authoring-benchmark.md#do-it) to pass**. [Recovery](ROADMAP-conversation-recovery.md) is closed and remains a regression gate. [Play streaming](#play-milestone-acceptance) continues independently under [#3838](https://github.com/Drakosfire/DungeonMindBuddy/issues/3838).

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
    F -->|Material ambiguity| G[Ask one focused question]
    F -->|Unique editable target| H[Prepare a bounded revision]
    H --> I[Document owner checks access and revision, then commits once]
    I --> J[Saved receipt and link in chat]
    I --> K[Normal corpus ingestion]
    E --> L[Persist turn and pending objective]
    G --> L
    J --> L
```

- **Continuity.** Project an active objective from validated turn records. Store the purpose, author decisions, specific offer, unresolved choices, supporting turns and any verified destination with the completion. Freeze that context at admission. Preserve it across reload, sign-in and surface changes in the same authorized conversation. Distinguish continue, explain, amend, redirect, cancel and new work. Superseded offers cannot silently reactivate. A completed operation resolves to its receipt.
- **Authority.** A direct edit instruction or explicit acceptance of one outstanding revision can authorize that change. A model promise, quoted text, generated preview, question or old receipt cannot. Honor preview-only requests. A correction that materially changes an offer invalidates the old acceptance. Retain separate policies for actions requiring review. Never make the user decide details Buddy can establish itself.
- **Destination before placement.** Resolve an explicit override first, then an established target, then trace the relevant citation or Graph support to its source. Use existing authorized retrieval for missing context. A matching name, current tab, cursor, high score or single search hit alone cannot establish the destination. Distinguish an editable original from its mentions, copies, read-only imports and played history. Only resolve the passage after the document is known. Never silently create a page or substitute the open editor.
- **Scope.** First delivery edits an existing saved Buddy Markdown page, including an editable imported page. World chat, blank and saved Build, Adventure Prep and authorized GM Run can originate it. Current surface limits and target write access both apply. Respect player visibility and immutable editions. Unsupported targets get a precise explanation and an authorized next action. New document types, batch edits and direct Graph mutation are separate work.
- **Concurrency.** Preserve both object and working-copy revisions. Stale, conflicting, ambiguous, lossy or unauthorized changes stop before commit. Keep local unsaved drafts intact, including a target open in another tab. Detect stale saves and offer reconciliation. Resolve an uncertain commit by its original operation before attempting further work. A saved page and completed Graph ingestion are distinct states.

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
- **Known gap:** [Shared retrieval](../Reports/REPORT-shared-retrieval-qualification.md) measured 71/72 on each of four routes. Require 15/15 questions and 72/72 evidence items on **each** route, including Q06 escape with Ephanna. Retain precision, exact reopening, scope and latency gates. Matching the prior miss fails.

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

- **P4a open.** [Remove false retrieval warnings](../Reports/REPORT-pi-conversation.md#p4a-dialogue-warnings) from dialogue and editable chat drafts. Keep real evidence gaps. P4b binds options and custom replies to the saved question. P4c handles ordinary follow-ups without length gates or generated continuation prose.

### Release evidence

1. Replay the founding scenario and unseen cases with different wording, lore and document order. Include a clarification detour, unrelated working text, multiple plausible sources, a revoked target, a preview, a decline and an explicit redirect. Score destination accuracy, wrong actions, unnecessary questions, lost constraints and unsupported claims. Any wrong-document write fails.
2. Run existing [action benchmarks](../../evals/plan-authoring-benchmark.md) and [shared retrieval baselines](ROADMAP-shared-retrieval.md) before and after. Keep gold out of model inputs. Report precision, coverage, time to first visible status and prose, elapsed time, calls, tokens and cost. No extra mandatory model pass, history read, editor serialization or document fetch for an ordinary World question.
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
