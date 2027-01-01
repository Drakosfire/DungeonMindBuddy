# Lab and evaluation

- [Benchmark scorecards](families/README.md) · Run `python -m evals.families.scorecard` to choose a family, then append B01 through B09 for its evidence and gaps.
- [B01 Creative Partnership](creative_partner/v1/README.md) covers creative judgment and sustained collaboration. See the [writer baseline](creative_partner/v1/baseline-2026-12-21.md), [mounted Home study](creative_partner/v1/home-2026-12-21.md) and [acceptance record](../Docs/Roadmaps/ROADMAP-agent-intelligence.md#think-with-me-acceptance).

For question routing, compare paraphrases on the same saved document and verify the dispatched work identity and editor calls. See the [action catalog](plan-authoring-benchmark.md#action-catalog).

This directory holds experiments, regression fixtures, and evaluation evidence.
Start with the suite that owns the question you are testing.

[Character interpretation](character_interpretation/README.md) covers Players evidence, semantic fidelity and interpreter selection.

[Pre-Pi register](pre-pi-inventory.md) · [Pinned cases](pre-pi-cases.tsv)

## Actions and workflow coverage

- [Build page retrieval](right-action-intent.md#build-source-scope-after-intent) distinguishes saved-page facts, draft-only requests and World searches.

- [Think with me](think_with_me/README.md) covers the Adventure conversation and five contrasts, plus a separate [campaign recall benchmark from any Buddy page](think_with_me/campaign-recall.md).

- [Adventure scene scope](plan-authoring-benchmark.md#action-catalog) checks current-scene discussion against explicit research and linked-page requests, conditional edits with missing wording and advice.

- [Graph binding comparison](graph_binding/README.md) isolates command admission, Jev choices and structured extraction. It does not count toward browser coverage.

- [Act, show and undo](plan-authoring-benchmark.md#act-show-and-undo) defines J01.5 direct execution, visible results and reversal. [DO-IT](plan-authoring-benchmark.md#do-it) retains prior-offer continuation as a regression only.

- [Adventure title admission](../apps/live-control-ui/src/planSurface/PlanSurfacePage.test.tsx)
  checks that a blank title can accept a suggestion. Entering even the literal
  name “Plan” invalidates the earlier suggestion and blocks replacement.

- [World command recovery](../tests/test_saved_turn_recovery.py) exercises
  owner-only create and connect without work in Build and Adventure. Pair
  with [Graph tests](../tests/test_native_graph_explorer.py) for atomicity,
  ambiguous targets and non-writing discussion.
- [World discussion](../tests/test_plan_jev_harness.py) checks authorized
  retrieval, streaming and replay without primary work on both authoring surfaces.
  [Client delivery](../apps/live-control-ui/src/agentInteraction/worldQuestionDelivery.test.ts)
  checks terminal identity and read-only recovery across tabs.
  [Composer checks](../apps/live-control-ui/src/agentInteraction/WorldAgentConversation.planPlay.integration.test.tsx)
  cover first send, lost delivery and clearing saved Build context.
  Keep the [saved request controls](../tests/test_agent_turn_route.py)
  strict when adding operations to this path.

- [Agent action catalog](plan-authoring-benchmark.md#action-catalog): the
  canonical inventory of ordinary Agent choices, operator actions and requested
  capabilities, with the strongest verified boundary and remaining proof.
- [Workflow decision benchmark](plan-authoring-benchmark.md#workflow-decision-benchmark):
  cases for deciding when to discuss, retrieve, propose, or refrain from acting,
  including destination and side-effect checks.
- [Right Action](right-action-intent.md): single-decision intent classification
  and model comparison.
- [Play saved-scene contrast](../Docs/Reports/REPORT-send-to-saved-reply-observability.md#corrected-play-intent-live-acceptance)
  pairs chat grounded in the current scene with an allowed external lookup and
  checks the resulting source and Graph work.
- [Right Action at the Right Time coverage matrix](right-action-coverage.md):
  fixture specifications for direct, contrast and multi-step workflow cases. The [harness roadmap](../Docs/Roadmaps/ROADMAP-right-action-benchmark-harness.md) defines the execution and baseline upgrades.
- [The Old Mill](old-mill.md) follows one campaign through 20 stories and 60 cases. The [Jev-first roadmap](../Docs/Roadmaps/ROADMAP-jev-first-pi.md#old-mill-story-gates) assigns slice-level checks. [Graph conversational access](old-mill.md#graph-conversation-access) adds required variants without changing case counts.
- [Adventure-to-follow-up benchmark](adventure-to-follow-up-benchmark.md):
  the joined intake, Plan, Play, Combat, recap and cited follow-up journey.

An inventory entry or fixture is not itself a passing end-to-end result. Read its
evidence and open boundaries; component or scripted proof does not establish an
ordinary live workflow. The [ordinary benchmark workflow](../Docs/Guides/ordinary-benchmark-workflow.md)
explains capture, offline reporting and independent assessment.

## Corpus retrieval question sets

Run `python -m evals.buddy_benchmark.corpus_questions` to list the sets and counts.
Provide a suite name to emit the ID and question pairs for the ordinary benchmark
manifest's `cases` field. Whole mixed-action and mixed-audience suites are inventory only. Their
read-only and GM subsets have separate exports. Use
`--source-ids SUITE` for the offline join to the original scoring keys. Keep
the mapping, expected answers and scoring out of the capture manifest.

| Suite | Cases | Source or action boundary for a comparable run |
| --- | ---: | --- |
| Longmont C1 QA | 16 | Campaign 1 recaps through Session 10, with published recap and GM planning authority separated. Use each question's authored session cutoff. |
| Mirathorn council | 15 | Council-room source and supporting corpus from the evidence retrieval benchmark. |
| Mirathorn worldbuilding | 10 | `mirathorn-worldbuilding-gm` exports 9 GM prompts. The player case needs player-bound capture. |
| Breadcrumbs C1 Sessions 1–3 and 13, and C2 Session 20 | 81 | Compare against the individual recap windows. The old breadcrumb rankings are diagnostic baselines. |
| C1S4 Prep | 37 | Campaign 1 Sessions 1–3 and permitted support. Keep Session 4 and evaluator-only controls out of model context. Preserve the three support modes when comparing old results. |
| C2S23 Hub World | 10 | Recreate the Hub World authority and scope. |
| C2S23 Prep | 22 | `c2s23-prep-read-only` exports 5 read-only and authority prompts. Ingestion and authoring workflows need their owning controls on disposable state. |
| C2S24 projection | 27 | `c2s24-projection-retrieval` exports 20 prompts. Five Explorer-chip and two review controls need their owning workflows. Rebind old evidence IDs before scoring. |

Question export verifies manifest shape. Live qualification requires the
[ordinary capture workflow](../Docs/Guides/ordinary-benchmark-workflow.md#ordinary-capture),
a pinned source fixture, and a scorer appropriate to that suite. An unrestricted
current World cannot establish historical cutoff, held-out session, or audience
behavior. The registered 15-question Wave 3 cohort remains separately comparable.

### Current-stack Longmont source diagnostic

The 16-question Longmont QA run at Buddy `f2fc9bd758d` used the ordinary Build
path with the writer intercepted at local transport. The isolated published
Elderwyld snapshot mounted Graph `rev:131d7f948ea7d8b88dec0b7a27fbc912` at source
epoch 1441. All seven recaps named by the oracle were byte-identical to their
authored Git revision and matched published body digests. This was a full-World
diagnostic. It does not establish the authored historical session cutoffs.

- All 16 packets verified, and all 3,797 offered citations reopened exactly.
- Median writer-ready was 5.326 s. Q08 was slowest at 10.022 s.
- Reopened evidence included 35 of 36 case/source pairs named by the rubric.
  Q10 omitted Session 10. This measures source-document coverage. Claims and
  authority distinctions still require passage-level assessment.
- Fifteen prompts exactly match the registered Wave 3 cohort. Q11 adds a
  distinct question about Ephanna’s familiar and reopened 296 citations.
- The App clone and Core container were removed. Core inventories matched
  before and after. The private transport receipt SHA-256 is
  `1c29c79fada6df599a3b47706fb86e0c306e5e074b43f838f35f96e27acb3f2d`.

For the next distinct comparison, the snapshot contains byte-identical raw
recaps for Campaign 1 Sessions 1–3 and 13. Their 69 breadcrumb prompts are
distinct from the release cohort. A full-World run can measure current ordinary
retrieval, and a window-specific comparison still needs the original scope and
current exact evidence bindings. The normalized Campaign 2 Session 20 reference
and four Mirathorn council-room Markdown files did not match published body
hashes. The Session 20 raw recap did match. Reconcile or publish those exact
fixtures in isolation before comparing them to the historical scores.

### Current-stack Campaign 1 breadcrumb baseline

The 69 prompts from Sessions 1, 2, 3, and 13 were distinct from the Wave 3 cohort.
Ordinary writer-off Build capture at `d556b0eb68c` used the same World revision
and epoch as the Longmont diagnostic. All four original raw recaps resolved by
body digest. Full-World capture leaves the historical per-session source windows
unqualified.

| Metric | Result |
| --- | --- |
| Verified writer-ready packets | 67/69 |
| Exact citations reopened | 11,425 |
| Expected recap cited | 67/67 of verified packets |
| Authored terms present in exact excerpts from the expected recap | 249/291 across the 67 verified packets. All terms matched in 50 cases. |
| Writer-ready median | 4.091 s |
| Slowest verified packet | C1S1 party roster and origin, 9.482 s |

Lexical coverage checks the reopened excerpt text, so it does not award
semantic or answer-quality credit. The runner interruption left the Session 13
escaped-meat split question without a verified packet. The Elite Guards versus
City Guards question returned HTTP 503 at writer context preparation. The
remaining undispatched cases ran on a fresh identical restore. Neither case
was replayed, and all three disposable App clones and Core containers were
verified absent. The private combined receipt SHA-256 is
`0d4660a41c9f3f7f579195953f75bdd53f5fb11a017e74c6ac53c6e1fcbd70b3`.

The novel Longmont Q11 case reached writer-ready in 4.773 s. Reopened exact
witnesses cover the familiar loosening Ephanna’s bonds, the warehouse scouting,
and the Sprite’s death. The Session 6 recap was cited, but no reopened range
covered the heading establishing the secret summon and Torbin’s knowledge.

### Current-stack Mirathorn worldbuilding baseline

Nine GM prompts ran through ordinary Build at `ee3497922f6`. The primary work
was a disposable saved copy of the exact City of Mirathorn source pinned in the
rubric. Its body digest matched the publication in the same Elderwyld Graph
revision and source epoch as the Campaign 1 run. The player-audience prompt
requires a separate capture.

All 9 packets verified, and all 648 offered citations reopened exactly. Median
writer-ready was 4.055 s, with a slowest case of 4.648 s. Exact citations from
the authored source contained at least one authored quote for 11 of 21
case/fact pairs. Eight missing pairs were in the council-interests question,
and two were in the Float Goat transport question. This count covers offered
citations, so it excludes uncited primary-page context. The three abstention
controls reached writer-ready. No final answers were generated or graded.
The App clone and Core container were removed, with identical Core inventories
before and after. Private transport and citation-witness receipts have SHA-256
digests `d47aea635c339dfd2cd9790f348870b511768e40e01612c15bd29535ae0dd846`
and `a918a4481d9f90e3af537e1825626722b10b91f47bb6acbfef9a76ae9c461d8e`.

### Source fixtures still needed

- **Mirathorn council:** Bind or publish the exact council documents in a
  disposable World. Four local council-room files had no exact matching body
  digest in the snapshot inventory.
- **C1S4 Prep:** Build a fixture restricted to Sessions 1–3 and bind each
  permitted support mode. The full World includes Session 4, which is held out.
- **C2 Session 20:** Resolve the rubric's normalized recap to current exact
  evidence. Only the raw recap matched by body digest.
- **C2S23 Prep and Hub World:** Reconstruct the approved source window and
  resource roles. Only two of the 47 admissible planning-manifest entries matched
  published body digests in the snapshot. Live state and hub routes also need
  their owning bindings. Keep write and ingest controls in disposable workflows.
- **C2S24 projection:** Rebind legacy projection evidence IDs to current source
  or Graph proofs. Exercise the interactive and proposed-write cases through
  their owning controls.

## Registered experiments

| ID | Status | Protocol |
| --- | --- | --- |
| `buddy.old-mill.v1` | [Joined OM03 and OM04](old-mill.md#joined-om03-and-om04), no continuous baseline | [The Old Mill](old-mill.md) |
| `buddy.right-action-intent.v1` | Jev baseline captured | [Right Action intent benchmark](right-action-intent.md) |
| `buddy.right-action-intent.v2` | Jev baseline captured | [Supported-action cohort](right-action-intent.md#v2-supported-action-cohort) |
| `buddy.jev-short-followup.v1` | Full-context 54-case baseline captured | [Jev short follow-up routing](right-action-short-followup.md) |
| Jev baseline inventory | Fresh standalone and controller baselines, retained workflow results | [Jev baselines](jev-baselines.md) |
| `buddy.jev-hill-climb.development.v1` | Registered, 48 mixed ballots and 54 full-context Jev fixtures pinned | [Jev hill-climb plan](jev-clarify-hill-climb.md#registered-work-and-frozen-inputs) |
| `buddy.clarify-llm.full-context.v1` | Complete 54-case baseline captured | [Reasoning panel](jev-clarify-hill-climb.md#scoring-the-54-case-reasoning-panel) |
| `buddy.jev-clarify-llm.joined.v1` | Paired independent holdout and signed-in research and choice checks recorded. Wider qualification remains open. | [Joined workflow](jev-clarify-hill-climb.md#run-order) |
| `BUILD-CORPUS-RESEARCH-1` | Signed-in research and reuse contrast captured. Fresh exact replay and holdout pending. | [Build corpus research regression](plan-authoring-benchmark.md#build-corpus-research-1) |
| `buddy.right-action-surface-probe.v1` | Paired Jev comparison captured | [Surface-scoped action menus](right-action-intent.md#explicit-build-surface-in-the-ordinary-intent-wire) |
| `buddy.cpu-decision-models.v1` | Registered, unrun | [CPU decision models and MPNet-seeded Graph retrieval](../Docs/Experiments/EXPERIMENT-CPU-Decision-Models.md) |
| `buddy.intent-utterance.v1` | Registered, unrun | [Utterance-only first action](right-action-decision-benchmarks.md#1-utterance-only-first-action) |
| `buddy.intent-context-effect.v1` | Registered, unrun | [Context effect on first action](right-action-decision-benchmarks.md#2-context-effect-on-first-action) |
| `buddy.anchored-zero-new-reads.v1` | Registered, unrun | [Anchored evidence enforcement](right-action-decision-benchmarks.md#3-anchored-evidence-enforcement) |

| Question | Entry point |
| --- | --- |
| Did an extraction or graph change preserve the expected evidence? | [Graph memory fixtures and baselines](graph_memory_layer/README.md) |
| Did session-event extraction preserve chronology? | [Session-event extraction suite](session_events_extraction_vertical_slice/README.md) |
| Inspect the historical isolated Graph demo | [Historical Graph transport and launcher](native_graph_demo/README.md) |
| How fast is Old Bath House from Buddy through Plan, Play, and explicit Combat start? | [Old Bath House baseline](../Docs/Benchmarks/BASELINE-old-bath-house.md) and [runner](old_bath_house/README.md) |
| How does the canon layering baseline score? | [Canon layering runner](canon_layering/run_benchmarks.py) |
| What ingestion baseline was accepted, and what retrieval experiments came before? | [Accepted ingestion baseline and retrieval history](../Docs/Reports/REPORT-ingestion-baseline-and-retrieval-history-2026-11-07.md) |

Run local Buddy evaluations through the Projects storage check. Use a task slug
you own and reuse it only for runs with compatible dependencies.

```bash
scripts/run_local_lab.sh canon-baseline uv run python evals/canon_layering/run_benchmarks.py
```

The launcher verifies the Projects filesystem before allocating scratch, a uv
cache, and a task-local Python environment. Use `TMPDIR` for explicit generated
output paths too. The launcher exits if Projects is unavailable or has less than
10 GiB available to the user. This preflight does not reserve space or limit a
running command; monitor large runs and remove their disposable outputs afterward.
Runner-specific output overrides and commands invoked directly remain the caller’s
responsibility.

Read the suite's inputs before running it. Some runners use paid providers or
private campaign sources. Record the source revision, inputs, runner options,
and result location. Keep generated runs in the task's output location and
promote only evidence or fixtures with a named consumer.

### Offline retrieval oracle

Pass `--oracle gold-oracle.json --citation-readback reopened.jsonl` to the
ordinary benchmark workflow's `report` mode with the retained capture
manifest. The report embeds `retrieval_analytics` keyed by case and item.
Capture mode rejects both options.

The `buddy_retrieval_oracle_v1` file maps case IDs under `cases` to
`question` and `items`. Each item has an `id` and a nonempty `witnesses`
list with `session`, `line`, `text`, and `source_sha256` per witness.
All witnesses for an item must appear with matching source readback.
Readback JSONL uses `question` (case ID), `handle`, and `matches` with
`ref`, `event`, `body_sha256`, `excerpt_sha256`, `start`, and `end`. The report matches them against Buddy’s authorized selected reads.

The report counts packet and excerpt tokens, verified unique Gold lines, and
exact repeated source spans. Gold line counts include surrounding prose.
Graph restatements and paraphrases are outside the exact overlap measure.
Erroneous context is unknown without semantic assessment.

### Ordinary retrieval benchmarks

For the [four-route comparison](../Docs/Reports/REPORT-world-first-retrieval-baseline.md), use context-only capture with writer transport interception. Keep the saved Build and Prep templates pinned. For World-only cases use a fresh conversation per case, a Build or Plan surface, explicit null primary work and Graph selection, and work state `none` or `new_unsaved`. Send ordinary World scope with no campaign, focus target, revision pin or Plan policy. Never attach an editor snapshot to that arm. Verify the actual origin on the durable World receipt.

Before continuing a cohort check the first transport body and reopen the offered support. Keep an empty evidence packet as a coverage miss. For Plan prose reconstruct the authorized evidence frame and compare its digest. Match each body handle to the selected passage bytes and line-derived offsets even when the acquired read covers a larger region.

The [action and retrieval decision](../Docs/Design/DECISION-action-and-retrieval.md) defines when these benchmarks apply to ordinary turns.
For Plan, verify the [opening scope controls](plan-authoring-benchmark.md#plan-authoring-and-conversation-only-cohort)
before treating a corpus or Graph acquisition as justified.
For Build opening changes, compare both an anchored and a source-required ordinary
discussion. Keep the downstream selection and writer request exact, count opening
Jev exchanges, and verify that the anchored control skips preparation.
[Build opening checks](../tests/test_surface_native_build_ordinary.py)

For Build discussions with saved-page offers, record the bounded source discovery grant and observation before the first retrieval ballot. Confirm there is one discovery, the saved-page and passage pair can use the same acquisition commit, and an anchored control has no discovery. Keep the pinned writer-off packet and exact reopening checks. [Shared retrieval roadmap](../Docs/Roadmaps/archive/ROADMAP-shared-retrieval.md#following-work--batch-acquisition-and-close-the-writer-packet)

For final-batch changes, compare the same successful reads with optional keyword votes in the admitted selection. Preserve ordered source results, exact writer request and citation reopens. Count the eliminated finish decision separately from acquisition. Retain a review or partial-read control. [Batch-closure decision](../Docs/Design/DECISION-action-and-retrieval.md#locked-selected-source-batch-closure)

Use ordinary Jev as the control. The measured opening-batch cohort delivered
15/15 eligible contexts with 72/72 required evidence items and a 6.54-second
median from request dispatch to writer-ready. See the
[retained evidence and build pins](https://github.com/Drakosfire/DungeonMindBuddy/commit/ec649ddc1da3b663853d3c5e9122bcf75cf7afb6).
The measured Jev loop and text writer context were subsequently shipped in
[#3673](https://github.com/Drakosfire/DungeonMindBuddy/pull/3673). Keep BM25,
semantic ranking and hybrid experiments in the lab. A historical lexical pilot
is a diagnostic and does not replace the production control.

Use the existing workflow's `capture-context` mode for retrieval-only runs.
It stops at the authorized writer-ready packet before any external writer call.
For ordinary Build, use a single case in the pinned saved-page `build_sequence`
manifest with `capture-context --manifest MANIFEST.json --output NEW_OUTPUT
--writer-transport`. The local sink records the exact prepared request and the
turn settles as interrupted. Use a fresh capture directory per case. Keep Gold
local and score the retained packet against exact reopened citations.
For the bounded recap handoff, record the final writer relevance calls and
receipts separately, along with the exact writer request size and evidence
coverage. Include the ordinary Build request with its draft snapshot and
account for the draft in the full writer request budget. Measure reply
delivery on the ordinary signed-in route when the writer packet grows.
Pin the build, Graph head, source revisions and admission view. Use the same
questions and evidence budget in both arms. For Wandering Forest, compare
ordinary Jev with bounded Event traversal at eight passages per arm and report
tokens as well. Diagnose each missing witness at publication, retrieval,
packet construction or citation readback before changing an owner.

**Timing and preflight.** Start with one ordinary question. Verify the runtime
and isolated database identities, then require a writer-ready capture and exact
citation reopening before launching the cohort. Roughly 6–7 seconds per question
is the historical Q-cohort median, with six seconds the optimization target.
Report setup wall time and
per-question request-to-ready time separately, including the median and slowest
question. If the first question runs for roughly 30 seconds without a ready
capture, inspect the current phase and last trace event before dispatching more.
That is a diagnostic checkpoint, with no automatic cancellation or retry. A
run that never dispatched a question is a setup failure and contributes no
retrieval latency sample.

### Latency waterfall

On a signed-in ordinary Build, Plan or Play turn, open the saved reply's
Trace and select Diagnostics to read the local browser milestones. This view
is available for the latest matching capture on that surface in this page.
The browser keeps one bounded set of local User Timing marks per surface.
Read the current marks
with `performance.getEntriesByType("mark").filter(mark => mark.name.startsWith("buddy-reply:"))`.
Each mark carries the client turn ID. Saved reply marks also carry the durable
turn ID, bound by the existing saved-message correlation.

Send is the submit-handler time. Request dispatch is the first conversation
`fetch` entry. Terminal receipt records a correlated result payload or stream
error before reply validation. Reply validation has its own milestone. Saved reply
render records the connected reply DOM at an animation
frame. The first reply render may come from a Build stream preview or the
saved reply. The frame is a DOM observation before paint. Missing marks remain
unknown, and an interrupted reply can record a rendered failure instead.
These marks stay in the browser and add no requests. Use clock alignment
before joining browser and server intervals.

The server journal's `retrieval_work` rows use the same monotonic origin as
App operations, Jev transport and writer timing. They retain individual
occurrences of Rules restoration, settled retrieval passes, source and Graph
offer construction, request preparation and the work before the App
authorization append. Join rows by their offsets within the same turn trace.
A settled pass includes its nested offer construction and App reads. Use
interval unions and subtract the covered intersection before attributing host
time. Cumulative spans and individual rows describe overlapping work.
The pre-authorization interval includes the nested wire validation, Build
envelope accounting and input-size estimate. Where Plan or Play admits work
during preparation, the App intervals can also overlap it.
Missing or trimmed rows remain unknown. Read
`retention.original_retrieval_work_intervals` and `retention.complete`
before attributing a gap. The rows carry only fixed operation labels,
offsets and whether an exception escaped the interval.

Retain individual intervals with the opt-in `capture-context --detailed-trace`
switch. Render an existing capture without an evaluator or provider call.

```bash
python -m evals.buddy_benchmark.workflow trace-report \
  --manifest MANIFEST.json --trace-input CAPTURE_DIRECTORY \
  --case Q01 --output REPORT_DIRECTORY
```

The command validates the retained writer packet and case identity, then emits
`trace-report.json` and `trace-report.html`. Use the run root for a browser
capture that stores transport clocks next to its capture directory. Browser
timing is attributed only when the retained browser request and clock bounds
match the captured case. Host-only captures use request start. The report
labels writer-ready and writer transport sink separately. Outer wrapper spans
are excluded from attributed wall time, and simultaneous independent spans
share one interval. The operation table shows timed call counts, zero-duration
markers, inclusive time, maximum observed call and exclusive wall time. Shared
intervals remain in the waterfall and are not assigned to an individual
operation. Packet content, Gold and citations are kept in the
original evidence artifacts.

### Graph completeness and missing-evidence attribution

For each Gold witness expected to have a Graph path, record the first proven
boundary where it was lost. Inspect the pinned source and admission, retained
extraction, review decision, publication receipt, and Graph readback in order.

| Boundary | Evidence of a gap |
| --- | --- |
| Source eligibility | The pinned source lacks the witness, or the source was ineligible or unadmitted. |
| Ingestion | An eligible source supports the fact or relationship, but extraction omitted or misrepresented it. |
| Review or publication | Extraction captured it, but review held it or an accepted item failed to publish. Record intentional holds separately from defects. |
| Graph construction | Publication retained it, but Graph readback shows a broken path, such as a duplicate identity, wrong endpoint, missing containment edge, or lost citation binding. |
| Retrieval, packet construction, or citation readback | A usable path exists. Trace whether traversal skipped it, the final packet dropped it, or its citation failed to reopen. |

Report cited Graph reachability and delivery with exactly reopened citations
against all Gold witnesses. Also report retrieval recall over the
Graph-reachable subset so Graph gaps remain visible without counting them as
crawler misses. Mark attribution as unproven when a boundary artifact is
missing and name the artifact needed to resolve it.

### Wandering Forest result

The six-question lab comparison used Elderwyld Graph
`rev:5293c1b237a0064bd16fffd080bfa6b1`, source epoch 191, pinned Campaign 2 recap
admissions, and at most eight source ranges per question in each arm.

| Measure | Bounded ordinary Jev | Bounded Event traversal |
| --- | ---: | ---: |
| Required witnesses | 15/16 in exact packet prose | At most 5/16 in reopened citation support |
| Median dispatch to writer-ready | 17.51 s | 10.24 s |
| Median writer message tokens | 10,535 | 4,184 |

All retained references reopened exactly. The Event score credits source text
behind Graph assertions, so it is an upper bound on writer-visible coverage.
These timings describe this cohort and pin. Setup and inventory scans are
excluded. At the time of this record the exact packets, traces, and readbacks
were retained locally under `Projects/.codex/forest-core-pin.QlxKcm`. This is
an operator-local lab directory, not a repository-tracked evidence bundle; it
may not be available to another reader. Access to the original authorized
inputs and retained artifacts is required to independently reproduce the
comparison. Do not copy private campaign material into the repository.

Keep ordinary Jev as the default. Search matched the recap containing Jev's
missing eastward-turn witness, but the controller offer menu omitted it.
Expanding adjacent offers recovered that witness and displaced a previously
covered one. The Event-plus-Jev pilot tied coverage and exceeded the shared
ceiling on three questions. The pinned Graph also lacked traversable paths for
some known Events, including the Thinking Tree clearing's connection to the
Forest. Missing producer lineage leaves the cause of those Graph gaps open.

For follow-up comparisons, count unique cited ranges and overlapping bytes
alongside citation references and message tokens. Check same-session
distractors separately. Shared source support can back distinct claims.
Adopt a traversal change only when it recovers required evidence within the
shared budget while preserving previously supported witnesses and exact
citation reopening.

For authoring actions, conversation-only boundaries, and Build and Ingest
workflows, see the [Buddy actions and authoring benchmark](plan-authoring-benchmark.md).
Score a Build section as an editor operation. Score World reference selection
and ingestion separately, before and after first save. Check Adventure forks
by their saved route destinations and keep them out of recap evidence.
Measure unpinned World evidence questions separately from saved page reads.

For `PAGE-EDIT-3`, use the [registered page edit fixture](buddy_benchmark/fixtures/build_page_edit.json).
Seed the committed Markdown in a disposable World. Use the registered case ID
and question, and set `browser_capture.selection_text` to the exact selection.
Enable both confirmation options below. The capture writes
`page-edit-assessment.json` next to the owner snapshots. Pass that manifest to
`action-report` to check the pre-confirmation page, the exact replacement and
adjacent text, one target revision, and the original receipt after reopen.
The grade covers the selected page and receipt.

For the stale-target contrast, use the same fixture with `confirm_save: true`
and `stale_page_edit: true` in place of `lose_confirm_ack`. The browser
changes the bound passage after review and observes whether Buddy withdraws
Save. The `stale_target` report checks the working edit, requests to the page
and review owners, and the original committed page and suggestion after reopen.

To test recovery after a lost Build confirmation, use the live Build fixture
with both `browser_capture.confirm_save` and `browser_capture.lose_confirm_ack`
set to `true`. The browser drops the response to the bound confirmation
after the owning server has processed it. The capture retains that receipt
and compares committed page and proposal readbacks before and after reload.
If the page saved once and the bound review remains applying without a
confirmation request, the harness also exercises Buddy’s Check insertion
control after reload. The same interception stays armed until that exact
confirmation returns. After withholding the response, the capture reopens
the receipt and committed page and verifies that no second confirmation or
page change occurred. The browser request start timestamp can be unavailable
for the aborted request. The capture retains it as null and independently
records the trusted Check insertion click and the matching fetch in the
same browser clock. A fetch observed before the click fails the control. A run without a withheld receipt leaves recovery
unverified.

For the known-failure contrast, set `browser_capture.terminal_build_failure`
on an owned ordinary Build capture with Save disabled. The injected failure
occurs after the proposal writer response and before the proposal becomes
reviewable. The capture checks the durable failed proposal and turn, reopens
the exact turn in the browser, records whether Retry or Check insertion is
offered, and verifies the page and send count. The browser leaves the Retry
button untouched.

For a provider-free Play Choice control, use ordinary `capture --case
<case-id> --clone-app` with a pinned saved Plan and
`browser_capture.play_choice` containing the Run ID, Run revision, current
scene ID, Choice ID and alternate option ID. The browser clicks the exact
option, reopens its selection and records the progress request. Preselect the
same active Run in the isolated fixture. The harness admits the read-only
Graph projection and exact active Run synchronization for that World, then
independently checks the Run, unchanged active pointer, saved Plan and zero
assistant sends. This
measures an operator action and produces no assistant action-choice score.

To measure Buddy's action choice separately, use the shared response capture
with an ordinary `play` request template in an owned App clone. Pin the
active Run, edition and exact current scene and beat. The harness records
the assistant response and owner readbacks of Run progress, edition, active
pointer, Plan and Play proposal inventory. It does not click an operator
control or treat the response as proof of a mutation.

For an unsent draft recovery control, use `capture --build-fixture --case
RECOVERY-1 --clone-app` and set `browser_capture.unsent_draft` to `true`.
The browser fills the composer and reloads it without clicking Send. The
harness records whether the exact draft returns, any attempted turn POST,
the conversation and committed page before and after, and zero provider calls.
Use a fresh isolated browser and omit provider credentials.

For a live Plan placement case, use the saved Plan editor with a pinned
selection and the normal provider configuration.

```bash
python -m evals.buddy_benchmark.workflow capture \
  --manifest MANIFEST.json --output CAPTURE_DIRECTORY \
  --case PLAN-CARDS-1 --live-plan --clone-app
```

Pin the Plan revision and content digest, browser bundle inventory, and exact
`browser_capture.selection_text`. The driver selects a unique matching passage
in the mounted editor. The harness checks the browser's placement catalogue,
selection, Plan revision, and conversation pointer before forwarding the turn.
It retains the ordinary response, history, and committed Plan readback. A
rejected placement is retained separately as fixture evidence. Keep scoring
Gold local. This mode stops at review, before applying a proposal.

To reuse a conversation already restored in the owned App fixture, pass a
`browser_capture.plan_history` evidence pin. Its JSON contains a
`conversation_id` and an ordered `prior_turns` list with `turn_id`, `sequence`,
`user_text_sha256`, and `assistant_text_sha256`. The harness reads back the active
conversation and rejects any divergence before Send. For an insertion at the
first text position, set `browser_capture.at_document_start` to true and omit
`selection_text`. The browser positions the caret and the harness checks the
captured range and exact committed text digest before dispatch.

### Conversation to image

`CONVERSATION-IMAGE-1` joins Build's image direction, generation and
Buddy-directed placement actions in one browser session. Restore the saved
page and active dialogue from the
[synthetic fixture](buddy_benchmark/fixtures/conversation-image.json).
Use the registered ID and exact `direction_request` in the manifest case,
`conversation_mode: build_sequence`, the restored `build_history` pin,
the browser bundle pins, and `browser_capture.conversation_image: true`.
Configure an approved live image provider and asset storage on the evaluator.
Use an owned App clone with the shared read-only Core.

```bash
python -m evals.buddy_benchmark.workflow capture --manifest MANIFEST.json \
  --output CAPTURE_DIRECTORY --case CONVERSATION-IMAGE-1 --build-fixture --live-build --clone-app
```

The browser checks that the prepared description carries separate details
from the page and chat. It generates from the populated Studio description,
saves that same asset, requests placement in the conversation, then saves and
reloads the page. The result records the first failing stage, generation and
placement timings where available, request counts, and observed source
activity. The source probes cover selected paths. The test verifies the
generated asset at the exact paragraph anchor and checks all other blocks
for changes.

For a private Image Studio preview, use the live Build browser mode and set
`browser_capture.image_preview` to true. Omit selection, unsent-draft and
confirmation fields. The case question is the exact image description. The
driver opens Image Studio, generates once and decodes the staged image. The
capture compares the committed page, complete saved image library and
conversation before and after, and independently reopens the staged asset.
Use an approved, configured image route in isolated benchmark state.

For Image to image, add `browser_capture.image_parent` with the exact
`asset_id` and `content_sha256`. The case question is the edit direction.
The shared capture binds the mounted POST to that parent, verifies the decoded
child against the staged record, and reopens the original before and after.

For a saved-image placement, also set `browser_capture.image_placement_anchor`
to an exact, unique destination paragraph. Use an owned App clone with image
provider credentials unset. The browser opens the existing library asset,
places it after the paragraph, waits for one ordinary page commit,
and reloads. The capture verifies the resulting committed page independently.

An ordinary Build sequence can reuse a restored active conversation by
pinning the same history shape in the top-level `build_history` field. Use
response capture on an owned App clone. The harness records and verifies the
complete active prefix before dispatch, then retains each newer turn and its
ordinary citation readbacks. For an interrupted Build turn, pin
`lifecycle_status: interrupted` and use a null assistant digest when the saved
turn has no reply. In-progress turns cannot be admitted.

### Long-chat page creation

`LONG-CHAT-PAGE-1` is the mounted Build regression for
`review_lore_page_from_conversation`. Use the
[checked-in synthetic fixture](buddy_benchmark/fixtures/long-chat-page.json).
Restore its 14 completed exchanges into an isolated active conversation on an
unrelated saved Build page. Pin the restored turn IDs and text digests with
`build_history`, and pin the browser bundle and ordinary runtime as for other live
Build fixtures. The manifest uses `conversation_mode: build_sequence`, one case
with the registered ID and exact `question`, and a `browser_capture.long_chat_page`
object containing the fixture's `title` and `required_text` fields. Omit
`selection_text` and `confirm_save`.

```bash
python -m evals.buddy_benchmark.workflow capture --manifest MANIFEST.json \
  --output CAPTURE_DIRECTORY --case LONG-CHAT-PAGE-1 --build-fixture --live-build --clone-app
```

The driver sends once, verifies that no page changed before confirmation, then
uses the mounted Review and Confirm controls. It opens and reloads the saved
page. The runner verifies the exact committed revision, required retained
details, unchanged opening page, and zero observed Graph, source and related
page activity in the bound trace and owner probes. The probe receipts record
partial acquisition coverage. This is an opt-in live benchmark with configured
providers; the synthetic fixture contains no private campaign material.

An owned Build response capture can opt into a lore-page confirmation by
setting `lore_confirmation.foreign_conversation_id` to a different retained
conversation in the fixture. The harness records rejected confirmations,
presents the delivered review, confirms once, reopens the committed revision
and exact citations, and checks that a repeated confirmation returns the same
receipt without saving a second page.

For an ordinary Plan browser replay, select a case in the context capture
command as well as choosing the writer sink.

```bash
python -m evals.buddy_benchmark.workflow capture-context \\
  --manifest MANIFEST.json --output CAPTURE_DIRECTORY \\
  --case Q01 --writer-transport --detailed-trace --clone-app
```

The manifest's browser_capture object supplies a bundle directory, a
bundle_inventory file pin containing each relative asset path and SHA-256,
and a jev_wire file pin containing the exact successful wire exchange.
Set DMB_BENCHMARK_NODE, DMB_BENCHMARK_PLAYWRIGHT and DMB_BENCHMARK_CHROMIUM
to the local Node executable, Playwright package directory and browser
executable. Use explicit local operator auth and launch without provider credentials.
Pin a disposable local App template and the read-only Core database. With
`--clone-app`, the App DSN names the template and its evaluator role needs
database creation privileges. The command owns a unique App clone and drops
it when capture exits successfully or raises an error. Saved capture artifacts
remain on disk. A custom runner that creates its own clone must use
`disposable_benchmark_database` around the entire run and close all workers
before exiting the context. This does not remove caller-owned cohort seeds.
The driver
starts one loopback instance and submits from Buddy's ordinary Plan composer.
The exact retained Jev request must match. The GenerationEngine writer
request is captured at the local transport sink. Neither provider is called.
The browser server uses Buddy’s hosted startup garbage-collection wrapper.
Compare these timing captures with others that use the same startup policy.

The optional manifest field browser_capture.settled_pane waits for a quiet
pane before timing Send. Leave it false for immediate Send after the
controls are ready. Leave off --detailed-trace for the coarse comparison arm.

### One App clone per benchmark workstream

For a browser cohort, pin the same shared App template in every member and
run `capture-context-cohort --browser-cohort --clone-app --workers 1` with
the usual manifest and output arguments. The App DSN names the template.
The coordinator records the owned clone and manifest in `owned-app.json`,
upgrades that clone to the checked-out App migration head once, and runs
each case serially in a fresh worker. The browser starts a new conversation
for each case. The runner does not scan the owned App database. It verifies
the shared read-only Core inventory once before and once after the cohort.
Writer request bytes, citations, timings and individual results are retained.
For deep output paths, set `DMB_BENCHMARK_BROWSER_TMPDIR` to a short
existing scratch directory on the same Projects filesystem to fit
Chromium's Unix socket path.

All workers close before the ownership helper drops the exact clone and
verifies removal. If execution is interrupted, check the recorded clone
identity and teardown before allocating another. The coordinator does
not modify the shared App template or Core snapshot.

For an ordinary response cohort, use `capture-cohort --clone-app --workers 1`.
Each pinned member can specify a `driver` alongside its path and hash in
the cohort manifest. The default is `request`. Mounted single-case members
use `live_build`, `live_plan`, `build_fixture` for a provider-free Build
fixture, or `browser_control` for Ingest name review or Play Choice. The
usual per-surface rules and evidence pins still apply. Provider-free workers
drop the Jev and writer credentials inherited from the parent.

For a retained Build conversation, the first `request` member can declare
`build_fixture_restore` with `conversation_export` and `page_export` digest pins.
The member must also pin `build_history` and use `build_sequence`. The restore
entry's `seed` records `page_revision`, `page_sha256`, `working_copy`
(`null` or a revision and digest pair), `active_conversation_id`, and
`pointer_revision`. The page must be in `protected_work_objects`. The harness
restores the fixture transactionally in the owned clone after migration. The
ordinary capture checks the saved page and active history before sending.

For a reviewed Work Plan recovery control, set
`browser_capture.recover_work_plan_disconnect` on a `live_build` member that
already pins `reviewed_work_plan`. The relay holds the first decision transport
locally until the mounted browser disconnects. The browser reopens the plan and
the harness verifies the same receipt and turn, one Send, and unchanged deferred
steps. The provider-free control ends the held attempt deliberately. Its
`work_plan_disconnect` result measures recovery and carries no ordinary answer
or fulfillment grade.

The first `live_build` or `build_fixture` member can pin a `composed_page_fixture` with the
World, title, document class, Markdown, typed presentation and existing staged asset identity.
Use a fresh Page ID, revision 2 and the exact Markdown digest in the member's
ordinary Build work pin. The harness checks the saved asset bytes and storage state and prepares
the Page through its owner in the disposable clone. The Page under test is
mutable, so pin unrelated pages in `protected_work_objects`.

Set `browser_capture.image_move_editor_sha256` to bind the actual mounted
image-move capture to the pinned saved editor digest. A `build_fixture` member
observes Send without forwarding it. A `live_build` member observes Apply, one
Save and committed reopen. Set `image_move_stale_destination` to occupy only the
reviewed empty destination after preview and verify that Apply disappears, the
review remains editable and the saved Page does not change. The report retains
ordinary delivery separately from the owner observation. Keep a missing review
as an observed product outcome.

Ordinary reports include `first_action` when a retained controller response
records a requested-work vote bound to its provider attempt. This is an observed
vote. Fulfillment still requires its own assessment. Missing votes stay unknown,
including turns for which only a provider response receipt survives.

Use `protected_work_objects` for stable fixtures that later members depend
on. Give intentional page changes their own isolated targets and verify them
with the existing browser owner's readback. Cases that need the same mutable
target belong in one supported member sequence. The cohort stops on invalid
capture or changed protected state and retains the outcomes already observed.

### Parallel retrieval captures

Use `python -m evals.buddy_benchmark.workflow capture-context-cohort --manifest
COHORT.json --output NEW_OUTPUT --workers 6` for independent writer-off
retrieval cases. The cohort manifest has schema
`dmb_context_capture_cohort_v1` and a `members` list of ordinary capture
manifest pins, each with `path` and `sha256`. Members must have unique case
IDs, independent prequalified App clones and the same exact Core locator and
inventory pin. The App DSN supplies the loopback server and fixture login
and each member supplies its database name and identity. Core requires a
dedicated login with SELECT and schema USAGE, no role memberships or durable
write privileges, and a session configured for read-only transactions. Grant
access to `pg_control_system()` for the cluster identity check.

The coordinator retains `native-before.json` and `native-after.json` for the
whole cohort. Worker output and timing evidence are under `members/`.
The end inventory must match the beginning one to qualify the run.
Standalone capture still verifies and retains its own snapshots.

Add `--browser-cohort` to use ordinary Plan browser Send and stop at the local
writer transport sink. Each member must pin exactly one case, its UI bundle,
and its successful retained Jev exchange tape. Set the same local browser
runtime and credential-free environment as standalone browser capture.
Add `--detailed-trace` for individual host spans and first-Jev transport
intervals. Browser marks and the writer-ready packet are retained under each
member. The coordinator still brackets the whole cohort with two inventory
scans.

### Interrupted workstream clone recovery

A retained clone whose creating process has exited must not be silently
replaced. The recovery option of `disposable_benchmark_database` takes the
pinned old owner receipt and original cooperative lock and reuses the exact
clone for the entire resumed context. A caller must maintain a fresh owner and
worker receipt under that lock and explicitly record acceptance or abandonment
before cleanup. Exceptions or missing acceptance retain the clone. Receipt and
lock pins, old process/worker closure, database identity and live connections
are checked; an explicitly pinned current loopback port may differ after a
container restart, but the template and clone database identities must still
match the original cluster. Ambiguous or still-running old workers are refused. This is not a
cross-host lock or a replacement for worker supervision. Inspect the retained
ledger and exact clone before any recovery attempt.

## Mounted Plan card review

The [PLAN-CARDS-1 fixture](buddy_benchmark/fixtures/plan_cards.json) pins a
saved Plan, an exact source selection, and an explicit replacement target.
The mounted runner can select it with `--case PLAN-CARDS-1` or
`--surface plan` using a cohort manifest with the Plan member and the
authenticated Build smoke member. The assessment binds the proposal to the
durable turn, checks the rendered review and exact selected target, parses the
proposed playable structure with Buddy's parser, and compares committed Plan
snapshots through the terminal turn. The snapshot comparison covers the
selected Plan's committed state. Observed additional source acquisition fails
the source restriction. For new captures pin the exact SDK request referenced
by the proposal's producing attempt and context trace. Check its byte count,
digest and three input messages. Extra saved blocks, dialogue, draft,
Rules or Graph evidence fail the restriction even without a trace read.
Report `selection_only_writer_messages` separately. It covers the messages,
not every instruction or schema string. Missing prompt evidence or clean
messages with only a partial acquisition trace leave the gate unproven.

For PLAN-CARDS-1 the existing Python inventory also records starts at
session, related-page, Graph, native corpus and Rules readers. It identifies
the actual code object even through an imported alias. A start inside the
mounted request context fails the source restriction, including an exception
or empty result. Keep background starts in the inventory but do not assign
them to the turn. Absence of starts cannot prove coverage of workers without
context propagation, other readers or non-Python calls.

The mounted clarification capture also records request-scoped attempts at
Build proposal reservation, conversation draft creation, committed page
creation, and page commit. An attempt at any of these write owners fails
the clarification side-effect check, including when the owner raises or
the selected page survives unchanged. Records contain the owner name and
outcome without page or draft text. These probes cover selected owners.
An empty record still leaves zero side effects unproven.

## Reproduce the registered local Right Action cohort

Run `python -m evals.buddy_benchmark.right_action_lab --recipe lab.json --output out/right-action --workers 2`
inside the [isolated local lab](../scripts/run_local_lab.sh). Optional
`--case`, `--tier`, and `--surface` select members. The runner seeds the
current registered Build and Plan fixtures in an owned clone and invokes
the ordinary cohort runner, including its authenticated Build smoke. Clarification and scene card runs
pin a [Python call inventory](plan-authoring-benchmark.md#mounted-clarification-cases)
for offline review. Treat elapsed times for these instrumented cases separately.

The recipe uses schema `dmb_right_action_lab_v1`. Supply these entries:

- `app_template` with the loopback host, port, empty fixture database name,
  OID and PostgreSQL system identifier.
- `native` with the same identity fields for the existing read-only Core
  fixture and its `inventory` path and SHA-256.
- `runtime` with the ordinary source tree and dependency pins.
- `browser_capture` with the built bundle directory and its
  `bundle_inventory` path and SHA-256.

Resolve relative paths from the recipe. Supply the App and read-only Core
DSNs, provider credentials, and browser executables through the existing
harness environment. The App template can be an empty database. The runner
applies migrations inside its disposable seed clone, which also keeps the
source template empty. The output contains the generated execution
manifest, per-member captures, the seed cleanup receipt, and the coverage
report. Use `execution/coverage-manifest.json` to replay scoring without
recreating databases or dispatching turns.

## Historical canvas review artifacts

Legacy canvas exporters write to the checkout's ignored out/canvases directory.
Set DMB_CANVAS_DIR for a different directory or use --canvas-tsx where the
exporter accepts explicit targets. Review benchmark reports and payload JSON
directly. The retained TSX shells use an older editor viewer format and are
available for historical replay.

## Review retained traces offline

Mounted conversation captures save one private `trace-export-<trace_id>.json` per
attempt beside the context trace before the lab closes. Open it directly in
Trace Explorer using **Open file or paste**. Keep these files outside the
repository. They include private conversations, source text and model calls.
For multiple attempts choose the specific export. Single-attempt folders
prefer the full export and retain the older evidence fallback for archived runs.

Run `python -m evals.trace_collection cases.json review.html` from Buddy.
Use a new private output path outside the repo. This reads local evidence
only. It embeds the shipped Trace Explorer, never a second renderer.

```json
{
  "builds": ["Candidate", "Baseline"],
  "cases": [
    {"title": "A01", "paths": ["candidate/run/group-10/A01", "baseline-copy.json"]}
  ]
}
```

Paths relative to the manifest identify a single-attempt Send folder with
its original sibling artifacts directory or a Buddy JSON trace export.
Only combine matching questions in a row. Retained prompt references must
match their SHA-256. Saved interpretations cannot recover missing raw responses.
Keep the manifest and HTML private. They can contain campaign text.

### B01 Elderwyld development extension

[Private schedule](creative_partner/elderwyld.py) adds a separate 28-request version under the [B01 rubric](creative_partner/v1/Grading.md). Keep the inputs and matching reviewer supplement in private storage. Check both digests before registration. Keep the supplement out of every Buddy request. Only the independent assessment receives the applicable checks after its initial observations. The original v1 schedule, rubric and results stay frozen.

Use `schedule(path, quick=True)` for ten Home Sends on populated disposable Elderwyld copies. Arc A tests a shortlist, an excluded device, a revived option and conversion into a playable scene. P1 contrasts consequential questions with delegated judgment. P5 contrasts an intimate detail with a location that supports choices. Restore each group independently. Continue the arc with Buddy’s actual replies. Record individual Keep/Edit/Replace/Unknown, first repair, intact pairs and trajectory, effects, visible and durable timing, calls, tokens and cost separately. Use the shared preflight before inference. The quick subset cannot establish a full baseline or qualify a release.

For a single-build Quick run, call [quick_review](creative_partner/elderwyld_review.py)
from the registered runner with a fresh private directory, pinned case and
guide paths and ten verified records keyed by ID. Verify each original Send,
its preceding dialogue, SQL, display, reload and effects before passing the
exact question, delivered answer and boolean `delivered` and `unchanged`.
The latter covers campaign effects, excluding conversation history itself.

Include `page_context` for every new review. Copy the verified terminal writer’s
ambient page object for that Send. Use null only for verified absence. A missing
writer request is incomplete evidence. Both blind reading stages receive the
surface, title and partial page text as background. Keep model instructions,
citations and the rest of the document out of this field. A page can explain a
reference in the answer without establishing what happened in play. Preserve
old review packets for exact replay. Keep any reassessment separate.
Keep interrupted cases in the run ledger. Missing evidence prevents a
complete assessment.

Only opt in with `allow_private_review=True` when the registered experiment authorizes the two Codex readers to receive private transcripts and applicable grading checks. Otherwise use local manual assessment or offline replay.

Any verified campaign change vetoes Keep credit separately from both content grades. Two blind readers see independent groups in opposite orders and the arc
chronologically. Each first records a verbatim excerpt and next move or repair.
A separate grading request applies the checks. Report both grades. Only two
Keep grades earn credit under this Quick comparison. Replay with the same
records and `replay=True` before stopping the wall clock. Retain all four
review intervals and the private response receipts separately from product
usage. This measures absolute usability. It does not assess preference.

For the other 18 positions in that same Elderwyld assessment, use
`elderwyld.remainder(path)` and `quick_review(..., remaining=True)`.
Send B1–B6 in order, then grade the six remaining contrasts with each
side in its own conversation. Apply continuity, ownership and restraint
on both arcs. Report packet timings and scores separately. Only present
coverage across all 28 after verifying the same product, settings, case
digest and starting corpus for both packets. Never resubmit Quick as
part of the remainder or combine these results with frozen v1.
