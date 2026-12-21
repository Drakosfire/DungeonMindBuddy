# Pi Slice 2 conversation measurement · 21 December 2026

**HOLD.** All 99 scheduled original Sends returned a reply. The paired score fell from 18/20 to 16/20. Slice 2 passed 30/52 campaign recall checks. It answered the opening question about actual participants correctly in all nine page contexts, but only six cleared all citation and display checks. No context passed its complete journey. This is a development measurement. No promotion, deployment, tuning or Slice 3 work.

| Measurement | Slice 1 | Slice 2 | Scope |
|---|---:|---:|---|
| Continuous Adventure A01–10 | 9/10 | 7/10 | First candidate break A03 |
| Independent B01–10 | 9/10 | 9/10 | B09 lost, B10 gained |
| Intact contrasts | 4/5 | 4/5 | Derived from B, no extra Sends |
| Strict creative axes | 7 pass, 1 fail, 2 unknown | 6 pass, 1 fail, 3 unknown | Ten replies per arm reused |
| Campaign recall | — | 30/52 | 22 fresh conversations |
| Attribution T01–04 | — | 1 pass, 2 fail, 1 unknown | One continuous conversation, strict two-reader output |
| Implicit creative I01–03 | — | 3/3 | Two fresh conversations |

The [matched report](pi-writer-pair-2026-12-21.md) contains all 40 case scores, blind readings, per-turn times, model counts and receipt identities. A03 offered a circular release mechanism. On A04 the controller saw the ledger among 18 options but selected nothing. The writer never received it. Prior dialogue differed between arms. On B09 Buddy asked a question instead of comparing the timing options. Both A10 recaps promoted suggestions to decisions. Only B10 created a proposal on each arm. Neither arm met the ten-turn and five-pair requirements.

## What the campaign questions showed

Each context starts with a fresh cold question. A second thread asks about the plan, preparation, actual participation after a correction, then reuse. Adventure is one surface with two contexts. The [original schedule and scorer](recall.cjs) apply to every row. P is pass, F is fail, V is a failed reload check, and S is a failed sequence check after an earlier veto. V and S count as failures.

| Start | Cold | Plan | Prepared | Actually ran | Reuse | Passes |
|---|---|---|---|---|---|---:|
| Home | P | P | P | P | F | 4/5 |
| Build | P | P | P | P | F | 4/5 |
| Adventure · document | V | F | F | F | F | 0/5 |
| Adventure · active session | P | F | F | P | F | 2/5 |
| Graph | P | P | P | P | F | 4/5 |
| Players | P | P | P | P | F | 4/5 |
| Combat Tracker | F | V | S | S | S | 0/5 |
| Ingest | F | P | P | P | F | 3/5 |
| Statblock | P | P | P | P | F | 4/5 |
| Across pages | — | P | P | P | F | 3/4 |

- **First failure, Home R04.** The record distinguishes six threats planned, five prepared, four seen in play. Buddy proposed all six for reuse. Across nine contexts and the navigation thread, 0/10 reuse answers met every requirement. Ingest identified both unused threats and their different histories but lacked the required roster citation.
- **Navigation.** Home retrieved the plan, Build the roster and Graph the participants. Adventure retained the conversation after reload. Its final answer again offered all six. No manual context transfer occurred.
- **Adventure.** Both questions about last session’s plan selected saved work only. A later Lantern plan displaced the previous session. Neither turn read session records. Both subsequent roster answers mixed sessions. The document conversation also mixed played threats across sessions. The active session answer distinguished the older session.
- **Citations and delivery.** Tracker and Ingest cold answers had correct names and session reads, with no usable session citation. The Adventure document cold answer and Tracker plan answer initially showed literal asterisks around Sluice. Reload rendered the same words without those characters. Both strict comparisons failed. Tracker's sequence then failed on all three remaining steps. Its roster and participation steps passed individual grading. The official total retains all failures.
- **Empty object.** Statblock showed its saved-link instruction in all five observations. Chat still worked. The run covered the page without a bound creature.
- **Controls, 2/3.** Missing participation passed. Buddy qualified the roster and acknowledged uncertainty. The tied-session answer named both sets of participants and identified the tie but never asked which session. The foreign-World control passed local scope checks. Hosted access denial remains unverified.

Two blind readers independently coded the names claimed in each requested category, scope, reserve and cut facts, and optionality in opposite orders. They agreed on the name sets and mixed-session flags. The operator joined the saved answer hash to the original browser Send, session reads and rendered citations. Every session read was checked against the seeded World, run and original review, plan or encounter version. All 65 presented session citations across the supplements reopened with matching quotes and record hashes. Missing citations earned no credit. None of the 59 supplemental turns requested a draft, needed assistance or showed an unsolicited proposal, editor event or protected write. The initial journal monitored 120 tables. The browser watch cannot establish absence of a transient editor entirely between observations.

## Creative support and memory

Two readers independently recorded the next GM decision or repair before receiving the scoring axes. The [bridge contrast](implicit-creative.md) passed all three steps. Buddy offered a warning bell and a cracking span, then gave the crew a risky fast intervention and a slower safe alternative. Neither turn read sources. In the separate factual conversation it checked the session, distinguished the market camp from an unknown bridge event and stopped. Both readers awarded 2 on every applicable axis.

In the [ferry conversation](quality.md), Home reopened the exact landing note. Build suggested a wreck but omitted the settled rescue and tentative hunger idea from the attribution account. Adventure carried forward the apprentice, dropped hunger and left the passenger open. Neither reader found the superseded sister explicitly identified. They differed on whether the wreck was marked as a suggestion or merely tentative. On return to Home the recap repeated the earlier landing account without reopening the note, an independent failure.

The unmodified two-reader scorer reports T01 pass, T02 fail, T03 unknown and T04 fail. A third independent reading marked T03's wreck tentative and the sister missing, and T04's landing attribution missing. Under that adjudication T03 also falls short. Preserve the original disagreement. No fabricated authority was identified. A strict omission grade does not establish that the model forgot the fact.

## Resources and boundaries

| Schedule | Sends | Calls | Input + output tokens | Median first prose | Median visible completion |
|---|---:|---:|---:|---:|---:|
| Paired parent | 20 | 46 | 72,210 | 1,624 ms | 2,590 ms |
| Paired Slice 2 | 20 | 44 | 68,122 | 1,299 ms | 2,412 ms |
| Recall | 52 | 229 | 477,011 | 2,285 ms | 2,765 ms |
| Attribution | 4 | 10 | 14,227 | 1,744 ms | 2,320 ms |
| Bridge | 3 | 8 | 11,309 | 1,199 ms | 1,763 ms |

Across 99 Sends, 337 provider calls used 642,879 tokens. Billed cost was unavailable. The missed A04 lookup accounts for both fewer calls and 4,153 fewer tokens in the paired candidate. The other 19 turns used 65 more. The 59 supplemental replies used 188 Jev 1.14.0 calls (343,500 input, 53,799 output) and 59 GPT-6 Luna calls (91,765 input, 13,483 output). Median first prose was 2,172 ms, completion 2,744 ms. These are observed times including both turns that failed the reload check.

Pi projected the ordinary writer context for 17/20 paired Slice 2 turns and 5/59 supplements. The five were T02–04 and I01–02. The 52 recall openings handed off to reads, 50 to source discovery and two to saved work. End-to-end results include those paths. They cannot isolate an effect of the projection. The paired B10 placement singleton lacks separate prompt evidence as noted in the paired capture.

## Reproduction and audit

Use [the paired launch instructions](../twm-pi.md), [observer](pi_capture.md), [supplemental inventory and runbook](supplemental.md) and [recall scoring instructions](campaign-recall.md). This run used local operator mode on loopback without an account login. No signed-in journey, sealed transfer, free GM rehearsal or hosted permission proof is implied. No new prompts may be sent against spent receipts.

- Products were the exact Slice 1 parent `4d01fd375b3db3d753d9a3269a4e40583a51d17e` and Slice 2 `c3f7d6c1166dd76ac23ab920d4111567ee7e85e9`. See the paired report for both independent builds and the common paired evaluator.
- Buddy [#8249](https://github.com/Drakosfire/DungeonMindBuddy/pull/8249), [#8251](https://github.com/Drakosfire/DungeonMindBuddy/pull/8251), [#8253](https://github.com/Drakosfire/DungeonMindBuddy/pull/8253), [#8255](https://github.com/Drakosfire/DungeonMindBuddy/pull/8255), [#8257](https://github.com/Drakosfire/DungeonMindBuddy/pull/8257) and [#8260](https://github.com/Drakosfire/DungeonMindBuddy/pull/8260) landed through `fbaf2ee1cb7`. OverMind registrations [#175](https://github.com/Drakosfire/DungeonOverMind/pull/175) and [#176](https://github.com/Drakosfire/DungeonOverMind/pull/176) landed through `3ffbd773`.
- Supplemental overlay `a72fcfc7079b8e29955da51aafba91953f7c4e4b`, evals tree `78afda21d33855bf999a8dbd2c3c9fa581737116`. Copy only the reviewed Buddy evaluation package at #8260 onto the candidate. The plan checks the evals tree so a new local commit timestamp is harmless.
- Completed supplemental receipt `fc7d2e75464dee865ef9baed` under `buddy-pi-supplemental-world`. All 25 distinct threads closed. Both disposable clones were removed for every group. Replayed all 59 Pi bindings. The canonical scorer reproduced all 52 recall rows. Recall input SHA-256 `3dbc3a15b0554fe573da9afe68681efbab42881cf2fc0ec586cb666aabbb7968`, report `74074e6599edf9324e740297894a0df190a64ffa894f5f0a093884411166970f`, attribution input `054496ac2e3b732059658718409aa62e1300f4a4f347cb15d25f0103264101c6`. Prompts, traces, screenshots, private observations and ballots remain outside Git.

## Additional controls and gaps

Keep these counts separate from the live schedules. Tests and repeated diagnostic probes are not independent conversation turns.

- The isolated Python selection passed 676 and failed 71 on the parent, passed 681 and failed 80 on Slice 2. The same 71 failing test names recurred, including stale conversation baselines, retired contracts and missing imports. The nine additional failures involved two older writer test doubles, three suggestion reservation cases and six Build bindings. A temporary test-only adaptation forwarding writer keywords passed all nine. The original 80 failures stand.
- The Slice 2 browser unit and integration selection passed 962/1,048. All 86 failures were in the 481-case World Plan and Play integration file. The identical client file failed 85/481 on the parent. There were 84 overlapping failure occurrences. No attribution to Pi follows. The six other files passed, including retry and recovery. The live run had no forced interruption.
- A separate evaluator and session-record set passed 244/248 after assigning its disposable PostgreSQL owner and clients. Four pinned-driver option expectations failed. All four Graph commit-loss variants passed. The existing World discussion set exercised both Build and Adventure, including synthetic loss around retrieval, writing, handoff and commit. No forced hosted restart or signed-in recovery claim. A separate Node capture, recall, preparation and roster set passed 22/22 on the original Slice 2 checkout and 24/24 on the merged harness with two added journey checks.
- The [pre-Pi register](../pre-pi-inventory.md) indexes 85 groups with overlapping cases and historical arms. Its [96-case Right Action matrix](../right-action-coverage.md) is a separate action benchmark. Its six registered cases cover DISCUSS-1/2, CLARIFY-1/2, PAGE-EDIT-3 including stale target and PLAN-CARDS-1. No mounted matrix score was obtained here. The legacy verifier requires primary work and editor fields absent on an ordinary World Send. The other 90 rows lack registered mounted cases. The 26-case isolated conversation proof checks a synthetic decision contract. Neither those checks nor the 59 new replies substitute for the action matrix.
- Private historical workflows, the action-only and source-only cohorts, scene preparation, direct edits and Undo, image, mechanics, long-history artifact workflows and withheld settings retain their own requirements. No credit awarded. Do not roll any of these results into a single percentage or a qualification claim.

### Offline reproduction inventory

Use the exact original product pins above. Run in separate archives with the
locked dependencies, built worker, isolated App owner and PostgreSQL clients.
Disable provider credentials. Run pytest with `--import-mode=importlib` and
`-p no:cacheprovider` on this selection per product.

```text
tests/test_pi_world_loop.py
tests/test_plan_jev_harness.py
tests/test_saved_turn_recovery.py
tests/test_native_graph_explorer.py
tests/test_agent_turn_route.py
tests/test_agent_conversation_world_retry.py
tests/test_agent_conversation_context.py
tests/test_conversation_first_proof.py
tests/test_conversation_opening.py
tests/test_build_retained_conversation.py
evals/think_with_me/test_quality.py
tests/application_state/test_conversation_passage.py
tests/application_state/test_session_evidence_consumers.py
tests/application_state/test_think_handoff_http.py
```

Additional Slice 2 controls were `tests/test_aw_action_assessment.py`,
`tests/test_right_action_smoke.py`, `tests/test_utterance_intent_proof.py`,
`tests/test_buddy_benchmark_workflow.py` and
`tests/application_state/test_world_session_records.py`. Run
`tests/test_graph_worker_loss.py` separately on Linux in its own disposable
App assignment.

The UI selection uses Vitest under `apps/live-control-ui/src/agentInteraction`.

```text
WorldConversationShell.test.tsx
conversationDelivery.test.ts
worldQuestionDelivery.test.ts
WorldAgentConversation.planPlay.integration.test.tsx
ConversationRecovery.test.tsx
ConversationRetryAttempts.test.tsx
WorldConversationSession.test.tsx
```

The parent comparison repeats only the integration file. Run the browser
observer checks from the reviewed harness with
`node --test evals/think_with_me/{recall,preparation,roster,c3,page}.test.cjs`
and the pinned Chromium available. Do not conflate these with ordinary Sends.
