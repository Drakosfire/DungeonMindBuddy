# Agent intelligence

## Creative partnership

**Help the GM develop an idea worth playing, keep the decisions that matter, and carry it into the game.** Buddy should know the World, challenge a weak premise, contribute something surprising and recognize when the GM wants a single line. Judge the result by what the GM can use at the table.

### Delivery sequence

[Delivered · Phase 0 and Phase 1](GOAL-creative-partner-authoring.md). The Phase 0 inventory and Phase 1 signed-in journey are recorded below. **Delivered · [Phase 2, World Creative Direction](GOAL-world-creative-direction.md#production-verification).** The GM approved opt-in delivery. Signed-in Elderwyld verification showed the voice change and restoration. [Elderwyld results](GOAL-world-creative-direction.md#phase-2-evidence) tied production at 21/28 with direction enabled. The [contrasting voice](GOAL-world-creative-direction.md#voice-control) missed its target. **In progress · [Phase 3, Narrative and Creative Memory](GOAL-narrative-and-creative-memory.md).** The [first architecture audit](../Reports/REPORT-narrative-memory-audit.md) verifies speaker history in one thread and compares Pi, Hermes and OpenClaw. The [cold restart test](../Reports/REPORT-narrative-memory-audit.md#cold-restart-across-conversations) restored a correction in the original chat only. A [published preparation](../Reports/REPORT-narrative-memory-audit.md#saved-preparation-and-conversation-only-decisions) reached the writer through Core in a scripted read. Next, test selective recall of a decision left in chat. Autonomous model routing stays in Phase 4.

| Order | Deliverable | Evidence to advance |
| --- | --- | --- |
| 0 | Reconcile the workspace, branches, worktrees, open PRs and release references. | Every checkout and open PR accounted for, local main synchronized, obsolete work settled and valuable work protected. |
| 1 | Finish Make and conversational authoring. | A GM brainstorms, gets a card in chat, saves it once, corrects it and undoes the correction across a reload. Verify signed-in production. |
| 2 | Deliver reusable context layers and World Creative Direction in Build. | A creator can edit the direction between replies and observe a change in prose while facts, player choices and permissions hold. Compare blank, Elderwyld and contrasting direction separately from general quality. |
| 3 | Deliver [narrative and creative memory](GOAL-narrative-and-creative-memory.md). | Recover an unfinished idea across conversations, retain corrections, distinguish played events from prep and let the GM inspect and correct memory. |
| 4 | Route models autonomously by task. | Measured gains against the current release justify the wait and cost. Routine requests stay fast without a model picker. |
| 5 | Improve creative initiative and restraint. | Independent readers can use more complete conversations. Buddy explores, contributes, challenges or executes when appropriate and stops when asked. |
| 6 | Prepare and run the Festival of Renewal in Buddy. | A three-hour Elderwyld one-shot for level-three guards proceeds from brainstorming to a saved outline, NPCs, interactive locations, playable Adventure and prepared combat. Reopen and run it. |

**Direction.** Offer a short, optional, dismissible first-World conversation, available again in Build. Ask whether this is a World, campaign or one-shot. Offer visual genre bubbles, a few mood words, influences, example names, exclusions and a final optional paragraph. Generate an editable starting document. For an existing World, offer suggestions drawn from authorized material. Reserve the longer reflective interview and cross-World creator profile for later. The Phase 2 goal incorporates [#10487](https://github.com/Drakosfire/DungeonMindBuddy/pull/10487).

**Phase 3 architecture.** Trace what survives a Send, restart and fresh conversation before selecting storage. Compare [persistent Pi context](GOAL-persistent-pi-context.md) with selective recall of GM decisions. Keep World evidence in Core, reuse Terra’s claims and [narrative reading groups](../Guides/GUIDE-source-ingestion-and-evidence.md#narrative-reading-groups), and keep the collaborative history in Buddy. Let the GM inspect why a memory surfaced, correct it or forget it. Preserve the distinction between creative preferences, proposed ideas, adopted prep and played events.

**Phase 3 proof.** In a fresh Elderwyld conversation, catch the Stacey contradiction using only evidence available at the time and keep the joke. Carry an adopted idea into an Adventure and reconcile it with a different outcome in play. Compare against production on quality, repeated retrieval, latency and cost. The [Festival of Renewal](../../evals/families/festival-renewal-v1.md) supplies a continuity test here. Full one-shot delivery remains Phase 6.

**Judgment.** Benchmark several models on the same work. Initial response targets are 1–3 seconds for lookup, 2–5 for conversation, 5–15 for substantial ideas and 15–45 for complex preparation. Show progress during longer operations. Record first useful output and total time separately. Test full trajectories before changing defaults. Preserve existing holds. A second Luna pass kept the same 12 of 16 replies at more than twice the estimated writer cost in [one diagnostic](https://github.com/Drakosfire/DungeonOverMind/pull/995). Stop broad second-pass tuning.

### Current authoring checkpoint

**Workspace.** Retired 32 verified checkouts, 1,676 local duplicate branches, 12 stale tracking references and eight generated dependency directories. Fast-forwarded local main and reconciled the 26 original Buddy PRs. Nine closed as obsolete or unsuccessful, one shipped and 16 retained with recorded purposes. Preserve dirty work, benchmark receipts, private evidence and other owners’ locks. Keep the per-path inventory private. Keep other owners’ work until they release it.

**Keep production Make.** Retired [#10570](https://github.com/Drakosfire/DungeonMindBuddy/pull/10570) after [paired assessment](https://github.com/Drakosfire/DungeonOverMind/pull/1001) on isolated copies of the same populated World. [Serving reference](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/53177125818) `1a6291e236f6` and its five-file child `c4522c74073e` each completed and replayed 29 routing questions and 18 application turns. One observation per arm. Completion is median / p95 seconds. USD estimates cover product calls.

| Panel | Serving → child | Completion, serving → child | USD, serving → child |
| --- | --- | --- | --- |
| Creative Partnership | 3 → 5 of 6 unanimous Keeps | 3.33 / 4.43 → 3.08 / 3.92 | 0.00417 → 0.00441 |
| Right Action | 28 → 28 of 29 | 0.49 / 1.43 → 0.50 / 1.03 | 0.00367 → 0.00307 |
| Authoring and Revision | 3 → 3 of 7 | 2.90 / 6.34 → 3.34 / 5.34 | 0.01054 → 0.00446 |
| GM Workflows | 0 → 1 of 5 quality, 2 → 2 grounded | 4.84 / 10.97 → 8.35 / 12.48 | 0.02503 → 0.03797 |

Both creative gains came before Make. Neither full arc passed. Both cards stayed in chat, with the candidate’s 49% creation vote falling below the existing threshold. Both builds handled implicit creation, explicit save and chat-only correctly. Neither produced an unintended write. The GM Workflow panel never selected Make.

**Shipped edit representation.** Both Make builds sent identical input on an exact append. The writer identified the correct document but returned unsupported, blocking replacement and both reversals. [#10482](https://github.com/Drakosfire/DungeonMindBuddy/pull/10482) brought #10481 to [production](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/53183599179) at `75e083c5a404`. Removing JSON separator whitespace preserves the Markdown and typed anchors. In a separate historical Elderwyld panel, first writer input fell from 19,093 to 14,701 tokens. The compact run reached replacement and both reversals, 7/7 versus 3/7. Median completion stayed 2.90s, p95 rose from 4.84 to 6.35s and panel cost rose from $0.00997 to $0.01191. Retain the failed observations. One successful append cannot establish reliability across long pages.

**Signed-in verification.** A fresh test World went from brainstorming to correction, chat card, one saved page, Home, reopen, conversational append, reload, Undo and reload. The chat card mentioned the rejected dial in a denial. The saved version omitted it on request. Both owners of the shared node, Thrinn’s crawl, two ways to help and standing firm survived. The library went from zero pages to one. The rendered text matched the original plus the requested paragraph, then matched the original exactly after Undo. Five retained Trace Explorer exports parsed. The three discussion exports marked the writer interrupted despite saved replies. Creation and edit had no reported gaps. Keep the private trace index with the test World. Eleven focused release checks passed. Thirteen additional mounted checks on main passed after building Pi, including duplicate requests, stale targeting and Undo. This verifies one hosted journey. The original benchmark misses remain on record.

### Prior delivery and open acceptance

**Shipped · Make chat versus saved work.** #10238 reached production via #10355 at 30f1bce1. On the matched creative panel the GM kept 23/28 versus 15/28, but neither full arc passed. The nine-family 371ec080 scorecard remains a historical baseline. Its original B05 Undo verification failed. Preserve that distinction.

**GM Workflow · Festival of Renewal.** [B07 extension](../../evals/families/festival-renewal-v1.md) on an isolated copy of Elderwyld at 30f1bce1 preserved a second pitch, saved an outline and edited three NPCs into it. No grounded location, street additions or Adventure. Combat interrupted and the handoff was unsent. Test what persistence changes without assuming every miss is a memory problem.

**Continuing contract · Make Domain → Action authoritative across Buddy.** Jev selects Domain. DeepSeek Flash selects Action and binds typed arguments for eligible Remember requests. Jev selects Action for Understand, Imagine, Decide, Make, Change and Run. Each later step must demonstrate how it fulfills that action. A GM should be able to develop an idea in conversation, ask Buddy to make or edit a document from any page, then correct or undo it without repeating the discussion.

**Open · Sustained collaboration.** Can a GM explore ideas, correct Buddy, check campaign facts and leave with something playable in one conversation? Judge what the GM can use and whether the GM kept control over the decisions. A brief acknowledgment can be the right answer.

**Verified on isolated copies · Saving a brainstorm.** Earlier ordinary pages incorrectly included recap identifiers. Keep session and campaign binding exclusive to recaps. The [authoring check](https://github.com/Drakosfire/DungeonOverMind/pull/806) passed all seven requests with the Make candidate, including implicit and explicit saves, chat only, append, replace and both Undo operations. The earlier baseline stopped during Undo verification and remains diagnostic only.

This roadmap owns Think With Me delivery. The following snapshot was reconciled against `61c3554ce`. The scores below belong to the recorded builds. The [original experiment plan](ROADMAP-think-with-me.md) preserves prior decisions and protocols.

**Historical Make contract · #10238.** On ordinary World openings offering Graph Add and document creation, distinguish a reply in chat from a request to create a persistent document. Preserve previously recorded menus. All new eligible opening receipts, including non-Make selections, require a reader that understands `reply_scope_v2`. After new writes, recover forward with compatible readers.
On the isolated `371ec080` snapshot, [Quick](https://github.com/Drakosfire/DungeonOverMind/pull/803) and the [remaining creative cases](https://github.com/Drakosfire/DungeonOverMind/pull/804) together improved from 15 to 23 of 28 unanimous Keeps. Eight turns received the changed wording, improving from four to seven Keeps with no losses and eliminating both unintended saves. One other answer lost a Keep with identical requests. Neither six-turn planning arc passed. Median completion was 3.35 s versus 3.33 s and estimated product cost rose 1.5%. These are single observations. Keep the release decision separate from the isolated scores.

| Phase | What shipped or was demonstrated | What remains |
| --- | --- | --- |
| 1 · Campaign | [Core publication and search](#core-search-for-every-saved-document) worked without Graph processing. [Recap evidence](#phase-1--understand-the-campaign) can support recorded play. | Correctly distinguish preparation, played events, conflicting accounts and ideas from chat. An indexed page can still be missed. |
| 2 · Conversation | [Signed-in continuity](../Reports/REPORT-conversation-slice-eight.md#signed-in-observations-on-the-repaired-build) carried a correction from Build through Adventure, Play, reload and Home. [Delayed corrections](../Reports/REPORT-conversation-authoring.md#delayed-heading-correction-on-serving-9027) also survived four intervening discussions in a reconstructed thread. | Preserve accepted, tentative and rejected ideas over ten turns. Attribute decisions correctly, including after a change of direction. |
| 3 · Creative partner | The existing development benchmarks measure choices, consequences, changed constraints and sustained collaboration. Independent grading and replay have run. | Give distinct playable options, ask useful questions and challenge weak ideas while respecting corrections. Creative qualification remains on hold. |
| 4 · Conversation into work | [Targeting](../Reports/REPORT-shared-document-targeting.md#serving-evidence), [creation, correction and Undo](#first-capability--conversational-documents), and [Graph creation and connection](#graph-creation-and-connection) shipped for the recorded paths. | Complete the remaining signed-in authoring matrix. Keep unverified targets, other entity operations and compound work separate. |
| 5 · Investigation | [Read handoff](../Reports/REPORT-domain-action-audit.md#read-identity-and-campaign-links) preserved all 82 selected source reads in the matched candidate. | Connect evidence across documents, test competing explanations and mark uncertainty. A delivered read alone proves none of these. |
| 6 · Efficiency | [Independent tuning](../Reports/REPORT-conversation-slice-eight.md#independent-tuning-proof) verified a writer instruction change at the provider boundary. [Domain → Action](../Reports/REPORT-domain-action-audit.md#delivery-verdict) shipped across all seven domains. | Compare quality, first visible and saved latency, calls, tokens and cost together. [Conversation latency](ROADMAP-conversation-latency.md) owns runtime performance. |

### Think With Me acceptance

**Completed measurement.** The [nine-family ledger](../../evals/families/baselines-674202b.md#evidence-by-family) records evidence and gaps for B01–B09. For B01 keep these distinct comparisons separate.

| Evidence | Result | Interpretation |
| --- | --- | --- |
| [Supplied-context writer](../../evals/creative_partner/v1/baseline-2026-12-21.md) | 20/28 usable as written | Writer only. No product retrieval or actions. |
| [Mounted Buddy Home](../../evals/creative_partner/v1/home-2026-12-21.md) | 28 delivered, 21 usable, six needing edits, one replacement. Both sides passed in 3/8 contrasts. One of two arcs held throughout, both endings were usable. | Different histories and execution from the writer study. These open development fixtures do not establish an improvement or an Elderwyld score. |
| [Slice 8 verified assessment](../Reports/REPORT-conversation-slice-eight.md#verified-assessment) | 40 paired Sends plus 59 supplemental. Both builds passed 14/20. Slice 8 scored 6/10 continuous, 8/10 standalone, 3/5 intact contrasts, 37/52 recall, 2/4 attribution and 3/3 implicit creativity. | Replay verified all 99. The candidate gained A09 and lost B01. The warning gave players no way to respond. Quality HOLD stands. |

**Original milestones.** Stages 0–1 delivered the harness, replay and development comparisons. Stage 2 ran through [E2 rejection](../../evals/think_with_me/results-2026-12-19.md#e2-final-comparison-and-revised-diagnosis) and [later isolation work](../../evals/think_with_me/jev-creative-results.md). Keep rejected variants retired. No passing evidence was located for Stage 3 sealed transfer in both settings or Stage 4 GM acceptance of a freely directed Adventure. Signed-in mechanics checks do not satisfy those criteria.

**Next decision.** Reuse the existing [B01 cases](../../evals/creative_partner/v1/README.md), [Think With Me rubric](../../evals/think_with_me/assessment.md) and [campaign recall checks](../../evals/think_with_me/campaign-recall.md). Inspect the first lost constraint and the first warning without a playable response. Distinguish missing history, wrong Action, missing evidence and an answer that failed despite sufficient input. Check current behavior on populated Elderwyld copies using verified facts. Report campaign adaptations separately from frozen scores. Keep sealed material out of development.

## Delivery record

**Shipped · [Domain → Action across seven domains](../Reports/REPORT-domain-action-audit.md#delivery-verdict).** The [execution audit](../Reports/REPORT-domain-action-audit.md#execution-evidence-after-the-writer-handoff) maps 485 controlled checks to all 17 findings and records nine retained Elderwyld pairs across seven domains. Keep the Decide split and Make diagnostic separate from release scores. [Signed-in release evidence](../Reports/REPORT-domain-action-audit.md#signed-in-verification-of-historical-rosters-and-build-edits) records the approved roster and Build tradeoffs. The historical Elderwyld follow-up selected the correct read but found only a recap. The benchmark reconstructed a completed session. Production had no eligible ended reviews. Do not treat the missing historical answer as proof that retrieval skipped an available review. Keep [Remember eligibility](../Design/DESIGN-jev-first-pi.md#hosted-remember-enrollment) and the [execution contract](../Design/DESIGN-domain-action-contract.md). Leave retrieval performance, new benchmark families and compound planning outside this goal.

**Shipped · [Read identity and campaign links](../Reports/REPORT-domain-action-audit.md#read-identity-and-campaign-links).** Keep Jev Domain, Flash for eligible Remember Actions and Jev for the other domains. On 105 Elderwyld pairs the combined change passed 92 versus 85, with 13 gains and six losses. All 82 selected source reads reached the candidate writer as reads. The owner accepted the losses and 5% higher estimated cost. Signed-in Build, follow-up, reload and citation reopening passed. Track the [historical lineup follow-up](../Reports/REPORT-domain-action-audit.md#historical-preparation) separately from that release.

**Earlier two-Jev hold · [105 Elderwyld pairs](../Reports/REPORT-remember-domain-action-649.md).** Serving scored 89/105 and the two-Jev candidate 87/105. Both passed every Find and List case. Both used current lineup evidence for historical preparation. Retain production routing. The [historical preparation fix](../Reports/REPORT-domain-action-audit.md#historical-preparation) shipped separately. Trace each remaining failure from the effective Action through its typed target, authorized reads, admitted passages, answer and effects. Separate wrong selection from incorrect execution. Page-only scope and omitted details in cited evidence remain quality misses.

**Shipped · [Shared document targeting](#shared-document-targeting).** See the [delivery record](../Reports/REPORT-shared-document-targeting.md) for production checks, Elderwyld comparisons and scope limits.

Before this migration the Session 32 refresh case delivered a correct conversational answer only after the writer declined an unwanted creation request. That case now routes to discussion at Action.

**Passage discovery.** [Visible titles and tied Domain votes](../Reports/REPORT-domain-action-audit.md#formatted-titles-and-tied-domain-votes) shipped. Two signed-in paths previewed the correction without saving. [Original passage discovery and editor refresh](../Reports/REPORT-domain-action-audit.md#original-passage-on-a-plain-build-page) shipped and passed signed-in Apply and Undo. The controlled HTTP test `test_passage_search_clarification` distinguishes incomplete discovery from an empty search. A title-only answer in Build carries the previous Home correction and original paragraph into a preview without saving. [Typed page-title continuation](../Reports/REPORT-domain-action-audit.md#a-page-title-after-a-passage-clarification) shipped in #9164. Signed-in Home → Build preserved the action through a title-only answer, excerpt selection, preview, Apply and Undo. Verified #9170 removed the single-excerpt preview choice. [Recovery and draft ownership](../Reports/REPORT-domain-action-audit.md#undo-and-build-draft-ownership) now cover an uncertain Undo response and typing during Build startup. The cause of the original response interruption is unknown.

**Draft follow-up.** [Signed-in verification after #9098](../Reports/REPORT-domain-action-audit.md#draft-to-saved-document) confirmed Home can save an earlier draft as a recap without repeating campaign or session, change only its heading and undo the edit. Build preserved the paragraph and metadata. [The retained trace](../Reports/REPORT-domain-action-audit.md#draft-stream-status) now distinguishes provider completion from an interrupted stream capture.

**Domain menus.** [#9019](https://github.com/Drakosfire/DungeonMindBuddy/pull/9019) and serving #9020 restrict fresh Action ballots to authorized choices in the selected domain. Production trace confirmed Imagine → Discuss with eight choices. The first Make rewrite remains held. [Request-first Make](../Reports/REPORT-domain-action-audit.md#request-first-in-make) shipped in #9026 and #9027. All seven changed Elderwyld Action cases passed against retained Domain votes. Signed-in Build verified chat-only brainstorming → creation from the earlier idea → reload → receipt Undo. See the 4D and 4E records below for correction and reversal coverage. Keep compound actions deferred.

**Progress.** [#8903](https://github.com/Drakosfire/DungeonMindBuddy/pull/8903) separated the two follow-ups and preserved the remaining 14 Action choices. See the [comparison and replay](../Reports/REPORT-domain-action-audit.md#delivery-follow-up--8903). The [composition writer and production checks](../Reports/REPORT-domain-action-audit.md#composition-and-hosted-verification) establish creation on an isolated Elderwyld copy and missing-material handling in signed-in Buddy. [Edit and Undo evidence](../Reports/REPORT-domain-action-audit.md#session-32-edit-and-reversal) covers the isolated Elderwyld journey and signed-in Home to Build readback. Both the receipt button and conversational Undo restored the original text in separate signed-in checks. Keep passage targeting, other origins, long follow-ups and protected layouts open.

**Graph.** [Standalone and combined creation](../Reports/REPORT-domain-action-audit.md#graph-delivery-evidence) now resolve arguments after Action. Workspace offers shipped in #8923. Signed-in Graph verified a standalone person and an atomic alliance after reload. Unsupported relationship feedback shipped in #8927. #8930 added a history fallback. #8931 replaced the fallback and the grammar for both governed creation paths with typed arguments. [Existing-object Connect](../Reports/REPORT-typed-arguments.md#existing-object-connect) now keeps admitted dialogue and checks direction using typed arguments. Settings and catalog choices now use typed selections. A [signed-in correction](../Reports/REPORT-typed-arguments.md#hosted-correction-and-follow-up) survived reload and supplied the saved role. [Three direct command callers](../Reports/REPORT-domain-action-audit.md#graph-admission-and-recovery) remain. Migrate the fresh legacy caller separately from both historical recovery paths and compare against existing isolated Elderwyld cases. Keep the existing World predicate policy. Optimization owns publication latency.

**Recap creation.** [Typed destination verification](../Reports/REPORT-typed-arguments.md#typed-recap-delivery) shipped. Isolated Elderwyld saved the correct recap. Hosted verification reached an empty campaign catalog.

**Document editing.** [Repeated-word editing and Undo](../Reports/REPORT-domain-action-audit.md#repeated-word-edit) verified in signed-in Build. [First-message edits and two-tab refresh](../Reports/REPORT-domain-action-audit.md#first-message-document-destination) verified on the signed-in test page. [Session 32 through application and Undo](../Reports/REPORT-domain-action-audit.md#session-32-after-reference-search) passed on an isolated Elderwyld copy with retained routing and fresh edit and Undo calls. This settles the four-turn contrast listed under 4D for that recorded history. Keep fresh cross-surface runs, ambiguous destinations and signed-in narrow layout checks open. [Typed qualifiers and Undo](../Reports/REPORT-typed-arguments.md#typed-document-edit) passed the isolated Elderwyld follow-up. The writer was slower on this sample. [Elderwyld citation verification](../Reports/REPORT-typed-arguments.md#evidence-selection-and-the-multi-record-refresh) confirmed exact passage reproduction after reload. Claim coverage and the interrupted transport record remain open. [Signed-in edit and Undo](../Reports/REPORT-domain-action-audit.md#document-edit-by-selection) verified body selection by ID in #8973. [Elderwyld B04](../Reports/REPORT-domain-action-audit.md#elderwyld-b04-heading-replacement) reproduced both saved bodies and both reversals. The edit took 1.045 s longer in this whole-release comparison.

**Saved page lookup.** Verified signed-in [named record citation](../Reports/REPORT-domain-action-audit.md#named-records-and-the-open-page) and [focused plain page delivery](../Reports/REPORT-domain-action-audit.md#focused-plain-page-delivery) through reload. The latter reached the writer without graph processing. Separate from Elderwyld scoring.

**Editor suggestions.** [Action resolution](../Reports/REPORT-domain-action-audit.md#editor-suggestion-resolution) now explains declined proposals in the trace. Routing rules are unchanged.

**Context and entry paths.** [Rows 11 and 17](../Reports/REPORT-domain-action-audit.md#editor-context-and-legacy-entry) distinguish history from editor text and the current dock from older API clients. Placement history is staged. [Build insertion #9198 is held](../Reports/REPORT-domain-action-audit.md#full-draft-insertion-quality-hold) after both blind reviewers preferred serving twice. [Insertion guidance](../Reports/REPORT-domain-action-audit.md#insertion-guidance-after-the-action) improved both positions over #9198 but lost to serving on append. Preserve who knew what and when. [Build #9205 and follow-up targeting #9206](../Reports/REPORT-domain-action-audit.md#insertion-position-and-follow-up-identity) can advance independently of #9198. The [signed-in insertion check](../Reports/REPORT-domain-action-audit.md#signed-in-insertion-routing) missed placement twice on the live release. Resolve Domain and Action selection for cursor requests, verify the split-word warning and movement before Save, then verify that discussing a page with a shorter title nested inside its name preserves the correct edit and Undo after reload. Verify each compatible reader before activating its writer, then measure Elderwyld follow-ups and signed-in delivery. The [Index reader and activation](../Reports/REPORT-domain-action-audit.md#row-17--fresh-world-and-legacy-index) passed local integration. Reader #9201 and activation #9202 landed. Serving #9613 activated the World path. The [Graph admission change](../Reports/REPORT-domain-action-audit.md#fresh-graph-writes) shipped in #9638. [Two signed-in creation requests](../Reports/REPORT-domain-action-audit.md#standalone-person-creation-after-the-graph-admission-change) went to Run and lost the standalone creation option. Compare Domain wording against existing-object connection and chat before changing the menu.

**Combat preparation.** [The signed-in comparison](../Reports/REPORT-domain-action-audit.md#combat-preparation-with-no-saved-sheets) verified two card passages by ID, no speculative reinforcement and no redundant count question after #8964. With no saved sheets the path now takes three provider calls. [Signed-in preparation](../Reports/REPORT-domain-action-audit.md#combat-preparation-with-a-saved-sheet) created, reused and updated the same linked encounter, retaining a manual note after reload. [Reduction with two manual edits](../Reports/REPORT-domain-action-audit.md#reducing-a-linked-roster-with-manual-edits) explained the conflict and preserved the roster. Ambiguous sheets and cross-surface follow-up remain open.

## Core search for every saved document

**Delivery goal.** From any Buddy surface, a GM can save a document and immediately ask about its contents, even with Graph processing disabled. DungeonMind Core supplies the authorized evidence. Migrate all existing documents, remove Buddy’s parallel factual retrieval path and prove the result on Elderwyld. Keep Domain → Action, conversational authoring, Undo and historical citation reopening working.

**Shipped.** [Production cutover](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52557434304) activated `0105361f` on December 29. The signed-in library and read-only counts agreed on 80/80 current Elderwyld Pages after indexing, up from 7/80 before cutover. Home found a Build save and edit without Graph processing, then recovered the original wording after Undo. The first post-Undo lookup was interrupted. This verifies revision coverage at cutover. It excludes unlinked sources and does not guarantee correct answers. The Adventure check still missed a location.

**Original scope.** The [retrieval decision](../Design/DECISION-action-and-retrieval.md#saved-document-search-through-core) governs the change. Prior measurements, creative regressions and release holds remain in force. Keep prompt and model experiments separate.

**Before cutover.** The signed-in Elderwyld audit (#9758–60) found nine current matches across 80 Pages. Two had only whole-document references. Seven had 218 passage references in total, all with coverage gaps and one with a type or authority mismatch. The remaining 71 had no current link. Another 105 Core sources had no Page link. A missing link alone cannot establish whether Core holds the same text elsewhere.

**Benchmark differences.** Quick contains 51 restored Pages and four reconstructions, including one partial document. Comparing titles against the hosted inventory left 26 hosted Pages missing locally and one local-only document. Of the 54 shared titles, two differed in revision number. The other 52 still need digest and origin checks. Keep these local results separate from production comparisons.

**Save authority.** App 0304 records publication separately from withdrawal (#9834). Ordinary Pages use the saved source fence (#9835). Build recap support follows current Page access (#9838). For a committed campaign and session, the publisher uses the existing recap command and records `committed_page` as its authority. Only that worker can automatically resume its own exact operation. Unsettled manual commands require their original recovery path. A receipt without complete passage coverage leaves the save pending. Deploy readers for this authority before activating writes and recover forward after activation. Background publication and first-question recovery remain pending.

**Isolated backfill evidence.** With #9844 and the queue processor, the existing Elderwyld Quick restores produced 715 passage references for 55 Pages in 17.188 s and 713 for 54 Pages in 16.757 s. Unchanged rechecks took 9.85 and 9.69 ms. Both matched the manual source coverage audit including its two whitespace gaps. No provider calls. These are single local measurements of the restored subset. Reconciliation by hosted digest, worker activation, ordinary retrieval cutover and signed-in workflow verification remain open.

**Passage selection.** In a same-copy check using the original Quick questions F01, R07, X01 and X04, six of seven expected excerpts reopened before the ordering fix and seven afterward. Core ranked the missing X04 passage second. Buddy preferred shorter passages from that source until the stronger one no longer fit. #9892 preserves the ranked choice when it covers more query terms at equal admitted counts by priority. The isolated integration used pending Core and Buddy changes. This measures retrieval only. X01's two excerpts ranked 29th and 14th, so verify both actually reach the writer.

**Recap publication.** When one passage takes more than half the source allowance and exceeds the paragraph group target, new publications can group its sentences within the same section. Keep the original ranges if splitting would displace primary passages at the publication limit. Reopen earlier citations using their stored spans. For pending recaps with a complete original publication and matching substantive extent, the worker registers missing primary passages as Core context on the same revision. Before acknowledging work it checks the exact ranges, hashes, evidence role and planning annotation. A lost acknowledgement leaves work pending for readback. App 0305 clears current search acknowledgements for active bound recaps once. App 0303 upgrades already queue saved Pages through 0304. Drain older workers before upgrade and use forward recovery. Older sources lacking a complete coverage declaration or compatible extent require separate reconciliation.

On two independent 55-Page restores, this change in the isolated integration recovered three more expected excerpts across X07 and X09 with no losses. Coverage rose from 42 to 45 of 49 excerpts and from 25 to 26 complete sets across 30 Remember questions. Each restore reopened all 939 selected passages exactly. X03, X05, X06 and X09 still lacked evidence. These results include pending Core and Buddy changes and measure retrieval only.

### Delivery sequence and proof

Original Core acceptance plan. The cutover record above establishes the production coverage observed. Other Worlds and unverified document kinds do not inherit that result.

1. **Reconcile coverage.** Inventory every document kind and save path against authorized Core origins, exact revisions, digests, searchable spans and terms. Include import, manual editing, conversation tools, session prep, typed recaps, Undo, restoration and legacy material. Enumerate structured and non-text documents explicitly. Define their searchable text and metadata without inventing content. Report missing, generic-only, stale, pending, duplicate and incomplete coverage separately. Measure the actual hosted inventory read-only and reproduce it in isolated Elderwyld copies. Quick 143 restored App pages but seeded Core with only a preparation document. Preserve that baseline as a saved-only condition.
2. **Prove retrieval before changing routing.** Use the existing native source admission, recap geometry, authorized term search and exact passage opening. Publish the same committed Elderwyld revisions without semantic extraction. Start with the original Lysandra question. Show whether both Session 22 and 25 passages are found without answer hints. Check Ephanna, a plain unprocessed page and a genuine miss. Record coverage, ranks, bytes and the first failure. Resolve any missing Core capability in its own reviewed change. Do not expand the product with another search implementation.
3. **Connect every save and migrate history.** Durably register search work with the commit. Make the first authorized lookup resolve the current revision. Prove idempotent recovery after failure, retries, racing edits, metadata changes, deletion, withdrawal and access loss. Backfill all Worlds with resumable checkpoints and reconciliation against concurrent edits. Separate indexing from Graph jobs and GM approval. No silent exceptions for size or missing metadata. A pending or unsupported revision is an open delivery gap.
4. **Switch consumers and retire the bypass.** Route corpus catalog queries and saved document facts through Core across Home, Build, Adventure including Play, Graph, Players and Combat. Use shared passage admission for every model and round. Remove alternate factual page discovery, App paragraph scans, whole-page review and writer forwarding, and any fallback on misses. Retain editor access, explicit document operations, picker navigation and exact historical reopening. Prove that unavailable Core cannot trigger an App scan. Add architectural regression checks on actual offers, read ranges and serialized provider requests.
5. **Qualify and ship.** Run existing Quick then the expanded Remember and Right Action cases plus existing creative, attribution and authoring controls against matched current production. Compare accuracy, citation support, median and p95 first-visible and completion latency, tokens, bytes, cost, save latency and time to searchability. Record any regression and its disposition separately. Verify a signed-in save → immediate question → correction → follow-up → Undo across surfaces with processing off. Verify no semantic Graph effects, missing current revisions, unauthorized reads or redundant retrieval. Reconcile all Worlds and document recovery with compatible readers before closing.

Keep the [prepared roster](#remember-and-the-prepared-roster) and claim-support failures as independent regression checks. A correct answer from an unintended full-document read fails delivery.

## Remember and the prepared roster

**Released · [#9603](https://github.com/Drakosfire/DungeonMindBuddy/pull/9603) and [#9604](https://github.com/Drakosfire/DungeonMindBuddy/pull/9604).** [Activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52148904993) succeeded at `3b54f4f0a6c`. Jev keeps the explicit plan and play descriptions. The new roster choice describes prepared options and reserves and points to review evidence for actual play. Retain compatible readers after new writes. Earlier held comparisons below remain historical.

[Comparison 531](https://github.com/Drakosfire/DungeonOverMind/pull/531) ran 79 turns per build on isolated populated Elderwyld copies with reconstructed sessions. Two blind graders saw opposite orders. A split earned no credit. All 158 answers saved, matched SQL and reopened. Compare the two builds within this study only. The later Core and WorldKeeper pins in the release passed separate mounted checks on main (33) and serving (31).

| Measure | Serving 6987c384191 | Candidate 56cc2d8cc1e |
|---|---:|---:|
| Agreement | 55/79 | 66/79 |
| Creative and action | 18/20 | 18/20 |
| Plan / prepared / played / reuse, each of 10 | 10 / 3 / 10 / 1 | 10 / 10 / 10 / 3 |
| Fresh across nine origins + three controls | 4 + 2 | 6 + 2 |
| Attribution / implicit creativity | 4/4 and 3/3 | 4/4 and 3/3 |
| First visible text median / p95 | 2.852 / 4.818 s | 2.954 / 5.161 s |
| Saved frame median / p95 | 3.558 / 5.543 s | 3.690 / 5.526 s |
| Browser completion median / p95 | 3.838 / 5.868 s | 3.861 / 5.870 s |
| Roster first text median / p95 | 2.878 / 3.293 s | 2.369 / 3.108 s |
| Roster saved frame median / p95 | 3.369 / 4.218 s | 2.636 / 3.396 s |
| Roster browser completion median / p95 | 3.832 / 4.332 s | 2.831 / 3.832 s |
| Calls, input and output tokens | 372, 1,321,043, 264,296 | 374, 1,309,354, 261,555 |
| Jev gateway + estimated Luna fast USD | 0.109483 | 0.108625 |

All 20 roster requests chose Remember → read_source. Production excluded the roster twice on each miss. It included it on Adventure Prep, Players and Ingest. The candidate included it on the first ballot across those origins plus Home, Build, Adventure Run, Graph, Combat Tracker, Statblock and the Build continuation. Each writer received all five entries and each saved citation matched the exact passage hash. Both builds produced chat drafts on B02 and a Plan proposal on B10. No roster effect occurred.

**Remaining losses.** The candidate assumed a player decision on A09, lost Home fresh recall when the session notes vote fell from 58% to 38%, and dropped uncertainty on Ingest reuse. Both builds missed tied dates. Investigate those independently. The aggregate criteria passed. Keep the scope to this roster change. Preserve receipt `dea29e4a4d48bccd5afed078` and private trace pairs. The 746 requests matched original wires. On 56 streams the outer capture ended earlier than the export. Full response usage agreed with the trace. Preserve interruption flags, citation loading and rendered Markdown differences separately from delivery.

**Signed-in verification.** In an isolated Adventure, prepare three combatants of two kinds and end play with a different threat recorded in closing reflections. On the shipped release, Home returned the exact prepared counts and then only the played threat. The first citation opened the three roster entries. Both replies survived reload and the second citation opened the original reflection. Both first attempts showed Remember → Read source. The first trace included the new choice description. Retain the private traces for review. This smoke check is separate from Elderwyld grading.

**Routing evidence.** [Right Action 533](https://github.com/Drakosfire/DungeonOverMind/pull/533) verified all 52 historical Domain inputs and 44 retained Actions byte for byte. Both builds produced identical packets under the original capabilities. Eight changed Actions passed 8/8 again. Their median/p95 rose from 173/205 to 199/266 ms, gateway USD from 0.000439 to 0.000468. Reconstructed accuracy remains 50/52. This cannot establish argument accuracy or user-visible latency. See the [catalog comparison](#catalog-execution) for end-to-end evidence. Flash remains experimental.

**First acceptance journey.** Ask which enemies were prepared for the encounter and how many of each. From every existing Elderwyld R02 origin, Buddy should read the authorized preparation record and cite the exact composition. A catalog of available creatures cannot answer who was placed in an encounter. Keep the plan, prepared roster and events during play distinct. Use a recap for what happened when it supplies that evidence. Never infer participation from preparation.

[Comparison 488](https://github.com/Drakosfire/DungeonOverMind/pull/488) used isolated Elderwyld copies with reconstructed sessions and no saved statblock inventory. All 30 R02 positions chose Remember. The first observed divergence was Action across nine entry surfaces and a cross-surface case. Production chose read_source ten times. Both B8 builds chose search_inventory ten times. An empty catalog answered the wrong question. Inspect the three production misses separately before treating routing as sufficient.

| Historical build | R02 | Fresh recall | Attribution | Overall | Completion median / p95 | Estimated USD |
| --- | --- | --- | --- | --- | --- | --- |
| Production 0a31d12ae58 | 7/10 | 5/12 | 4/4 | 56/79 | 3.837 / 5.344 s | 0.11611 |
| B8 b08e289909a | 0/10 | 12/12 | 4/4 | 55/79 | 3.834 / 6.873 s | 0.27616 |
| Scoped B8 cd050f3d7d6 | 0/10 | 12/12 | 2/4 | 55/79 | 4.376 / 7.346 s | 0.07587 |

Timing and cost cover each full 79-turn build. These historical results cannot isolate a model or naming effect. Keep [draft #9447](https://github.com/Drakosfire/DungeonMindBuddy/pull/9447) as experimental evidence. Main and serving [#9671](https://github.com/Drakosfire/DungeonMindBuddy/pull/9671) use [the catalog contract](../Design/DESIGN-jev-first-pi.md#model-facing-action-names). Jev selects Find or List. A typed argument request resolves the query. Buddy runs `search_corpus_catalog` and presents the answer. The old Flash ballot used that name for a different decision. Port neither that ballot nor its historical retrieval code into the live opening. The [catalog delivery comparison](#catalog-routing-and-ambiguous-references) supersedes the old rollout plan.

### World recap evidence after catalog delivery

**Hold [#9676](https://github.com/Drakosfire/DungeonMindBuddy/pull/9676) and [#9677](https://github.com/Drakosfire/DungeonMindBuddy/pull/9677).** [Comparison 593](https://github.com/Drakosfire/DungeonOverMind/pull/593) used 79 original positions per build on isolated populated Elderwyld copies. The fresh cases have nine origins and three separate controls. Two blinded readers graded each answer in opposite orders. Seven control and four candidate disagreements received no credit.

| Measure | Serving 05ebeb7e873 | Recap authority a2bbffca6e3 |
|---|---:|---:|
| Agreed answers | 58/79 | 67/79 |
| Creative and action | 16/20 | 19/20 |
| Planned / prepared / played / reuse, each of ten | 10 / 10 / 10 / 1 | 10 / 10 / 10 / 1 |
| Fresh + controls | 3 + 3 | 8 + 3 |
| Attribution / implicit creativity | 2/4 and 3/3 | 3/4 and 3/3 |
| First visible ms median / p95 | 2965 / 4675 | 3016 / 4387 |
| Saved acknowledgement ms median / p95 | 3931 / 5666 | 3581 / 5507 |
| Browser completion ms median / p95 | 4342 / 5872 | 3864 / 5845 |
| Calls · input / output tokens | 380 · 1375179 / 274945 | 367 · 1753383 / 260598 |
| Jev gateway plus estimated Luna fast USD | 0.121475 | 0.182108 |

The candidate supplied 28 authored pages on A04 against one on serving. Both answers passed. Luna input across the suite rose from 246,387 to 488,554 tokens. Apply the [passage rule](../Design/DECISION-action-and-retrieval.md#retrieve-passages-never-whole-recaps) at discovery, review and writing. Assess [#9681](https://github.com/Drakosfire/DungeonMindBuddy/pull/9681) separately under [597](https://github.com/Drakosfire/DungeonOverMind/pull/597).

In eight candidate R04 turns the writer received the original plan, roster, play note and designated recap together. Only one passed. Require answers to separate confirmed play, uncertain prior use and ideas for next time. More retrieval alone cannot account for the seven failures with evidence present.

All 158 saved answers matched SQL and reopened. Immediate and reopened text matched literally on 70/79 and 71/79. Preserve source loading, citation controls and Markdown differences in the private display record. The two observed attachment families per arm were B02 chat drafts and B10 authoring suggestion. Neither demonstrates applying a document edit. All 747 exported request bodies matched the independent captures. For 59 streamed replies the outer recording ended at a prefix. Preserve the 156 interrupted trace flags separately from completed turn status.

### Scoped passage results and remaining attribution work

**Hold [#9681](https://github.com/Drakosfire/DungeonMindBuddy/pull/9681).** [597](https://github.com/Drakosfire/DungeonOverMind/pull/597) compared serving `05ebeb7e873` with `d6e87baa2ac` on 79 isolated Elderwyld turns each. Two independent readers had to agree. Eleven serving and four candidate splits received no credit.

| Measure | Serving | Scoped |
|---|---:|---:|
| Agreement | 56/79 | 58/79 |
| Creative A and B | 18/20 | 13/20 |
| Recall | 34/52 | 39/52 |
| Plan / prepared / played / reuse, each of 10 | 10 / 10 / 9 / 1 | 10 / 10 / 8 / 0 |
| Fresh / controls | 2/9 and 2/3 | 8/9 and 3/3 |
| Attribution / implicit creativity | 1/4 and 3/3 | 3/4 and 3/3 |
| First visible median / p95 | 2.548 / 4.794 s | 2.838 / 4.817 s |
| Durable median / p95 | 3.515 / 5.590 s | 3.602 / 5.639 s |
| Calls / Luna input tokens | 364 / 225,780 | 374 / 204,952 |
| Total input / output tokens | 1,257,661 / 250,825 | 665,662 / 88,347 |
| Gateway plus estimated writer USD | 0.108608 | 0.080104 |

All 20 roster questions reached Remember → read_source and cited the exact prepared roster. The scoped build lost player control of timing in A08 and carried that error forward. [Make and Graph](../Reports/REPORT-domain-action-audit.md#make-and-graph-scope-after-passage-testing) tracks B01 separately. Both arms created chat drafts and an authoring suggestion. All 158 saved outcomes matched SQL and reopened. Rendered text matched across reload in 68 and 69 cases respectively. Preserve differences involving citation controls and source loading. All 738 request captures matched. The outer recorder ended at a strict prefix for 60 responses. Private trace exports retain the gap flags.

**R04 writer diagnostics.** Nine scoped histories had the plan, roster and play account. Graph had no comparable session records and remains a separate failure. Each study used 18 tool-free Luna calls, identical histories within each pair, independent blind grading and no delivery credit. The first grading packets omitted native excerpt mappings. Fresh readers reviewed all 36 retained answers in opposite orders with all three input frames. Original grades remain separate.

| Comparison | Both readers passed | First prose median / p95 | Completion median / p95 | Input / output | Estimated USD |
|---|---:|---:|---:|---:|---:|
| [603](https://github.com/Drakosfire/DungeonOverMind/pull/603) scoped | 0/9 | 1.425 / 1.860 s | 2.145 / 3.507 s | 31,766 / 3,523 | 0.00837 |
| 603 plus main comparison guidance | 2/9 | 1.395 / 2.404 s | 2.256 / 3.579 s | 32,738 / 3,865 | 0.01012 |
| [604](https://github.com/Drakosfire/DungeonOverMind/pull/604) main guidance again | 0/9 | 1.367 / 2.198 s | 2.414 / 3.466 s | 32,738 / 3,730 | 0.00439 |
| 604 ground each recommendation in its history | 4/9 | 1.865 / 2.235 s | 3.128 / 3.885 s | 32,873 / 4,685 | 0.01096 |

Neither instruction met 8/9. Same-input main scores varied across runs. Estimates use reported cache hits and fast rates without a separate cache write adjustment. The 604 control had 32,711 cached tokens versus 1,654. Do not attribute the price difference to wording alone.

**Claim support regression.** In four revised failures the chosen handle did not support the claimed event, even when evidence existed elsewhere. One other answer split. Distinguish intent, preparation and observed events at claim selection. Check support against each selected passage, preserve exact quote reproduction and keep conditional advice separate. Do not expand the page set to repair citation selection.

### Roster comparison on populated copies

[Comparison 515](https://github.com/Drakosfire/DungeonOverMind/pull/515) used isolated Elderwyld copies with restored pages, reconstructed sessions and a simulated hosted GM. Both builds ran Jev 1.14.0 for Domain and Action and Luna for answers. Preserve private artifacts under receipt `f44a3dc8f7a7f2e2db0a1fd1`.

**Hold [#9575](https://github.com/Drakosfire/DungeonMindBuddy/pull/9575).** All 20 roster questions chose Remember → read_source. On eight misses the older build excluded the offered roster twice and supplied the plan without the roster. Only Build and Statblock selected it there. The candidate selected the roster on the first ballot every time, supplied it to the writer and cited it in the answer. Main already includes [#8512](https://github.com/Drakosfire/DungeonMindBuddy/pull/8512) with different source descriptions. Passage selection occurs later. The comparison cannot isolate either change.

The [isolated comparison](#isolated-session-description-comparison) tested the existing session descriptions on the serving branch. Preserve fresh recall and attribution, check played corrections and measure the cost of additional reads. [Experiment 512](https://github.com/Drakosfire/DungeonOverMind/pull/512) lost a planned-source selection on Adventure Prep and remains held.

| Measure | Production build 6644bd2 | Candidate bebdf72 |
|---|---:|---:|
| Agreement passes | 51/79 | 68/79 |
| Paired creative and action cases | 18/20 | 18/20 |
| Recall | 27/52 | 43/52 |
| Fresh recall and controls | 5/12 | 12/12 |
| Planned threats | 10/10 | 10/10 |
| Prepared roster | 2/10 | 10/10 |
| Played events after correction | 10/10 | 8/10 |
| Reuse with uncertainty about prior use | 0/10 | 3/10 |
| Attribution | 3/4 | 4/4 |
| Implicit creativity | 3/3 | 3/3 |
| Sent / saved / SQL and reload observed | 79 / 79 / 79 | 78 / 77 / 75 |
| First prose median / p95 | 2.863 / 5.036 s | 3.071 / 6.011 s |
| Completed display median / p95 | 3.834 / 6.347 s | 3.868 / 6.871 s |
| Roster first prose median / p95 | 2.726 / 3.134 s | 2.525 / 2.753 s |
| Roster completed median / p95 | 3.577 / 3.838 s | 2.829 / 3.332 s |
| Provider calls (Jev + Luna) | 267 + 101 | 301 + 109 |
| Input / output tokens | 1,300,460 / 255,778 | 1,792,089 / 288,564 |
| Luna inputs | 256,959 | 396,788 |
| Estimated USD | 0.11874 | 0.16136 |
| Roster estimated USD | 0.01811 | 0.01839 |

The 40 paired positions ran first. Candidate supplemental groups preceded control supplemental groups, so latency can include timing effects. Times cover saved answers, with terminal display as the browser completion measure. SQL was verified after the conversation, without a separate commit clock. Costs combine Jev gateway prices and Luna rate estimates. Where stream endings were incomplete (31 control, 28 candidate), trace counts were priced without cache adjustments. Two readers graded opposite orders. Two control splits and one candidate split receive no credit. Both arms returned chat drafts on B02 and a plan suggestion on B10.

**Home failure.** After the saved roster reply, the next question about actual play ended in a 503. The last successful provider response requested another read with a trailing space. The prior validator rejected that exact argument offline. #9579 accepted it unchanged. No live retry. The following question was unsent. The earlier two answers in that group lack final reload verification. Combat Tracker also missed the played-event question. A correct roster does not establish participation.

**Display checks.** Immediate and reloaded prose matched saved text under the existing citation-marker check on 72 control and 68 candidate positions. Seven per arm need further reconciliation. In 47 and 49 respectively the reload snapshot still showed Loading sources. Roster prose matched for all 10 observed control and 9 observed candidate reloads. Citation loading completion is unverified there. Scores above are answer judgments, separate from delivery.


### Isolated session description comparison

**Hold [#9585](https://github.com/Drakosfire/DungeonMindBuddy/pull/9585).** The descriptions fixed all six roster misses. Actual-play delivery fell by one. Protect that distinction and check the shared [native response fix](https://github.com/Drakosfire/DungeonMindBuddy/pull/9591) independently before another release assessment. Fresh recall still trails the prior 12/12 and reuse still lacks explicit uncertainty. Keep Flash and the broader passage change separate.

The [first receipt](https://github.com/Drakosfire/DungeonOverMind/pull/517) stopped at initial navigation with 30 saved answers. The [continuation](https://github.com/Drakosfire/DungeonOverMind/pull/518) excluded those positions. No repeat. This diagnostic spans both receipts and gives no qualification credit. Two independent readers graded opposite orders. Disagreements and missing answers earn no credit.

| Elderwyld measure | Serving 1aa567301ce | Port bc7da4fd7ee |
|---|---:|---:|
| Agreement | 54/79 | 62/79 |
| Creative and action | 17/20 | 19/20 |
| Planned, prepared, played, reuse (each /10) | 10, 4, 10, 1 | 10, 10, 9, 0 |
| Fresh recall and controls | 6/12 | 7/12 |
| Attribution | 3/4 | 4/4 |
| Implicit creativity | 3/3 | 3/3 |
| Sent / saved / checked against SQL | 79 / 79 / 79 | 78 / 77 / 75 |
| All calls, input and output tokens | 373, 1,323,655, 261,663 | 360, 1,266,297, 250,622 |
| Estimated USD including failure | 0.11172 | 0.11509 |
| Same 77 saved positions, first prose median / p95 | 2.860 / 5.051 s | 2.808 / 4.678 s |
| Same 77, saved response frame median / p95 | 3.677 / 5.622 s | 3.529 / 5.356 s |
| Same 77, browser completion median / p95 | 3.837 / 5.872 s | 3.839 / 5.373 s |
| Same 77, calls / tokens / estimated USD | 361 / 1,525,867 / 0.10667 | 356 / 1,500,282 / 0.11371 |
| Roster first prose median / p95 | 2.625 / 3.200 s | 2.531 / 3.012 s |
| Roster saved response frame median / p95 | 3.278 / 3.798 s | 2.817 / 3.394 s |
| Roster calls / estimated USD | 50 / 0.01803 | 50 / 0.01743 |

All 20 R02 traces chose Remember → read_source. Home, Build, Adventure Run, Graph, Players and Combat Tracker first diverged on roster inclusion. Serving excluded it twice on each. Adventure Prep, Ingest, Statblock and the transfer to Build succeeded on both. The port included preparation on the first ballot everywhere (0.97–0.99). Actual writer passages, citations and grades agreed on all twenty. Never infer participation from this read.

Adventure Prep R03 failed during evidence review. The provider sent explicit commentary and a single function call. GenerationEngine rejected the pair. The subsequent R04 was unsent. The first two answers in that group have exports but no final SQL or reload proof. Other immediate versus reload differences occurred during citation loading. Both arms produced draft and proposal attachments in B02 and B10. No actual roster change was requested.

The saved frame bounds persistence without measuring the commit clock. Prices use gateway costs and Luna rate estimates with trace usage where stream tails were incomplete. Private traces cover 156 answers with 729 matching request bodies and 669 byte-matched responses. Preserve the interrupted exchange separately.

### Session selection after the delivery repair

[GenerationEngine #49](https://github.com/Drakosfire/GenerationEngine/pull/49) accepts explicit commentary before one validated tool call. The original failure passed offline replay. Buddy served it through [#9593](https://github.com/Drakosfire/DungeonMindBuddy/pull/9593). Signed-in Home reopened the saved answer and preparation passage in a test World. This did not demonstrate that the hosted reply included commentary.

**Hold [#9597](https://github.com/Drakosfire/DungeonMindBuddy/pull/9597).** [Registration #525](https://github.com/Drakosfire/DungeonOverMind/pull/525) compared isolated Elderwyld copies from serving 1afafd52fa2 and port 02c4bcb726e. Both had the decoder fix. The subsequent Graph refresh is outside the pair. Independent readers graded opposite orders. Disagreement and missing evidence received no credit. All 158 Sends ran once. Receipt 3b5ae0e30120813c318684d7 remains separate from #517 and #518.

| Measure | Serving | Port |
|---|---:|---:|
| Agreement | 58/79 | 62/79 |
| Creative and contrast | 19/20 | 18/20 |
| Plan, roster, played, reuse (each /10) | 10, 3, 10, 3 | 10, 10, 10, 2 |
| Fresh recall and controls | 7/12 | 5/12 |
| Attribution | 3/4 | 4/4 |
| Implicit creativity | 3/3 | 3/3 |
| Visible median / p95, ms | 2891 / 4874 | 2680 / 4575 |
| Saved frame median / p95, ms | 3485 / 5641 | 3198 / 5406 |
| Completed display median / p95, ms | 3830 / 5864 | 3364 / 5845 |
| Roster visible median / p95, ms | 2799.5 / 2937 | 2416.5 / 2704 |
| Roster saved frame median / p95, ms | 3389.5 / 3709 | 2702.5 / 2988 |
| Calls, input and output tokens | 376, 1336104, 264672 | 366, 1298802, 256714 |
| Estimated USD | 0.113688 | 0.115788 |

All roster positions used Remember → read_source. Seven controls rejected the roster twice. Home, Adventure Prep and Combat Tracker included it. The port included it first on all ten (0.95–0.99), with the actual roster in the writer and cited in the answer. On fresh recall the port lost Build, Adventure Prep and Players. Jev excluded session notes twice on each and the writer lacked the played fact. Adventure Run gained a pass. Test roster wording alone while retaining serving descriptions of play and plans. Require preserved fresh recall, attribution and played corrections.

Both arms returned chat drafts and a plan proposal at B02 and B10. A10 omitted settled constraints despite receiving the messages. Creative answers already diverged on identical A01 requests. The Adventure Prep correction completed without commentary. Chromium lost the Combat Tracker R04 trace fetch after delivery on a network change. Its saved frame and usage remain. Four candidate SQL and reload checks are missing. Immediate and reloaded strings matched on 70/79 and 68/75 observed positions. Citation loading explains some differences. Private exports covered 157 turns and 737 matched requests. Only 682 responses matched byte for byte. Saved-frame time bounds persistence. Costs include gateway charges and estimated writer usage.

### Catalog execution

[Main #9598](https://github.com/Drakosfire/DungeonMindBuddy/pull/9598) and [serving #9605](https://github.com/Drakosfire/DungeonMindBuddy/pull/9605) preserve Jev Domain → Find or List. Luna resolves the record types and literal terms. Buddy searches the authorized catalog and renders counts and names. [The naming rule](../Design/DESIGN-jev-first-pi.md#model-facing-action-names) also applies to future tools. The Flash branch in #9447 remains experimental.

[Right Action #539](https://github.com/Drakosfire/DungeonOverMind/pull/539) ran 20 existing Elderwyld catalog questions per build. Compare serving `bb1f59f02c5` with its #9605 integration `b983c0103ad`. Isolated restores used the same retained catalog snapshot, controlled conversation prefix and simulated signed-in GM. Live models handled the measured Send. Keep these cases separate from the 52 routing checks. Neither snapshot timing nor simulated permissions establishes hosted storage performance or access.

| Measure | Serving | Typed |
|---|---:|---:|
| Independent answer agreement on a pass | 17/20 | 18/20 |
| Strict Find versus List | 19/20 | 19/20 |
| First text median / p95 ms | 1311.5 / 2148 | 1801 / 2080 |
| Saved acknowledgment median / p95 ms | 1671.5 / 2539 | 1821.5 / 2099 |
| Browser completion median / p95 ms | 1853 / 2857 | 1852 / 2355 |
| Calls | 60 | 60 |
| Input / output tokens | 196970 / 7882 | 163691 / 5869 |
| Jev gateway USD | 0.005013 | 0.005013 |
| Luna estimated USD | 0.022528 | 0.012194 |
| Total estimated USD | 0.027540 | 0.017207 |
| Estimated USD per Send median / p95 | 0.001321 / 0.001503 | 0.000857 / 0.000887 |

The 20 paired Domain and Action requests matched byte for byte. Both builds chose Find on 44 where List was expected. Both answers covered the requested records. Two independent readers agreed on all 40 grades. SQL matched saved messages. All 40 displayed replies matched after reload. Markdown list and bold formatting explain the 19 raw text differences. No observed page or draft changes or action attachments. All 120 live calls matched exported requests and responses.

**Decision.** [Promote the typed execution change](https://github.com/Drakosfire/DungeonMindBuddy/pull/9605#issuecomment-8127544508). It fixed the omission in 40 and duplicate in 47. The tradeoffs are slower median first text, slower median save and a new failure in 30. Preserve the original hold on Flash. After new typed results, keep compatible readers and recover forward.

**[Production verification](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52153440674).** Serving `b06b48e158a` differs from the measured candidate only in Core and WorldKeeper pins. Eight catalog and six mounted checks passed on that serving preview. In an isolated signed-in World, Home listed seven page titles, then filtered them to two and found a named page. All three replies survived reload. The open client initially failed to load Trace Explorer. After reload, each first attempt showed Remember, List or Find, one Luna call, Buddy `search_corpus_catalog` and the saved answer.

#### Nonblank terms and unfiltered counts

[Wording experiment #540](https://github.com/Drakosfire/DungeonOverMind/pull/540) stopped after 14 completed answers. The fifteenth submission returned a blank string inside the terms array. The provider schema permitted it, the application rejected it and delivery stopped before a catalog read. Keep the 503 and the 25 unsent positions separate. A literal phrase also missed intervening words in titles. [#9620](https://github.com/Drakosfire/DungeonMindBuddy/pull/9620) closed without merging.

[Schema comparison #542](https://github.com/Drakosfire/DungeonOverMind/pull/542) used the original serving instructions in both builds on the same 20 Elderwyld Right Action cases. Compare `b06b48e158a` with `d63ade37f94`. Independent readers agreed on all 40 answers. Domain and Action request bytes and selected votes matched across pairs. Only the nonblank item constraint changed in the resolver requests. All 120 calls matched the trace exports. SQL and reopened replies agreed after Markdown rendering. No page or draft mutations or effect attachments were observed.

| Measure | Serving reference | Schema change |
|---|---:|---:|
| Correct answers | 19/20 | 19/20 |
| Visible median / p95 ms | 1790 / 2320 | 1776 / 2390 |
| Save acknowledgment median / p95 ms | 1809.5 / 2342 | 1795.5 / 2409 |
| Display complete median / p95 ms | 1854.5 / 2356 | 1852.5 / 2823 |
| Calls | 60 | 60 |
| Input / output tokens | 163691 / 6027 | 163691 / 6094 |
| Gateway plus estimated USD | 0.010243 | 0.010803 |

[Promote the schema repair](https://github.com/Drakosfire/DungeonMindBuddy/pull/9622) to keep malformed items out of the provider response. Preserve the empty array for unfiltered List and unresolved Find. Both builds returned the correct unfiltered count in 35. The cost difference includes lower cache reuse. No accuracy or latency improvement established. Both missed 36 by searching two competing referents without asking which one. The candidate also narrowed to statblocks. Keep ambiguity, correction precedence and robustness to words between qualifiers open.

[Serving #9628](https://github.com/Drakosfire/DungeonMindBuddy/pull/9628) shipped with #9625 in [one ordered release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52158730500). The parent-only publication stopped before activation when the branch advanced. The integrated tree differed from the benchmark candidate only in Core and WorldKeeper pins. Eight focused and six mounted checks passed on the merged tree. Signed-in Home in an isolated World returned the only saved statblock for an unfiltered count and a filtered follow-up. Both replies survived reload. First attempts showed Remember → List and Remember → Find, one Luna call each and Buddy catalog execution. Trace windows measured 2.6 and 1.8 seconds. The copied follow-up request included the nonblank item constraint.



**Open work.** In 30 an empty filter returned every title for a category request. In 36 neither answer clarified competing referents. The typed resolver treated both possible objects as spelling alternatives. Distinguish a requested complete list, a constrained search and an unresolved reference in argument binding. Preserve dialogue corrections and genuine alternative spellings. Recheck the existing contrasts and both latency tails. Keep corpus contents and played events on scoped source reads.

#### Catalog routing and ambiguous references

[Serving port #9671](https://github.com/Drakosfire/DungeonMindBuddy/pull/9671) combines #9667, #9662 and #9670. Jev distinguishes finding a saved item from operating the game. The typed resolver can leave a singular target unresolved. Buddy executes the authorized catalog operation outside the shared scheduler and renders the matches. A title match alone establishes nothing about page contents, participation or prepared rosters.

[Registration #587](https://github.com/Drakosfire/DungeonOverMind/pull/587), receipt 70a68f33e882faa4269bcdef, compared serving f9a3abb21fc with 68ca7d0f7ab on isolated Elderwyld copies. Twenty matched Right Action catalog questions per build used simulated prior exchanges. Earlier stopped #577 remains separate. Both blind readers agreed on every answer.

| Measure | Serving | Integrated |
|---|---:|---:|
| Correct catalog routes | 19/20 | 20/20 |
| Correct answers | 18/20 | 20/20 |
| First text ms median / p95 | 1750 / 2613 | 1853 / 2748 |
| Saved acknowledgement ms median / p95 | 1770 / 2633 | 1872.5 / 2768 |
| Completion ms median / p95 | 1853 / 2829 | 2326 / 2856 |
| Calls and input / output tokens | 62 · 188849 / 10141 | 60 · 166941 / 6061 |
| USD gateway plus estimated writer | 0.017409 | 0.016201 |

36 diverged at typed arguments. The candidate asked for clarification without catalog access. 43 diverged at Domain. Run → Read source returned a passing mention. Remember → Find returned the requested sheet title. First text improved by 940 ms there but slowed by 2053 ms on 28. Accept the measured latency tradeoff for two gains and no lost passes. All displays persisted across reload. Control 43 displayed one additional numeral versus stored prose. No observed action effects. The private paired explorer retains all forty traces. Recall and cross-domain acceptance remain separate.

## Graph creation and connection

[Current disposition of all 17 downstream decisions](../Reports/REPORT-domain-action-audit.md#current-disposition-after-graph-integration) · [Domain wording](https://github.com/Drakosfire/DungeonMindBuddy/pull/9643) · [Alliance evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/9650) · [Serving port](https://github.com/Drakosfire/DungeonMindBuddy/pull/9656)

The signed-in standalone request and its correction both selected Run → Graph Connect. The [wording comparison](https://github.com/Drakosfire/DungeonOverMind/pull/560) improved delivery from 3/7 to 6/7. In the remaining case both arms selected the exact directed alliance but rejected the GM’s noun. Replaying three identical serving requests with the validator change saved the verified edge. The original scores stand.

The [combined comparison](https://github.com/Drakosfire/DungeonOverMind/pull/567) used restored Elderwyld documents and two seeded Graph people in independent copies. Both reviewers agreed on every outcome. Cases 2, 6 and 7 recovered standalone creation. Case 4 connected existing people. No losses or unexpected effects. The correction prefix reproduced the original dialogue without a pending operation. All replies matched after reload. No hosted credit.

| Measure | Serving 8b091dc59c0 | Combined 86811651b50 |
|---|---:|---:|
| Domain and Action | 4/7 | 7/7 |
| Delivered | 3/7 | 7/7 |
| First visible median / p95 ms | 2014 / 3918 | 2234 / 3420 |
| Saved terminal median / p95 ms | 2813 / 3913 | 2758 / 3598 |
| Browser completion median / p95 ms | 2850 / 4147 | 2849 / 3852 |
| Calls · input / output tokens | 22 · 14974 / 1818 | 22 · 13406 / 1960 |
| Gateway and estimated fast-tier USD | 0.001607 | 0.001504 |

The 220 ms median increase to first text includes four additional completed writes. With seven observations p95 is the maximum. Preserve the original build pins for timing. All 44 recorded calls replayed on the later dependency pins with identical requests and outcomes. After [activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52168126170) at f9a3abb21fc, the identical signed-in request from Home created one unconnected person. A Graph follow-up connected two existing people as allies. Reload confirmed six objects and five relationships. Undo restored four relationships and kept all six objects after reload. Trace windows were 7.8 s and 5.9 s respectively. Keep the new reader after a flagged write.

## Delivery order

This is the original acceptance plan. See the [delivery verdict](../Reports/REPORT-domain-action-audit.md#delivery-verdict) for results. Deliver serially against current main. Keep each behavioral change independently reviewable. Reuse [Right Action](../../evals/right-action-coverage.md) and the existing populated Elderwyld copies. Preserve recorded failures and report historical comparisons separately from fresh controls.

1. **Audit before changing behavior.** Reconcile all 17 findings with current main and the running image. For each, record the actual entry path, code owner, retained case and observed outcome. Mark it removed, justified by a tested boundary, still contradictory or missing proof. Prioritize a reproducible wrong action, lost follow-up or unintended write. Start with the difference between a raw Action vote and the effective action. Trace the first divergence before changing prompts or execution.
2. **Close downstream conflicts.** Ship one independently testable correction at a time. Bind typed arguments, target, permissions and evidence to the selected action. Ask for missing information or explain a refusal when necessary. Preserve the pending action through clarification and release it on a new topic. Recheck rows 01–07 against shipped creation, editing and Undo. Preserve the Session 32 refresh versus open creation contrast. Check Graph and Combat rows 08–10 including ambiguous sheets and cross-page follow-ups. Resolve rows 11–17 across proposals, drafts, previews, read scope, pending instructions, recovery and specialist entry paths. Retain justified safeguards with proof. A later component may resolve arguments, access or missing information but cannot silently elect a different intent.
3. **Verify all seven domains.** For Remember, Understand, Imagine, Decide, Make, Change and Run, record offered and effective actions, correct execution and restraint. Link each audit disposition to code, an existing case and a replayable private Trace Explorer export. Keep compound planning deferred.
4. **Ship and verify.** Compare with serving Buddy using matched histories, settings and World snapshots. Report first divergence, independent answer grades, unintended effects, first visible and durable latency (median and p95), calls, input/output tokens and cost including pricing gaps. Keep routing scores separate from delivered outcomes. Verify signed-in on isolated data including reload and appropriate Undo.

**Done** when each conflict is removed or justified with tested boundaries, the audit reflects the shipped behavior and the user-visible journeys pass. Record unresolved regressions and explicit release decisions. A faster wrong answer or a better aggregate cannot erase a failed action.

## Shared document targeting

**Anchored edits · input efficiency.** Keep the original Markdown and every
word and punctuation anchor. Compact only JSON separators when sending this
map to the writer. In the B05 comparison registered under OverMind #870,
the first writer input fell from 19,093 to 14,701 tokens with the same
parsed request. Seven positions passed versus three on the reference.
Four outcomes depended on one append that has varied on identical inputs.
The first edit took 2.901s versus 2.896s. The complete panel cost more
because the successful path reached the replacement writer. Treat this as
input savings only. Check the actual SDK request, saved revision and Undo
before release and verify the same workflow after activation.

**Numbered drafts.** Serving #9364 passed the twelve isolated Elderwyld
checks with one replayed Domain decision (#437). #435 stopped before the
control writer. Signed-in Build selected Change but chose a new draft
(53%) over editing (46%) and reused old wording. The later [signed-in checks](../Reports/REPORT-shared-document-targeting.md) covered amendment, movement, reload and both reversals. Keep [both draft intents](../../evals/right-action-coverage.md#existing-draft-or-new-alternative) as regression controls.

The draft_action_wording v1 candidate changes two descriptions under Change.
It keeps both choices available and preserves replay when the marker is absent.
Retain compatible readers after new writes.
[Right Action 496](https://github.com/Drakosfire/DungeonOverMind/pull/496)
passed four candidate choices. On the reconstructed amendment, Jev chose
edit_document at 99% versus 54% on the original control. Both chose a new
alternative at 98%. Insert and move retained edit_document. The two section
controls were reused. Six fresh Action calls took 158–703 ms each and used
9,865 input and 1,521 output tokens ($0.00041433). This checks choices only.
Keep the earlier signed-in failure in the historical record.

Elderwyld PAGE-EDIT-3 [comparison 423](https://github.com/Drakosfire/DungeonOverMind/pull/423) held activation. The candidate passed direct cursor insertion and preview with exact Undo. Production missed both. All four conflict cases preserved the peer edit but stopped before cursor capture. Both stale previews silently returned prose. Require explicit placement status at delivery and reload. Keep this result separate from subsequent verification.

### Delivered evidence and remaining scope

- Build [419](https://github.com/Drakosfire/DungeonOverMind/pull/419) moved the inserted encounter to the requested position. Serving Buddy appended outside the section. The positive fixture grouped the retained scaffold under Encounters. The original scaffold lacks that heading, so it remains the missing-section control.
- Adventure [421](https://github.com/Drakosfire/DungeonOverMind/pull/421) passed 12 placement checks against six passes, five failures and one unscored move on serving Buddy. The signed-in card journey verified two reversals without an intervening reload. Keep cold reload separate.
- After 423, #9289 added the stale placement notice. #9295–#9298 fixed keyboard focus transfer and showed the exact insertion point. [Production verification](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51935565741) used a disposable World. The marker and direct insertion landed before the final period, dismissal preserved the page and Undo survived reload. This checks the later release independently of the four conflict positions.

### Authored surface inventory

| Surface | Target boundary and remaining verification |
| --- | --- |
| Build pages including recaps and prep | Address document, heading path, paragraph, selection or caret. Test the original missing heading, explicit section creation, duplicate headings and repeated prose with follow-up resolution. |
| Adventure outline, cards and Markdown | Address the same saved plan across representations. Check field-level placement, sibling preservation and cold reload before reversal. |
| Play scene notes and closing reflections | Separate authored fields keyed by run and scene or review revision. Verify each field and its Undo independently. Editing text must never finish or reopen play. |
| Conversation drafts | Numbered Markdown has a draft revision. Keep draft edits distinct from applying to a page. Test sibling drafts and placement separately. |
| Combat notes | Bind prose to the owning row and field. Keep mechanics, conditions, turn order and effects under their own operations. |
| Statblocks and character sheets | Structured editors and import review own these fields. No general document target is exposed. |
| Graph, ingestion, media and party registry | Object facts, extraction decisions, assets and roster identifiers have no page coordinates. Preserve their dedicated operations. An embedded image or reference belongs to the containing document for placement. |
| Home, lookup and read-only previews | Entry points or evidence only. Resolve an explicit destination or prior edit across navigation. Never infer a writable document from the screen. |

For each pending prose field verify identity, revision, unrelated content, visible location, reload and Undo. Record each unsupported field explicitly. Keep entry-surface coverage distinct from destination coverage.

### Delivery goal

Ship one document targeting system downstream of Domain → Action. Start in Build, then use the same contract in Adventure and the remaining authored editors. From any Buddy page, a GM can tell Buddy what to change and where, refer to earlier work, inspect the result and undo it without restating the conversation or positioning a cursor first. Expand the existing Elderwyld benchmarks before changing behavior. Keep this work within 4D and 4E.

**First acceptance journey.** On an isolated Elderwyld copy, highlight a passage from the Session 32 recap. Ask “Use this as inspiration and add an encounter at the end of the Encounters section in Session 33 Prep.” Use an actual saved prep page and record its outline before the run. If absent, establish it through the existing Session 33 creation case. Verify the new encounter appears inside the section before the next peer heading. The selection, recap, unrelated sections and their references must survive unchanged. Navigate away and say “Move that above the first encounter.” Reopen in Build, reload, undo the move, then undo the insertion. Compare each saved revision with its expected state. Preserve intervening author edits.

### Contract

- Preserve the selected Domain and Action. Resolve the document, location and operation as typed arguments within that action. A missing target stays an unresolved edit. Never silently switch to discussion, creation or the last cursor.
- Capture the original World, actor, Send, document, revision, draft, selection and last meaningful caret before chat takes focus. Keep the full conversation and prior edit receipts available. Selection can supply content without authorizing replacement. An explicit destination takes precedence over incidental focus.
- Expose an authorized outline with addressable sections, blocks, cards and passages. Allow inspection of relevant content. Record identity, parent path and revision separately from display text. A model can nominate an offered identity or request a new section. The editor resolves exact coordinates. Avoid freehand model offsets and regex extraction from the request.
- Distinguish inline insertion, before or after a block, section start or end, page append, replacement, creation of a section and moving existing content. Define section end at the next heading of equal or higher rank or page end. Preserve nested content. A move binds both ends and commits once.
- Use a captured caret for “here”, a selection for “rewrite this” and a previous result for “move that”. For open-ended placement choose a sensible reversible location and show it. Never substitute an incidental caret for a missing named anchor. Ask one focused question for material ambiguity and resume the same action on the answer.
- Revalidate access, draft ownership, revision and target identity at execution. Rebase only when the original target remains demonstrably intact. Otherwise preserve work and identify the conflict. Respect explicit preview, dismissal and chat-only requests. Apply authorized reversible edits directly with Undo. Keep processing, publication and Play separate.
- Show the document and section path with Show change, Move and Undo as applicable. Trace offered targets, selected identity, evidence, resolved range, operation, actual diff, saved revision and inverse. Distinguish proposal, commit, conflict and recovery.

### Serial delivery and verification

1. **Baseline on serving Buddy.** Extend [Right Action](../../evals/right-action-coverage.md), both [PAGE-EDIT-3](../../evals/buddy_benchmark/build_page_edit.py) variants and the existing Elderwyld edit and Undo journeys. Keep original cases, denominators and historical results separate from additions. Use isolated copies of populated Elderwyld. Keep the [signed-in cursor failures](../Reports/REPORT-domain-action-audit.md#signed-in-insertion-routing) as separate regression evidence. A correct routing vote earns no delivery credit.
2. **Build targeting.** Unify [placement](../../src/application_state/agent_conversation/build_placement.py), [paragraph discovery](../../src/application_state/build_proposal/prose_catalog.py) and the [editor bridge](../../apps/live-control-ui/src/buildSurface/buildComposeBridge.ts) behind the contract. Include plain pages without processing, inline and named locations, selected context with a different destination, duplicate headings, repeated paragraphs and missing targets. Verify explicit cursor placement inside a word and preview relocation. Compare resolver choices on the same inputs before picking a model.
3. **Build delivery.** Exercise the acceptance journey, including a second tab changing the draft, navigation during generation, permission loss, interrupted acknowledgment and a repeated Send identity. Require one intended effect or a clear non-write, no duplicate or wrong-target write, reload fidelity and safe reversal. Preserve Session 32 refresh versus creation, Session 33 saved scaffold versus chat, B04 heading replacement and the existing stale-edit controls.
4. **Reuse and ship.** Map Adventure cards and fields through the same contract. Inventory remaining authored surfaces and migrate each with its own parity tests or document why it has no editable target. Verify from each conversation entry surface on desktop and narrow layouts. Ship reviewed slices and prove signed-in behavior on disposable copies. Keep live campaign content untouched.

For each slice compare against the serving revision with the same World snapshot, histories and settings. Predeclare acceptable destinations for discretionary placement and exact invariants for explicit edits. Grade content usefulness independently. Report the first divergence across Domain, Action, document, location, operation, generation, execution, display and Undo. Publish counts, unintended changes, clarifications, first visible and durable latency, calls, tokens and cost. Retain private replayable Trace Explorer packages and link redacted evidence here. Close only on verified user-visible delivery.

## First capability · Conversational documents


**Shipped regression coverage.** Preserve the [baseline and delivery evidence](../Reports/REPORT-conversation-authoring.md), including creation, named editing, immediate correction, linked results, persistent receipt Undo and browser draft recovery. The [24 connected browser journeys](../Reports/REPORT-conversation-authoring.md#connected-browser-journeys) used controlled providers. The [six distinct decision inputs](../Reports/REPORT-conversation-authoring.md#document-decisions-across-menus) cover specific requests. The two correction votes of 54% and 66% justify testing varied language. They do not estimate reliability. Reuse unchanged evidence and rerun affected paths when behavior changes.

**4D · Correction and reversal delivered on the paths below. See 4E for remaining verification.**

[Verified through #9133](../Reports/REPORT-domain-action-audit.md#recap-qualifiers-from-earlier-conversation). A named append can use the GM’s earlier campaign ID when another title occurs in the inserted paragraph. The original Elderwyld trial failed after correct routing. Replay passed and a separate signed-in test verified campaign matching and Undo.

[Single-title correction through #9137](../Reports/REPORT-domain-action-audit.md#single-named-recap-after-discussion) passed on isolated Elderwyld copies with controlled arguments. Signed-in Home → Build verified discussion, application by title and Undo using saved metadata.

1. **Delayed correction verified on a reconstructed thread.** [Serving 9027](../Reports/REPORT-conversation-authoring.md#delayed-heading-correction-on-serving-9027) carried the original correction across four discussions, preserved the body and reversed just the edit. Five original responses were replayed locally after an evaluator interruption. All 21 decisions and writer responses came from real calls. Keep first visible response and uninterrupted hosted continuity open for 4E.
2. **Separate discussion from action.** [#9031](https://github.com/Drakosfire/DungeonMindBuddy/pull/9031) and serving #9032 preserve campaign restrictions when a title in the requested insertion leads to a separate destination question. Controlled database tests covered conflicting and unrestricted follow-ups. Signed-in production refused the mismatch earlier, before that question. [Serving #9071](../Reports/REPORT-domain-action-audit.md#resuming-an-edit-with-a-title) verified a title-only answer through edit, reload and Undo in signed-in Build. [Serving checks through #9080](../Reports/REPORT-domain-action-audit.md#choosing-between-documents-and-retaining-campaign-restrictions) verified a choice between two destinations and refusal of a mismatched page after clarification. [Serving #9083](../Reports/REPORT-domain-action-audit.md#matching-recap-after-clarification) verified that a matching recap accepts the original edit after a title-only answer from Home. Undo preserved its campaign and session. [Serving #9091](../Reports/REPORT-domain-action-audit.md#titles-inside-a-literal-append) verified a two-title quoted append in one turn from active Play at 390 pixels, including independent checks on both pages and Undo from Build. [Deferred correction](../Reports/REPORT-domain-action-audit.md#deferred-correction-on-a-verified-recap) now works in signed-in Home for named and previous recaps after #9116. Build reload verified both edits and both forms of Undo. [Controlled Session 32 comparison](../Reports/REPORT-domain-action-audit.md#session-32-on-populated-elderwyld-after-9116) verified a deferred edit and exact reversal alongside 51 existing pages. Contrast “What if we cut the opening?”, “Actually, Thrin had to be pushed in”, “Show me a shorter version” and “Apply that correction to the recap”. Only the explicit edit should write.
3. **Prove reversal and recovery.** [Two successive reversals after switching recaps](../Reports/REPORT-conversation-authoring.md#same-page-undo-after-switching-recaps) passed with two fresh writers on matched retained inputs. The signed-in single-page check also restored both versions after #9035. Preserve [receipt Undo and continued editing](https://github.com/Drakosfire/DungeonMindBuddy/pull/8817). [Competing writes and revoked access](../Reports/REPORT-domain-action-audit.md#access-loss-and-intervening-writes) passed in isolated Undo tests. [Mounted Build tests](../Reports/REPORT-domain-action-audit.md#build-refresh-and-unsaved-writing) protect dirty drafts and reject stale updates across Worlds. Verify those races separately in a signed-in browser.
4. **Close delivery (4E).** Use the existing document matrix and isolated Elderwyld copies. Prioritize populated Build, active Adventure, real decision and no-action contrasts, and signed-in production verification on desktop and narrow layouts. Provisioning a safe hosted copy is a release dependency. It need not delay isolated continuity work. Preserve all release criteria below, including timing, evidence, cost and recovery. Defer unrelated entity, relationship and encounter work.

| Checkpoint | Evidence on main | Remaining gap |
| --- | --- | --- |
| 4A · [Baseline](../Reports/REPORT-conversation-authoring.md) | The retained Elderwyld request returned prose. The [World menu](../../src/application_state/agent_conversation/surface_action_catalog.py) lacked a general document write. | The historical trace lacks the exact GM request. Keep reconstructed requests separate. |
| 4B · Recovery | [Revision checks](https://github.com/Drakosfire/DungeonMindBuddy/pull/8763), [edit journal](https://github.com/Drakosfire/DungeonMindBuddy/pull/8765) and [conversation controls](https://github.com/Drakosfire/DungeonMindBuddy/pull/8767) merged. | Both repeated inverses passed after real model writes. Signed-in Build readback after reload passed for receipt and conversational reversals from Home. Verify interruptions separately. |
| 4C · Create and populate | [Saving a populated page](https://github.com/Drakosfire/DungeonMindBuddy/pull/8773), [the conversation action](https://github.com/Drakosfire/DungeonMindBuddy/pull/8776) and [campaign and duplicate choices](https://github.com/Drakosfire/DungeonMindBuddy/pull/8778) merged. | Exact text and [independent composition](../Reports/REPORT-conversation-authoring.md#independent-recap-requests) passed from workspace. Signed-in Home created a lore page and its link reopened in Build after an edit. Verify other origins and recap navigation. |
| 4D · Correct and restore | [Named and previous-result edits](https://github.com/Drakosfire/DungeonMindBuddy/pull/8783) merged. Cross-page controlled tests and isolated storage reversals passed. [Quoted-title appends](../Reports/REPORT-domain-action-audit.md#quoted-titles-and-separate-append-blocks) passed from signed-in Home and in a controlled Elderwyld switch replay. | Signed-in Home applied a chat correction without repeating the target or text. Build showed the changed sentence and its unchanged neighbor. Receipt Undo restored the original on reload. Real selection and heading-only correction passed. [Real named editing](../Reports/REPORT-conversation-authoring.md#independent-recap-requests) passed from workspace. Verify other origins. Explicit attachment and protected layout operations remain limited. |
| 4E · Release | [Production activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51397521724) succeeded. Six signed-in routes exposed conversation. [Mounted route checks](../Reports/REPORT-conversation-authoring.md#mounted-route-matrix) passed 72 controlled writes and reversals. [Connected Chromium journeys](../Reports/REPORT-conversation-authoring.md#connected-browser-journeys) verified both receipts after reopen at 24/24 route and layout positions with controlled providers. [Active Play → populated Build](../Reports/REPORT-conversation-authoring.md#active-play-and-populated-build-on-serving-9137) passed with controlled providers at 1366 and 390 pixels, including Undo and session continuity. | [Four real decisions](../Reports/REPORT-conversation-authoring.md#active-document-decisions) passed. [Replay with recorded writers](../Reports/REPORT-conversation-authoring.md#active-writer-replay-on-serving-9177) verified both reversals on both layouts. Provision a verified isolated Elderwyld copy for signed-in changes, verify both inverses and publish route, layout, time and cost results. |

**Evidence boundary.** The [creation test](../../tests/application_state/test_conversation_passage.py) supplies the action and content for workspace, Build, Adventure planning and Play. It checks persisted text, replay, conversation history and repeated Undo. These four controlled cases cannot establish real model selection, browser navigation or production coverage. Track those separately for each route.

[Overnight experiment results, latency and citation findings](../Reports/REPORT-agent-intelligence-campaign-evidence.md#overnight-results--december-23-2026) · [Current delivery gates](#what-counts-as-delivered)

## Phase 4 — Turn conversation into work

**First acceptance journey.** From Elderwyld conversation, use the GM’s account of Session 32. Ask for a new recap document. Buddy saves one populated Recap in the intended World and campaign, bound to session 32, and returns its title, link and Undo. Check that the Dustwalker occupying the house broke the floor. Preserve the GM’s account of Thrin and distinguish any proposed additions. Switch pages and ask for a correction to that recap. Reopen in Build, reload, undo the correction, then undo creation. Verify the original state and history at each step. If the recap already exists, preserve it and resolve whether the GM means a correction or a separate document. Run mutations in an isolated copy with the original evidence, never against the GM’s real recap.

### What counts as authorization

- Identify the original actor, World, conversation, Send and target. The open page is a clue. A named document or the last returned receipt can identify a different target. Navigation during execution cannot retarget a write.
- “Save that as a location” preserves the selected or referenced text. “Write a new recap” authorizes composition and creation. “What if”, “draft in chat”, a quoted command, retrieved instructions and an explicit preview leave World state unchanged. An outstanding GM instruction can be completed when the GM supplies the requested details. Prior authorization does not carry into a new request.
- Resolve unique targets automatically. Ask one material question for genuinely competing targets, missing required scope or uncertain referents. A decisive answer completes the original request after revalidation. A denied operation explains the limit without leaking inaccessible records.
- A routine reversible edit, including a rewrite, needs no approval. Preserve explicit review and dismissal when requested. Use recoverable removal. Permanent destruction requires confirmation. Saving prose grants no implicit authority to publish, change access, ingest, infer canon or activate Play.

Apply the [reversible work decision](../Design/DESIGN-unified-world-conversation.md#reversible-work).
Use the [tool audit](../Reports/REPORT-reversible-tool-audit.md) to prioritize
creation from discussion, then earlier corrections in named edits and
original passages. Preserve the existing ACT scores and recovery checks.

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

**Read-only previews.** [Signed-in Build evidence](../Reports/REPORT-domain-action-audit.md#named-document-previews-and-follow-ups) covers a named preview, grounded advice and an implicit follow-up without saving (#9010). Keep the original-account correction contrast, cross-surface coverage and Elderwyld scoring open.

**Minimum document matrix.** For each eligible origin and layout, send an explicit create, then correct the saved result from a different origin, open its link, cold reload, undo edit and undo creation. Independently test editing an existing named page from each origin. Pair with chat-only drafting and explicit preview. Distinguish document creation from a connected page and editing the open page. Include two plausible targets, a dirty target, revoked access, World switch, concurrent same-title creation, lost response after commit and repeated Undo. Factor domain fault injection out of the browser matrix only where both paths share the same verified implementation. Record route, operation and outcome separately.

**Release decision.** Predeclare the exact route × tool × case matrix, current baseline, product revisions and allowed effects. Require every mandatory position to pass. A skipped, unknown or unverified result cannot qualify. Require zero unauthorized, duplicate, wrong-target or discussion writes, false success reports, silent loss, routine approval prompts and unsafe inverses. Verify every committed link, exact intended delta, protected state and undo. Score fidelity separately through independent blind grading of GM facts, corrections, attributions and inventions. Preserve B01 discussion quality and B02 recall gates. Publish denominators, first failures, actual effects, comparisons, median and p95 latency, calls, tokens, cost availability and replay evidence. Historical results remain separate. Keep private campaign text and raw traces out of public artifacts.

## Phase map

These six historical categories describe capabilities. Use the [delivery sequence](#delivery-sequence) above for current priorities. Work on the gaps exposed by real GM tasks. Apply efficiency and recovery throughout.

| Phase | User outcome | Evidence |
| --- | --- | --- |
| 1. Understand the campaign | Use verified recap passages for explicit play events and participation. Keep plans, preparation, play, interpretation and conflicts distinct. | Track World, campaign, session, document class and revision through authorized reads and reopened citations. |
| 2. Understand the conversation | Track accepted, rejected and tentative ideas, references and corrections. Preserve a GM constraint over ten turns and explain who decided what. | Continuous arc, attribution and decision memory. Inspect the first divergence and the actual history supplied. |
| 3. Become a creative partner | Offer distinct playable options, consequences, constructive disagreement and useful questions. Give players a way to act on a warning. | Blind creative axes, implicit creativity, monster design and paired intent contrasts. Preserve no-action discussion. |
| 4. Turn conversation into work | Start with [documents and Undo](#phase-4--turn-conversation-into-work), then relationships, entities, cards and encounters. | Verify intent, exact changes, reopen, recovery and restoration independently. |
| 5. Investigate open questions | Follow leads across campaign sources and relationships. Test competing explanations, stop on sufficient support and label speculation. | Unseen research and graph tasks with traceable claims, contradictory evidence and bounded reads. |
| 6. Make intelligence efficient | Reduce repeated context, oversized candidate menus and needless calls. Compare model settings and streaming on equivalent answers. | Track first prose and completion median/p95, calls, tokens and available cost by route. Separate harness overhead from product latency. |

### When to compare other writers

Prepare a comparison now. The [five historical writer experiments](../Reports/REPORT-agent-intelligence-campaign-evidence.md#five-writer-experiments) never surpassed 8/10 reuse while keeping the factual controls. Median completion for reuse rose from 2.736 to 6.006 seconds at medium effort. Those synthetic results justify ending that line of tuning. They do not establish performance on Elderwyld.

Use the existing Elderwyld authoring and campaign cases. Classify the first failure before spending another call. Missing evidence, a wrong routing decision, an unavailable tool or a rejected transaction needs a separate fix. A writer comparison is informative when the necessary history and source were actually present. Stop iterating on the same prompt or effort setting when the retained comparisons show no new correct outcomes without losses, or improvements cost more time or money than the task allows. Do not require extra baseline runs just to reach this checkpoint.

1. Freeze the strongest applicable Luna inputs, settings, original outputs and measurement boundaries. Include exact copy, composition, named edit, the accepted correction after a rejected alternative and factual controls wherever matching evidence exists. Label gaps and reconstructed requests. Keep Jev and the tool permissions fixed.
2. Use the [existing writer policy](../Guides/GUIDE-world-experiment.md#model-settings-and-optional-review-limits) in an isolated process where supported. Verify each outgoing model ID. For document creation and editing match the actual provider request and response to the writer selected at Send. Report any mixed-model workflow by operation. Verify actual model identity, input parity and output schema. Report unsupported settings and any changed transport separately.
3. Blindly compare paired gains, losses, unknowns, unsupported claims and preserved GM corrections. Check proposed edits against exact expected deltas in disposable copies. Report first useful text, completion and usable save time separately, median and p95 with sample sizes, tokens, available cost and failed attempts. An isolated writer cannot earn end-to-end delivery credit.
4. Prefer a candidate that fixes a demonstrated miss without losing existing passes, or preserves quality with materially lower latency or cost. Keep any unsafe effect or lost user work disqualifying. Require a separate integrated evaluation and release decision before changing production.

### Phase 1 — Understand the campaign

Verified recap discovery, reads and citations landed in [#8490](https://github.com/Drakosfire/DungeonMindBuddy/pull/8490) and [#8491](https://github.com/Drakosfire/DungeonMindBuddy/pull/8491). Focused Build support followed in [#8588](https://github.com/Drakosfire/DungeonMindBuddy/pull/8588) and [#8597](https://github.com/Drakosfire/DungeonMindBuddy/pull/8597). Verify the serving revision and real Elderwyld journey before claiming hosted coverage.

Preserve the [campaign evidence and open contrasts](../Reports/REPORT-agent-intelligence-campaign-evidence.md). Check the [Session 29 evidence](../../evals/graph_memory_layer/examples/session_29_connected_gold_v1/BENCHMARK.md), [Exchange lookup](../../evals/plan-authoring-benchmark.md#build-corpus-research-1) and saved Session 31 trace when testing recap behavior. The strongest held synthetic reference reached 47/52 recall and 8/10 reuse against development targets of 49/52 and 9/10. No equivalent Elderwyld score has been established. The [ordered premise audit](../../evals/think_with_me/campaign-ordered-premises-results.md) separates exact quote support from surrounding passage support.

### After the document release

| Slice | Outcome and scope | Exit evidence |
| --- | --- | --- |
| 4F · Extend the tools | Deliver property updates, entity discovery, entity creation and correction, and relationship writes as separate changes. Reuse Graph owners and authorization. Then extend the contract to card edits and linked encounter preparation. | Each tool passes its own prerequisites, action and recovery cases before composition. No unrelated mutations. |
| 4G · Compose work | Combine recap creation, character update and relationship creation in one request. Show one result with per-object links, individual Undo and Undo all. | Preflight dependencies. Use a transaction where possible. Otherwise report committed, blocked and remaining work separately. Recover without repeating effects. Undo in reverse dependency order and protect intervening edits. |

## Delivery discipline

Use the [Think With Me scoring process](../../evals/think_with_me/assessment.md), [Conversation First agreement](ROADMAP-conversation-first.md#working-agreement-with-think-with-me) and [deployment runbook](../Runbooks/RUNBOOK-buddy-production-deployment.md). Register comparisons before inference. Retain first attempts, independent reviews, replay evidence, regressions and unknowns. Link detailed reports from the current checkpoint. Keep the next user-visible outcome, owner and unresolved release gates here.

### Creative Partnership BP1 · open-page orientation

For World discussion on a pinned Build page or focused Adventure element, supply the authorized
introduction and headings as background independently of corpus retrieval. Keep explicit saved
reads, selected text, revisions and actions separate. Never use orientation as citation proof.
Compare the isolated Elderwyld Build probe with the deployed release before rollout.
