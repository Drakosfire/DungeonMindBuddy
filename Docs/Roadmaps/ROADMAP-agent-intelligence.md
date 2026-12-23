# Buddy as a thinking partner

**Active objective — Phase 1, Understand the campaign.** THINK WITH ME owns conversation tuning and independent assessment. Begin with saved Recap pages in Elderwyld. Work through the existing benchmarks before adding any more. Master Elderwyld before building another World. Phases 2–6 are future work.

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

[Recap recognition](../../evals/think_with_me/recap-transfer-results.md) improved from 7/13 to 12/13. The separate [comparison study](../../evals/think_with_me/campaign-comparison-results.md) remains on hold. It gained implicit reuse, lost heading accuracy and split on ordinary page attribution. Campaign separation improved but a generic caveat obscured what was known. Retain both studies as historical diagnostics. Further tuning must address observed failures in Elderwyld or existing benchmarks. Signed-in verification remains open.

A saved recap can establish who participated and what happened, even when the GM never started an Adventure session. If it records that two characters searched a warehouse, answer directly and cite that passage. A mention in backstory, a heading or a plan to search does not establish participation.

At the starting revision b0ab0cba8df, [saved page discovery](../../apps/live_control_server/services/build_related_pages.py) checks for a document class but drops it from the [page pointer](../../src/application_state/agent_conversation/build_related_pages.py). [Candidate descriptions](../../apps/live_control_server/services/plan_jev_driver.py) warn against using every authored page for play. A change to writer tone alone cannot recover missing metadata.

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

Break a multi-session question into requested details and sequence them by verified campaign and session identity. Distinguish background from events. Track whether each detail is answered, contradicted or missing. An opened heading is still a gap. Seek a different authorized passage within budget when it could resolve the gap. Stop once evidence is sufficient. Inspect the existing multi-session questions and their cited passages. Score each part separately.

### 1C. Reconcile the records

Compare what was planned, prepared, played and left unused. In Slice 8, seven of ten reuse writers received all three relevant record types. Only one answer cited all three and it still listed played threats. The other three lacked a relevant read. Separate source choice, forwarding, citation coverage and answer quality. Do not infer attention from input presence.

Test whether the GM can distinguish a reserve from a threat cut before preparation without being handed the entire roster. Verify corrected history and cross-page follow-ups. Use the [frozen recall schedule](../../evals/think_with_me/campaign-recall.md) without additions.

### 1D. Communicate uncertainty and verify delivery

Say exactly what is missing. Separate recorded events, GM decisions and proposed connections. Avoid repetitive technical disclaimers when the answer already identifies the limitation. Preserve material uncertainty and report contradictory sources. Verify that citations work in the interface independently of blind prose grades.

Publish the recap contrast matrix, original and changed scores, first divergence, unresolved misses, display and effect checks, latency, calls, tokens and cost availability. Compare against 49/52 recall and 9/10 reuse. Verify authorized read-only delivery in Elderwyld for shipped behavior. Record any missed targets and retain holds until the applicable gates pass.

## Later objectives

| Phase | Work and example | Evidence of progress |
| --- | --- | --- |
| 2. Understand the conversation | Track accepted, rejected and tentative ideas, references and corrections. Preserve a GM constraint over ten turns and explain who decided what. | Continuous arc, attribution and decision memory. Inspect the first divergence and the actual history supplied. |
| 3. Become a creative partner | Offer distinct playable options, consequences, constructive disagreement and useful questions. Give players a way to act on a warning. | Blind creative axes, implicit creativity, monster design and paired intent contrasts. Preserve no-action discussion. |
| 4. Turn conversation into work | Resolve the intended card, preview a structured edit, prepare and link a combat when requested. Respect Save, Dismiss and recovery. | Measure intent, target, preview, persistence, reopen and effects independently. |
| 5. Investigate open questions | Follow leads across campaign sources and relationships. Test competing explanations, stop on sufficient support and label speculation. | Unseen research and graph tasks with traceable claims, contradictory evidence and bounded reads. |
| 6. Make intelligence efficient | Reduce repeated context, oversized candidate menus and needless calls. Compare model settings and streaming on equivalent answers. | Track first prose and completion median/p95, calls, tokens and available cost by route. Separate harness overhead from product latency. |

## How we iterate

Use [Think With Me](ROADMAP-think-with-me.md) for scoring and transfer, the [nine families](../../evals/families/README.md) for coverage and the [runtime contract](../Design/DESIGN-pi-execution-ownership.md#world-runtime-contract) for changes to authority. Preserve the [Conversation First working agreement](ROADMAP-conversation-first.md#working-agreement-with-think-with-me).

Start from retained evidence. Register the unresolved decision, baseline, variant and success criteria before inference. Prefer an isolated [experiment profile](../Guides/GUIDE-world-experiment.md) when the required facts already reach the model. Verify actual requests and outcomes, use independent blind review, test transfer, and publish gains and losses. Keep failures and unknowns. Do not tune to sealed cases. A clean delivery trace alone cannot qualify creative quality.

Maintain the harness alongside product work. Check the launcher’s own Node schedule before releasing workers, protect checkouts and receipts, and measure the under-60-second overhead goal separately. Preserve original attempts and require independent replay.
