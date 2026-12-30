# Think with me

**Consolidated into [Agent Intelligence · Creative partnership](ROADMAP-agent-intelligence.md#creative-partnership).** Use its [acceptance record](ROADMAP-agent-intelligence.md#think-with-me-acceptance) for delivered work, open criteria and next decisions. Keep existing benchmark names, rubrics and results.

## Original evaluation proposal · 2026-12-18

The following is the historical plan. Its experiment order and ownership reflect that date.

[Conversation first](ROADMAP-conversation-first.md) uses these assessments to qualify the shared conversation module. See the [working agreement](ROADMAP-conversation-first.md#working-agreement-with-think-with-me) before starting a runtime change or scheduling a shared qualification run.

**Decision.** Can a GM explore ideas, check campaign facts and develop a playable encounter in one Buddy conversation without repeatedly correcting the assistant or leaving the workspace? A good answer should help the GM decide something. Sometimes a short acknowledgment is the entire job.

[Benchmark](../../evals/think_with_me/README.md) · [Scoring](../../evals/think_with_me/assessment.md) · [Experiment record](../../evals/think_with_me/run.md)

## General campaign recall

[Campaign recall from any Buddy page](../../evals/think_with_me/campaign-recall.md) is a separate general benchmark. Conversation First owns shared access to authorized World records. Think with me evaluates source selection, corrections and useful follow-up from every page, including Home without a document.

## Evidence we already have

* The [first complete Buddy control and E1 comparison](../../evals/think_with_me/results-2026-12-19.md) recorded three unsolicited proposals. E1 was rejected. [E2 ran and was rejected](../../evals/think_with_me/results-2026-12-19.md#e2-final-comparison-and-revised-diagnosis).

* The successful Session 32 ChatGPT preparation is a private reference for how a GM works. It is neither a matched comparison nor evidence that Buddy completed the journey.
* The [Living house incident](../../evals/adventure-to-follow-up-benchmark.md#living-house-monster-design) records premature card authoring. The [Meat Mind control](../../evals/adventure-to-follow-up-benchmark.md#meat-mind-brainstorming-control) records costly repeated retrieval and a partially useful discussion. Prefer retained evidence for those questions.
* [Adventure conversation](ROADMAP-adventure-conversation.md#evidence) shows short brainstorm continuity and source lookup. [Right Action](../../evals/right-action-baseline.md#current-local-build-and-plan-baseline) supplies the registered local controls. Preserve those results and their original scopes. Neither measures sustained creative usefulness through a change of direction.
* Reuse the [ordinary capture workflow](../Guides/ordinary-benchmark-workflow.md), [mounted harness](ROADMAP-right-action-benchmark-harness.md) and [action checks](../../evals/buddy_benchmark/action_assessment.py). Keep [intent probes](../../evals/right-action-intent.md) diagnostic. Product routing, retrieval and delivery remain with their current roadmap owners.

## Serial milestones

| Stage | Deliverable | Exit decision |
| --- | --- | --- |
| 0. Qualify the fixture | Register the workflow and baseline, bind preflight, verify isolated seeding, history reload, effect inspection and review hashes. Demonstrate one deliberate bad proposal and one missing capture score correctly offline. | Stop if evidence cannot distinguish discussion, chat draft, proposal and write. |
| 1. Measure current Buddy | Run the five independent pairs, then the continuous arc. Freeze the first eligible ordinary product run as the candidate reference with explicit review. | Locate the first failure and select one experiment below. If the journey passes, skip tuning and test transfer. |
| 2. Repair one failure | Diagnose with retained traces, then compare one change against the pinned control. Preserve every failed variant. | Keep for broader evaluation only if it meets the paired rule. Otherwise revert the experiment and record why. |
| 3. Test transfer | Independent authors prepare sealed conversations in two unrelated settings before tuning. Each uses ten turns and five pairs with new wording, sources, hazards and corrections. Run both arms once per setting. | Require both journeys, all pairs and zero hard failures on the candidate. Report both settings individually. Retire exposed holdouts. |
| 4. Verify real use | Run a signed-in disposable Adventure through the normal UI. Let a GM select, discard and revise ideas freely. Link the result to the existing [card and combat workflow](../../evals/adventure-to-follow-up-benchmark.md#prepare-combat-from-the-current-card). | Record what the GM kept, corrections, external tools and handoff failures. Require a GM judgment of usefulness before claiming parity. No automatic promotion. |

## Experiments selected by failure

The first proposed comparison is E1 if B01 or B09 still triggers authoring. Skip any row whose failure is absent. Change the named mechanism alone. Retain unchanged model, tool menu, corpus, settings, host and input except where the declared change requires otherwise.

| ID | Observation and hypothesis | Single change | Target and regression check |
| --- | --- | --- | --- |
| E1 | A creative verb triggers a page proposal. The controller confuses the object being imagined with its destination. | Clarify the opening decision criterion for explicit destination authority. | B01 and B09 stay in discussion. B02 still drafts and B10 still proposes. Check A03. |
| E2 | Routing is correct but replies provide atmosphere without a player choice. | Give the writer one instruction to connect a creature behavior to a consequential player response when developing an encounter. | Improve A03 and A08 usefulness. B02 and B08 must stay concise. |
| E3 | The writer expands brief requests or stays shallow when detail is requested. | Change only writer guidance on honoring requested depth. | Compare B05/B06, B07/B08 and A07/A09. Count unrequested follow-ups. |
| E4 | The rescue motive or a rejected idea is lost after reload. | Compare ordinary history with a compact record of accepted, rejected and unresolved choices derived solely from prior visible messages, with turn references. | A06–A10 preserve corrections. Count unsupported commitments, restatements, extra calls and tokens. Never inject evaluator facts. |
| E5 | Buddy repeats retrieval after a grounded answer or treats invention as history. | Reuse an already authorized passage on an unchanged revision for the same subject. | A04 still cites, A05 avoids duplicate reads, B03/B04 discriminate. In a separate stale-revision control change the ledger and require fresh evidence. |
| E6 | Ideas repeat one tactic with different scenery. | Change only the brainstorming instruction to vary what players can choose to do. | Blindly count distinct actionable choices on A01 and A05. Preserve A02 constraints and B05 brevity. |

## First comparison to prepare

Start with B01 and B02 from separate copies of the same saved card. Before changing anything, inspect the opening destination, the final requested work and the visible result. If B01 routes to a card, test E1 against the same inputs. If it routes to discussion but produces a card suggestion, inspect dispatch and writer delivery instead. If it stays in chat but only narrates the entrance, test E2. If both pass, continue the baseline. Include B09 and B10 before accepting any routing change. Never use the original incident as a scored control for the adapted prompt.

## Iteration rules

Before any run, follow [shared research admission](https://github.com/Drakosfire/DungeonOverMind/blob/main/Research/preflight/README.md). Locate the strongest applicable registered result and evidence digest, inspect prior failures and register missing coverage. Validate the plan against actual runner inputs, capabilities and worker measurements. Wire the shared gate first. This design supplies no execution receipt.

Start with offline diagnosis of the first failed boundary. Separate wrong routing, wrong evidence, lost context, weak writing and failed delivery. Use identical captured prefixes for paired diagnosis. For the full journey restore independent clones and allow history to diverge. Alternate arm order by pair and reverse it on the next setting. Never select the best retry.

**Proposed decision rule.** Predeclare one failed target and one expected improvement. Advance if that target changes from fail to pass or, for E5 efficiency, the duplicate read count falls with unchanged correct answers. Require no previously passing turn lost, no new hard failure and no reviewer preference for the control on the targeted creative turn. Then replay the whole development set. Investigate a greater than 20% increase in matched total tokens or median send-to-visible time before advancing. Record absolute values and unknown costs. These small samples guide iteration, not statistical superiority claims.

Stop after two unsuccessful variants on one failure. Revisit the causal diagnosis or rubric before spending more. Version any changed test and retain the prior denominator. A regression, unresolved judgment or missing evidence blocks promotion. Keep the candidate separate from the reference until a reviewed decision records the evidence, tradeoffs and rollback point.
