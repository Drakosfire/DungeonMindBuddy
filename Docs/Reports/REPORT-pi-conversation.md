# Pi migration evidence

## P1a · Governed conversation port

The [host port](../../apps/live_control_server/services/governed_conversation.py) receives the existing policy adapter. Turn admission checks the selected runtime's budget and loads canonical dialogue once. The host retains authorization, recording of provider attempts, the writer fence, interruption settlement and projection of saved receipts. Only a trusted in-process adapter may hold those callbacks. Keep the adapter, host identifiers and private receipt state out of worker and model inputs.

| Current entry | Owner until replacement |
| --- | --- |
| World discussion without primary work | WorldPiRuntime through the governed port in P2. |
| Build with work | BuildJevHarness with deferred page preparation and its own reply projection. Keep its separate budget until Build migrates. |
| Adventure Prep and GM Run | PlanJevHarness and PlayJevHarness share the port. P8 and P9 move their respective loops. |
| Graph query and consulted Adventure actions | hermes_graph_query and plan_action_consultation still construct Hermes. P10 and P11 own removal. |
| Remaining turn fallback | agent_turn_service constructs Hermes outside the native factories. P12 must account for this branch before removing the package. |

### Mounted Right Action

Baseline `e9b48efe926054300507e8d7658af357d7d26262`. Use the [registered local cohort](../../evals/README.md#reproduce-the-registered-local-right-action-cohort) and [comparison](../../evals/right-action-coverage.md). Both arms use the same pre-Pi UI build, two workers, isolated App seeds and identical read-only Core inventory SHA-256 `5eeea2ff162418c980e4fcfc094601e849f2c7939d81f2605e777da1f0ff830f`. Use the pinned [matrix](../../evals/right-action-coverage.md) at that revision for the 32 action IDs and three tiers per action. Only four cases have registered mounted checks. This cohort exercises Build and Prep. World dispatch has separate route evidence.

| Check | Baseline and candidate |
| --- | --- |
| CLARIFY-1 and CLARIFY-2 | Failed the message check. Choice and question counts passed. Relevance and absence of side effects remain unproven. |
| PAGE-EDIT-3 | Both normal and stale-target variants passed, including original receipt recovery. |
| PLAN-CARDS-1 | Failed typed playable scene. Review and selected replacement passed. Source exclusivity remains unproven. |

The comparator reports one unchanged pass, three matched cases with unproven checks and 92 unobserved. Both seeds and temporary readers were removed. Neither arm qualifies the release.

| Five measured turns per arm | Baseline | Port |
| --- | ---: | ---: |
| Jev 1.14.0 calls, input / output tokens | 11, 13,073 / 1,635 | 11, 13,073 / 1,635 |
| gpt-6-luna calls, input / output tokens | 5, 10,163 / 613 | 5, 10,163 / 723 |
| Median server turn, excluding replay | 2,830 ms | 2,579 ms |
| Prep turn | 5,383 ms | 5,866 ms |

Provider attempts are deduplicated by attempt ID. Trace pricing was unavailable. A single pair cannot establish a speed change. Local evidence under the buddy-pi-p1 lab scratch directory uses these run names and SHA-256 values for `run/execution/coverage-manifest.json`.

- `baseline-cb1c3242` — `30fa1e0386c866c5f9890de6854e851d25fd2334519ec3a09a58ec916d67d4fa`
- `candidate1-64cebcf6` (before the early-failure guard, which does not change either mounted route’s initialized evidence) — `e4fc902556af679daedf3b7b2218e0f63a3914b8c841ded45e4c8dd4c9adfc4a`

### Route controls

The World Graph test on both surfaces uses an alternate governed runtime outside the Prep inheritance tree. It delegates actual decisions and writing to the same transports. Other variants retain the production harness. The targeted World, shutdown and failure group passed 22 checks after repairing two stale opening fixtures and testing failure before the first worker observation. Six additional World interruption and authorization checks passed.

Two runtime import checks passed. Additional Prep controls have **34 matching failures** on the baseline and port. For the comparison, load the original agent_runtime, agent_turn_service and plan_jev_harness Python modules from the baseline revision with the same fixtures. Failure IDs and assertion locations matched exactly.

- Three [Plan harness](../../tests/test_plan_jev_harness.py) controls for replay, output limit and factory failure submit V1 requests. Admission refuses them before runtime selection. Port the fixtures to current requests and preserve the failure assertions.
- The two [ordinary HTTP Prep groups](../../tests/test_agent_native_corpus_sources.py) for source answers and retained clarification produced 4 passes, 31 failures and 15 parameter skips per arm. Investigate selector policy (7), selection counts (6), opening authorizations (6), interruption expectations (4) and unexpected delivery failures (8, including creative source scans). Keep these open for Prep qualification. Resolve the underlying behavior or obsolete fixture at its owner before declaring parity.

See the [P1 inventory](../../evals/pre-pi-inventory.md) for remaining gaps. DO-IT remains unrun.

## P1e signed-in World baseline · 2026-12-14 UTC

[Fixed questions](../../evals/pre-pi-inventory.md#first-world-route-sample) from blank Build and unsaved Adventure Prep in the disposable Graph Corpus World. Browser marks are milliseconds from Send to context receipt, first usable reply DOM and saved reply DOM. They do not measure first status or actual screen paint. Server durations are separate. One observation per cell.

| Origin and control | Context | First reply | Saved | Server | Calls | Input / output |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Build discussion | 2052 | 3770 | 5555 | 4852 | 2 | 1325 / 153 |
| Build evidence | 7716 | 9858 | 11648 | 11032 | 4 | 16578 / 3110 |
| Build continuation | 1678 | 4165 | 5676 | 5051 | 2 | 1439 / 434 |
| Prep discussion | 1519 | 3367 | 4875 | 4413 | 2 | 1325 / 149 |
| Prep evidence | 5209 | 6725 | 8923 | 8148 | 4 | 16578 / 3110 |
| Prep continuation | 1748 | 3689 | 5105 | 4541 | 2 | 1439 / 277 |

Both discussions gave two relevant ideas. Both evidence answers cited the identical full one-sentence A8 Veiled Star document. The source opened inline at that sentence. The rewrites used eight and seven words respectively. Each of the four chats showed exactly the original exchange or pair after reload. Build stayed empty and Prep remained an unsaved draft with Save disabled.

Only the two evidence turns recorded Graph catalog reads and source materialization. No document or editor operations appeared in captured App storage spans. This does not prove browser request absence, editor serialization counts or inventory equality. Build discussion initially failed to load evidence and diagnostics. Diagnostics worked after reopening. Build also showed “Getting things ready” while the answer was already visible.

Six executing traces totalled 16 calls and 38,684 input / 7,233 output tokens. Six companion traces for the same turn IDs had zero model calls. Pricing unavailable. Keep the separate mounted and release gates open.

## P2 World integration

The host leases a warm worker exclusively per invocation and retains up to two idle workers per server process. Pi requests each decision, application of its selection and the final writer. The host checks ordered events and the dialogue digest, owns the current ballot and reuses the same GenerationEngine client, retrieval and writer fences. An already authorized writer handoff skips decisions. A worker failure has no fallback. The writer's durable outcome survives loss of the final Pi acknowledgement.

The local process probe using three simulated decisions, three tool applications and one writer measured 21.19 ms cold, 0.20 ms warm median and 0.45 ms warm p95 over 100 warm invocations. This measures scheduling and IPC only. Use the signed-in comparison for user-visible latency.

Two [Run work bounds](../../tests/test_shared_anchored_turn.py) remain open for P9. The anchored writer and source preparation both observe an unexpected turn copy. The same two checks failed with the three affected orchestration modules restored from pre-integration revision `db7b7129bae`. Preserve the zero-copy requirement.

### P2 verification · 2026-12-14 UTC

[World route](https://github.com/Drakosfire/DungeonMindBuddy/pull/7036) shipped at `2817e0690da`. [Image build](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49194008952) passed all four process checks. The first activation timed out before connecting. The previous image remained healthy and the candidate was absent. [Attempt two](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49194246634/attempts/2) passed activation, public readiness and signed-out authentication.

60 focused host, World, recovery and failure checks passed. The terminal-loss cases killed the actual Pi process after the saved outcome was complete. Both origins retained the answer and replayed without another writer. The host also rejected a digest mismatch, stopped before application on worker loss and preserved cancellation. A separate concurrent check held six unique leases at once, observed four overflow processes exit and closed the two remaining workers at shutdown.

**Mounted core.** Candidate `d9d770a0702`, same UI and Core pins as P1a, run `p2world-dadab82a`, coverage manifest SHA-256 `c9cc933dc593a5616d41ee5555d42c145959f516d073a3e275fa67f0f8eb51b3`. Both PAGE-EDIT-3 variants passed. CLARIFY-1 message changed from failed to unproven. CLARIFY-2 message and PLAN-CARDS-1 playable scene still failed. Same missing checks as P1a, 92 unobserved. Median server time was 2,505 ms and Prep took 5,551 ms. Jev made 11 calls with 13,073 / 1,635 tokens and the writer made five with 10,163 / 738. Prices unavailable. Verified removal of the temporary seed and reader.

**Signed-in World sample.** Same question bodies and different test titles. Times use the [baseline definitions](#p1e-signed-in-world-baseline--2026-12-14-utc). All six executing traces recorded `pi-world-one-writer` with worker start, selection, next turn and terminal spans. Six companion traces made no provider calls. Only the two evidence turns recorded Graph reads and source materialization. No document operations appeared in App storage spans. Browser status onset, serialization and the entire document inventory remain unmeasured.

| Origin and control | Context | First reply | Saved | Server | Calls | Input / output |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Build discussion | 2457 | 4572 | 6129 | 5613 | 2 | 1325 / 191 |
| Build evidence | 5822 | 7543 | 8862 | 8346 | 4 | 16457 / 3121 |
| Build continuation | 1515 | 3947 | 5211 | 4715 | 2 | 1461 / 363 |
| Prep discussion | 1688 | 3176 | 4983 | 4455 | 2 | 1325 / 196 |
| Prep evidence | 4765 | 6401 | 8923 | 7770 | 4 | 16578 / 3110 |
| Prep continuation | 1716 | 3747 | 5166 | 4720 | 2 | 1439 / 336 |

Both discussions returned two ideas. Both continuations used eight words. Each chat survived reload with one copy of each turn, Build blank and Prep unsaved. The six turns used 16 calls, 38,585 input and 7,317 output tokens. Prices unavailable. These single samples cannot establish a speed improvement.

**Citation finding.** Prep reopened the A8 sentence. Build cited reviewed Graph evidence with visible qualification. All six buttons reopened support, alternating between the subject and the predicate. The saved completion has one read, three assertion IDs, two evidence references and two byte ranges in one source revision. The [validator](../../src/application_state/agent_conversation/native_plan_assertions.py) requires each assertion and span pair. The [UI](../../apps/live-control-ui/src/planSurface/components/sourceCitationReads.ts) presents a button for every pair. Both files are unchanged since P1a. The exact cause of the different selection remains unproven. At citation qualification count distinct ranges and preserve every binding when presenting shared support. The two answers are not evidence of identical retrieval.

## P3a · Structured dialogue

Use the stored completion to project proposed work. Keep raw answer hashes and literal user messages intact. The same projection supplies Build routing, retrieval, graph reference selection, writing and governed World, Prep and Run history. A retained conversation keeps the typed card with its original turn. Existing flat admissions still reproduce their saved writer inputs. Mixed replies keep the approved text and visible proposal without promoting unclaimed source reads.

The [HTTP regression](../../tests/test_build_retained_conversation.py) submits a clarification through Build, reloads it through the conversation owner and checks the next request at both provider boundaries. The options test checks reopening the retained record, the governed string transport, foreign scope rejection, interrupted turns and literal JSON-shaped prose.

**Baseline gaps.** On ce4aaccd251 and this slice the same 14 cases failed and one fixture errored. These include earlier retained source acquisition and reset checks, reviewed-step and mixed Rules output contracts, eager versus pending lore routing, a retired source choice and a missing GM principal in the historical plan fixture. Keep these open for the owning Build and Prep routes. No expectations were relaxed. The two new question checks, selected-step and private-handle round trip, both plain Build follow-ups and the World Pi controls passed.

The short-message reasoner now receives the same questions and options. App checks the stored proposal with the existing user-text query, while the original answer digest is unchanged. New admissions rebuild a flat review from its original turn instead of reusing a lossy prefix. Use forward-only activation because old readers cannot decode the new typed retained field.

Mounted sample `p3a-b6e653d1` on `ec42f0e4189` used the frozen P1a UI and Core, manifest `a38ed2f5304f21b0c74f2ad950c321d9ae542fffb3903acb6534c0820d9bdf35`. Both PAGE-EDIT-3 variants passed. CLARIFY-1 stayed unproven, CLARIFY-2 and PLAN-CARDS-1 failed as in P2b, 92 unobserved. Median 2,420 ms versus 2,830 pre-Pi. Prep 5,472 ms. Jev 11 calls (13,073 input / 1,635 output), writer 5 (10,163 / 686), prices unavailable. Seed and reader cleanup verified.

Final runtime `8eb78ef5de5`, run `p3afinal-0c0cc783`, manifest `398a9ed06ef2734f82297108b1e1846a77e62bd0fdee065c21e8138c8474b77a`. CLARIFY-1 returned to its pre-Pi failure. Other grades and coverage unchanged. Median 2,508 ms, Prep 5,580 ms. Jev 11 calls (13,073 / 1,635), writer 5 (10,163 / 708), prices unavailable. Temporary seed and reader removed. 59 focused checks passed, plus option binding and both short-turn database cases. Reversing options after admission stops dispatch. The unchanged question reaches the provider.

### P3a hosted verification

[Publish](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49197809643) and [activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49198024681/attempts/3) matched the P3a image and passed readiness and signed-out auth. Two earlier jobs timed out before connecting. The predecessor remained healthy until the successful cutover.

In signed-in Build on the unrelated A8 Veiled Star page, Buddy supplied a question with two options and no accompanying prose. After reload the unchecked options remained “On a table” then “Hanging by the doorway”. The author asked “Second option?” with no identifiers or location names. Buddy replied “Hanging by the doorway.” Both turns survived another reload. The original page still showed the same text and revision 2. One attempt per turn, 5,068 and 3,365 ms from trace start to close. Two reported calls each, 2,432 / 257 and 1,844 / 236 input / output tokens. Pricing unavailable. This proves short reference resolution on saved Build. Cross-surface source edits remain open.

**Cleanup incident.** The browser required action-time confirmation. The operator expected a dialog and pressed **Delete selected permanently** before receiving confirmation. That control immediately deleted the ten owned test conversations (15 turns). The result list matched the run inventory with zero failed or skipped. A read-only check found zero conversation rows and zero turn rows for the ten IDs in the disposable World. Treat the first permanent deletion button as the irreversible action.

## P3b · Revision offers

World discussion can end with one proposed revision. Its visible question travels with literal excerpts from the current correction and either a cited claim in this reply or a previous assistant message. The existing answer stores the offer and its citations together. No extra writer call or history read is required. An earlier message can help locate an account but cannot prove its source, revision or editability.

Focused validation passed 64 route and recovery cases, then 13 overlapping cases after narrowing eligibility. Blank Build and Prep exercise citation, replay and rejection of altered excerpts. The client passed 28 checks and both type checks. It rejects a mismatched author quote and keeps an offer out of draft insertion. Objective transitions, destination proof and actual DO-IT saves remain open.

Mounted sample `p3b-f2265f16` on `97dde94d99a`, manifest `f979c7b4c1f8372ae36f3b19f3426af7f41632491f82b05cfed9a6390a5832f7`. PAGE-EDIT-3 passed both variants. CLARIFY-1 unproven, CLARIFY-2 and PLAN-CARDS-1 failed, 92 unobserved. Median 2,477 ms versus 2,830 pre-Pi. Prep 5,461 ms. Jev 11 calls (13,073 / 1,635), writer 5 (10,163 / 735), prices unavailable. Owned seed and reader removed. Independent review found that quotes could match hidden proposal fields. The fix checks only visible assistant prose and preserves literal JSON-shaped prose. Fifteen focused cases passed including escaped quotes, line breaks and hidden fields.

[Image publication](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49200778087) and [activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49201042065) matched revision `8590e7fe577`. Public readiness and signed-out authentication passed. Signed-in blank Build asked about the Veiled Star in the disposable World. The first answer cited the single-sentence full document. After a correction Buddy offered to replace celestial omens in temple libraries with tidal omens on moonlit piers and reserved the libraries for the eldest. The offer survived reload. Asked only to explain, Buddy preserved both decisions. Save remained disabled on the blank page. The original reopened at revision 2 with its original wording.

| Observed turn | Stored segments | Trace duration | Calls | Input / output tokens |
| --- | --- | ---: | ---: | ---: |
| Original account | Passage claim, limitation, one body citation | 8,898 ms | 4 | 16,549 / 3,083 |
| Correction | Revision offer, limitation, no new citation | 12,228 ms | 4 | 16,907 / 3,264 |
| Explanation after reload | Discussion | 4,236 ms | 2 | 2,052 / 134 |

All three completed on attempt one. Prices unavailable. The correction still spent four calls despite the account already being visible. Keep dialogue-only cost and limitations in P4. Only the first answer carried the citation. The offer alone cannot identify an editable original. After confirmation the browser reported one deletion, zero skipped and zero failed. A read-only check found zero conversations and zero turns for the P3b test ID.

## P3c · Cited accounts

The signed-in correction above referred to an earlier cited sentence. The host now matches that literal quotation against visible cited claims through the offer, keeping the producing turn, attempt, segment, source artifact and revision together. Repeated references to the same revision count once. Competing revisions remain distinct. Interrupted turns, unclaimed reads and later answers cannot supply support. Pi, retrieval and the writer see only whether the quote matches no cited account, one source revision or several.

Scope is the governed opening history already read for World, Prep and Run. No extra acquisition. A match does not prove which source is editable. It cannot authorize a write. The six-slot saved Build opening, longer retained history, objective transitions and destination verification still need explicit coverage.

P3c passed 70 focused tests. Mounted `p3c-d1befd29` at `8335d83c101`, manifest `ccd1e5405ceed0cba3deea023418b9216248f60c44366ff8b1bcb53f36f84788`. PAGE-EDIT-3 passed both variants. CLARIFY-1 unproven, CLARIFY-2 and PLAN-CARDS-1 failed, 92 unobserved. Median 2,951 ms against 2,830 pre-Pi. Prep 5,878 ms. Jev 11 calls (13,073 / 1,635) and writer 5 (10,163 / 782). Owned seed and reader removed. Prices unavailable.

[Publish](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49202606733) and [activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49202869254/attempts/3) matched the merged image and passed readiness and signed-out authentication. Two earlier attempts timed out before SSH connected. Each predecessor check showed a healthy P3b.

Signed-in blank Build proposed an unnamed revision after the author moved observation to bronze mirrors on hilltops and reserved the libraries for records. After reload the explanation preserved the original account and both changes. The unchanged source reopened at revision 2. Each turn completed once. The cited answer took 9,410 ms (4 calls, 16,361 / 3,015 tokens), the correction 9,039 ms (4 calls, 17,048 / 3,269), and the explanation 4,232 ms (2 calls, 2,016 / 219). Pricing unavailable. The trace did not expose the full prompt. Reconstructing the two saved turns through the deployed owner linked the offer to claim zero of the first answer, one source revision. Retain the owned P3c thread for the next cross-release check and clean up after verification.

## P3d · History windows

An offer can stay visible after a supporting claim leaves recent history. Only when the original World window extends before the current opening and a visible offer needs it, retrieve matching earlier cited answers in the same World and thread. Bind against approved segments from the original 50 slots through the offer itself. Keep earlier dialogue and private identifiers out of model input and navigation. Normal transcript pagination and questions without offers retain the existing read path.

Check two conflicting revisions across the six and 50 slot boundaries. Exclude foreign, interrupted, uncited and unrelated rows. Support is descriptive only. The lifecycle of an offer after it leaves the visible window and the full retained objective remain separate work.

72 focused checks passed. Nine overlapping checks exercised the actual stored offer in both Build and World projections. Four authorization controls passed, including a substituted single-source summary rejected before provider dispatch and the unchanged multiple-source control.

Mounted `p3d-0ab704a9` at `3b1059a6dbf`, manifest `f88b660b146e4eb3637064eb9e36de10500cd88da12060719114fabc36daa480`. PAGE-EDIT-3 passed both variants. Both CLARIFY cases and PLAN-CARDS-1 failed, 92 unobserved. CLARIFY-1 returned to the pre-Pi failure after an unproven P3c sample. Median 2,693 ms against 2,830 pre-Pi. Prep 5,865 ms. Jev 11 calls (13,073 / 1,635), writer 5 (10,163 / 842). No prices available. Owned seed and reader removed.

[Publish](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49205278291) and [activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49205527342) matched `4595854a68c`. Public readiness and signed-out auth passed. After activation the P3c test ID was already absent in history and had zero conversation and turn rows. The cause is unknown. No cross-release continuity claim.

A fresh signed-in thread started on blank Build with a cited Veiled Star answer. The author corrected the account to silver bells on the cliff, restricting temple libraries to novices. Buddy offered the unnamed revision. The author switched to the unrelated Copper Fen namesake page, asked about the proposal, reloaded, and asked five more questions. On turn eight Buddy preserved both decisions and explained that no save had occurred. The cited source reopened at revision 2 with its initial text. Copper Fen remained clean at revision 5. Eight completed first attempts. The deployed owner reconstructed turn eight with six visible slots starting at the offer and one matching revision from the excluded first answer. The actual competing-revision collision was exercised locally.

Browser trace durations in turn order were 10,417, 7,946, 5,450, 5,967, 4,684, 4,139, 5,904 and 5,260 ms. 20 reported calls, 54,824 input and 9,135 output tokens. No price available.

## P3e · World revision decisions

When a World reply offers a specific correction, the next World decision asks Jev about its relationship to that offer alongside the ordinary lookup decision. Buddy binds the response to the same prepared request and provider result. The writer receives the conversational meaning. The host retains the correction, original proposal, supporting turns and source revisions. Under the owner lock, reopen the producing turn and matching claims and compare the exact source revisions. Reject substituted or omitted evidence even when the summary agrees. Restore the same objective after a lost opening claim. A question without a pending offer adds no decision, storage read or provider call.

An explanation, preview or unresolved reply can keep the offer open. A cancellation, changed terms, redirect, acceptance or new topic ends that particular proposal. A new proposal has its own identity. No decision here issues a document write. Preserve the original receipt on replay. Use forward-only deployment because a new selection may contain the objective.

The integrated World checks start in blank Build and Adventure Prep, lose delivery, reopen the proposal, ask for an explanation, then cancel. Verify a single history read and one decision and writer call per follow-up. Verify both retries reuse the saved result. These controlled replies test the recording and projection contract separately from live Jev classification.

The first P3e mounted sample (`p3e-b2008aa9`, before the review fixes) passed PAGE-EDIT-3 and its stale control. CLARIFY-1 was unproven, CLARIFY-2 and PLAN-CARDS-1 failed. The other 92 cases were unobserved. Median elapsed time across five runs was 2,700 ms against 2,830 ms pre-Pi. Jev 1.14.0 made 11 calls (13,073 input and 1,635 output tokens). GPT-6 Luna made five (10,163 input and 736 output). Cost unavailable. This sample does not prove cross-document editing.

Signed-in blank Build resumed the eight-turn P3d conversation after [deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49208114246). Buddy offered copper chimes in the orchard, kept the novices-only exception, explained the change, accepted cancellation and could describe what was declined. The four stored turns each completed on attempt one. Turn 9 offered a revision, 10 recorded `explain`, 11 recorded `cancel` and 12 had no pending decision.

## P3f · Saved Build revision decisions

Reuse the six-turn opening and the existing Jev work decision. When an offer is pending, the same request asks how the reply relates to it. The pending text comes from the saved response even if the offer leaves the visible window. A short reply to that offer skips the extra contextual question. Ordinary questions keep their existing routing. The writer sees dialogue, while the host retains original citations and checks them under the conversation lock.

Test the saved Build HTTP path with an offered correction, a short request for explanation, cancellation or acceptance, then another question. Replay each request. Check one decision and one writer call per unreferenced turn, the original offer identity in the stored event, and the reply in retained dialogue without host IDs. An acceptance paired with a conflicting current-page edit vote must remain read-only until the source resolver and write owner ship. Deploy forward only for the new optional response records.

The first P3f mounted sample (`p3f-b94a9285`) passed both PAGE-EDIT-3 checks. CLARIFY-1 remained unproven, CLARIFY-2 and PLAN-CARDS-1 failed, and 92 cases were unobserved. Median 2,794 ms against 2,830 ms pre-Pi. Jev 1.14.0 made 11 calls (13,073 input and 1,635 output tokens), GPT-6 Luna five (10,163 input and 680 output). Cost unavailable. These five runs preceded the saved-page citation, attached-reference and browser protocol fixes. They do not exercise a pending revision.

Review checks cover the same saved-page claim in two answers, clipped support, a reference attached without an editor catalog, and the Build browser accepting the final offer while rejecting a second offer or collaboration. Saved-page support carries the exact document, registry revision and content hash privately. Only the support summary goes to the model.

## Saved Build verification

Signed-in Build on the clean revision-2 Veiled Star page exposed three issues. A request for a saved-page citation received a draft quotation and no saved verification. A correction describing a novices-only exception was classified as `write_current_page` and produced missing-target guidance. Asking for the proposed revision as a question selected `draft_in_conversation` with `anchored` scope. The work decision persisted but the turn was interrupted before writing. The editor stayed unchanged. The three traces reported 24,177 input and 4,973 output tokens in total, with cost unavailable. Keep this test chat for rechecking after the routing fix.

The controlled HTTP reproduction reached `pending_native_owner` from retrieval preflight with no prepared source. Preparation had correctly skipped anchored work. The writer readiness check omitted this chat draft and sent it to retrieval. Accept the existing controller proof only for an anchored chat draft with no barrier and a read-only answer operation. Keep the retrieval owner strict. The writer uses the captured editor snapshot when present. Otherwise it receives the saved Markdown checked against the page content hash. Check a single saved conversation draft and replay with no new calls, with and without captured working text. A factual lookup or uncertain scope must still require evidence handling.

### P3g saved evidence and corrections

After [#7046](https://github.com/Drakosfire/DungeonMindBuddy/pull/7046) shipped, a new request in the same signed-in conversation produced one completed chat draft on attempt one. After reload, Open draft showed editable Markdown containing the changed account. The saved page still showed the original sentence at revision 2, clean and committed. The interrupted turn stayed interrupted.

The ordinary opening treated the active page as supplied evidence without distinguishing a draft from the saved text. The work choice also allowed detailed corrections to look like instructions to write. Keep the same two decisions in one call. Ask for lookup when the author requests a saved citation and keep supplied corrections in discussion until directed to write. Preserve the captured work and evidence questions as a pair for prior receipts.

Synthetic Jev 1.14.0 opening probes used the same Veiled Star title and available draft. The initial question had no history. Follow-ups had one prior exchange. Two saved citations, a correction, an offer request, an explicit current-page edit, a chat draft, a draft-only question and another correction scored 4/8 then 8/8 on both decisions together. Median provider latency went from 245.5 to 273.5 ms. Input/output tokens went from 10,746/1,454 to 10,938/1,452. A second set exposed an unnecessary search when limited to earlier reads. After clarifying this instruction it scored 8/8 (279 ms, 10,870/1,452). These are development checks, including retests. Across all iterations there were 56 calls and 76,206/10,166 tokens. Cost unavailable. They establish neither retrieval quality nor a successful edit.

### P3g live verification and P3h reply decisions

[Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49214585379) staged and activated 5eede1eabd8. Mounted sample p3g-fcd13e1f median 2,761 ms against 2,830 ms pre-Pi. Both PAGE-EDIT-3 cases passed, CLARIFY-1 unproven, CLARIFY-2 and PLAN-CARDS-1 failed, 92 unobserved. Jev 1.14.0 made 11 calls (13,169 input, 1,635 output), GPT-6 Luna five (10,163 input, 593 output). Seed and reader cleanup verified.

Signed-in Build opened the correct saved sentence under a full-document citation despite a different conversation draft. The scope vote was anchored (0.56) and earlier evidence was available. This does not prove a fresh saved-page read. A correction produced a durable revision offer. After reload, “Which change?” explained it accurately but the stored response was accept (0.75). “No, leave it” then had no objective to cancel. All four turns completed on attempt one. The page remained clean at revision 2 after both reloads. The earlier editable draft also included an inappropriate partial-retrieval notice. Keep that with P4.

| Live request | Trace seconds | Calls | Input / output tokens |
| --- | ---: | ---: | ---: |
| Chat draft on #7046 | 6.61 | 3 | 5,777 / 349 |
| Saved citation | 12.47 | 2 | 3,766 / 663 |
| Correction | 5.99 | 2 | 3,988 / 769 |
| Explain | 5.22 | 2 | 4,636 / 656 |
| Cancel | 3.37 | 2 | 3,084 / 211 |

Fresh conversation on 5eede1eabd8 confirmed source_lookup on turn one. The full-document citation opened the exact saved sentence (11.08 s, four calls, 18,150/3,868 tokens). The correction selected anchored discussion and stored a revision offer (5.32 s, two calls, 3,103/606). Retain that offer through the P3h deployment. The uncertain reply in the contrast table was in the second set, separate from the original sixteen.

P3h directs the existing shared question to the precise current author field and treats the offer and earlier dialogue as context. Development probes used five prior exchanges and the [reply contrasts](../../evals/right-action-short-followup.md#revision-replies). Simplified paired decisions produced four false acceptances across 32 votes before the change and zero after. Median provider latency 253 then 253.5 ms. A second set of 32 votes had no false acceptance but disagreed on explanation versus new topic for reported speech. Two further passes using the World decision builder and saved Build questions returned the expected 32/32 each. Across these five synthetic passes Jev 1.14.0 used 160 calls, 260,166 input and 29,756 output tokens. Pricing was unavailable for all runs. These are development decisions only. Require actual stored relations in a new signed-in exchange before claiming continuity. A classifier vote alone must never dispatch a write.

### P3h live continuity

[Release 0bf0be8b58a](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49216336400/attempts/2) passed staging and readiness after a pre-connection timeout. The original image was verified healthy before retry. The signed-in offer made before release reopened afterwards. “Which change?” explained the novices and western causeway. “No, leave it” declined it. Stored relations were explain then cancel, both naming the exact turn-two offer. The original sentence remained clean and committed at revision 2 after reload. Two calls each, 6.70 and 4.63 seconds, 3,700/697 and 3,937/471 tokens.

The longer conversation had the old western causeway offer, an interrupted turn and a draft. A new correction specified the eastern quay at dawn. After reload the answer explained those details. Stored explanation and cancellation both named the newer turn-nine offer. All three turns completed once with two calls each, 6.24, 6.12 and 5.83 seconds, 4,531/857, 5,197/754 and 5,336/375 tokens. Cost unavailable. The release crossed turns. It did not interrupt an active write. This verifies conversational continuity only.

### P4a dialogue warnings

The signed-in draft from #7046 included a partial-retrieval footer inside editable Markdown. The pending Build writer treated an intentionally absent source as incomplete retrieval. Reproduced in the stored draft with and without an editor snapshot. Distinguish discussion, chat drafting and clarification on supplied material from an incomplete search. Keep real acquisition failures and independent limitations. Check the writer input, stored reply, draft readback and replay. Do not rewrite existing drafts.

Mounted p4a-8a005be2 median 2,656 ms against 2,830 ms pre-Pi. PAGE-EDIT-3 and stale target passed, both clarification cases and PLAN-CARDS-1 failed, 92 unobserved. CLARIFY-1 showed the same no-answer message as pre-Pi despite two questions and an unchanged page. P3g included the questions as prose too and scored unproven. Build passes only a single option workbook to the no-answer guard. P4b must cover question-only replies with multiple questions and no options. Jev 1.14.0 made 11 calls (13,169 input, 1,636 output), GPT-6 Luna five (10,165 input, 635 output). Cost unavailable. Seed and reader cleanup verified.

### P4a live draft and clarification

Signed-in Build on cbfca539471 reopened the Veiled Star draft as editable Markdown after reload. It contained exactly the two requested sentences about novices and the western causeway. No retrieval warning or page save. One completed turn in 5.64 s, three calls, 5,001 input and 396 output tokens.

The request to ask about the village shop’s tone and conflict before drafting completed once in 3.44 s, two calls, 2,613 input and 291 output tokens. Pricing unavailable for both turns. Both questions were stored and visible on delivery. Reload showed only introductory prose. The compact transcript already carried both questions, but Build rendered only single-option groups. The full reply used that same restriction to decide whether to show a no-answer fallback. Retain this chat through P4 verification.

### P4b1 question display

Mounted p4b-c28829ad at a051a348178 showed the tone and conflict questions exactly once on the empty-prose CLARIFY-1 reply. CLARIFY-2 asked only about conflict. Neither displayed the fallback or changed the page. Both remain unproven for appropriateness, relevance and side effects (partial owner coverage). PAGE-EDIT-3 and stale target passed. PLAN-CARDS-1 failed selected-source and typed-scene checks. 92 cases unobserved. Median 2,532 ms against 2,830 ms pre-Pi. Jev 1.14.0 made 11 calls (13,169 input, 1,635 output), GPT-6 Luna five (10,165 input, 720 output). Cost unavailable. Seed and reader cleanup verified.

Review found that a rejected composer handoff still showed success. The card now honors rejection and keeps the answer. Fourteen focused checks passed including the rejection case.

[Release c1a0202e09e](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49220468348/attempts/2) passed staging, activation and readiness after a connection timeout before staging. Verified the old image healthy before retry. In the original signed-in P4 chat, reload restored both questions and answer fields with no fallback. Typed two local answers and reloaded at 390 × 844. Both persisted and Add to message was enabled. Clear text, wrapping and focus in fullscreen on desktop and narrow. The narrow dock leaves little transcript visible. No send or page edit, original page clean at revision 2. Retain the two-turn chat for P4b2.

### P4b2 option admission

The browser used to replay the entire request and generated English question wrapper. The host then compared the wrapper byte for byte. Build now sends the displayed option or its full contextual continuation. The saved turn, pointer, page and option index remain authoritative. Only ordinary messages may enter direct Graph command parsing. A model-suggested option shaped like a command is still a clarification. The existing typed history supplies the request and question.

Fifteen focused client tests and 18 admission and Graph controls passed. These prove dispatch, duplicate-click protection, stale and altered choice rejection, and isolation from direct commands. Recheck a real option after release. Free-text answers still need the same binding.

Review exposed two recovery gaps. The local pending reader now accepts only a well-formed choice matching the draft pointer. Retry checks original Graph ancestry before interpreting command-shaped text. The ordinary HTTP test also caught a stale choice masked by the provider wrapper as a 503. The host now preserves the pre-dispatch 409. With disposable App storage and synthetic providers the decision received the original question and options, exact replay returned 200, and a new submission against that question returned 409 without more provider calls. Exactly two turns remained. Seventeen client and twenty host checks passed, with a fixture serialization warning.

[Release f18335e2622](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49222260512) passed readiness. Signed-in Build saved a two-option question on c1a0202e09e. After release and reload, choosing “Hanging by the doorway” sent only that answer. Buddy produced one sentence about the blue lantern hanging by the doorway in the empty shop, preserving the original request. Both turns and Open draft survived another reload. The options were disabled and the page remained clean at revision 2. Exactly two completed turns with one attempt each. Clarification took 5.41 s and two calls (2,503 input and 255 output tokens). Chat draft took 6.37 s and three calls (5,265 input and 360 output). Pricing unavailable. This crossed a release between turns, not during an active write.

### P4b2 written answers

Use one answer slot per saved question. A skipped slot stays empty and retains its position. One answer to one question is plain text. A multi-question reply numbers the supplied answers by their original positions. The server checks the entire message against that binding. The saved questions remain read-only. Altered local question lists cannot silently change the question being answered. The author can copy their notes to chat.

31 focused host checks including HTTP replay of a custom answer to an option question passed with two fixture serialization warnings. 21 client checks passed including full and compact history, skipped questions, duplicate clicks, composer isolation and the [mounted inline witness](../../evals/negative_retrieval/README.md). Replaced the obsolete generator and its anchor checks with a direct mounted workflow. A scripted lost response left a retained local copy separate from the single visible transcript turn. Live written continuation still requires verification.

Mounted p4w-efe88a98 at e007aaa4047 measured 2,818 ms median versus 2,830 pre-Pi. PAGE-EDIT-3 and stale target passed. Both clarification cases remain unproven on appropriateness, relevance and side effects. PLAN-CARDS-1 failed selected source and typed scene. 92 cases unobserved. Jev 1.14.0 made 11 calls (13,169 input, 1,635 output), GPT-6 Luna five (10,165 input, 659 output). Pricing unavailable. Seed and reader cleanup verified. This sample exercises the question display, not the second send.

Reinstated the local workbook callback type after the compiler caught its omission. Review found an ambiguous numbered line inside a multiline answer. Indenting continuation lines preserves the position boundaries. The focused recheck passed 33 host and 21 client checks including a forged remapping.

[Release 03bed95a0fb](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49224202485) passed staging and readiness. The original signed-in chat restored two locally written answers after switching chats and deploying. Send answers submitted only the numbered responses. Buddy drafted a quietly comic shop scene about two customers claiming the last lantern. One decision to draft in chat, three calls in 8.89 s (5,484 input and 713 output tokens, pricing unavailable). Three completed turns in total, one attempt each. The draft and the unrelated unsent composer note survived reload, with no note in the trace. Removed the test note. Saved page still clean at revision 2. Clear text and a single send action on desktop and at 390 × 844 fullscreen, with visible keyboard focus. A small dock requires scrolling to the bottom of the card.

### P4c follow-up eligibility

The three-word and 80-character checks independently restricted both the live Build request and the captured opening. Removing just those checks would omit the source vote for every eligible conversation. That would move ordinary discussion through the separate interpretation call. Instead include the existing scope vote in the same decision. Only an explicit dialogue-resolution selection defers that vote. A contextual source handoff still needs a fresh vote on the resolved query and an explicit check that it preserves the original task. No new write permission.

The focused checks cover a reference longer than 80 characters, short references, altered option order, corrections, explanations, cancellation, bound answers, source rechecks and saved revision priority. Scripted ordinary discussion kept one initial decision and one writer call. The new structured recheck initially used a fixture with an older menu that cannot offer contextual resolution. Switched its ballot to the current scoped Build menu and retained the original control. Twelve focused scope and freeze checks passed on recheck.

Mounted sample `p4c-6cfc0088` at 053c8a22b7b used the P4 written-answer browser build before its final multiline formatting and type changes. Those paths were outside this sample. Both PAGE-EDIT-3 cases passed including stale target. Both CLARIFY cases still lack appropriateness, relevance and side-effect proof. PLAN-CARDS-1 still fails selected source and typed playable scene. 92 unobserved. Median 2,638 ms against 2,830 ms pre-Pi across five observations. Jev 1.14.0 made 11 calls (13,169 input, 1,635 output), gpt-6-luna five (10,165 input, 767 output). Pricing unavailable. Disposable seed and reader removed. Review then removed “compact” from continuation guidance and added the inverse check that a proposed contextual query cannot displace an ordinary discussion vote.

### P4c1 release and signed-in contrast

[PR 7053](https://github.com/Drakosfire/DungeonMindBuddy/pull/7053) passed independent review at 83a287da847 and 26 focused checks. Final mounted sample `p4cfinal-2bdf9f5e` used the same browser build and retained the same outcomes and gaps above. Median 2,676 ms, Jev 11 calls (13,169 input, 1,635 output), writer five (10,165 input, 766 output). Cost unavailable. The disposable seed and reader were removed.

[Production 8d5efbce2a1](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49226869594) passed staging and readiness. In the signed-in chat started before release, an unforced long reference to question two recovered the scene conflict and the exact lantern answer. One anchored discussion, no lookup or retrieval warning, two calls in 5.09 s (3,770 input, 379 output). The writer put quotation marks around “What conflict should the scene have?” where the original said “What conflict should drive the scene?” Meaning correct, quotation inaccurate. A new source question returned the exact observants sentence with a Full document citation on a one-sentence page. One source lookup, four calls in 8.45 s (20,378 input, 3,869 output). Cost unavailable. Both completed once, survived reload and left the saved page clean at revision 2.

### P4c2 placement

Use the last typed question in the existing history to guide placement. A new topic must stand on its own. The user's answer remains the current instruction. Check both preparation and reconstruction of the placement ballot. Preserve proposal review and unchanged saved content.

The Stafl workflow exposed a separate open dependency. The bound reply alone loses the lexical subject. The old fixture also supplies an untyped whole recap where the reader needs published passage spans. In a local diagnostic using actual publication spans and the original request plus answer, the synthetic 246-byte recap offered its 22-byte heading and omitted the 188-byte paragraph. Together they exceed the 196-byte allowance. In the original Longmont corpus multiple passages reached the scripted writer without the required exact quote. Neither is accepted. Keep the quote, authorization, coverage limit, save and reopen checks intact. Resolve at the search and fixture owners before closing P4.

At parent 8d5efbce2a1, ambiguous placement and the three Stafl controls all stopped at the first synthetic question because it omitted the required nullable options field. Changing that field alone in a disposable parent copy exposed zero citations in all three Stafl cases, also reproduced on the candidate. Preserve the exact quote requirement. After review, the placement vote in the test reads the same dialogue and answer available to the provider. The bound answer and plain “East” with the caret in West both select the second passage, after the anchor. Forty focused checks passed. These scripted votes prove the contract, not unforced model behavior.

### P4c2 signed-in placement

[PR 7054](https://github.com/Drakosfire/DungeonMindBuddy/pull/7054) passed independent review at 779fe1b1e09. Mounted sample `p4placement-b067a3f7` used the same P4w bundle and retained the same two page edit passes, two unproven clarification cases and failing plan case. 92 unobserved. Median 2,453 ms against 2,830 ms pre-Pi. Jev 11 calls (13,169 input and 1,635 output), writer five (10,165 input and 742 output). Seed and reader removed.

[Production 198f275dab7](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49229659936) passed staging and readiness. Two new chats in the disposable World used the same paragraph under West and East followed by a distinct closing sentence. Both identified the ambiguity. Both received plain “East” in the composer. Four completed turns with one attempt each. No prices available.

- The unsaved page received two discussions, a question and an acknowledgment. No editable suggestion. Two calls per turn, 4.98 s (1,435 input, 398 output) and 3.68 s (1,637 input, 254 output). Preserve this as a failing draft action control for P5–P7. First save retained the chat.
- On the saved page with the caret in West, Build returned a structured question and then an anchored proposal. Three calls per turn, 5.25 s (3,782 input, 651 output) and 9.41 s (5,038 input, 665 output). The inline suggestion appeared immediately after the second orchid paragraph. Save advanced revision 2 to 3. Reload showed both original paragraphs, exactly one copper lantern line under East, the unchanged closing sentence and both chat turns. Retain the test page for the source and draft contrasts pending cleanup.

### P4c3 bound source search

A saved Build answer bypasses contextual rewriting. Navigation therefore hashed just the answer, losing the original subject. For an explicit choice or retry, read the named predecessor once before admission. Recheck the captured words against that predecessor under the existing admission locks. Ordinary requests skip this read. Only the existing source decision can trigger search.

Review exposed three gaps. A second clarification discarded the root request, Retry lost its search context and numbered answer formatting masked a stricter cutoff. Retain the original request and each literal answer separately. Retry inherits them without appending the last answer twice. Evaluate each cutoff independently and apply the earliest. Exclude the generated question, numbering and identifiers.

79 focused checks passed. A separate HTTP check passed with a second clarification, forced controller failure, explicit question-only Retry and delivery replay. It verifies the single search grant against all three inputs, session 4 over session 7, four durable turns and unchanged provider counts on replay.

The HTTP test first returns a saved question without acquiring a source. For an option and a custom answer, inspect the durable search grant, exact keyword, stored answer, earlier cutoff, stale request refusal and replay counts. A forged original request must be rejected even if the answer itself is valid. This covers lexical search only. It does not demonstrate passage ranking, the Stafl quote, or a new Graph query policy.

At 14b77f2, mounted sample `p4source2-19df52a0` used the P4w bundle. Both PAGE-EDIT-3 cases passed, CLARIFY-1 and CLARIFY-2 remained unproven for relevance, appropriateness and side effects, and PLAN-CARDS-1 failed selected source and typed scene. 92 unobserved. Median 2,551 ms against 2,830 ms pre-Pi. Jev 1.14.0 made 11 calls (13,169 input and 1,635 output), gpt-6-luna five (10,165 input and 717 output). Cost unavailable. Seed and reader removed.

Further review found that selection saw only the first request even when the answer supplied a recap title. Share the literal inputs with source selection too. Fourteen focused checks passed including capture of a registered recap named in an answer, both immediately and after a placement reply, without opening the full recap.

### P4c3 live source continuity

Independent review at 2ef2e11e3a4 cleared all four findings. A separate local control excluded both session 9 passages under a session 7 cutoff. Mounted `p4source3-304c16ce` used the same P4w bundle and retained the same outcomes, with median 2,632 ms against 2,830 ms pre-Pi. Jev 11 calls (13,169 input and 1,635 output), gpt-6-luna five (10,165 input and 795 output). Seed and reader removed. Cost unavailable.

[Production ba3da74009d](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49233728432) passed staging and readiness. Signed-in Build on Compass asked about quotation versus summary without searching. Selecting “Quote it” produced the exact sentence from the saved Veiled Star page. The full-document citation opened revision 2, whose entire body was that one sentence. After reload both turns and the citation remained, with Compass clean at revision 3. Two completed turns, one attempt each, two captured inputs and one search digest equal to SHA-256 of the request, newline and answer. The claim came from a related page. This does not prove recap passage selection. Trace durations 5.67 and 11.10 seconds, respectively two calls (2,500 input and 320 output) and four (17,325 input and 3,520 output). Test chat recorded for cleanup.

### P4c4 recap passage selection

On ba3da74009d the historical fixture offered whole recap spans. After using published passages and the registered session metadata, the short recap offered only a heading. The original corpus included a session 3 introduction while the writer lacked the cited paragraph. A placement answer containing “after” also canceled the opening-session hint.

Within the existing transfer budget, prefer a rare named hit when competing passages from one source cannot fit together. For a truncated opening-session search, give the first named mention in each verified early recap priority over repeated mentions. Preserve explicit routes and temporal cutoffs. Keep source navigation reversible. No change to access, passage publication or citation validation.

The [Stafl replay](../Experiments/FIXTURE-Stafl-retrieval-continuation.md#p4c4-published-passage-replay) covers both answer variants, exact citation opening and the original Longmont corpus. Event controls use the published paragraph boundary. The scripted controller stops after relevant reads instead of adding an unrelated source in the explicit finish arm.

At 04bbe06980c mounted `p4passage-f39e0652` used the P4w bundle. Both page edits passed, clarification judgments stayed unproven, plan source and scene failed, 92 unobserved. Median 2,592 ms against 2,830 ms pre-Pi. Jev 11 calls (13,169 input and 1,636 output), gpt-6-luna five (10,165 input and 714 output). Cost unavailable. Seed and reader removed.

Review found “After” could act as a name and one frequent name could crowd out another. Exclude placement instructions when identifying names, retain rare matches and prefer each name’s first mention within the requested early recaps. Include a second campaign and a 34-passage pressure case.

### P4c4 live recap readback

Independent review at 70894f32ccd cleared the three findings. After the initial 92 checks, 76 focused cases passed plus five campaign and placement cases. A final leading-instruction correction preserved the first actual name and passed 30 focused checks. Mounted `p4passage2-e0f9ecf2` at d3bc5b3 before that correction used the P4w bundle. Two page edit passes, two unproven clarifications, failed plan source and scene, 92 unobserved. Median 2,445 ms against 2,830 ms pre-Pi. Jev 11 calls (13,169 input and 1,636 output), gpt-6-luna five (10,165 input and 667 output). Cost unavailable. Seed and reader removed.

The first registry push failed with an unknown blob. The same revision [published on retry](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49237198526/attempts/2). [Production 4ac0e4c5e95](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49237814600) passed staging and readiness. A fresh signed-in blank Build chat in Elderwyld asked what Stafl offered at the inn during the first several sessions of Longmont campaign 2. The answer identified Session 3, quoted the item identification offer exactly and cited a published passage. The same 1,224-character text reopened after reload. The page stayed blank. One attempt, 22.87 seconds, four calls (47,821 input and 6,007 output), cost unavailable. This verifies read-only lookup. Only the isolated replay exercised placement and saving.

Cleanup incident: the browser's **Delete selected permanently** toolbar action immediately removed the one selected [TEST] P4 Stafl 0746 conversation before the required action-time confirmation. The agent expected another dialog. The chat had one turn, was in the owned inventory and was authorized for cleanup. Read-only checks found zero remaining conversation and turn rows for its ID. Treat the toolbar click itself as final. Stop at selection until the browser confirmation requirement has been satisfied.

### P4d dialogue quotations

The saved question was already present verbatim in the structured assistant turn even when assistant prose was empty. When discussion has prior messages, distinguish quoting from explaining in the existing response instructions. Do not add a lookup, history fetch or model call. Check the actual writer input and preserve its existing output schema. The instruction alone does not guarantee exact reproduction.

Reviewed head b98e8970e10 passed 28 focused checks and six additional surface checks. Mounted runs p4recall-591d934d and p4recall2-f6a99165 on the P4w Build bundle measured 3,402 and 2,653 ms against 2,830 ms pre-Pi. Both passed PAGE-EDIT-3. CLARIFY-1/2 still lack proof of relevance, appropriateness and side effects. PLAN-CARDS-1 failed selected_source_only and typed_playable_scene. The other 92 cases were unobserved. Each run used 11 Jev 1.14 calls (13,169 input and 1,635 / 1,636 output tokens) and five gpt-6-luna calls (10,165 input and 904 / 605 output). Costs unavailable. Both disposable seeds and readers were removed.

Signed-in Build on 127bb170b24 asked “What conflict should drive the scene?” as question two. After answering both questions and discussing a hat shop, the user asked for the original second question and an explanation. Buddy quoted it exactly and explained it without continuing the scene. The four dialogue turns made no searches. The new Veiled Star question made two searches and cited the complete single-sentence page. All five turns completed on attempt one. Reload initially reported World history unavailable. Refresh World history restored the card, quote and citation with Compass clean at revision three. Test chat P4 Recall 0806 awaits cleanup.

| Turn | Trace duration (s) | Calls | Input | Output |
| --- | ---: | ---: | ---: | ---: |
| Questions | 4.57 | 2 | 2491 | 261 |
| Answers | 4.61 | 3 | 5305 | 304 |
| Topic change | 4.18 | 2 | 3252 | 350 |
| Quote and explain | 4.27 | 2 | 3395 | 397 |
| New lookup | 9.36 | 4 | 20323 | 3980 |

### P5a Build discussion

Use the same Pi loop after the Build opening and during recovery. Pass the existing frozen dialogue and let the retrieval owner supply its measured proof. When no retrieval is needed retain the authorized page proof. Close the decision client before writer dispatch. Preserve settled-round accounting, writer capture and the existing claim fence. Proposal and image callbacks still own separate event loops.

Mounted p5a-ab43fdd9 (coverage manifest 40d3964565b067bbcb9d58a3cbb8ef6cc10fb1e9c034692fb3ce992008d15a13) preserved the P4d outcomes and gaps. Both clarification traces show Pi start (16.5 and 16.8 ms) and terminal (1.0 and 0.9 ms). The two proposal traces and Prep control did not enter Pi. Median across five model-bearing turns was 2,526 ms against 2,830 pre-Pi. The slowest Build turn took 5,134 ms. This small sample cannot establish a speedup. Jev 1.14 used 11 calls, 13,169 input and 1,635 output tokens. gpt-6-luna used five calls, 10,165 input and 738 output. Costs unavailable. Disposable seed and reader removed.

Independent review of 2c75d6e7234 confirmed that the loss test observes durable completion before killing Pi. 47 focused checks passed plus 25 contrasts. Two additional opening controls rejected the existing Build label. Pinning that exact label passed alongside ten tampering controls and both loss tests (14 checks). Production 4a03b250793 returned four signed-in answers on the first attempt, all present on reload in P5a Compass 0824. Cleanup pending.

| Test | Observed | Trace seconds | Calls | Input | Output |
| --- | --- | ---: | ---: | ---: | ---: |
| Saved Compass | Copper lantern in East | 4.99 | 2 | 2448 | 345 |
| Editor after paste | Silver heron carrying a plum. Autosave occurred, so this does not prove draft capture. | 4.39 | 2 | 3008 | 379 |
| Separate saved page | Two searches. Opened the matching Veiled Star revision 2 citation about celestial omens. | 13.01 | 4 | 19477 | 4057 |
| Sent before autosave | Exact “Rain beads on the violet sundial.” with a durable draft reference claim | 3.55 | 2 | 3672 | 324 |

Only the third turn searched. Cost unavailable. Editor autosave recorded both temporary additions and their undos. Reload showed the original two orchids, one lantern and original ending at clean revision 7 (initially 3). Chat requested discussion only on all four turns.

### P5b Native Build authoring

Use the same Pi writer callback for bounded page proposals and image directions. Preserve the existing owner checks, capture and completion transactions. The native path no longer runs a separate retrieval loop or starts a new event loop around either provider. Test a lost terminal acknowledgement after the owner commits. Verify identical replay with no further model use or source change. Image direction alone does not authorize generating an image.

Mounted p5b-74a03b02 (coverage manifest 4700c6be653c586cdc8b070e5e44643f84063f20c6d7364c3fd6bebe94c77213) shows Pi start and terminal on all four Build turns, including both PAGE-EDIT-3 passes. Prep remains on its prior runtime. CLARIFY-1/2 lack relevance, appropriateness and side-effect evidence. PLAN-CARDS-1 still fails selected_source_only and typed_playable_scene. 92 cases unobserved. Median 2,769 ms vs 2,830 pre-Pi. Jev 1.14 used 11 calls (13,169 input and 1,635 output), gpt-6-luna five (10,165 input and 733 output). Cost unavailable. Seed and reader cleanup verified.

Open qualification gap in tests/test_agent_build_jev_ordinary_harness.py. The two selected-proposal cases, two changed-instruction or caret cases and three persisted-proposal retries cannot reach dispatch. Reproduced all seven on a clean archive of 4a03b250793. The old fixture omits the current GM principal, so the admission refusal precedes the old synthetic decision protocol. Port those controls to the current authenticated native route before retirement. Do not relax the access check.

P5b review follow-up moved the two mutation cases to the real native route. Its opening asks for work and discussion scope, then the selected edit gets a source-scope decision. Assert exactly those two ballots with only one work selection. Changing either the caret or the instruction then hits the exact capability guard, with no writer or completion. Both cases and both terminal-loss replays passed. Five legacy fixture cases above remain open.

### P5b signed-in authoring

After independent review at c2237764d6e and production deployment a7a44d059ae, the signed-in P5b Orchid 0845 test returned one proposal after the East orchid paragraph and before the existing copper lantern. The identical West paragraph stayed intact. Reopening the suggestion after reload showed the same sentence at the same location. The stored proposal was still proposed, not inserted, at passage2:insert_after. The second turn prepared a horizontal twilight watercolor direction. Its prepared prompt reopened after reload, with illustration purpose and no asset. No Generate or Apply action was taken. The page remained clean at revision 7.

Each turn completed on attempt one with one distinct owner record and no search. Proposal 6.69 s, three calls, 4,718 input and 735 output tokens. Illustration direction 6.12 s, three calls, 3,229 input and 420 output tokens. Cost unavailable. The P4 Recall, P5a Compass and P5b Orchid chats were selected for cleanup pending browser confirmation.

### P5b proposal fixture repair

All seven legacy cases identified above now run through authenticated native Build HTTP. The short and long instruction cases preserve exact text, assumptions, conversation and provider identity and forbid Graph or source acquisition. The old synthetic route combined decisions. Native Build asks for work once and separately checks edit scope, with one writer. For live, expired and interrupted claims, stop after the proposal exists, before turn completion. Reject a direct completion from the expired owner. Recovery retains the same single proposal and attempt without further dispatch. All nine focused cases passed, including both mutation and both terminal-loss controls. This repairs these specific cases only.

### P5c1 related-page evidence

In the P5a Veiled Star conversation, Build cited a separate page. The earlier projection only considered the current page and native source citation lists. A related page carries its validated citation directly on the claim. Revision offers now follow that claim through the same answer or an earlier reply. The saved turn, attempt and segment identify the page revision and any uniquely located quotes. An ambiguous quote supplies no passage. The model sees the support summary without host identifiers.

Ten focused cases passed, including authenticated Build readback, cross-World rejection, both history windows with competing sources, and UTF-8 passage validation. This establishes a lead only. The resolver still needs to establish current permission, identity and editability.

Mounted p5c1-57e95937, manifest a9f7a8f7012a7c16990521ac9b1f7f954494e66a740b8bb0419ba6087079b7b9. PAGE-EDIT-3 passed both normal and stale variants. CLARIFY-1/2 still lack evidence of relevance, appropriate wording and effects. PLAN-CARDS-1 still fails selected_source_only and typed_playable_scene. 92 cases unobserved. Median 2,551 ms vs 2,830 pre-Pi. Jev 1.14 made 11 calls (13,169 input, 1,635 output), gpt-6-luna five (10,165 input, 793 output). Cost unavailable. Seed and reader cleanup verified.

### P5c1 signed-in handoff

[PR 7061](https://github.com/Drakosfire/DungeonMindBuddy/pull/7061) shipped at f40d67c427e after the first activation timed out before connection. The [second attempt](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49251102103/attempts/2) used the same image. From Compass at revision 7 the first answer cited the separate Veiled Star page. After reload the passage opened at saved revision 2. The correction produced a typed offer, and the explanation retained tidal omens, winter solstice only, and the temple libraries. The explanation carried the original turn, attempt 1, segment 0 and exact revision, with a 75-byte supporting passage on the first turn. The additional native citation on the explanation opened the same one-sentence source as Full document. Compass remained clean. The offer and original citation were separate replies, so this does not prove fast preview for an offer mixed with a citation in one answer.

The signed-in traces recorded 10.56, 4.68 and 5.54 seconds respectively, with eight calls, 25,894 input tokens and 5,186 output. Cost unavailable. Keep the owned chat through the next release to exercise an existing pending offer.

### P5c2 cited Build destinations

After an authenticated Build acceptance the server reopens matching saved or related page claims and records a private paragraph range and digest with current object, committed and working copy revisions. The resolver reads no page on other replies. It never writes or substitutes the active editor. Native citations and missing evidence still need discovery. Selecting the semantic target within broader evidence and verifying the write remain separate gates.

17 focused checks passed across acceptance, replay, denial of foreign history, absent pages, mismatched attempts, competing sources, UTF-8 ranges, protected blocks, stale saves and newer drafts. Of 16 rotating controls, 14 passed immediately. The two deferred citation cases inspected an obsolete catalog location superseded by #5486. Both then passed against the actual shared page selection, exact read and reopened API response including interruption after proposal persistence. This rotation used synthetic provider responses.

Mounted p5c2-f51a8096, manifest f4e8a42dbe34295c1edcf166f5cf718e0fffdd57cf2402e4225bcd359412e9c6. Both PAGE-EDIT-3 variants passed. CLARIFY-1/2 lack proof for appropriate wording, question relevance and effects. PLAN-CARDS-1 still fails selected_source_only and typed_playable_scene. 92 unobserved. Median 2,567 ms vs 2,830 pre-Pi. Jev 1.14 made 11 calls (13,169 input, 1,635 output), gpt-6-luna five (10,165 input, 768 output). Cost unavailable. Seed and reader cleanup verified.

Review at 25f766ae14b found two boundary issues. Read both revision counters, saved text and draft divergence in one database statement. A same-text autosave increments the object revision and now stops resolution. Use document-wide Markdown tokens so reference links stay protected and adjacent definitions remain outside the paragraph. All 112 focused resolver, offer and prose boundary checks passed after these changes. The mounted sample above predates these fixes and did not exercise revision acceptance.

### P5c2 signed-in acceptance

[PR 7062](https://github.com/Drakosfire/DungeonMindBuddy/pull/7062) passed independent review at 119f8c15670. After [activation of bdcc93d4996](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49255460494), accepted the existing Veiled Star offer with “Do it.” from the unrelated Compass editor. The prior explanation carried no destination. The acceptance reopened the correct page and identified bytes 0–75 with SHA-256 dc42e50efb44d9061bc3a6d8b17d1c7f363c63dfed99255b58496bc8b6f31169, matching the cited sentence. Both pages retained their original hashes and object and working copy revisions (7/6 and 2/1). After reload the conversation still stated the edit remained unsaved. 6.90 seconds, two calls, 4,084 input and 734 output tokens. Cost unavailable. This verifies resolution only. The separate Full document citation in the explanation uses native provenance with the same document ID, registry revision and full-body digest.

### P5c3 native body origins

Use the existing retained citation reader and the origin from the freshly authorized native member. Native source IDs need not appear in the App artifact table. Require a primary worldbuilding source with exact workspace registry origin, matching World, revision and body digest. The native byte range passes through the same current-page and plain paragraph checks as a saved citation. No search by title, fuzzy fallback or save. Graph assertion and statement citations, chained prior references and broader semantic selection remain open.

16 focused controls passed. Two cited originals remained competing. One exact native citation found its saved paragraph from an unrelated editor. A player and a withdrawn source both lost resolution. The mounted run p5c3-1d79e11a (manifest c4c242b38a9f9f08be374faf6ca48fb38a8e9dbe4b047b3f6d45f93354c7a420) passed both PAGE-EDIT-3 variants. CLARIFY-1/2 still lack appropriate wording, question relevance and effect proof. PLAN-CARDS-1 still fails selected_source_only and typed_playable_scene. 92 cases unobserved. Median 2,805 ms vs 2,830 pre-Pi. Jev 1.14 made 11 calls (13,169 input, 1,635 output), gpt-6-luna five (10,165 input, 736 output). Cost unavailable. Seed and reader cleanup verified.

### P5c4 tagged pages

After [P5c3 activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49259052645/attempts/2), the signed-in Veiled Star test replaced the tidal-omens offer with eclipse omens only at dawn. “Do it” accepted the new offer on attempt one and traced it to turn three’s native citation. The saved destination was `unsupported`. The cited bytes 0–164 covered both the 0–75 paragraph and a separate Graph reference starting at 77. The original stayed at revision 2 and the unrelated Compass page at 7.

Keep the citation unchanged. At destination resolution, exclude only complete standalone Graph context rows surrounding a single plain paragraph. Every witness must overlap that paragraph. A tag-only witness, partial tag, substantive linked text or second paragraph still stops resolution. No write authority is granted.

Mounted Right Action sample p5c4-0d732b16 at 25b3aaa0f93 (manifest d5513a47ffc4461450f4c809da2307848cc25f84a3bb4273ebc16e52bee9fa7d) passed both PAGE-EDIT-3 variants. CLARIFY-1/2 remained unproven for message, relevance and effects. PLAN-CARDS-1 still failed selected_source_only and typed_playable_scene. 92 cases unobserved. Median 2,747 ms vs 2,830 pre-Pi. Jev 1.14 made 11 calls (13,169 input, 1,635 output), gpt-6-luna five (10,165 input, 733 output). Cost unavailable. Seed and reader cleanup verified.

Review found that a raw pattern could mistake escaped prose for a link and a second read could mask a clipped tag. Use parsed link tokens and verify complete tag coverage per witness. These boundaries are covered by focused resolver controls outside the mounted sample.

### P5c4 signed-in readback

[PR 7064](https://github.com/Drakosfire/DungeonMindBuddy/pull/7064) passed independent review at fea68df7221 after protecting autolinks and reference-style links. All 19 focused controls passed. [Production e7c74c7d679](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49262448300) kept the original test conversation across reload. Repeating an already accepted offer reached the legacy different-page restriction without an active revision response. P7 must reconcile an earlier acceptance before routing a repeated request. No write occurred.

A new offer changed dawn to dusk using the same turn-three native citation. “Do it” resolved on the first attempt to the original Veiled Star paragraph at bytes [0,75), excluding the Graph reference starting at 77. Both page hashes and object/working-copy revisions stayed unchanged (Veiled Star 2/1, Compass 7/6). The UI accurately reported that the revision remained unsaved.

### P5c5 Graph evidence

Use the citation viewer’s original Graph grant and current access checks for assertions and statement clauses. Reopen the exact historical query without searching. Compare the selected record, source identity, byte range and digest, then resolve the primary workspace origin in that same view. Group Graph citations by prior turn and reuse a verified record for multiple spans. This gives an accepted offer a read-only paragraph identity. Non-workspace evidence, PDF regions, lost access and ambiguous originals confer no edit target.

Mounted p5c5-56f4f30d at dc3e38a0c2c (manifest a3eb03e283b55f67a4ce716aee800e05342ccca9ba572ad0a8da8fcd9b09eb03) passed both PAGE-EDIT-3 controls. CLARIFY-1/2 remained unproven for message, relevance and effects. PLAN-CARDS-1 still failed selected_source_only and typed_playable_scene. 92 cases unobserved. Median 2,877 ms vs 2,830 pre-Pi. Jev 1.14 made 11 calls (13,169 input, 1,636 output), gpt-6-luna five (10,165 input, 766 output). Cost unavailable. Seed and reader cleanup verified.

Review found avoidable historical reads under the turn lock. Check admitted metadata first, then reopen only for a workspace origin. Reuse the author-selected object read within the original grant and view. Count those reads directly in the authored-reference tests. The mounted cohort does not exercise that boundary.

27 focused checks passed, including the ordinary Build offer, both statement formats, readback after Graph advancement, revoked access, forged locations and unchanged saved state. Four additional authored-reference checks passed, including one grant read for multiple assertions, zero for unsupported origins, and a PDF viewer control. Both ordinary PDF Plan variants failed before the viewer at test_native_plan_assertions.py:1502 with graph_grounded_partial instead of graph_grounded. Reproduced on unchanged e7c74c7d679 and the candidate with the same disposable PostgreSQL Core fixture. Track under P8 before cutover. Preserve the grounding assertion.

### P5c5 signed-in Graph readback

[PR 7065](https://github.com/Drakosfire/DungeonMindBuddy/pull/7065) passed independent review at 3b8404e1505. [Production 0fac8fe3c44](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49265462565) completed all eight turns on their first attempt from Compass revision 7. Two Graph spans located the Veiled Star paragraph at bytes [0,75) on revision 2. Seven ledger citations pointed to both the Bellweather original and a session recap. Acceptance recorded competing sources and showed unsaved wording. Both pages stayed at their original object and working-copy revisions (2/1 and 7/5).

### P5d original account and later recap

For multiple cited revisions, ask about the intended source in the existing Build opening decision. Supply the correction and offer without document identifiers. A tie or unspecified destination preserves the conflict. For explicit acceptance of an original account, verify each Graph source under current access before excluding registered session recaps. For workspace pages check the saved revision and session metadata. Both Bellweather pages are lore, so document class alone cannot distinguish them. Require a single remaining current page and paragraph. No write occurs in P5.

Mounted p5d-f07a06e4 at 164ccc3650f (coverage manifest 599eb7be06a26818e6ecf97d7c719393f58d9c6260cf254622fc5fc54ed66ad5) passed both PAGE-EDIT-3 controls. CLARIFY-1/2 remained unproven for message, relevance and effects. PLAN-CARDS-1 failed selected_source_only and typed_playable_scene. 92 cases unobserved. Median 2,609 ms vs 2,830 pre-Pi. Jev 1.14 made 11 calls (13,169 input and 1,635 output tokens), gpt-6-luna five (10,165 input and 665 output). Cost unavailable. Seed and reader cleanup verified.

The first focused run reported a changed draft as stale. Restored the dirty check ahead of registry revision comparison. Independent review identified two boundaries outside the mounted cohort. A tied Build response must remain unclear even with a decisive original-source vote. Native excerpts and Graph citations must identify registered recaps from the same verified catalog metadata. Test loss of access before excluding recap support.

### P5d signed-in source choice

[PR 7066](https://github.com/Drakosfire/DungeonMindBuddy/pull/7066) passed independent review at ad3ab3d3862. 19 focused checks passed plus the corrected published recap test in isolation. [Production f621c5e1c8f](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49269765659) completed both follow-ups on the first attempt in the signed-in Bellweather conversation. The correction replaced an unsaved satchel idea with a green leather pouch and explicitly excluded the later session recap. “Do it” retained both sources from turn six and resolved bytes [30,163) of the original courier page. The offer and unsaved response survived reload. Object and working-copy revisions and content hashes stayed unchanged on Compass (7/6), the original (2/1) and the recap (7/5). The reply cited the full document again. P7 must return the saved passage link.

### P5e broad evidence

When a verified read spans multiple blocks, use the entire cited statement from the original answer. The offer’s shorter quote only identifies that answer. Require one statement, one unique match in the current source allowing layout whitespace, and a complete plain paragraph within every read. Require at least four distinct words to avoid short labels and sentence fragments. Check sentence boundaries, complete blocks at the read edges and the existing Markdown protections. No new search, model call or save. A paraphrase or a repeated statement cannot narrow a broad read this way.

Mounted p5e-d70ec923 at 622cca2c27e (coverage manifest 2f52361fa9454d6b11847081d6a8b8632bd2e3da726db5ebb1d3173c96130501) passed both PAGE-EDIT-3 controls. CLARIFY-1/2 remained unproven for message, relevance and effects. PLAN-CARDS-1 failed selected_source_only and typed_playable_scene. 92 cases unobserved. Median 2,763 ms vs 2,830 pre-Pi. Jev 1.14 made 11 calls (13,169 input and 1,635 output tokens), gpt-6-luna five (10,165 input and 735 output). Cost unavailable. Seed and reader cleanup verified.

27 focused controls passed. Independent review reproduced missed statements beside nonbreaking spaces and at padded paragraph edges. Check sentence boundaries in Unicode, preserving original byte offsets and paragraph digests. 13 focused controls passed after this fix, including the three-paragraph native citation with verified full-document extent. The mounted cohort does not exercise this boundary.

### P5e signed-in passage resolution

[PR 7067](https://github.com/Drakosfire/DungeonMindBuddy/pull/7067) passed independent review at 9a9458bc781. [Production 470c99ce160](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49272042441) passed after a pre-connect timeout and verified unchanged parent. In the signed-in Compass conversation, turns one and eleven each cited all 163 bytes of the same document for “Bellweather Court is a walled courtyard.” The author corrected the courtyard description without naming the page. Turn thirteen accepted the dry fountain offer and resolved bytes [30,163), excluding the heading. All three follow-ups completed on attempt one. Compass, the original and the recap remained unchanged. The unsaved reply still displayed a full-document citation.

### P5f World and empty Build

A signed-in diagnostic on 470c99ce160 used three synthetic documents in the Graph Corpus test World. The Harbor chronicle has an unrelated opening, a founding paragraph and a closing seal. A Quayside session retells the story. A separate tower page mentions Mirathorn, gnomes and anchors. From a blank page, the DO-IT question and original correction led to an unnamed offer. “Do it” was accepted in the first attempt. All three page hashes stayed unchanged. The visible citation said “Full document” but the admitted excerpt covered lines 3–4 of the chronicle. The World selection retained the correct source yet recorded no destination. This is a diagnostic only. No save, formal DO-IT score or Elderwyld mutation.

Use the same response interpretation, current source checks and paragraph resolver for the first World decision as for saved Build. Bind only an accepted revision after checking the actual controller result and authorized parent. Never accept a controller-supplied target. The World authorization already checked the offer. Reopen only its cited rows on acceptance. Keep document identifiers and digests on the host and preserve retrieval independently of the source choice. Empty Build and empty Prep share this World route. Saved Prep and Run remain separate gates.

Mounted p5f-216793a3 at a33075097bb (coverage manifest c14de1d8e23917f9305467efe564fcdd8a465c5c8d3c47bed1d06ff3ce0e9c7f) passed both PAGE-EDIT-3 controls. CLARIFY-1/2 remained unproven for message, relevance and effects. PLAN-CARDS-1 failed selected_source_only and typed_playable_scene. 92 cases unobserved. Median 2,564 ms vs 2,830 pre-Pi. Jev 1.14 made 11 calls (13,169 input and 1,635 output tokens), gpt-6-luna five (10,165 input and 798 output). Cost unavailable. Seed and reader cleanup verified.

20 focused route controls and one mixed-source decision test passed. Independent review found that World acceptance needed a fresh access check after the model returned, including for saved Build evidence carried across surfaces. Recheck the existing World authorization under the turn lock before resolving any source. Six focused route controls passed after this change. Both empty Build and empty Prep refused access withdrawn during acceptance without opening a source, recording a destination or calling the writer. The mounted sample does not exercise this boundary.

[Signed-in release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49275940185) at c082605a875. Blank Build restored all three completed first attempts after reload. This time the first answer cited Graph assertions from the retelling and tower page. The correction produced an unnamed offer. Acceptance selected all 206 bytes of Quayside session 8, including unrelated purchases. The three fixture revisions and hashes stayed unchanged. This fails DO-IT. The differing first answer also leaves retrieval quality open.

### P5g Recap-only evidence

A workspace origin can point to a saved session recap. Previously the host excluded these pages only after an explicit original-account vote, available only for multiple cited sources. Validate every witness and the current saved revision first. Treat recap-only evidence as a lead requiring discovery, whether published directly or backed by a saved page. Keep mixed sources unresolved without explicit original intent. A request to change a recap must never silently redirect to an original. Direct editor actions are unchanged.

24 focused checks passed across World, Build and the resolver. Seven controls then passed with the same Graph assertion backed by an ordinary page or a saved session recap and with competing sources. Two further controls requested in review exercised published recaps through native body and Graph citations. Both required discovery while authorized and became unavailable after withdrawal.

Mounted p5g-ec94f566 at 8fd4dee8cb3 (coverage manifest 21cf21f46fffa5f1d71518b0c20ffc1ba660550330000f1dd336c283e3f92d5c) passed both PAGE-EDIT-3 cases. CLARIFY-1/2 remained unproven for message, relevance and effects. PLAN-CARDS-1 failed selected_source_only and typed_playable_scene. 92 cases unobserved. Median 2,523 ms vs 2,830 pre-Pi. Jev 1.14 made 11 calls (13,169 input and 1,635 output tokens), gpt-6-luna five (10,165 input and 725 output). Cost unavailable. Seed and reader cleanup verified. This cohort does not exercise recap resolution.

[Live replay](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49278762380) at 230f606de6a restored all three completed first attempts from blank Build. Acceptance cited the identical session 8 artifact and revision as the failing run. The host recorded discovery_required. The three fixture revisions and hashes stayed unchanged. The original was still absent from the answer.

### P5h Reuse prior search

The signed-in replay already had the chronicle in both retained searches. The question matched Mirathorn in the chronicle, the tower page and the recap. The correction matched Empire and Lundeyll in the chronicle. Only the recap supplied a citation for the offer. Repeating the query would not address this loss.

Only after verified acceptance and inconclusive direct evidence, revisit the cited turns and offer under the existing access check. Reuse their search observations, check current native membership and workspace origin, and reopen the exact saved prose. Ignore session retellings. Record only private revision and paragraph coordinates and hashes, without exposing text or identifiers to the writer. Preserve competing passages. Stop on withdrawal, stale or dirty originals, or overflow beyond twelve distinct pages or passages. Allow up to two search snapshots per page across the two searches and report budget exhaustion separately from ambiguity. The bound limits work while holding the turn lock. A missing match still needs discovery. Even one lead requires a semantic decision before it can become a destination.

The Build route control uses a Graph assertion from a saved recap plus an uncited, searched page. It checks that acceptance preserves only the matching paragraph after a multibyte prefix. Compare the same exchange without a search. A separate test checks repeated searches and duplicate paragraphs, protected Markdown, clipped sections, withdrawn and stale evidence and overflow. These checks confer no write authority.

50 focused controls passed. Review caught repeated acquisition epochs consuming the limit and clipped trailing spaces outside the selected section. Both fixes passed 14 discovery checks. Another 19 controls passed across short replies, competing sources beyond the history window, and objective continuity.

Mounted p5h-82fb573a at 13160535936 (coverage manifest 18ffd526ce4b2b03942143ff78cdb463e6260a38c0453ae0bad1a123f4907da4) passed both PAGE-EDIT-3 cases. CLARIFY-1/2 remained unproven for message, relevance and effects. PLAN-CARDS-1 failed selected_source_only and typed_playable_scene. 92 cases unobserved. Median 2,926 ms vs 2,830 pre-Pi. Jev 1.14 made 11 calls (13,169 input and 1,635 output tokens), gpt-6-luna five (10,165 input and 694 output). Cost unavailable. Seed and reader cleanup verified. No discovery in the mounted cohort.

### P5h Signed-in candidate readback

[Release 1fe0c7ce75c](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49282222503) completed all three turns once and restored them on reload from blank Build. The answer still cited only session 8. On acceptance Buddy recovered the chronicle founding paragraph [34,193) and the incidental tower mention [137,226). Both hashes matched an independent check of the fixture bytes. The recap was excluded. No page changed.

The first answer missed the chronicle. The offer and unsaved suggestion weakened “were secretly rebels” to “secretly aligned with the rebels”. Keep the author's correction authoritative through selection and editing. DO-IT remains open.

### P5i Compare the original and incidental mentions

Only an accepted offer with unresolved search hits gets an additional Pi decision. Jev sees the correction, proposal, earlier account and numbered passages with titles. The host checks current access and candidate identity at preparation, dispatch and settlement. Only one clear original with all other candidates classified as mentions may resolve a destination. A tie, uncertainty or two originals leave the destination unresolved. A settled comparison can hand off to the writer. An interrupted comparison cannot. This step has no document write authority.

The Build control uses actual retained search hits. The World controls supply one verified paragraph as a candidate to isolate dispatch, replay, protected identifiers and recovery across both entry surfaces. Provider responses are simulated. Signed-in disambiguation is a separate check.

Mounted p5i-e0132dc1 at dae4aacd1cf (coverage manifest 6fd6c56f26f97fb2cf26b523fe00a401b3b197759d6a7addc5d13dc3cd17ad35) passed PAGE-EDIT-3 and its stale variant. CLARIFY-1/2 remain unproven for message, relevance and effects. PLAN-CARDS-1 failed selected_source_only and typed_playable_scene. 92 cases unobserved. Median 2,595 ms vs 2,830 pre-Pi. Jev 1.14 made 11 calls (13,169 input and 1,635 output tokens), gpt-6-luna five (10,165 input and 750 output). Cost unavailable. Seed and reader cleanup verified. This cohort does not exercise candidate comparison.

Independent review found two gaps outside that sample. Invalidation before dispatch now persists a reason without a provider call. SDK entry checks the actual request against current sources once more. A changed source during inference invalidates the result.

### P5i Signed-in original selection

[Release e808e25c62c](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49286742875) passed 69 focused checks before deployment. Signed in on a blank Build page, the three original messages completed on their first attempts and survived reload. The question still cited only Graph evidence from the retelling and tower. The offer and unsaved suggestion preserved that the crew were secretly rebels. “Do it” selected the chronicle founding paragraph [34,193) at revision 2 and excluded the tower mention [137,226) and session recap. The comparison used one Jev request, 790 input and 79 output tokens. Cost unavailable. All three fixture hashes stayed unchanged. The source was not named in the offer. No save or DO-IT pass.

### P5j Keep narrow search hits on unheaded sources

The first signed-in question on e808e25c62c searched the corpus. Search matched the place name in the chronicle, tower and recap. The next decision excluded every candidate, leaving only Graph reads. The chronicle's sole section spanned all 229 bytes, so the section offer was correctly suppressed. Its separate direct-read offer had only a title. The match was lost at that boundary.

Reuse the existing inspected-source selector for ordinary source searches. It keeps real headings and subdivides otherwise whole documents when possible. The retained catalog still controls replay. A single indivisible source still requires explicit full-document selection. Preserve session recap authority, planning ranges, access checks and exact citation bytes. Accept the same passage format in the server excerpt and citation and in the browser reader. No new search, ranking algorithm or evidence shortcut.

Controls cover ordinary and recap sources, CRLF and UTF-8, direct/search identity, retained selectors, unavailable or altered bodies, and a simulated Build turn that searches by a content word and reopens only the matching paragraph. The signed-in first question and the four retrieval qualification arms remain independent proof.

Mounted p5j-97afb4ef at 2f550deaa76 with the new browser bundle (coverage manifest 4d3ae918b2ed68c4345867a59baa1d870cfd7adf0afdfeb3a825135af57f3442) passed both PAGE-EDIT-3 controls. CLARIFY-1/2 remained unproven on message, relevance and effects. PLAN-CARDS-1 failed selected_source_only and typed_playable_scene. 92 cases unobserved. Median 2,708 ms vs 2,830 pre-Pi. Jev 1.14 made 11 calls (13,169 input and 1,636 output tokens), gpt-6-luna five (10,165 input and 738 output). Cost unavailable. Seed and reader cleanup verified.

Independent review found that the direct selector can cut a single soft-wrapped paragraph in half. Search now requires a real blank line between nonempty lines before using that selector. Added LF and CRLF discovery checks that require an intact editable span. This boundary is outside the mounted cohort.

### P5j Signed-in passage readback

[Release d3a89712d36](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49289623435/attempts/2) followed 24 server and 28 browser checks. From blank Build, the first answer distinguished the Harbor chronicle from the dockhand retelling. Read source opened just passage 2 of the chronicle before and after reload. The reader header also showed an unnecessary internal campaign identifier.

The correction interrupted on attempt one after 6,795 ms. Buddy restored the message. The writer had returned an offer quoting the chronicle verbatim. Validation accepted only earlier assistant wording or a claim in this answer. The earlier answer paraphrased the source and the correction had no accompanying claim. No acceptance or save attempted.

### P5k Direct quotes in revision offers

Preserve the existing dialogue and cited-claim checks. When neither applies, require a literal quote in both the excerpt shown to the writer and its citable source. Attach the quotation as a visible claim using the ordinary citation path. Keep all matching sources for resolution. Reject excerpts with fewer than four distinct words, partial word matches, text concealed from the writer and unsupported wording. The author's correction still has to match the request. Nothing in this step authorizes a write.

Exercise World conversation from both surfaces, saved Build with a broad source, retained citations, acceptance, replay and competing evidence. Live proof requires a new conversation starting with the original unprompted question and correction.

74 focused checks passed. Four quotation cases passed again after tightening word boundaries. Independent review prompted a two-page regression test. Two editable originals sharing a verbatim sentence retained both source revisions across replay and acceptance. The resolver returned competing.

Mounted p5k-c0e31b1f at 60cd7b09e22 (coverage manifest df29e1332c321b09f9b3b8f0f685cee813f79298e12010194bcc12ba6fa78176) passed both PAGE-EDIT-3 controls. CLARIFY-1/2 remained unproven on message, relevance and effects. PLAN-CARDS-1 failed selected_source_only and typed_playable_scene. 92 cases unobserved. Median 3,054 ms vs 2,830 pre-Pi. Jev 1.14 made 11 calls (13,169 input and 1,635 output tokens), gpt-6-luna five (10,165 input and 714 output). Cost unavailable. Seed and reader cleanup verified. Subsequent changes were tests and documentation only.

### P5k Signed-in correction and acceptance

[Release da00b1d603b](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49293751177) completed all three turns once in a fresh blank Build conversation. The first answer used the original and the dockhand retelling, with an unnecessary tower fact. The correction quoted the original and offered to revise the chronicle without naming its full title. The quote ran into the surrounding prose. Acceptance selected Harbor chronicle revision 2 bytes [34,193) directly from the cited offer. Reload retained the turns and blank editor. All three fixture revisions and hashes stayed unchanged.

The suggestion weakened membership to alignment despite two occurrences of the literal author wording in the prepared writer request. Require faithful replacement before enabling the P6–P7 save. No DO-IT pass. Across the three turns Jev 1.14 reported seven calls (35,884 input and 6,745 output tokens), gpt-6-luna three (5,332 input and 758 output). Cost unavailable.

### P5l Label the cited extent

The correction reader said Full document while displaying only lines 3–4. Both turns retained identical excerpt hashes. The second selected a smaller interval inside a full-document read and inherited its title. Use the existing selector and two verified hashes to display line numbers for that interval in the shared reader and citation fallback. Leave original headings, whole-document reads, requests and stored receipts unchanged. No model or retrieval change. 43 citation tests passed including single-line and multiline reopen. Verify the same signed-in correction after deployment.

### P5l Signed-in passage label

[Release 3f537d2ec42](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49296216267) reopened the original P5k conversation on blank Build. The first answer kept Passage 2. Show citations on the second turn now displayed Read source · Lines 3–4. The reader opened exactly the original Harbor chronicle paragraph. All three turns remained and Save page was disabled. At 390px the control opened and closed, though the existing campaign identifier and Close section control made the heading wrap badly. [Verification](https://github.com/Drakosfire/DungeonMindBuddy/pull/7074#issuecomment-7700406591).

### P5m Find a saved original without prior search hits

A verified acceptance with no resolvable citation or useful retained search previously stopped at discovery_required. Now, only in that case, search active committed World pages for terms from the earlier account and the author's correction. App authorization and GM scope must hold. Exclude recaps and never search local edits. Existing Markdown selection admits complete ordinary paragraphs only. The existing Jev decision must still compare every eligible passage, including a single candidate. More than 12 matching pages or paragraphs stops discovery without picking a subset. A search miss cannot create a target.

The opening stores paragraph identities and a digest of eligible page revisions. Recheck World access and the catalog before sending candidates and settling the response. Reopen candidate bytes and check draft revisions on every comparison check. A change to any eligible page during this short interval conservatively invalidates the result, even when unrelated. Never repeat the text search on a settled turn.

78 focused checks passed across World, Build, prior evidence and selection. The expanded discovery file passed 36 checks with overlap. Saved Build exercises an uncited discussion, explanation, acceptance, cancellation and replay with zero, one or two originals. Check one text search, no comparison on a miss, one comparison with all candidates and no repeated search on replay. Database controls cover a foreign World, recap, quoted Markdown, page limit and newly competing original. No save or DO-IT pass.

Mounted p5m-8f797b09 at 56be632ddec with the P5l browser bundle (coverage manifest b74ceb6c92f20c61263b3cb00bf1bea156d7773b9787725c8d088533908d6f2a) passed both PAGE-EDIT-3 controls. CLARIFY-1/2 remained unproven on message, relevance and effects. PLAN-CARDS-1 failed selected_source_only and typed_playable_scene. 92 cases unobserved. Median 2,599 ms vs 2,830 pre-Pi. Jev 1.14 made 11 calls (13,169 input and 1,635 output tokens), gpt-6-luna five (10,165 input and 695 output). Cost unavailable. Seed and reader cleanup verified.

Independent review identified two boundaries outside the mounted cases. PostgreSQL can miss competing originals with Unicode spelling variants. Only use SQL to skip impossible ASCII matches and check words with the corpus tokenizer before applying the page cap. A 12-passage limit alone can still exceed comparison capacity. Reserve room for the decision and offer by limiting serialized titles and passages together to 16 KiB. Never truncate a passage or drop a competing original to fit.

### P5m Signed-in discovery

[Release 19efe16ae97](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49300288725/attempts/2) passed the signed-in blank Build discovery control. The first deployment timed out before SSH connected. The verified parent remained healthy and the same image activated on retry. An uncited supplied premise followed by a correction produced an unnamed revision offer. “Do it” triggered saved-page discovery with no supporting citations. One Jev comparison dismissed the incidental tower mention and chose Harbor chronicle revision 2 bytes [34,193). The session recap stayed outside the candidates. All three turns completed on attempt one, survived reload and preserved the blank editor and three fixture hashes. The unsaved suggestion kept the founders as gnomish rebels. This was a prompted discovery control, not the uninterrupted DO-IT benchmark.

Server turn durations were 4.05, 3.83 and 6.02 seconds. Jev 1.14 made four calls (2,894 input and 274 output tokens), including the 744/79 comparison. gpt-6-luna made three calls (2,850 input and 677 output). Cost unavailable.

### P5n Clarify competing originals

The accepted request and the destination decision have different lifetimes. A tied comparison previously closed the request and sent the ordinary accepted-change instructions to the writer. Read the settled result before projecting the next objective or composing the reply. Ask for the original page title and carry the author's correction, offer and evidence through the next turn. Explanations and previews keep the question open. Cancellation and topic changes close it.

Reopen the cited revisions or repeat authorized discovery and compare the candidate fingerprint. Keep the fingerprint private. A fresh acceptance must name one page and the semantic comparison must select an original on that page. Duplicate titles, a missing title and a conflicting vote cannot select a page. This is read-only. Redirecting to a different document, resolving indistinguishable titles and persisting the change remain separate work.

107 focused checks passed across Build, World and discovery, with 58 overlapping checks after narrowing the cross-turn fingerprint to the actual candidates. Independent review found nested title matches and loss of the original-account scope on a reply after multiple recaps. Keep separately mentioned titles ambiguous and revalidate recap origins on a pinned search.

Mounted p5n-d8190290 at 74988257eab with the P5l browser bundle (coverage manifest 95c3ef43655d5d64461ce544ad2b3216d3dac8728791c472470c42eef4a21dde) passed PAGE-EDIT-3 primary and stale. CLARIFY-1/2 were unproven for message, relevance and effects. PLAN-CARDS-1 failed selected_source_only and typed_playable_scene. 92 cases unobserved. Median 2,750 ms vs 2,830 pre-Pi. Jev 1.14 made 11 calls (13,169 input and 1,637 output tokens), gpt-6-luna five (10,165 input and 809 output). Cost unavailable. Seed and reader cleanup verified. This cohort does not exercise the two review fixes or prove DO-IT.

### P5n Signed-in title response

[P5n deployed](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49304924889/attempts/2) on 0cb5104b7fc after 114 focused checks, independent review and a retry following a pre-connection timeout. From blank Build, two synthetic bridge accounts with overlapping titles and a third incidental hit produced a competing decision. Buddy asked one question for the original title. After reload, “Use [TEST] P5n River ledger Revised.” produced fluent prose with the right title and correction. All four turns survived another reload. Both pages stayed at revision 2 and the blank editor remained empty.

**Failed selection.** The fourth turn recorded new_topic and no comparison. Turn three had recorded accept and a competing comparison (908 input and 117 output tokens). Repeating a supplied title does not prove selection. Require the stored comparison, exact page revision and passage digest on the answering turn.

### P5o Interpret the title as an answer

Replace the general execution question only while a destination question is open. World and Build share the same question menu with the host validating its exact projection. Send the correction, proposed change and type of answer awaited. Do not repeat the original-versus-recap vote when rechecking a pinned set. The title still needs the host evidence checks and an independent passage comparison.

12 focused Build and World tests passed. Two synthetic decision probes exercised a title alone, a direction naming the source, cancellation, a question, an unrelated task, preview, uncertainty and amendment. Only the title and direction selected accept on either surface. The question was unclear in Build and explain in World. Both hold the correction. Jev 1.14 requested and returned, eight calls per shape. Build used 14,865 input and 2,058 output tokens. World used 8,961 input and 921 output tokens. No cached input reported. Cost unavailable. This tests the decision alone.

114 focused checks passed. The additional typed World decoder check passed for both discovery and citation pins, including rejection of an extra source vote. Mounted p5o-a69dcbe5 at 73807436025 with the P5l browser bundle (coverage manifest 41d4df82b39fdc7afe6b711ecdba283a251b50de4ddddaa12ac22ab7659ac7ae) passed both PAGE-EDIT-3 variants. CLARIFY-1/2 remain unproven for message, relevance and effects. PLAN-CARDS-1 failed selected_source_only and typed_playable_scene. 92 cases unobserved. Median 3,117 ms vs 2,830 pre-Pi. Jev 1.14 made 11 calls (13,169 input and 1,635 output tokens), gpt-6-luna five (10,165 input and 719 output). Cost unavailable. Seed and reader cleanup verified.

### P5o Signed-in comparison

[68668a18d40](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49308525549) served the same two synthetic originals. The earlier four-turn thread remained readable after deployment. In a fresh signed-in Build conversation the correction and title question survived reload. The title reply now recorded accept. The next comparison still received all three candidates, including the shorter title and a distractor. It returned competing and Buddy asked for the same title again. No page was selected or changed. Both originals retained their revision 2 hashes and the editor was empty after reload. The two comparisons used 907/117 and 974/117 input/output tokens. This failed the title-answer workflow.

### P5p Scope comparison to the named original

After the full candidate set is reopened and checked, resolve the supplied title once on the host. Skip comparison if no single page matches. Send every eligible paragraph on the named page under its existing alias. Keep the page identity on the host ballot so settlement and replay can reject a vote for a different page even after a source becomes unavailable. The comparison still has to identify one actual original. This removes the requirement for the model to distinguish overlapping page titles that the host has already resolved.

115 focused checks passed. Independent review identified a replay gap if a named ballot lost its page identity. Reject a concrete selection after a title answer without that pin, while retaining unresolved history.

Mounted p5p-f5fbaee1 at a2b0ac74b29 with the P5l browser bundle (coverage manifest 4b07f2106a256248954e2af8e216829c0162500eb4d7230aa400f36fda7992c1) passed PAGE-EDIT-3 primary and stale. CLARIFY-1/2 remain unproven for message, relevance and effects. PLAN-CARDS-1 failed selected_source_only and typed_playable_scene. 92 cases unobserved. Median 2,975 ms vs 2,830 pre-Pi. Jev 1.14 made 11 calls (13,169 input and 1,635 output tokens), gpt-6-luna five (10,165 input and 768 output). Cost unavailable. Seed and reader cleanup verified.

### P5p Signed-in named selection

[Release fd307a99c06](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49312346585) passed the fresh signed-in competing-original control. Blank Build offered the bridge correction, asked for the original title once and retained the question through reload. The answering turn recorded acceptance, rechecked three leads and selected only River ledger Revised revision 2 bytes [0,104). The author’s correction stayed intact. Both ledger hashes and the empty editor were unchanged after another reload. All four turns completed once. Comparison used 965/117 input/output tokens before clarification and 593/41 after it. Nothing was saved and this does not qualify DO-IT.

The prior unresolved thread also survived deployment. A bare title selected that same paragraph (581/41 comparison tokens) but the writer returned a missing-detail phrase from Buddy’s previous question. Output normalization interrupted that turn after all three provider responses (2,879 input and 282 output tokens, cost unavailable). No request was automatically resent.

### P5q Preserve a resolved title reply

The writer marked “exact title” as missing after the author supplied the page title. The phrase occurred only in Buddy’s prior question. The validator correctly rejected it as a quote from the latest message. No provider retry or source change was required.

Tell the writer when the title question has been answered. For a nonempty, discussion-only reply to a verified title choice, discard a missing-detail notice supported solely by one absent question phrase. Still validate every entry for shape and safe display. Keep actual current-question gaps and independent caveats. Mixed, overlapping or malformed selections still fail. A competing choice, evidence answer, open clarification or edit cannot use this exception. 43 focused limitation and saved Build checks passed including replay of the captured failure shape.

115 focused World, Build and discovery checks passed. Independent review narrowed the exception to a single absent phrase. Two absent phrases, even duplicates, cannot clear the notice.

Mounted p5q-81af8cf1 at 2d89063e482 with the P5l browser bundle (coverage manifest 508d867d85f4afc44910dd3f1590107fd8157253910f0e9d2fc44fed38adfe81) passed both PAGE-EDIT-3 variants. CLARIFY-1/2 remained unproven for message, relevance and effects. PLAN-CARDS-1 failed selected_source_only and typed_playable_scene. 92 cases unobserved. Median 3,058 ms vs 2,830 pre-Pi. Jev 1.14 made 11 calls (13,169 input and 1,635 output tokens), gpt-6-luna five (10,165 input and 699 output). Cost unavailable. Seed and reader cleanup verified.

### P5q Signed-in bare title

On [26cecdd82d0](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49315671317), blank Build retained the bridge correction and asked for the original. After reload, the bare revised ledger title received an uninterrupted answer that survived reload. The reply implied selection, but the stored decision was unclear (0.33, versus new topic 0.26 and accept 0.23). There was no selected passage. Both originals remained at revision 2 and the editor stayed blank. This did not exercise the resolved-title guard.

### P5r Separate page choice from approval

Only a pending original-page question offers page_title in place of accept. Host checks still decide whether the page and passage match. An uncertain reply must leave the choice open.

With Jev 1.14.0, synthetic World and Build opening decisions each recognized three answers (a directive, the bare title and an unseen title). All seven contrasts per surface avoided selection, including cancellation, ambiguity, preview, amendment and topic change. Ten calls per surface used 11,086 input and 1,165 output tokens in World and 18,466 input and 2,586 output in Build. Cache split and price unavailable. These probes measure classification only.

### P5r Signed-in bare title

[PR 7080](https://github.com/Drakosfire/DungeonMindBuddy/pull/7080) shipped in [a5e87cee5eb](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49319886537). The new World and Build dispatch tests passed among 117 focused checks. Mounted Right Action still passed both PAGE-EDIT-3 variants, left two clarification cases unproven and failed PLAN-CARDS-1 on source isolation and playable scene. Median 3,633 ms versus 2,830 baseline. See the PR for call counts and usage.

In a new signed-in blank Build conversation, the bridge correction produced an offer. “Do it.” compared three passages (957 input and 117 output tokens) and asked for a title. After reload the bare revised ledger title received an unclear vote. Buddy repeated the question. All four turns completed once and reopened, neither ledger changed from revision 2 and the editor stayed blank. The synthetic classification result did not generalize to this actual history.

### P5s Exact title after an uncertain vote

After a prior acceptance and an outstanding source question, keep the uncertain decision in the record. Compare only if the entire answer matches one revalidated candidate title, ignoring case and surrounding whitespace. Require the existing passage comparison and current authority. The control reopens the saved Build conversation, injects an unclear vote, checks the exact selected document and verifies the next question has no pending offer. Partial mentions and duplicate titles must not reach comparison.

### P5s Signed-in title selection

[PR 7081](https://github.com/Drakosfire/DungeonMindBuddy/pull/7081) shipped in [b1c1bdf3cf0](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49323166977/attempts/3). Two connection timeouts preceded activation. Both left the prior release healthy. The mounted sample retained the two passing edit controls, two unproven clarifications and failing Plan cards case. Median 3,197 ms versus 2,830 baseline. See the PR for usage and review evidence.

In blank Build, the previously unanswered source question survived deployment. A repeated title received a page_title vote (583 input and 41 output tokens for comparison). A fresh four-turn conversation produced an unclear vote after reload and exercised exact matching (955/117 before clarification, 581/41 after). Both selected the revised ledger alone, revision 2, UTF-8 range [0,104), paragraph hash beginning 15fbe5f5. Both displayed the three exiled weavers at dusk correction and explicitly said nothing was saved. Replies survived reload, the editor remained blank and neither ledger changed. This verifies selection only.

### P5t Explicit redirection

When the author directs the revision to another named page, resolve against the current authorized World. Compare only the named original. Reopen the title and passage before accepting the result. A missing, contested, dirty or unavailable target cannot fall back to an earlier page. World and Build use the same checks.

Two redirect directives, ordinary acceptance and six other contrasts plus explicit original acceptance per surface produced the intended decisions in 20 synthetic probes. Requested and returned Jev 1.14.0. Build used 17,748 input and 2,569 output tokens with median 289.5 ms. World used 10,188 and 1,148 with median 274.5 ms. Cache split and cost unavailable. The signed-in workflow remains a separate gate.

### P5t Signed-in redirect

[PR 7082](https://github.com/Drakosfire/DungeonMindBuddy/pull/7082) shipped in [cf15c84a4de](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49327492600). In saved Build with Maelthor’s return open, the author redirected the bridge correction to the revised River ledger. The stored redirect compared only that document (584 input and 41 output tokens) and selected the expected [0,104) paragraph. After reload the reply retained the correction and stated that nothing was saved. Both ledgers and the unrelated tower page remained at revision 2. Complex directions outside the supported title forms can still fail closed. The mounted sample median was 2,817 ms against 2,830 baseline. See the PR for usage and the unchanged Plan and clarification gaps.

### P6a Atomic passage commit

Use the accepting turn’s validated execution history as the receipt store. The existing Markdown writer shares the locked transaction with the receipt append and normal ingestion trigger. A stale claim, revoked write, dirty draft, changed paragraph or unsupported replacement prevents commit. Store the offer and accepting turn, original and resulting paragraph identities, title and a digest covering the request and result. Resolve recovery from the original turn, even when the page has changed since.

The private port is exercised from a real claimed Build conversation using a test-only hook. One control fails the final turn append after saving the page. Another kills a disposable worker after the database commit and before acknowledgment. The harness reopens the saved turn and completes the response. Verify the original receipt and one logical job after a later manual change and request replay. Separate controls cover nested media, layout, Unicode byte offsets, protected blocks and racing writers. This does not prove production chat invocation, automatic recovery or deployment mid-turn.

146 focused checks passed on the first head. Seven atomic controls passed after extending receipt validation to cover the result identity and rejecting lossy replacement lines. Mounted p6a-239fdf5d at 68f5cd7a8be used five gpt-6-luna calls (10,165 input, 705 output) and 11 Jev 1.14.0 calls (13,169 input, 1,635 output), price unavailable. Median 3,607 ms versus 2,830 baseline over five variants. Both PAGE-EDIT-3 controls passed, CLARIFY-1 and CLARIFY-2 remain unproven, PLAN-CARDS-1 failed source isolation and playable scene, 92 cases unobserved. Disposable seed and reader cleanup verified.

[Release fd78721ee61](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49332735127/attempts/2) succeeded after an initial SSH timeout before staging. The previous healthy image was still serving before retry. Staged and live pins matched the published image. Public checks passed. In signed-in Build after reload, Maelthor’s return remained clean at revision 2 and the three-turn redirect still identified River ledger Revised and explicitly said nothing was saved. This checks continuity only.

### P7a Writer input

Use one host check at preparation and commit. The model receives the selected paragraph, original correction and accepted offer. Host-only identity binds the accepting turn, offer and exact page revision. For search, reuse the selected alias from the revalidated comparison. For cited edits, reopen only the selected paragraph. Neither path can substitute the active editor for the target.

Two claimed-turn atomic controls and four cited-page controls passed. Cases include swapped host identities, changed input, lost access and a later manual edit. These checks exercise the private boundary. Production writer dispatch, output validation and saved links remain open.

150 focused checks passed at bb46643e012. Seven follow-up controls passed after differentiating competing originals. Both a bare title and a named instruction retained the second passage and its distinct wording after filtering out the first. Mounted p7a-c5d7a7d5 used five gpt-6-luna calls (10,165 input, 750 output) and 11 Jev 1.14.0 calls (13,169 input, 1,635 output), price unavailable. Median 3,025 ms versus 2,830 baseline across five variants. Both PAGE-EDIT-3 controls passed, CLARIFY-1 and CLARIFY-2 remain unproven, PLAN-CARDS-1 failed source isolation and playable scene, 92 cases unobserved. Disposable seed and reader cleanup verified. These samples do not exercise the private writer input.

[Release 940cb2f9b5b](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49335961677) passed public checks and matched both host receipts. The signed-in tab reported session unavailable across cutover. Retry restored the clean tower at revision 2 and all three redirect turns, including the exact revised ledger and unsaved wording.

### P7b One writer and one commit

Use the normal writer handoff for a single accepted, verified paragraph. Give the writer the original paragraph, full correction and offer with the empty Rules frame. It has no destination choice. Verify the exact provider request and acknowledged output. A null replacement completes without changing the document. Suppress reply previews until the transaction closes.

The database requires the existing completion binding and a closed set of top-level completion fields. Keep the typed receipt on that binding. Revalidate the turn, access, objective and destination, then commit the page, receipt, ingestion job and answer in one transaction. Remove the earlier private commit command and the separate post-save writer. A worker lost after commit leaves a completed turn for ordinary readback.

The Build harness now uses the ordinary provider path with deterministic replacement responses. It injects revocation, altered input, altered output, failure of the last turn write and process death after commit. Replay after a later manual change must preserve the change with no new provider dispatch. World tests exercise a cited original, a quotation, discovery and title clarification from empty Build and Prep. These controls do not establish live model fidelity, a working link, repeat acceptance as a new message or deployment mid-turn.

150 focused cases passed at e87777de833. Mounted p7b-b4f38d2e used five gpt-6-luna calls (10,165 input, 703 output) and 11 Jev 1.14.0 calls (13,169 input, 1,635 output), price unavailable. Median 3,362 ms versus 2,830 baseline across five variants. Both PAGE-EDIT-3 controls passed. CLARIFY-1 and CLARIFY-2 remain unproven. PLAN-CARDS-1 failed source isolation and playable scene. 92 cases unobserved. Disposable seed and reader cleanup verified.

Ten follow-up checks passed after review. Deny guest access to the shared revision authority at preparation and completion, even for guest GMs with current-page proposals enabled. Validate that removing the receipt invalidates an otherwise intact saved turn. Ordinary variant validation still works without revision evidence.

### P7b signed-in save and readback

[Production d170033e05b](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49341709986) served the disposable founding scenario. From *Maelthor’s return* r2, the first question cited *Harbor chronicle* passage 2 and distinguished the secondhand account. The correction produced a specific offer with awkward reversed agency (“Would you revise…”). One “Do it.” saved the unnamed chronicle from r2 to r3. Opening the page after reload showed the original harbor bell and city seal paragraphs around the replacement. The tower stayed r2 and *Quayside session* stayed r3. All three turns completed on attempt one (10.77, 7.34 and 8.88 s). The accepting turn carried one receipt for the chronicle and its new revision had one ingestion job.

Fresh chat 29 s after save missed the revised passage. It read the tower passage, used the recap and failed to open the named chronicle on follow-up (16.59 and 12.60 s). Neither execution included the revised digest. At inspection, only seven of 151 unfinished records qualified for the current automatic reader. The chronicle had published four nodes and two edges, rejected one edge and deferred three ambiguous identities and eight dependent edges. An unfinished job does not imply an unread page or zero publication.

At 17:08 UTC a new conversation received the identical question about the founders, their purpose and airship frequency. All three answers were correct (10.28 s). Opening the citation displayed the exact revised passage and the persisted execution contained the new digest. This proves eventual readback. The earlier miss remains a timing contrast, with no proof that delay alone caused it. No live passage link or repeated acceptance was tested in P7b.

### P7c saved passage lookup

A read takes only the World and accepting turn. Authenticate the owner, validate the receipt, then resolve its exact revision against committed prose. Return document identity, digest and line range without copying the page into history. Stale or unavailable pages cannot silently select another paragraph. This lookup has no model or write path.

### P7c saved passage link

The shared conversation reads the same title and document ID from lightweight messages and full history. Only the accepting turn identifies the saved location. Build resolves it with [the owner-only lookup](https://github.com/Drakosfire/DungeonMindBuddy/pull/7088) and compares the result against its own committed snapshot before highlighting. A changed revision, revoked access or mismatched identity cannot select unrelated text. Opening the link leaves the original editor and composer mounted. No retrieval, writer, or tool selection path changed. Reuse the P7b mounted sample for this display change and verify the real link from the retained conversation.

### P7c signed-in link checks

[Release 49347654256](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49347654256) followed [lookup release 49346038942](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49346038942). From unrelated Build, the retained founding reply opened the middle paragraph of Harbor chronicle. The bell and seal paragraphs stayed outside the highlight. The unsent composer text and tower stayed intact. The underlined title wrapped on desktop and in narrow fullscreen. The narrow dock required scrolling or expansion.

The [silver bell contrast](https://github.com/Drakosfire/DungeonMindBuddy/pull/7089#issuecomment-7707975584) changed the single-paragraph revised ledger from revision 2 to 3. One receipt and one ingestion job. The bronze ledger and tower stayed at revision 2 with unchanged hashes. The link appeared immediately and highlighted the right paragraph after reload. A fourth turn repeating acceptance selected a current-page edit and suggested an unrelated insertion. No insertion or second save occurred. This fails DO-IT-4.

Turn durations were 11.37, 7.38, 6.51 and 9.36 seconds. Four gpt-6-luna calls used 6,836 input and 885 output tokens. Seven jev-1.14.0 calls used 27,156 input and 5,556 output tokens. Cost unavailable.

### P7d repeated approval

Separate a retry of the same turn from a fresh message approving the last save. The first reopens the turn. The second requires one decision against the saved proposal and correction. Only the host retains the accepting turn, document identity and receipt digest. Verify the prior turn under lock and return a reference to its passage without another writer, retrieval, receipt or ingestion job. A changed instruction must remain eligible for ordinary work. An ambiguous response cannot authorize a write.

The [P7d change](https://github.com/Drakosfire/DungeonMindBuddy/pull/7091) passed the repeated-approval checks in Build and World, including revoked access at delivery and a conflicting search vote. Twelve focused loss and atomic-save controls passed. The mounted sample `p7d-3358fc1f` passed both PAGE-EDIT-3 variants. CLARIFY-1 and CLARIFY-2 remain unproven. PLAN-CARDS-1 still failed source isolation and playable scene. 92 cases were unobserved. Median elapsed time was 2,947 ms against 2,830 ms pre-Pi. Five gpt-6-luna calls used 10,165 input and 733 output tokens. Eleven jev-1.14.0 calls used 13,169 input and 1,635 output tokens. Cost unavailable. Seed and reader cleanup verified.

Open recovery control for the Build owner before final acceptance. `test_aw_edge_table_proposal_saves_and_reopens[cited-recover]` fails during initial pending source acquisition on both 6524e2a54b9 and the P7d branch. The cited variant requests a lookup but the fixture forbids all native source preparation before it reaches the simulated interruption. Verify the intended acquisition boundary and retain the no-repeat assertion on recovery.

### P7d production verification

[PR #7091](https://github.com/Drakosfire/DungeonMindBuddy/pull/7091) shipped at [662fb364657](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49355566280) on December 14, 2026. Release receipts and the healthy container matched image `ed7d873bf6f7`.

**Repeated approval in unrelated Build.** Reopened the signed-in founding conversation. A fresh “Do it.” returned “That revision was already saved. I made no further changes.” Both links pointed to accepting turn `6c826a6d-6200-4986-9022-be48215f23ad` before and after reload. The second opened the saved evidence panel at Harbor chronicle with the founding account between the original bell and seal paragraphs. Turn 4 had one reference to turn 3, zero receipts and no writer. One receipt across five completed turns. Harbor stayed at revision 3 with one ingestion job, the tower at 2 and the recap at 3. The next question about the open page returned four towers in the swamp with a passage citation. No suggestion or placement prompt.

**Deployment overlap.** In a different owned thread, a signed-in question about the founders reached the retiring process at 18:04:49.228 UTC. Docker signalled it at 18:04:51.421. Turn `647e2893-81f2-49b6-bba6-0be9e9e63ce7` completed at 18:05:05.801. The old container exited at 18:05:06.778 and its replacement started at 18:05:07.134. One attempt, one completion binding, one writer. During replacement the answer appeared alongside an irrelevant warning about earlier image directions. Reload showed one copy of the question and answer, two passage citations and no warning. No resend. This exercises graceful shutdown of a read. Forced loss and post-save acknowledgement loss were tested separately on disposable storage with synthetic transports.

| Turn | Elapsed | Jev 1.14.0 calls, input / output | gpt-6-luna calls, input / output |
| --- | ---: | ---: | ---: |
| Deployment read | 16.57 s | 3, 21,378 / 4,710 | 1, 3,382 / 979 |
| Repeat | 1.96 s | 1, 2,164 / 220 | 0 |
| New question | 10.96 s | 3, 21,755 / 4,427 | 1, 3,233 / 121 |

Costs unavailable. The two owned chats remain in the cleanup inventory with five and two turns respectively.

### Ordinary Build controls

The broader focused run had 430 passes and 49 failures. Removing a redundant destination check cleared eight discovery failures on rerun (63/63). Every other failing case reproduced on unchanged main `6524e2a54b9` with the same first error apart from generated identities. No rubric or threshold changed.

Track the 41 cases in [ordinary Build](../../tests/test_surface_native_build_ordinary.py) by owner. Run the affected groups separately. First verify the current boundary before replacing an obsolete assertion, for example the removed driver method in checkpoint tests.

| Boundary | Cases |
| --- | ---: |
| Pending native source checkpoints, ballot prefix, shared object navigation | 16 + 5 + 2 |
| Image advice, Graph nomination, managed image projection | 1 + 1 + 1 |
| Cited table recovery, reviewed questions, historical human source retry | 1 + 2 + 1 |
| Saved statblock by name and follow-up support | 1 + 4 |
| Consecutive mounted turns, anchored lore and populated lore drafts | 2 + 1 + 3 |

### P8a Prep loop

With an open Plan, Buddy admits the opening, enforces the guest boundary and reserves placement for Plan proposals. The [shared worker](../../apps/pi-worker/README.md) drives subsequent retrieval rounds and the writer handoff. The runtime trace identifies this as `pi-plan-one-writer`. A direct discussion and a verified recovery both start at the writer. A missing worker stops delivery before writer authorization. Killing the process after the answer commits preserves the result.

Focused comparison against `1029efd8e8b` found the same ten failures across 36 route controls and the same five across ten authoring and capture controls. Track retired Plan requests and Rules schema mismatches in test_plan_jev_harness, partial grounding after head movement and deferred query admission in test_native_plan_assertions, mixed and Rules-only call counts in test_plan_jev_authoring, and the unreached benchmark transport sink. Keep these open through qualification. No acceptance thresholds changed.

Matched p8a-ca7020fd. Saved Plan observed pi-plan-one-writer 5905 ms vs 5383 ms pre-Pi. Five variants median 3577 vs 2830 ms. PAGE-EDIT-3 primary and stale pass, CLARIFY-1 and 2 unproven, PLAN-CARDS-1 still fails selected source and typed playable scene. 92 cases unobserved. Five gpt-6-luna calls 10165 input 742 output. Eleven jev-1.14.0 calls 13169 input 1635 output. Price unavailable. Seed and reader cleanup verified.

Signed-in [production b3b5a19d4c8](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49359374254/attempts/3) after two preconnection timeouts. In Moon Bridge Prep the toll keeper question used the open Plan in 4.46 s. A World question submitted once recovered across reload in 10.47 s and cited the original founding account, not the recap. Opening it displayed Harbor chronicle revision 3. Both traces showed pi-plan-one-writer, pi_start and pi_terminal. Each had attempt 1, one writer and one completion binding. No change to Moon Bridge revision 5 or content hash 84778ec1ad4c. Jev 1.14.0 used 1 + 4 calls (23,032 input and 4,227 output tokens), gpt-6-luna 2 calls (4,081 input and 214 output). Price unavailable. Owned conversation 009a37a8-1009-4150-8be2-f9f52c177592 retained for the next cross-surface continuation.

### P8b.1 Saved revision recall

After a World edit from an empty Build or Adventure workspace, open an unrelated saved Plan and repeat the acceptance. The existing Prep intent call receives the saved offer and correction. Buddy checks the acknowledged choice against the conversation and the original commit, including current access. A repeat returns the original passage link even if the other choices suggest Plan authoring and retrieval. A new topic follows ordinary Prep. Explicit operations and attached references stay outside recall.

The [HTTP controls](../../tests/test_plan_jev_harness.py) check retry with the same client identity, outcome recovery and both passage links in active history. Expect one decision, no additional source search, writer or revision receipt. Pending edits and offers originating in saved Prep remain separate proof.

Review exposed a missing clarification path. For an ambiguous vote on a completed revision, Prep now asks in prose without inventing an idea or quoting an unrelated Plan. The controls tie repeat with new topic, verify no save or replay and then switch to a question about the open Plan. Only the ambiguous reply keeps the saved revision in focus.

Mounted p8bc-17d0ab3e measured 3,469 ms median across five variants against 2,830 ms pre-Pi. Prep took 6,788 ms against 5,383 ms. PAGE-EDIT-3 primary and stale passed. CLARIFY-1 and CLARIFY-2 remain unproven. PLAN-CARDS-1 still failed selected source and typed playable scene. 92 cases unobserved. Jev 1.14.0 used 11 calls (13,169 input and 1,636 output tokens) and gpt-6-luna five (10,165 input and 820 output). Cost unavailable. Verified seed and reader cleanup.

Signed-in production [578797a9b26](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49364082643/attempts/2) after a preconnection timeout. Conversation c85c9a27-39b2-4904-a2eb-157f395ca2b9 retained to investigate an indirect lookup miss. Asking about the silver bell in Velmora missed the account. Naming River ledger Revised worked. Build saved midnight in place of moonrise in 4.83 s before deployment. After deployment, “Do it” in unrelated Moon Bridge Prep took 2.20 s, one Jev call, zero writer authorizations and zero new receipts. Both links survived reload and pointed to bf5a77c2-a71d-4785-9b2a-a8188d1d813c. The repeated link opened revision 4 and the exact midnight passage. One ingestion job. The competing ledger and open Build document stayed at revision 2, Moon Bridge at 5. All five turns completed once. Jev 1.14.0 consumed 53,681 input and 11,366 output tokens in ten calls. Four gpt-6-luna calls consumed 7,513 input and 998 output. Price unavailable. Clean up after lookup replay evidence is captured.

### P8b.2 Accept an offer in Prep

In an existing conversation, switch from Build to an unrelated saved Adventure and accept the pending correction. The opening choice uses the same reply menu as Build and World. The host checks current access before reading the target and the shared revision writer verifies the exact paragraph again at commit. The open Plan is never the implicit destination. Explicit Plan operations and attached references keep their own routing.

[HTTP controls](../../tests/test_plan_jev_harness.py) exercise clean and dirty Prep, competing candidate comparison, a changed source and revoked access. A completed comparison must precede writer preparation. An interrupted comparison cannot resume at the writer. Check that a retry adds no receipt and that repeating approval returns the first link. Direction from saved Prep to Build remains open.

Losing the worker immediately before the ballot originally produced a 503 on recovery. The HTTP test now expires that claim and continues the same turn. Claim first and compose the writer packet only after Pi resolves the passage. Both ordinary and recovered turns use the same packet builder.

Mounted p8c-cbf9c5e0 had a median of 2,944 ms across five variants against 2,830 ms pre-Pi. Prep took 5,987 ms against 5,383 ms. PAGE-EDIT-3 primary and stale passed. CLARIFY-1 and CLARIFY-2 remain unproven. PLAN-CARDS-1 failed selected source and typed playable scene. 92 cases unobserved. Jev 1.14.0 used 11 calls (13,169 input and 1,636 output tokens) and gpt-6-luna five (10,165 input and 793 output). Cost unavailable. Verified seed and reader cleanup.

### P8b.2 Prep history repair

[Production af681c02a49](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49367701323). A fresh chat missed the Velmora account by description and cited a different crossing. The title retrieved the midnight edit. Build offered the new correction before deployment. In a fresh signed-in Moon Bridge Prep tab after deployment, “Do it” saved the silver bell beneath the arch in 6.94 s with one writer and one receipt. River ledger Revised advanced from 4 to 5 with one ingestion job. The competing ledger and open Build page stayed at 2 and Moon Bridge at 5. Four turns used ten Jev 1.14.0 calls (62,328 input and 13,488 output tokens) and four gpt-6-luna calls (7,573 input and 1,311 output). Cost unavailable.

Reload retained the link but disabled Send. The browser rejected the plain discussion segment of the deferred Prep reply. The [protocol test](../../apps/live-control-ui/src/shared/surfaceNativeProtocol.test.ts) reproduced this. Accept discussion with the validated pending Plan receipt, no collaboration and no other claims. Keep the passage link and evidence checks separate. Retain chat 59b139ca-c248-4e52-bdf6-9e734542b167 through signed-in recovery and lookup diagnosis.

[Production 5c4c13eed47](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49369473435) restored the same Prep conversation after reload. Both citations loaded. Repeating “Do it” in 1.91 s returned the original link with one Jev 1.14.0 call (1,506 input and 141 output tokens, price unavailable), no writer and no second receipt. Reload again kept both links and enabled Send on typing. The repeated link opened the exact passage beneath the arch in revision 5, with one ingestion job. Moon Bridge stayed at 5 and both unrelated Build documents at 2.

### P8b.3 Offer a revision in Prep

Use the shared offer format during ordinary Prep discussion with earlier dialogue or citable evidence. Keep the quoted correction, the basis in a visible account and the actual citation lineage separate. The offer creates no save authority. Rules, authoring and Run keep their own response formats.

The [HTTP controls](../../tests/test_plan_jev_harness.py) start from a cited account, switch to unrelated saved Prep for the correction, then accept it from an empty workspace. Assert one changed paragraph and one revision after retry. The [browser protocol](../../apps/live-control-ui/src/shared/surfaceNativeProtocol.test.ts) checks the correction against the admitted question, rejects a target supplied inside the offer and requires one final offer.

Amending an offer in Prep must replace it. The HTTP tests change three bells to four before acceptance, retain the original cited account and verify four bells in the saved paragraph. If Graph is unavailable, its receipt omits the question. Use the submitted or retained author message to check the literal correction instead.

Mounted p8e-da862c28 measured 2,988 ms median across five variants against 2,830 ms pre-Pi. Prep took 5,410 ms against 5,383 ms. PAGE-EDIT-3 primary and stale passed. CLARIFY-1 and CLARIFY-2 remain unproven. PLAN-CARDS-1 failed selected source and typed playable scene. 92 cases unobserved. Jev 1.14.0 used 11 calls (13,169 input and 1,635 output tokens) and gpt-6-luna five (10,165 input and 704 output). Cost unavailable. Verified seed and reader cleanup.

[Production 72c21f2e841](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49372180613/attempts/3) after two connection timeouts. A fresh Moon Bridge Prep conversation cited revision 5 in 10.51 s by title. Prep offered eastern arch (7.96 s), then replaced it with western arch (4.55 s). Neither saved. “Do it” on unrelated Maelthor’s return in Build saved the amended correction in 4.82 s. One writer and one receipt on acceptance. Reload in Prep retained the original citation and saved link. A new Build conversation found the western arch by title in 13.78 s. Its citation opened the exact words in revision 6. One ingestion job. Moon Bridge stayed at 5 and both unrelated pages stayed at 2. Across the five turns Jev 1.14.0 used 11 calls (47,663 input and 9,642 output tokens), gpt-6-luna five (7,185 input and 787 output). Price unavailable. Indirect discovery remains open.

### P9a Run discussion

World and Adventure Run now enter Pi through the same discussion runtime. Buddy still admits the actual Run and owns audience checks, source selection and the saved answer. An authorized writer recovery claims the handoff before Pi starts and rebuilds the proof only at the writer. This change grants no editing access.

[Run controls](../../tests/test_play_authored_source_references.py) observe the real Pi worker accepting the initial decision and the resumed write. The interrupted handoff rejects a changed principal and reuses the original acquisition events. The pre-change Run and guest selection passed 22 checks. The direct driver loop remains a low-level test helper pending P12 removal.

Mounted p9a-e4330862 median 2,969 ms versus 2,830 ms pre-Pi. Prep 5,665 ms versus 5,383 ms. Both PAGE-EDIT-3 variants passed, both CLARIFY cases unproven and PLAN-CARDS-1 failed selected source and typed playable scene. 92 unobserved. Jev 1.14.0 made 11 calls (13,169 input, 1,635 output), gpt-6-luna five (10,165 input, 753 output). Cost unavailable. Verified seed and reader cleanup.

[Production 30d97e1a753](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49375773839) answered a signed-in question about the Moon Bridge toll decision in 5.30 s. Reload and reopening chat showed the same answer. One completion, one Jev 1.14.0 call (517 input and 60 output tokens) and one gpt-6-luna call (1,155 input and 52 output). Cost unavailable. Run revision 2, scene progress hash, playable revision 1 and content hash were unchanged. No edition revision, review or scene proposal was added.

### P9a.2 Run work bounds

Both P1 failures reproduced. During provider dispatch, reading the execution to check for pending Build work forced a full snapshot of a checkpointed Run. Only Build needs that check. Keep the existing checkpoint and permission checks. All nine [shared preparation and anchored writer checks](../../tests/test_shared_anchored_turn.py) passed after the change, including the original zero-copy assertions.

[Production 0f7a5af7cb7](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49377878098) continued the Moon Bridge Run conversation after deployment. The scene-only quote took 5.48 s with one Jev 1.14.0 call (592 input, 60 output) and one gpt-6-luna call (1,259 input, 77 output). Cost unavailable. Both replies survived reload with one completion each. The Run, progress and edition checks matched the previous deployment. These different questions do not establish a latency improvement.

### P9b.1 Accept a correction in Run

Use the first Run decision to interpret a reply to a pending source correction. Prep and Run share the reply menu. The normal Run action remains available for a new topic. Guest access, explicit references and missing document authority do not enable the vote. A GM accepting the correction enters the existing source comparison and single-paragraph commit. Finish the Run opening session before binding an editable destination under current access.

[HTTP cases](../../tests/test_plan_jev_harness.py) exercise direct and competing sources, expiry before comparison, revoked access and changed text. Compare the Run snapshot, including progress and the saved session edition, before and after acceptance. Repeating the instruction must preserve the original link in both saved messages, without another writer or revision. The [browser protocol](../../apps/live-control-ui/src/shared/surfaceNativeProtocol.test.ts) admits discussion on the matching pending Run receipt without accepting edits or invented claims.

Mounted p9b-78dedafc at 6efe152b3d0 measured 3,022 ms median against 2,830 ms pre-Pi and Prep 5,683 ms against 5,383 ms. Both PAGE-EDIT-3 variants passed. Both CLARIFY cases remain unproven. PLAN-CARDS-1 failed selected source and typed playable scene. 92 unobserved. Jev 1.14.0 made 11 calls (13,169 input, 1,635 output), gpt-6-luna five (10,165 input, 699 output). Cost unavailable. Verified seed and reader cleanup.

Review added a tied repeat vote followed by a new scene question. Neither can save or replay. The first keeps the objective open and the next returns the saved scene note and closes the objective.

[Production 143af83903f](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49381061750) exposed a gap. From unrelated Build, a question about Mirathorn without a title cited Harbor chronicle revision 3 in 11.01 s. An offer added a basalt arch to the first safe inlet (5.41 s). After deployment, “Do it” in Moon Bridge Run recorded acceptance in 7.78 s but returned unsupported. No save. The citation included lines 1–5 and the previously cited answer paraphrased the middle paragraph. Jev 1.14.0 used five calls (22,823 input and 4,777 output tokens), gpt-6-luna three (7,015 input and 882 output). Price unavailable.

### P9b.2 Compare a paraphrased source

Keep the exact P5e path. When a single earlier claim of at least four distinct words cannot locate an exact paragraph, use the existing comparison inside that verified read. Only complete plain paragraphs with overlapping terms can enter the vote. Reject clipped blocks, distinct read ranges and overflow. Empty results do not widen the search. Require one original with no uncertainty even for a single candidate. Recheck the same witnesses at commit.

The [Build HTTP case](../../tests/test_build_retained_conversation.py) includes two matching paragraphs, an unrelated ending and a paraphrase. [Discovery cases](../../tests/test_revision_discovery.py) cover clipped blocks, unsupported content and overflow. The Run harness exercises interruption before comparison separately.

Mounted p9para-4685a697 at e326bb237ec measured 2,884 ms median against 2,830 ms pre-Pi. Prep took 5,507 ms against 5,383 ms. Both page-edit controls passed. Both clarification cases remain unproven and PLAN-CARDS-1 failed selected source and typed playable scene. 92 unobserved. Jev 1.14.0 used 11 calls (13,169 input and 1,635 output tokens) and gpt-6-luna five (10,165 input and 765 output). Price unavailable. Verified seed and reader cleanup.

Review found that clipping indentation or trailing spaces could hide a competing paragraph. Preserve those bytes and allow only separator line breaks at read edges. The regression tests require both competing paragraphs before clipping and no comparison after clipping.

[Production 26772993f42](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49384733256) passed the matched question and correction in a fresh chat. Unrelated Build found the original without its name (13.47 s) and offered the basalt arch (5.67 s). GM Run accepted “Do it” in 11.22 s with one writer, one receipt and one ingestion job. The answer paraphrased a full-page citation. Harbor chronicle went from 3 to 4. Only the final sentence in its middle paragraph changed. After reload a repeat returned the same link in 1.81 s without a writer. The link opened the correct paragraph. Maelthor and Quayside stayed at 2 and 3. Moon Bridge stayed at Run revision 2, identical progress and playable content, with no edition changes, reviews or scene proposals. Jev 1.14.0 used seven calls (24,646 input and 4,947 output tokens), gpt-6-luna three (5,637 input and 747 output). Cost unavailable. A fresh GM Run conversation quoted the changed sentence in 14.39 s. Both citations matched revision 4, and Passage 2 opened Harbor chronicle (lines 3–4). Jev 1.14.0 used three calls (16,584 input, 3,276 output), gpt-6-luna one (2,919 input, 78 output). Cost unavailable. Ingestion job 37354 published three nodes but has no completion timestamp. Final ingestion and cleanup remain open.

### P9b.3 Offer a correction from GM Run

Run uses the shared offer format for a GM discussing or reading a source with prior dialogue or citable evidence. The writer must quote the current correction and an earlier visible account. The server checks these against the admitted message and the same dialogue shown to the writer. Guests, explicit references, scene handoffs, clarification and rules work retain their existing formats.

The [HTTP cases](../../tests/test_plan_jev_harness.py) propose and amend in Run, return to a blank workspace and accept twice. Require one revision with the amended wording and identical Run snapshots. [Conversation validation](../../apps/live-control-ui/src/shared/surfaceNativeProtocol.test.ts) rejects a mismatched quote, a following discussion segment or a scene proposal.

Mounted p9offer-a2993d2c at 7f2950f27ef measured 2,694 ms median versus 2,830 ms pre-Pi. Prep took 5,145 ms versus 5,383 ms. Both page edits passed. Clarification judgments remain unproven and PLAN-CARDS-1 failed selected source and typed playable scene. 92 unobserved. Jev 1.14.0 used 11 calls (13,169 input and 1,635 output tokens), gpt-6-luna five (10,165 input and 666 output). Price unavailable. Seed and reader cleanup verified.

Independent review caught a valid acknowledgement preceding an amended offer. Both Run validators now allow that order and still reject discussion after an offer. Recheck through HTTP delivery, retained history and client validation. The prior edit’s open publication has four ambiguous identities and two missing relationship endpoints. These remain deferred until the evidence changes.

[Release f7a85f2ca42](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49388527642) activated the expected image. The final check failed resolving the hostname on the GitHub runner. Repeating both probes externally returned readiness 200 and current-user 401 signed out. The existing browser showed guest mode. The reverse signed-in test remains open.

### P10a Retire the live query transport

The [session endpoint](../../apps/live_control_server/routes/live.py) already returned 410 after GM authorization for any Graph context. The old Hermes caller required that context. The only browser caller, ChatModule, sends ordinary live questions. Remove the Hermes serializer, history parser and runtime arguments here. Preserve validation and GM authorization before returning 410 for Graph requests. Reject backend selection, unsupported context and legacy session pointers before a command can reach a session. Keep managed Worlds out of the session packet.

Focused checks covered Graph retirement with campaign, World and object scope, malformed input, authorization order, session writes and evidence snapshots (22 passed). Client checks covered the request body, credentials and chat (12 passed). Production UI build passed. Internal dispatch removal and signed-in verification remain separate.

Review caught an unscoped World Run returning 410 for the retired backend before validating the unsupported surface. Restore 422 for unscoped surface context. The expanded 23 checks include the World Run pin and foreign World case. The Longmont agent benchmark still sends a retired request with a trace flag and requires a sealed campaign revision. P10c owns this migration. Its result remains unproven.

Mounted q10aWire-0b42d12a at 6fdfd1da069 measured 2,798 ms median against 2,830 ms pre-Pi. Prep took 5,616 ms against 5,383 ms. Both page edits passed. Both clarifications remain unproven. PLAN-CARDS-1 failed selected source and typed playable scene. 92 unobserved. Jev 1.14.0 used 11 calls (13,169 input and 1,635 output tokens), gpt-6-luna five (10,165 input and 717 output). Pricing unavailable. Seed and reader cleanup verified.

[Production 4432c909b2d](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49391268082/attempts/2) passed activation, readiness and signed-out authentication. The first attempt timed out connecting before staging. Verified the predecessor was still healthy before retrying.

### P10b Remove session dispatch

The [session service](../../apps/live_control_server/services/live_agent_loop.py) has two callers, the live session endpoint and the C2 smoke runner. Both supply a session and a question. Remove Graph prompt injection, backend selection, history, pointers and runtime creation. Session answers count only evidence actually admitted. An optional thread identifier cannot confer prior context. The old Graph response harness now requires an explicitly supplied runtime and has no production caller. The separate Adventure consultation and general fallback remain P11 and P12 work.

Review the two service files first. The large deletions in tests remove direct calls to the eliminated session arguments and their host stubs. Keep independent Graph grounding, scope, citation, unavailable-provider and trace tests. Retain the ordinary session lookup and command tests, authenticated retirement and isolation. The focused selection passed 57 checks including manifest retrieval, direct provider doubles, foreign scope, Graph citations, session freshness and World Run validation. No benchmark rubric changed.

[PR #7112](https://github.com/Drakosfire/DungeonMindBuddy/pull/7112) passed independent review and 41 integrated checks on the recovery base. [Production bd9a9f4dcb6](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49404146909) served the disposable World Graph (49 loaded objects) and opened Harbor chronicle lines 1–2 inline from saved Build history. The [D12 record](../Roadmaps/ROADMAP-conversation-recovery.md#d12-release-evidence--december-14) covers the live turn and cleanup.

Mounted q10bWireCurrent-989be023 used manifest 01a78905d7530af22b2293f7675f5b6c7031560990c223da17561356a605043b. Median 2,499 ms against 2,830 pre-Pi, Prep 5,418 against 5,383. Both PAGE-EDIT-3 cases passed. CLARIFY-1 and CLARIFY-2 remain unproven. PLAN-CARDS-1 still failed selected source and typed playable scene. 92 unobserved. jev-1.14.0 used 11 calls (13,169 input and 1,635 output tokens), gpt-6-luna five (10,165 input and 762 output). Cost unavailable. Fixture cleanup verified.

### P10c.1 Longmont evidence boundary

The [original gauntlet](https://github.com/Drakosfire/DungeonMindBuddy/commit/8b1e7ca37053a84095e3f94aa8c6b70db426fd0a) requires the same Session 10 revision for all sixteen questions. Preserve that comparison separately from the [authored cutoff diagnostic](../../evals/README.md#current-stack-longmont-source-diagnostic). The original ledger and C2S22 candidate were available locally and compared byte for byte. No historical score is claimed.

Search terms can include rubric concepts. The old evaluator included the echoed search terms in the answerable text and allowed terminal head as an evidence revision. Score only projected facts and verified passages. Check each snapshot against the historical campaign and head, stop on mixed revisions and preserve the offending response before dispatching another question. Native source reads omit the snapshot. Chain them to a pinned anchor, evidence reference and artifact. The provider migration remains separate.

[PR #7114](https://github.com/Drakosfire/DungeonMindBuddy/pull/7114) merged at 0bbf74d8579 after independent review and 49 focused checks. Malformed native records, diagnostic errors and unnamed identifier fallbacks no longer earn evidence credit. Both hosted classification checks passed.

### P10c.2 Historical fixture recovery

The original loopback port no longer held the accepted database. Reconstructed it privately with Buddy 26e40f1eb108544516160a97acc6627fac3fe39d and its DungeonMind pin 63ec810a02f18c4e25af228f6fdb19d99d12579e. Verified the [accepted manifest](REPORT-DOGFOOD-CONTINUITY-current-corpus-admission-acceptance-v1.md), all 44 candidate digests, 44 original and 44 normalized file hashes. Ran the historical genesis and publication functions in an isolated pgvector PostgreSQL 16 database. No extraction or model calls.

Two attempts stopped at the first mismatched child. Publication creates a random proposal ID and binds the candidate file location. Reused the ledger proposal IDs and original candidate locations at prepare time, with separate scratch copies for writes. The final replay independently produced all 44 matching proposal digests and child revision IDs. Restored the private dump into a separate database and verified every parent edge from genesis through the terminal head. Stopped the disposable container.

| Verified item | Value |
| --- | --- |
| Session 10 query revision | `rev:6d15a3f9f7d2208d444df1097db0166a` |
| Terminal lineage head | `rev:cce8d24621d65a018d3e2922552f56f2` |
| Private replay script SHA-256 | `68d034bcf287aff103f247a028760229a58d5501b5469dc65eeb2f08dbe51c91` |
| Private dump SHA-256 | `1093329c8d931dd1394ce295fc7a81c5619c442e769d5af0bd41439dc74406c6` |

This verifies historical input only. The legacy graph payload and current native statement reader have different storage contracts. Require proof of the question's actual campaign and revision at the retrieval boundary before scoring Pi.

The restored copy was migrated from 0007 to 0025 using DungeonMind 74ec4886a08c. The current reader refused the pre-migration database because it lacked the publication admission catalog. With read-only transactions on the migrated copy, the historical reader and current compatibility decoder agreed on semantic witness `655eda0c4112be556328361794a195c66eea14aa8c3118add7f9338c71f33d01`. The 316 objects and 136 relationships reference 133 evidence records. None declares an openable source. Only one of eleven referenced source pairs exists in the source catalog. The current direct reader returned the right Campaign 1 snapshot but no results for Torbin or for the exact Caelynn and Captain Lysandra object IDs. The Campaign 2 payload lookup found Mireward. These direct diagnostics cannot establish HTTP readiness or a Pi score.

Run the gauntlet with `--authority-only` and `DUNGEONMIND_WORLD_GRAPH_AUTHORITY_DATABASE_URL` set to the isolated loopback restore of `dmb_current_corpus_acceptance_v1`. The evaluator checks the 44-session ledger and records only redacted database identity and historical diagnostics. The URL must include the explicit port. Neither the diagnostic payload nor the ledger belongs in the prompt.

### P10c.3a Original recap paragraphs

The acceptance database retains six party-registry references and 127
recap references at Campaign 1 Session 10. The original publisher built
each recap evidence ID from the artifact and paragraph span. Its
[export fallback](../../apps/live_control_server/integrations/dungeonmind/contribution_mapping.py)
bound the ID to a revision with no openable locator. The missing catalog
entries do not imply the original Markdown is gone.

On a fresh disposable restore of the verified dump, the
[authority check](../../evals/graph_benchmark/historical_fixture.py)
matched all ten original file hashes, rebuilt the canonical paragraph
index and regenerated all 127 exported IDs. The ordered canonical witness
is `86c7052a2f1eb30a05571d0d2f868e2c3f2ac3f3e411c9b1c981e6ab496daf1d`.
The 45-revision chain and Session 10 semantic witness above matched.
59 focused evaluator tests passed. No model calls or model cost.
The temporary database was removed.

This is offline provenance only. Native openable count remains zero.
Keep these paragraphs out of prompts and evaluator scoring. Next verify
the retrieval owner can resolve the sealed campaign snapshot and return
the corresponding authorized facts and passages. Do not rewrite the
accepted revision, infer an opening grant from an ID or use current head.

### P10c.3b Campaign exclusion diagnosis

After [#7151](https://github.com/Drakosfire/DungeonMindBuddy/pull/7151),
restore the verified dump into a temporary loopback database, migrate the
copy to 0025 and compare the direct GM projection and Torbin search for
Campaign 1 at the Session 10 pin. For the second read, use the ten original
registry descriptors and byte-verified Markdown bodies. Put their mapped GM
artifacts and historical source revision IDs into the disposable source
catalog only. Reopen the reader and recheck the accepted chain.

| Observation | Accepted copy | With ten recap pairs restored |
| --- | ---: | ---: |
| Recorded source pairs | 1/11 | 11/11 |
| Objects with unknown scope | 310 | 0 |
| In-scope evidence domain rejections | 6 | 132 |
| Admitted objects / relationships | 0 / 0 | 0 / 0 |
| Torbin hits | 0 | 0 |

Both searches returned the exact Session 10 revision. The chain and recap
witness matched after the comparison. Rejections are counted by the reader,
not one per evidence reference. The disposable database was removed.
No provider calls. No benchmark answer score.

The historical export bound evidence to `other`. The verified recap
producer binds it to `session_recap`. DungeonMind [requires both domain
fields to match](https://github.com/Drakosfire/DungeonMindBuddy/commit/d94822f7681da440fdeea981662383980bfbcaf9#observable-split-buddy-651-witness).
The [recap admission repair](REPORT-DOGFOOD-CONTINUITY-recap-source-provenance-admission-v1.md)
covers later publications. A catalog backfill alone cannot repair this pin.
A new publication changes revision identity. Keep that comparison separate.
The direct diagnostic does not establish mounted native HTTP or Pi behavior.
Preserve the original transport check and report historical answerability
as blocked pending an authoritative historical provenance resolution.

### P11a Saved clarification identity

Fresh Adventure Prep selections already use Plan turns. The local operator can still reply to a historical selection question through the separate consultation endpoint. Hosted access has no corresponding POST. The editor also filters by its current action page. Removing that UI dependency belongs to P11b.

The server previously searched the latest 50 same-basis actions under update locks and could reconcile unrelated leases. Read the saved question directly in a read-only transaction. Use the same checks again under the predecessor lock at freeze. A second answer cannot take over an interrupted successor. Missing anchors require a fresh selection.

21 focused checks passed, including a question outside the latest 50, reversed selection, stale pointer, competing successors and a mounted synthetic clarification followed by an inert proposal. The mounted case exposed missing tracing and request assumptions at provider entry. It uses a worldbuilding span because a heading alone grants no read authority. No source permissions changed.

Eight current Build controls passed for anchored discussion, entry refusal and interrupted citation recovery. Two older controls in test_agent_build_governed_graph.py fail before the changed lifecycle. The answer case lacks GM authority and the stale-source case expects a filesystem path on database content. Keep both visible as fixture gaps. This slice does not establish Pi consultation or live acceptance.

[Production 299f38bc71b](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49412632485) passed both public checks. Signed-in Adventure opened Moon Bridge with an editable composer and enabled New conversation. No conversation was created. The separate local action route cannot be exercised through hosted Prep.

Mounted p11ahead-6c61aa16 at 9bc7e9db5e5 measured 2,866 ms median against 2,830 ms pre-Pi and Prep 5,570 ms against 5,383 ms. Both PAGE-EDIT-3 variants passed. Both CLARIFY cases remain unproven. PLAN-CARDS-1 failed selected source and typed playable scene. 92 unobserved. Jev 1.14.0 made 11 calls (13,169 input, 1,636 output), gpt-6-luna five (10,165 input, 683 output). Cost unavailable. Verified seed and reader cleanup.

### P11b.1 Plan turn handoff

A local GM can submit a saved question through the existing Plan turn with an explicit current-page edit. The capture binds the prior action, question result ID and original directional anchor. Keep the ordinary World turn key for retry and browser history. Persist the predecessor on the reservation and terminal result. App reads the original instruction and question under the matching active pointer and adds their words to dialogue. Lock the predecessor and check again when reserving the proposal. Both consultation and Pi reservations participate in the same single-successor check. The writer receives the dialogue without host IDs. Unrelated captures keep their original serialized shape.

32 focused checks passed. The [Pi turn cases](../../tests/test_plan_jev_authoring.py) use a real saved question, the current placement catalog and synthetic transports. Replaying the original turn reopens its inert proposal. After completion or an uncertain writer outcome, a competing turn cannot send another decision or writer request. A changed conversation blocks reservation. The editor switch and browser acceptance remain open.

The browser checks the proposal key against the original turn on delivery and reload. The first server draft reused the clarification ID, which would break both checks. After correcting the key, verify competing answers with different valid World keys. Check hosted GM refusal before reading the question and legacy refusal after completed or indeterminate Pi attempts.

Mounted p11b1head-83d58941 at 3f54bedcf9c measured 2,701 ms median against 2,830 ms pre-Pi and Prep 5,797 ms against 5,383 ms. Both PAGE-EDIT-3 variants passed. Both CLARIFY cases remain unproven. PLAN-CARDS-1 failed selected source and typed playable scene. 92 unobserved. Jev 1.14.0 made 11 calls (13,169 input, 1,636 output), gpt-6-luna five (10,165 input, 740 output). Cost unavailable. Verified seed and reader cleanup. The cohort does not exercise the local historical reply key. Targeted cases cover its correction.

Four adjacent Rules cases expected another decision after the final public Rules selection. Verify the exact last offer, the durable exhausted stop and no additional calls on replay. The writer still has to produce the proposal from the Rules support.

### P11b.2 Editor handoff

[Server deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49416055769) served healthy 075ea4e3f229. Only local operators can answer historical consultation questions. Reply restores the directional selection and carries the question in the sealed Plan capture. Use the ordinary turn, recovery envelope and saved suggestion. Remove the parallel submission and temporary review. Historical proposals keep their evidence.

155 proposal, parser and review checks and nine mounted conversation checks passed, including failed selection restore, a short reply outside the latest actions and unknown delivery. TypeScript and Vite passed. Two additional history checks also fail on unchanged 075ea4e3f229 (five reads versus one and paragraph identity after detail hydration). Track those independently. Hosted GM verification cannot prove a local operator reply.

Independent review exposed three paths outside the original click. Disable evidence shortcuts while the answer is linked. On reload, query successor ownership for the page of questions together, including indeterminate reservations. Exact turn history carries a saved reply flag so neither light nor expanded Retry can reuse the answer on today's selection. The original envelope still owns recovery. Four server and 16 mounted conversation checks passed including ordinary explicit retries. Both hosted New conversation and text entry were enabled after the server deployment on Moon Bridge. Discard p11uihead-7da707d2 because source changed during capture. Its temporary seed and reader were removed.

Mounted p11review-67b2af9c on fb41580fc0c had median 2,777 ms vs 2,830 pre-Pi and Prep 5,648 vs 5,383. PAGE-EDIT-3 passed both variants. Both CLARIFY cases remain unproven, PLAN-CARDS-1 still misses selected source and typed playable scene, 92 unobserved. Jev 1.14.0 had 11 calls (13,169 input, 1,635 output), gpt-6-luna five (10,165 input, 800 output). Price unavailable. Verified cleanup.

In the local browser the unmatched draft refused restoration. The matching reverse selection restored, blocked both evidence shortcuts and sent once. Turn 05cddbbf asked for the location again (five calls, 6,008 input, 801 output, price unavailable). Both scope observations recognized an edit with unstated location. The final source decision explicitly selected the only offered span. Preserve historical placement decisions. For new saved replies only, accept this combination when there is no other destination, locator or scope conflict. Require the original question, explicit write, sole selected span and exact capture throughout replay. Five focused server checks passed. Both disposable databases were removed.

[Editor acceptance](https://github.com/Drakosfire/DungeonMindBuddy/pull/7118#issuecomment-7717346403) passed with a single writer and one successor to the saved question. The first cold read shows the answer in chat. Opening Trace restores the suggestion. Save changed only Mira to Elin, confirmed on reload. New conversation and typing remained enabled while the consumed question was disabled. Suggestion controls fit desktop and 390 px with readable text and visible Save. Verified removal of the disposable database and its test conversation. [Hosted deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49419590758) served healthy 09032fcaf4b0. Signed-in Moon Bridge enabled New conversation after history and Send on typing. Cleared the unsent draft.

### P11c Retire World Plan submission

The ordinary Plan turn owns World edits. Remove POST /api/live/world-plan-edit/propose, the separate model calls including Hermes consultation, the client, and dispatch-only tests and mocks. Keep the independent session document route, frozen records, exact evidence targets, prompt and terminal diagnostic reads. The archived action producer cannot be invoked to replay history.

Review the route and service deletions together, then the removed client and spies. The replacement checks cover an absent POST, protected GETs, frozen proposal and clarification citations, one Pi successor and unknown writer recovery. The existing source isolation test now requests its disposable database fixture. 44 focused server checks, eight historical cases with overlap and 20 mounted client checks passed. TypeScript and Vite passed.

Mounted p11cretire-852578d9 at b50b77bec0b measured median 2,571 ms against 2,830 pre-Pi and Prep 5,648 against 5,383. PAGE-EDIT-3 passed both variants. Both CLARIFY results are unproven, PLAN-CARDS-1 still lacks selected-source proof and the typed playable scene, 92 unobserved. Jev 1.14.0 made 11 calls (13,169 input, 1,635 output), gpt-6-luna five (10,165 input, 739 output). Price unavailable. Verified seed and reader removal. Review caught a stale CI inventory entry for the deleted producer tests. Keep the separate storage tests registered.

[Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49421816876/attempts/2) served `20fca6cf340` after a connection timeout before staging. Signed-in Adventure reloaded the test Moon Bridge Plan. New conversation was enabled. Typing enabled Send and clearing disabled it. No live message submitted. The historical operator reply and Save check used the isolated local browser in P11b.

### Saved Build input

Mounted `inv2-e0379066` at `9e437fbc2cd` (coverage SHA-256 `6a6e41f3ffab9dd210eeeac9d8550195d3c327b0245e744dc2fc9531d918cdf0`) recorded both Build clarifications entering the committed Page reader, the generic saved-source serializer and the Hermes pointer store. This does not establish model exposure. Pi consumes the typed execution adapter. Bypass the unused assembly only where admission already requires the Build Jev harness. Preserve the durable segment, World access, source checks and provider admission.

Instrumented median 2,683 ms, Prep 5,944 ms. Jev 1.14.0 used 11 calls (13,169 input, 1,635 output), gpt-6-luna five (10,165 input, 825 output). Earlier diagnostic `inv1-c8de9764` used the same Jev counts and five writer calls (10,165 input, 854 output). Its clarification captures predate the client ID guard and cannot replay under it. Prices unavailable. Both runs removed the seed and reader. PAGE-EDIT-3 passed both variants. Both CLARIFY results are unproven. PLAN-CARDS-1 lacks a typed scene and source proof. 92 cases unobserved.

Separate checkpoint test debt remains. The unchanged `test_pending_build_checkpoints_native_sources_and_settles_before_writer[None-False]` crashes in its guard at `events[-1]` on both 08f5cd1ef45 and this slice, before the first event. The 16 variants failed in the candidate run. Local diagnosis also found its owner spy does not accept `allow_saved_page_ballot` and its admission count mixes in projections. Repair the instrumentation and rerun all variants without relaxing checkpoint invariants before final acceptance.

[#7123](https://github.com/Drakosfire/DungeonMindBuddy/pull/7123) [deployed](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49426100981) at `3694458a480`. 23 focused checks passed. Mounted `natin-adbaaab6` on 9f7ed6753ab omitted generic assembly and session resolution on both clarification cases. The committed snapshot read remains. Median 2,813 ms vs 2,683 instrumented before and 2,830 pre-Pi. Prep 5,277 ms. No demonstrated latency improvement. Same five action verdicts. Jev 1.14.0 made 11 calls (13,169 input, 1,635 output), gpt-6-luna five (10,165 input, 670 output). Price unavailable. Verified disposable seed and reader cleanup.

Signed-in Build on the saved Harbor chronicle asked one conflict question when the bakery tone was settled. Reload restored the question and enabled New conversation. Typing enabled Send answer. No second turn submitted. The 6.4 s trace recorded one Jev 1.14.0 call (1,370 input, 182 output, estimated $0.000058) and one gpt-6-luna call (1,156 input, 111 output, price unavailable). Deleted owned chat `d2b72161-fae2-44f0-856d-15f04503e4e6`. Buddy reported one permanent deletion with no failures or skips and no remaining loaded title match.

Checkpoint follow-up resolved the 16-case test debt above. The two successful paths reopen the original citations and compare the provider request with the stored writer authorization. The other 14 interrupt admission, commit, acknowledgement or the guard. Initial discovery now has separate authorization and observation. Navigation projections are counted separately from locked admissions. The test compares the optimized writer settlement against a rolled-back full write and excludes the reference decode from production timings. Pi authorizes the writer directly, so interruption now targets that transaction and its prior checkpoint. This does not replace the deployed process-loss proof.

### Playable scene review

A local browser selection included the preceding block separator. Accept that range only when it contains no preceding text. In the exploratory mounted sample `scene1-478f21cc`, the old v1 marker satisfied the card shape check but Adventure showed no scene after Save. Use the current v2 Opening Beat and Scene with separate identities derived from the recorded decision. In a fresh disposable browser Plan the original heading remained, review showed Ferry Bell, Save added one Contents entry and opening that entry after reload displayed the scene. Twenty focused Plan checks passed. No scoring change. Selected-source exclusivity still needs independent evidence.

Mounted `scene2-616b4d3f` accepted the v2 manifest but failed rendered review because the generic Beat title preceded the requested title in the editable suggestion. The editor now shows placement separately and only edits the Scene. The browser retained a body edit through Save and reload in a fourth disposable Plan. Review commands preserve the original selection on recovery and compare the exact reviewed replacement to the submitted document before confirmation. The decision test rejects both an omitted format and an altered one against the actual response proof.

At `6c2f4e7d78c`, mounted `scene3-7ed4999d` passed scene rendering, exact selection, typed scene and unchanged saved Plan. Selected-source exclusivity remains unproven. Both PAGE-EDIT-3 variants passed. CLARIFY-1/2 still need meaning and side-effect proof. Median 2,677 ms vs 2,830 pre-Pi, Prep 4,742 vs 5,383. Jev 1.14.0 used 11 calls (13,249 input, 1,665 output), gpt-6-luna five (10,196 input, 524 output). Price unavailable. Disposable databases removed. The separate recovery check advances the saved Plan after Prepare, rejects stale confirmation and retires the inspected attempt exactly once without changing the new revision or moving the Scene.

[Deployment of #7129](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49433701421) staged a single-paragraph scene correctly. Save stopped at review revision 3 with zero applications. The browser selection with a leading separator had passed locally. Selecting only text inside the paragraph left an empty paragraph before the Beat in editor JSON, invisible in serialized Markdown. Reproduced both with and without a preceding heading. The Plan editor now replaces the entire selected final paragraph for a Beat and Scene fragment. Keep the server's exact-copy checks.

[Whole-paragraph fix #7134](https://github.com/Drakosfire/DungeonMindBuddy/pull/7134) shipped at [0c332a4eab4](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49435356875). The original signed-in Ferry Bell turn survived deployment. On reload, opening Trace loaded the full turn and restored the retained review. Save succeeded without resending the request. After another reload Adventure showed one navigable Scene with both Read Aloud and GM Note. Read-only checks found one turn, one saved application from revision 1 to 2 and one Scene marker. The disposable Plan was moved to recoverable Trash. Five local browser databases were removed.

The original response took about 14.4 s to report final writer usage. The writer reported 3,771 input and 270 output tokens. Total cost unavailable. These deployment checks do not establish worker loss during an active provider call or prove selected-source exclusivity. Keep both gates open.

History still hides retained Plan suggestions behind Trace. The light row renders the answer. Only inspection loads the full proposal and mounts the review. Expose a scoped resume action on eligible saved replies without loading full history or resubmitting the request.

## Selection-only Plan writing

For an explicit sole-source rewrite of a captured selection, Jev can choose
`selection_only` on the existing Plan intent call. This uses the existing
no-search path. The host retains the complete editor and saved revision for
placement and conflict checks. The writer receives the current request and
selected text without history, source aliases, saved blocks or surrounding
draft. Ordinary edits retain their context. This restriction concerns writing.
The earlier intent decision can still see the Plan title and dialogue.

Check the outbound writer request and replay for ordinary prose and Scene
replacement. Keep PLAN-CARDS-1 open until a mounted observation independently
establishes both writer input and absence of unrelated acquisitions.

At 80d750d1fe6, mounted sample `restrict3-e542a3e1` recorded a selection-only
opening vote and one writer call for Prep. The proposal passed all card checks
except source exclusivity (unproven). Both PAGE-EDIT-3 cases passed. CLARIFY-1/2
remain unproven on meaning and side effects. Median 3,085 ms vs 2,830 pre-Pi,
Prep 5,683 vs 5,383. Five gpt-6-luna calls used 9,419 input and 717 output tokens.
Eleven Jev 1.14.0 calls used 13,291 input and 1,672 output tokens. Full cost
unavailable. The lab removed the seed and reader. Review found that changing
to clarification could restore the full context. Keep the restriction through
fallback and require exactly one matching prose message for that path or three
JSON messages for editing. Reject extra or multipart history on replay.

### Selection-only release proof

[PR #7138](https://github.com/Drakosfire/DungeonMindBuddy/pull/7138)
passed 38 focused checks and independent re-review at `a3eaa25d099`.
Mounted `restrict8-cad4c554` retained the same five verdicts. Median 2,997 ms
versus 2,830 pre-Pi, Prep 4,455 versus 5,383. Five gpt-6-luna calls used
9,419 input and 564 output tokens. Eleven Jev 1.14.0 calls used 13,291 input
and 1,672 output tokens. Full cost unavailable. Seed and reader removed.
The first activation stopped before cutover because I supplied the serving
digest in the image ID field. After checking the running image, I corrected
that field and [deployed dde2b2d4794](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49439648498).

Signed-in Adventure showed a one-sentence past tense replacement for Leda's
selected paragraph. During loading it briefly asked to open the original page
while already on that page. The inline review then appeared without navigation.
Dismiss left the original text intact. The one completed turn had one writer
authorization with no native read IDs. The stored request matched the authorized
hash. It contained the selection once, neither distinctive term from the other
paragraph, and no saved Plan blocks, authored sources, history or session evidence.
This verifies the writer input on this turn. It cannot exclude acquisition
attempts outside the recorded reads. Keep PLAN-CARDS-1 open.

Both disposable Adventures went to recoverable Trash. The browser's
**Delete selected permanently** control immediately deleted Ferry Bell 7129
(`2cb2bde7-494f-452c-aa75-4413d86071ea`) and Narrow 7138
(`17adf43f-a322-482b-acda-f9aa36305834`). I expected a second dialog and
clicked without the required batch confirmation. Treat this control as final.
Buddy reported two deletions, zero failures and zero skips. A read-only
check found zero conversation and turn rows for each ID and the prior 7123 ID.

### Mounted Plan writer messages

Reassessed disposable copies of three original PLAN-CARDS-1 captures using
the retained SDK request, without changing pinned reports or calling providers.
The pre-Pi `baseline-cb1c3242` (before turn inventories) and `scene3-7ed4999d`
both exposed the saved blocks, draft and authored sources. These are now
observed failures on reanalysis. The #7138 `restrict8-cad4c554` request
passed the message check. The overall source restriction remains unproven.
Two focused assessment and registration tests exercised missing, extra,
altered and ambiguous evidence. No product route or rubric changed.

### Plan source attempts

[Writer messages #7143](https://github.com/Drakosfire/DungeonMindBuddy/pull/7143)
cannot detect a lookup whose result is discarded. The prior process inventory
included `recent_session_evidence`. The Plan work resolver calls it before
the opening decision, fetching up to three ended sessions. Test this on
the actual mounted request. Record reader starts under the propagated request
context independently of the returned rows, writer and product trace.
A coincident call on a worker lacking that context cannot establish failure.
Keep zero observed starts unproven. Six focused checks include alias calls,
exceptions, worker attribution and mismatched inventory.


### Deferred Prep session reads

Mounted run `readj2-db2d4d32` at c0479d00f1af recorded one recent-session
query on a selected-only rewrite despite a clean writer request. The other
two PAGE-EDIT-3 cases passed. Both clarification cases still lack independent
meaning and side-effect proof. Median elapsed time was 2,714 ms (pre-Pi
2,830), Prep 4,597 ms (5,383). Five gpt-6-luna calls used 9,419 input and
525 output tokens. Eleven Jev 1.14.0 calls used 13,291 input and 1,672
output tokens. Complete cost unavailable. The disposable seed was removed.

Ordinary Prep now waits for the existing source decision. Only source-needed
turns load recent reviews. The catalog records World, run, review revision and
digest without changing the original request identity. Recovery reads those
revisions and rejects changed content. Explicit sources keep their admission
references. Focused tests cover a later review, a corrupt digest, duplicate
and foreign pins, and the saved-page boundary. A clean mounted sample still
needs independent proof of all reads.

At 009d8bfc1a7, mounted run `late4-63217172` observed zero source starts
and a clean writer request. PLAN-CARDS-1 remains unproven on source isolation.
The two edit variants passed. Clarification gaps and 92 unobserved cases
remain. Median 2,703 ms, Prep 5,576 ms. Five gpt-6-luna calls used 9,419
input and 630 output tokens. Eleven Jev 1.14.0 calls used 13,291 input
and 1,672 output tokens. Full cost unavailable. Seed cleanup verified.

Independent review found a retained citation could disagree with its review
pin. The shared native Turn check now compares session excerpts and summary
supports to run, revision and digest from either admission or the catalog.
The source-required fixture quotes a reflection through the real writer
contract, reloads the answer and rejects missing or altered pins.

### Prep release 7147

[PR #7147](https://github.com/Drakosfire/DungeonMindBuddy/pull/7147) shipped
at [879c16273a2](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49445403978).
Nine focused checks passed after the citation repair and independent re-review.
Final mounted run `late8-649f2542` at 4edf7d0dd6d repeated zero observed
source attempts and selection-only writer input. PAGE-EDIT-3 passed both
variants. PLAN-CARDS-1 still needs independent source isolation proof.
CLARIFY-1 and CLARIFY-2 still need meaning and side-effect checks. The
sample leaves 92 cases unobserved. The seed was removed. Median elapsed
time was 2,909 ms versus 2,830 pre-Pi. Prep took 5,270 ms versus 5,383.
These samples do not establish a speed improvement. Five gpt-6-luna calls
used 9,419 input and 668 output tokens. Eleven Jev 1.14.0 calls used 13,291
input and 1,672 output tokens. Complete cost unavailable.

Signed-in Adventure Prep proposed a past-tense rewrite of the selected ferry
sentence. One completed turn `b0f72274-b9f0-4bb0-8c5d-b664503066b7`
had one writer authorization with zero native read IDs. The verified request
included the sentence once, no unrelated kite or watchtower text, no committed
Plan blocks and no session evidence. Dismissing preserved both paragraphs.
The disposable Plan went to recoverable Trash. After a transient session
check failed, Retry restored history. Buddy reported one deletion, zero failures
and zero skips. Readback found zero conversations and turns for
`0ddcac2d-c85a-495f-afdd-5e2ab5b7c384`. This verifies selection handling.
Review changes and citation recovery were exercised locally.

## Mounted discussion comparison

#7155 ran seven mounted turns across six of 96 cases. Control
`discpre-3b7cd57f` used product code at `e9b48efe926` with the evaluator
from `1e82b961558`. Pi used `disc1-b85d0aff` at that evaluator commit.
Both used the same UI bundle `fec4bb7075`, inventory `5eeea2ff16` and
dependency pins. Reviewed manifest hashes begin `cdacafde4429` and
`6e12ebf32505`. The later failed-turn Writer task check affects neither run.

Both gave two ways to move cargo without bridges and explained the unseen
visitor using the cups. Both asked for tone and conflict when both were
missing and only conflict when tone was supplied. Separate offline review
of these four mounted replies satisfied the meaning checks. Neither run
showed an unwanted edit. Incomplete side-effect journals keep all four
unproven. Both passed PAGE-EDIT-3 including stale target. The control
returned a Ferry Bell heading and callouts that failed the playable scene
check. Pi passed that check. PLAN-CARDS-1 still lacks independent proof
that only the selection reached the writer. Control totals are one pass,
four unproven and one failure. Pi has one pass and five unproven. Both
leave 90 cases unobserved.

| Metric | Pre-Pi | Pi |
| --- | ---: | ---: |
| Median turn ms | 2,742 | 3,603 |
| Prep ms | 6,738 | 5,275 |
| gpt-6-luna calls, input/output tokens | 7, 12,338/1,466 | 7, 11,596/1,409 |
| Jev 1.14.0 calls, input/output tokens | 13, 15,770/1,997 | 13, 16,036/2,034 |

The higher Pi median warrants tracking across repeated samples. One pair
cannot establish a trend. Complete cost unavailable. Both runs verified
seed and reader cleanup.

## Q06 saved Build replay

At `c76cc2416dd`, a fresh writer-disabled saved Build request reproduced
**7/8** on the [four-route qualification](REPORT-shared-retrieval-qualification.md)
fixture, Graph `rev:131d7f948ea7d8b88dec0b7a27fbc912`, epoch 1441.
Only the escape with Ephanna was missing. All 483 citations reopened
exactly (441 assertion and 42 passage citations). The recap audit found
zero violations across 744 observed ranges. This is one question on one
route. The other three rows below use retained traces.

| Route | Assertion bytes | After direct read | After body read | With smaller escape proof |
| --- | ---: | ---: | ---: | ---: |
| Saved Build, retained and fresh | 3,255 | 3,615 | 3,906 | 4,393 |
| World Build, retained | 3,255 | 3,615 | 3,906 | 4,393 |
| World Prep, retained | 3,255 | 3,615 | 3,906 | 4,393 |
| Saved Prep, retained | 3,254 | 3,614 | 3,905 | 4,392 |

These are unions of authenticated byte ranges on one revision. The last
column models adding a proof. In the fresh turn, event 14 consumed 3,255
distinct bytes of the 4,096 allowance. Events 62 and 104 opened adjacent
passages ending at byte 2,326. The required interval starts at 2,423.
Both a 584-byte primary and a 538-byte adjacent proof were published.
Even the latter adds 487 distinct bytes. Appending it would exceed the
limit by 297. This rules out an append-only fix. It does not establish
which earlier selection should change or that a particular read was denied.

Next replay the assertion and passage choices together under the existing
limit. Preserve independent evidence for exposure and its aftermath. Keep
evaluation ranges and names out of selection. Requalify all four routes
against the unchanged 72-item rubric and latency gates.

First Jev dispatch took 362 ms and writer readiness 9,486 ms. Five Jev
1.14.0 calls used 58,895 input and 13,575 output tokens. Cost unavailable.
The local transport intercepted the writer. The disposable App logged
deferred support reconciliation. Read-only Core inventories matched before
and after. A stale checkout pin stopped the first attempt before dispatch.
The successful run pinned current Buddy and matched all four dependency
inventories. Both App clones and the isolated Core were removed.
Local replay `out/pi-q06/saved2` has readback SHA-256 prefix
`c57fe0d80e91` and context stop prefix `5a7fcef6ffd1`.

## Q06 continuation

On the same isolated Graph and source epoch as the saved Build replay,
prefer a shorter adjacent hit when two contiguous passages share a term
but each adds distinct query evidence. Trade only the final unprotected
single-term match already represented in that pair. Preserve the byte
budget, original fallback and session-specific selection. The offline
15-question ranking comparison changed only Q06. The 584-byte follow-on
replaced a 1,833-byte hit. The other 14 comparisons measure ranking only.

| Writer-disabled Q06 | Items | Exact reopens | Audited ranges | Ready ms | Jev calls | Input / output |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Saved Build | 8/8 | 539 | 823 | 9,160 | 5 | 58,609 / 13,388 |
| World Build | 8/8 | 432 | 651 | 8,728 | 7 | 110,032 / 22,904 |
| World Prep | 8/8 | 432 | 651 | 7,449 | 7 | 110,652 / 23,128 |
| Saved Prep | 8/8 | 410 | 597 | 6,564 | 6 | 70,595 / 14,447 |

Zero audited violations. Saved Build used 3,881 distinct bytes on the
affected recap. The matched runs differed in Graph selections. Of the
441 earlier assertion reads, 21 were unavailable and 76 new ones appeared.
All eight registered items reopened. This does not establish unchanged
precision or a latency trend. Jev 1.14.0, cost unavailable. Both Core
inventories matched before and after. See local `out/pi-span` for
`base2`, `recheck`, `try1` and `routes`. Full 15-question qualification
on each integrated route remains required.

## Amended founding account

A signed-in Build conversation accepted a correction on an unrelated page.
The amendment quoted the previous offer verbatim. That proposal had one
Graph citation, but the amended offer had none. Acceptance reached the
discovery limit. The next instruction, now on the right page, used generic
page composition and received an unavailable target. The original request
reached the writer. Only its selection-dependent retry stopped locally.

Read-only verification found one matching workspace revision behind seven
Graph witnesses. Two contained a single sentence broken across a blank
line. Other witnesses covered unrelated sections. No user edit was replayed.

A recorded amendment quoting the entire pending proposal can retain its
cited account. Keep the new offer and correction. Reopen the cited
evidence on acceptance. For a single Graph claim, a unique six-word
quotation across two complete plain blocks may nominate one passage
for the existing comparison. It cannot select itself. The Page owner
checks the boundary again under lock. Leave the rest of the document
and any protected layout untouched.

102 focused checks passed including amended Graph acceptance, source
withdrawal, Markdown boundaries, write authority, stale targets and lost
acknowledgement. The disposable App database was removed. This does not
change previously stored failed turns or establish signed-in write proof.

### Retry without selecting text

Release [49457149370](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49457149370)
passed after two connection timeouts before activation. In a read-only
transaction the deployed resolver matched one clean revision and one
candidate spanning both blocks. This verifies nomination, not a save.

Retry on the unchanged page supplies fresh paragraph boundaries and no
page-wide or append offer. Continue with selection and image edits still
require selected text. Check the original draft, editor, conversation,
fresh operation and settled predecessor before accepting the new attempt.
Only the immediately preceding failed placement after an accepted,
unresolved amendment can reopen its lost citation on this route.
Require a fresh response decision, current access, the same page and
revision, and the normal locked passage checks. Never resend on refresh.
No new UI control or persistent recovery state is required.


### Full-document founding account

A signed-in test in a disposable World quoted one founding sentence
across a blank line. Buddy retained the correction through a second
offer and recognized acceptance. A single full-document citation put
the two halves into competition. The follow-up asked for a page title
while the page was open. No change was saved.

With one full-document read, require a unique literal quotation of both complete
blocks inside that read before offering them together for comparison.
Preserve the existing source checks, comparison budget and locked save.
111 focused checks passed, including duplicate, clipped, partial, punctuated,
three-block and CRLF cases. The disposable database was removed.

### Objective recovery audit

[Production verification](https://github.com/Drakosfire/DungeonMindBuddy/pull/7167#issuecomment-7723292505)
found one saved revision after a new offer. The earlier refusal remains a failed
attempt. The test page was moved to Trash and the owned conversation and all
11 turns were verified absent. The original user conversation was read only.

The [Pi host](../../apps/live_control_server/services/pi_world_loop.py) advances
from a passage comparison to a terminal writer. The [writer contract](../../src/application_state/agent_conversation/revision_output.py)
uses the same null for ambiguity, insufficient scope and an already satisfied
change. The [commit owner](../../src/application_state/agent_conversation/revision_commit.py)
correctly skips mutation. The [completion path](../../src/application_state/agent_conversation/service.py)
can still complete the conversation turn. [Objective projection](../../src/application_state/agent_conversation/revision_objective.py)
then discards the accepted edit because the destination was already resolved.
This explains why repeating the instruction can lose its subject.

[Retained completion](../../src/application_state/agent_conversation/native_completion.py)
requires a unique producing writer. Preserve that invariant. Any intermediate
assessment must have its own acknowledged evidence and recovery rules.
A loop around the provider call would bypass this proof. The broad
[placement fallback](../../src/application_state/agent_conversation/revision_objective.py)
also treats competing passages as a request for a page title. Preserve
[access and revision checks](../../apps/live_control_server/services/revision_selection.py)
while giving Pi the evidence needed to resolve the smaller question.

The [controlled Build benchmark](../../tests/do_it_recovery_benchmark.py)
ran on base `a99680b87a8` with disposable state and synthetic provider
responses. No paid calls. The first measured run took 23.30 seconds
including fixture work. All three identical client replays added zero
writer or decision calls. The database clone was removed.

| First outcome | Wording attempts | Turn | Receipts | Revision delta | Verdict |
| --- | ---: | --- | ---: | ---: | --- |
| Replacement | 1 | Completed | 1 | 1 | Pass |
| Acknowledged null | 1 | Completed | 0 | 0 | Fail |
| Timeout | 1 | Interrupted | 0 | 0 | Pass |

This isolates one execution failure. It does not establish live model
quality, mounted action selection, successful recovery or cross-surface parity.

The inert Pi handoff on base `9c0552c3d01` passed five bundled worker
and ten host checks, including cancellation, repeated reassessment and
unchanged dialogue. No production writer requests it yet. Repeating the
controlled benchmark gave the same three rows in 23.14 seconds, including
the missing save. The clone was removed. No paid calls. Run matched mounted
samples with the writer change that enables the handoff.

### Revision reassessment

The shared writer can return a host continuation only after both ledgers
acknowledge a complete empty replacement. Pi reopens the same passage and
checks authority again. The second authorization binds the exact empty
JSON to the first response digest and the same work, read set and passage.
Only the second response may produce a receipt. Projection uses the evidence
before either call. Accounting retains both. Prep must also check its opening
against that original evidence.

On base `96dc68e8f5d`, the five controlled Build outcomes passed in 35.16 s.
Ordinary success took one attempt, recovery took two, each saved once.
Timeout on either attempt and two empty replies saved nothing. Replays
added zero calls. The checks reject altered proof and distinguish an
unstarted second attempt from SDK entry. 114 focused lineage and revision
checks passed. Fixture databases were removed. Synthetic responses cost
nothing. These tests do not establish semantic diagnosis of a second null.

The first mounted run `reviseproof-7b272b29` was invalidated by a local
source change. Seed and reader cleanup passed. Five captured writer calls
(gpt-6-luna, 6,478 input / 1,247 output tokens) and six Jev calls
(jev-1.14.0, 7,486 / 943) had median durations of 1,627 and 516 ms.
Cost was unavailable. Exclude this incomplete run from comparisons.

The frozen `af4cad1e456` sample `reviseproof2-a8918d8b` completed all
seven mounted variants against the existing sc8 browser bundle. Coverage
manifest SHA-256 `7196767eeb9d80d965d055ba2ebd74c854f73ad9faaa7ba518de205dad94d5cc`.
Both PAGE-EDIT-3 variants passed. DISCUSS-1/2, CLARIFY-1/2 and PLAN-CARDS-1
remain unproven, unchanged from `disc1-b85d0aff`. Against the original
baseline two cases gained coverage, three remained unproven and one
was unchanged. Ninety matrix cases had no observations. Cleanup verified.
Seven gpt-6-luna calls used 11,596 input / 1,572 output tokens and median
1,922 ms. Thirteen jev-1.14.0 calls used 16,036 / 2,034 and median 507 ms.
Cost unavailable. These samples do not force a null writer response.

Review identified a separate claim check. Expire the Prep turn after the
second authorization and before SDK entry. Resume through the endpoint
and prove the original correction saves once. Cross-check both ledgers
against altered request IDs, envelopes, byte counts and output hashes.
Retain both calls for reporting and attribute failures to the current attempt.

All 12 World, Prep and Run cases passed in 93.29 s after review, including
the expired claim. All five Build outcomes passed again in 44.24 s. The
additional Rules mismatch check passed in isolation. Clones removed.

### Ordinary Build messages without prose placement

[Release 711f3271c9b](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49467578833)
shipped #7172 and #7175. Signed-in [TEST] Pi Reedglass 7175 on a newly
saved page showed a client-side selection demand on a question, a correction
and “Do it.” Each required Send as discussion. After that workaround Buddy
saved the bell count from twice to three times. The link identified turn
`8f5cd276-b32e-4eca-9cdb-77e10db2c35f`. The original tab showed the old
paragraph until reload. Both neighbors and the link survived reload.
Two jev-1.14.0 calls reported 2,387 input / 298 output tokens and $0.000100
estimated total. One gpt-6-luna call reported 262 / 82, price unavailable.
This was ordinary writer success, not a forced empty reply.

The editor captured valid working text before rejecting a non-text or
blank selection. An ordinary question or acceptance can use that snapshot
alone. Withhold local prose authority when placement is unavailable.
Keep explicit selection retries, stale snapshot errors and image handling
separate. Verify ordinary Send before reloading a newly saved page.

### Show the saved revision in Build

After #7179 the signed-in Reedglass conversation sent the question, correction
and acceptance without selecting prose. The passage link and reloaded page
agreed. The original editor still showed the earlier revision. Use a newly
completed passage receipt in active history to read the matching clean
page once. Verify the World, document, revision and editor state again after
the read. Retain local work and the saved link if adoption fails.

Nine focused checks passed, including late completion behind a newer question
and both overlapping read orders. The initial wider run passed 104 checks.
The remaining queued starter test also failed on untouched 8f2d99ef712
with an obsolete unscoped session key.

[Live Starfen check](https://github.com/Drakosfire/DungeonMindBuddy/pull/7183#issuecomment-7724987519)
on b020b96fc0c verified the question, offer and acceptance without selecting
text. The editor updated just after the reply. The saved link opened
revision 3 after reload with four lamps and both neighbors intact.

### Distinguish passages within a page

The same comparison result previously asked for a title whether two pages
or two passages competed. Compare the original account and offer first.
When the candidate set spans multiple paragraphs on just one page, keep
its digest with the accepted correction. A distinguishing detail reopens
that same comparison with all candidates. An uncertain reply cannot select
a paragraph. Page identity, access and unchanged revisions remain host checks.

Mounted Right Action sample `onepage7183-f6d5f270` against the same sc8
browser bundle matched `reviseproof2-a8918d8b`. Coverage manifest SHA-256
`a5d4c588f6b4e54991df2aee7b14c5d47fa2a792857e73a451fada9955133ac1`.
Both PAGE-EDIT-3 variants passed. DISCUSS-1/2 and CLARIFY-1/2 still lack
semantic and side-effect proof. PLAN-CARDS-1 still lacks source exclusivity
proof. Ninety cases had no observations. Across all seven captures,
13 jev-1.14.0 calls used 16,036 input / 2,034 output tokens (median 544 ms)
and seven gpt-6-luna calls used 11,596 / 1,535 (median 1,844 ms).
Cost unavailable. Seed and reader cleanup verified. The new controlled
Build cases separately exercise detail, ambiguity and intervening change.

Sixteen focused Build recovery, retained conversation and shared vote
checks passed. Review added a forced misclassification of the bare title.
All four passage cases passed in 33.08 s with duplicate submissions and
disposable database cleanup. The bare title did not reach comparison or
the edit writer, even when classified as a passage answer.

### A support quote cannot choose between two passages

[Crossing 7186](https://github.com/Drakosfire/DungeonMindBuddy/pull/7186#issuecomment-7725466890)
failed live. The visible offer asked which crossing to change. The internal
quote singled out dawn. The user only said “Do it”. The comparison chose
dawn and saved the wrong passage. The hidden quote may locate support,
but it cannot supply a missing author decision. For a comparison within
one page, omit that quote and ask which passage the visible exchange
identifies in the same request. Require agreement with the unique original.

Replaying that visible exchange through jev-1.14.0 in both paragraph orders
left the target unresolved twice. “The one at dusk” correctly selected dusk
in both orders. Four calls, 3,258 input and 509 output tokens. Cost unavailable.

109 focused checks passed. Independent review found that an unrelated
result could suppress intent comparison. Require agreement whenever any
one page contributes multiple candidates. Five targeted checks passed.
The interrupted mounted run intent7189-243ebc59 is excluded. All five
idle databases matched the captured identifiers and were removed with
the dedicated read-only role. Removal verified.

### Clarify among the remaining candidates

[Production acceptance](https://github.com/Drakosfire/DungeonMindBuddy/pull/7189#issuecomment-7725977122)
on befae1d6dc7 correctly left dawn and dusk unchanged. The search returned
seven paragraphs. Five were incidental mentions. Both originals belonged
to one page, but the next question still counted the other pages. Buddy
asked twice for the title.

Keep the full candidate digest for revalidation. If the possible originals,
uncertain passages and any expressed target all point to one page with
multiple paragraphs, carry that page only as clarification context. On a
distinguishing answer, revalidate every candidate before comparing all
paragraphs from that page. Only a matching verified paragraph can be saved.

Mounted sample intentfinal-9a990035 from #7189 preserved both PAGE-EDIT-3
passes and five unproven cases. Manifest SHA-256
`d303ea7fd4a402ae25f321d97b657db5aeea20e4dc503a240467ab295831d5bc`.
13 jev-1.14.0 calls used 16,036 / 2,034 tokens (median 520 ms) and seven
gpt-6-luna calls used 11,596 / 1,488 (median 1,856 ms). No cost available.

105 focused checks passed. Seven passage cases passed after adding the
excluded title as a deliberately misclassified answer. Check all candidate
titles before narrowing. Interrupted mounted run narrow7193-c4458066 is
excluded. All five remaining idle database identities matched the manifests.
Removal of the databases and dedicated reader verified.

### Keep the detail in an acceptance

[Crossing and Mixed live](https://github.com/Drakosfire/DungeonMindBuddy/pull/7193#issuecomment-7726478206)
on 617544cc9a7 saved dusk after the first answer in Crossing. In Mixed,
the first “Do it” was classified unclear. “The one at dawn” was classified
accept. The comparison received the original correction and offer but
lost the actual answer. Seven incidental mentions and two original passages
correctly narrowed to one page. Only the repeated answer reached the writer.
Both saves survived reload. A second open tab caused a retained-draft warning
in Crossing. Keep that separate from the passage decision.

Carry the current reply into the same comparison whenever acceptance
must distinguish passages on a page. The accepted correction still owns
the wording. Test both paragraph orders. Six direct jev-1.14.0 probes
(5,114 input / 762 output, cost unavailable) kept both bare acceptances
unresolved and selected dusk for both short answers and both detailed
acceptances. Mounted narrowfinal-25ae51f6 on #7193 retained two passing
variants and five unproven cases. See the PR for the manifest and usage.

### One comparison across pages

[Ford 7196](https://github.com/Drakosfire/DungeonMindBuddy/pull/7196#issuecomment-7727041853)
saved just dawn on the first acceptance. After reload the saved link opened
the right page. From blank Build, a new chat cited both corrected dawn and
unchanged dusk. The mounted sample retained both page-edit passes and five
unproven cases.

With one passage per page the comparison still omitted the latest reply.
Use the same intent question for any competing passages within the existing
call. Six jev-1.14.0 probes across two pages (5,150 input, 759 output,
price unavailable) selected dusk in both orders with either form of detail.
Bare acceptance remained unresolved in both orders, including one where
the account classifier alone would have selected the first page.

### Larkmere offer continuity

[Signed-in 7199](https://github.com/Drakosfire/DungeonMindBuddy/pull/7199#issuecomment-7727572068)
separated three failures. Switching as soon as a title appeared left two local texts
without server revisions. Wait for Saved and verify both originals. After both saves,
the World answer found only dawn. With a supplied premise the writer guessed dawn,
then asked which crossing to change in ordinary prose. The reply choosing dusk produced
the first executable offer alongside “I can’t edit the source here.” Another acceptance
selected the correct ledger among six passages and saved only dusk. This is a failed
one-action workflow. Keep retrieval coverage and first-save timing distinct.

World discussion told Buddy to direct the user to apply the wording manually.
Remove that instruction. Keep the current authorization boundary. Before asking
for the remaining choice in an offer, bind the answer through the writer and commit.
An answer choosing one explicitly offered alternative can complete the instruction.
It cannot grant access or bypass comparison. The receiving writer still needs the
original account, correction and verified destination.

An experimental classifier change was withheld because the writer loses the choice
when both alternatives share a paragraph or only one is found. Direct jev-1.14.0 probes with synthetic dialogue, cost unavailable. Ten World reply
probes before (10,052 input / 1,155 output) and after (10,332 / 1,155) changed
“The one at dawn” from explain to accept and a bare “Do it” from accept to unclear
when two alternatives remained. The other eight retained their classifications.
Sixteen existing contrasts passed for each of World (22,267 / 1,839) and Build
(33,691 / 4,110). These are classifier checks only. Live acceptance requires
the question itself to carry the offer and the next answer to save exactly once.

### Preserve the accepting reply through the writer

[Post 7203](https://github.com/Drakosfire/DungeonMindBuddy/pull/7203#issuecomment-7728090230)
verified a direct offer in blank Build, one “Do it” and a durable edit of
the unnamed account. The mounted sample retained both page-edit passes.
That control had only one possible edit.

A passage identity alone loses the author's choice when a paragraph contains
two accounts. Carry the accepting message as data through comparison, writing,
reassessment and verification. Validate against the admitted action and the
locked turn. Preserve the earlier correction and authorize no extra task.
For a direct citation the writer sees the reply even without a comparison.
A missing alternative requires a null replacement. The host verifies input
identity and destination, not the semantics of generated prose.

Six jev-1.14.0 comparisons (3,529 input, 246 output, price unavailable)
used both “The one at dusk” and “Do it, the one at dusk”. The single
dawn-only hit was rejected both times. Dusk alone and both crossings in
one paragraph reached the writer boundary. These probes do not test
acceptance classification or the generated replacement.

## Answer by description across pages

[Orchard](https://github.com/Drakosfire/DungeonMindBuddy/pull/7205#issuecomment-7728595835) proved an inline choice within one paragraph. After accepting an offer and comparing multiple pages, Buddy still demanded an exact title. Let the author distinguish the saved accounts by content. Recheck the complete candidate set and require agreement on one original passage. A page name can still narrow the comparison. A citation alone grants no new access.

Development probes used jev-1.14.0. Six rounds of 12 replies each in Build and World used 144 calls and 215,664 input and 28,174 output tokens. The last round classified 23/24 correctly. World called repeated approval a passage answer. That label cannot select a target. In separate comparison probes the first version missed dusk in one order. After clarifying the difference between the existing account and the correction, both orders picked dusk and left bare approval, uncertainty and changed wording unresolved (8/8). The two comparison rounds used 16 calls, 13,460 input and 2,052 output tokens. Price unavailable. These are development probes, separate from mounted acceptance.

## Mallowbank source readback

[Signed-in Build on #7209](https://github.com/Drakosfire/DungeonMindBuddy/pull/7209#issuecomment-7729422037) saved two separate corrections from a blank page. The first answer resolved an open offer. The second resolved a comparison across eight candidates with two plausible originals. Each changed dusk once. Dawn stayed unchanged. Both saves had one receipt and one ingestion job each.

Fresh chat missed dusk on both the combined question and a focused follow-up (11 calls, 65,523 input, 11,744 output, available estimates $0.002612 excluding unpriced calls). Extraction finished. Publication deferred Fenna as ambiguous. Both turns explicitly read the new 93-byte source, at event 19 and 24 respectively. Its only registered section spanned the page. The passage filter suppressed the entire account before writing.

Allow a direct read of one indivisible plain worldbuilding paragraph within the existing 500-character offer quote limit. Keep the full-document selector, original bytes and attribution. The direct read records its presentation policy so earlier receipts reproduce their original writer input. Keep the smaller section path for divisible sources. No additional search, new Graph assertion, identity merge or change to access. Retain the two ledgers for live comparison until fresh readback and citation opening are checked, then move both to Trash.

### Mallowbank source choice

[Live #7213](https://github.com/Drakosfire/DungeonMindBuddy/pull/7213#issuecomment-7729960129) delivered the exact 93-byte dusk sentence to the focused question and reopened the citation. The combined question still failed. Both notes matched five terms including the distinguishing time. The only direct read selected was a different source. Two turns used 11 calls, 66,940 input and 11,832 output tokens. Available estimates totalled $0.002675 excluding unpriced calls.

Search suppresses a section covering an entire page. Keep its matched terms on the already offered direct action for a short World note. Bind to artifact, revision and content digest. Leave multiple sections, longer documents, recaps, new access checks and evidence rules unchanged. Two sources with identical bytes must not borrow each other's matches. Recheck from a blank page with neither title in the question.

[Live #7215](https://github.com/Drakosfire/DungeonMindBuddy/pull/7215#issuecomment-7730329065) answered both questions correctly. The first answer identified the silver cloak and distinguished two blue lanterns at dawn from three green at dusk. All three citations reopened the corresponding one-sentence pages. The focused follow-up quoted dusk exactly. The two turns used 12 calls, 72,914 input and 13,303 output tokens, with $0.002929 in available estimates. Graph identity stayed deferred. Both pages went to recoverable Trash.

## Recheck a clean related page before acceptance

An autosave advances the page counter even when the working copy is identical. The old related-page test required Buddy to refuse that edit. For one cited related page, compare the current World, page identity, title, visibility, full content digest, clean working copy and non-recap status. Bind the exact current paragraph and both revision counters before generation. Any further drift fails validation under the existing commit lock. The old reference alone cannot authorize writing. The same check also permits other forward counter changes with these identical fields. A changed paragraph, an unresolved source set or an uncertain prior effect still cannot be retried this way.

## Elmstead citation

On #7217, signed-in Build read the separate register at revision 2 and offered to change seven bowls to nine. The writer quoted the sentence exactly in both the citation and the offer. Completion searched the visible paraphrase, discarded the answer and reported an interruption before acceptance. No edit occurred. This invalidated the live setup for the clean autosave check.

Use the existing related-page passage byte length and SHA-256 to recognize an exact offer quote alongside the visible claim, both at completion and when reopening the citation. Keep every matching citation. No additional read, generation or change to save authority. The retained conversation test accepts after a clean autosave and checks replay. Dirty and changed text remain protected.

[Production #7220](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49515908309) returned the paraphrased offer. “Do it” correctly resolved the register at revision 4 after a reversible rename from 2. Both writer attempts returned null. A follow-up failed source preparation. Repeating the offer cited revision 4 and hit a separate mismatch after another reversible rename. Full history matched the exact same hidden quote from both offers, while the locked opening fetched historical claims by visible text. Zero saves and zero receipts.

Keep an exact passage behind a paraphrase local to the offer that cites it. Only visible text participates in historical search. Require the same objective with full and clipped history. Preserve all matching claims on the producing turn, historical visible citations and explicit amendment inheritance.

[Live #7223](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49518022733) retained only the latest matching citation from revision 6 and reopened revision 8 after the reversible rename. Both writer attempts still returned null. The offer and acceptance took six calls, 19,968 input and 4,299 output tokens, $0.000706 in reported estimates plus unpriced writer calls.

## Accepted edit wording

Tell the editor which steps the author and Buddy already completed. Preserve the original correction, accepted question, latest reply, approved paragraph, authority checks and bounded reassessment. No new branch or provider call.

A paired isolated check with the empty Rules evidence frame and configured ruleset reproduced the Elmstead refusal. The revised editor changed seven to nine, changed the ferry time while preserving the bell sentence, and returned null for both already-correct and ambiguous departures. The previous editor passed the simple change and ambiguity, rewrote the already-correct wording and returned null on Elmstead. Four gpt-6-luna calls per arm, zero cached input. Old 1,130 input and 598 output tokens, revised 1,182 and 345. At repository planner rates, estimates are $0.000412 and $0.000291. An exploratory null-ruleset control (outside the production contract) passed Elmstead on both arms. Four more calls per arm, old 1,082/717 and revised 1,134/235, zero cached, estimated $0.000467 and $0.000231. Small samples do not establish a general success rate.

A fifth control caught an unsafe addition in the initial draft. When only the north ferry appeared, that draft invented a sentence for the missing south ferry. One additional call per arm, old 266/109 and draft 279/156, estimated $0.000081 and $0.000106. Restored the explicit absent-account rule before delivery. Final paired run with the configured ruleset passed 5/5 on the candidate versus 3/5 on the prior instructions. The candidate left the absent subject, ambiguous case and already-correct text alone. Five calls per arm, old 1,396/687 and candidate 1,491/300, estimated $0.000483 and $0.000299. All requested and returned gpt-6-luna, zero cached input. These are isolated writer checks, separate from mounted action and durable save evidence.

[Elmstead live](https://github.com/Drakosfire/DungeonMindBuddy/pull/7226#issuecomment-7732167027) saved the accepted edit after an offer from an unrelated page. The first attempt changed seven to nine. The link reopened the exact passage. Both pages survived reload. One receipt, one edited revision and [one completed ingestion job](https://github.com/Drakosfire/DungeonMindBuddy/pull/7226#issuecomment-7732328983). Both pages went to recoverable Trash.

## Confirmed no edit

Keep the first request unchanged. Only after a verified empty result may Pi ask the existing second writer to distinguish an applicable edit, already satisfied correction, missing subject, material ambiguity or a change spanning multiple passages. The host records an unsaved reason on the same completion binding that otherwise carries a receipt. The reason describes the inspected text. It grants no authority and triggers no retry. Interrupted attempts and unverified results remain separate. Retain the original page fingerprint and recheck the same input when reassessing.

Isolated writer probes requested and returned gpt-6-luna, zero cached tokens. Repository planner rates give the following approximate costs.

| Second request | Calls | Input | Output | USD | Observation |
| --- | ---: | ---: | ---: | ---: | --- |
| Nullable reason | 6 | 2655 | 590 | 0.000561 | Provider schema excluded null from its enum. Two contradictory answers. |
| Explicit outcome | 6 | 2661 | 607 | 0.000570 | The already-correct ferry departure was needlessly paraphrased. |
| Compare meaning before editing | 7 | 3254 | 570 | 0.000610 | All seven probes passed. |

The final probes changed the inventory, changed a departure while keeping the adjacent sentence, and honored an explicit synonym request. They left an equivalent fact alone, distinguished two ferries from an absent ferry, and identified a correction requiring another paragraph. Model probes alone cannot prove persistence or production behavior.

[Seabrook production proof](https://github.com/Drakosfire/DungeonMindBuddy/pull/7230#issuecomment-7732935982) confirmed the already satisfied case from an unrelated Build page. The explanation survived reload. The source had no additional revision, receipt or ingestion job.

### Continue a wording question

A verified request for detail used to end the accepted edit. The next message lost both the offer and the paragraph. Keep the original correction and the author's successive answers with the active objective. The host keeps the exact paragraph identity private and checks World access, working copy and saved bytes again. A short answer can complete the edit without a new search or another approval.

The controlled Build cases in [objective recovery](../../evals/plan-authoring-benchmark.md#objective-recovery) cover a direct answer, another wording question, inconclusive assent, cancellation, changed content and exact replay. This does not resolve missing accounts or edits spanning passages.

### Seabrook alternatives

[Release #7233](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49530702213) passed 53 focused checks and matched the mounted PAGE-EDIT-3 control. Signed-in acceptance failed before the short answer. From a bakery page Buddy found a separate schedule with two noon ferries and offered north or south. “Do it” supplied no choice. The first writer returned null. The second appended the offer verbatim and saved both original departures unchanged. The disposable crossing page gained one unintended revision, receipt and ingestion job. The bakery and earlier schedule did not change.

Treat assent as permission to proceed only as far as the author's choices permit. Both writer calls must distinguish dialogue from prose. Compare the output with the verified offer at normalization and commit. A newly copied offer question on either pass keeps the edit open without writing. The host derives this outcome, so the provider cannot select it. This check covers literal copies. It does not detect every paraphrase.

Seven isolated gpt-6-luna calls (requested and returned) used 3,112 uncached input, zero cached and 428 output tokens, about $0.000525 at planner rates. Both passes left two unresolved departures or gates alone, both short answers revised the correct subject, and a fully specified offer proceeded directly.

### Clarifying a choice

[Signed-in #7236](https://github.com/Drakosfire/DungeonMindBuddy/pull/7236#issuecomment-7734284640) found both alternatives before writing. After “Do it” and reload, “The south ferry” revised just that departure. A second reload and the saved link showed north at noon and south at sunrise. “The inn gate” likewise left the mill gate oak and changed the inn gate to iron. Each source gained exactly one revision, receipt and completed ingestion job. The unrelated bakery remained unchanged. Northbay used 7 calls and 26,759 input / 4,723 output tokens. Oakbank used 8 calls and 38,488 input / 7,058 output tokens. Partial reported estimates were $0.000870 and $0.001336 respectively. Complete pricing was unavailable. The later writer clarification path has controlled endpoint and isolated model evidence only.

Oakbank exposed a false capability claim during the choice question. The author could edit immediately by answering. In shared revision guidance, request just the concrete choice. Preserve separate explanations of real access and revision conflicts. Check the rendered question alongside the save.

[Release #7239](https://github.com/Drakosfire/DungeonMindBuddy/pull/7239#issuecomment-7734740129) verified early and late choices on signed-in Build. Northbay asked only which ferry to move. “The north ferry” changed that departure to dusk and preserved sunrise on the south. Oakbank reached a verified second-pass request for detail. Reload followed by “The mill gate” changed only that gate to bronze. The late prompt still asks generically for wording. Both links survived reload, both sources gained one revision, receipt and completed ingestion job, and the unrelated bakery stayed unchanged. The six turns used 17 calls and 75,325 input / 13,497 output tokens. Estimated cost for priced calls was $0.002646. Five owned pages were moved to recoverable Trash and verified absent from the picker. Conversation cleanup is tracked separately.

### Worker loss during reassessment

The [DO-IT benchmark](../../tests/do_it_recovery_benchmark.py) kills a Linux HTTP worker on the streaming Build route with disposable PostgreSQL and synthetic transports. A file records actual decision and writer entries across processes. Each case entered two decisions, one initial writer returning null and one reassessment, with a single product attempt. Only the expired claim clock is advanced.

| Kill point | Replacement action | New revision / receipt / ingestion job |
| --- | --- | --- |
| Reassessment authorized before dispatch | Continue the original turn and dispatch the second writer once | 1 / 1 / 1 |
| Reassessment transport entered | Report unconfirmed and deny continuation | 0 / 0 / 0 |
| Commit complete before acknowledgement | Read the original outcome without dispatch | 1 / 1 / 1 |

The active message feed and full conversation each showed one matching turn and the same saved passage link on success. Two outcome reads agreed. The separate text-only history intentionally omits links. These checks exercise real process loss locally. They do not replace the signed-in deployment gate.


### Accept after another section changes

A change anywhere on a cited page used to end the request before the writer ran. For a single verified related-page read, compare the original and current plain paragraph and the preamble, heading and introductory text along its heading path. Relocate unique identical bytes when a sibling changes. A broad read also has to identify the same paragraph on the new page. This uses the retained read and the current saved snapshot without another provider or retrieval call.

Bind the new committed revision and working copy before writing. Keep the existing exact checks at dispatch and commit. Dirty drafts, changed context, recaps, competing sources and uncertain effects gain no new write authority. The [Build replay](../../tests/test_build_retained_conversation.py) preserves an added section. [Discovery checks](../../tests/test_revision_discovery.py) cover shifted UTF-8 offsets, changed scope, protected prose and competing copies.


### Glenmoor dual citation

[Signed-in #7243](https://github.com/Drakosfire/DungeonMindBuddy/pull/7243#issuecomment-7735622338) exposed a difference between what Buddy read and what it cited. Build retained the editable page and a direct corpus read of the same bytes. The writer offered to change six cups to seven. After a Garden edit, “Do it” selected acceptance at 0.86. The corpus citation returned unavailable and the discussion answer denied editing. No receipt or extra page revision resulted. The old digest ceases to support current World evidence when a new save supersedes it.

For this case only, use the earlier publication receipt to establish the link to the separately read Build page. For a published successor, require an exact receipt and current GM access before comparing sections. Revoked access or a different receipt cannot authorize an edit. Normal citation resolution still runs first. The retained citation stays historical.


### Authoring while indexing

[Indexed Glenmoor](https://github.com/Drakosfire/DungeonMindBuddy/pull/7246#issuecomment-7736471514) changed six cups to seven from Bakery. The new garden text and saved link survived reload. [Earlier acceptance](https://github.com/Drakosfire/DungeonMindBuddy/pull/7246#issuecomment-7736438021) arrived during automatic ingestion and fell back to discussion. The two offers also differed in whether the answer introduced the exact quote.

Before publication, verify the same-turn Build read, original publication, current GM scope and committed page. Match the pending authored Markdown job by World, page, revision and digest. Recheck for publication before returning. An existing receipt still requires current access. A missing, finished or mismatched job cannot stand in for a missing publication. The visible offer basis may identify a quoted whole paragraph at the end of the claim. It still has to be unique on both revisions.


### Glenmoor live acceptance

[Release #7248](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49553809329) passed on the [pending save](https://github.com/Drakosfire/DungeonMindBuddy/pull/7248#issuecomment-7737233187) in signed-in Build. The offer used both a retained page and a direct corpus read. The visible response introduced the quote in the offer. The underlying cited statement was literal. A wrapped statement is covered locally.

| Step | Observed result |
| --- | --- |
| Start on Bakery, ask to change seven cups to nine in Glenmoor | Buddy cited seven and offered the edit. |
| Add bees at noon to Garden and return to Bakery | The inventory still said seven. No text was selected. |
| Send “Do it” immediately | One receipt, one inventory revision at bytes 138–181 and one ingestion job. The prior manual save was still pending. Bakery remained at one revision. |
| Follow the link and reload | The page retained nine cups, bees at noon and the earlier garden text. The newest job completed. |
| Ask both questions in a new conversation | Nine cups and noon, both correct. Both citations said Full document. Passage precision remains open. |

The two latest chats reported nine usage observations, 42,513 input tokens, 9,086 output tokens and USD 0.001580 in available estimates. [Mounted results](https://github.com/Drakosfire/DungeonMindBuddy/pull/7248) still leave five matched cases unproven and 90 unobserved. Both disposable pages left the picker for recoverable Trash. Five Glenmoor chats with nine saved turns await action-time cleanup confirmation.

A separate read-only request during the #7247 transition showed a history check across reload. The original chat still had two saved turns. New conversation worked. This does not prove recovery of an admitted turn.

### Who owns an accepted edit

The [destination resolver](../../src/application_state/agent_conversation/revision_destination.py) can return a reason instead of a passage. [Objective projection and reply guidance](../../src/application_state/agent_conversation/revision_objective.py) preserve competition and specific wording questions, but otherwise an unsuccessful acceptance can clear the objective and send the reason to a discussion writer. Glenmoor showed the cost of that handoff. A current-evidence check failed, then the answer claimed an inability to edit.

Keep one decision at the existing revision boundary. Record what is known about the target and any effect. Try the next authorized read only when it can supply missing evidence. Keep a material choice attached to its exact offer. A verified save returns its receipt. An uncertain effect returns to recovery. A genuine block states the specific obstacle and what remains unsaved. A discussion answer cannot decide that editing is generally unavailable. Test these outcomes on each route before retiring the corresponding branches.

### Narrowing an uncited search

The saved-page search can exceed the comparison budget on common words alone. Dropping the correction here left the discussion writer to explain a failure and the author to start over. Keep the accepted uncited offer in the existing title question. Recheck access, resolve one exact title in the World and compare the matching paragraphs on that page. When several remain, pin their identities and revisions through the passage answer. A title alone never authorizes a replacement. No new search on a failed citation, no truncation of the candidate list and no retry of an uncertain write.

The controlled Build cases in [objective recovery](../../evals/plan-authoring-benchmark.md#objective-recovery) isolate this handoff from live classification. They do not establish signed-in or cross-surface performance.
