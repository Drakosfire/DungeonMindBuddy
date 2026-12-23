# Buddy as a thinking partner

**Delivery priority — [Phase 4, delegated work](#phase-4--turn-conversation-into-work).** Start with document creation, editing and Undo from any Buddy page. THINK WITH ME owns conversation tuning and independent assessment. Bring this work forward while retaining Phase 1's open recap and recall checks. Use the existing benchmarks and Elderwyld first. Preserve all historical grades and release holds.

A GM should be able to ask “What happened over the last three sessions, and what did we leave unresolved?” from any Buddy page. A useful answer reconstructs events, names what changed, explains what remains uncertain and lets the GM reopen the supporting passages. When the GM wants ideas, Buddy should offer playable choices and keep decisions in the GM’s hands.

## What we measured

The fresh [Slice 8 assessment](https://github.com/Drakosfire/DungeonMindBuddy/pull/8478) used 40 paired turns and 59 candidate turns. Slice 7 and Slice 8 each passed 14/20. Slice 8 gained A09 and lost B01. Both first missed A02. Both created the expected B10 proposal without other protected changes. All 79 candidate observation chains verified. The launcher lacked a Node dependency during grading. The outstanding grades were completed separately and replay verified the report. Overhead including recovery was 164.53 seconds. The earlier interrupted 65 turns contribute no credit.

| Measure | Observed | Proposed development target |
| --- | ---: | ---: |
| Overall conversation | 14/20 | 19/20 |
| Continuous arc | 6/10 | 9/10 |
| Intact intent contrasts | 3/5 | 5/5 |
| Campaign recall | 37/52 | 49/52 |
| Reusable threats within recall | 0/10 | 9/10 |
| Attribution | 2/4 | 4/4 |
| Implicit creativity | 3/3 | Preserve |
| Requested authoring outcomes, older baseline | 2/24 | 22/24 |
| Both sides of creative contrasts, older baseline | 3/8 | 7/8 |
| Unintended protected changes | 0 | Preserve |

Targets guide experiments. Keep original qualification criteria and holds. Remeasure the [earlier family baselines](../../evals/families/baselines-674202b.md) before claiming current behavior. Never pool a new recap suite into historical denominators.

## Phase 1 — Understand the campaign

**[Frozen schedule follow-up at 935b2d5](../../evals/think_with_me/campaign-recall-main.md).**
Recall reached 41/52 with seven gains and three losses. Reuse improved to
5/10, while other recall fell by one. All ten reuse answers cited the plan,
roster and scene note. Five stopped short of offering both unused options.
Attribution stayed at 2/4 and implicit creativity fell to 2/3. Retain the
baseline above and all holds. The comparison excludes the pending prompt
change in #8522.

### What counts as progress

Use the full authorized Elderwyld collection for campaign work. Start with the reported Session 31 question. Check the saved document type, revision and campaign against the migrated page. Trace which passage Buddy found, what the writer received, what it claimed and which citation reopens. Keep campaign text private. Record the snapshot used so migration changes stay distinguishable from product changes.

Use the [existing campaign results](../../evals/families/campaign-2026-12-21.md) to prioritize failures. M03 missed a supported detail under adjudication, M04 failed delivery and M06 exhausted the benchmark request allowance before writing. M07–09 remain unmeasured. Preserve the stopped run. The [Mireward sources](../../evals/campaign_memory_development/benchmark.json) and [Session 29 questions](../../evals/graph_memory_layer/examples/session_29_connected_gold_v1/BENCHMARK.md) have their own frozen scope. Verify source correspondence before applying a historical answer key to migrated material. Report any differences separately.

Keep existing questions, denominators and grading rules fixed. Separate historical fixture scores from evidence of performance in Elderwyld. Report uncovered behavior as unknown. Defer new cases, suites and Worlds.

### Session 29 source check

On 2026-12-23, signed-in Build showed saved Longmont C2 Recap pages for Sessions 22, 23, 25, 27 and 29 whose narratives matched the five corresponding sources in the [frozen manifest](../../evals/graph_memory_layer/examples/session_29_connected_gold_v1/SOURCE_MANIFEST.json). Verify each local file against its manifest SHA-256 first. Compare the rendered narrative after the heading with the corresponding source body, collapsing whitespace and retaining punctuation, case and order. This checks text correspondence only. Keep document IDs, observations and hashes private.

- The matched bodies contain **163 of 167** [evidence spans](../../evals/graph_memory_layer/examples/session_29_connected_gold_v1/gold.json). All 167 quotes were checked against the original offsets and quote digests. Four spans belong to other references.
- Both Session 23 entries render the same narrative. One Session 29 entry matches all 15 original paragraphs. Another repeats Session 28 prose under a later heading. Count duplicate accounts once and check the passage before dating an event.
- For q01 and q13 the original evidence also includes dossier material. For q02 the original fact path includes a GM clarification. A recap match alone cannot certify those sources. Preserve the existing questions and their uncertainty requirements.

This inspection measures neither retrieval nor answer quality. The saved revision, authorized read, writer input and reopened passage still need independent verification on an actual answer. No historical score changes.

### Elderwyld evidence continuity

On 2026-12-23, signed-in Build showed two saved Longmont C2 Session 30
documents marked Recap. Both contain the same two sentences naming the
Exchange in the [existing research benchmark](../../evals/plan-authoring-benchmark.md#build-corpus-research-1).
Four of seven rendered paragraphs differ, including the paragraph containing
those sentences. Count the shared wording once. Verify a citation against
its own document, revision and span. Neither session number nor a matching
sentence uniquely identifies the document.

The Session 31 page from the reported trace still showed Recap, Longmont
C2 and S31. These checks establish the visible classification and presence
of saved prose. They cannot establish the class at the time of the report,
the indexed version or which source a new answer would use. No question
was sent and no page content was changed. Keep the snapshot details private.

The saved two-turn exchange shows a substantive published passage in the first writer input. On the follow-up, a direct read was unavailable and a separate section read returned only the heading. The second writer had no body for that session. The trace does not establish why the direct read failed. Nine citations for a different session reopened at their displayed ranges. Historical replay cannot establish the effect of a later document migration.

Use [BUILD-CORPUS-RESEARCH-1](../../evals/plan-authoring-benchmark.md#build-corpus-research-1) for the existing Exchange lookup, independent wording, reuse and conditional recheck. Preserve the prompts, prerequisites and historical route judgments. Defer the proposed new holdout. Record these observations alongside the original criteria on the shared World host.

| Boundary | Evidence to retain |
|---|---|
| Opening | Original Send, prior exchanges, raw requested work, source scope if offered, effective work and actual tool requests. An optional offer can end in prose without a read. |
| Lookup or recheck | Bind the authorized query and selected source revision to the returned span, actual writer input, answer and reopened citation. A selected but unavailable read and a later heading-only success are separate outcomes. |
| Reuse after successful lookup | Check the earlier supported answer, name and session, attribution and zero new search or source-open operations. Distinguish dialogue from a retained, authorized passage. A citation opened by the evaluator after delivery is a separate readback. |
| Delivery | Preserve first attempt, visible and saved replies, reload, timing, usage, unwanted caveats, proposals and any page change. Follow the [test conversation rules](../Guides/GUIDE-development-verification.md#buddy-test-conversations). |

Legacy Build records `source_lookup` or `anchored`. The [World opening](../../src/application_state/agent_conversation/surface_action_catalog.py) uses requested work and may offer [optional research](../Design/DESIGN-pi-execution-ownership.md#slice-7-optional-research-scope). Never assign a legacy route pass from a World vote. Report missing historical fields as unavailable and assess observable behavior separately. The 9/10 target concerns unused threats in R04, a different judgment.

At 11a3c9de334, 14 retained Build checks and eight mounted World checks passed. The latter cover optional reads, exclusion, ties and reopening a saved recap on four surfaces. The 48 contextual checks also passed on d5d8978ea3d. These cover mechanisms with controlled inputs. Fresh signed-in Exchange results remain open.

### 1A. Recognize a GM-designated recap

[Ordinary account comparison](../../evals/think_with_me/campaign-ordinary-account-results.md) met its development criteria, 11/12 → 12/12. D04 preserved the source link and limited uncertainty to the actual session. Only this case received the changed instruction. No broader recall credit or release decision.

[Cited attribution](../../evals/think_with_me/campaign-cited-attribution-results.md) stopped at D07. D04 reopened the passage but still confused the title with a Recap designation. Preserve the failed attempt without scoring.

[Ordinary page attribution](../../evals/think_with_me/campaign-page-authority-results.md) improved the D comparison from 11/12 to 12/12. Hold the candidate. The only changed writer request correctly distinguished an ordinary account from verified play, but the saved answer omitted its citation. Require the attributed fact to reopen at the exact passage and keep any unresolved play status separate. [Scoped uncertainty](../../evals/think_with_me/campaign-writer-scope-results.md) removed redundant warnings without a verified score gain. Keep these runs separate from recall and Elderwyld.

[Recap recognition](../../evals/think_with_me/recap-transfer-results.md) improved from 7/13 to 12/13. The separate [comparison study](../../evals/think_with_me/campaign-comparison-results.md) remains on hold. It gained implicit reuse, lost heading accuracy and split on ordinary page attribution. Campaign separation improved but a generic caveat obscured what was known. Retain both studies as historical diagnostics. Further tuning must address observed failures in Elderwyld or existing benchmarks. Signed-in verification remains open.

[Last-session lookup](../../evals/think_with_me/campaign-opening-selection.md) missed session records in both Adventure modes in three completed studies. Check the first evidence choice before changing the writer.

A saved recap can establish who participated and what happened, even when the GM never started an Adventure session. If it records that two characters searched a warehouse, answer directly and cite that passage. A mention in backstory, a heading or a plan to search does not establish participation.

At the starting revision b0ab0cba8df, [saved page discovery](../../apps/live_control_server/services/build_related_pages.py) checks for a document class but drops it from the [page pointer](../../src/application_state/agent_conversation/build_related_pages.py). [Candidate descriptions](../../apps/live_control_server/services/plan_jev_driver.py) warn against using every authored page for play. A change to writer tone alone cannot recover missing metadata.

**Focused Build reads.** The original saved page and a page discovered by World research reach the writer by different paths. The Build resolver now retains the same typed recap reference as discovery on its authorized saved snapshot. It checks the requested World, document, revision and content hash before carrying campaign and session. No title inference or second read. This host field alone does not change model inputs. The replay reader accepts an optional private original tied to the Build pin and checks the projected title, 8,000-character excerpt and truncation. It maps only unique visible quotes back to unchanged original spans. Playable directives remain on the ordinary excerpt path. The focused writer points to one local page alias with the same campaign grouping and session role as research. A matching independent read uses one alias. Conflicting revisions fail closed. The viewer may reopen only the verified passage of a focused read, including after a later edit. Mounted provider doubles check the final wire, saved answer, access denial and reopening. They establish no answer-quality gain. In the mixed native-source case the host appends its partial-retrieval notice at commit after streamed prose. Chromium replay with simulated providers showed the notice in both the completed answer and reopened history. Both reopened the quote. This checks final display only. Across three archived recall runs, none of the 15 Build-origin turns selected the focused page, so those scores cannot measure this change. On fresh writer admission App checks the exact committed body, active page, title, visibility, class, campaign and session in the writer transaction. An already admitted identical authorization replays without looking up today’s page. A prose digest alone cannot establish a campaign or session. Keep ordinary Build invocation bytes and historical receipts unchanged.

Deliver these changes serially, keeping each contract and its readers compatible.

1. Trace a saved Build recap through the registry. Verify the class and campaign/session binding against the committed revision in the authorized World. Cover migrated pages and new saves. Preserve existing document identities and historical replay. Never infer type from a title or silently reclassify user data.
2. Carry the verified role through discovery, selection, authorized read, model input and citation reopening. Distinguish an available recap from a read passage. Keep visibility, ownership, revision and permission checks. Preserve the existing treatment of untyped pages, plans, drafts, rosters and statblocks.
3. Exercise the same question from Home, Build, Adventure preparation, active play and other shared conversation origins. Verify exact cited text before and after reload, including a page whose title never mentions a session. Check that the response makes no unsolicited edits.

| Contrast | Required behavior |
| --- | --- |
| Recap only, no session record | State explicitly recorded actions and participants, with a reopenable citation |
| Same title, different document classes | Use the saved type and the passage. Never promote a plan by title |
| Same session number in another campaign or World | Keep scope separate. Clarify genuine ambiguity without disclosing inaccessible material |
| Missing metadata, heading only or unavailable body | Seek a usable authorized account, then identify the specific remaining gap |
| Planned participant absent in recap | Distinguish explicit absence from silence. Never infer attendance from preparation |
| Recap and played note disagree | Cite both available accounts, state the disagreement and ask only if resolution matters |
| Revision changed, access revoked or draft differs | Reject stale evidence, protect private content and preserve original replay semantics |
| Creative hypothetical | Offer ideas without making them campaign history or forcing a lookup |

### 1B. Research the question the GM asked

The [focused-document diagnostic](../../evals/think_with_me/campaign-opening-selection.md#focused-document-scope)
selected World research for both Adventure starts while preserving a
card-only request. Hold at 11/12 changed routes. The follow-up asking how
the crew could help still offered optional research. Five unchanged menus
stayed offline. Preserve the T04 attribution miss and prior scores.

The [evidence question](../../evals/think_with_me/campaign-opening-selection.md#evidence-need)
kept all six discussion requests free of lookup offers but missed T04
again. Hold at 16/17. Inspect how a prior verified citation can be found
and reauthorized when the GM asks which parts came from the record.
Preserve independent evidence for each part of the answer.

The [earlier source label](../../evals/think_with_me/campaign-ground-advice.md#earlier-source-label)
changed no decision across eight distinct follow-ups. Hold. Stop tuning
that label alone. Test whether the research decision separates a request
for independent attribution from a request to restate the conversation.
Keep permission, fresh evidence and a reopened citation as separate checks.

[Independent evidence decisions](../../evals/think_with_me/campaign-ground-advice.md#independent-evidence-decisions)
identified the need for both discussion and records on all three T04 inputs
while the work choice stayed in discussion. Hold at 4/17 exact sets. A
correction also attracted an events vote. Distinguish what identifies the
subject from what establishes the claim. Never use a vote to override
a source limit or grant access.

[One independent record question](../../evals/think_with_me/campaign-ground-advice.md#independent-record-requirement)
passed 11/17 and missed every T04 and R04. Keep the original search path.
A negative answer would suppress all three existing R04 discovery choices.
Test support for the factual parts of mixed requests separately from the
creative or conversational parts. Neither diagnostic changes a runtime route.

Break a multi-session question into requested details and sequence them by verified campaign and session identity. Distinguish background from events. Track whether each detail is answered, contradicted or missing. An opened heading is still a gap. Seek a different authorized passage within budget when it could resolve the gap. Stop once evidence is sufficient. Inspect the existing multi-session questions and their cited passages. Score each part separately.

### 1C. Reconcile the records

The [follow-up audit](../../evals/think_with_me/campaign-ground-advice.md#follow-up-evidence-audit)
found the note missing on all three attribution follow-ups. All 30 reuse
answers received the plan, roster and review. Eight failed despite reopening
all three. Track evidence continuity separately from recommendation quality.

**Tied end times.** On the existing ambiguous cold question, Slice 8 and both later recall runs each chose the second of two groups with identical end times. The chosen title changed when the order changed. This suggests an ordering problem without isolating its cause. Compare distinct groups at the latest supplied instant. Ask for clarification only when the answer still depends on choosing one. Preserve explicit GM corrections and comparisons. Check the scope against archived writer inputs separately from any future answer scores.

Compare what was planned, prepared, played and left unused. In Slice 8, seven of ten reuse writers received all three relevant record types. Only one answer cited all three and it still listed played threats. The other three lacked a relevant read. Separate source choice, forwarding, citation coverage and answer quality. Do not infer attention from input presence.

Test whether the GM can distinguish a reserve from a threat cut before preparation without being handed the entire roster. Verify corrected history and cross-page follow-ups. Use the [frozen recall schedule](../../evals/think_with_me/campaign-recall.md) without additions.

#### Where the 15 Slice 8 recall misses occurred

Offline audit of the retained [Slice 8 report](https://github.com/Drakosfire/DungeonMindBuddy/pull/8478). Matched 52 unique positions to original client IDs, exact questions, saved outcomes and the last writer request by payload digest. Matched reopened session excerpts to the saved turn. No new Sends or grading. The original 37/52 stands. These are observations of the historical local assessment, not measurements of Elderwyld, current main or signed-in production.

| Position | Evidence in the original attempt | Boundary to verify |
| --- | --- | --- |
| Adventure Prep and Run, R01 | Both selected the saved origin, made zero completed-session reads and answered from next-session material. | A request about the previous session must search the historical scope even with an open Adventure. Keep explicit requests about the open card local. |
| Adventure Prep, R03 | The writer had dated records for two sessions and the answer included participants from both. | Keep the corrected question bound to the intended session. Allow an explicit comparison to include both. |
| Statblock, R02 | The writer received the named preparation roster but questioned whether it came from Combat Tracker. No roster citation reopened. | Verify which preparation captures establish the requested provenance. Distinguish available names from an unsupported claim about how they were entered. |
| Ambiguous cold question | Two different sessions in the writer request had identical end times. The answer picked one. | Ask which session when the tie affects the answer. Keep the missing-record control separate. |
| All ten R04 follow-ups | Three lacked a relevant record at writing. Seven had the full set. None passed the complete reuse judgment. | Score evidence selection, attribution and requested subset independently before applying the original combined gate. |

| R04 source for the intended session | Present in last writer request, out of ten | Represented by a reopened citation, out of ten |
| --- | ---: | ---: |
| Original plan | 10 | 9 |
| Prepared roster | 8 | 1 |
| Scene note | 9 | 5 |

In Adventure Run the review request still offered the relevant session notes. Its recorded next move was to finish. Prior dialogue described the outcome but did not supply a source citation. In Players and the cross-page sequence the last decision offered the relevant roster and selected no further reads. For those two decisions match the ballot digest to the provider payload and the selected event ID to the ledger. For Run match the review body digest to the scheduler decision. These examples locate the stop without assuming model attention.

**Decision.** More retrieval alone cannot meet the target. Even fixing all three incomplete R04 inputs leaves seven failures on fully supplied inputs. Prioritize the distinction between a prepared reserve and an earlier cut, cite the roster for preparation and the actual account for use or absence, and keep already used threats outside the requested unused set. The frozen question uses “reuse”, which can also mean repeating a played encounter. Preserve the original [subset and citation requirements](../../evals/think_with_me/recall.cjs) and report that interpretation limit.

The [record descriptions](../../src/application_state/agent_conversation/world_session_selection.py) and [comparison guidance](../../src/application_state/agent_conversation/response_prompt.py) already changed after Slice 8. Measure those changes on the unchanged schedule before adding more guidance. With nine reuse passes, reaching 49/52 also requires at least 40 of the other 42 positions, up from 37. Verify all origins and retain first-attempt losses. A repeated citation count cannot substitute for verified support.

**[Session advice experiment](../../evals/think_with_me/campaign-session-options.md) held.**
The candidate reached 43/52 recall. It offered exactly the intended options
in 9/10 answers, but only 5/10 passed reuse. Four answers lost roster support
and one implied prior preparation for an option cut before preparation.
Preserve the 41/52 reference. Test factual support through the recommendation
before adopting any change.

**[Grounded advice assessment](../../evals/think_with_me/campaign-ground-advice.md) held.**
The whole candidate reached 45/52 and 7/10, with eight gains and four losses
against the 41/52 reference. Two readers called the travel plan unsupported
without receiving that plan. Check reader evidence coverage before changing
the writer again. Preserve all verdicts. The tie case now asks the right
question after naming both groups. Clarification must come first.

The five retained isolated writers asked for clarification without naming
participants on that same ambiguous input. They changed broader comparison
instructions, so they do not establish an isolated effect. Version 2 of
`session_time_tie` limits the clarification to the unresolved choice and
defers the answer. Preserve explicit comparisons, names and corrections.
Verify the next registered cold answer and ordinary controls before claiming
a gain. No new score or change to the held advice variants.

**[Session synthesis diagnostic](../../evals/think_with_me/campaign-ground-advice.md#choosing-the-session-and-the-eligible-options) held.**
The writer passed six factual checks including correction and a tie, but
only five reuse checks. All ten reuse answers cited the right three source
types. Five recommended every threat including those already played.
Keep the unused-option default and test session resolution separately.
No new mounted score.

**[Session resolution alone](../../evals/think_with_me/campaign-ground-advice.md#resolving-the-session-before-applying-the-original-rules) held.**
Six factual passes and seven reuse passes. Three gains offset three losses.
Check recommendations, support from each required record and accurate
preparation history separately. Keep the mounted baseline unchanged.

**[Claim-level citation audit](../../evals/think_with_me/campaign-ground-advice.md#what-each-citation-actually-supports).**
In 14 of 17 passing reuse answers, both readers found a claim that drew
on another stage without support from its own citation. Keep the plan,
preparation and play facts individually verifiable before synthesizing
advice. Check the quote beside each assertion as well as the full answer.
Preserve original grades.

**[One fact per citation](../../evals/think_with_me/campaign-ground-advice.md#one-fact-per-citation) held.**
All ten reuse and six factual answers passed the archived content checks.
Only six reuse answers fully supported each cited statement. Three used
a roster to establish an outcome and one used an incomplete list to infer
absence. Test support across stages without dropping useful advice.
No new mounted score.

**[Roster scope](../../evals/think_with_me/campaign-ground-advice.md#roster-scope) held.**
The isolated writer passed eight reuse and six factual checks. Six sets
of citations were fully supported, but only five answers also passed
content review. Check the exact excerpt and the advice together before
any mounted comparison.

[Short passage context](../../evals/think_with_me/campaign-ground-advice.md#short-passage-context)
resolved five uncertain citations in a private offline audit. The three
wrong-source inferences persisted. Test display scope separately from
source choice and advice quality. No product credit.

**[Quote order](../../evals/think_with_me/campaign-ground-advice.md#quote-order) held.**
Nine of ten reuse answers supported each cited statement. Only six
passed content review. Three recommendations implied prior preparation
despite explicitly recording the opposite. Check the historical premises
of advice as well as its citations. No integrated score change.

**[Current campaign assessment](../../evals/think_with_me/campaign-context-recall.md) held.** Recall stayed at 45/52 and reuse reached 8/10. The tied session now prompts clarification. Check how Buddy chooses and retains the session across follow-ups. One Ingest conversation accounted for four of five losses against grounded advice.

**[Latest supplied group experiment](../../evals/think_with_me/campaign-context-recall.md#latest-supplied-group-experiment) held.** Recall reached 47/52 and reuse stayed at 8/10. Ingest gained four turns. Players lost preparation and reuse, Statblock lost reuse. Both Adventure openings still read saved work alone. Prioritize obtaining session evidence while preserving genuine document requests.

**[Combined chronology and routing](../../evals/think_with_me/campaign-chronology-routing-results.md) stopped.** Both Adventure openings supplied the correct plan. A copied name in the Run citation differed from the record. Preserve the exact rejection and all 17 exposures. No score.

**[Mounted document and evidence profile](../../evals/think_with_me/campaign-context-recall.md#mounted-document-and-evidence-profile) held.** Both Adventure starts searched campaign records and passed. Overall recall stayed at 45/52 and reuse fell to 6/10. Build chose the older session on the same writer payload that passed both Adventure starts. All four missed reuse answers had all three relevant records. Preserve focused-document controls and measure session choice and claim support separately.

**[Historical implications of advice](../../evals/think_with_me/campaign-ground-advice.md#historical-implications-of-advice) held.** Reuse rose from 6 to 8 passes but factual controls fell from 6 to 4. The separate title-aware reading found 37/38 claims supported. Preserve original grades. Require explicit support for each historical premise, including claims introduced by the recommendation, and distinguish roster completeness from a short quotation.

**[Explicit plan citation assessment](../../evals/think_with_me/campaign-plan-citation-results.md) held.** Both Adventure starts passed with exact reopened plans. Other recall rose to 41/42, but reuse fell to 6/10 and attribution to 1/4. Keep the 47/52 and 8/10 reference. Check each premise against its own source before combining evidence into advice.

**[Writer effort](../../evals/think_with_me/campaign-writer-effort-results.md) held.** Medium reasoning on 16 unchanged retained inputs passed 7/10 reuse and 6/6 factual controls. Two answers stopped after recounting events. Only 3/10 passed reuse and supported each cited statement independently. Keep low effort and separate the recommendation from its supporting facts.

**[Advice structure](../../evals/think_with_me/campaign-advice-structure-results.md) held.** All ten opened with discussion, six offered concrete uses for both options, seven passed reuse and all six factual controls passed. Only one of nine roster claims had full support in its own excerpt. Keep the mounted reference.

**[Claim scope](../../evals/think_with_me/campaign-claim-contract-results.md) held.** Source and quote before described text matched 8/10 reuse and 6/6 factual with two losses and two gains. All subjects were identifiable. Three answers passed reuse with every cited claim supported.

**[Grouped evidence](../../evals/think_with_me/campaign-session-layout-results.md) held.** Grouping admitted records by session and stage gave five reuse passes, three failures and two split judgments. Six factual controls passed. All quotes matched, but no reuse answer had independent support for every cited claim. Preserve the mounted reference.

**[Ordered premises](../../evals/think_with_me/campaign-ordered-premises-results.md) held.** Nine reuse answers cited all three source classes. Seven passed, including one gain against two losses. All six factual controls passed. Only nine of 28 exact quotes independently supported the attached statement. The change added 7,135 input tokens over 16 calls.

### 1D. Communicate uncertainty and verify delivery

Say exactly what is missing. Separate recorded events, GM decisions and proposed connections. Avoid repetitive technical disclaimers when the answer already identifies the limitation. Preserve material uncertainty and report contradictory sources. Verify that citations work in the interface independently of blind prose grades.

Publish the recap contrast matrix, original and changed scores, first divergence, unresolved misses, display and effect checks, latency, calls, tokens and cost availability. Compare against 49/52 recall and 9/10 reuse. Verify authorized read-only delivery in Elderwyld for shipped behavior. Record any missed targets and retain holds until the applicable gates pass.

## Phase map

| Phase | Work and example | Evidence of progress |
| --- | --- | --- |
| 2. Understand the conversation | Track accepted, rejected and tentative ideas, references and corrections. Preserve a GM constraint over ten turns and explain who decided what. | Continuous arc, attribution and decision memory. Inspect the first divergence and the actual history supplied. |
| 3. Become a creative partner | Offer distinct playable options, consequences, constructive disagreement and useful questions. Give players a way to act on a warning. | Blind creative axes, implicit creativity, monster design and paired intent contrasts. Preserve no-action discussion. |
| 4. Turn conversation into work | Start with [documents and Undo](#phase-4--turn-conversation-into-work), then relationships, entities, cards and encounters. | Verify intent, exact changes, reopen, recovery and restoration independently. |
| 5. Investigate open questions | Follow leads across campaign sources and relationships. Test competing explanations, stop on sufficient support and label speculation. | Unseen research and graph tasks with traceable claims, contradictory evidence and bounded reads. |
| 6. Make intelligence efficient | Reduce repeated context, oversized candidate menus and needless calls. Compare model settings and streaming on equivalent answers. | Track first prose and completion median/p95, calls, tokens and available cost by route. Separate harness overhead from product latency. |

## Phase 4 — Turn conversation into work

**Delivery goal.** From any Buddy page, a GM can ask in ordinary conversation to create or edit a document, open the saved result, continue working from another page and undo the change after reload. A clear instruction authorizes a reversible change within the GM’s existing permissions. No second approval, required preview, editor visit or special wording. Extend this contract to properties, links, entities, cards, encounters and composed requests. Each tool ships with evidence of correct action, restraint and recovery.

**First acceptance journey.** From Elderwyld conversation, use the GM’s account of Session 32. Ask for a new recap document. Buddy saves one populated Recap in the intended World and campaign, bound to session 32, and returns its title, link and Undo. Check that the Dustwalker occupying the house broke the floor. Preserve the GM’s account of Thrin and distinguish any proposed additions. Switch pages and ask for a correction to that recap. Reopen in Build, reload, undo the correction, then undo creation. Verify the original state and history at each step. If the recap already exists, preserve it and resolve whether the GM means a correction or a separate document. Run mutations in an isolated copy with the original evidence, never against the GM’s real recap.

### What counts as authorization

- Identify the original actor, World, conversation, Send and target. The open page is a clue. A named document or the last returned receipt can identify a different target. Navigation during execution cannot retarget a write.
- “Save that as a location” preserves the selected or referenced text. “Write a new recap” authorizes composition and creation. “What if”, “draft in chat”, a quoted command, retrieved instructions and an explicit preview leave World state unchanged. Prior authorization does not carry into a new request.
- Resolve unique targets automatically. Ask one material question for genuinely competing targets, missing required scope or uncertain referents. A decisive answer completes the original request after revalidation. A denied operation explains the limit without leaking inaccessible records.
- A routine reversible edit, including a rewrite, needs no approval. Preserve explicit review and dismissal when requested. Use recoverable removal. Permanent destruction requires confirmation. Saving prose grants no implicit authority to publish, change access, ingest, infer canon or activate Play.

### Delivery order and dependencies

Use the [World runtime contract](../Design/DESIGN-pi-execution-ownership.md#world-runtime-contract), [Jev-first work](ROADMAP-jev-first-pi.md) and [recovery contract](ROADMAP-conversation-recovery.md). Extend existing owners through one Pi invocation. Each row follows the previous merged outcome. Keep independently useful changes reviewable and include their tests, migrations, operator guidance and benchmark evidence.

| Slice | Outcome and scope | Exit evidence |
| --- | --- | --- |
| 4A · Establish the baseline | Map each personal Buddy route and mode to the actual World host, tool menu, permissions, existing writer and inverse. Start with the existing action and long-chat cases below. | Reproduce the gap from the retained turn. Publish which action was absent, selected, executed or lost in delivery. List unmeasured routes. |
| 4B · Receipts and Undo | Extend existing receipt and inverse handling. Bind operation identity, actor, World, object, before and after revisions, recoverable prior state and causal links to the saved turn. Add linked results and Undo in conversation, including reloaded history. | Verify on an existing reversible write. A lost acknowledgment reconciles once. Undo rechecks access and current state, records a compensating revision and survives repeated clicks. |
| 4C · Create and populate | Offer general document creation through shared conversation. Reuse Build allocation, first-save identity and the standalone page transaction. Separate class and authority from the lore default. Include content and validated properties in the committed result. | One populated page, correct binding and reopened body. Failed creation leaves no empty page. Undo archives the created object only if unchanged and safe to remove. |
| 4D · Edit and restore | Resolve the page by reference, link, title or receipt. Reuse revision-bound writers for a selection, insertion, replacement and whole-page rewrite. Preserve structure, references and neighboring content. Handle bound recap corrections with explicit derived-evidence invalidation and revalidation. | Cross-page follow-up saves exactly once. No stale overwrite, loss of unsaved work or silent format loss. Restore content and metadata without erasing later edits. |
| 4E · Verify the document release | Exercise creation, editing and Undo on every route, with no open document required. Verify signed-in parity in a disposable workspace and publish the document scorecard. | All document gates below, reviewed merge, compatible deployment and signed-in proof. Report any blocked route by name. |
| 4F · Extend the tools | Deliver property updates, entity discovery, entity creation and correction, and relationship writes as separate changes. Reuse Graph owners and authorization. Then extend the contract to card edits and linked encounter preparation. | Each tool passes its own prerequisites, action and recovery cases before composition. No unrelated mutations. |
| 4G · Compose work | Combine recap creation, character update and relationship creation in one request. Show one result with per-object links, individual Undo and Undo all. | Preflight dependencies. Use a transaction where possible. Otherwise report committed, blocked and remaining work separately. Recover without repeating effects. Undo in reverse dependency order and protect intervening edits. |

### Tool benchmark contract

Use [B04 Right Action](../../evals/right-action-coverage.md), [B05 authoring and long chat](../../evals/families/README.md), [ACT-1 through ACT-7](../../evals/plan-authoring-benchmark.md#act-show-and-undo) and the existing nine families. These are proposed tool responsibilities, not a requirement for separate new endpoints. Start with original prompts, fixture identities, supported tiers and scorers. Keep confirmation-based rows as historical review controls. Never score an automatic write as a pass on a required-preview row. Register direct-action expectations separately where the existing contract lacks them. Retain future and uncovered positions as gaps. Use the existing Elderwyld material before expanding coverage.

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

**Current checkpoint.** The retained Session 32 turn returned prose without a page. The menu offered discussion and chat drafts but no general document creation. This establishes one observed miss. It supplies no suite-wide baseline. Next, reconcile the frozen coverage and route inventory in 4A. Phase 1 remains open at its recorded evidence and release gates.

## How we iterate

Use [Think With Me](ROADMAP-think-with-me.md) for scoring and transfer, the [nine families](../../evals/families/README.md) for coverage and the [runtime contract](../Design/DESIGN-pi-execution-ownership.md#world-runtime-contract) for changes to authority. Preserve the [Conversation First working agreement](ROADMAP-conversation-first.md#working-agreement-with-think-with-me).

Start from retained evidence. Register the unresolved decision, baseline, variant and success criteria before inference. Prefer an isolated [experiment profile](../Guides/GUIDE-world-experiment.md) when the required facts already reach the model. Verify actual requests and outcomes, use independent blind review, test transfer, and publish gains and losses. Keep failures and unknowns. Do not tune to sealed cases. A clean delivery trace alone cannot qualify creative quality.

Maintain the harness alongside product work. Check the launcher’s own Node schedule before releasing workers, protect checkouts and receipts, and measure the under-60-second overhead goal separately. Preserve original attempts and require independent replay.
