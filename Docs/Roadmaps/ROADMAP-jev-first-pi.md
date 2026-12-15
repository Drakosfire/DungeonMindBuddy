# Jev-first Pi delivery

**In progress · December 15, 2026 · 0/32 newly qualified · J01 in verification**
[Architecture](../Design/DESIGN-jev-first-pi.md) · [GM requests](../Reports/REPORT-agent-actions.md) · [Starting matrix](https://github.com/Drakosfire/DungeonMindBuddy/blob/c95476c2160/Docs/Reports/agent-actions.csv) · [Current runtime audit](../Reports/REPORT-pi-operation-access.md)

Give Buddy the 32 existing application outcomes where App was Yes and Chat was No. Preserve the 18 available and 14 partial workflows. Keep the other eight gaps separately tracked. Reuse the shipped retrieval and recovery systems. This roadmap leaves the retired conversation roadmap closed.

**Story acceptance.** [The Old Mill](../../evals/old-mill.md) carries one campaign from prior history into the next session. [Each slice has a story gate](#old-mill-story-gates) in addition to its existing benchmarks.

**First witness.** From unrelated Adventure Prep, ask Buddy to connect two existing World objects. Verify the directed edge in Graph after reload and ask about it in a fresh conversation. Neither endpoint should be created. A hypothetical question about the same connection must leave the Graph unchanged.

## Delivery rules

Deliver serially in table order from fetched main. Each row is a review boundary. Dependencies name the technical prerequisites. Split independent commands into smaller PRs with the same gates when necessary. Land the smallest useful operation with its adapter, tests, documentation and deletion. Avoid a framework-only opening PR. The architecture is a target, not evidence of shipped behavior.

Every row starts **planned**. On merge update the row with PR, deleted path, evidence and remaining gaps. Mark **qualified** only after release and signed-in readback. Update the [live matrix and CSV](../Reports/agent-actions.csv), [action catalog](../../evals/plan-authoring-benchmark.md#action-catalog) and [owning benchmark](../../evals/README.md) as evidence changes. Count an ID once, only after all its named outcomes pass. Preserve this baseline even as the live matrix changes.

**Cutover rule.** J01 establishes the shared catalog, Pi result path and single-step recovery with one command. J02 routes existing Graph writes through it. J03 adds dependencies across commands. From then on, each slice migrates the related opening choice, result handling and recovery together. Remove the final old caller as soon as it loses its last operation. A failed new call must never fall back to an old writer. J31 and J32 verify what remains.

### Required in every slice

1. **Before.** Pin base, fixtures, model and surface. Compare to the last qualified version under the same conditions. Capture the current ordinary path and the expected failure or handoff. Use the [Right Action harness](ROADMAP-right-action-benchmark-harness.md) and [migration register](../../evals/pre-pi-inventory.md). Map every ID to its CSV family and add missing cases before claiming coverage. Use the assigned Old Mill checkpoints below alongside the owning cases. Include one direct request, a close contrast and a multi-turn or interrupted workflow. Re-run the matched mounted core on every framework change and rotate an unrelated family.
2. **Build and demolish.** Use the same domain owner for UI and chat. Remove the superseded caller, duplicate policy, refusal or speculative work in the same slice. Verify its absence by caller search and an execution trace. If no duplicate exists, document that finding and prove both entry points use the same operation. Keep legitimate manual controls, independent scoring fixtures, saved user data and recoverable pending operations.
3. **After.** Repeat matched cases. Score Jev choice, Pi invocation, actual effect, target, protected neighboring state, receipt, reply and reload independently. Check wrong World, missing authority, ambiguity, stale state and retry at the owning boundary. Require zero unexpected writes, duplicate effects or false success. Include a no-op control and an interrupted acknowledgement for each new effect. Missing evidence, a mocked choice or an operator completing a claimed chat step cannot pass.
4. **Performance.** Compare model calls, tokens, available cost, unnecessary reads, host work, first useful response and completion p50/p95 on matched samples. Separate provider time from preparation. Record sample size and unavailable costs. Protect the ordinary question path from new mandatory calls or editor work. Explain and resolve regressions before advancing. Use [focused verification](../Guides/GUIDE-development-verification.md) and isolated data.
5. **Release.** Follow the [deployment runbook](../Runbooks/RUNBOOK-buddy-production-deployment.md). Verify through ordinary signed-in Send, then inspect the rendered owner and fresh chat where applicable. Record serving revision and evidence, remove owned test data and verify cleanup. Mark outstanding qualifications explicitly.

## 1. Prove the loop on real Graph work

**J01 evidence.** [#7278](https://github.com/Drakosfire/DungeonMindBuddy/pull/7278) merged at `230ee3d870d`. Connect now returns the verified visible assertion on commit and replay. [#7282](https://github.com/Drakosfire/DungeonMindBuddy/pull/7282) merged at `c5f40ff69c1`. The [OM03 controls](../../tests/test_pi_graph_connect.py) exercise a named Pi tool and the same prepare and confirm operations used by Graph. Saved Prep can settle a direct Graph receipt without a retrieval answer. Build stops re-parsing the message to identify the response. The existing atomic creation shortcut still owns its original operation keys until J02.

The seven-variant mounted baseline used the `e95129c11ca` UI and `7e93d751a2b` server. PAGE-EDIT-3 passed. DISCUSS-1/2, CLARIFY-1/2 and PLAN-CARDS-1 remain unproven. Jev 1.14.0 made 13 calls (16,036 input and 2,034 output tokens, 518 ms median). GPT-6 Luna made seven (11,596 and 1,775, 2,768 ms median). Cost unavailable. Two separate real Jev decisions reached Pi for the direct and reversed requests (399/42 tokens at 690 ms and 398/42 at 284 ms). Those probes stopped before mutation. The [worker loss test](../../tests/test_graph_worker_loss.py) uses a synthetic decision. An interrupted preparation resumes only the retained operation. An expired or changed conversation pointer cannot admit a new Prep write. The focused checks passed (55 backend, six worker, six UI).

**Matched mounted controls.** The first candidate attempt was invalidated by a changed source tree. Its one captured member is excluded. The clean run at `bcf43add348` reproduced the baseline verdicts with 13 Jev calls (16,036/2,034 tokens, 534 ms median) and seven writer calls (11,596/1,519 tokens, 2,700 ms median). No available billing. Each run used the same seven variants. Times below are milliseconds, median / nearest-rank p95. With seven observations p95 is the maximum.

| Measure | Before | After |
| --- | ---: | ---: |
| First Jev dispatch from server start | 300 / 320 | 307 / 336 |
| Summed provider duration | 3810 / 4933 | 3976 / 4696 |
| Server duration less provider duration | 320 / 525 | 312 / 514 |
| HTTP completion | 4094 / 5524 | 4373 / 5277 |

Median HTTP time rose 279 ms while the host residual and tail fell. No additional model calls were observed. The sample does not establish a latency improvement. The capture lacks a first-visible browser mark. Coverage manifest hashes start with `d02db62a3ec0` and `227d17ee33da`. Disposable seed and reader cleanup verified.


**Signed-in comparison.** Before the release, “Connect Elira Vale to Northern Watch as allied with.” proposed a sentence on the unrelated orchard Plan. Discarding the proposal left two objects and zero edges. After [deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49598671594) at `c5f40ff69c1`, the same request saved one edge between the same objects. Both links opened and reload preserved the edge. The browser reported transcript DOM commit at 33.87 s before and 13.18 s after (one sample each, different outcomes). The [successor](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49599721878) at `04339536f07` retained the Graph implementation. The later exact `leads` write took 6.38 s to transcript commit and fresh lookup took 29.37 s. These are browser completion marks, not first token or first paint.

**J01 trace change.** Direct Connect now uses the shared claim fence and saved trace. The [worker-loss control](../../evals/old-mill.md#om03-boundary-checks) distinguishes a Pi invocation from receipt-only recovery. Both the ordinary and interrupted paths previously returned zero trace attempts. [#7286](https://github.com/Drakosfire/DungeonMindBuddy/pull/7286) replaced the direct renewal closure. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49605197971) served `2a931eb7555`. After reload, Diagnostics and Copy trace showed one Jev selection, Pi invocation and verified assertion. The saved link reopened that assertion through a separate Graph reload. No provider request ID was captured.

**Same-chat recall.** Jev chose discussion with conversation only. Both model inputs contained the successful Graph reply. The writer could select the unrelated Plan excerpt but had no selector for a verified earlier save. The new selector returns only the exact historical result of an immediately preceding completed Graph write with a receipt. It grants no current Graph authority. See [paired checks](../../evals/old-mill.md#om03-boundary-checks).

**Mounted recheck.** At `91733f0d47a` (manifest `e44e149eee85`), the seven matched variants kept the verdicts above. PAGE-EDIT-3 passed and the five other IDs remain unproven. Jev 1.14.0 made 13 calls (16,036/2,036 tokens, 556 ms median). GPT-6 Luna made seven (11,596/1,656, 2,113 ms). Dispatch was 306/319 ms, providers 3,062/5,067, host residual 314/524 and HTTP completion 3,462/5,650. Compared with the previous candidate, the slowest HTTP response rose 373 ms alongside a 371 ms rise in peak provider duration. Host residual moved by 2/10 ms. No extra calls. Billing and first-visible timing unavailable. Seed and reader cleanup verified.

**Remaining J01 evidence.** [OM03](../../evals/old-mill.md#om03-boundary-checks) establishes G03 product availability. [Joined interruption](../../evals/old-mill.md#isolated-om03-3-replay) passed locally with test owner authority in [#7295](https://github.com/Drakosfire/DungeonMindBuddy/pull/7295). [#7290](https://github.com/Drakosfire/DungeonMindBuddy/pull/7290) at `aa0f0808b3b` passed immediate signed-in recall and Graph reload. The previous reply is available only in the same conversation after a receipt. After loss the original reply reappeared without resubmission. Both endpoints reopened and fresh lookup read the same sole assertion. Both temporary databases were removed. No production caller changed in the benchmark PR. Two later hosted trace and recall chats await browser cleanup approval. J02 preparation can proceed independently. Preserve RELATIONSHIP's separate saved-page review controls and CLARIFY's unresolved scores. Four owned chats (seven turns) were deleted. Refreshed recent and archived lists were empty. The selected batch action executed immediately. Require action-time confirmation before that control. The disposable World retains its isolated Graph fixtures.

**J02a · standalone Add.** [#7299](https://github.com/Drakosfire/DungeonMindBuddy/pull/7299) shares the Pi decision, owner and interrupted preparation with Connect. Removed the assumptions that every receipt has an edge and every Pi Graph step is Connect. The [OM04 standalone control](../../evals/old-mill.md#om04-standalone-control) records the wrong-type regression and its correction. At `05a3f824bbc`, seven mounted variants (`a80b4e16894c`) kept the prior verdicts. Jev made 13 calls (16,036/2,034 tokens, 524 ms median), GPT-6 Luna seven (11,596/1,520, 2,569 ms). Billing unavailable. Later changes only affected Add name and type binding and isolated fixtures. Keep J02 open for signed-in verification and J02b atomic creation, which must retire the old parser and scan.

| Slice · prerequisites | Outcome and reuse | Remove in this slice | Additional benchmark and exit proof |
| --- | --- | --- | --- |
| J01 · G03 · verifying | Connect two existing objects. Deliver the first scoped Jev decision, named Pi tool, host alias resolution, stable step key and verified Graph result through the native writer. | Remove the unsupported relationship outcome for this exact operation. No duplicate menu, text-only substitute or synthetic selection for this tool. | RELATIONSHIP and CLARIFY. Verify the first witness, direction, namesakes, incomplete lookup and no duplicate after disconnect. Keep existing atomic creation green. |
| J02 · G02 · J01 · in progress | Add a standalone object. Expose the existing atomic create-and-connect operation through the same catalog and owner. | Retire the pre-runtime regex execution branch and full-view name scan after exact command, follow-up and receipt parity. Preserve earlier operation identities. | RELATIONSHIP and RECOVERY. Distinguish Add, Connect and atomic create-and-connect. Failed atomic connection leaves no orphan. Reload both links. Quoted commands and clarification answers cannot trigger a write. |
| J03 · J02 | Compose two authorized effects using a returned alias. Persist ordered results and resume unfinished steps under the original turn. Use a deliberately independent second operation, such as a second edge after an atomic creation. | Remove the one-write-per-turn assumption and terminal writer requirement for these effects. Keep native atomic operations intact. | Deploy mid-turn after the first commit. Recover one object and exactly two requested edges, with no repeated commit, blocked newer reply or blocked new conversation. Run the [model comparison](../Design/DESIGN-jev-first-pi.md#model-policy-and-evidence). |

## 2. Cross domain boundaries and share document operations

| Slice · prerequisites | Outcome and reuse | Remove in this slice | Additional benchmark and exit proof |
| --- | --- | --- | --- |
| J04 · B10 · J03 | Tag a saved page with an existing or just-created object through the document owner. | Remove repeated entity discovery after a verified result and manual-only dispatch for the tag. | REFERENCE-OBJECT. Create then tag, reload Related context, remove the tag and verify stale support withdrawal without losing independent evidence. |
| J05 · B11 · J04 | Transfer saved Markdown into a new same-World Adventure through a typed copy command. | Eliminate clipboard, focus and manual paste as prerequisites for agent transfer. Preserve explicit human copy. | PLAN-CARDS. Verify one destination, exact source retention, correct World, dirty-source handling and retry. |
| J06 · B09 · J05 | Share revision-bound layout transformations for columns, callouts and existing artwork between Build and Pi. | Extract transformations from editor callbacks. Remove layout requests falling through to Markdown-only edits. | PAGE-EDIT and IMAGE-PLACEMENT. Check rendered layout after reload, text and asset fidelity, concurrent typing and undo. |
| J07 · P04 · J06 | Convert an outline into native playable cards using the shared document boundary and Plan's existing conversion. | Extract the button-bound transform. Remove prose-only conversion and reliance on a mounted editor for saved work. | PLAN-CARDS. Compare interpreted cards, preserved prose and destinations. Reopen in Play. Reject stale drafts. |
| J08 · P05, P07 · J07 | Save and place a loose idea, add a cold open and insert a scene on an existing path. | Move insertion logic out of individual control handlers. Remove generic paragraph fallback for structural requests. | PLAN-CARDS. Check unplaced versus placed identity, path order, neighboring branches and duplicate prevention. |
| J09 · P06 · J08 | Add a choice and wire its options to existing scenes in one validated Plan edit. | Retire disconnected text representations of playable options and duplicate destination inference. | CHOICE-OPTION. Follow both routes in Play. Missing destination leaves the original structure intact. |
| J10 · P08, P09 · J09 | Bind exact passages and World references to cues. Set Plan-wide, scene or authorized Run context through the respective owner. | Remove repeated picker-only target resolution and conflation of read context with edit scope. | REFERENCE-OBJECT and SOURCE-READ. Test repeated headings, independent read and write targets, Plan versus session scope and exact citation reopening. |
| J11 · P10 · J10 | Insert saved mechanics and prepared tables beside a verified cue. | Replace prose copies with native version-bound insertions. Remove duplicate cue selection. | REFERENCE-OBJECT. Reopen the exact sheet and playable table. Changed versions cannot silently replace prepared content. |

## 3. Live history and Combat

| Slice · prerequisites | Outcome and reuse | Remove in this slice | Additional benchmark and exit proof |
| --- | --- | --- | --- |
| J12 · R01 · J11 | Start one Run from a verified playable edition, opening scene and roster. | Remove operator-only routing for eligible starts. Reuse session creation and status lookup. | PLAY-DISPATCH. Reject incomplete editions. Interrupted creation recovers the same Run and participants. |
| J13 · R03 · J12 | Advance along a chosen path using a narrow progress command. | Extract the transition from UI state assembly. No model-supplied whole progress document. | PLAY-DISPATCH. Looking ahead cannot advance. Persist one choice, test stale progress and reopen the Run. |
| J14 · R04 · J13 | Invoke the existing scene writer and session-copy edit under exact Run authority. | Retire the instruction-only Play edit branch and duplicate scene targeting. | PLAY-EDIT and PAGE-EDIT. Preserve the Plan, other scenes and unrelated Build page. Verify review and committed effect separately. |
| J15 · R05, R06 · J14 | Create and rejoin a session fork. Promote it into the Adventure only on explicit intent. | Extract UI-only fork transformations. Remove any shared destination assumption for Run and Plan. | PLAY-EDIT. Verify rejoin, unchanged edition before promotion and one promoted fork after retry. |
| J16 · R07 · J13 | Move one member or a group to a resolved location. | Remove client-only position calculation from the shared command path. | PLAY-DISPATCH. Check split parties, same-name places, untouched groups and reload. |
| J17 · R08 · J13 | Record a scene note or save a versioned end-of-session reflection. | Replace generic prose handoff with scoped note and review commands. | PLAYED-RECAP. Verify the correct session, stale review handling and zero implicit recap publication. |
| J18 · R09 · J11, J12 | Roll on a prepared table or record a supplied result through its receipt owner. | Remove operator-only dispatch and any re-roll on lost acknowledgement. | RECORDED-ROLL. Preserve the supplied value, resolve the expected row and recover exactly one original random result. |
| J19 · S03 · J03 | Generate and validate a new typed creature through the existing workbench services. | Remove the blanket mechanics refusal for generation. Keep validation and separate acceptance authority. | STATBLOCK-PREVIEW. Contrast new creature, existing variant and discussion. Invalid mechanics never enter saved state. |
| J20 · S06 · J19 | Assemble and save a roster-backed encounter through the encounter owner. | Remove the generic encounter refusal for eligible assembly and duplicate roster construction. | COMBAT. Reopen exact actor counts and pinned mechanics. A preview creates no encounter. |
| J21 · S07 · J12, J20 | Launch a prepared encounter in the active Run using existing session-copy creation. | Retire handoff-only launch and duplicate session materialization. | COMBAT and PLAY-DISPATCH. Verify one session copy, correct scene and unchanged template after interruption. |
| J22 · S05 · J21 | Adopt revised mechanics for selected actors with native version checks. | Remove repeated preview resolution and surface-only adoption dispatch. | COMBAT. Inspect adoption history, unaffected actors, stale versions and retry. |
| J23 · S08 · J21 | Apply narrow HP, initiative and delayed-turn commands and persist Combat. | Extract client-only transitions. Remove whole-encounter replacement from agent input. | COMBAT. Verify round order, untouched actors, expected HP and exactly one delta after reconnect. |

## 4. Media, evidence and publication

| Slice · prerequisites | Outcome and reuse | Remove in this slice | Additional benchmark and exit proof |
| --- | --- | --- | --- |
| J24 · M02 · J03 | Generate, revise and save World artwork through Studio owners with durable job status. | Replace prompt-only routing for explicit generation and remove duplicate provider dispatch on resume. | IMAGE-GENERATION and CONVERSATION-IMAGE. Contrast brief, preview and save. Check original and revised assets and provider attempts after loss. |
| J25 · M05 · J24 | Attach a saved portrait or map to the intended object. | Remove repeated library search when a verified asset alias exists. No separate visual ingestion path. | NPC-ART and MAP-NAVIGATION. Verify private access, exact depiction, map region and removal without deleting the original. |
| J26 · G05 · J03 | Publish a deliberate supported fact through the existing manual knowledge owner. | Remove unsupported-action routing for eligible facts and duplicate evidence assembly. | PUBLICATION. Require exact support and authorized approval where applicable. Verify receipt, citation and no write on missing evidence. |
| J27 · G06 · J26 | Correct one named occurrence in a recap through candidate review. | Retire generic page replacement for occurrence corrections. | NAME-CORRECTION. Preserve original source, other occurrences and possessives. Reopen the correction. |
| J28 · G07 · J27 | Resolve candidates against existing identities and reconcile duplicates through the owning review. | Replace name-only identity inference and duplicate candidate-resolution code. | IDENTITY-REVIEW. Separate campaigns and namesakes. Verify merge provenance, no unintended merge and no duplicate entity. |
| J29 · G10 · J26 | Convert a supplied PDF region into a saved Adventure event. | Replace capture-only advice for explicit event work. Remove duplicated region parsing. | PUBLICATION and SOURCE-READ. Verify exact region, saved event and untouched neighboring material. |
| J30 · G11 · J19, J29 | Extract, validate and publish PDF mechanics under the correct creature identity. | Retire the terminal OCR-only handoff for this request. Reuse reviewed publication and versioning. | STATBLOCK-SAVE. Distinguish first publication and successor revision. Verify evidence and retry without duplicate publication. |

## 5. Finish replacing the old runtime

Adapters must move callers as each family lands. The following shared changes cover remaining ordinary conversations and existing actions outside the 32. They cannot be used to defer a deletion already safe in an earlier slice.

| Slice · prerequisites | Outcome | Remove in this slice | Additional benchmark and exit proof |
| --- | --- | --- | --- |
| J31 · J30 | Project remaining discussion, clarification, proposal and accepted correction choices from the same catalog. Preserve relevant context and writer inputs. | Remove duplicated active surface menus, obsolete unavailable lists and any redundant output registry after moving evaluation callers. Preserve frozen benchmark inputs. | Re-run scoped and combined intent, short follow-ups, mounted core and all [DO-IT origins](../../evals/plan-authoring-benchmark.md#do-it). Include unrelated-page edits, a lost reply and retained lore citations. |
| J32 · J31 | Complete Pi dispatch and recovery for all supported origins. | Delete remaining synthetic tool and phase-only protocol, redundant terminal writer choreography and reachable legacy runtime fallback after caller parity. Preserve bounded retrieval, explicit operator paths and durable recovery. | Verify ordinary, no-tool, provider-loss, guest, denied and deployment-mid-turn paths. Prove one production dispatcher by caller search and traces. Apply final acceptance below. |

## Old Mill story gates

Use the [benchmark protocol, checkpoint fixtures and negative controls](../../evals/old-mill.md). Each row identifies the relevant story cases and the portion this slice must prove. For a narrower or modified action, run its direct, contrast and recovery variants on a checkpoint copy. Record which effects were seeded. A slice passes only with before/after evidence for its own actions. Carry unresolved downstream steps forward without awarding the whole story. Reuse an existing capture when the inputs, authority and expected effects match.

At J03, J11, J23 and J30 replay the connected segments available so far. At J32 publish a verdict for each tier and the continuous run, including the first missing link. The 32-job release and a continuous benchmark pass are separate claims. The Run-to-recap publication gap and retroactive combat correction retain separate status.

| Slice | Case anchors | Required observation or variant |
| --- | --- | --- |
| J01 | OM03-1, OM03-2, OM03-3 | Connect existing endpoints from unrelated Prep. Verify direction, namesake clarification, a hypothetical and one edge after recovery. |
| J02 | OM04-1, OM04-2 | First ask “Create Corvin Vale without any connections” on a copy. Verify a single standalone node. Separately exercise atomic sibling creation and failed binding with no orphan. |
| J03 | OM03-3, OM04-3 | Deploy after the first commit. Recover the original person and finish the second link once. Verify both from a new chat and keep other conversations usable. |
| J04 | OM04-3, OM06-3 | Use a saved page. “Tag Blood and Duty with Corvin.” Reuse the returned identity, reload Related context and remove the tag without deleting independent evidence. |
| J05 | OM08-3, OM09-1 | “Copy Blood and Duty into a new Adventure.” Prove one same-World destination without paste, unchanged original and no duplication on retry. Card conversion comes later. |
| J06 | OM07-1, OM07-2, OM07-3 | Verify columns, note, image and table in the rendered document. Protect newer typing and untouched rows. |
| J07 | OM09-1, OM09-2, OM09-3 | Convert the saved outline. Reopen playable cards and preserved text. Seed routes where needed until J09. |
| J08 | OM10-1, OM10-3 | Insert the opening, insert another scene on an existing path and save the loose tower idea. Place it on a separate copy and verify its identity. |
| J09 | OM09-3, OM10-2, OM10-3 | Compare asking about a branch with adding it. Traverse both choices after reload and verify the unused boat option remains available. |
| J10 | OM11-1, OM11-2, OM16-1 | Attach exact source cues. Compare “Use this throughout the Plan” with “Only in this scene.” Repeat on a seeded Run. Verify the reference scope and untouched source. |
| J11 | OM11-3, OM12-3 | Use a seeded saved sheet and prepared table. Verify both cue bindings and zero roll effects on reopen. |
| J12 | OM15-1, OM15-2, OM15-3 | Recover session creation with the pinned roster and opening. Check only the start portion of the workflow here. |
| J13 | OM10-3, OM15-3 | Choose the blood trail, reopen the saved path, then inspect another scene without advancing. |
| J14 | OM05-2, OM16-3 | “Rewrite Nessa's welcome for tonight's session only.” Compare with preview and an unrelated source request. Verify just the Run copy changed. |
| J15 | OM16-1, OM16-2, OM16-3 | Play and rejoin the merchant fork. Promote only on explicit request. Verify saved Plan and original edition independently. |
| J16 | OM17-1 | Move the pair, then just the rogue. Verify the wizard and outside group stay put on retry. Looking at the upstairs scene cannot move anyone. |
| J17 | OM17-3, OM19-1, OM19-2, OM19-3 | Record the promise, surrender and reflection. Reopen them and keep unused prep separate. Track publication as an independent gap. |
| J18 | OM17-2, OM17-3 | Inspect without rolling, record a supplied 4 once, then request a random roll on a copy. Verify the original random outcome survives lost acknowledgement. |
| J19 | OM12-1, OM12-2, OM12-3 | Qualify generation and validation separately from later association. Test weaker mechanics with preserved parley and zero generation for discussion. |
| J20 | OM13-1, OM13-2, OM13-3 | Verify the three intended actors, their exact mechanics, Corvin's exclusion and no start. |
| J21 | OM13-3, OM18-1, OM18-2 | Use the saved roster. Parley leaves it dormant. Explicit start creates one session copy. |
| J22 | OM12-3, OM13-3 | “Adopt the weaker guardian revision for this actor only.” Verify history and unaffected actors. Repeat on a session copy and reject stale adoption. |
| J23 | OM18-3 | Apply the HP delta, initiative change and delay. Restore after interruption. Record the additional correction separately. |
| J24 | OM14-1, OM14-2, OM14-3 | Separate brief, hypothetical and generation. Recover one provider job and saved asset. Explicitly revise on a copy and preserve the original. |
| J25 | OM14-3 | Attach the saved image to the mill. On a copy attach the supplied map. Verify private readback and removal without losing either original. |
| J26 | OM08-1, OM08-2, OM08-3 | Run the Fact control. Verify exact support, refusal on missing evidence and publication once. |
| J27 | OM08-3 | Run the Occurrence control. Preserve all neighboring occurrences and reject stale input. |
| J28 | OM03-2, OM08-3 | Run the Identity control. Require the right candidate and verifiable merge history across namesakes. |
| J29 | OM08-1, OM08-3 | Run the Event control. Only the requested PDF region becomes a saved event. |
| J30 | OM08-3, OM12-1 | Run the Mechanics control. Check region, version, validation and duplicate-free recovery. |
| J31 | OM01-1, OM01-2, OM01-3, OM02-1, OM02-2, OM02-3, OM05-1, OM05-2, OM05-3, OM06-1, OM06-2, OM06-3 | Run all three tiers of stories 01, 02, 05 and 06. Verify source scope, contextual continuation, unrelated-page protection and long-chat continuity. |
| J32 | OM19-3, OM20-1, OM20-2, OM20-3 | Attempt the whole journey and reconcile all 60 cases. Verify the surrender against the unused escape branch. Keep seeded follow-up evidence separate from the continuous verdict. |

## Milestone and final acceptance

- At J03, J11, J23, J30 and J32, run all four [DO-IT cases](../../evals/plan-authoring-benchmark.md#do-it) from World, blank Build, unrelated saved Build, Prep and authorized Run. Compare matched cross-domain workflows with the preceding pin. Include the [connected demo](ROADMAP-demo.md) where affected. Run the [registered benchmark families](../../evals/pre-pi-inventory.md) relevant to changed boundaries. Keep decisions, workflow completion, citation precision and provider failures separate. No broad local project suites.
- On shared retrieval changes and final acceptance, run the four writer-off routes with the same fixture and oracle, 15 packets and 72 required witnesses per route. Check exact reopening, precision, scope, duplicates, unnecessary reads and performance. [Historical release evidence](README.md#completed-delivery) includes both 72/72 and a later 71/72 result. Target 72/72, report any inherited miss separately and never silently lower the target. Retain the separate 119-witness control when changing Graph discovery.
- At close, reconcile every baseline ID with its deployed witness and deletion. Account for all 32 Right Action families and 96 tier cases, including unobserved cases. Use the [existing catalog](../../evals/plan-authoring-benchmark.md#action-catalog) for prior capability coverage. Explicitly report remaining failures and missing evidence. A dashboard count cannot substitute for signed-in proof of each delivered outcome.
- Publish the final comparison, costs where available, cleanup record and remaining decisions here. Close only after all 32 jobs qualify and the replaced execution paths are gone.
