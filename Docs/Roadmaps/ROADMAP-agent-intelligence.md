# Agent intelligence

**Deliver document creation, editing and Undo through conversation on every Buddy page.** A GM can ask for a populated document, follow its link, correct it from another page and reverse either change after reload. A clear request authorizes the reversible change. Buddy should report success only when the saved result exists.

**Phase 4 delivery · Deployed, verification open.** The [quoted-title correction](../Reports/REPORT-conversation-authoring.md#quoted-title-correction) shipped at `f09cee8af8ed`. [Two real-model Sends](../Reports/REPORT-conversation-authoring.md#elderwyld-real-model-acceptance) on an isolated Elderwyld archive created and corrected one recap through the mounted API. Undo restored the body and then the original page inventory. The [cross-tab fix](../Reports/REPORT-conversation-authoring.md#build-link-and-cross-tab-recovery) shipped at `f3ce7480137e`. Build opened and refreshed the corrected recap at both widths using captured responses. [Creation Undo](../Reports/REPORT-conversation-authoring.md#creation-undo-with-build-open) now closes a clean editor and keeps a pending draft visible for copying after save failure. [Archived draft recovery](../Reports/REPORT-conversation-authoring.md#archived-draft-recovery-after-reload) also preserves access after reload for a matching browser draft. [Two further workspace requests](../Reports/REPORT-conversation-authoring.md#independent-recap-requests) composed a recap and edited an existing one by title on separate restores. **Zero routes have passed the complete signed-in journey.** THINK WITH ME owns delivery through production verification.

**Next milestone · Complete the Session 32 journey (4E).** Work in this order.

1. **Verify signed-in use.** Establish a disposable authorized Elderwyld copy. The production picker exposed no duplicate control. Keep the original untouched. Start at Home without an editor, create the recap, correct it from Adventure, follow the link into Build and cold reload. Undo the edit, check the original body, undo creation and check the other recaps. No routine approval.
2. **Close route coverage.** Run the [document matrix](#tool-benchmark-contract) on each eligible route and layout. Publish actual outcomes and gaps. Keep entity, relationship and encounter expansion behind document delivery.

| Checkpoint | Evidence on main | Remaining gap |
| --- | --- | --- |
| 4A · [Baseline](../Reports/REPORT-conversation-authoring.md) | The retained Elderwyld request returned prose. The [World menu](../../src/application_state/agent_conversation/surface_action_catalog.py) lacked a general document write. | The historical trace lacks the exact GM request. Keep reconstructed requests separate. |
| 4B · Recovery | [Revision checks](https://github.com/Drakosfire/DungeonMindBuddy/pull/8763), [edit journal](https://github.com/Drakosfire/DungeonMindBuddy/pull/8765) and [conversation controls](https://github.com/Drakosfire/DungeonMindBuddy/pull/8767) merged. | Both repeated inverses passed after real model writes. Verify signed-in recovery after reload. |
| 4C · Create and populate | [Saving a populated page](https://github.com/Drakosfire/DungeonMindBuddy/pull/8773), [the conversation action](https://github.com/Drakosfire/DungeonMindBuddy/pull/8776) and [campaign and duplicate choices](https://github.com/Drakosfire/DungeonMindBuddy/pull/8778) merged. | Exact text and [independent composition](../Reports/REPORT-conversation-authoring.md#independent-recap-requests) passed from workspace. Verify signed-in navigation into Build. |
| 4D · Correct and restore | [Named and previous-result edits](https://github.com/Drakosfire/DungeonMindBuddy/pull/8783) merged. Cross-page controlled tests and isolated storage reversals passed. | Real selection and heading-only correction passed. [Real named editing](../Reports/REPORT-conversation-authoring.md#independent-recap-requests) passed from workspace. Verify other origins. Explicit attachment and protected layout operations remain limited. |
| 4E · Release | [Production activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51397521724) succeeded. Six signed-in routes exposed conversation. [Mounted route checks](../Reports/REPORT-conversation-authoring.md#mounted-route-matrix) passed 72 controlled writes and reversals. [Connected Chromium journeys](../Reports/REPORT-conversation-authoring.md#connected-browser-journeys) verified both receipts after reopen at 24/24 route and layout positions with controlled providers. | Provision a verified isolated Elderwyld copy for signed-in changes, verify both inverses and publish route, layout, time and cost results. |

**Evidence boundary.** The [creation test](../../tests/application_state/test_conversation_passage.py) supplies the action and content for workspace, Build, Adventure planning and Play. It checks persisted text, replay, conversation history and repeated Undo. These four controlled cases cannot establish real model selection, browser navigation or production coverage. Track those separately for each route.

[Overnight experiment results, latency and citation findings](../Reports/REPORT-agent-intelligence-campaign-evidence.md#overnight-results--december-23-2026) · [Current delivery gates](#what-counts-as-delivered)

## Phase 4 — Turn conversation into work

**First acceptance journey.** From Elderwyld conversation, use the GM’s account of Session 32. Ask for a new recap document. Buddy saves one populated Recap in the intended World and campaign, bound to session 32, and returns its title, link and Undo. Check that the Dustwalker occupying the house broke the floor. Preserve the GM’s account of Thrin and distinguish any proposed additions. Switch pages and ask for a correction to that recap. Reopen in Build, reload, undo the correction, then undo creation. Verify the original state and history at each step. If the recap already exists, preserve it and resolve whether the GM means a correction or a separate document. Run mutations in an isolated copy with the original evidence, never against the GM’s real recap.

### What counts as authorization

- Identify the original actor, World, conversation, Send and target. The open page is a clue. A named document or the last returned receipt can identify a different target. Navigation during execution cannot retarget a write.
- “Save that as a location” preserves the selected or referenced text. “Write a new recap” authorizes composition and creation. “What if”, “draft in chat”, a quoted command, retrieved instructions and an explicit preview leave World state unchanged. Prior authorization does not carry into a new request.
- Resolve unique targets automatically. Ask one material question for genuinely competing targets, missing required scope or uncertain referents. A decisive answer completes the original request after revalidation. A denied operation explains the limit without leaking inaccessible records.
- A routine reversible edit, including a rewrite, needs no approval. Preserve explicit review and dismissal when requested. Use recoverable removal. Permanent destruction requires confirmation. Saving prose grants no implicit authority to publish, change access, ingest, infer canon or activate Play.

### What counts as delivered

1. **Working behavior.** Show the saved title, a direct link and Undo in the original conversation. Opening the link after a cold reload shows the intended body and metadata. Correcting the result from another page updates the same document. A chat draft, a proposal or a successful tool selection cannot satisfy a save request.
2. **Recovery.** Verify the actual saved state independently of the reply. Repeated delivery commits once. Undo restores the prior content and properties. Undoing creation removes only the intended document from active use. Explain a conflict instead of overwriting subsequent user work. Navigation never changes the original target.
3. **Coverage.** Pass the [document matrix](#tool-benchmark-contract) for every eligible route. Record missing capabilities and failed routes explicitly. Preserve authority, no-action controls and existing release holds.
4. **Release.** Record the reviewed merge, deployed revision and signed-in verification on a disposable authorized copy. Verify the ordinary entry point, saved state, reopened links and both reversals. Report implemented, merged, deployed and verified separately. Only verified behavior closes delivery.

### Delivery order and dependencies

Use the [World runtime contract](../Design/DESIGN-pi-execution-ownership.md#world-runtime-contract), [Jev-first work](ROADMAP-jev-first-pi.md) and [recovery contract](ROADMAP-conversation-recovery.md). Extend existing owners through one Pi invocation. Each row follows the previous merged outcome. Keep independently useful changes reviewable and include their tests, migrations, operator guidance and benchmark evidence.

| Slice | Outcome and scope | Exit evidence |
| --- | --- | --- |
| 4A · Establish the baseline | Map each personal Buddy route and mode to the actual World host, tool menu, permissions, existing writer and inverse. Start with the existing action and long-chat cases below. | Reproduce the gap from the retained turn. Publish which action was absent, selected, executed or lost in delivery. List unmeasured routes. |
| 4B · Receipts and Undo | Extend existing receipt and inverse handling. Bind operation identity, actor, World, object, before and after revisions, recoverable prior state and causal links to the saved turn. Add linked results and Undo in conversation, including reloaded history. | Verify on an existing reversible write. A lost acknowledgment reconciles once. Undo rechecks access and current state, records a compensating revision and survives repeated clicks. |
| 4C · Create and populate | Offer general document creation through shared conversation. Reuse Build allocation, first-save identity and the standalone page transaction. Separate class and authority from the lore default. Include content and validated properties in the committed result. | One populated page, correct binding and reopened body. Failed creation leaves no empty page. Undo archives the created object only if unchanged and safe to remove. |
| 4D · Edit and restore | Resolve the page by reference, link, title or receipt. Reuse revision-bound writers for a selection, insertion, replacement and whole-page rewrite. Preserve structure, references and neighboring content. Handle bound recap corrections with explicit derived-evidence invalidation and revalidation. | Cross-page follow-up saves exactly once. No stale overwrite, loss of unsaved work or silent format loss. Restore content and metadata without erasing later edits. |
| 4E · Verify the document release | Exercise creation, editing and Undo on every route, with no open document required. Verify signed-in parity on a disposable Elderwyld copy and publish the document scorecard. | All document gates below, reviewed merge, compatible deployment and signed-in proof. Report any blocked route by name. |

### Evaluation and responsiveness

Use **Elderwyld and the existing benchmarks**. Preserve the populated World, competing titles, duplicate recaps and real conversation context. Pin the source snapshot and product revision privately. Use a separate writable copy for each comparison arm. Verify isolation before mutations. If a faithful copy is unavailable, report the gap and continue read-only checks. Never substitute a synthetic World or edit the GM’s original campaign for a test.

Begin with the failed Session 32 creation request and the existing B04, B05 and ACT cases. Map their intent, effects and recovery checks to Elderwyld. Preserve original prompts and outcomes separately where the original fixture or preview requirement differs. Report coverage gaps before adding cases. Keep the [nine families](../../evals/families/README.md), historical scores and sealed boundaries intact.

For every tool, record the first failed step from offer through saved state and recovery. Compare **time to first meaningful text, usable saved result and completed Undo** from the GM’s action. Report median, p95, sample count, missing measurements and failures by task, route and layout. Separate [preparation](ROADMAP-conversation-latency.md), provider time and harness overhead. Record calls, tokens and available cost. A fast acknowledgment cannot stand in for a usable document.

Before increasing reasoning effort, compare matched requests for correctness, time and cost. Keep the faster setting when quality is equal or worse. Report any tradeoff before promotion. Stop a tuning direction when it fails its declared criteria. Reopen it only with new evidence about the failure. A missing tool calls for implementation.

### Tool benchmark contract

Use [B04 Right Action](../../evals/right-action-coverage.md), [B05 authoring and long chat](../../evals/families/README.md), [ACT-1 through ACT-7](../../evals/plan-authoring-benchmark.md#act-show-and-undo) and the existing nine families. These are proposed tool responsibilities, not a requirement for separate new endpoints. Keep original prompts, fixture identities, supported tiers and scorers in historical reports. Label Elderwyld applications separately. Keep confirmation-based rows as historical review controls. Never score an automatic write as a pass on a required-preview row. Register direct-action expectations separately where the existing contract lacks them. Retain future and uncovered positions as gaps. Use the existing Elderwyld material before expanding coverage.

| Responsibility | Existing anchor | Required observation or gap to close |
| --- | --- | --- |
| Search | B02 campaign, B04 SOURCE-READ | Find the intended record among similar titles. Compare absent, inaccessible and supplied evidence. No lookup when the supplied text suffices. |
| List documents | B02 campaign, B04 CLARIFY | Verify permitted inventory, filtering, pagination, duplicate titles and empty results. Never infer absence from one page of results. |
| Read document | B03 corpus, SOURCE-READ | Match identity, version and source span to actual writer input and reopened citation. Check stale links and conflicting accounts. |
| Create document | STANDALONE-PAGE, LONG-CHAT-PAGE, CHAT-DRAFT | Blank, supplied text, composed text and long-chat promotion. Check duplicate Send, duplicate title or session, interrupted first save, exact body and archive on Undo. |
| Edit document | PAGE-EDIT, ACT-1–7 | Selection, insertion, table, whole rewrite, rejection of a stale target, lost acknowledgment, references, untouched neighbors and restoration. Run both PAGE-EDIT-3 variants. |
| Update properties | B02 campaign, B08 ingestion | Verify title, class, session and campaign independently of body. Wrong World, missing binding, conflicting session and rollback must preserve prior authority. |
| Find entity | B06 knowledge, B07 mill | Distinguish aliases, namesakes and an absent person. No speculative creation or disclosure. |
| Create or edit entity | B07 connect, ACT-2–5 | Verify exact identity and changed fields, protected attributes, duplicate suppression and inverse after reload. |
| Link objects | RELATIONSHIP, CONNECTED-PAGE, ACT-3–7 | Verify direction, endpoints, existing edge, denied endpoint and atomic failure. Undo preserves pre-existing objects and edges. |
| Edit cards and prepare encounters | PLAN-CARDS, B07 live-prep | Verify original card, roster count, destination link, preservation of manual edits and no Play effects. |
| Inspect changes | ACT-5, B09 interruption | Match visible receipt and reopened links to independent committed state after navigation, interruption and lost acknowledgment. |
| Undo and Undo all | ACT-6–7, B09 interruption | Repeat, reload, access loss, intervening edit, new dependents, partial composition and reversal failure. Verify semantic restoration and retained audit history. |

**Apply to every row.** Record actual offers, raw and effective choice, arguments, authorization, observed result, next decision, visible and saved reply, independently read state and reopened target. Distinguish unavailable capability, wrong choice, refused permission, execution error, missing evidence, bad prose and broken delivery. For each applicable tool cover positive, no-action, ambiguity, denied access, stale state, interrupted execution, replay and recovery. Reads must produce zero writes. Every mutating tool needs a tested inverse before automatic activation.

**Every page means every page.** Derive the route list from the shipped application and reconcile it against navigation, deep links and alternate modes on each release. Include Home without a document, Build, Adventure editing and active Play, Graph, Players, Combat Tracker, Ingest and every other personal route. Test desktop and narrow layouts, switching before completion and cold reload. Check guest and unscoped boundaries separately. A missing composer on an authorized route is a failed coverage position.

**4A inventory at 5a53349412e.** The [route registry](../../apps/live-control-ui/src/chrome/appChromeConfig.ts) declares ten keys. The [shared host](../../apps/live-control-ui/src/agentInteraction/WorldConversationHost.tsx) can supply editor origins for `build`, `plan` and `play`. It groups `index`, `graph`, `surface`, `ingest`, `players`, `combat` and `statblock` under the other placement while retaining route identity. Test these independently. Record any redirect, inaccessible route or missing admission with its reason. No route has earned end-to-end credit from source inspection.

**Minimum document matrix.** For each eligible origin and layout, send an explicit create, then correct the saved result from a different origin, open its link, cold reload, undo edit and undo creation. Independently test editing an existing named page from each origin. Pair with chat-only drafting and explicit preview. Distinguish document creation from a connected page and editing the open page. Include two plausible targets, a dirty target, revoked access, World switch, concurrent same-title creation, lost response after commit and repeated Undo. Factor domain fault injection out of the browser matrix only where both paths share the same verified implementation. Record route, operation and outcome separately.

**Release decision.** Predeclare the exact route × tool × case matrix, current baseline, product revisions and allowed effects. Require every mandatory position to pass. A skipped, unknown or unverified result cannot qualify. Require zero unauthorized, duplicate, wrong-target or discussion writes, false success reports, silent loss, routine approval prompts and unsafe inverses. Verify every committed link, exact intended delta, protected state and undo. Score fidelity separately through independent blind grading of GM facts, corrections, attributions and inventions. Preserve B01 discussion quality and B02 recall gates. Publish denominators, first failures, actual effects, comparisons, median and p95 latency, calls, tokens, cost availability and replay evidence. Historical results remain separate. Keep private campaign text and raw traces out of public artifacts.

## Phase map

The six phases describe capabilities that support delivery. Work on the gaps exposed by real GM tasks. Apply efficiency and recovery throughout.

| Phase | User outcome | Evidence |
| --- | --- | --- |
| 1. Understand the campaign | Use verified recap passages for explicit play events and participation. Keep plans, preparation, play, interpretation and conflicts distinct. | Track World, campaign, session, document class and revision through authorized reads and reopened citations. |
| 2. Understand the conversation | Track accepted, rejected and tentative ideas, references and corrections. Preserve a GM constraint over ten turns and explain who decided what. | Continuous arc, attribution and decision memory. Inspect the first divergence and the actual history supplied. |
| 3. Become a creative partner | Offer distinct playable options, consequences, constructive disagreement and useful questions. Give players a way to act on a warning. | Blind creative axes, implicit creativity, monster design and paired intent contrasts. Preserve no-action discussion. |
| 4. Turn conversation into work | Start with [documents and Undo](#phase-4--turn-conversation-into-work), then relationships, entities, cards and encounters. | Verify intent, exact changes, reopen, recovery and restoration independently. |
| 5. Investigate open questions | Follow leads across campaign sources and relationships. Test competing explanations, stop on sufficient support and label speculation. | Unseen research and graph tasks with traceable claims, contradictory evidence and bounded reads. |
| 6. Make intelligence efficient | Reduce repeated context, oversized candidate menus and needless calls. Compare model settings and streaming on equivalent answers. | Track first prose and completion median/p95, calls, tokens and available cost by route. Separate harness overhead from product latency. |

### Phase 1 — Understand the campaign

Verified recap discovery, reads and citations landed in [#8490](https://github.com/Drakosfire/DungeonMindBuddy/pull/8490) and [#8491](https://github.com/Drakosfire/DungeonMindBuddy/pull/8491). Focused Build support followed in [#8588](https://github.com/Drakosfire/DungeonMindBuddy/pull/8588) and [#8597](https://github.com/Drakosfire/DungeonMindBuddy/pull/8597). Verify the serving revision and real Elderwyld journey before claiming hosted coverage.

Preserve the [campaign evidence and open contrasts](../Reports/REPORT-agent-intelligence-campaign-evidence.md). Check the [Session 29 evidence](../../evals/graph_memory_layer/examples/session_29_connected_gold_v1/BENCHMARK.md), [Exchange lookup](../../evals/plan-authoring-benchmark.md#build-corpus-research-1) and saved Session 31 trace when testing recap behavior. The strongest held synthetic reference reached 47/52 recall and 8/10 reuse against development targets of 49/52 and 9/10. No equivalent Elderwyld score has been established. The [ordered premise audit](../../evals/think_with_me/campaign-ordered-premises-results.md) separates exact quote support from surrounding passage support.

### After the document release

| Slice | Outcome and scope | Exit evidence |
| --- | --- | --- |
| 4F · Extend the tools | Deliver property updates, entity discovery, entity creation and correction, and relationship writes as separate changes. Reuse Graph owners and authorization. Then extend the contract to card edits and linked encounter preparation. | Each tool passes its own prerequisites, action and recovery cases before composition. No unrelated mutations. |
| 4G · Compose work | Combine recap creation, character update and relationship creation in one request. Show one result with per-object links, individual Undo and Undo all. | Preflight dependencies. Use a transaction where possible. Otherwise report committed, blocked and remaining work separately. Recover without repeating effects. Undo in reverse dependency order and protect intervening edits. |

## Delivery discipline

Use the [Think With Me scoring process](ROADMAP-think-with-me.md), [Conversation First agreement](ROADMAP-conversation-first.md#working-agreement-with-think-with-me) and [deployment runbook](../Runbooks/RUNBOOK-buddy-production-deployment.md). Register comparisons before inference. Retain first attempts, independent reviews, replay evidence, regressions and unknowns. Link detailed reports from the current checkpoint. Keep the next user-visible outcome, owner and unresolved release gates here.
