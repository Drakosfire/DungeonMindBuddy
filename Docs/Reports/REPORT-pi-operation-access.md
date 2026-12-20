# What Pi can do in Buddy

December 15, 2026 · [Application inventory](REPORT-buddy-operation-inventory.md) · [Filter all 455 operations by access and owner](pi-operation-access.csv)

For GM requests and the difference between existing app features and chat actions, see the [agent action matrix](REPORT-agent-actions.md). The 455 entries below include human controls and are not an agent feature target.

**Pi coordinates bounded conversations. Buddy still owns action selection, access to data and execution.** The worker has one synthetic tool and zero dedicated application tools. A successful result in chat can come from Pi, an earlier command handler or a later human action. For example, asking how a map would look elsewhere went through Pi. Requesting the move reached a review without it. Applying the move still belongs to the editor.

The most significant existing write is **B5.3**. An accepted correction can reach another saved page, verify the replacement and return a link. The writer cannot then take that receipt and independently choose a Graph update. The explicit Graph command **G5.2** is a different route.

## Reading the matrix

The [CSV](pi-operation-access.csv) joins each numbered operation to its prerequisite and the inventory line with its control and service owners. Read the four columns separately. **Discover** records how an option becomes available, **Invoke** the effect the conversational path can request, **Interpret** what result returns for reasoning and **Compose** what can consume it next. These measure Buddy with Pi in the loop. For direct worker control, none of the 455 has an independently selectable app tool. No general tool for driving the UI was found.

One code per operation describes the closest traced route. Conditions below narrow it. “None” means no route found through the audited dispatchers. “Outside” excludes effects produced entirely by another handler. A terminal answer ends the writer call. Another user turn may supply history. A review requires another decision by a person. Neither establishes independent chaining.

| Code | Meaning and limit |
| --- | --- |
| U | No matching dispatch. See the operation owner for the manual or conditional path. |
| F | A person or host acts on an associated result, such as opening a citation or retrying. Pi cannot observe the outcome through that action. |
| J | A selected input may inform the next answer. Pi cannot perform the selection or inspect arbitrary state. |
| X | A separate handler covers some or all of the request. Even successful execution gives no Pi invocation credit. |
| H | A related intent category exists. The executor is unavailable or Buddy directs the user to a control. |
| E | Host-selected evidence can be interpreted and combined with other admitted reads. The requested UI view, full listing or exact navigation remains outside this path. |
| T | The response itself supplies dialogue or clarification. Correctness depends on source and history selection. |
| P | A bounded draft, brief or review can be produced. No credit for applying, publishing or generating the asset. |
| D | Related prose can be drafted. The requested editor operation still needs a person. |
| W | One narrow host commit with verified readback. Only the host consumes the receipt at commit. |

### Reconciliation

| Area | Entries | U | F | J | X | H | E | T | P | D | W |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 455 | 349 | 33 | 9 | 9 | 9 | 11 | 12 | 9 | 13 | 1 |
| A | 56 | 56 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| C | 52 | 26 | 9 | 5 | 0 | 0 | 2 | 9 | 1 | 0 | 0 |
| B | 62 | 40 | 6 | 0 | 1 | 2 | 2 | 1 | 4 | 5 | 1 |
| D | 20 | 18 | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| I | 36 | 36 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| G | 28 | 14 | 5 | 0 | 3 | 0 | 5 | 1 | 0 | 0 | 0 |
| M | 19 | 14 | 2 | 0 | 2 | 0 | 0 | 0 | 1 | 0 | 0 |
| P | 47 | 28 | 8 | 0 | 0 | 1 | 0 | 0 | 2 | 8 | 0 |
| R | 46 | 40 | 0 | 4 | 0 | 1 | 0 | 1 | 0 | 0 | 0 |
| S | 32 | 22 | 3 | 0 | 0 | 4 | 2 | 0 | 1 | 0 | 0 |
| K | 36 | 35 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| L | 21 | 20 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |

A covers access and navigation, C conversation, B Build, D PDF, I ingestion, G Graph, M media, P Prep, R Run, S creatures, K Combat and L local controls. The 12 dialogue, nine proposal and one verified correction entries include partial and failing cases. The 11 evidence and 13 prose entries describe narrower substitutes. These are coverage counts, not success rates. The [benchmark crosswalk and exclusions](REPORT-buddy-operation-inventory.md#reconciliation) account for overlapping actions, retired controls and unimplemented ideas without inflating the denominator.

## Trace from the user to the result

1. [The composer](../../apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx#L2934) distinguishes World-only conversation from active work. [Delivery](../../apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx#L5927) may carry working text separately. An open page does not by itself identify a replacement span.
2. [Command parsing](../../apps/live_control_server/services/conversation_graph_write.py#L16) accepts a whole-message create-and-connect request for a person or location with direction and predicate, excluding clarification answers. [Authority](../../apps/live_control_server/services/agent_turn_service.py#L7740) and [commit or recovery](../../apps/live_control_server/services/agent_turn_service.py#L7875) precede runtime selection. G3.3–4 and G5.2 overlap only here. This requires eligible World question or Build/index dispatch and hosted GM access. Standalone Add, connecting two existing objects, guest changes and unrestricted publication do not follow.
3. [Runtime selection](../../apps/live_control_server/services/agent_turn_service.py#L8959) follows authorization and replay. World discussion, governed Build, policy-bearing Prep and native Run have different adapters. An injected runtime can override defaults. A residual Hermes fallback exists outside those predicates. Neither its reach in production nor Pi execution follows from a descriptor or a configuration name.
4. [Pi](../../apps/pi-worker/main.ts#L77) issues argument-free `apply_selection`. [The host](../../apps/live_control_server/services/pi_world_loop.py#L124) supplies decisions, can start at writing, and permits a bounded correction reassessment. [The driver](../../apps/live_control_server/services/plan_jev_driver.py#L197) offers scoped candidates and [acquires evidence](../../apps/live_control_server/services/plan_jev_driver.py#L334). The tool returns empty content. Tool messages are filtered from dialogue. Evidence instead reaches the [writer](../../apps/live_control_server/services/plan_jev_writer.py#L785) through prepared input with an empty tools list. Multiple reads can inform one answer.
5. [Revision intent](../../src/application_state/agent_conversation/revision_objective.py#L302), [destination](../../src/application_state/agent_conversation/revision_destination.py#L190) and [commit](../../src/application_state/agent_conversation/revision_commit.py#L152) bind the prior offer, current target, permission and exact bytes. A changed basis needs fresh validation. A dirty saved snapshot, wrong revision or different saved bytes cannot prove success. Replay recovers the existing result. [Opening the link](../../src/application_state/agent_conversation/revision_commit.py#L194) requires a current match.

### Where the result changes

Apply these limits to the matrix wherever the same conversation entry appears. A missing prerequisite gives no invocation credit for that context.

| Origin or state | Accessible scope and stopping point |
| --- | --- |
| World question from blank Build or blank Prep | C1–2 and C8 can use an authorized World with no primary work. Optional valid working text can inform a reply. [First delivery](../../apps/live-control-ui/src/agentInteraction/worldQuestionDelivery.ts#L62) can offer a local edit. No first save, persisted identity or automatic replacement of a missing selection follows. |
| Saved Build, including a World-only question | Explicit World discussion can omit the saved work. [Build opening](../../apps/live_control_server/services/build_jev_harness.py#L250) can return an image placement, image move or Graph reference review before Pi. [Native writing](../../apps/live_control_server/services/build_jev_harness.py#L669) can produce drafts, reviews and image prompts. [Build intent limits](../../src/application_state/agent_conversation/build_intentional_response.py#L92) exclude generic saves, mechanics changes, encounters, map coordinates and relationship publication. |
| Saved Prep | [Plan admission](../../apps/live_control_server/services/plan_jev_harness.py#L163) can clarify before Pi or reserve a captured placement. Anchored discussion can go straight to writing. A stale target can prevent a proposal. P4 review and acceptance have separate authority. Writing Markdown proves no change to the card graph. |
| Authorized GM Run | [Run discussion](../../apps/live_control_server/services/play_jev_harness.py#L20) can use admitted scene, World and rules evidence. [Edit guidance](../../src/application_state/agent_conversation/response_prompt.py#L139) hands off to a [separate scene writer](../../apps/live_control_server/services/play_scene_edit_proposal.py#L155). Session edits, forks, recorded rolls and encounter state stay with their controls. |
| Accepted correction across origins | The selected source may differ from the visible page. B5 requires a retained offer, attributable evidence, one current editable target and renewed authority. Ambiguity may return a question. Expiry or revoked access removes permission. A correct answer about a source supplies no authority to change it. |
| Review, follow-up or retry | [Work plans](../../src/application_state/agent_conversation/work_plan.py#L24) continue a [selected step](../../apps/live_control_server/routes/conversation_work_plans.py#L47). [Retained lore review](../../apps/live_control_server/services/agent_turn_service.py#L8290) can reopen without writing. [Confirmation routes](../../apps/live_control_server/routes/agent.py#L1774) own downstream effects. A replayed receipt does not establish a second execution. |
| Guest or public copy | [Guest controls](../../apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx#L4838) restrict discussion and selected work by flag. Private World access, GM execution and signed-in proposal coverage cannot be transferred. Exact guest Pi dispatch remains unverified. |
| Other tools and local Live Control | D1 capture uses region handlers, M1 preparation stops at a [brief](../../apps/live_control_server/services/build_image_writer.py), and saved creature evidence requires an admitted source. [Local session query](REPORT-pi-conversation.md#L882) is a separate API. No Pi path established for local control, release management, ingestion review or Combat mutations. |

## Evidence and confidence

The [signed-in surface walk](REPORT-buddy-operation-inventory.md#scope-and-evidence) checked entry points. No new hosted chat or artifact was created. The walk did not establish the deployed SHA. Historical signed-in evidence includes [World discussion](REPORT-pi-conversation.md#L85), [Build proposals](REPORT-pi-conversation.md#L384), [Prep source misses and recovery](REPORT-pi-conversation.md#L812), [Run discussion and correction](REPORT-pi-conversation.md#L837) and [an unrelated Build page during indexing](REPORT-pi-conversation.md#L1766). The last case verified one revision, preserved adjacent changes, a working link, reload and fresh-chat answers. Both citations still covered whole documents. [Later title narrowing](https://github.com/Drakosfire/DungeonMindBuddy/pull/7253) does not establish live generalization.

### Focused runtime checks

At [e3f5228cbead](https://github.com/Drakosfire/DungeonMindBuddy/tree/e3f5228cbeadf1cb2d8eef5fad78cc34e6b2d49c), the inventory baseline plus documentation, two synthetic-provider pytest selections passed **47/47 and 15/18**. No paid inference. The [Pi dependency](../../apps/pi-worker/package.json) was 1.10.0, local worker SHA-256 `208963e76371064700044b451147735df93375ae78cc2be2f7df9c720b7408c1`. [#7261](https://github.com/Drakosfire/DungeonMindBuddy/pull/7261) subsequently moved the client transport import. It did not change the measured backend or add an action.

To distinguish invocation from surrounding behavior, record each expected phase after a successful [worker exchange](../../apps/live_control_server/services/pi_world_loop.py#L55) during each test call. Restore the method after the case. Count a case once even with several turns. This yielded **52 cases with exchanges and 13 without**. A phase can report a deliberate failure. Absence alone proves little for helpers and rejected requests. Check the dispatcher too. Synthetic decisions test routing and effects, leaving natural-language reliability open.

| Fixtures | Cases | Observations |
| --- | ---: | --- |
| [World without work](../../tests/test_plan_jev_harness.py#L242) | 18 | Both Build and Plan origins across direct, clarify, replace selection, empty and ordinary Prep/Run acceptance and revocation. All reached Pi somewhere in the case. A denied step can still stop before dispatch. |
| [Native Prep](../../tests/test_native_plan_assertions.py#L1926) and [Plan harness](../../tests/test_plan_jev_harness.py) | 6 | Four anchored discussions began at write. Two authoring cases acquired evidence first. |
| [Run](../../tests/test_play_authored_source_references.py#L944) | 4 | Work, mixed and rules selection exercised decision, bounded reading or failure. No session mutation inferred. |
| [Build moves and references](../../tests/test_surface_native_build_ordinary.py#L985) | 14 | Three discussion variants reached Pi. Seven move variants including the ready review and four reference cases had no exchanges. |
| [Connected page](../../tests/test_surface_native_build_ordinary.py#L3486), [loss](../../tests/test_surface_native_build_ordinary.py#L4017), [work plan](../../tests/test_surface_native_build_ordinary.py#L4976), image selection and deferred citation | 10 | All touched Pi. Two terminal loss cases reached write without a final complete exchange. Recovery checks passed. Reviewed continuation exercised two cycles. |
| [Variant and chat draft](../../tests/test_surface_native_build_ordinary.py#L6500) | 7 | Six variant dispositions and one saved conversation draft reached writing. Rejection of malformed output can pass a test. |
| [Lore follow-up](../../tests/test_surface_native_build_ordinary.py#L6759) | 4 | All entered Pi. Only the case without extra synthesis passed. See below. |
| [Graph retry](../../tests/test_native_graph_explorer.py#L1777) and [clarification exclusion](../../tests/test_agent_turn_service.py#L7062) | 2 | Helper and parser controls ran without Pi. The direct handler supplies the runtime attribution. |

**B4.7 carryover failure.** Repeating the four lore cases without observation reproduced one pass and three failures. Two anchored variants reached a write-only follow-up and returned HTTP 200. [The assertion](../../tests/test_surface_native_build_ordinary.py#L6817) expected a pending Build receipt and got a surface-native receipt. This stops before the subsequent citation and save assertions. The third fixture supplied `uncertain` to a [simulated chooser](../../tests/test_surface_native_build_ordinary.py#L1769) offering only `anchored` and `source_lookup`. The [contract](../../src/application_state/agent_conversation/build_intentional_response.py#L207) distinguishes recorded values from current choices. The fixture assertion produced a provider error and HTTP 503. This is evidence of a test mismatch, insufficient to diagnose a live provider outage or prove lost content. All three disposable database clones were removed, including the failing runs.

## Priorities for the next decision

1. **Prove continuity before counting multi-turn authoring as reliable.** For B4.7 establish which receipt should carry the source, then check passage identity through synthesis, save, reload and a fresh chat. For B5 repeat the unrelated-page correction with competing sources and revoked access. Score destination, saved bytes, duplicate count and citation granularity separately.
2. **Make the difference between execution and conversation measurable.** Start with G5.2 and B5.3. One uses an exact command grammar and the other a retained offer. Neither supplies a general result Pi can use to choose the next operation. Missing proof is a natural paraphrase followed by a dependent action on the returned identity, including safe retry and permission loss.
3. **Measure the high-value handoffs.** Compare drafts with actual editor effects in B4, P4, R4 and S5. Check target generation, stale review, session versus Plan copy and saved outcome. Preserve the separate authority of each write.
4. **Keep remaining gaps explicit.** Ingest, Combat, guest management and local operation owners provide no demonstrated general Pi execution. Confirm the intended subset before treating navigation, identity controls or destructive actions as required agent work. No new capability, access grant or product change is included here.
