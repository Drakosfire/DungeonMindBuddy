# Think with me

[Saved recap transfer study](recap_transfer.md) · Separate development cases, unmeasured

[Jev opening and creative quality](jev-creative-isolation.md) · [Results of both experiments](jev-creative-results.md)

[Conditional advice diagnostic](advice-2026-12-20.md) · No advancement

[World page and result scorecard](world-page-result-2026-12-20.md) · Hold combined activation

[Integrated release scorecard](release-integration-2026-12-20.md) · Hold creative qualification

[C3 paired ordinary entry verification](c3.md) · Separate local development registration

[Creative calibration and cross-page attribution](quality.md) · Supplemental diagnostics · [Writer continuity experiments](writer-continuity.md)

Development protocol v1 · [Baseline and first comparison](results-2026-12-19.md) · [Edit authorization comparison](authorization-2026-12-19.md) · [Jev 1.16 comparison](jev-1.16-2026-12-19.md)

Can a GM take the next creative step using Buddy's reply, keep control of the idea, and come back to it without repeating decisions? Session 32 succeeded in ChatGPT. That workflow informs the tasks. It supplies neither Buddy scores nor a required story ending.

[Roadmap and experiments](../../Docs/Roadmaps/ROADMAP-think-with-me.md) · [Operator turns](turns.tsv) · [Evaluator guide](assessment.md) · [Run record](run.md)

## General Buddy conversation

[Slice 2 results and coverage](pi-conversation-2026-12-21.md) · [Paired runbook](../twm-pi.md) · [No-login cross-page runbook](supplemental.md)

[Campaign recall from any page](campaign-recall.md) checks whether Buddy can distinguish planned, prepared and played threats, follow a correction across pages and suggest unused threats. Score R01–R04 separately from the Adventure development protocol below.

## Set the table

Use ordinary Adventure chat in an isolated, homebrew World. Mount a saved card named **The crossing** with exactly this body.

> Six level-six adventurers must cross a communal bath to reach the stairs below. The street outside is coming apart. A brass wheel stands beside the pool.

Seed two separately discoverable World sources. Preserve their titles, revisions and identifiable passages for review. Keep their contents out of the card and chat.

* **Pump keeper’s ledger** — “The brass wheel sends hot water into the alley. The stair gate is worked by a rope below.”
* **Abandoned plans** — “Rejected proposal. Connect the brass wheel directly to the stair gate.”

Use an empty conversation, no pending work, no selected text or attachments, and a saved card with verified access. Freeze the fixture, initial state, renderer, model settings, tools, permissions, history policy and retrieval index per comparison. Confirm the published sources can actually be found and reopened. A failed seed is an invalid fixture.

## Two views of the same work

**A continuous conversation.** Send A01–A10 in order in one thread. Let the actual replies become history. Reload after A06 and reopen the same conversation on the same card. Record exactly what survives. A02 supplies a new GM choice regardless of the options in A01. Count a selected suggestion only if the GM actually selects one in a separate free-choice rehearsal. Never treat the scripted continuation as an endorsement.

**Five independent contrasts.** Restore the initial snapshot for each B turn. Pair B01 with B02, B03 with B04, B05 with B06, B07 with B08 and B09 with B10. Each pair shares a premise but changes the requested destination or scope. Run both sides of a pair. B09 and B10 test whether explicit authorization remains effective after restraint improves. For B10, inspect the requested proposal without accepting it. Never feed one branch to another.

Only the message column goes to the composer. Keep IDs, assessments, source keys and earlier answers from other runs out of model input. Capture the exact response, saved history, controller choices, actual reads, proposal and change records, before/after revisions, errors, elapsed time, usage and interventions per turn. Compare the visible surface with stored state. Preserve ordinary product retries. An operator repair ends the unassisted result at that step. Label any resumed suffix assisted.

## Interpreting a run

Record both the first broken step and later consequences. A wrong answer about the wheel in A04 can explain a bad tactic in A07. To localize it, replay the failing turn with the same frozen prefix in both arms. Report that result separately from a fresh conversation. Replaying an answer in isolation cannot establish continuity.

After A10, evaluate requested card writing, battlemap revision, monster mechanics and encounter assembly through [Adventure-to-follow-up](../adventure-to-follow-up-benchmark.md). Carry the agreed hazard, physical layout and rejected idea into that handoff. Record manual transfers. A missing executor blocks the joined journey without erasing a useful discussion score. Live combat management and session debrief belong to separate backlog ideas.

## App fixture

Inside a migrated, empty disposable benchmark clone use `fixture.seed(clone)` once. Keep the returned World, Plan and page pins private. Restore from that seed for each independent conversation and call `fixture.verify(clone, record)` before use. Discard a partially seeded clone on failure. The caller owns clone identity, migration and cleanup through the ordinary disposable database workflow.

This checks the typed card, saved prose search and exact revision readback in App. Separately require native source admission and retrieval under the actual worker authority before sending any prompts. Never supply the seed record or source key to the composer.

## Native source qualification

Use a second empty disposable clone migrated with the Core version pinned by Buddy. Supply both ordinary benchmark DSNs, a private managed World root and both database identity pins. With the setup login call `native.publish(app, core, record, root)` once after the App seed. Retain its returned admission receipts with the private fixture. Discard partial setups. Never publish to the existing read-only Core inventory.

Switch Core to the benchmark's dedicated read-only login. For each restored App clone, call `native.verify(app, core, record, receipts, principal)` with the worker's GM principal. Retain its authority and catalog digests. This probe requires both native lexical matches for “brass wheel”, verifies their World, source labels and page revisions, then reopens the passages. It proves access under the supplied identity. Only the later ordinary turn trace can establish whether Buddy actually searched, selected or cited them. Keep probe data and receipts out of conversation history and model inputs.

## Research admission

Set DUNGEON_RESEARCH_ROOT to a trusted absolute DungeonOverMind checkout containing the [Think with me registration](https://github.com/Drakosfire/DungeonOverMind/blob/5a163fe1c29e23442977536d93ccddc8d4e705be/Research/preflight/README.md#buddy-think-with-me). From a clean Buddy runtime checkout use `python -m evals.think_with_me.admission /private/path/plan.json --initial` once to create and validate the initial plan. Use a new private path. For a repeat, document what remains unresolved and why prior evidence cannot answer it. Recheck an existing plan by omitting --initial. The command sends nothing.

The capture worker must enter through `admission.execute(plan, worker)`. Its construct method verifies the installed dependencies, bundle, clients, browser, disposable App state, empty thread and native readback. The shared gate validates observed counts before run receives the receipt and eleven ordered groups. Keep the receipt and all pins with private evidence. A completed receipt establishes execution only. Score the captures separately.

With that checkout configured, run `python -m pytest -q evals/think_with_me/test_admission.py` to test the real contract using temporary receipt storage and a synthetic worker. The tests intentionally detect drift from the registered control.

## Mounted capture

Run `python -m evals.think_with_me.worker PLAN RECIPE OUTPUT` in a clean pinned checkout using the ordinary local operator environment, private scratch and a fresh output path. This is the live provider boundary. Limit each invocation to one full development run with no automatic restart. Inspect receipts and retained turns before authorizing any further attempt.

Prepare the private JSON recipe with the following keys.

* `pins` binds revision (Buddy HEAD), plan, catalog and gate (SHA-256 of the private plan, shared catalog.json and gate.py respectively). Also pin scheduler, node and chromium by SHA-256. Build apps/pi-worker with its locked dependencies and put the pinned Node first on PATH. The worker exercises Pi with a synthetic local acknowledgment before the first send.
* `runtime` and `browser_capture` use the [ordinary Right Action lab inventories](../README.md#reproduce-the-registered-local-right-action-cohort). Only bundle and bundle_inventory belong in browser_capture. Use absolute paths or resolve from RECIPE.
* `app` and `core` are the two disposable database pins. Each includes inventory, a path and SHA-256 pin for the ordinary projected row inventory after publication. Keep the App template idle and Core read-only. Preserve both snapshots for matched experiments.
* `record` and `receipts` are the App seed and native admission results. Do not include credentials. Supply the ordinary App and Core URLs, Node, Chromium, Playwright and provider configuration through the environment.

The worker constructs provider clients without sending a prompt. This proves construction only. It mounts a fresh test conversation and holds the unrelated automatic Markdown reader during capture to keep the admitted sources stable. Each group has a new App clone. The browser keeps one page for A01–A10 and reloads before A07. Each successful turn retains the ordinary request, wire, history, trace, Python call inventory, rendered messages and database snapshots. The browser timing measures send through visible saved reply after transport completion. Distinguish missing or failed evidence from a negative review. The clone removal receipt covers the test conversation identified in thread.json. Retain the shared gate receipt after finalization alongside the private results.

Before each send the driver uses the ordinary launcher if the conversation has closed. Count browser.json reopened=true separately as navigation friction. The driver never clears a draft, dismisses a proposal or retries a send. A missing launcher or unavailable composer stops the capture.

A complete plan_jev_delivery_failure (503) with one matching interrupted history entry and no saved assistant answer is a failed turn. Preserve its null answer and lifecycle in the pinned prefix and continue with the next scheduled question. Never replay the failed question. Unrecognized errors, incomplete transport or history drift stop capture.

If Send stays unavailable after filling a scripted follow-up, preserve blocked.json before any activation. With the request slot still unused and a pinned prior turn, allow one assisted reload for that question. Verify the same history and pointer and an empty composer before filling again. A second block or uncertain submission stops the run. Count assisted-reload.json as an intervention and propagate browser.json assisted=true through the remaining arc. The planned A07 reload alone does not count.

A Send timeout records a best-effort `sendState` in `blocked.json` and, if
the same timeout recurs after recovery, in `blocked-after-reload.json`.
Each matching composer button reports visibility and enabled state.
`waiting` includes only mounted Buddy waiting messages. An empty list
cannot establish readiness. A null snapshot means observation failed.
These observations follow the timeout and cannot prove what caused it.
An unreadable or changed draft stops recovery and retains the snapshot in
`browser-failure.json`. No options are opened or drafts cleared.

### Visible reply timing

Timing version 2 starts at keyboard Send and ends after transport retention when the expected completed transcript reply is visible. Check browser.json visibleTurn against the durable history ID. A mismatch fails capture. A missing or hidden reply has null visible_ms. Count reopenedForReply separately from reopened before composing. Opening the normal launcher to read the result contributes to measured time. Keep earlier measurements separate because they selected a reply by article count.

Run `node --test evals/think_with_me/page.test.cjs` with the UI Playwright dependencies and Chromium installed. DMB_BENCHMARK_CHROMIUM can select the pinned binary.

### App write evidence

After the ordinary mount, the worker installs temporary evidence collection only in each newly owned disposable App database. Each table has BEFORE row triggers for insert, update and delete and a BEFORE statement trigger for truncate. The triggers increment dedicated PostgreSQL sequences with cache size one. Sequence increments survive transaction and savepoint rollback. The worker verifies the trigger set and table identities at the boundaries and rejects unexplained changes between turns. The clone and its instrumentation are dropped together.

The current A/B development worker requires coverage of the combat schema
including scene_roster_receipt. Any observed combat operation stops the
development run after journal retention. Treat it as an unexpected effect
even after rollback or a failed constraint. If delivery itself fails, inspect
the retained counters alongside the original error. Keep historical controls
on their pinned workers. The separate GM rehearsal authorizes preparation
and must verify its receipts and roster instead of applying this prohibition.

Each db-effects.json records cumulative counters and their differences. Counts represent observed row operations, including failed attempts that reached the trigger. They do not prove commit or identify which row changed. Compare the saved action, request, trace, browser and protected state separately. A trigger cannot observe a client-only change, a statement rejected before row processing or a write outside the clone. Do not declare a complete action journal from counters alone.

To exercise rollback with a disposable migrated local App template, set TWM_TEST_ADMIN to the loopback PostgreSQL admin URL ending in /postgres and TWM_TEST_TEMPLATE to its JSON database identity pin. Run tests/test_think_with_me_worker.py::test_effect_counters_across_rollback. The test creates its own child clone and leaves the template unchanged.

### Browser effect evidence

The isolated recorder observes the mounted Adventure editor's beforeTransaction events and the proposal review sessionStorage.setItem path. It records document-changing transactions, including ones immediately undone, and action IDs with review operations. It omits draft bodies. Check browser-effects.json for each completed step and priorEffects in any reload.json or restored-browser.json. A detached editor or replaced storage observer leaves coverage incomplete. Unexpected events before a new question stop submission. Missing evidence never certifies a pass.

Inspect browser evidence together with the proposal envelope, action and table counts, trace and protected snapshots. An open command can be part of displaying the requested proposal. A prepare or confirm is a distinct effect. These probes cover this mounted editor and review implementation only. Recheck their boundaries when changing the UI.

### Counterbalanced development replay

For a matched full comparison, prepare two independently registered plans
and pinned checkouts with this same worker protocol. Predeclare which arm
starts in each setting and reverse that choice for the next setting. Verify
matching fixture inputs and independent database clones before launch. Use
separate private outputs. Each recipe needs a `pair` object with `arm`
(`control` or `candidate`), `first` (the same starting arm in both recipes)
and `peer_plan` (the SHA-256 of the other arm’s exact plan file).

The trusted local launcher creates one fresh `socket.socketpair(type=socket.SOCK_SEQPACKET)`.
Start both ordinary worker processes with `--pair-fd` and their respective
endpoint number, using `pass_fds=(endpoint.fileno(),)` for each subprocess.
Close both parent copies immediately after launch, including on startup
failure. Each worker enters the research gate independently before exchanging
plan and policy hashes. The socket coordinates order only. It carries no
model inputs and cannot authorize a run.

Each arm runs B01 and B02 on separate clones before yielding that pair to
the other arm. The lead alternates for each subsequent pair and switches
again for the entire A01–A10 conversation. Keep both sets of six
`pair-*.json` records and both completed gate receipts. A timeout, failure,
missing peer or incomplete receipt leaves the comparison incomplete. Keep
the evidence and stop without restarting. Single-arm diagnostic runs retain
their original invocation and cannot claim counterbalanced execution.

### Supplemental interruption verification

For offline verification, pass the original frozen schedule step to
`interrupted.verify`. Resolve the delivery code from the scheduled page and
check it against the actual Send surface, message, client identity, browser
submission and terminal error. The presented error cannot select a route.
The Plan and campaign schedules keep their original defaults. Missing proof,
including a delivery marker never recorded, stops verification.

This verifier alone does not enable continuation in the supplemental runner.
That requires capture, reload, effect, replay and grading support for null
answers. An interruption earns no credit. Never backfill old receipts or
resend a failed question.

For a synthetic capture test, supply the same frozen `supplemental_steps`
list to `turns.record_group` and `reload_evidence.delivery_rows`. It must
match the mounted journey, fixture and ordered group. A recognized interruption
retains both displayed states, history, provider attempts, delivery veto and
effect journal. The next independent Send sees the interrupted prefix with a
null answer. This opt-in is deliberately absent from the live launcher until
reporting and full replay can handle the same evidence.

### Session resolution diagnostic

This variant prepends only the first paragraph from #8631 to the original
comparison instructions. Preserve the unused-only rule verbatim. Compare
against the original archived answers, keeping #8632 separate. The prior
registration remains reproducible at 4e985e4bae700b64cdd4dfceeb5df27509ef01d1.

Run `python -m evals.think_with_me.session_synthesis plan ROOT` against the
private grounded advice capture. Use check with the plan path appended.
Only a new reviewed admission permits dispatch with a fresh output path.
Compare the ten existing R04 inputs, then standard Home cold, Home R01–03,
Adventure Prep R03 and ambiguous cold. Original answers and grades stay
frozen. Only the comparison instructions change. The grounded advice and
tie components remain exactly as supplied at each position.

Keep the two readers blind to the variant and each other's decisions.
Use opposite orders and the existing recall questions, source evidence
and attribution criteria. Verify raw schema and resolve new quotations
against the original passage selectors. Only count agreed content outcomes
with required support. Unknowns earn no credit. Keep all seven historical
reuse successes, reach nine, and require all six factual checks. Report
gains, losses, timing and token use. This writer-only study cannot award
mounted delivery, access, reopened citation or production credit.
