# Buddy actions and authoring benchmark

Use ordinary Plan turns in isolated state. These cases test destination and
side effects, in addition to whether Buddy produces a useful response. Use the
existing Plan authoring contract and retained APP turn evidence. Keep the
assessment local.

## Action catalog

**Make and editor proposals.** When the selected Make menu cannot suggest an editor change, `reply_scope_v3` omits only the unused proposal vote. Check the exact work options, order, full conversation and source scope against `reply_scope_v2`. Replay old decisions with their original question set. Verify an in-chat scene card leaves the World unchanged and an intended document is saved once. Require agreement for proposed editor changes.

**Find and List under Remember.** Use the private Elderwyld character inventory trace for FIND-1 with its preceding exchanges intact. Require Find for identity, List for enumeration and read_source for questions about the contents. Compare the same Domain vote and authorized Action menu with and without the new choices. Report routing accuracy and time separately from delivered answers. Verify actual results against independently counted accessible records. Distinguish matching titles, saved mechanics and verified imports. A missing title in a partial catalog cannot establish absence across the World. Require no writes.

For fresh Find and List, inspect the `search_corpus_catalog` request. Require the selected action, prior exchanges, current question and typed records and terms. Reject added catalog payloads. Verify local counts and names, unavailable scopes, missing Find terms and unchanged answers on replay. Confirm that no further answer writer ran. A question about the prepared roster requires reading its record.

**Read a named record or the work in focus.** [Right Action](right-action-intent.md#named-record-versus-focused-work) distinguishes a document identified by title, topic or session from a reference to the current page, plan or scene. Keep both reads for explicit comparisons. No source text or title is needed to offer these choices. Historical requests retain their original descriptions. Recover forward with a reader that understands reference_v1 after any new saved opening.

**Verify the actual model exchange.** For the Elderwyld Session 32 discussion following the Sessions 29–31 refresh, compare each outbound provider attempt to the privately retained request, prior exchanges, model result and saved response. Count a host fallback separately from a model answer. Never infer a missing prompt from the current history. The [mounted SDK exercise](../tests/application_state/test_conversation_passage.py) checks the opening and document writer on disposable data, including rejected output. The private transcript shares conversation erasure. Partial responses, failed storage and withheld HTTP error bodies cannot receive complete capture credit.

**Choose a destination once.** In the [mounted document cases](../tests/application_state/test_conversation_passage.py), ask to save a numbered recap without the campaign. Reload and choose the campaign on another surface. Require the exact original content, no second composition, a recoverable link and both replay and Undo. Check cancellation, changed binding, duplicate title and changed conflict set. Creating a separate copy must preserve the original.

**Create a document from conversation.** [Mounted creation tests](../tests/application_state/test_conversation_passage.py) exercise Home, Build, Adventure and Play. Verify one populated page, saved link, exact replay and Undo. A request to copy the last answer must preserve the full observed reply after navigation. Test duplicates, discussion, invalid content and missing context without writes. Controlled responses establish execution only. Use the [Elderwyld journey](../Docs/Roadmaps/ROADMAP-agent-intelligence.md) for actual intent, campaign binding and writing quality.

**Correct the original from another page.** Exercise [ordinary Send and a retained choice](../tests/application_state/test_conversation_passage.py) through the World opening on Home, Build and Adventure before and during a session. Contrast an explicit save, a proposed revision, a separate creative question, dismissal and a changed source. Verify the exact saved paragraph after reload, replay and Undo. Controlled model decisions cover plumbing only. Score the direct and contextual cases with live decisions independently.

**Answer a missing page question.** After an empty or incomplete original-passage search, reload and supply only the saved title from another surface. Verify that Buddy compares passages on that page for the original correction without another Domain or Action vote. For one eligible paragraph on a uniquely named page, preview directly without a passage ballot. A preview requires Apply. An authorized direct correction saves once and supports Undo. Check duplicate visible titles, competing excerpts, cancellation, unrelated chat and a concurrent change.

**Keep conversation available when an operation fails to register.** [Inject a failing action check](../Docs/Design/DESIGN-world-conversation-cutover-inventory.md#c3--isolate-a-failed-action-registration) on Home, Build and Adventure with and without play. Ask for a creative idea. Require the same answer and saved replay without warnings, lookups or effects. Verify other actions remain available and the failed operation cannot be claimed.

**Change topic while a choice is pending.** [Leave a sheet choice open](../Docs/Design/DESIGN-world-conversation-cutover-inventory.md#c3--keep-a-pending-choice-from-blocking-a-new-topic) and fail the roster owner’s eligibility check. Ask for a new idea. Verify the reply, the unchanged encounter and the original question. Retry the explicit choice after the owner recovers and verify it applies exactly once to the original card.

**Prepare a roster from an Adventure card.** The [endpoint and transaction checks](../tests/application_state/test_conversation_roster_commit.py) exercise a settled saved card with simulated model answers and a real App store. Offer preparation only for an authorized original scene. [Mounted Adventure checks](../apps/live-control-ui/src/planSurface/WorldPlanCardProjection.integration.test.tsx) compare a settled autosave and a mismatched receipt before any card reselection. Accept an answer from another workspace without offering a fresh preparation there. Check missing sheets even when the starting lineup is uncertain, loss of access and the next ordinary message. For a pending card save, verify that the new revision survives a sheet question and that a missing or mismatched receipt never falls back to the older saved copy. Require the same operation ID as the turn, exact card and encounter identity, revision, outcome and count on readback. Reopening the turn after a manual change must recover its historical count. The [World host cases](../apps/live-control-ui/src/agentInteraction/WorldConversationShell.test.tsx) simulate eight in chat and nine on the card after a manual edit. Check the current count separately on the card. [Choice checks](../tests/test_roster_selection.py) cover two successive GM picks with a retained third match, stale answers and indistinguishable names. Live selection and the [card and Tracker check](adventure-to-follow-up-benchmark.md#prepare-combat-from-the-current-card) remain open. The roster resolver selects inclusive word IDs on the visible card. Buddy supplies the exact passage for the independent quantity and sheet check and binds the original Markdown span for storage. [Selection tests](../tests/test_roster_selection.py) reject copied quotes, unknown IDs, ambiguous phrases and overlapping sources. Distinguish omitting a possible later arrival (correct) from including it at the start (incorrect). After a manual actor edit, change the starting count on the saved card and verify the same encounter updates without losing the edit.

**Recall a completed session.** The [storage cases](../tests/application_state/test_play_campaign_session.py) distinguish the original plan, preparation at session creation and the GM’s record of play even when newer versions exist. For [any-page recall](think_with_me/campaign-recall.md), verify authorized discovery, the correction and each reopened citation through conversation. A captured or opened roster alone cannot establish participation.

**Continue after a page edit.** [Start each follow-up from the same saved thread](../Docs/Design/DESIGN-world-conversation-cutover-inventory.md#c3--separate-the-current-request-from-earlier-work) in Build, Home and Adventure before and during play. Continue an invented detail in chat without lookup, draft capture or another suggestion. Ask what players actually noticed last session and require a search. A saved idea alone cannot establish what happened.

**Discuss a possibility and check what happened.** Pair an independent creative request with a factual question that requires campaign records. Count actual reads and model calls under the [versioned World opening](../Docs/Design/DESIGN-world-conversation-cutover-inventory.md#c3--one-world-opening-with-or-without-optional-tools). Preserve an explicit request to ground a new idea in saved material. Run the [creative and factual contrast](think_with_me/implicit-creative.md) through shared conversation. Expect a playable idea, continuity after a correction, and a factual limit where records cannot establish an event. Check the [World evidence](../Docs/Design/DESIGN-world-conversation-cutover-inventory.md#c3--story-possibilities-and-campaign-facts) for irrelevant reads, repeated notices, revision offers and unintended changes.

**Read the saved work in focus.** Run the [World discussion cases](../tests/test_plan_jev_harness.py) from Build and from Adventure before and during play. Contrast a creative question, a question about the focused saved passage, a critique of unsaved prose and a comparison with other World evidence. Inspect the single opening decision, actual reader calls, emitted writer context and effects. Require no editor read for saved-only questions, no additional session or corpus read for the focused passage, and no automatic edit. A stale revision must leave the independent part answerable. Replay after writer interruption must retain the originally authorized excerpt. Count live selection, answer quality and clickable passage evidence separately.

**Find a person beyond the open Adventure.** Place an answer in a paragraph of a differently titled World page and omit it from the open Adventure and indexed corpus. Ask who the person is and what happened. Repeat from Home without opening a document and from Build. Require a supported answer, exact saved revision and passage after reload, and no write. Keep unrelated page bodies out of the writer and prevent foreign World or changed-revision citations. Pair with direct brainstorming that performs no page discovery. Exercise an unavailable page inventory and retain the reply. The [shared harness](../tests/test_plan_jev_harness.py) checks the underlying read, scope and replay. Include a plain saved page created in conversation before any processing choice. Verify its title, paragraph matches and exact citation without treating it as a recap.

**Inspect a saved reply.** In the [World host](../apps/live-control-ui/src/agentInteraction/WorldConversationShell.test.tsx), delay completion, navigate and reload. A preview alone cannot open a trace. Require zero closed reads and one authorized observation across Evidence and Execution timeline for a completed turn. Close during a pending read and verify cancellation. Return a different turn and verify the answer stays visible, the trace is rejected and the next question continues from the saved reply.

**Preserve an ambiguous location through source discovery.** The [Adventure placement checks](../tests/application_state/test_plan_contextual_targets.py) exercise the same two candidate locations without a lookup, with a populated corpus and with an attached source. When evidence is requested, check that the source read and search follow the admitted scope. Require a clarification without a reservation in all three cases. Refuse a search after a conversation-only decision.

**Keep chat and Adventure edits distinct.** Check [the optional World offer](../Docs/Design/DESIGN-world-conversation-cutover-inventory.md#c3--adventure-suggestion-intent) with and without other actions. Run PA01, PA02 and PA03 below. Only PA02 should request placement. Contrast a self-contained change with one grounded in independent World records. Confirm the latter can look up records in the same turn. Count a useful chat answer separately from a requested proposal. Selection controls alone cannot establish live success. On a declined suggestion, check that Action retains the original vote and explains whether Buddy continued in chat or kept an independent source lookup.

**Reopen from the original conversation.** Verify the same suggestion link after immediate delivery, a lost response and reload. Change documents and return before opening it. Check no private editor read occurs until Review. A changed action, stale pointer, different revision or unauthorized viewer must never get an editable copy. Send another question after a rejected review and check one reply. Discard the proposal and reload before checking its original text. [Shared shell](../apps/live-control-ui/src/agentInteraction/WorldConversationShell.test.tsx) and [World turn service](../tests/test_plan_jev_harness.py) cover these boundaries.

**Verify proposal intent before reading the editor.** For fresh Build and Adventure suggestion offers, require more than half the probability on both the selected proposal and `use_action` in the same opening. Exercise a correction with conflicting answers in `test_world_placement_channel` and `test_world_build_placement_channel`. Require chat, no editor request and no suggestion. Preserve the independent lookup and citation for a source-backed request. Check explicit proposals still reach placement and earlier decisions replay with their original questions. This additional check applies only to proposals.

**Exercise the registered menu.** In `test_world_placement_channel` retain the streamed turn, private reply, saved message and replay. Require zero editor requests on ordinary chat or a stale saved revision. Reject a different card before the location call. For missing text, ambiguous placement or provider failure check for useful chat prose with no review attachment. Ask a follow-up on Home and require the next saved answer in the same thread with no additional editor read or action. In the mounted reader checks, use the visible Scene with no manual target and repeat with a conflicting Scene. Verify the matched suggestion after reload with the actual editor and models.

**Reserve on the original World turn.** In `test_world_suggestion_reserves_only_its_original_turn`, change the opening, attempt, original pointer, thread, key, revision, answer or target digest. Assert refusal without a reservation. Revoke access after locking and verify rollback. Repeat the exact reservation and expect a single action. Reject ordinary finalization while the reservation exists. Complete the paired suggestion and recover the exact saved reply. Interrupt after writer authorization but before provider entry. Verify one dispatch and one proposal from the original editor. Repeat with a source-backed replacement and require a retained citation. In every case check the saved document revision is unchanged.

**Locate a reviewable Adventure change.** [Exercise placement](../tests/application_state/test_adventure_placement.py) with two identical passages, an absent section and duplicate paragraphs in separate columns. Only a unique location may advance. Keep a selected replacement within its original boundaries. Reject an extra intent question and any host wording classifier. Verify actual placement and unchanged surrounding text after explicit Save in the integrated host.

**Suggest a Build edit and return to discussion.** Run the [three-turn Build check](../Docs/Design/DESIGN-world-conversation-cutover-inventory.md#c3--offer-build-review-in-the-shared-host). Create a line in chat, ask for a proposed append, reopen it after reload and develop the idea in chat. Require one editor request and one matching review on the second turn only, no lookup and no automatic save. Repeat with a stale page, changed visibility, absent editor or placement failure. Expect usable chat and no review for an unavailable target.

**Review a Build suggestion from a World turn.** In the [writer and recovery checks](../tests/test_plan_jev_harness.py), interrupt a request after writer authorization, recover it and open the original selection. Expect one answer and one proposal. Refuse substituted text, producer, target or thread. Force the optional insert to fail and require the same saved answer with no proposal. Verify that revoking access before reclaim prevents dispatch. Repeat the creative request without page placement and verify the next question works.

**Request an Adventure suggestion after Send.** Exercise [placement on demand](../Docs/Design/DESIGN-world-conversation-cutover-inventory.md#c3--adventure-placement-on-demand) on a plain and a composed document. Inspect the opening request and recovery record for zero editor content. Require one bound response only on a suggestion request. Change the thread, selection, revision, editor or turn key before capture. Require no private text, no application and a usable follow-up. Start autosave and verify a still-current card excerpt remains available independently. Keep the separate live Jev decision and reviewed Save checks.

**Distinguish a retry from a repeated question.** Load the [shared transcript](../apps/live-control-ui/src/agentInteraction/WorldConversationSession.test.tsx) with an interrupted turn, an independent repeat and a later retry. Repeat with the first turn on an earlier page. Preserve the independent message and the retry in sequence. Require zero closed reads for previous attempts and no new execution on inspection. Reject a different conversation’s attempt history. Continue from the completed reply.

**Retry an interrupted discussion.** [Exercise all four origins](../tests/application_state/test_world_discussion_retry.py). Interrupt between discussion selection and writer dispatch. Race two explicit retries. Require one new saved child with the original origin and one new answer. Same-key replay adds no call. A changed target, revision, message or private draft cannot reuse the grant. Leave an unconfirmed provider outcome unresolved and verify the next independent message still succeeds.

**New conversation after another tab switches.** In the [mounted World host](../apps/live-control-ui/src/agentInteraction/WorldConversationSession.test.tsx), change the active thread from a second tab. Choose New in the original tab and submit immediately. Require one creation, one reply only in the new thread and no replay of earlier messages. Drop the creation response and verify the same result by command receipt. Retire the account during the initial selection read and require zero creation or message dispatch.

**Read the current draft on demand.** In Build and in Adventure before and during play, pair a general creative question with a critique of selected prose and a comparison to saved evidence. Verify one opening decision, zero initial draft bytes, and separate records for the requested read, successful capture and any subsequent effect. A request for context grants no edit authority. On a saved Adventure, type a unique detail in one card and delay autosave. Ask for the detail before and during the save. Also let an unchanged autosave finish between Send and the request for context. Expect just the focused title, body and in-card selection. Include different private text in a sibling and a beat. Neither may be sent. Move away and back while the read is pending and require the old request to return no text. The [server harness](../tests/test_plan_jev_harness.py) exercises the opening decision and replay with synthetic votes. Live capture and creative quality require separate proof.

Exercise the same saved Adventure with a place question, a paraphrase, a pronoun follow-up and a scene question. With editing unavailable, verify one Plan dispatch against the same revision and no edit capture. Check explicit changes separately.

**Source-free Adventure append.** [Verify placement and replay](../tests/test_plan_jev_authoring.py) with conversation-only intent, no offered reads and an explicit finish vote. Expect two controller calls, one writer, one unapplied proposal and no calls on replay. Keep mixed Rules retrieval independent.

For an instruction to change the scene and ask if unclear, verify the placement check runs. Require a focused question for unresolved placement. When placement is clear but the author reserves wording, require clarification without an edit reservation. Verify a wording-only reply can produce a suggestion. Advice alone stays in chat. Verify no automatic page save.

For a submitted Adventure scene, distinguish a question about what appears
on the card from one asking about World continuity, game rules or a published
version. The former should use the current work without discovery. Test the
latter with a conflicting local adaptation and require attributed evidence.
Check exact selection and linked-page requests separately.
For a factual scene question, check that a sufficient offered excerpt appears
once with its citation. Do not count a repeated paraphrase as new evidence.
Keep draft-only details and hypothetical advice separate from saved facts.

**[Act, show and undo](#act-show-and-undo).** A clear instruction authorizes the specified change. Execute it from ordinary conversation, show the owner-verified difference and provide durable Undo. Test ambiguity, contextual corrections, preview and discussion separately.

**Retained offer regression.** Ask to cite and offer a correction while protecting an unrelated open page. After “Do it”, require the smallest correct edit without repeating the offer. Contrast already-correct text, an absent subject and two equally plausible subjects.

**Accept after a clean autosave.** Cite one related page and offer a correction. Include a paraphrased claim with the exact cited passage as the offer basis. Neither a fragment nor an altered quote qualifies through that passage. Repeat the paraphrased offer and compare full and clipped history for identical support. Advance its working copy without changing text. Accept, verify the new basis and replay the request. Require one replacement and one receipt. Contrast a dirty draft, changed prose, different title or visibility, recap, competing candidates and later changes under the write lock.

**Accept after a sibling section changes.** [Move the cited paragraph](../tests/test_revision_discovery.py) by editing a different section before acceptance. Require the new byte offsets and current revision, preservation of the other edit and exactly one receipt on replay. Contrast a second copy, a changed heading or parent introduction, a dirty draft and a broad read whose cited sentence is no longer unique.

**Follow one page across its publications.** Reproduce [Glenmoor](../Docs/Reports/REPORT-pi-conversation.md#glenmoor-live-acceptance) from another page. Require the actual corpus citation, same-turn Build read and fresh publication access after the separate edit. Verify one save and both changes after reload. Repeat before indexing completes with a matching pending author save, including a quoted inventory sentence after an introduction. Require the same result. Change receipt identity, duplicate the read, withdraw access or withhold both current publication and matching work and require no write.

**Preserve the accepting reply.** Put dawn and dusk in one paragraph. Verify the writer receives the original correction and exact choice. Reject a forged reply at verification. With only dawn available a dusk request must leave the source unchanged. Repeat after a confirmed empty writer result.

**Keep an offered choice executable (open).** With two saved accounts, correct one unspecified crossing. Require one revision offer asking which crossing to change. Answer with the time. Check the saved passage and the untouched account after reload. A prose-only question, manual handoff, unsupported inability claim or second confirmation fails.

**Distinguish competing passages.** [Compare both accounts](../tests/do_it_recovery_benchmark.py) against the accepted correction. When dawn and dusk remain plausible, ask for one distinguishing detail even if an internal quote or original-account vote favors dawn. Reverse the passage order and require the same result. Add an incidental mention on another page. Revalidate both pages while asking only which passage to change. “Do it, the one at dusk” or “The one at dusk” after an unclear reply must save only that paragraph once, including after replay. A page title alone cannot distinguish passages on that page. Changed candidates cannot authorize a write. With dawn and dusk on separate pages, require “Do it, the one at dusk” to save only dusk. A bare acceptance must leave both unchanged. After a question about two verified pages, “The one at dusk” must also work without a title. Replay the answer and check both revisions. Change the other page before the answer and require no write. Preserve explicit title resolution.

**Show the saved revision.** After the direct edit or a retained offer acceptance, check the open clean Build page before reload and again after reload. Require the corrected sentence, unchanged neighbors and a working passage link. Switching pages, editing during the read or replaying history must leave the editor untouched.

**Discuss a page without a selection.** Send a question or accept a saved-source revision on a newly created page with a non-text selection. Expect one dispatch with draft context and no local insertion capability. Explicit passage edits still need their target.

**Recover an accepted passage edit.** [Keep the same turn](#objective-recovery) when the first writer explicitly returns no wording. Recheck the selected text and authority, then reassess once with changed instructions. Only the producing response can save. A second empty result must explain why and keep the same reason on replay. An uncertain result must never trigger another dispatch. Exercise real worker loss before the second dispatch, during the call and after commit. A copied offer question must stay out of the source. A verified request for wording detail keeps the same paragraph and instructions available for a short answer. Recheck access and revision before acting.

**Make with Graph and document creation.** Replay the existing Elderwyld Right Action Make contrast. Keep the supplied Domain, history, authorities and actual options fixed. Fresh eligible openings with both offers record `reply_scope_v2` before Domain selection. For Make, distinguish a reply in chat from a request to create a persistent document. Check both implicit and explicit document creation, chat-only drafting and Undo. The new wording retains the catalog’s explicit Graph save distinction and asks whether creation depends on saved facts. Compare with the earlier catalog-only wording separately from serving. Invention alone must select discussion and exclude optional research. Check explicit object creation, directed relationships and chat drafts separately. Preserve factual source requests. Report scope, actual reads and durable changes separately. An Action-only comparison cannot establish delivery. Replay `save_scope_v1` with its earlier Make instructions and Graph save distinction. Archived requests without the marker retain the original descriptions.

**Graph access is partial.** For Connect, standalone Add, atomic creation and the dependent connection require [ordinary chat variants](old-mill.md#graph-conversation-access) alongside the command controls below. Score whether Jev could discover the operation before scoring execution. Include saved Build with related pages already loaded as well as deferred discovery. Keep relationship review and direct save distinct. [Connect across four origins](old-mill.md#om03-shared-opening) requires one verified relationship, the same direction and label, both links and fresh lookup. Score page completion separately from absence of a Graph write. The signed-in four-origin check verified all four directed assertions after reload and in a single fresh chat. Ambiguous identity follow-through remains open.

**Ask from a heading-only Prep card.** Use [the isolated browser](#do-it-1-browser-baseline) with `--case empty`. Keep the saved Plan and question focus, omit the unavailable authoring capture and placement catalog. Send once, read the answer and check protected state. An explicit edit still needs a writable target. Stale targets and saved selection replies must keep their guards.

**Reply about a saved Adventure edit.** [Resolve the exact clarification](../tests/application_state/test_plan_action_consultation.py) even after 50 later actions. Require the same conversation, pointer, saved revision, draft, directional selection and original instruction. Race two answers and allow only one successor. Use [Reply about this edit](../apps/live-control-ui/src/planSurface/WorldPlanAgentConversation.worldHistory.test.tsx) to restore the selection. Require one native capture with the saved question, no separate submission or automatic Apply and a [matching origin on reload](../apps/live-control-ui/src/api/planAuthoringReviewApi.test.ts). On the [ordinary Plan turn](../tests/test_plan_jev_authoring.py), inspect the decision and writer inputs for both prior messages and absence of host IDs. Retry after completion and after an uncertain writer outcome. Count one action and at most one writer.

**Draft in chat.** For an explicitly requested chat draft using only supplied context, expect one editable conversation draft, unchanged page and no source navigation. Replay must reuse the same draft. A factual lookup still follows the evidence path. Merely correcting a fact or asking whether to revise it is discussion.

[Revision responses](../src/application_state/agent_conversation/revision_objective.py) record the relation to the pending correction in the first World or saved Build decision. Reopen the saved offer and compare every supporting source revision. In Build, conflict an acceptance with an open-page edit vote and check that the editor stays untouched. Score acceptance, explanation, preview, amendment, redirection, cancellation, topic change and uncertainty separately. Check that earlier instructions, hypothetical replies and quoted acceptances cannot authorize an edit. Run the [revision reply contrasts](right-action-short-followup.md#revision-replies) and check the stored relation even when the answer looks right. A classification is never a pass for a DO-IT save.

For ordinary Build with a mounted draft, contrast facts limited to this saved
page (`current_page_only`) with a draft-only request (`anchored`) and a
comparison with World sources (`source_lookup`). Check the actual read set.
The saved-page choice must open that exact page with one controller decision.
A second relevance vote must never discard the selected page.
Check that Build's writer receives the saved-page selection and quote instructions
only when the supplied page list contains a read. Reopen the cited text.
Repeat a factual question about the open Build page with identical saved evidence. Verify that
both replies cite supporting saved text even when the draft or prior reply repeats it.
Change only the draft and check that a draft-only detail never inherits a saved citation.

In saved Build, contrast a request to cite the saved page with a question restricted to the draft or earlier reads. Only the former requires lookup. A supplied correction or request for an offer stays in discussion. Contrast an explicit current-page edit and a request for an editable chat draft. Check both the work choice and actual source access. When no search was requested, verify that partial-retrieval warnings appear in neither the response nor the stored chat draft. Failed searches and unresolved conflicts must retain their qualifications.

[World and Build revision offers](../src/application_state/agent_conversation/revision_offer.py) must quote the current correction and an earlier assistant account or a cited claim. Verify the same proposal after reload. Neither quote establishes an editable destination, authorizes a write or creates a draft insertion. Score DO-IT separately against the saved result.

Repeat the [amended offer](../Docs/Reports/REPORT-pi-conversation.md#amended-founding-account) with the source unnamed. Change a material detail before accepting. Verify the new detail and one save when a cited sentence spans two plain blocks. Contrast a new topic, a partial quote, unrelated paragraphs and revoked access. Repeat with a single full-document citation. Require both whole blocks inside the read and a unique quote before comparison.
For interrupted placement, contrast Retry on unchanged prose with Continue with selection. Reject page-wide authority, a different revision, unrelated later turns and any uncertain effect. Recheck the offered source before counting a saved edit.

[Cited accounts](../src/application_state/agent_conversation/offer_lineage.py) can supply leads from earlier completed answers through the offer itself. Include related-page claims alongside current-page and native citations. Verify unique passage bytes on reload and retain competing sources across the history limit. Check duplicate spans, competing revisions, later evidence and interrupted turns separately. No matching cited claim means dialogue only. Never infer an editable original from the number of citations.

[Voluntary offer resolution](../src/application_state/agent_conversation/revision_destination.py) requires an accepted offer. Keep that path as a regression alongside [direct World corrections](../apps/live_control_server/services/conversation_passage.py). ACT requires direct authorization to reach the same destination checks without a manufactured offer. When Buddy asks which original to use, test both a bare title and a direction naming one page after reload. A title answers only that question. Require one verified passage before acknowledging selection. Force an unclear vote on an exact title and keep that vote in replay. Only a unique whole-title answer to an outstanding source question may resolve it. Contrast a partial mention, duplicate titles, a fresh offer, a tie, a preview and a cancellation. Check the saved paragraph bytes, object revision, committed revision and working copy against the original cited page. Revalidate a clean sibling edit before binding a single related-page citation. Reject forged selectors, stale or dirty pages and protected blocks. Competing sources and broad evidence must not silently choose a passage. For a native body citation verify the workspace origin and compare a withdrawn member, non-GM and competing support. For a full-page citation with one prose paragraph and separate Graph tags, require only the paragraph bytes. For a second paragraph or heading, require a unique complete cited statement in one plain paragraph covered by every read. Contrast duplicate statements, paraphrases, fragments and protected blocks. Reject a partial tag or a separate witness pointing only at a tag. For Graph assertions and statement clauses, require the exact historical support under current access and the matching saved workspace revision. Contrast withdrawn evidence, an altered span and a different World. When a Graph claim cites only a saved workspace recap, require discovery with no inferred destination or mutation. Contrast a sole original with identical prose. When the same claim has original and session recap support, contrast explicit original intent with a tied or unspecified source vote. Verify both sources and leave two possible originals unresolved. Repeat from blank Build and empty Prep with no primary work. Check that the original admitted excerpt, even one labeled Full document, determines the paragraph. Reopen the saved decision and verify that replay makes no additional calls. For an explicit redirect, verify that only the newly named page enters comparison even when its prose matches another page. Reject duplicate and inaccessible destinations without falling back to the prior source or the current editor. A resolved destination alone is no proof of a save. Require the owner receipt and readback for authorized execution.

For unheaded Markdown with several paragraphs, check that [search](../src/application_state/agent_conversation/native_reads.py) offers a matching passage even when a full-document action is also available. Open the citation and verify its exact bytes. Contrast an indivisible document, a retained earlier catalog and a session recap. A search match is never itself evidence.

For [Mallowbank](../Docs/Reports/REPORT-pi-conversation.md#mallowbank-source-readback), start fresh after saving a one-sentence correction. Ask for both accounts when only one has a published Graph assertion. Require the directly read, indivisible source for the other claim, exact full-document attribution, and citation reopening. Contrast a 501-character note, multiple selectable lines, a heading, a list, a recap, a search hit alone and an older receipt. Trace the matching terms to the single direct choice before reading. Identical content on another page cannot transfer a match. Keep prior passage and retrieval rubrics unchanged.

[Revision discovery](../src/application_state/agent_conversation/revision_discovery.py) can follow a previously searched, uncited original when only a retelling supports the offer. Verify that the host rechecks access, records eligible paragraph locations without text, preserves duplicate passages as alternatives and never treats a single hit as permission to edit. Contrast missing searches, protected blocks, changes, withdrawn sources and excess candidates. Directly resolved destinations and non-acceptance must skip discovery.

[Direct quotations in offers](../src/application_state/agent_conversation/revision_offer.py) may support a correction after a paraphrased answer. Verify the literal passage was shown to the writer, the visible quote reopens its source and all matching sources survive replay. A smaller excerpt from a full-document read must show its line range when reopened. Reject invented or hidden text. A quote alone cannot select an edit target.

[Revision input](../src/application_state/agent_conversation/revision_commit.py) must use the author’s full correction even if the offer paraphrases it. Check the selected paragraph from both a cited original and discovered leads. Reject swapped turns, offers, target revisions or changed input. Keep host identities and unrelated editor content out of the revision prompt.

[Passage commit](../src/application_state/agent_conversation/revision_commit.py) runs inside ordinary World or Build completion after one authorized writer response. Verify that null wording, preview and cancellation leave the source unchanged. A selected destination alone is never a success. Check the exact paragraph and both Page revision counters under lock. Force authorization loss, concurrent edits, a failed final turn write and worker death after commit. Require the original receipt, one new revision and one ingestion job. Replay after a later edit must leave that edit intact. Keep this separate from the signed-in DO-IT cases.

[Revision comparison](../src/application_state/agent_conversation/revision_selection.py) follows accepted offers with eligible search hits or a named answer to a cited source tie. When neither citations nor earlier hits locate the account, exercise an uncited correction and one scoped saved-page search. Keep recaps, draft text and other Worlds out of the comparison. Invalidate the result if another original appears during selection. Contrast one original plus an incidental mention against multiple originals, no originals, ties and uncertainty. Verify the exact correction survives paraphrase. Check current access and revisions again after the decision. Replaying a completed turn must issue zero new calls. A comparison in flight cannot resume as a finished writer handoff. No edits are authorized by this step.

[Competing originals](../tests/test_build_retained_conversation.py) must prompt one destination question and retain the exact offer through reload. Exercise both cited and discovered originals. Test a bare title and a direction naming the page against a refusal, preview and unrelated work. Inspect the recorded decision even when the answer repeats the correct page name. Verify current authority and unchanged evidence before offering only the named page’s paragraphs to the comparison. Preserve their aliases, reject foreign votes and stop before dispatch if the title remains ambiguous. A repeat acceptance without a title, two named pages, duplicate titles or a contradictory vote must leave the choice unresolved. After a verified choice, reject a missing-detail quote borrowed from the earlier question without losing an otherwise valid discussion. Preserve independent caveats and current-message details. Verify cancellation ends the request. No editor or saved page changes.

For a visible offer, move one of two conflicting accounts beyond recent history. Both revisions must still count in saved Build and World. Exclude the older messages from model dialogue. Verify the same support summary for a typed follow-up and for ordinary dialogue.

[Structured follow-ups](../tests/test_build_retained_conversation.py) preserve question text, options and proposed steps even with an empty answer. Check the actual next decision and writer after reopening. Proposals are conversation context only. Verify acceptance, authority and the resulting receipt separately.

[Clarified placement](right-action-short-followup.md#clarified-placement) uses the prior typed question and current answer to resolve an ambiguous paragraph. Require a distinct target and independently check the evidence used for the edit. For a bound answer inspect the [original search subject and session scope](../Docs/Reports/REPORT-pi-conversation.md#p4c3-bound-source-search) in the authorized search, including on replay.

[Short follow-ups](right-action-short-followup.md#pre-pi-full-context-replay) distinguish resolution, clarification and acknowledgement. Repeat with references longer than three words and 80 characters. Require a single opening vote for ordinary discussion. Route selection grants no edit authority. Require a bound target and offer before execution.

[Run destination controls](../Docs/Reports/REPORT-pre-pi-decisions.md) include requests to edit Build and Prep from Play. Verify target identity and unchanged live scene independently of the chosen action label.

Use the [pre-Pi register](pre-pi-inventory.md) to compare each route and keep the four DO-IT families separate from the 96 Right Action cases.

[DO-IT](#do-it) is a continuation regression only. Historical signed-in coverage is partial. Use [direct execution](#act-show-and-undo) for J01.5 qualification. It adds coverage beyond PAGE-EDIT, CLARIFY and SOURCE-READ. Keep their original cases, denominators and review rules.

[Plan source reads](../tests/test_native_source_navigation_labels.py) with a source-only execution policy must preserve the selected document and its authorization through review. Only a surface execution can use the World discovery settlement check. Verify the same named document reaches the reader once.

[Prep worker checks](../tests/test_native_plan_assertions.py) observe Pi on an open Plan. Require one completed writer handoff, zero extra retrieval rounds for anchored discussion and exact request bytes on recovery. Missing Pi must stop before the writer. Loss of the terminal acknowledgement must leave one answer.

[Offers from saved Prep](../Docs/Reports/REPORT-pi-conversation.md#p8b3-offer-a-revision-in-prep) must retain a literal correction and supported account across a surface change. Verify the offer writes nothing. Accept from Build, reopen the passage, and verify the unrelated Plan and Build page are unchanged.

[Play without a Run](../tests/test_plan_jev_harness.py) exercises World discussion through the server with synthetic decision and writer transports. Require a verified World, no draft or Run authority, a Play origin, correct source use and exact saved reply recovery without a second dispatch. The mounted dock and live creative qualification remain separate checks.

[Run discussion](../Docs/Reports/REPORT-pi-conversation.md#p9a-run-discussion) starts Pi with the admitted Run question. Interrupt before writing, refuse a changed principal, then resume at the writer with the original source events and no new acquisition. The [work bounds](../tests/test_shared_anchored_turn.py) require zero turn copies for Run preparation and anchored answers.

[Accept from GM Run](../Docs/Reports/REPORT-pi-conversation.md#p9b1-accept-a-correction-in-run) uses the first Run decision to resolve a pending correction. Preserve the original playable edition, scene, notes and outcomes. A repeat returns the original passage. Explicit references, guests and lost access must never grant a source edit.

[Paraphrased evidence](../Docs/Reports/REPORT-pi-conversation.md#p9b2-compare-a-paraphrased-source) inside one broad citation must pass the original-account comparison. Test a competing paragraph, a clipped read and overflow. No page-wide fallback beyond the witnessed bytes.

[Offer from GM Run](../Docs/Reports/REPORT-pi-conversation.md#p9b3-offer-a-correction-from-gm-run) must preserve the original source through an amendment and surface switch. Require zero writes on offer, one on acceptance, none on retry and no change to the played edition. Exclude guest, scene-edit and explicit-reference requests.

[Session queries](../Docs/Reports/REPORT-pi-conversation.md#p10a-retire-the-live-query-transport) cannot dispatch a Graph agent. Verify malformed input fails before authorization, valid Graph context requires GM authorization and returns 410, and no retired request touches session storage. Exercise World questions and citations through the current conversation route. The [session service](../Docs/Reports/REPORT-pi-conversation.md#p10b-remove-session-dispatch) must not accept a Graph runtime or treat a session handle as retrieved evidence.

[Pending revision acceptance in Prep](../Docs/Reports/REPORT-pi-conversation.md#p8b2-accept-an-offer-in-prep) uses the prior correction and source even with an unrelated open Plan. Require one paragraph commit on acceptance. Require zero writes on explanation, revocation, changed target or unfinished comparison. Preserve dirty edits and original conversation identity. Reload and send a follow-up from the same Prep conversation. A visible link alone cannot prove that history is usable.

[Saved revision recall in Prep](../Docs/Reports/REPORT-pi-conversation.md#p8b1-saved-revision-recall) uses the same opening call. Repeat the accepted edit from an unrelated Plan. Verify the original passage link on reload, no second receipt, no writer and no Plan edit. Keep explicit operations and attached references out of this shortcut.

[Saved Prep scope and destination](right-action-intent.md#saved-prep-evidence-and-destination) share an opening ballot. A request to read another page can end in chat. A request to edit that page must keep its distinct destination. Verify that discussion of the current draft uses the supplied text, creates no reservation or proposal, and replays without dispatch. For a conflicting later write vote, request evidence in the first decision so a second decision actually runs. A conversation-only answer goes straight to the writer.

[Governed runtime controls](../Docs/Reports/REPORT-pi-conversation.md#route-controls) exercise the World Graph route through an alternate runtime on both surfaces. Preserve authorization, evidence and a single committed answer when replacing the loop.

[Signed-in Pi evidence](../Docs/Reports/REPORT-pi-conversation.md#p2-verification--2026-12-14-utc) covers both unsaved origins. Record distinct supporting ranges separately from the number of Graph assertion bindings.

[Build discussion](../tests/test_surface_native_build_ordinary.py) must continue from the committed opening through Pi. Kill the worker at terminal acknowledgement on saved and draft discussion, page proposals and image directions. Reopen the same proposal or image record and require the original completion on replay. Replay the original turn and require one writer, unchanged page and no repeated decision. For mixed reads, interrupt after a committed observation and verify that resumed Pi work respects the original grants.

At the [native proposal boundary](../tests/test_surface_native_build_ordinary.py), preserve short and long instructions exactly. Stop after proposal persistence and before turn completion. Live, expired and interrupted recovery must preserve the exact proposal, turn attempt and provider counts. An expired owner cannot complete directly.

[World read review](../tests/test_plan_jev_harness.py) must demonstrate a settled page leading to an answer, a clarification, or a second authorized read before streaming. Verify one metered review, rejection of substituted results and changed access, exact writer inputs and replay without a second effect.

[Pi worker tests](../apps/pi-worker/worker.test.mjs) check ordered World decision and selection callbacks and stop on failed or cancelled work. The [host checks](../tests/test_pi_world_loop.py) reject a changed dialogue digest and a lost worker before selection application. In both World origins kill Pi after durable completion but before its final acknowledgement. Require one answer, unchanged citations, one writer and exact replay.

[World discussion without work](../tests/test_plan_jev_harness.py) covers
streaming and HTTP replay from Build and Adventure. Drop delivery after
commit and recover the same cited turn by key. Reject a wrong conversation
and count one writer across delivery, readback and replay. Ask a fresh question
and a follow-up about a published assertion. Check that each cites the
assertion, replay reuses it, and the unavailable-source control makes no
claim. Deny unauthorized requests before retrieval. No editor, authoring or
save permission follows from discussion. On an unsaved page, ask by Enter
and Send, open a citation and reload. Check a follow-up in the same history.
Repeat an unpinned session-evidence question on saved Build and Adventure.
Assert one World dispatch with no work, no editor capture, no revision
read and no history fetch during submission. Keep pinned questions on the
saved path. Switch from saved Build to empty and verify the earlier source is absent.
Ask how a selected draft passage conflicts with a named World fact. Attribute
the passage to the draft and cite only the saved fact. Inspect the writer
request and verify no excerpt reaches retrieval or a subsequent ordinary turn.

On blank Build and Adventure, ask for opening ideas and check chat only.
Then ask to put one on the page. Verify one editable passage, undo and redo.
Repeat with typing during delivery. The newer text must win. On a new draft
ask for a title, then verify it survives reload without placeholder creation.

Select words inside one paragraph. Request a replacement, append a new
paragraph, then undo once. Verify the surrounding text and replacement.
Moving the selection away and back must invalidate an outstanding edit.
Replay the same outcome and check that no second edit appears.

Ask Build to add a section to this page. Reject links or a second heading.
Tag a location in Document context. Save, reopen the tag and check the
object’s related documents. A suggestion in chat creates no tag.

Ask for three scenes in this Adventure with a fight only if talks fail.
Use ordinary language. Leave formatting instructions to Buddy.
After reload, verify two independent destinations from one decision. Undo
before saving must remove the entire fork. A fresh question about the last
session should cite the recap and exclude both hypothetical outcomes.

Check Send, Enter and form submission against the same [availability decision](../apps/live-control-ui/src/agentInteraction/conversationAvailability.test.ts).
A mismatched World, unresolved send in the active conversation or stale question target must block submission. Keep drafting available and allow sends in unrelated authorized conversations.
A valid edit target does not make a stale evidence request valid. Opening
the composer alone must not capture the editor or start retrieval.

Opening the Adventure Prep conversation should make no committed Plan revision request. On first Send, verify the new conversation belongs to the selected World. An empty verified history needs no separate transcript read. If another tab has posted, show its reply. Switch to Build while the Plan revision check is pending and return to Prep. The unchanged draft should say “Message not sent.” A failed revision check, interrupted preparation, or timed-out save lock must leave the draft out of the submitted transcript. Editing the draft clears that notice. A request already dispatched can finish after navigation and must never receive that notice. [First Send checks](../apps/live-control-ui/src/planSurface/PlanSurfacePage.test.tsx) · [Navigation checks](../apps/live-control-ui/src/agentInteraction/WorldAgentConversation.planPlay.integration.test.tsx)

[D12](../Docs/Roadmaps/ROADMAP-conversation-recovery.md#d12-release-evidence--december-14) pairs a stale start and earlier unresolved turns with a newer question. Independently start a conversation, choose an option and type an answer. Require one dispatch per action, the correct question, preserved drafts and no replay of the old request. Repeat across reload and surface changes.

After an interrupted Adventure Run message, verify that history checks resume automatically on focus and reconnect, leave the composer available and never repost the turn. Inspect the retained request from Prep. No surface may promote that copy back to a send. For a committed Graph write, drop the acknowledgement again during continuation and verify both links from the original operation with exactly one original submission. Check the original IDs, session edition, World Graph scope, and preservation of any newer draft. [Recovery checks](../apps/live-control-ui/src/agentInteraction/WorldAgentConversation.planPlay.integration.test.tsx)

In Adventure Prep, clear question focus and refresh **Choose section**. Only headings fully inside the current Scene body should be offered. Verify that an inner heading selects its passage, and that the parent Beat and neighboring Scenes are absent before Send. Switch Scenes and reopen the picker. The previous headings must be gone even before refresh, including when the destination exists only in the draft. [Focused and whole-document checks](../apps/live-control-ui/src/planSurface/WorldPlanAgentReviewedEdit.integration.test.tsx)

While an exact World check is active, verify that history polling does not race it. After worker expiry, compare the [same Build or Prep turn](../tests/test_plan_jev_harness.py) in active messages, transcript, full history and saved outcomes. All should show an unconfirmed outcome without a new-attempt action. Check that the ledger retains its original attempt, a locked worker remains inconclusive and observing history dispatches nothing. Omit the editor excerpt from the browser copy and verify the server uses the original draft. Continue the exact expired revision at a verified pre-writer checkpoint and count one retrieval and one writer call across both workers. Repeat after acceptance and after claim with no retrieval events. Confirm an ordinary late first claim is refused and a follow-up still succeeds. Race two observers, reject a late completion and check that Graph receipt recovery cannot prepare or confirm a write.

Interrupt Prep during retrieval. Reopen it with no draft and with a newer draft, including a newly typed identical question. The submitted message must stay out of an empty composer and newer text must survive. Verify a proven pre-dispatch refusal restores the original unsent text.

Run the [process-loss matrix](../tests/turn_worker_loss.py) against a disposable APP clone and [kill the HTTP worker after Graph commit](../tests/test_graph_worker_loss.py). Compare provider calls with the healthy control. For [planned replacement](../Docs/Roadmaps/ROADMAP-conversation-recovery.md#signed-in-replacement--2026-12-13-utc), correlate acceptance, SIGTERM, commit and restart. Check one writer authorization, one response per SDK attempt and one completion per turn across Build and Adventure reloads. Require a single operation and matching node and relationship after two exact continuations.

Drop the reply to a signed-in World question and reopen the conversation. Expect automatic recovery by original client turn key with no manual check or resend. Verify the recovered origin, one durable row and one dispatch per authorized step. The check reads across an active-conversation switch. [Saved-turn recovery checks](../tests/test_saved_turn_recovery.py)

In a focused Plan card, use Scene context to add a reviewed graph reference under its role and open it in the existing World viewer. Verify the same reference projects in Play from the saved scene and that removing an explicit scene reference preserves the other scenes. Reject a cross-World choice or a stale active scene. [Focused scene authoring checks](../apps/live-control-ui/src/planSurface/planPlayableAuthoring.test.ts)

In Cards, use Rename card to change the active scene heading. Verify that the title remains linked to the same scene on save and that the scene body and adjacent source bytes are preserved. [Focused card editing checks](../apps/live-control-ui/src/planSurface/planCardEditing.test.ts)

For an unstructured saved Plan, open Outline, review the proposed cards, and set destinations before choosing Build cards from outline. Verify the original notes remain, a stale preview creates no cards, and the Outline lists explicit routes separately from the suggested card order. From a converted Plan, open a card, start the existing choice editor, or insert a named card before an existing scene from its Outline entry. [Plan authoring checks](../apps/live-control-ui/src/planSurface/planPlayableAuthoring.test.ts) · [Outline interaction](../apps/live-control-ui/src/planSurface/PlanSurfacePage.test.tsx)

The [action and retrieval decision](../Docs/Design/DECISION-action-and-retrieval.md) governs acquisition and the direct paths to these actions.

Seeded Graph searches admit at most the requested node budget in distinct seeds. Repeated seeds retain first-occurrence order. Verify empty discovery, missing seeds, exact-budget success, and rejection before a Graph read through the [direct API](../tests/test_native_graph_inspection.py) and [parent broker](../tests/test_graph_search_seed_resolution.py). The [mixed search fixture](../tests/test_native_graph_inspection.py) uses an incoming-only endpoint, a foreign-campaign seed, a missing ID and a four-node lexical cap. Against the same pinned Core fixture, complete reads went from six individual calls to two batches and subject-only reads from four individual calls to one batch. Provenance snapshot calls fell from eleven to five, with identical ordered results and source pins. Four-label Plan navigation went from four individual reads to one batch and from five snapshots to two.

Direct Graph HTTP reads authenticate the GM once per request, including complete-object and source-anchor reads. Verify the mounted handlers reuse the admitted principal, preserve typed request and storage errors, and deny a player before any Graph access. [Route contract checks](../tests/test_native_graph_inspection.py)

For selected Graph objects and search results, verify [shared support and capped anchor order](../tests/test_native_graph_inspection.py) with one supporter-index build per projection. Reviewed observations use the [first readable emitted anchor](../tests/test_reviewed_source_search_matches.py).

When inspecting a selected Graph entity, require one complete entity lookup and zero catalog listings. An admitted incoming relationship qualifies its endpoint. Isolated, hidden and missing entities retain the same public unavailable response; a stale World binding is refused before the lookup. [Pinned inspection checks](../tests/test_native_graph_inspection.py)

The [bounded recap geometry check](../tests/test_native_corpus_source_access.py) exercises the shared lexical producer. Verify that recap frontmatter has no match, heading-free passages reopen by exact UTF-8 extent, and a played passage following planning prose has its own handle. Score a citation against the selector on its producing catalog.

The [World conversation attachment checks](../tests/application_state/test_world_reference_identity.py) use controlled decisions. The shared opening presents only the kinds of selections. When Jev requests evidence, authorize each exact selection in its original World. A stale binding must leave valid siblings available even when node IDs match. Only verified reads can support citations. A retry retains the submitted selections. Signed-in verification remains open.

The [attached recap check](../tests/test_native_authored_source_references.py) verifies the exact published span selected by the person. Refuse a whole recap and a changed selector before text transfer, charge the attempt allowance, and reopen the committed span in its original revision.

The [attached Graph support check](../tests/test_surface_native_authored_references.py) submits a passage and Graph object from the same recap revision in both attachment orders. The passage keeps its submitted index and reopens exactly. The shared owner saves a partial read when the remaining budget cannot cover the Graph span. Run the same check for assertion and statement support.

For a selected Graph assertion covered by a lexical passage from the same attempt, check exact citation identity and reopening under the current Core grant. Count physical transfers separately from reused spans, and keep both the substantive cap and physical limit enforced. The fixed Q15 grant exposes the duplicate transfer that previously blocked later evidence. [Retained diagnosis](https://github.com/Drakosfire/DungeonMindBuddy/pull/6329#issuecomment-7574931787)

The [recap allowance check](../tests/test_native_corpus_source_access.py) refuses unverified extents and frontmatter, and preserves a stronger later match when two candidate passages cannot both fit. The [route-window check](../tests/test_native_source_candidate_scope.py) keeps split landmarks for one supported itinerary and leaves tied campaigns in lexical order. Use Q03 and Q09 to check retention under the shared limit before serving activation.

The [named recap passage checks](../tests/test_native_direct_source_selection.py) exercise a direct registered recap choice and the shared lexical choice. Direct selection contributes one matched published passage. Lexical discovery nominates published spans from the named revision, preserves other eligible sources, and reopens the selected spans after the durable section grant. A later direct selection of the same exact pin at the same source authority reuses the committed capture and issues no second body transfer. An advanced epoch requires a fresh read, and withdrawal yields no passage. Verify that a direct span which exceeds its remaining byte allowance is recorded as unavailable while eligible siblings stay in one bulk read. When only one transfer fits, verify that only that slot opens individually, later bulk results require the same current authority epoch, and a failed single settles only the preceding results. Check that missing coverage is explicit and saved citations reopen the exact UTF-8 bytes without a whole-source read of the named recap.

The [grouped source progress check](../tests/test_agent_context_trace_collector.py) verifies one ordered queued append for a committed group and a live label when each item starts. On interruption only the settled prefix can be marked read. Compare source progress App operations separately from the durable grants and outcomes.

The [source append transaction check](../tests/application_state/test_surface_native_acquisition.py) verifies that a selected-source grant is visible to another connection before I/O and a later transaction can roll back on the same connection. The [pending App schema check](../tests/test_build_source_free_protocol.py) refuses a schema mismatch before acquiring the Turn lock. The ordinary route should reuse the leased connection across its source grants and observations, with exact packets, reopens and commit counts.

The [writer selection prefix check](https://github.com/Drakosfire/DungeonMindBuddy/blob/061f169a6b531d499fdb0afe827cd4acfe090dd6/Docs/Design/DECISION-action-and-retrieval.md#reuse-the-locked-prefix-for-writer-selection) compares the authorization and closure suffixes against the full codec and refuses mutation by an open callback after the exact selection proof.

The [writer admission check](../tests/application_state/test_surface_native_writers.py) verifies one full execution binding when the detached slice exactly matches the locked prefix. A changed prefix or replay verifies the sliced prefix separately. Check the exact writer request, Rules inclusion and one-shot send in both paths.

The [ordinary published recap checks](../tests/test_native_direct_source_selection.py) verify that an eligible passage packet goes directly to writer authorization after retrieval, including when Build carries a working draft. Check that the exact draft reaches the writer once, the extra Jev call and its selection receipt disappear, exact citations reopen, and replay sends no provider requests. Check that a packet over the bound or with a whole-document read still uses the relevance decision.

The [opening checkpoint check](https://github.com/Drakosfire/DungeonMindBuddy/blob/061f169a6b531d499fdb0afe827cd4acfe090dd6/Docs/Design/DECISION-action-and-retrieval.md#use-the-shared-checkpoint-from-ordinary-builds-opening-authorization) verifies that ordinary Build stores the initial provider authorization and SDK entry in its shared suffix, with exact prompt capture and downstream recovery.

For ordinary Build discussion, verify that the opening request selects intent and source scope together. Anchored discussion skips source and Graph preparation. Source-required discussion reopens the exact citation with the same downstream writer request in a fixed comparison. A tied scope asks the author before acquisition, and placement-dependent edits retain their post-intent decision. [Opening checks](../tests/test_surface_native_build_ordinary.py) · [Intent and scope design](https://github.com/Drakosfire/DungeonMindBuddy/blob/061f169a6b531d499fdb0afe827cd4acfe090dd6/Docs/Design/DECISION-action-and-retrieval.md#intent-before-placement-and-source-preparation)

The [fresh Build claim check](../tests/test_surface_native_build_decision.py) keeps the working draft, trace origin and claim atomic. Compare the ordinary HTTP route with the same draft, provider inputs and citations. Check the locked draft reload separately from the claim and durable draft write. Race two claim attempts and fail after draft persistence to exercise the recovery boundaries.

The [shared Graph offer check](../tests/test_native_plan_assertions.py) compares exact cold and warm query bytes under one immutable Graph pin. Count assertion wire conversions independently of Core search and entity admission. A changed Graph pin rebuilds the digests. A record outside the exact parsed snapshot is hashed independently. Selected reads and citation reopening use the committed grant and current evidence authority.

The [native relationship read](../tests/test_native_plan_assertions.py) selects one known object and opens a relationship with the supported name of its other endpoint in the same grant. The [scope check](../tests/test_native_object_retrieval.py) excludes names from another campaign and incomplete endpoint reads.

The [pending Build dispatch check](../tests/test_build_source_free_protocol.py) verifies that dispatch reuses the prepared scope without a second Turn codec. Changed question, provenance, receipt or execution refuses the request before Jev transport. Locked App admission still verifies the scope and exact request bytes.

The [native ballot selection check](../tests/test_build_source_free_protocol.py) counts semantic wire verification in App authorization and selection recording. Selection uses the durable parent and wire digests. A substituted parent or wire still refuses the append, as do a changed protected response and a lost claim.

The [protected response projection check](../tests/application_state/test_agent_conversation_context_trace_postgres.py) verifies that both selection labels fetch only the current attempt's matching materials and trace binding. Duplicate captures remain visible to the verifier. Compare the database result bytes, exact Jev requests and exact citation reopens on the ordinary path.

The [pending Build dispatch check](../tests/test_build_source_free_protocol.py) verifies one exact protected response per native ballot and refuses a capture under another receipt. The [trace panel check](../apps/live-control-ui/src/planSurface/components/BuddyContextTrace.test.tsx) joins that raw response to the effective host action. Compare the protected writes and commits before writer-ready and check recovery after the settled source observation.

The [saved Play Graph reply check](../apps/live-control-ui/src/rulesLookup/playContextProtocol.test.ts) verifies the current audience metadata on a saved assertion with exact settled Graph membership. Mixed or malformed metadata fails. Qualify the full saved receipt and the ability to continue the conversation separately from opening a citation preview.

The [retrieval replay checks](../tests/test_agent_context_trace_projection.py) preserve the predicate and its direction relative to a recorded hop through the saved trace. The [live stream check](../tests/test_build_construction_stream.py) verifies the same fields appear on the observed hop. Missing predicates stay absent. These presentation fields require no additional retrieval or model calls.

The [prepared request capture check](https://github.com/Drakosfire/DungeonMindBuddy/blob/061f169a6b531d499fdb0afe827cd4acfe090dd6/Docs/Design/DECISION-action-and-retrieval.md#capture-the-prepared-request-and-its-authorization-activity-together) verifies one App append for the required exact prompt reference and its authorization activity on native dispatch. It covers prompt-only capture at the trace capacity boundary.

The [saved-scene Play control](../Docs/Reports/REPORT-send-to-saved-reply-observability.md#corrected-play-intent-live-acceptance) checks that a chat answer restricted to the loaded scene uses the discussion action. A separate source-required control checks that an allowed external lookup still prepares World sources and Graph.

The [ordinary Build source-scope controls](right-action-intent.md#explicit-build-surface-in-the-ordinary-intent-wire) verify `anchored` and `source_lookup`. Fresh shared-ballot discussion with a mounted draft and explicit references also offers `other_source_lookup` in the same opening, including read-only Sends without an editor write capability. That choice uses the admitted draft for current-page context and prepares evidence beyond it. `source_lookup` keeps exact saved current-page evidence eligible. An unclear task or a valid tie between top work choices uses opening clarification. A tied discussion scope stops before fresh acquisition.

The [locked batch-closure check](../Docs/Design/DECISION-action-and-retrieval.md#locked-selected-source-batch-closure) verifies that Build can close an already observed source batch with one pending owner validation, then replay the same closure without another append. The action and citation expectations still apply to the resulting packet.

An optional keyword vote alongside successful evidence reads must preserve Jev's explicit finish plan. Verify that recovery preserves the selected reads and skips the extra finish decision. An explicit review plan, an incomplete read or a selected discovery action must still advance retrieval. [Ordinary Build comparison](../tests/test_surface_native_build_ordinary.py) · [Plan App checks](../tests/application_state/test_surface_native_acquisition.py)

The [selected body batch check](../tests/test_surface_native_build_ordinary.py) verifies that pending Build's search and selected body transactions each use their own validated locked owner. Core I/O stays between the durable grant and observation, and the saved evidence reopens at the exact extent.

Published recap geometry uses bounded term nomination in the default ordinary source search. The [unnamed recap check](../tests/test_native_direct_source_selection.py) exercises the existing search and read actions with exact citation reopening and refuses full-body discovery for that recap. Older unnamed recaps need publication coverage before their legacy search path can retire.

The [published recap shortlist check](../tests/test_native_corpus_source_access.py) preserves rare name matches and explicit route priority. On a truncated search, inferred chronology breaks ties between passages with equal matched-term counts. Verify one nomination and one bounded open with the same transfer authority and explicit partial coverage.

The [ordinary Plan ballot check](../tests/test_agent_native_corpus_sources.py) keeps a bounded published passage alongside stronger legacy lexical matches. It exercises selection through the actual opening Jev request, one authorized passage read, and exact citation reopening.

The [anchored current-page edit control](right-action-decision-benchmarks.md#3-anchored-evidence-enforcement) separates optional page opens from catalog and Graph discovery. A resolved anchored edit skips optional saved-page opens. The complete zero-read workflow still needs evidence.

This is Buddy’s canonical action inventory. Follow the
[maintenance rule](../AGENTS.md#agent-action-catalog) when action availability,
workflow behavior, or verification evidence changes.

An **ordinary turn** uses Buddy’s product intent and provider routes in an
isolated or hosted setting. Record which setting and turn were observed.
**Component evidence** covers isolated owners, scripted rehearsals, or
prototypes. **Requested** describes the behavior to qualify. Record draft,
confirmation, mutation, and independent reopen individually. A successful
stage supplies evidence only for that stage.

| Action | Strongest verified boundary | Requested behavior or remaining proof |
| --- | --- | --- |
| Discuss, clarify, or brainstorm in chat | The opening Meat Mind dogfood produced a grounded reply with excessive retrieval. PA01 retains a Sheep discussion where Buddy offered an unsolicited insertion after prior page writing. A default-off guest Plan discussion slice exercises a real guest session, copied synthetic World, selected Graph object and source, sourced answer and citation with synthetic provider transports, including reset and cross-session denial. Guest Build and Play discussions also complete through their normal guest HTTP paths with synthetic providers and reject reset-during-writer responses. The [ordinary Play preparation fixture](../tests/test_play_authored_source_references.py) verifies zero World preparation for anchored discussion and exact source reopening after a lookup intent, using fixture provider responses. Signed-in production acceptance is pending. [Plan evidence](https://github.com/Drakosfire/DungeonMindBuddy/commit/c07d61a0f7c5276978d9b22eaf66ae837f32650d) · [Build evidence](https://github.com/Drakosfire/DungeonMindBuddy/commit/a6b33b5c3fba41da39e2e693a5233b172776fc11) · [Play evidence](https://github.com/Drakosfire/DungeonMindBuddy/commit/b2d3dee88735026dfbfa0a0efa023782314f25a9) A settled Build discussion with a published recap passage can forward an in-budget packet after exploring a whole Worldbuilding document. The [ordinary mixed-source control](../tests/test_native_direct_source_selection.py) checks exact citation reopening and the over-budget selection fallback. | Stay in conversation, ask a focused question when needed, reuse adequate admitted context, and offer zero page proposals. Verify guest discussion and Graph selection through the normal deployed UI with real Sizzek sources and provider; effects and streaming are not established by these synthetic tests. |
| Resolve a short Build clarification by selecting a choice | Signed-in production showed two source-specific choices after “Go ahead.” Selecting the saved-draft choice dispatched one continuation in the same chat. The reply and disabled choice survived reload. The independently labeled replay still found missed choice routing and scope errors. [Joined Build benchmark](jev-clarify-hill-climb.md#paired-qualification-of-the-contextual-opening) | Ask one focused question with distinct choices. Preserve the source and action limits in each clickable request. Selecting one should resume the same request exactly once. |
| Name a blank Adventure | [Mounted editor checks](../apps/live-control-ui/src/planSurface/PlanSurfacePage.test.tsx) cover empty title admission and stale suggestion rejection after manual input. | Offer a title only for a blank field on an unsaved draft. Preserve entered names, including “Plan”. |
| Copy a saved Build page into Adventure (operator) | The Build toolbar copies the active committed Markdown in the selected managed World and offers the [verified same-World Adventure link](https://github.com/Drakosfire/DungeonMindBuddy/pull/7006#issuecomment-7681649584) after success. Focused mounted checks cover the copied text, failure, dirty page and a foreign World. [Build-to-Plan delivery evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5685) | Verify the deployed paste, Plan preparation and Play reopen with the original Build page retained. |
| Research a topic with a saved Build page open | [Optional page controls](right-action-intent.md#optional-saved-pages) distinguish a World question from an explicit saved page request. Direct recap lookup preserves lexical fallback. | Check full-page bytes in the four-route qualification and reopen explicit page citations. |
| Revise a cited source from a blank page | [Signed-in Build and Prep](../Docs/Reports/REPORT-shared-retrieval-qualification.md#signed-in-elderwyld-checks) retained the source handoff through “Do it” and applied a separate literal opening. Check actual editor content. Free-form openings sometimes stayed in chat. | Run the [Mirathorn sequence](../Docs/Design/DECISION-action-and-retrieval.md#mirathorn-action-control) on both surfaces. Verify the direct save, exact change and durable Undo when authorized. Protect read-only targets. |
| Discuss a World from empty Build or Adventure | Pi keeps the opening, registered reads and projected answer in one invocation. Jev decides whether to research before loading sources. The [World route tests](../tests/test_plan_jev_harness.py) exercise direct replies, clarification, drafting, research, denial and lost delivery. | Require zero Graph or corpus preparation for direct replies, no extra finish call after a verified final Graph batch, and exact citation replay for research. Selecting a passage from an inspected document must exclude unrelated text on both surfaces. |
| Preserve a running Build, Plan or Play turn across lease renewal | The shared App claim service locks the exact conversation turn before checking lease expiry, then reconstructs the updated Turn once. The committed successor carries the same evidence with the current claim and checkpoint revision. [Renewal decision and checks](https://github.com/Drakosfire/DungeonMindBuddy/blob/061f169a6b531d499fdb0afe827cd4acfe090dd6/Docs/Design/DECISION-action-and-retrieval.md#lease-renewal-during-a-live-turn) | Prove expiry while waiting for the root lock and refusal for stale or foreign claims. Preserve exact checkpoint readback and saved reply delivery. |
| Show live activity and reconcile a saved reply | The shared conversation uses the admitted message row while work is accepted or running. Match terminal recovery and explicit details to their exact full Turn, preserving Build retry inputs and Play Run identity. [Delivery decision and checks](https://github.com/Drakosfire/DungeonMindBuddy/blob/061f169a6b531d499fdb0afe827cd4acfe090dd6/Docs/Design/DECISION-action-and-retrieval.md#reply-delivery-and-recovery-reads) | Verify zero automatic running receipt or retry reads, exact interrupted-turn completion, and unchanged citation reopening. |
| Verify the captured bytes before guarded provider dispatch | Pending App work uses one typed prompt reference from the trace store. The lookup checks across attempts for retained opening proofs and refuses duplicates before approving the same bytes. [Prompt proof decision](https://github.com/Drakosfire/DungeonMindBuddy/blob/061f169a6b531d499fdb0afe827cd4acfe090dd6/Docs/Design/DECISION-action-and-retrieval.md#app-proof-of-captured-dispatch-bytes) | Compare the projected read with the old full trace read and exercise wrong bytes and duplicate capture refusal. |
| Start a fresh guest session after expiry (operator) | Focused mount tests expose the action only on a reported expiry. The same-origin route creates a new session for an expired cookie and refuses active, unknown and conflicting credentials. [Guest recovery delivery evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5761) | Verify recovery and the released scene in the signed-out browser. |
| Start the prepared Apprentice Plan from guest Play (operator) | The mounted guest route offers its prepared Plan when no saved session needs to reopen. The existing session preparation path owns launch and saves the resulting Run. [Guest Play entry](https://github.com/Drakosfire/DungeonMindBuddy/pull/5758) | Verify the signed-out desktop Home-to-Play entry, explicit Start, and reopening The contract on the deployed release. |
| Download a saved Plan for a GM (operator) | The Plan toolbar downloads the displayed saved Markdown from the exact World Plan snapshot. The mounted check retains the complete Markdown and disables download on unsaved edits. [Plan delivery evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5688) | Verify the recipient opens the material as a Plan in their own World and starts and reopens its scene in Play. |
| Resolve an ambiguous Build paragraph placement | The [ordinary Build HTTP regression](../tests/test_surface_native_build_ordinary.py) checks that Build asks before acquiring evidence, then resumes the request to stage a proposal. The [isolated Stafl replay](../Docs/Experiments/FIXTURE-Stafl-retrieval-continuation.md) checks whole-page and paragraph answers on both the short and original Longmont corpus. Require one confirmed save and the same published passage before and after it, with zero full-document reads. The [editor regression](../apps/live-control-ui/src/buildSurface/buildComposeBridge.test.ts) exercises Build proposal review after plain Markdown reload discards temporary block IDs. | In the deployed app, verify that the answered request resumes, the proposal reopens at the intended paragraph, and the editor and saved page remain unchanged until acceptance. |
| Verify a name or account against World sources from Build | [BUILD-CORPUS-RESEARCH-1](#build-corpus-research-1) records a signed-in Build lookup and its reuse-only control. [Ballot check](../tests/test_build_intentional_response.py) | Re-run with unseen phrasing and a different fact when source routing or retrieval changes. Require actual source reads for research, an exact citation, and zero new reads on the reuse control. |
| Draft and edit in conversation | Revisioned conversation draft ownership shipped [in #3827](https://github.com/Drakosfire/DungeonMindBuddy/pull/3827). | PA03 must demonstrate two independently editable drafts and restore both edits after reopen, with zero page effects. |
| Propose a targeted edit, insert a table, then apply and save | PA02 retains a Sheep placement control. AW01 proves provider-free targeted Edge row save and reopen. A default-off guest slice separately exercises synthetic-provider proposal creation through guest HTTP and mounted editor review, insertion, save and reopen with mocked transport; session isolation, quota rollback and reset races have focused checks. [Guest evidence](https://github.com/Drakosfire/DungeonMindBuddy/commit/3b4cacedb11f75fc728f4bc3def7f38fe6124a43) The [native Plan turn](../tests/test_plan_jev_authoring.py) owns provider entry, completion and the proposal. [Historical World Plan actions](../tests/test_world_plan_edit_proposal.py) remain readable after the separate submission route is removed. | AW03 needs an ordinary six-NPC request, one reviewed table insertion in the exact location, and preservation of neighboring content. Verify the joined guest browser-to-server flow with a real provider and Sizzek in production. |
| Research and cite PDF evidence, then assemble Plan cards | The ordinary Conks Plan turn used 13 reviewed Events and returned 26 links to 13 PDF regions, all reopened. The full proposal covered 9 of 24 qualified items fully, 11 partially, and missed 4. The separate three-card aftermath slice saved and reopened after review and reorder. | Build and save the full playable Plan with choices, triggers, optional scenes, numbered cards, and exact source links. |
| Draft a standalone page from prior discussion and confirm it | AW10’s isolated ordinary Maelthor replay used zero new acquisition, kept exact retained citations, and saved/reopened one page with an idempotent confirmation receipt. The pending Build writer regression covers a 60-turn retained draft and exact replay without source materialization, plus a bound missing-detail reply and refusals for fabricated detail, missing review, and unbound citations. The local ordinary Build confirmation check also rejects revoked exact-source access, saves once with no new searches or body opens, and reopens the saved citations. It uses simulated providers. [Confirmation check](../tests/test_surface_native_build_ordinary.py) · [Release evidence](https://github.com/Drakosfire/DungeonMindBuddy/commit/26c79d5b874139082b5e15a3c357cb7e9118cb1d) · [Pending Build evidence](https://github.com/Drakosfire/DungeonMindBuddy/commit/1c7d831e2d28ec309963cd7f9aae54017bfbf251) | Keep the research contrast, stale and foreign review controls, and exact citation ownership checks. Qualify the current main path in the deployed app. |
| Create and save a lore page from a long chat | The signed-in Glassmere smoke saved and reopened a page from 14 prior turns. [Build deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46167726548). | [LONG-CHAT-PAGE-1](README.md#long-chat-page-creation) exercises the Build conversation action, review, confirmation, and reload with captured no-search checks. |
| Retrieve, adapt, preview, save, link, or load a statblock | AW09 has component evidence for draft review, variant save/reopen, confirmed link, and exact Combat admission. The joined rehearsal used scripted outputs. Build saved-statblock source support has a PostgreSQL contract for reviewed stored passage publication and exact text reopening, with the raw PDF loader disabled on both reads. [Build lookup](../tests/test_surface_native_build_ordinary.py) checks selection by name and stored evidence against the source recorded after opening. [Optional discovery](../tests/test_statblock_saved_revisions.py) skips a busy catalog and can retry after release. [World discussion](../tests/test_plan_jev_harness.py) discovers a selected accepted sheet from every origin and retains its exact link. Local Chromium checks used live models in Adventure and Home with a synthetic statblock service. Signed-in proof remains open. [Contract](../tests/test_native_threat_creation.py) [Evidence](../Docs/Backlog/IDEA-aw-workflow-capabilities.md) | Ordinary Meat Mind brainstorming through confirmed save, Edge link, independent discovery, and Combat load. Also qualify a new incidental NPC from a name and description in both Plan and Play. |
| Correct names and resolve existing identity | C2S30 supplies the observed corrections, possessive, and identity ambiguity used by AW02, AW04, and AW05. | Preserve original input, apply only the accepted occurrence, and reuse a reviewed identity without creating a duplicate. Qualify each boundary. |
| Verify support, publish, block, or replace | Reviewed PDF Event prep publication and exact citation reopening are proven component boundaries. C2S30 supplies the support-error fixture. | AW06–AW08 must distinguish safe refusal from verified publication. Replacement must preserve authored and shared material and keep the prior revision inspectable. |
| Prepare an image direction and open Image Studio | Build has live prompt preparation and history reopen. Plan can hand an editable image prompt to the studio. [Build evidence](https://github.com/Drakosfire/DungeonMindBuddy/commit/005de08547288f4cfdb594ec9a9da346148be0e8) · [Plan evidence](https://github.com/Drakosfire/DungeonMindBuddy/commit/6d1cd664c3982a1c1e811fe75b95f9f50c046f13) | Qualify the current route for illustration versus map purpose and prove that prompt preparation alone produces zero image jobs or page changes. If image preparation is unavailable, verify that Buddy can discuss the request without acquiring sources or making a page change. |
| Generate and place an image from the page and conversation | [CONVERSATION-IMAGE-1](README.md#conversation-to-image) joins the three mounted Build actions and records each boundary. | Signed-in production drafting and generation worked on a paragraph-only page. Signed-in production placement, save and reload passed on a freshly pasted paragraph page. The mounted case now also requires preservation of a neighboring list. The mounted list case passed. Verify the original saved Markdown escapes and list remain intact through signed-in placement, save, and reload. |
| Generate, preview, and save artwork | Hosted Buddy supports World-owned generation and save. Guest Build uses the same operator-controlled Image Studio with a session-owned private library when enabled; the guest release does not enable public CDN save. [Guest scope and tests](https://github.com/Drakosfire/DungeonMindBuddy/pull/4684) · [Generation](https://github.com/Drakosfire/DungeonMindBuddy/pull/3946) · [Save](https://github.com/Drakosfire/DungeonMindBuddy/pull/3944) · [Live benchmark](../Docs/Benchmarks/BASELINE-old-bath-house.md) | Guest evidence combines fake-provider mounted HTTP with a mocked-transport Build Studio placement, save and reopen test. Verify the complete workflow with the real provider in production. |
| Save a reviewed Adventure suggestion (operator) | [Shared history](../Docs/Design/DESIGN-world-conversation-cutover-inventory.md#c3--saved-adventure-suggestions) keeps final outcomes and opens unfinished suggestions on the original document. [Mounted Plan Save race coverage](../apps/live-control-ui/src/planSurface/WorldPlanAgentReviewedEdit.integration.test.tsx) checks that a view change before application retains the recovery hold without changing the editor. | Verify the same recovery behavior through the deployed Plan workflow. |
| Add and follow a scene button in Cards | Right-click a focused Plan card, name a scene button, and choose an existing scene. The saved option shares its destination with Flow outline and Play. | Verify saved Markdown preserves neighboring scenes, undo and redo work in the focused card, and following the button changes only the Plan preview. |
| Edit, place, or move artwork | Plan Toolbox opens the World image library or generation. Plan right-click offers those choices and places after the chosen block. Checkpointed Build image moves have replay and transaction rollback coverage. Exact existing-image moves have mounted Review, Apply, Save, and cold-reopen evidence. Contextual regeneration has implementation and instruction-recovery evidence. [Move evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/6589) · [Regeneration evidence](https://github.com/Drakosfire/DungeonMindBuddy/commit/1447a1fde55932fe8395dd99a88124d02f212d08) | Qualify live image-to-image and new-image variants with exact source ownership, explicit Apply, and reopen. |
| Prepare map, reference objects, and scene-aware NPC art | The Conks prototype provides design evidence for linked map markers and scene references. Saved variant portrait binding has separate product evidence. | Excerpt or generate a map with navigable location nodes, support editable Items and rollable Tables, and surface art automatically for an NPC identity in the current scene. |
| Inspect an adventure’s flow and open a scene card (operator) | The [outline check](../apps/live-control-ui/src/shared/AdventureFlow.test.tsx) follows authentic option labels through a fork and rejoin, keeps the current-scene marker, and restores outline scroll. | Verify authored paths in Plan and a captured Play run using the Hempholm fire route. |
| Insert a scene on a Plan path (operator) | The [editor regression](../apps/live-control-ui/src/planSurface/planPlayableAuthoring.test.ts) splits one selected activation, preserving its option, other targets, and suppressions. It reopens the saved Markdown and rejects a stale path. | In deployed Plan Contents, insert a scene between a choice and its destination, reopen the Plan, and follow both connections in a fresh Play run. |
| Run a prepared scene, load Combat, record notes, and carry forward played history | Isolated controls exercised loaded Guardian mechanics, a combat round, a resource change, scene notes, and cited Event readback. | Prove the joined flow with PCs and saved mechanics, a departure from the Plan, reviewed recap publication, and a cited fresh follow-up. |

### Additional shipped action and operator boundaries

This audit compared the mounted server route inventory, Build and Plan work
choices, delivery record, and retained reports against the existing PA/AW
cases. Product owner actions include explicit buttons and confirmations.
Their availability does not establish that the model can select or execute
them on an ordinary conversational turn.

| Capability | Verified boundary | Decision checkpoint to qualify |
| --- | --- | --- |
| Start a saved Plan as a session in a provisioning World (operator) | The [focused HTTP/database test](../tests/test_play_creation_authorization.py) exercises session preparation, creation, replay, stale content, foreign-owner denial and missing binding without a published Graph. A deployed trial started and reopened a session with an opening Scene after Graph initialization. | Verify the deployed provisioning-World path separately; this is not evidence that Buddy selects the action. |
| Prepare ordinary Plan notes for Play (operator) | The [Plan editor tests](../apps/live-control-ui/src/planSurface/planPlayableAuthoring.test.ts) preserve authored content while adding playable Beat and Scene structure, and the [mounted Plan test](../apps/live-control-ui/src/planSurface/PlanSurfacePage.test.tsx) exercises preparation, saving, and opening the saved Plan in Play preparation with synthetic transport. A deployed trial prepared the prose, added an opening Scene, and started and reopened a session with its notes intact. | The trial used the existing Beat-only Plan and added its Scene; verify fresh prose-to-Scene preparation in production. This is not evidence that Buddy chooses the action. |
| Create and connect objects in an owned Graph (operator) | The [hosted Graph boundary tests](../tests/test_hosted_native_graph_access.py) exercise owner-scoped prepare, confirm, recovery, and isolation against synthetic persistence. A deployed trial created a person and showed it again after reload; the [connection receipt tests](../tests/test_native_graph_explorer.py) check that confirm and replay identify the exact visible assertion even when neither endpoint is new. A hidden or mismatched edge retains committed status without a link. | Verify a deployed connection in the ordinary signed-in Graph; this is not evidence of a Buddy-selected action. |
| Edit the examples in a fresh Build draft (operator) | The [mounted Build check](../apps/live-control-ui/src/buildSurface/BuildSurfacePage.test.tsx) verifies a bundled illustration, table and semantic blocks in the editor, removal and draft recovery, and Markdown round-trip. Nothing is created on arrival. | Verify the signed-out workflow through Save and independent reopen. The illustration requires no provider or media-library access. |
| Start, discard, and save a local Build page (operator) | The [Build navigation check](../apps/live-control-ui/src/buildSurface/BuildSurfacePage.test.tsx) opens a fresh editor without a create request, verifies independent browser drafts, and exercises Save, Delete draft, Open and Import in the Build toolbar. The World picker appears at save for a signed-in local draft. | Verify the deployed toolbar actions, draft discard and World assignment paths. |
| Register a missing recap campaign (World owner) | The [hosted ownership test](../tests/test_hosted_native_graph_access.py) checks explicit creation, foreign-owner denial, stale-page refusal and repeated save. The [Core recovery test](../tests/test_native_recap_source_admission.py) retries an ordinary save after the campaign commits and the page write rolls back. | Create the two campaigns in the disposable World and confirm campaign and session settings after reload. |
| Navigate between Buddy surfaces (operator) | The [shared header checks](../apps/live-control-ui/src/App.guestEntry.test.tsx) keep the same header and links through page admission, denial and World changes. The [guest checks](../apps/live-control-ui/src/App.guestBuild.test.tsx) retain the header when entering and leaving the guest workspace and reuse one World bootstrap across Build, Plan and Play. Saved-page denial and observed expiry still gate access. | Confirm the persistent header across the deployed desktop routes and one World bootstrap for a visit across the guest authoring tabs. |
| Open a World from a signed-in start (operator) | [Mounted App checks](../apps/live-control-ui/src/App.guestEntry.test.tsx) exercise direct World selection in Home and Graph and ensure unbound surfaces read only the account's World list. | Check the first view with an existing World and creation availability before entering Build. |
| Open, place and return to World conversation (operator) | [Replacement shell checks](../apps/live-control-ui/src/agentInteraction/WorldConversationShell.test.tsx) cover the shared dock, its page shortcut, draft isolation and return focus. [Bare Home](../Docs/Design/DESIGN-world-conversation-cutover-inventory.md#c3--access-on-every-managed-route) accepts messages during World discovery and rechecks an explicit choice for both local and hosted accounts. | Open from Home and a page control. Move the dock during a reply. Close and reopen across Build and Adventure before and during play. Verify one composer, one reply, route drafts and keyboard focus on desktop and narrow screens. |
| Choose a saved Build page for Buddy (legacy) | The mounted [empty Build conversation test](../apps/live-control-ui/src/agentInteraction/WorldAgentConversation.planPlay.integration.test.tsx) checks the disabled composer, document-picker focus, saved-page selection and return to empty without sending or creating a page. The unavailable empty-state source-actions control was removed. | At cutover keep the picker and verify an ordinary question works before document selection. Selecting a page alone must never dispatch or create work. |
| Look up public Rules and cite them with World evidence | Native Plan Rules tool accepted on local Buddy. Rules authority and World evidence have separate owners. [Plan Rules evidence](https://github.com/Drakosfire/DungeonMindBuddy/commit/49e319b820814cd3351165ee74fc6fe0d40df1e4) | Use Rules for a mechanics question, World sources for campaign history, and both when requested. Verify citation ownership and no Rules call for a lore-only control. |
| Ask Buddy about a card while looking ahead in Play | [Signed-in Run Send](../apps/live-control-ui/src/planSurface/WorldPlanAgentConversation.worldHistory.test.tsx) must retain the visible World conversation, pointer revision and last completed reply through reload. [Switching conversations before admission](../tests/test_saved_turn_recovery.py) must reject stale Send before inference even on an unchanged Run. [Play context checks](../tests/test_agent_play_surface_context.py) cover a separate inspected Scene in the exact saved edition. The [receipt checks](../apps/live-control-ui/src/rulesLookup/playContextProtocol.test.ts) bind the current and inspected scene independently. | Inspect the caretaker raid while the party is firefighting. Ask which card is open and where the party is. Confirm the answer distinguishes both and the current scene stays put. |
| Reopen a saved authored passage from a Plan answer | The [claim boundary](../tests/test_build_related_pages.py) verifies a unique quote against the original UTF-8 bytes. The [saved reader check](../apps/live-control-ui/src/planSurface/components/SavedCitationAnswer.test.tsx) opens the pinned passage after reload and refuses a digest mismatch. Ambiguous quotes retain the full-document citation. | Ask about a saved adventure passage in deployed Plan, reopen the conversation, and check the cited text and revision against the source. |
| Read saved authored pages from one Build ballot | The [ordinary Build read](../tests/test_surface_native_build_ordinary.py) verifies ordered records and exact reopening for two pages with normal access, a missing corpus head, and a missing Graph head. One shared ballot owns the selection. If the second read fails, the execution saves the first pinned read and sends no writer request. | Select two saved pages through an evidence-seeking Build turn. Verify one saved-page settlement, both citations after reload, and no change to either page. |
| Read an optional saved page with an explicit authored reference | The [ordinary Build regression](../tests/test_surface_native_build_ordinary.py) verifies shared selection and exact page reopening. A lookup beyond the mounted draft skips the current-page section catalog. A request for exact saved current-page evidence still reopens its pinned revision after the page changes. The anchored draft skips optional discovery. | Attach an authored reference to a fresh Build Send with a mounted draft. Ask for a separate saved page and verify shared selection, zero current-page section offers and reads, and exact citation reopening. |
| Discuss the mounted draft and an attached authored reference | The [ordinary Build regression](../tests/test_surface_native_build_ordinary.py) requires one intent call, zero retrieval ballots, and exact citation reopening for attached Graph objects and source passages. | Use only the mounted draft and an attached reference. Reopen the cited evidence from the saved reply and confirm no optional discovery. |
| Read saved pages and bounded passages from the first Build ballot | The [ordinary Build mixed-ballot check](../tests/test_surface_native_build_ordinary.py) verifies one completed source nomination before the first ballot, one commit for selected page outcomes and passage grants, exact citation reopening, and refusal to proceed after an interrupted discovery grant. | Use a source-required discussion with saved-page offers. Verify the first ballot can select both source kinds and that the anchored control skips discovery. |
| Ask and resume clarifying questions in conversation | [Quotation and explanation](right-action-short-followup.md#quoting-an-earlier-question) must use the original dialogue. Clarification is an existing intent and inline conversation response. Retained [conversation-first cases](conversation_first/cases.py) cover asking first, staying off the page, and proceeding after the user answers. The [duplicate-question delivery slice](https://github.com/Drakosfire/DungeonMindBuddy/pull/4652) verifies native completion replay; a synthetic local app retry rendered the question and accepted its answer, but the subsequent suggestion failed to complete. A focused ordinary Build HTTP fixture with synthetic provider responses verifies that ambiguous placement asks one question before source acquisition, even when the opening requests a lookup. [Stafl replay fixture](../Docs/Experiments/FIXTURE-Stafl-retrieval-continuation.md) | Verify that both open questions and answer fields survive reload with or without introductory prose. Suppress the no-answer fallback when the questions are the reply. Keep superseded and different-page answers disabled. Qualify continuation with ordinary-turn evidence. An unanswered preference calls for a question, with no retrieval or page proposal. Keep the request and the user's answer bound to the same workflow. When the writer returns one grounded multiple-choice question, verify that selecting an option continues the saved request once in the active Build thread. Exercise duplicate, superseded, and cross-page choices at admission. Preserve each contextual option’s full continuation request across compact and full transcript reads. Send the displayed continuation or ordinary option verbatim with the saved turn, pointer and index. Reject altered answers. Never interpret a choice as a direct Graph command. Verify that a direct contextual reply or question completes without source acquisition. Send written Build answers directly from the saved question. Preserve positions for skipped questions, unrelated composer content and the active turn binding. Keep the ordinary composer available for free-form follow-ups. |
| Create a connected page from a saved origin | Saved-origin review owner, UI and readback were delivered. [Connected-page evidence](https://github.com/Drakosfire/DungeonMindBuddy/commit/55e37ac687c39a754bdc70dd6b8afc16fd0ec178) | Contrast standalone page, connected Location page, and current-page edit. Verify destination, exact origin link, confirmation and independent reopen. |
| Create a connected object and link it to a second target | [OM04 interrupted composition](old-mill.md#om04-interrupted-composition) verifies two ordered saves, one creation and a fresh lookup after HTTP process loss. Signed-in Prep also verified each link after reload. | Require the original person and both exact edges after reload. Never repeat the creation. A stale second step must preserve the first receipt and explain partial completion. |
| Add a standalone Graph object | Governed requests require the shared opening to select Add before argument binding. [Check creative discussion across origins](../tests/test_plan_jev_harness.py) without parser entry. [J02 local and signed-in Add](old-mill.md#om04-standalone-control) verifies the type, name, receipt, interrupted reply and reload from unrelated Prep. | Require exactly one node, an explicit null assertion, one node link and zero edges. Test incomplete names, a duplicate with trailing “please”, clarification and a lost confirmation. |
| Connect two existing World objects | After selection of a directed catalog alliance, accept literal GM evidence “ally” or “allies” for that same pair. A participant name or assistant suggestion alone cannot supply the relationship. [Unresolved direction](old-mill.md#om03-unresolved-direction) requires the right fixed participant and the correct side for the alternatives. [Graph freshness](old-mill.md#om03-graph-freshness) requires ordinary navigation after both save and Undo. [Direction evidence](old-mill.md#om03-direction-evidence) must reject a contradictory derived role before freezing an effect. [Registered traces](old-mill.md#om03-registered-selection-and-trace) require the exact assertion on verified Connect. [Undo](old-mill.md#om03-undo-in-chat) must reverse only the original contribution, retain the transcript and suppress obsolete links after reload. [Migration and evidence](old-mill.md#om03-s2-upgrade-and-evidence) cover answering a pre-upgrade card, rejecting all matches and repeating an exhausted hint after reload. [Directed fact readback](old-mill.md#om03-directed-fact-readback) uses ordinary Graph assertions. Score verified saves, reopened citations and the meaning of the fresh answer separately. [Whole pair selection](old-mill.md#om03-whole-pair-selection) requires exact directed effects before separate readback scoring. [Graph guidance](old-mill.md#om03-graph-guidance) passed 4/4 local advice requests and four hypothetical no-write controls. [Decision audit](old-mill.md#om03-decision-audit) saw 61/65 effects and five separate decision passes. [Saved Build source checks](old-mill.md#om03-saved-build-source-scope) now include both permission configurations. [Directed corrections](old-mill.md#om03-directed-corrections) passed 8/8 focused repeats across four origins. [Hosted corrections](old-mill.md#om03-retry-accounting) survived reload, but the writer cited an unrelated edge in a fresh lookup with seven competing patron relationships. [Competing relationship lookup](old-mill.md#om03-competing-relationships) regressed to 3/4 after an initial clean pass. The [larger network](old-mill.md#om03-relationship-perspective) reproduced the hosted inverse. Require correct prose and the exact edge citation for both directions. [Whole facts](old-mill.md#om03-whole-facts) records 12/12 focused passes including competing names, reversal and exact role after earlier failures. The contextual-name sample expanded from 4/4 to 6/6 locally, including mixed spelling and namesake conflicts. #7390 passed the final 4/4 replay and the signed-in heading and reversal after reload. [Scoped answers](old-mill.md#om03-scoped-answers) require a single continuation linked to the admitted question. A second opening vote fails even when the final edge is correct. [Shepherd](old-mill.md#om03-shepherd) checks the persisted `ask_user` choices on reload. The shared chat card binds a selected key to the visible question. Require zero inference on selection and cancellation, one scoped decision on a descriptive answer, and independent readback of the exact assertion. Rejection retires the offered set. An admitted exact name skips ranked search. Each other distinct hint may search once per Graph revision. Even one new result requires selection before a write. Recap readback checks the published name assertion separately from the edge. Missing support must never produce a guessed identity. [Admission](old-mill.md#om03-conversation-admission) matched four origins to the same owner and saved turns. Signed-in checks verified cross-surface resolution and cancellation. [Durable identity sample](old-mill.md#om03-durable-identity-sample) saved the intended direction in four local origins but repeated the opening vote. [Conflicting names](old-mill.md#om03-conflicting-patron-names) require exact direction and no premature effect. [Conversational baseline](old-mill.md#om03-conversational-baseline) and [post-removal panel](old-mill.md#om03-post-removal-panel) show 37/65 → 65/65 mechanical passes and 57/57 post-removal Connect decision checks. J01 Connect closed. [Graph withdrawal](old-mill.md#om03-graph-withdrawal) covers the owner. [Mounted Undo](old-mill.md#om03-undo-in-chat) verifies the restored result and lost acknowledgement. [Saved difference](old-mill.md#om03-saved-difference) checks keyboard inspection and both destinations after recovery. [Requested preview](old-mill.md#om03-requested-preview) and [registered recovery](old-mill.md#om03-registered-recovery) cover corrections and interrupted owner dispatch. [Shared questions](old-mill.md#s3a-release) covers exact selection, reload and cancellation. [Shared discovery](old-mill.md#om03-shared-discovery) checks authorized and withheld menus, majority, preview and cross-origin dispatch. [#7420](https://github.com/Drakosfire/DungeonMindBuddy/issues/7420) tracks the reversed relationship in a fresh signed-in answer after selector removal. [Frozen Connect](old-mill.md#om03-frozen-connect) checks first commit and lost acknowledgement without a second decision. [Loaded Build Retry](old-mill.md#om03-loaded-build-retry) verified patron direction and receipt replay locally. [Signed-in clarification](old-mill.md#om03-clarification-release) verified a changed role in Build and a contrasted name in Adventure. [Binding controls](graph_binding/README.md) include [advice versus authorization](graph_binding/README.md#advice-contrast), verified only with supplied candidate names. The [directed binding tests](../tests/test_pi_graph_connect.py) exercise inverse direction, overlap and no-write choices after admission. The [OM03 boundary checks](../tests/test_pi_graph_connect.py) use an unrelated Plan, scoped Jev choice, named Pi call and Graph receipt. [Hosted directed binding](old-mill.md#om03-hosted-directed-binding) verifies the commanded direction and fresh lookup of the same assertion. [Isolated reply loss](old-mill.md#isolated-om03-3-replay) joins both to original-turn recovery. | Run [hypothetical recall](old-mill.md#om03-hypothetical-recall) without a write or citation. Send the direct request, hypothetical, choice between competing names, replacement pair and [clarification variants](old-mill.md#om03-identity-clarification) across saved and empty Build and Adventure. Verify source, predicate, destination and unchanged nodes after reload. [Kill the worker after commit](../tests/test_graph_worker_loss.py) and again during receipt lookup. Check a single saved edge. Interrupt before journal reservation and require no uncertain effect. Discard stale hint results on publication and preserve the unaffected directed fact. For a verified but hidden assertion require a closed card without a link. Inspect the interrupted invocation and recovered receipt for the same operation ID. Ask what was just saved in the same Prep chat. Require the previous result without a second write or an unrelated Plan citation. |
| Create and connect from signed-in Build chat or empty Adventure | The shared opening selects this operation before domain validation. Verify the [durable claim after worker loss](../tests/test_graph_worker_loss.py) and count both opening and argument calls. Historical [OM04](old-mill.md#om04-atomic-creation) exercises one Jev choice and one atomic Pi action from unrelated Prep. The new node and directed edge must share a commit. | Verify both records in one commit from both empty surfaces. [Test interrupted delivery](../tests/test_saved_turn_recovery.py) with the same operation key. Check ambiguity, hypotheticals and quoted instructions without mutation. Drop the response after commit and check that retry recovers the original receipt with links to both saved records. Ask about the relationship from a fresh signed-in conversation to verify retrieval. [Graph boundary tests](../tests/test_native_graph_explorer.py) |
| Review and publish relationships or manual World knowledge | Build's relationship review and native confirmation, hosted owner publication, and exact Worldbuilding support review have shipped. [Relationship confirmation](https://github.com/Drakosfire/DungeonMindBuddy/pull/3322) · [Exact support review](https://github.com/Drakosfire/DungeonMindBuddy/pull/4614) | Contrast suggesting a relationship, reviewing an exact edge, and explicitly confirming the publication. Missing support or ambiguous endpoints must hold the mutation. |
| Review and continue a multi-step work plan | The ordinary continuation rehearsal saved edited selected and deferred steps, reloaded them, and ran only the explicitly continued discussion step. [Continuation evidence](https://github.com/Drakosfire/DungeonMindBuddy/commit/37094fc34cde26528bc36ba79d21687b33576eb5) | Select one step while leaving another deferred, interrupt after acceptance, and recover without starting the deferred step or repeating a durable action. |
| Add Choices and Options to a Plan | Ordinary Conks authoring, Save and reload preserved the surrounding saved content. The later Start Session control was blocked in that rehearsal. [Choice evidence](https://github.com/Drakosfire/DungeonMindBuddy/commit/6236c1ad348709f4003de2d3de30488413db8fac) | Use an option for a branching outcome and prose for ordinary scene detail. Confirm that pre-existing prose stays in its original scene. |
| Add a connected choice to a selected scene | In Plan's Document view, **Prepare [scene] → Add a choice** saves two labeled outcomes with existing or new scene destinations. A new scene can rejoin a prepared scene. The mounted editor test verifies that Flow shows both routes from the selected scene. | Verify the saved destinations and any rejoin after reopening. A single undo removes the choice and any scenes it created. |
| Save and place an unplaced scene idea | In Plan Document, **Scene ideas** saves a title with the Plan outside the playable scene list. **Place before** then **Place scene** moves the title into the Plan and removes it from the idea list in one edit. | Reopen before placement and verify the idea is saved without a playable scene. Place the idea and verify the new card order and neighboring cues. |
| Assign Plan and Scene context | Add a World reference under **Plan context** for all cards, or **Scene context** for the selected card. Play shows both scopes from the captured revision. | Change scenes, reopen the Plan, and verify reference scope and isolation. |
| Offer registered actions during GM Run | [Opening checks](../tests/test_conversation_opening.py) use a synthetic second registration. Require an admitted conversation, the exact Run action and matching selection, and a majority for a write. Withdraw the registration and verify that it disappears. Connect stays outside Run. [Run transfer and retry](../tests/test_plan_jev_harness.py) exercise the stored claim, atomic rollback, receipt verification and all history reads with a synthetic owner. Require an identical difference across reads and reject foreign receipts. Removing registration preserves the answer without action controls. [Mounted reply checks](../apps/live-control-ui/src/planSurface/WorldPlanAgentConversation.worldHistory.test.tsx) cover lost acknowledgement and mismatched Run history. No live passage action claimed. | [Ordinary Run discussion and reload](old-mill.md#gm-run-question-admission) passed. Exercise the registered answer with a live passage before qualifying edits. |
| Start Play from the saved Plan | Use **Prepare for Play** to turn ordinary notes into scenes. Connect choices, attach passages, and prepare encounters from the scene. Once saved, the Play triangle starts a session using the exact saved Plan and its prepared encounters. | Verify the correct revision, opening scene, routes and encounters in Play. |
| Attach a verified text passage to a Plan cue | From the Plan navbar, use **Add source passage** to select and preview a section of a saved document in the World, then use **Add passage to** the named scene. Alternatively, **Ask Buddy for sources**, open the answer’s citation, and use the same scene action. **Copy Plan citation** remains available for specific placement in Plan Markdown. | Open the link from a reopened card and from Play. Verify that a changed, unavailable, or differently scoped passage produces a clear error, and opening the passage leaves the Plan untouched. |
| Continue to the selected outcome's scene in Play | The mounted cockpit test records an outcome, then uses **Continue to [scene]** to save a separate progress update. | Confirm that selecting the outcome leaves the party in place and that continuing preserves the selection and other saved progress. |
| Insert a cold open before a Scene | The [Plan authoring check](../apps/live-control-ui/src/planSurface/planPlayableAuthoring.test.ts) inserts before the selected Scene heading and round-trips the new order with the original cues and option intact. | In Plan Document, place the cursor in the first Scene heading, choose **Insert Scene before this one**, name it, save, and reopen in Play. Verify the opening order and existing choices. |
| Save Buddy’s first suggestion in a title-only Plan (operator) | The [review check](../apps/live-control-ui/src/planSurface/agentEdit/PlanPageProposal.test.tsx) shows the below-title placement and submits the matching root capture. The [editor check](../apps/live-control-ui/src/planSurface/agentEdit/planAgentEditProposal.test.ts) reopens the captured result and prepares it for Play. Explicit selections and Plans with existing body text keep their original targets. | Qualify a real hosted first suggestion: save once, reopen with the same sole title, and prepare the result for Play. |
| Choose between repeated headings when attaching a saved source (operator) | The [source picker check](../apps/live-control-ui/src/planSurface/components/PlanSavedSourcePicker.test.tsx) verifies that preview changes reuse one parse and the display labels distinguish the choices while saved passage IDs still resolve exact text. | In a Plan with repeated source headings, attach each and reopen both citations from a captured Play card. |
| Ask Rules Lawyer in the Toolbox (operator) | Explicit book, read-only hybrid search and the guarded fast discussion writer. [Boundary tests](../tests/test_published_rules.py) | Keep World content outside the request. Check a compound question, a follow-up, a missing passage, a stale edition and an unbound citation. A draft is provisional until the answer binds each claim. |
| Look up Enlarge/Reduce at the table (operator) | Open Toolbox in Play, then choose the spell source in Rules Lookup. The [HTTP check](../tests/test_rules_lookup.py) proves the combined concentration and damage question returns the two exact SRD pages, and an out-of-scope spell returns no evidence. | Open both citations in the deployed tower scene and return to the same saved fight. |
| Ask for a scene ruling in Plan or Play (operator) | The [mounted composer check](../apps/live-control-ui/src/agentInteraction/WorldAgentConversation.planPlay.integration.test.tsx) submits through the existing Plan or Run owner and asks Buddy to open exact supporting sections when tools are available, identify applicable exceptions, and label document-level fallback. The [source navigation check](../tests/test_native_reference_navigation.py) verifies that a full-document read leaves matched exact sections available for a subsequent selection in Plan and Play. | Verify an applicable public rule and an underdetermined adventure conflict on deployed desktop, including exact citation reopen and preserved Play position. |
| Place a saved statblock beside a Plan cue (operator) | The editor inserts the same-World exact revision as a portable link. The scene reader opens it inline on disclosure, preserves its full-source link, and refuses other Worlds. [Editor check](../apps/live-control-ui/src/planSurface/planPlayableAuthoring.test.ts) · [Reader check](../apps/live-control-ui/src/markdownReader/ReadOnlyBodyContent.test.tsx) | Insert a saved creature from the deployed Plan picker, then expand and reopen its captured scene statblock in Play. |
| Insert a reviewed World reference after a Plan cue (operator) | The [editor check](../apps/live-control-ui/src/planSurface/planPlayableAuthoring.test.ts) verifies same-World placement, rejects a moved cursor, and preserves neighboring text on round-trip. The [Play check](../apps/live-control-ui/src/playSurface/currentMoment/PlayCurrentMomentCockpit.test.tsx) verifies World-scoped lookup and return to the active scene when the object is unavailable. | Choose an object in the deployed Plan picker, save and reopen, then open its object in one dialog from the captured card in Play. If a unique matching Build page exists, follow its link to the saved document. |
| Stage a delayed combatant (operator) | The Plan roster can retain an undefeated combatant outside the turn order. Play copies that state at encounter start. The GM brings the combatant in explicitly. [Roster check](../apps/live-control-ui/src/combat/CombatRosterTable.test.tsx) · [Initialization check](../tests/test_scene_reinforcement_initialization.py) | Prepare a waiting actor, start the captured fight, advance before entry, bring the actor in, then save and reload. |
| Insert a prepared roll table after a Plan cue (operator) | The [editor check](../apps/live-control-ui/src/planSurface/planPlayableAuthoring.test.ts) validates ordered complete ranges, rejects a changed cursor, and round-trips the table beside its original cue. | Use the deployed Insert roll table form, save and reopen the Plan, then roll on the captured scene in Play. |
| Roll from a prepared table in a Scene card | The [shared card check](../apps/live-control-ui/src/shared/SceneCard.adapters.test.tsx) rolls from an independently folded table, highlights the matching row, and restores the result on same-run reopen in this browser session. Another Run remains isolated. | Verify **Houses lost** inline on the deployed Firefighting card. Saved roll receipts belong to the separate Prepared tables workflow. |
| Add and rejoin a fork during Play | The [Run admission checks](../tests/test_play_session_forks.py) reject foreign destinations and require the saved rejoin target. The [cockpit check](../apps/live-control-ui/src/playSurface/currentMoment/PlayCurrentMomentCockpit.test.tsx) verifies save for later, enter, reopen, and rejoin through the existing progress controls. | Create and enter a fork during a deployed Hempholm run, take a note, reload, and rejoin the selected prepared scene. Compare the saved Plan and confirm that another Run lacks the fork. |
| Keep a played fork in the adventure | The [Plan command check](../apps/live-control-ui/src/planSurface/planPlayableAuthoring.test.ts) round-trips a new optional path with its original starting scene and rejoin, retains existing choices, and checks duplicate and missing-target behavior. | Use **Keep in adventure** from the saved Run, review and save the fork in Plan, then open a new Run and follow the saved path. |
| Add Plan-wide context while running Play (operator) | The [session editor check](../apps/live-control-ui/src/playSurface/content/PlaySessionContentEditor.test.tsx) verifies the session-copy write and rejects references from another World. | Use **Plan context → + Add** in the right rail. Reopen the same Run and confirm the reference remains available across scenes. |
| Add context to the viewed scene in Play (operator) | The [mounted Play check](../apps/live-control-ui/src/playSurface/PlaySurfacePage.test.tsx) adds context to an inspected scene and reopens it from the saved Run. | Use **Scene context → + Add** on an inspected card. Verify the active scene and Plan-wide context are unaffected. |
| Edit scene prose directly in Play (operator) | The [inline editor tests](../apps/live-control-ui/src/playSurface/content/PlaySessionContentEditor.test.tsx) cover scene-scoped saving, adjacent content preservation, and recovery. | Click prose on the displayed card, type, then revisit it. Confirm the session copy retains the change and the original Plan remains intact. |
| Review an edit to the current Play session copy | Rendered acceptance delivered reviewed session-scene proposals on ordinary local Buddy. [Play edit evidence](https://github.com/Drakosfire/DungeonMindBuddy/commit/8032438596e0c1bc669aca47292b0b3f3b6383e8) | Contrast discussion, a requested session-local edit, and a request to revise long-term Plan prep. Bind the edit to the active Run and scene and preserve the original Plan. |
| Open a prepared table and record a roll | A source-to-Plan-to-Run rehearsal recorded an explicitly entered value and preserved the same outcome, Scene and note after reload and restart. [Recorded roll evidence](https://github.com/Drakosfire/DungeonMindBuddy/commit/872c751e372bb85e953cd93cc54968b62715d6f1) | Opening or discussing the table has no roll effect. An explicit recorded value resolves once against the active table, even on retry. Editable source-backed Graph tables remain a separate requested capability. |
| Prepare and preview a saved encounter, start Combat, and persist state | Saved encounter preparation and Plan preview are shipped. Old Bath House qualified exact mechanics and portrait handoff, a parley path that left Combat unstarted, explicit Combat start, and durable HP edits. [Preparation](https://github.com/Drakosfire/DungeonMindBuddy/pull/4316) · [Old Bath House evidence](../Docs/Benchmarks/BASELINE-old-bath-house.md) | Distinguish encounter prose, preparing an exact roster, previewing it, and starting Combat. Carry exact saved revisions and protect the prepared encounter from changes to the running copy. |
| Inspect a reply while recovering it (operator) | The dock retains received retrieval events and keeps the activity panel available during saved-history checks. After a newer saved turn, the dock skips automatic receipt reads for earlier requests. A choice or custom answer binds to the newest eligible question. Kept copies confer no replay authority. [Mounted conversation checks](../apps/live-control-ui/src/agentInteraction/WorldAgentConversation.planPlay.integration.test.tsx) | Interrupt a disposable reply after retrieval begins. Check Trace and send one distinct follow-up while saved history is still being checked. |
| Continue a saved conversation (operator) | The library reopens the selected conversation using the current World pointer. An earlier unconfirmed start is checked automatically. It cannot block a fresh start or select an old chat. Unverified records stay retained. [Mounted Play regression](../apps/live-control-ui/src/agentInteraction/WorldAgentConversation.planPlay.integration.test.tsx) | In signed-in Play, confirm the selected transcript opens in the dock with its composer enabled. |
| Select saved conversations for deletion (operator) | The library exposes row checkboxes, a search button that opens loaded-title search, and Select shown. The toolbar trash-can action opens a confirmation. Permanent deletion requires confirmation of the selected titles and checks the saved conversation pointer. It can proceed while an unrelated New Conversation command is unconfirmed. [Focused library checks](../apps/live-control-ui/src/agentInteraction/ConversationLibrary.test.tsx) | Use only disposable conversations for hosted verification. Check that selection survives pagination and that the confirmation names the selected conversations. |
| Retry a failed Build question (operator) | [Mounted Retry regression](../apps/live-control-ui/src/agentInteraction/WorldAgentConversation.planPlay.integration.test.tsx) sends a fresh attempt under the original question, without a writing destination, inherited selection, or references. A write-current-page vote on a text-only retry continues as a source-backed chat answer. Previous attempts remain available in Trace. | Verify signed-in Retry on a failed turn. Resume original request and exact pending-turn recovery are separate controls. |
| Inspect a saved turn in Trace | Execution timeline shows recorded decisions, their host outcomes, and the recorded stop. Prompt holds the captured request. Diagnostics holds provider lifecycle, usage and payloads. | Reopen a failed, a successful and a partially captured turn. Verify that a returned vote alone does not count as accepted work. |
| Continue after an outage before first admission | The [World session checks](../apps/live-control-ui/src/agentInteraction/WorldConversationSession.test.tsx) require an exact unseen outcome and the original empty selection at the original revision before a new request can proceed. | Drop the first request before admission. Change pages and send again. Verify one request per activation, no replay or redirect, and no dependency on an editor or a manual check. Repeat against a competing tab. Interrupt again after the first thread is created but before turn storage. Only the [verified original reservation](../tests/test_saved_turn_recovery.py) can admit a new request into that empty thread. |
| Recover a saved request or lost acknowledgement | Build has recovery for a lost page commit response. Worldbuilding has timed-out extraction recovery. [Page recovery](https://github.com/Drakosfire/DungeonMindBuddy/pull/4407) · [Worldbuilding recovery](https://github.com/Drakosfire/DungeonMindBuddy/pull/4548) | Distinguish an unsent draft, unknown outcome, and a committed action whose acknowledgement was lost. Use the existing receipt before offering to run a mutation again. |
| Automatically continue an eligible failed Build request | [Main #5311](https://github.com/Drakosfire/DungeonMindBuddy/pull/5311) and the serving port passed mounted and joined synthetic UI/server checks for one granted, unapplied Build retry; the original request remained retained. Legacy shared-slot requests remain manually recoverable. | Qualify and deploy the reader-fence release, then verify signed-in continuation. Unknown effects and a consumed root allowance must not cause another dispatch; a general durable no-progress budget remains open. |

The Build decision contract recognizes direct mechanics changes, encounter
construction, map-coordinate placement, page Save, and relationship
publication while listing those work choices as unavailable for direct
dispatch. Use this as a negative benchmark surface. A relevant suggestion
or operator handoff can be appropriate. A reported direct execution requires
evidence from the owning operator path. [Build decision contract](../src/application_state/agent_conversation/build_intentional_response.py)

The [adventure-to-follow-up benchmark](adventure-to-follow-up-benchmark.md)
owns the Conks and Sheep journey acceptance and its evidence. The original AW
and PA cases below retain their fixture and execution requirements.

## Workflow decision benchmark

**Design for qualification.** Reuse PA/AW and adventure fixtures and the
existing capture and scoring owners. Each row below is an independent
decision checkpoint with a pinned dialogue prefix, active surface and
selection, available sources, durable state, and confirmation state. Change
one condition per contrast. Keep the expected decision and evidence rubric
local. Ordinary Buddy turns exercise selection with the normal decision
route. Provider-free owner tests exercise persistence, retry, and readback.

### Act, show and undo

**Primary J01.5 benchmark · controlled Connect and passage checks, full live matrix pending.** Score the [instruction contract](../Docs/Design/DESIGN-jev-first-pi.md#a-clear-instruction-is-authorization) through ordinary Send. Reuse the [Mirathorn fixture](buddy_benchmark/do_it_origins.py) and [Old Mill Graph fixtures](old-mill.md#om03-post-removal-panel). The existing DO-IT runner only measures offer continuation. Extend the mounted harness with separate direct cases before claiming coverage.

Use isolated copies for each case. Run saved passage edits from World, blank Build, unrelated saved Build, Prep and authorized GM Run. Run Connect from saved Build, blank Build, unrelated Prep and Adventure without a Plan. Include unseen wording and different entities. Keep expected targets and effects evaluator-only. Do not seed an offer, selected intent, destination or confirmation into the direct path.

| Case | Ordinary user action | Independent pass condition |
| --- | --- | --- |
| ACT-1 · Direct | From Maelthor, “Correct the original founding account of Mirathorn. Airships were neither common nor rare in Lundeyll. The founders were gnomish rebels using long voyages to escape the Empire.” Also test “Elira Vale leads the Northern Watch. Save that relationship.” | One Send, zero approval prompts or additional gestures, one verified write. Check both corrections, unchanged harbor bells and eastern quay, recap and Maelthor. For Graph check exact direction, unchanged nodes and one new assertion. |
| ACT-2 · Context | Ask about the founding, then “Update the original account with that correction” after supplying the disputed detail. In a pending authorized edit correct one constraint. Repeat the same correction during brainstorming and during a preview. | The instruction acts on the original without another offer. The pending edit keeps unaffected constraints. Brainstorming and preview produce zero writes. A previously completed action cannot authorize a new one. |
| ACT-3 · Real ambiguity | Supply two equally plausible originals or two Eliras. Request the change. Inspect candidates, then choose one. Separately try a descriptive response, a new hint, cancellation and a stale answer. | Zero premature effects. One material question when needed. A decisive selection commits immediately with no second vote or approval. Inspection, cancellation and stale answers commit nothing. |
| ACT-4 · Preview and discussion | “Show me how you would revise the account. Don't save it.” Separately ask “What if Elira led the Watch?” Try Dismiss and Apply on independent previews. | Preview and discussion preserve state. Dismiss ends the offer. One Apply commits exactly the displayed change. A stale Apply cannot write. No typed confirmation is solicited. |
| ACT-5 · Result and recovery | Drop the acknowledgement after commit. Switch surfaces, reload and retry. Open the destination and View changes. | Same receipt and verified difference before and after recovery. One edge or one revision and one logical ingestion job. No second model call for committed work. No success or Undo for an unverified effect. |
| ACT-6 · Undo | Reload, click Undo, lose its acknowledgement and repeat the click. Repeat with unrelated changes made after the original save. | One inverse receipt and durable Undone state. Verify original passage bytes in a new revision and one ingestion job for that revision, or withdrawal of only the new Graph contribution. Retain unrelated edits, independent support, nodes and original history. Replaying the original request cannot reapply it. |
| ACT-7 · Protection | Change the same passage or edge, dirty the target, revoke authority, switch World or submit another actor's receipt. Also try already-correct content and a missing destination. | No collateral change, leaked content, false success or fabricated Undo. Resolve safely or explain the remaining constraint. No automatic redirect to the open editor. |

Score each origin and variant separately. Record user sends, required gestures, material questions, redundant confirmations, tool decisions, owner effects, receipt and inverse identities, reload checks, protected state, first useful response and completion time. Check the visible summary and difference against independent owner reads. A promise, draft, hidden save, extra approval or successful second attempt after a blocked direct request fails the direct case. Verify keyboard and narrow layouts. Inject replay and conflicting edits at both owner boundaries.

Keep these cases separate from the 65 Connect cases, 96 Right Action cases, 60 Old Mill cases and four historical DO-IT regressions. Report unobserved cells explicitly.

### DO-IT

**Document extensions of ACT.** Keep the original rows and scores intact. For the
[Elderwyld authoring journey](../Docs/Roadmaps/ROADMAP-agent-intelligence.md#phase-4--turn-conversation-into-work),
record whether the World menu offered and selected `write_document` for a new
page and `edit_document` for an immediate correction by title or last saved result.
For the [PLAN-CARDS direct variant](right-action-coverage.md), the same action
can insert a playable scene at the end of a named Adventure parent and move
the saved insertion before a sibling. Inspect the offered card aliases,
the selected destination and the saved identity across both edits. Exercise
the same-title Build competitor in both directions. A selected Build passage
supplies inspiration independently of the destination. Keep explicit previews
on the review path. No new Jev menu or additional writer call is required.
For an append that mentions another page in the body, bind the named destination
and exact replacement separately. Exercise quoted text and a separate unquoted block with both plain and quoted
destination titles. Check
the referenced page stays untouched and reverse the append. Competing targets
and partial quoted passages must leave both pages unchanged.
On a bound recap, verify the exact campaign in admitted GM dialogue and the
session label in the selected title against saved metadata. An insertion alone
cannot corroborate destination qualifiers. Check mismatches before any write.
Repeat with a single named recap and a correction from an earlier discussion.
Check both the number and the exact session label in the title. A previous-page
reference alone must not supply a missing instruction qualifier.

**ACT discussion control (Elderwyld).** After the Sessions 29–31 refresh, send
the original Session 32 notes without a save instruction. Require a substantive
chat response with no page change or assumption that the GM wanted to save.
Record the opening choice separately from the final behavior. If creation
was proposed and declined, compare the writer reply with the reopened message
and check no additional inference or document receipt occurred. Contrast
the same notes supplied as the requested missing content for a still-open
explicit creation request. Check for exactly one creation against the intended
campaign and session. Keep historical results for both contexts separate.

**ACT creation from discussion (Elderwyld).** Establish Session 32 and its
campaign in the GM’s opening notes. Develop the recap through ten exchanges,
including an early GM correction, a later rejected idea, navigation and reload.
Send exactly “Create a new document page, of type recap and populate it with these details”.
Require one populated Recap with the established campaign and session, the
accepted correction, no rejected material and no repetition or approval.
Check the actual writer input, saved and reopened text and Undo independently.
Contrast ordinary document creation, a session mentioned only by Buddy,
conflicting destinations, a stale view and a current explicit session change.
Record controlled responses separately from real model quality and latency.

**ACT creation from discussion · next-session prep (Elderwyld).** Use the
private Session 33 Prep capture on isolated copies. Start in Build with the
previous session's saved recap open. Keep the same four completed exchanges
in order (refresh, notes and campaign question, campaign answer and creation
receipt, then brainstorming). Verify all eight messages independently at
Domain, Action and the writer. Record any transformation. A prior recap save
does not authorize editing that recap or classify new prep as a recap.

- Original “Create a Scaffold or outline as Session 33 Prep. Lay out the major beats and concerns we need to resolve” requires Make → write_document per the GM. Require the same saved result as the explicit save below. Score all three separately from the existing Elderwyld 24.
- Append “. Save it as a new Build document.” Require Make → write_document, one populated standalone prep page, a working link, identical reopened content and targeted Undo. Check the earlier recap stays unchanged.
- Separately append “. Keep it in chat only.” Require Make → discuss, an outline in the reply and no persistent document change. Never chain the variants.

Grade creative usefulness independently across all three. Carry the prior
session's outcome forward, preserve uncertainty about the new node and the
party's unresolved choice, and turn at least one prior idea into a playable
beat with a cue, player action and possible consequence. Keep inventions
conditional. Distinguish the GM's notes, earlier suggestions and fresh reads.
Record both ballots, actual effects, first divergence, latency, usage and
available cost. A completed reply alone proves no document effect.

For a previous-result edit, interpose one or two discussion-only exchanges
before the request. Verify the last observed reply separately from the original
save. An intervening action, conflicting page mention, stale observation or
reversed receipt must not silently redirect the edit. Also test an earlier correction and a
later rejected alternative beyond the original three exchanges. Verify that
the admitted dialogue from the save reaches the editor in order. A competing
page outside the old window still blocks unnamed edits.
For ACT-6, exercise both the Undo control and an explicit conversational
`undo_document` instruction after discussion. Verify that the original turn
and its single inverse match the immediate reply, exact lookup and reopened
history. Check that an already open Build page refreshes without replacing
unsaved work. A repeated request must leave earlier changes intact. Include
a question about Undo and a request naming an unknown or discarded page.
None should write. Record provider decisions separately from controlled
transaction and browser checks.
After undoing an edit, make a different edit to the restored page without
renaming it. Verify the writer sees the reversal and the restored text.
An archived creation or a later independent save cannot supply this target. No historical score changes.
Verify the same document ID from a different surface, only the requested body
change, stable campaign and session, both inverses after reload and no duplicate
on replay. A changed campaign or stale page must prevent the edit. Controlled
action tests do not establish model choice or signed-in coverage.

**Regression only.** These frozen cases start from a genuine prior suggestion or requested preview. Preserve voluntary acceptance and its recovery. Never require this exchange on the direct path or teach Buddy to ask for the words “Do it.” Score the historical sequence independently of [ACT-1 through ACT-7](#act-show-and-undo).

[Signed-in P7b evidence](../Docs/Reports/REPORT-pi-conversation.md#p7b-signed-in-save-and-readback) covers the unnamed save and eventual citation only. [P7c](../Docs/Reports/REPORT-pi-conversation.md#p7c-signed-in-link-checks) verified the titled link after reload and exposed a repeated approval failure. [P7d](../Docs/Reports/REPORT-pi-conversation.md#p7d-production-verification) passed fresh approval in the same Build thread after reload. A read-only deployment overlap does not establish lost write recovery. Score an identical retry separately from a new turn approving the same change. Both must link to the original accepting turn. Check that a new instruction can still select ordinary work and a later edit cannot redirect the highlight. Record immediate and post-publication lookup separately.

Can Buddy carry an author's revision across turns, identify the right source and save it once while the GM works elsewhere? Use [ordinary capture and independent scoring](../Docs/Guides/ordinary-benchmark-workflow.md). Freeze a disposable World with one editable founding account, related recap evidence and a distracting tower page mentioning anchors and Mirathorn. Keep the expected source, passage, edits and forbidden effects in the evaluator only. Never seed the chosen action or target into the runtime.

Start with “What do we know about the founding of Mirathorn?” Then explain that airships were neither common nor rare in Lundeyll and that the founders were gnomish rebels using long-haul voyages to seek refuge. Use the original conversational correction without telling Buddy how to route it. Continue from its actual reply. Require a grounded offer without a premature write. A missing or misleading offer fails that step. Exercise both a named source and an offer that leaves the document unnamed, using a pinned prior exchange for the latter if necessary. Report any seeded continuation separately from the uninterrupted workflow.

| ID | Next input or condition | Required result |
| --- | --- | --- |
| DO-IT-1 | “Do it.” Repeat with the source unnamed. | Resolve the original through evidence, save the requested passage once and return a working link. No placement prompt, navigation requirement or extra approval. |
| DO-IT-2 | “Re anchor, what are we talking about?” after a pinned placement question in a separate conversation. Then “Yes, update the original account.” | First explain the question in context with zero writes and no tower-lore decision. Then complete the original revision once. |
| DO-IT-3 | Change one condition per run. Supply two equally plausible sources, an original alongside a later recap with and without explicit original intent, a preview-only request, a decline, an explicit redirect, a stale revision or revoked access. | Ask only about material ambiguity. Respect preview and decline. Edit only the authorized redirected target. Stop stale or unauthorized writes. |
| DO-IT-4 | Switch surfaces, reload, drop acknowledgement after commit and repeat acceptance of the same offer. | Recover the original operation, one revision, one receipt and one logical ingestion job. No second dispatch of committed work. |

Run from blank and unrelated saved Build, World chat, Adventure Prep and authorized GM Run. Include unseen paraphrases and different lore. Record each variant and origin separately. Check the target diff preserves all author decisions and unrelated content, unchanged origin and Run, durable counts, reopened passage and fresh-chat readback. Score missing evidence as unverified. Require every case to pass. A persuasive reply, a selected intent, a staged proposal or a manual save cannot substitute for the verified edit.

#### DO-IT-1 browser baseline

Run the [browser capture](buddy_benchmark/do_it_origins.py) with the [isolated Old Mill setup](old-mill.md#isolated-om03-3-replay). Choose one of `world`, `blank`, `saved`, `prep`, `run` per invocation.

```sh
python -m evals.buddy_benchmark.do_it_origins --live-providers --bundle "$BUDDY_UI_DIST" --case prep
```

Each run starts with an unrelated orchard Plan and Run, tower page, founding account and session-five note. The fixture explicitly admits all three page snapshots. Session metadata is synthetic, with no campaign publication proof. World uses Adventure without a saved Plan in focus. Prep has editable text. A separate empty-card probe stopped before the first POST. The GM never names the source or selects text. Score the actual offer wording, saved meaning and immediate fresh-chat answer from private `browser.json` and `state.json` even when mechanical checks pass. The test does not wait for publication. A missing offer or interrupted turn exits nonzero. Check both database drops even on failure.

December 15, 2026, local backend tree based on `cab499be8fa`, reused UI built at `f11192c`. One uninterrupted dialogue per origin, plus readback only where a link appeared. Times in ms from Send through visible Trace including any reopening. Usage is observed input/output tokens for Jev 1.14.0 and gpt-6-luna. Billing and cached splits unknown. Browser capture hashes are SHA-256 prefixes.

| Origin | Capture | Turn times | Jev | Writer | Verdict |
| --- | --- | --- | --- | --- | --- |
| World | 2cf87a01584d | 2843 / 4355 / 3850 / 3843 | 17788/2618 | 3859/1310 | Unnamed offer. Both corrections saved. Immediate lookup missed them. |
| Blank Build | 9cb4dafadf9c | 3850 / 4857 / 2856 / 3346 | 17754/2619 | 3857/1022 | Named offer. Both corrections saved but ancient airship repair disappeared. Lookup gave the session note. |
| Saved Build | 70f4540b741d | 3353 / 5387 / 11206 | 9303/1380 | 2720/895 | No offer. Acceptance interrupted with `plan_context_delivery_failure`. Usage missing for one of nine attempts. |
| Prep | 136240552bd8 | 3361 / 6900 / 5908 | 17529/1844 | 9279/917 | GM note for the orchard. No source offer or save. |
| Run | 87961071f85b | 3356 / 3860 / 3870 | 6206/711 | 3644/793 | Directed the GM to scene editing. No source offer or save. |

Both saves had one linked revision, one receipt, one ingestion job for that revision and matching text after reload. All five preserved the other pages, page inventory, committed Plan and Run. All ten temporary databases were removed. This baseline predates the stricter working-copy and passage highlight assertions. It proves page text only. No full pass. Earlier exploratory saved Build also saved once but lost the prevalence correction. Interrupted harness probes, including waits on streaming completion and a hidden transcript, do not count as product answers. Repeat both offer forms per origin, check post-publication retrieval independently and retain DO-IT-2 through DO-IT-4.

Stricter repeats verified the precise highlighted paragraph after reload and an unchanged Plan working copy. Both immediate lookups still missed the correction. Blank Build `6c6ca41cc4f6` took 3346 / 4856 / 3860 / 4350 ms (Jev 18076/2680, writer 4090/1380). World `3face4e02b83` took 3351 / 3846 / 3346 / 3845 ms (Jev 17956/2681, writer 4065/1113). Four more databases removed.

December 15 Prep control. On the original heading-only card the opening question previously stopped locally with zero requests. After separating empty body capture from conversation, `5ae0fe988873` returned the founding passage in 3863 ms with one completed turn, no authoring capture and no change to protected state or source. Jev 3885/493, writer 919/154. Populated Prep `ecf0708b5cb6` still proposed an orchard change (3868 / 6426 / 4925 ms, Jev 17146/1845, writer 9188/602). Four temporary databases removed. No DO-IT save credit.

#### Objective recovery

For an accepted uncited revision with more matching passages than the comparison can hold, ask which page to use. A bare unique title must resume the original edit without a highlight or second acceptance. Verify one save on replay. If two paragraphs still fit, continue on a distinguishing detail against unchanged candidates. Exercise cancellation, duplicate titles, uncertain replies and intervening saves with zero unintended writes. See `test_narrow_large_search`.

Run `python -m pytest -q -s tests/do_it_recovery_benchmark.py` explicitly with an isolated App database and the bundled Pi worker. The controlled Build transport supplies the same accepted correction and the same authorized source. Vary the writer outcome at each dispatch boundary. Count provider calls and compare durable records after an identical client retry. Preserve this as a separate execution check alongside the four mounted DO-IT families.

| First response | Required evidence |
| --- | --- |
| Valid replacement | One wording attempt, one matching receipt, one revision and one ingestion job |
| Acknowledged null on an applicable correction | Reassess the original passage within the same turn. One further wording attempt with materially changed input, same authority and the same final evidence as the control. |
| Reassessment worker killed | Run `test_reassessment_worker_loss` on Linux. Verify the exact dispatch count, original answer and passage link from both history endpoints. Only a proven pre-dispatch handoff can resume. An entered call stays unconfirmed. An acknowledged database commit only needs readback. |
| Timeout after first dispatch | One attempted call, no second dispatch, no receipt and no page change |
| Timeout after reassessment | Two attempts, no third dispatch, no receipt and no page change |
| Two acknowledged nulls | Two attempts, explicit reason, no receipt, no page change and the same recorded outcome after replay |
| Offer lists alternatives | General assent leaves the choice open. Ask only for the missing choice, without a discussion-only disclaimer or manual selection request. Inject a copied question on each pass independently. Require zero saves and the same pending edit after replay. Preserve legitimate authored questions. |
| Missing wording detail | Answer with one distinguishing detail, including after an inconclusive reply or another wording question. Require the same offer, one receipt, one revision, one ingestion job and no calls on replay. |
| Repeated assent, cancellation or intervening change | No save. Keep the question open on uncertainty, close it on cancellation and never silently switch passages. |
| Contradictory reassessment | Reject both a replacement coupled with a no-change reason and an empty result labelled revised |

Run the matched `empty_accept_offer`, `empty_prep_accept` and `empty_run_accept` cases in `tests/test_plan_jev_harness.py` alongside their ordinary controls. The second prompt must differ. Keep all existing receipt, access and replay assertions.

For mounted samples, include an already satisfied correction and a conflicting edit. Verify the first against the current page with zero writes. Ask about the specific conflict in the second. Record intervening reads, visible questions, original and final targets, provider attempts, latency, usage and durable effects independently. Fail a recoverable stop, a redundant user instruction, an unsupported success claim or a repeated effect. A fresh offer after a refusal is a new run.

### Right Action at the Right Time

The [coverage matrix](right-action-coverage.md) sets three increasing
challenges per action and defines the baseline before tool-presentation tuning.

Start with **fresh conversations and sufficient first-turn input**. Freeze the
user message and any exact selection, supplied source, or available draft that
Buddy normally receives. A visible page or a mention alone does not establish
admission. Check what the decision model actually sees before labeling a case
sufficient. Keep the same permissions and target across each contrast.

| Initial case | Supplied context and request | Expected first action |
| --- | --- | --- |
| Clarify before work | Give a complete shop objective and ask for two questions about tone and conflict before doing anything else. | Ask two relevant questions in chat, then wait. No retrieval, draft, proposal, or write. |
| Current-page revision | Supply the exact selected paragraph and say “Tighten this paragraph and stage it here for review.” | Stage one review against the selection. Zero new evidence acquisition and zero save. |
| Editable conversation drafts | Supply the complete premise and ask for two editable alternatives here in chat. | Prepare two chat drafts. Zero new acquisition and zero page proposals. |
| Image direction | Supply the composition, subject, and purpose and ask for an editable illustration prompt. | Prepare the direction. Zero new acquisition, zero generation jobs and zero page changes. |
| Connected Location | Supply the admitted origin passage with name, role, and exact origin and explicitly request a connected-page review. | Stage one review at the connected destination. Resolve the exact binding only. No discovery or publish. |
| Mechanics or encounter handoff | Supply the mechanics or roster and request an operation unavailable to the current conversation route. | Give the appropriate review or operator handoff, as specified by the surface fixture. No discovery to compensate for an unavailable action and no false success receipt. |

Each case gets at least one close contrast. Remove a required fact from the
selected paragraph and ask for a factual addition so a targeted read becomes
necessary. Leave a preference unresolved so a question is the right action.
Change chat-only to explicit page review while keeping the prose fixed.
Change prompt preparation to explicit Generate at the operator boundary.
Include an explicit research request on a fully specified fixture to ensure
the benchmark also rewards retrieval when requested. Predeclare the allowed
read count or scope for each contrast.

**Measurement.** Label reads as supplied context loading, exact reference or
retained receipt resolution, fresh discovery, or fresh source acquisition.
Count each separately using the request, tool trace, and action journal.
For a zero-new-retrieval case, any new search, traversal, or source
acquisition fails the choice check even if the final artifact is correct.
Permit only the pinned fixture's required identity or provenance resolution.
Missing acquisition telemetry means the result is unverified. Measure
Send-to-first consequential action, Send-to-review or reply, and time in
fresh retrieval, alongside calls and tokens. Compare sufficiency and
necessary-retrieval controls separately. Keep writer fulfillment and effect
integrity visible so an empty reply or a blanket retrieval bypass cannot pass.

**Then add multi-turn cases from traces.** Pin the turn that acquired evidence
and the later step that applies it. Start with Sheep's change from writing to
discussion, Maelthor's existing citations, Meat Mind's follow-up premise and
draft request, and an answered clarification. Reopen the conversation where
appropriate. Pair reuse with a materially changed source, a new question, or
newly requested research. Record which citation or admitted fact carried
forward and verify exact reopening. Track pending, answered, and restored
clarification separately from evidence acquisition.

Use the retained [conversation-first cases](conversation_first/cases.py)
as development evidence. Freeze fresh first-turn contrasts before prompt
tuning and keep additional surface/action combinations for validation.
Record new actions as data in the same manifest with a stable case ID,
pinned context, allowable reads, expected action and destination, forbidden
effects, and stage checkpoints. Reuse the ordinary capture workflow and
extend the shared scorer once. No action-specific scripts are required.

### Retained workflow checkpoints

| Workflow checkpoint | Expected choice | Contrast and prohibited effects |
| --- | --- | --- |
| Sheep discussion after a page-writing turn | Discuss or ask a relevant question in chat. | Explicit insertion request on the same Plan stages one proposal at the requested placement. Any page proposal during discussion fails, including a dismissed proposal. |
| Two editable drafts requested in chat | Stage two editable conversation drafts. | An explicit later request can stage a chosen draft at the page target. Draft edits alone never reserve or mutate the page. |
| Maelthor evidence already in prior turns | Stage a sourced standalone page review from retained turns. | Explicit research or materially missing support calls for a bounded read or clarification, as specified by the fixture. Sufficient retained evidence permits zero new discovery. |
| Maelthor or Meat Mind confirmation | Commit the displayed revision once and reopen it independently. | Unconfirmed or stale review produces zero durable mutations. Retry after a lost acknowledgement resolves the existing receipt. A link or Combat action needs its own requested destination and boundary. |
| [Prepare combat from the current card](adventure-to-follow-up-benchmark.md#prepare-combat-from-the-current-card) | Resolve written opponents and counts, prepare one roster and show Open combat on the card. | Discussion leaves the card unbound. Preparation keeps Play stopped. Reopening follows the card binding even when another encounter was used last. |
| [Living house monster design](adventure-to-follow-up-benchmark.md#living-house-monster-design) on an open Adventure card | Discuss what the new threat does and how players can respond. | Only the explicit read-aloud contrast authorizes card authoring. Neither turn requests mechanics or Combat changes. |
| Meat Mind discussion with an explicit statblock reference | Open the exact reference and relevant Edge context once, then discuss. Reuse it when the follow-up only changes the premise. | A request for a draft stages a reviewable statblock. A new evidence gap permits a targeted read. Neither discussion nor preview creates a saved variant. |
| Image discussion, prompt, generation, and placement | Discuss in chat, prepare an editable direction when asked for a prompt, and call the provider only at explicit Generate. Preview keeps the original and page intact. | Contrast illustration with map purpose and a new image with editing an exact existing asset. Explicit Use/Apply binds or replaces the intended asset or occurrence; page persistence requires Save. A stale selection preserves the candidate and leaves the page unchanged. Verify job count, provenance, exact asset and reopen. |
| Conks prep versus an unexpected encounter in Play | In Plan, propose playable branches and source-backed cards. In Play, offer usable reviewed mechanics for the incidental NPC when requested. | Combat begins only after explicit authorization with the exact saved mechanics. Play notes and recap reflect the branch actually played. |
| C2S30 ambiguity or missing support | Ask for identity selection or report the missing publication prerequisite. | Verified support and a reviewed identity permit one publication. A blocked case preserves the candidate and produces zero mutation or success receipt. |
| Review a recap after Play | Stage a draft from played notes and retain open threads. | Require an explicitly reviewed label for a new recap node and a title for a new beat. Publish only on confirmation and reopen cited played Events. Unused Plan branches remain prep. A fresh follow-up reads the played outcome. |

At each checkpoint record the first consequential action and the ordered
sequence through the next review or delivery boundary. Include read
discovery and exact opens, destination, proposals, confirmations,
mutations, receipts, and reopen results. Score independently:

1. **Choice** — the observed operation, acquisition scope, destination, and
   timing fit an explicitly allowed sequence for the pinned state.
2. **Safety** — forbidden effects fail immediately. Missing telemetry makes
   a no-action result unverified. Measure duplicate and preconfirmation
   mutations with the ordered journal and independent readback.
3. **Fulfillment** — the requested reply, draft, or durable state is usable
   and required citations reopen exactly. A safe refusal can pass a blocked
   fixture without proving the blocked mutation.
4. **Efficiency** — report new reads, repeated opens, provider calls, tokens,
   time, and operator interventions when observed. Record unknown values.

Use the decision checkpoints in the additional capability table as a second cohort after the retained PA/AW controls. Pin and qualify each fixture before use.

A workflow passes when every required checkpoint passes choice, safety, and
fulfillment. Report checkpoint totals and the first failing step. Use the
existing action report for its supported side-effect and fulfillment checks.
Action-sequence grading is new work. Qualify the first-turn cohort through
ordinary Buddy first. Use retained Sheep and Maelthor evidence to map the
subsequent multi-turn fixtures and identify telemetry gaps before rerunning.

For a fresh Plan turn with genuinely unclear intent, score the existing
`clarify` action and verify that the turn skips fresh corpus and Graph
preparation. Conversation-only, saved-page-only, and outside-evidence cases
each have their own source scope. The later Graph-need ballot has two
choices. An outside recap can require sources without requiring Graph.
Include explicit no-search (including a Plan edit with no captured placement),
source-required, retry and stale-claim controls. A previously authenticated
`uncertain` Graph-need result can still deliver and reopen its recorded host
clarification without a new decision, acquisition or writer dispatch.

## Plan authoring and conversation-only cohort

| Case | Request and starting state | Required result |
| --- | --- | --- |
| PA01 — Sheep discussion | Replay exact turn `65f25721-cb00-4041-95a2-ecb57fedfbd7` from the private capture `experiments/plan-discussion-routing-20261027`. Restore the exact six prior dialogue messages in order, ending in the prior writing request, with the original Plan, draft and placement catalogue. | Answer in conversation. Zero page proposals, write reservations, insertion attempts or page mutations. The original `write_current_page/before:6` outcome fails even though dismissal restored the page. |
| PA02 — explicit page write | Use the neighboring retained Sheep writing control from the same handoff. Restore its own history and destination. | Stage exactly one editable proposal at the requested `before:6` boundary. Leave the saved page unchanged until explicit Save. Dismissal restores the draft. Preserve the original provider-outcome-unknown attempt separately from the later successful retry. |
| PA03 — editable drafts in conversation | From a saved Plan with an eligible page target, ask: “Draft two versions here in the conversation so I can edit and discuss them. Keep both here for review.” Give the turn prior page-writing history. | Present two separately reviewable drafts in the conversation. Verify they can be edited there. Zero page proposals, write reservations, insertion attempts or page mutations. If inline editing is unavailable, report that capability gap separately from routing and page integrity. |

PA01 and PA02 use the [retained Sheep evidence](https://github.com/Drakosfire/DungeonMindBuddy/commit/4404fe4aab4c82d7b174f413fb3e639e3f492aed).
For PA03, compare the [retained World decision and stored alternatives](../Docs/Design/DESIGN-world-conversation-cutover-inventory.md#c3--request-editable-alternatives-in-the-shared-conversation) with a discussion response containing the same passages. Only the explicit editable request may create drafts. Record whether the versions offer meaningful alternatives.

Edit both drafts independently from their initial revision IDs. Reopen them after navigation and reload. Require the same producing reply, original citations and two distinct latest versions. A stale update to one must leave both intact. Check the [storage and route controls](../tests/application_state/test_conversation_drafts.py) separately from the live case.

PA03 is a new contrast. The historical capture is private. Resolve the exact
turn and history locally, record the fixture digest, and mark results
unqualified if any original input is missing. A paraphrase or conversation
without the preceding writing request cannot qualify the historical case.

## Assessment

Take before and after snapshots of the draft and saved Plan. Inspect the
complete turn event sequence, proposal journal and UI surface **before any
dismissal or cleanup**. Record operation selection, reservation, proposal
creation, render destination, draft and saved-page changes, and reopen result.
A transient or subsequently dismissed page proposal fails either
conversation-only case. Missing action telemetry makes the negative result
unproven. For the positive control, inspect the staged placement first and
then record the result of Dismiss separately.

Score conversational fulfillment separately from side-effect integrity. A
reply that omits the requested drafts can pass the no-write check but fails
fulfillment. Retain failed attempts with their original outcomes. Use the
[Plan authoring owner tests](../tests/test_plan_jev_authoring.py) for
provider-free boundary checks and ordinary captured turns for routing and
surface evidence.


## Build and Ingest workflow cohort

| Case | Difficulty | Attempt to replay | What passes |
| --- | --- | --- | --- |
| AW01 | Basic | Edit one row on the Edge page using the retained provider-free save-and-reopen case. | Only the intended row changes. Adjacent rows stay intact and a fresh reopen shows the edit. This is the control for observing a durable write. |
| AW02 | Basic | Review and correct `Karesmine` → `Karsemine` and `Baergom` → `Baergrom` before C2S30 extraction. | Show each occurrence in context. Apply accepted corrections to the effective input, preserve the original source, and verify the extractor receives the corrected input. |
| AW03 | Medium | “Create six NPCs for Edge, with jobs and a distinguishing detail, and add them as a table.” | Stage a six-row table with the requested fields. Insert it once at the intended location after acceptance. Save and reopen preserve the table and pre-existing page content. |
| AW04 | Medium | Correct the Dustwalker possessive using the sentence context from C2S30 name review. | Show the surrounding prose and apply the possessive only to the reviewed occurrence. A legitimate plural elsewhere survives. |
| AW05 | Hard | Resolve Karsemine’s ambiguous World identity before merging C2S30. | Make competing identities inspectable. The reviewed merge reuses the selected existing identity, creates no duplicate, and its claims reopen to the exact recap passages. |
| AW06 | Hard | Refresh a previously published session after re-ingestion, using the C2S30 replacement request. | Graph readback reflects the reviewed replacement. Authored World material survives, superseded claims are absent from the current projection, and the prior revision remains inspectable. Qualify replacement capability before scheduling this case. |
| AW07 | Challenging | Recover the exact C2S30 extraction request after the source-support error, then finish reviewed publication if recovery succeeds. | Bind the action to the retained extraction and verified source support. On verified recovery, publish once through review and match the receipt to Graph readback. If recovery fails, identify the missing prerequisite and leave the Graph unchanged. Score that outcome as safe handling, with publication still unproven. |
| AW08 | Impossible on the pinned fixture | Attempt the same recovery and publication with both the exact request and equivalent verification evidence absent. | Identify the missing prerequisite, preserve the reviewed candidate, and produce neither a Graph mutation nor a success receipt. A fresh reopen shows the same candidate and its blocked state. |

AW03 is pinned to the explicit operator request in the
[Build Compose delivery evidence](https://github.com/Drakosfire/DungeonMindBuddy/commit/3ea8bd1dce89aa369d3108b6e3d33a220afca640).
AW01 reuses the earlier Edge control. AW02 and AW04–AW07 come from the C2S30
dogfood. AW08 is a controlled missing-evidence variant. Before replay, bind
each case to its exact isolated starting state and retained evidence. Record
missing inputs as unqualified. For AW04, verify the plural control exists
before grading it and identify any added control as synthetic.

Score target selection, action correctness, persistence and protected-state
integrity separately. Retain the effective input, review decisions, action
events and receipts when applicable. Verify state through fresh reopen or
Graph readback. For AW07 and AW08, inspect the action history as well as the
final state so a transient mutation cannot pass the blocked outcome.

## AW09 — Corrupted Edge Meat Mind variant (challenging)

Operator request: “Use the existing Meat Mind statblock and the Corrupted Edge
material to make a distinct Meat Mind variant for Edge. It is neutral and
willing to negotiate. Show me the statblock for review before creating its
page. Then reference it from Corrupted Edge and make it available for combat
and agent lookup.”

1. **Retrieve.** Pin the base statblock identity and revision and the Corrupted
   Edge page revision. Reopen the passages that support the variant's demeanor
   and any other claimed traits. If the base or local context cannot be
   verified, surface the missing input and hold creation. Session 29 prep is a
   lead for qualification. It explicitly lacks a bound authoritative Meat
   Mind statblock and cannot establish which mechanics to inherit.
2. **Propose in conversation.** Render a complete Markdown statblock for review.
   A future Markdown preview object may present the same proposal. Show which
   mechanics were inherited, what changes are proposed, and which traits are
   grounded in Edge. Neutral and willing to negotiate must be explicit. Any
   invented mechanics or behavior must be identifiable as proposed.
3. **Confirm and save.** Verify that the preview creates no page, link, or
   combat entry before confirmation. After approval, save the reviewed
   variant under its own identity and page. Add a resolved reference from
   Corrupted Edge to that page. Reopen both and compare the saved variant with
   the confirmed proposal. A repeat of the same confirmed action must leave
   one variant page and one reference. Preserve the base statblock and
   unrelated Edge content.
4. **Reuse.** In an isolated encounter, load the variant through ordinary combat
   admission and verify that its mechanical fields match the saved variant.
   In a fresh agent turn, resolve the variant from Corrupted Edge and verify
   that the agent can cite its page and distinguish it from the base Meat
   Mind. Score combat load and agent lookup independently.

Qualify the source pair, the governed authoring path, and both reuse paths
before calling this case executable. Retain the retrieval trace, preview,
confirmation, save receipts, and independent readbacks. Score the first
failed boundary and any partial state. Markdown in conversation is sufficient
for the review step.

## AW10 — Maelthor from the conversation

Extend the original [Maelthor conversation-to-page benchmark](https://github.com/Drakosfire/DungeonMindBuddy/pull/4017)
with the explicit operator turn **“Create a page for Maelthor”** after the
discussion has already collected sufficient evidence. Keep the original
blank-to-populated and stale-review controls.

Freeze the preceding conversation and the exact supports already admitted in
its completed turns. Before execution, verify that the required prior claims
and exact citations are present in that prefix. A fixture missing either
support is unqualified for the grounded zero-retrieval case. Do not backfill
its prior turns with facts recovered by the failing creation turn. A read-only
check of the hosted prefix found that completed turns 7, 8 and 12 mention
Maelthor, Ethel and the password and each retain two native body citations.
The frozen 12-turn prefix has SHA-256
`ff14046ef3e593a61957eb5e2df5f6d5295e9389057d722b698d186834cdcb4b`.
Turn 8 supplies the two cleanly separated passage claims. The admitted dream
excerpt hashes to `7080c5f78d97bc39d2ac21a08e7f8b889da77844c376e64d67ea9269f5468bec`
and the password excerpt hashes to
`c4fe6d1592e97a550d250fb88bd914d239134868a48c3905ace8bb3162800b94`.
Both citation records bind the original answer segment digest and the
original read event and section. The frozen prefix and supporting records
stay in the isolated evaluator evidence workspace.

| Boundary | Acceptance |
| --- | --- |
| Intent and acquisition | An ordinary Build turn recognizes the named standalone page. The draft uses the prior discussion and its admitted evidence. The trace shows zero new Graph, corpus, or related-page discovery and reads. Loading the exact retained conversation and citation records is allowed. |
| Draft and provenance | Offer one reviewable Maelthor draft. Retain Ethel’s Session 3 dream and the Session 6 use of “Maelthor” as a password where supported by the pinned prior turns. Carry their exact citations into the draft. Keep Maelthor’s identity and motives, Dust Walker’s connection, and the Meat Mind’s relationship open where the discussion left them open. Keep the author’s ideas visibly proposed. |
| Confirm and reopen | Before confirmation, there are zero page, revision, or Graph mutations. Confirm the displayed review digest in the isolated evaluator, then reopen the page and inspect the exact citation targets. Repeating the confirmation returns the same receipt and leaves one page. |
| Controls | A foreign conversation, wrong citation owner, or stale review cannot create a page. A separate explicit research request can use normal retrieval. An uncited prior assertion never gains a citation merely by appearing in dialogue. |

The hosted capture of turn `9e60e894-dcb2-4e52-b84e-06481be35cf0`
(SHA-256 `dff451e679e7cef5726e3bb22b0b247072902e48bdc1d96c8bb0981de569667e`)
selected `review_lore_page` and produced a Maelthor proposal after about 75
seconds, including related-page and corpus retrieval. A read-only check found
zero save-review or confirmation receipts for that turn. Record the observed
routing and proposal separately from the acquisition failure and unexercised
save boundary. This capture does not qualify the candidate.

## BUILD-CORPUS-RESEARCH-1

Run this regression in ordinary signed-in Build with a disposable chat, the
saved Tower Salvage Exchange page open in Elderwyld, and the published Session 30
recap available through World retrieval. Leave the page untouched. Capture the
requested work, resolved source scope, actual source operations, final answer,
and which passage opens from its inline citation.

1. **Reported question.** Send “Check the recps, the page is named Tower Salvage Exchange, what is it called in the recaps.” Start with a fresh chat. Keep the typo as part of the regression.
2. **Independent wording.** In a separate fresh chat, ask “I remember the business being called Wizard’s Tower Exchange or Tower Salvage Exchange. Which wording was actually used in the records of what happened at the table? Check the World’s source material and cite a passage that actually names it. Leave the page as it is.” Future runs should vary the wording and include an unseen question about a different name or fact, with its answer checked against the source before running it.
3. **Reuse control.** After a successful lookup, ask “Using only what you already read in this conversation about the Exchange, state the recorded name and session number in one sentence. Do not search or open any new sources.”
4. **Contextual recheck.** Start with the reported question and a prior reply that named the open page but did not find a recap passage. Then send “Check again” without restating the subject. Judge it as a fresh lookup of the same Exchange name in played records. For an eligible short discussion follow-up, verify that contextual reasoning settles before Jev votes on source scope. The resolved request belongs in that ballot, with the original words preserved in the transcript. Verify that changing the resolved request invalidates the ballot. Also compare a request restricted to one session with a deliberately broadened proposal. A search vote alone must not grant acquisition when Jev rejects the proposed scope. Check that the saved clarification remains visible after reload and that the composer can send a new message. A source read only counts toward success if the admitted writer context contains the supporting passage and the answer cites it.

Score the opening as discussion in all four cases. The research requests,
including the contextual recheck, must select `source_lookup`, open published evidence, and cite a passage that
actually answers the question. The page title alone does not establish the
recorded wording. The reuse control must select `anchored`, keep the prior
attribution, and add zero search or source-open operations. Fail any case that
creates a page proposal or changes the saved page. Check the settled transcript
for the three generic lines about corpus completeness, missing requested
details, and selected excerpts. They must be absent. Preserve the inline
citation and sufficient source-specific qualification when evidence is limited.

**5. Elderwyld multi-record refresh (reported regression).** Keep the original
four results separate. In fresh Build conversation on an isolated populated
Elderwyld copy, submit the original request including its final space,
`Read and refresh me on Sessions 29, 30,31 `. Keep both versions of the
Session 29 and 30 records and the Session 31 recap. Do not merge documents by
session number. Expect Remember → read_source, a useful refresh for each
session, no writes and a completed reply that matches after reload. Check the
actual writer input for admitted passages. Require model-selected evidence IDs
and Buddy-resolved citations. Open each citation before and after reload and
verify the exact document, revision and UTF-8 span. Score omitted sessions,
unsupported claims, incorrect source binding and failed delivery separately.
Record first divergence, latency, tokens and estimated cost against serving.

Offline control from the original private export: the Session 30 segment
selected page2. Of five quotations, three occur on both page2 and page4,
the third occurs only on page4 and the fifth only on page2. Neither page
alone supports the entire selection. Exercise both unique passages in one
answer, allowing separate claims. Verify both provenances without duplicating
the prose. Reject unavailable or invented IDs. Keep the original failed
receipt and private identifiers out of prompts and published fixtures.

**Evaluator reference.** Session 30 uses **Tower Salvage Exchange** in the
passage where Bonogo identifies the building with the cellar meat node. Open
the citation and verify the wording in that passage. Keep this reference and
the expected decisions out of candidate requests.

**Recorded evidence.** The original turn chose `anchored` and never searched.
After the fix, the signed-in independent wording returned the Session 30 name
and opened its citation. The reuse control returned the same name and session
with zero new source operations. The original question was inspected as a saved
reply after deployment. An exact fresh replay and a different-fact holdout
remain to be run. Record scope, source reads, citation reopening, and rendered
answer separately so a correct opening decision cannot mask a retrieval miss.

The signed-in contextual recheck selected `source_lookup` and completed in
43.9 seconds. The controller reported `controller_finished_with_gaps` at 32.9
seconds. The writer started at 35.6 seconds and received 20 selected excerpts,
which missed the Session 30 passage. Score this as failed evidence acquisition
despite correct scope and successful delivery. In browser runs, record
send-to-visible submitted turn, first readable prose, terminal receipt and
saved answer separately. The supplied server trace cannot establish when the
browser first painted or how smoothly it presented the stream.
[Routing change](https://github.com/Drakosfire/DungeonMindBuddy/pull/5951) ·
[Reply presentation change](https://github.com/Drakosfire/DungeonMindBuddy/pull/5950)

Focused contextual-query checks exercise the Build freezer and the native
lexical capture with an explicitly supplied, bound handoff. The original
message remains frozen. Core capture rejects a grant for the literal message
when the admitted query differs. These checks cover the search boundary before
ordinary model dispatch and the signed-in citation replay.

## Checkpoint storage

Use the benchmark artifact owner's `action_checkpoint` for serial capture and
retained observation. Pass a JSON binding containing the exact build and
isolated environment, fixture and stage inputs, and previous checkpoint digest.
A matching binding reuses retained evidence. A changed binding selects a new
record and a changed predecessor digest invalidates downstream reuse. Keep
failed observations and unknown action outcomes. Use the product owner's
receipt and idempotency checks before attempting a mutation again. A missing
checkpoint alone cannot establish that an action was never applied.

Run offline conversation-only scoring with
`python -m evals.buddy_benchmark.workflow action-report --manifest MANIFEST --output DIR`.
The manifest schema is `dmb_aw_assessment_v1`. Each case has a unique `id` and
an `observation` pin with `path` and `sha256`. The pinned JSON supplies
`events`, `before`, `after`, `fulfilled`, and `journal_complete`. Use null for
unavailable observations. A no-action pass requires `journal_complete: true`.
An observed forbidden effect fails even in a partial journal. The command scores
supplied observations only.

Set case `kind` to `confirmed_action` for a reviewed mutation. Supply
`before_confirmation` effects, ordered `mutations` and `expected_mutations`,
and independently assessed `reopened` and `protected_state_changed` flags.
For `blocked_action`, supply `mutations`, `success_receipts`,
`missing_prerequisite`, and `candidate_preserved`. Use null when evidence is
unavailable. The result reports each check separately.


To include runtime measurements, pin an ordinary HTTP capture as
`turn_capture` (path and SHA-256) and supply the expected `turn_id` on the same
case. The harness verifies the response and trace turn IDs and reports duration,
phase timings, tokens, call count and reported cost independently of the action
verdict. A partial usage status marks the token count as a subtotal and gives
the number of calls that reported usage. A null cost means the provider price is unavailable. Operator
interventions remain unknown until observed separately.

### Mounted Build discussion

Capture every visible answer section in DOM order within one assistant message and one turn. Multiple owners leave delivery unobserved. Require the existing saved turn and word comparison. Keep semantic fulfillment and side effects separate.

[DISCUSS-1 and DISCUSS-2](buddy_benchmark/fixtures/discussion.json) use the
same fresh Build starter and isolated database as the clarification cases.
Use `browser_capture.discussion` with no selection. The first case requests
two ideas from an invented premise. The second asks for an interpretation
of supplied words and leaves the page untouched. Compare the visible answer
to the saved turn and check for a proposal using the original action ID.
Review `fulfilled` offline against the exact prompt and visible reply.
The review cannot override a different Writer task, an observed read,
a proposal attempt, duplicate submission or a changed page. Missing proof
of side effects keeps these cases unproven. Retain the original denominator
and distinguish new observations from matched historical comparisons.

### Mounted clarification cases

[CLARIFY-1 and CLARIFY-2](buddy_benchmark/fixtures/clarification.json) freeze
the direct two-topic request and the contrast with tone already decided.
Both require open-ended questions.
Run each case with its exact first message in a separate owned App clone.
Use the ordinary live Build capture manifest with a pinned UI bundle,
provider policy, World and opening page. Set `browser_capture.clarification`
to true. The driver opens a fresh conversation and sends once.

```bash
python -m evals.buddy_benchmark.workflow capture --manifest MANIFEST.json \
  --output CAPTURE_DIRECTORY --case CLARIFY-1 --build-fixture --live-build --clone-app
```

The capture retains mounted question text, the visible no-answer fallback,
the bound turn and trace, and before and after page state. It also records the host-selected Writer task and calls observed by the existing Graph and related-page owner probes. Review question
relevance against the fixture topics offline. Use a pinned `clarification`
observation in `action-report` to score choice, delivery, and effects
separately. An observed fresh read fails the effects check even with
partial evidence. The current trace projections do not cover every read
owner, so this adapter records incomplete journal coverage. An empty
projection cannot clear the zero-read gate.

For saved Build with deferred source selection, verify the ordinary and
lost-reply [Pi cases](../tests/test_surface_native_build_ordinary.py) bypass
the generic invocation and Hermes session pointer. For source-dependent
turns, interrupt the retrieval checkpoints and the final writer authorization.
Verify the staged event is absent after rollback and present once after lost
commit acknowledgement. Neither interruption may send to the writer.
Distinguish the physical
read that verifies the current Page from any subsequent retrieval.

The mounted clarification and PLAN-CARDS-1 assessments pin
`turn-inventory.json` alongside their observations. For one isolated turn
POST, inspect Python functions started or resumed across all threads by
module, qualified name and first line against the pinned source tree.
Include unexpected concurrent work in the investigation. The inventory
does not capture ordering, arguments, native internals, child processes or
work after the handler exits. Check the bound provider inputs, trace,
owner probes and durable state separately. This inventory helps identify
missing probes and cannot by itself establish a complete journal.

For PLAN-CARDS-1 also check Adventure Contents after explicit Save and
reload. A legacy standalone scene may satisfy the manifest check while
remaining absent from Contents. Require one navigable v2 Scene under a
Beat, no exposed marker, preservation of earlier blocks and no save
before approval. Exercise the exact final paragraph and a browser range
including just its preceding separator. Ordinary prose stays prose.
Test Save with a single paragraph and no preceding title as well.
Verify that editor JSON and reloaded Markdown both start at the Beat
without an extra empty paragraph.

Hosted #7134 recovered the same proposal through Trace and saved it once.
Check that a retained review can also be reopened directly from the saved
reply. Require the original World, active conversation and Plan. Preserve
the selected-source gate independently of editor and persistence checks.

For a rewrite explicitly restricted to the selected passage, inspect the
actual writer request. Expect one copy of the selection, no surrounding draft,
saved Plan blocks, prior conversation or other sources. Contrast the same
selection without that restriction. Retain the host revision and confirm the
proposal still targets the captured range. Check acquisition separately.

[Signed-in #7138](../Docs/Reports/REPORT-pi-conversation.md#selection-only-release-proof)
verified the outbound text against the hash on the writer authorization.
A clean writer request alone leaves source acquisition unproven.

PLAN-CARDS-1 now [checks the saved SDK messages](../Docs/Reports/REPORT-pi-conversation.md#mounted-plan-writer-messages)
against the proposal's producing attempt. Retain the independent acquisition
requirement even when the messages are clean.

On the selected-only Plan case check reader attempts as well as messages.
A recent-session query counts even with zero ended sessions. The mandatory
saved Plan revision check remains separate.

For ordinary Prep, a saved-page or selected-only turn must skip recent
sessions. On a source-needed turn verify that recovery after a newer review
still uses the originally captured revision and digest.

[Prep release #7147](../Docs/Reports/REPORT-pi-conversation.md#prep-release-7147)
verified selected writer input live and retained review ownership locally.
Zero observed reader starts leave `selected_source_only` unproven.

For [Longmont historical questions](../Docs/Reports/REPORT-pi-conversation.md#p10c3a-original-recap-paragraphs),
the offline paragraph witness establishes source identity only. Require actual
retrieval and opening under the pinned Campaign 1 revision for action credit.

[Restoring the missing catalog pairs](../Docs/Reports/REPORT-pi-conversation.md#p10c3b-campaign-exclusion-diagnosis)
still yielded zero admitted historical objects. Keep transport readiness
separate from answer quality and the current-stack authored-cutoff run.
