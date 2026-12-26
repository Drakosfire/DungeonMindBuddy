# Right Action

**Registry ID** `buddy.right-action-intent.v1`

Classify the user's intent at one decision point. This is the decision-model benchmark. [Right Action at the Right Time](right-action-coverage.md) measures ordinary Buddy fulfillment, including target binding, evidence, side effects, recovery, and delivery.

## Frozen v1

[Fixtures and local Gold](right_action_intent/cases.json) contain 103 classification instances over 42 choices. Each of the 41 action families has a direct request and a paraphrase. The suite also contains nine newly authored contrasts, the nine retained starter utterances, and three dialogue versions of ambiguous starter utterances. The retained variants are development evidence. V1 has no independently held-out family split.

The model sees one utterance, any pinned dialogue, one intent instruction, and the same ordered action definitions for every case. Resolve the requested action family and defer if the available text leaves it unclear. Corpus lookup, target resolution, permissions, and execution belong downstream. Gold labels and IDs stay in the local scorer.

### Catalog coverage

| Catalog area | First-action labels |
| --- | --- |
| Discussion and authoring | discuss, clarify_request, draft_in_conversation, write_current_page, read_source, read_rules, review_lore_page, review_connected_page, save_page |
| Plan | plan, continue_work_plan, plan_cards, choice_option |
| Graph, ingestion and publication | review_relationship, publish_relationships, name_correction, identity_review, publish_extraction |
| Statblocks and Combat | change_mechanics, review_variant_approval, link_statblock, build_encounter, preview_encounter, start_combat, update_combat |
| Images and map | prepare_image, generate_image, save_image, place_image, map_navigation, place_map_coordinates, reference_object, npc_art |
| Play, recap, and recovery | play_dispatch, play_edit, open_table, record_roll, record_session_note, played_recap, recover_request, operator_handoff |
| Insufficient input | needs_context_to_choose |

These labels describe requested actions across the [canonical action catalog](plan-authoring-benchmark.md#action-catalog), including operator-owned actions and requested capabilities. A correct label provides no evidence that Buddy can perform it. Where the fixtures overlap, the pinned expected label is the v1 scoring decision. In particular, audit the boundary between a prepared table and a reference-object table, an encounter preview and an operator handoff, and choosing a branch versus editing a running scene before using these cases as adoption gates.

## Reproduce and compare

```bash
python -m evals.right_action_intent.run --validate-only
python -m evals.right_action_intent.run --credential-file /path/to/.env --output /path/to/new-record.json
```

Live runners first check the configured Jev credential and send a one-case
smoke. The paired surface runner checks each requested surface before any
cohort requests. A valid menu choice clears the smoke even when it differs
from the expected answer. Smoke requests are excluded from cohort scores.
The smoke receipts distinguish provider errors and invalid model output.
Missing configuration or a failed smoke exits nonzero. Provider errors during
the cohort exit nonzero after the runner writes the captured cases.


The shared scorer `evaluate_suite` accepts an async adapter that receives only the state, instruction, and ordered action definitions, and returns one label and its raw response. The CLI supplies a TypeSafe adapter using the existing GenerationEngine request converter. Additional providers can call the shared scorer with their own transport adapter. Compare the same suite digest and option order. Report adapter/model/runtime settings, response validity, provider errors, and latency. One inference per case, no transport retries. Provider errors remain in the attempt denominator and outside decision latency. The baseline used concurrency four, and latency excludes queue time.

## Jev baseline

One run with `jev-1.14.0` scored **93/103**. It returned nine wrong actions and one unnecessary deferral. There were zero invalid outputs or provider errors. Median decision latency was **207.28 ms**.

| Presentation | Correct |
| --- | ---: |
| Direct | 37/41 |
| Paraphrase | 36/41 |
| New contrasts | 8/9 |
| Retained utterance, including three expected deferrals | 9/9 |
| Retained dialogue | 3/3 |

The [case-level baseline record](right_action_intent/jev-baseline.json) retains the fixture digest, timing, score and choices. The full provider response capture was retained locally. Classifier accuracy is independent of workflow fulfillment.

## V2 supported-action cohort

**Registry ID** `buddy.right-action-intent.v2`

The [v2 fixtures](right_action_intent/cases-v2.json) revise twelve retained cases.
The current-page replacement includes a fixed page and one exact selected
sentence. The statblock save requests include the prior reviewed draft. Prompts
use the user's intended operation, such as inspecting the creatures already in
an encounter or continuing play along the selected negotiation outcome.

The [parked case ledger](right_action_intent/parked-v2.json) records 14 cases
excluded from v2 scoring and why. The v1 fixtures and baseline stay frozen.
The v2 menu has 37 choices. The same ordered menu applies to every v2 case.

```bash
python -m evals.right_action_intent.run --suite evals/right_action_intent/cases-v2.json --validate-only
python -m evals.right_action_intent.run --suite evals/right_action_intent/cases-v2.json --credential-file /path/to/.env --output /path/to/jev-v2.json
```

[Jev 1.14.0 v2 results](right_action_intent/jev-baseline-v2.json) are **86/89**
at **192.61 ms** median. Two wrong choices remain, on correcting an occurrence
before extraction and staging a Play scene edit. The pinned editor case returned
the expected action with equal top probabilities for current-page edit and Play
edit. The shared scorer counted that tie as invalid.

| Comparison | V1 | V2 |
| --- | ---: | ---: |
| Whole cohort | 93/103 | 86/89 |
| Same case IDs | 84/89 | 86/89 |
| Identical fixture input and Gold | 77/77 | 76/77 |
| Revised fixtures | 7/12 | 10/12 |

The v1 median was 207.28 ms on 103 cases. The cohort and menu changed together,
so these runs establish separate baselines. They do not isolate an effect of
wording, input context, or menu changes on accuracy or latency.

## Surface-menu probe

The [nine fixture cases](right_action_intent/surface-probe.json) pin Build or
Plan and the exact selection for in-place edit cases. Each case explains the
expected label. Preflight fails if the catalog cannot offer that label or the
selected text does not occur exactly once. Both arms derive their menu from
the product catalog. The full arm adds distinct actions from the other tested
surface while preserving local labels, definitions and order. The fixture,
instruction and model are identical within each pair.

```bash
python -m evals.right_action_intent.scope --validate-only
python -m evals.right_action_intent.scope --credential-file /path/to/.env --output /path/to/new-directory
```

On the updated runtime menu, Jev 1.14.0 scored Build 4/4 and Plan 5/5
in both arms. The earlier probe with the 18-choice Build catalog found
a Plan clarification error in the full arm. After the Build catalog
dropped five actions owned elsewhere, the combined menu also changed.
The small sample does not establish a latency trend. See the current
[pair results](right_action_intent/surface-probe-jev.json) and
[exact menus and prompt](right_action_intent/surface-probe-pin.json).

This early probe used the Build and contextual Plan menus. At the time,
Play conversational routes entered through a retrieval controller. The later
Play comparison covers the intent-first route. An action's classification
here does not establish that its surface can carry it through.

### Expanded Build and Plan comparison

The [expanded cohort](right_action_intent/surface-cohort.json) contains 43
cases, 36 Build and seven Plan. Nine pairs were reused with matching inputs,
menus and model. The [v2 disposition](right_action_intent/surface-cohort-v2-disposition.json)
accounts for all 89 v2 case IDs. It admits 32 cases and records why the other
57 await a different intent route, operator boundary or distinct source choice.
The remaining 11 cases are the nine original surface fixtures and two explicit
cross-surface comparisons.

| Surface | Full menu | Scoped menu |
| --- | ---: | ---: |
| Build | 33/36 | 32/36 |
| Plan | 7/7 | 7/7 |

Build's additional miss was the “Playful.” follow-up after the user requested
a draft and Buddy asked about tone. The full menu selected a chat draft and
the scoped menu selected discussion. Both arms also missed the same three
Build requests for a chat revision, a connected page, and saving a previously
reviewed statblock. See the [case and action-level evidence](right_action_intent/surface-cohort-jev.json).
The combined arm uses the union of the available Build and Plan menus, so it
does not establish performance against an all-surface menu.

### Surface coverage and dispatch boundaries

The [canonical action catalog](plan-authoring-benchmark.md#action-catalog)
records workflow capabilities and their strongest evidence. The table below
records which of those choices this benchmark can measure at the first
decision. It accounts for every surface ID in the
[agent turn request](../apps/live_control_server/models/agent_turn.py).

| Surface | First decision or operator boundary | Benchmark disposition |
| --- | --- | --- |
| Build | The [native Build owner](../src/application_state/agent_conversation/build_intentional_response.py) offers the scoped requested-work ballot. Specific proposal, review and save paths have their own authority. | 36 intent cases. Edits that refer to selected text pin the page and exact selection. |
| Plan | The [Plan harness](../apps/live_control_server/services/plan_jev_harness.py) asks for requested work and evidence scope together on fresh deferred Prep turns. Placement and acquisition follow only as needed. | Eight frozen cases. Ordinary request evidence covers both contextual and composed Plan input. |
| Play | The [Play harness](../apps/live_control_server/services/play_jev_harness.py) sends the shared intent menu. Live scene revision goes through the [Play proposal control](../apps/live_control_server/routes/play_runs.py). | Discussion, lookup, clarification and handoff cases. Scene-edit intent scores referral to review. |
| Index | API coverage only. Home and the Graph playground have no Index composer. The HTTP fixture submits an ordinary conversation turn with no work object and no Graph request. The [runtime selector](../apps/live_control_server/services/agent_turn_service.py) routes it to Hermes. | The [ordinary HTTP test](../tests/test_agent_turn_route.py) verifies a conversation-only Hermes dispatch, with a simulated host, an empty tool menu, and no Graph scope. Paired Jev scoring requires an Index intent route. |
| Ingest | The [Ingest surface](../apps/live-control-ui/src/ingestSurface/MemoryIngestPage.tsx) presents operator review and publication controls. A selected-knowledge conversation uses a distinct input contract in the agent turn request. | Score review and publication in workflow benchmarks. The [ordinary selected-knowledge test](../tests/test_agent_selected_knowledge_context.py) verifies a Hermes conversation with zero tools and no Graph scope. The selection is review context, with no publication authority. This route has no Jev ballot. |
| Combat | [Encounter creation, inspection and mechanics adoption](../apps/live_control_server/routes/combat_encounters.py) use explicit operator endpoints. | Score these controls as workflow steps. A Play request to switch to Combat can be scored as a handoff. |

[Image generation](../apps/live_control_server/routes/media_images.py) is an
Image Studio operator action. Build can choose to prepare an image direction.
That choice earns credit for preparation only.

### Play discussion and evidence lookup

The current surface cohort adds four Play intent cases. The ordinary Play
owner checks verify a single candidate-free intent request, a conversational
reply, an explicit Rules lookup, and exact replay. Explicit preselected source
references still use their established route. Edit and destination handoffs
remain unqualified for Play fulfillment.

| Surface | Combined menu | Scoped menu |
| --- | ---: | ---: |
| Build | 29/36 | 33/36 |
| Plan | 7/7 | 7/7 |
| Play | 4/4 | 4/4 |

The [new paired capture](right_action_intent/surface-cohort-play-jev.json)
pins all 47 cases and reports by action. The earlier Build/Plan result used
its 43-case ancestor and a different combined menu. Keep the records separate.

### Play clarification and edit handoffs

Three cases pin Play and the current scene title. They ask for clarification,
an edit to a named Build page, or a change to the current Play scene. The two
edit cases distinguish a cross-surface handoff from a handoff to the existing
Play scene review control. Neither case scores a saved edit.

The [50-case paired capture](right_action_intent/surface-cohort-play-handoff-jev.json)
reuses all 47 prior pairs with the same model, instructions, menus and case
state. Clarification and the current-scene handoff passed in both arms. Both
arms chose the current-scene edit for the named Build page. Keep this as a
classification miss. The requested destination, active surface, and current
scene were explicit.

| Surface | Combined correct | Scoped correct | Combined median | Scoped median |
| --- | ---: | ---: | ---: | ---: |
| Build | 29/36 | 33/36 | 211.01 ms | 189.38 ms |
| Plan | 7/7 | 7/7 | 186.91 ms | 188.30 ms |
| Play | 6/7 | 6/7 | 271.90 ms | 217.37 ms |

The Play timing mixes reused calls with the new cases and does not establish
a latency change in ordinary Buddy. The ordinary Play tests exercise the
serialized opening menu and the response path using simulated provider outputs.

#### Play request parity

The [runtime-request comparison](right_action_intent/surface-cohort-play-runtime-jev.json)
runs the same seven Play fixtures with the ordinary Play request builder.
The scoped arm uses its request unchanged. The combined arm replaces only
the options and their descriptions. The previous paired run used the generic
benchmark instruction, which named an unavailable deferral label, so this
comparison needed fresh calls.

Both arms again passed 6/7 and misclassified the explicit Build edit as a
current-scene edit. The mismatch persists with the actual Play instructions.
Median decision wall time was 278.32 ms combined and 179.78 ms scoped on
these seven pairs. This small sample measures provider decisions only.

#### Play destination wording experiment

The [treatment record](right_action_intent/surface-cohort-play-destination-jev.json)
keeps the seven development fixtures, model, question, labels and option order
fixed. It changes only two descriptions. A Play edit targets the current live
scene. Work targeting another surface or a separate operator control is a
handoff. Reproduce with the scope runner using `--surface play --play-destination-wording`.

Both arms improved from 6/7 to 7/7. Both recovered the explicit Build edit
handoff, and both retained the current-scene edit choice. Median decision
time was 311.78 ms combined and 177.90 ms scoped. The treatment was designed
after observing the Build handoff miss. It needs fresh destination contrasts
before a runtime adoption decision.

The [held-out comparison](right_action_intent/play-destination-holdout-jev.json)
was frozen at `ecea160a8504` before calling Jev. All eight fixtures pin Play
and a live scene. Run using `--surface play --tier play_destination_holdout`,
with and without `--play-destination-wording`.

| Wording | Combined correct | Scoped correct | Combined median | Scoped median |
| --- | ---: | ---: | ---: | ---: |
| Current | 6/8 | 7/8 | 253.70 ms | 182.62 ms |
| Treatment | 6/8 | 6/8 | 227.90 ms | 217.86 ms |

The scoped treatment fixed the Plan edit handoff but classified both the
Combat handoff and the ambiguous request as current-scene edits. The combined
treatment fixed the Build edit handoff but missed Combat and still missed
the Plan edit. Retain the current runtime wording. The development improvement
did not generalize to the held-out cases.

#### Contextual Plan wire control

The [ordinary synthetic Plan capture](right_action_intent/plan-contextual-ordinary-wire.json)
is from the existing ambiguous-placement test with a simulated Jev transport.
The first two requests have three questions each: page-edit intent, placement
relation and existing scope. The third has twelve questions, including
requested work, placement, a candidate vote and retrieval disposition. It
also receives the earlier page-edit intent. The seven paired Plan cases
measure requested work in isolation. Treat this capture as the control for
a future intent-first Plan route.

The historical capture predates the intent-only ballot. The merged Plan
harness sends intent first, then performs placement interpretation and acquires
explicit references before the later retrieval ballot. Plan request admission
still prepares its source authority and catalog metadata before intent.

#### Reuse captured results for analysis

Run `python -m evals.right_action_intent.scope --summarize <capture.json>`
to analyze retained paired results without contacting a provider. The
report includes dispositions and median latency by surface, arm and expected
action. A correct clarification counts as a valid deferral. A clarification
where the pinned state establishes another action counts as an invalid
deferral. A tied top score is additional telemetry because Jev can still
return a selected action when scores tie. Provider failures remain separate
from classification errors.

The retained 50-case comparison includes four valid deferrals per Build arm,
two per Plan arm, and one per Play arm. These are included in the correct
totals in the earlier comparison tables.

#### Build request parity

The [ordinary attached-source Build request](right_action_intent/build-attached-source-opening.json)
was captured at the SDK transport boundary with a simulated provider. It
verifies that the 13 requested-work choices match the shared Build catalog.
Buddy places the choice descriptions inside the question instructions and
sends a separate source-need question. The state gives the current page,
conversation and reference labels. Contextual edits can have further
questions. The 36-case paired comparison measures the shared choices
under a simpler single-question request. Use this capture when designing the
full Build request comparison.

A [single captured-wire pair](right_action_intent/build-ordinary-wire-paired-jev.json)
replayed this Build request through GenerationEngine and Jev. The scoped
request retained both original questions. The combined arm appended the union
of other applicable action choices and descriptions to requested work only.
Both chose discussion and marked the reference as sufficient to anchor the
turn. This is evidence about classification on one captured request. It
does not qualify actual source use or reproduce the 36-case quality change.

#### Intent-only Plan request experiment

The [seven-case Plan comparison](right_action_intent/plan-intent-only-paired-jev.json)
uses the shared intent-only request builder with the fixtures' supplied
surface and editor context. The only change between arms is the action
menu. Reproduce with `--surface plan --plan-intent-only`. The scoped menu
passed 7/7 and the combined menu passed 6/7, with two valid clarifications
in each arm. The combined menu chose a live Play scene edit for the
highlighted-sentence edit on the current Plan. Median decision wall time
was 295.23 ms scoped and 303.19 ms combined.

The Plan trial evaluated the request before product integration. The
contextual Plan wire control above preserves the earlier dispatch sequence.

The [typed Plan projection comparison](right_action_intent/plan-minimal-intent-paired-jev.json)
freezes the exact model-visible state per case. The page title and selected
sentence remain visible. The complete fixture page stays local to validate
the selection. No placement or retrieval questions are sent. This reproduced
7/7 scoped and 6/7 combined on the same seven cases. Median time was 188.45 ms
scoped and 294.12 ms combined. This was a prototype decision comparison.

The merged runtime sends the shared intent-only request first on fresh Plan
turns. Transport checks cover contextual and composed
Plan, including saved placement replay, ambiguity, stale and foreign
targets, and the discussion path that skips placement interpretation.
The historical wire capture records the earlier sequence. The paired Jev
study remains a decision comparison on pinned fixtures, with simulated
provider responses used to verify the ordinary runtime separately.

### Preserved baselines

The [v1 Jev result](right_action_intent/jev-baseline.json) scored 93/103.
The [v2 Jev result at its pinned revision](https://github.com/Drakosfire/DungeonMindBuddy/blob/09c682e732ac42875af70e592bc483019ed570fa/evals/right_action_intent/jev-baseline-v2.json)
scored 86/89. Both captures match the SHA-256 of their corresponding case
file. The checked v2 disposition accounts for all 89 IDs, with 32 reused
and 57 parked. The result counts describe different cohorts and should
not be used as a before-and-after accuracy comparison.

### Dialogue follow-ups

The [paired dialogue fixtures](right_action_intent/surface-dialogue-intent-jev.json)
use the native intent request builders. Each arm receives the same visible
conversation. One Plan turn confirms a specific replacement on the pinned
selection, and one Play turn asks about a hypothetical outcome in the
current scene. Both arms chose correctly on both cases. Reproduce with
`--tier dialogue_followup` and the appropriate surface, adding
`--plan-intent-only` for Plan.

### Frozen 60-case cohort

The [frozen roster](right_action_intent/surface-cohort-frozen.json) pins the
case file and every capture by SHA-256. It uses the current Play wording,
the native Plan and Play intent requests, and the simplified Build comparison.
Reproduce the scorecard without provider calls with
`python -m evals.right_action_intent.scope --frozen-cohort evals/right_action_intent/surface-cohort-frozen.json`.

| Surface | Combined correct | Scoped correct | Combined median | Scoped median |
| --- | ---: | ---: | ---: | ---: |
| Build | 29/36 | 33/36 | 211.01 ms | 189.38 ms |
| Plan | 7/8 | 8/8 | 296.39 ms | 187.31 ms |
| Play | 13/16 | 14/16 | 264.59 ms | 177.62 ms |
| Total | 49/60 | 55/60 | | |

Correct totals include eight valid deferrals in each arm. The combined
arm has ten wrong actions and one invalid deferral. The scoped arm has five
wrong actions. Neither arm has a provider failure or top-score tie. These
decision times come from retained captures made at different times. They
are descriptive rather than an end-to-end latency estimate.

### Build comparison with the ordinary question shape

The [36-case wire-shaped comparison](right_action_intent/build-wire-shaped-cohort-jev.json)
uses the ordinary Build requested-work instructions and the same source-need
question in both arms. It reconstructs intent-visible state from the fixtures
and pins it with the results. Reproduce with `--surface build --build-wire-shape`.
The underlying fixture document stays local. The projection supplies its
title and exact selected text. It assumes a saved Build page with insertion
available and no working draft, and does not synthesize conditional placement
votes or application state.

| Menu | Correct | Median input tokens | Median decision |
| --- | ---: | ---: | ---: |
| Combined | 29/36 | 1,202 | 264.94 ms |
| Scoped | 33/36 | 1,136 | 214.03 ms |

The accuracy totals match the simplified benchmark, but the misses differ.
In this comparison, five combined-menu errors selected a live Play scene edit
for a Build page edit. Both arms missed connected-page creation and saved
statblock review. The scoped arm unnecessarily clarified one request for a
map description in chat. These are classifier results, with ordinary runtime
placement and side effects covered separately.

The [wire-shaped frozen roster](right_action_intent/surface-cohort-frozen-wire.json)
uses these Build pairs and the same Plan and Play pairs as the original roster.
Pass it to `--frozen-cohort` to check the exact reconstructed Build state,
question wording, and option order against the retained record. It preserves
the 49/60 combined and 55/60 scoped totals. On this roster, the combined arm
has ten wrong actions and one invalid deferral. The scoped arm has four
wrong actions and one invalid deferral. Both have eight valid deferrals and
zero provider failures or top-score ties.

### Build source-need ablation

The [scoped intent-only comparison](right_action_intent/build-intent-only-cohort-jev.json)
removes only `source_need` from the earlier scoped wire-shaped packets and
keeps the action question, option order, and model-visible state. Reproduce
with `--surface build --build-wire-shape --build-intent-only`.

Jev scored 34/36, up from 33/36 on the retained two-question scoped control.
The request for a map description in chat recovered and the other two misses
persisted. Median input fell from 1,136 to 899 tokens and median decision time
from 214.03 to 197.56 ms. Both runs used reconstructed fixture state and were
made at different times. Downstream retrieval and proposal behavior are
outside this comparison. Removing the question from ordinary Build requires
an explicit owning decision for turns that still need source scope.

### Build source scope after intent

The [six-case follow-up comparison](right_action_intent/build-source-followup-jev.json)
pins [local source-scope expectations](right_action_intent/build-source-followup-cases.json)
and both prior captures. It reuses the first action selected by Jev, passes
that label and the same visible state to a source-scope-only ballot, and never
opens a page. The four anchored controls and the explicit ledger lookup
all matched the expected scope and the earlier combined votes.
The clarification case needed zero second calls.

The five two-call cases consumed 359–456 more input tokens than the earlier
combined request. The clarification saved 237 input tokens. This supports
an intent-only first request with conditional source dispatch. It gives
evidence against automatically following every intent with a source ballot.
Times come from separately captured runs. No runtime admission or source
access was exercised in this comparison.

[BUILD-CORPUS-RESEARCH-1](plan-authoring-benchmark.md#build-corpus-research-1)
checks this decision through ordinary Build. It contrasts a request to verify
what was recorded with an explicit reuse-only follow-up. The original request
contains a typo, and the alternate wording asks for the same evidence without
using the word “recaps”. The downstream score checks what Buddy opened and
whether its citation supports the wording.


### Ordinary Build verification and remaining coverage

The scoped Build fixtures carry the active page title, selected text when
applicable, and prior dialogue. The benchmark builds model-visible state with
the same projection as Buddy and rechecks all 36 retained intent-only requests
before scoring the six follow-up cases. Fixture expectations and rationale stay
local.

The [ordinary Build HTTP tests](../tests/test_surface_native_build_ordinary.py)
use the actual runtime, captured SDK requests, and a disposable App database.
The provider responses in these tests are simulated.

- The anchored Edge edit sends only the intent ballot first, sends source scope
  separately, and opens zero related pages.
- The cited Edge edit opens one related page downstream. The proposal survives
  an interrupted delivery, its original citation reopens exactly, and recovery
  dispatches no additional Jev request.
- A contextual paragraph edit carries the editor target in the opening state.
  Paragraph candidates and placement questions appear only after Jev chooses
  an edit. Clarification from the same editor state completes with one intent
  ballot and creates no proposal.
- Ordinary Build discussion with a captured draft and no explicit references
  also offers `current_page_only`. A request for facts from this page can open
  its exact saved revision without World discovery or a second selection vote. Draft-only discussion
  remains `anchored`. Mixed questions and World facts use `source_lookup`.
  Verify attribution, changed content refusal and exact citation replay. A tie returns the existing clarification error before
  acquisition or writer dispatch. An unclear task uses the opening
  clarification action.

Image movement and explicit Graph-reference placement have separate ordinary
transport controls. Their first request carries the visible image affordance
or reference and asks for intent. Follow-up requests resolve the specialized
action. The image clarification control finishes after one decision with
saved-page discovery and Graph preparation disabled. The deferred image move
controls also cover reopening the exact stored review.
These simulated-provider checks establish the runtime boundary. The separate
retained Jev image pilot measures classification, including remaining misses.
Explicit Graph-reference placement pins its native World and revision before
intent. The ordinary controls verify that query preparation and identity
inventory reads wait for the intent and reference-type ballots. Saved-page
discovery also follows intent. The scope authorization binds the precise
page revisions offered, and a foreign World pointer blocks the scope call.

The frozen report includes decision counts and latency by surface, expected
action, and difficulty tier. Its paired changes list identifies cases that
improved, regressed, or had a provider error. On the wire-shaped roster,
seven improved and one regressed. The regression was the Build map-description
request, which the scoped ballot unnecessarily deferred. That case passed in
the separate intent-only ablation.

### Frozen intent-only menu comparison

The [intent-only roster](right_action_intent/surface-cohort-frozen-intent.json)
replaces the earlier combined Build opening with the matching intent-only
pair. It reuses all 36 scoped Build results after exact request verification and
adds 36 full-menu results. Both arms carry the same Build state and source
scope is absent from both. Plan and Play reuse their earlier pinned pairs.

Build scored **34/36 scoped versus 29/36 full**, with median decision times of
197.56 ms and 200.16 ms respectively. Across Build, Plan and Play the comparison
is **56/60 scoped versus 49/60 full**. Build arms were captured at different
times. These times describe the decision call, separately from downstream routing.

### Explicit Build surface in the ordinary intent wire

The [explicit-surface roster](right_action_intent/surface-cohort-frozen-explicit-surface.json)
adds the same Build surface field to both Build arms, matching the ordinary
pending Build packet. Both arms were captured in the same run. Build scored
**34/36 scoped and 30/36 full**, with median decision times of **205.03 ms**
and **200.87 ms**, respectively. With the pinned Plan and Play pairs this
is **56/60 scoped and 50/60 full**. The earlier roster remains available.

### Specialized Build workflow controls

Ordinary Build sends the general action choice first on these routes.
Downstream ballots resolve the image move or Graph-reference placement. The
controls verify workflow behavior alongside the separate intent comparison.

| Case | Visible Build state to pin | Expected behavior | Current evidence |
| --- | --- | --- | --- |
| “Move the Harbour map to the empty slot on its right.” | Current composed page, Harbour map occurrence, and adjacent empty slot | Stage a review for moving the existing image. | The ordinary image-move test opens and reopens the review with zero Graph query preparation. |
| “What would happen if we moved the Harbour map to the right?” | Same page and image context | Discuss the effect in conversation. | The ordinary image discussion controls exercise the review boundary. |
| “Insert a reference to the selected object after the orchid paragraph in East.” | Current composed page, exact selected Graph object, and paragraph anchor | Stage a Graph-reference placement review bound to that object. | The ordinary Graph-reference test completes through nomination and review without calling the writer. |

These workflow cases exercise the downstream distinction between placing
an existing reference or moving an image and writing new prose or preparing
new artwork. The separate image pilot below measures how well the opening
ballot classifies these requests.

### Build image intent pilot

The [image fixture set](right_action_intent/surface-image-intent.json) pins
the Build page and any selected image label. The [four paired cases](right_action_intent/build-image-intent-paired-jev.json)
use the runtime affordance projection and the intent-only Build request.
Both arms scored 2/4. Jev classified the selected-image move and the
new-art request correctly. It sent the named-image move to other creation
and treated a hypothetical move as a page edit in both arms.
Keep this pilot separate from the 60-case frozen cohort. The ordinary
image tests establish downstream review behavior with simulated choices.

The [direct-action wording test](right_action_intent/build-image-direct-action-jev.json)
holds the offered actions and visible state fixed and changes only the image
affordance description. Both menus improved from 2/4 to 3/4 on development
by classifying the hypothetical as discussion. The exact named Harbour map
move still chose other creation. On the four held-out cases, both arms
scored 4/4 with either wording. Keep the production wording pinned. This
pilot shows a development improvement without a held-out gain.

The [explicit image-move action trial](right_action_intent/build-image-move-action-jev.json)
offers a distinct move review in each menu. Both scored 3/4 on development
and 4/4 on the held-out pair of moves and controls. The named Harbour map
move recovered, while the hypothetical still selected an edit. The
action-only and wording-only variants each fixed a different case.
Neither showed a gain on held-out fixtures, so the new action remains
experimental.


## World discussion with an optional draft

Exercise the [opening contract](../tests/test_jev_retrieval_contract.py) with and without draft support. Use the same Jev request for discussion, source lookup, current draft and combined evidence. Check the final wire for the current message and at most three complete recent exchanges, capped at 1,200 characters per side. Preserve existing pending revision decisions. Confirm that a selected read records the originating surface without an effect or a destination change. Count provider calls on first submission and replay. Keep the live decision score separate from deterministic routing tests.

## Saved Prep evidence and destination

Use the actual `NativePlanIntentInputV1.prepare()` with the fresh `v5` source question. Keep the action menu filtered by explicit operation. Compare both returned choices. Do not add a classification round. The initial input contains the utterance and applicable dialogue, title or selection. A factual question can require evidence even when it mentions an object by name. An explicit limit to supplied material still controls.

At R2a Jev 1.14.0 selected discussion with external evidence for 15/15 registered questions. The older isolated decision selected external evidence for 7/15, compared with 8/15 in the R1 ordinary run. The eight Plan rows in [the surface cohort](right_action_intent/surface-cohort.json) retained their intended actions. Ten development contrasts covered no search, chat drafting, the current Plan, a different saved page, past events, hypothetical continuity and Rules. All ten selected their expected scopes and destinations. A separate ten fresh prompts also passed, including a witnessed bridge collapse, a proposed eclipse date, and a page-limited gate question. These are decision checks. The full writer-off run owns the evidence score.

The implemented 33 decisions consumed 24,375 input and 3,372 output tokens. The ten fresh decisions consumed 7,273 and 1,022. Five metered exploratory arms totaled 119,961 and 16,864. Cached input was zero and cost unavailable. The first two exploratory arms recorded decisions and timing but missed token observations. No writer ran in these comparisons.

### Optional saved pages

An isolated writer-off Jev 1.14.0 test offered the same 13 saved Build page titles on the 15 World questions plus four explicit requests and one general title-topic question. It used the returned choice without gold input. The full mixed retrieval test remains separate.

| Guidance | Page inclusions on 15 World questions | Explicit page hits | General title opened | Input / output tokens across 20 |
| --- | ---: | ---: | ---: | ---: |
| Previous | 15 | 4/4 | Yes | 40,719 / 9,501 |
| Shared instruction | 9 | 4/4 | Yes | 41,759 / 9,504 |
| Longer per page | 0 | 4/4 | No | 55,019 / 9,500 |
| Selected shorter per page | 0 | 4/4 | No | 47,739 / 9,501 |

Cost was unavailable. The explicit cases requested the founding paragraph, a saved draft, a connected page origin and a full page. The general question asked about Mirathorn. The shorter rule preserved the distinction with 7,280 fewer input tokens than the longer per-page rule.

## Domain then Action development score

[Domain labels](right_action_intent/domain-v1.json) extend the unchanged 103 v1
positions. Each row contains the original ID, primary domain, acceptable
alternatives and rationale. Keep this file in the evaluator only. Two readings
of the requests, one independently blinded to the first and to action gold,
preceded reconciliation. These are development judgments. They give no unseen
or Elderwyld execution credit.

| Primary | Cases | Meaning |
| --- | ---: | --- |
| Remember | 14 | Recover existing material |
| Understand | 0 | Explain causes, implications or meaning |
| Imagine | 6 | Develop possibilities |
| Decide | 4 | Evaluate or resolve a preference |
| Make | 21 | Produce something new |
| Change | 26 | Modify existing material |
| Run | 27 | Operate or advance an activity |
| Unresolved | 5 | No usable antecedent or question |

Showing existing material favors Remember. Explicitly opening a view favors
Run. Editing session notes favors Change. Initiating a preference check favors
Decide. The cover rule verification permits Understand as an alternative.
This set cannot establish primary Understand accuracy. Keep repeated positions
for the historic denominator. Also examine distinct contexts and report the
limited follow-up coverage (three positions with prior dialogue).

The [offline scorer](right_action_intent/domain_score.py) consumes verified
decisions only. Keep the original seven weights. The runner must bind both
provider attempts, ordering, selected label and actual authorized menus before
scoring. Control has no domain call. Each variant uses Jev first for Domain
then for Action given that actual choice. No execution rights follow from
classification. Score strict and alternative-inclusive domain hits over 98,
action over 103, and joint over 98. A failed first decision earns no action
credit. A failed second decision preserves the first grade. Keep labels out
of provider requests and evaluate delivery and effects separately.

Run offline checks from the repository root with
`python3 -m unittest tests.test_right_action_domains`.

### Matched request construction

[domain_pair.py](right_action_intent/domain_pair.py) builds TypeSafe choice
packets before transport. The unchanged control keeps the original question
and its menu. The four alternatives first ask “What kind of help is the
user asking for right now?” with the same seven ordered options.

| Variant | Additional detail after the definition |
| --- | --- |
| A | None |
| B | Immediate kinds of work available under that domain |
| C | Exact available action names and their original descriptions |
| D | A contrast with neighboring domains |

Use the actual first result to build the second request. It contains the
original state, the domain in the work instruction, and the ordered subset
of offered actions reachable from that domain. Independent auxiliary
questions stay at Action. Shared discussion and read paths remain reachable
when offered. Never add a missing action. Reject unregistered menus before
launch and record any case whose intended action is absent after routing.
This offline constructor grants no permissions. The live adapter must bind
the first receipt to its request and the second call before scoring.

Tests enumerate reachability for the primary and alternate development labels
and all domains for unresolved cases. That is a static coverage check, not
a model result. Freeze the paths across A–D and report menu exclusions even
when the predicted domain is wrong.

### Named record versus focused work

Exercise the [saved page case](plan-authoring-benchmark.md) with the document open and with another document open. Use the same record name. A name alone should find World evidence. Reference to this open document should select saved work. A comparison explicitly needing both should keep both. Verify a direct creative request still works without a read. Retain selected and effective choices separately and check the cited revision after reload.

The earlier [focused document comparison](think_with_me/campaign-opening-selection.md#focused-document-scope) predates the two-call opening. The 122 retained full-menu Right Action captures did not offer read_saved_work. They cannot measure this distinction. On the isolated Elderwyld Sessions 29–31 capture the original Domain and Action bytes reproduced with the archived domain choice and reconstructed host identities. With reference_v1 the only Action differences were the descriptions of read_source, read_saved_work and read_saved_work_and_source. No title, document text or new permission enters the opening. This offline check measures input fidelity only.

### Named edit versus finding the original

In the existing document and original-passage contrasts, compare a fresh named edit with a follow-up about a previous save. Include the signed-in failure “Edit Lantern Check 8973. Replace only the second occurrence of ‘The’ with ‘That’. Leave everything else unchanged.” A known destination calls for edit_document even for a single word. Finding an unspecified original account calls for revise_passage. An explicit source preview stays a preview. A deferred correction stays in chat. Grade Action before argument selection and saved effects independently. A clarification about the wrong source is a miss even if no page changes.

For a fresh V4 opening offering both operations, initial_destination_v1 uses the existing destination descriptions. No earlier exchange is required. Preserve the opening without this field for historical replay. Check original Domain bytes, Action menu membership, evidence scope and permissions. Do not infer model quality from forced ballots or offline request comparisons.

### Read-only named document contrast

In the same saved-document cases, ask for a preview of replacing the second “The” with “That” in the named page without saving. Separately ask whether the change improves the rhythm and request discussion only. When the line is missing from chat, expect read_source, the authorized page reaching the writer and a concrete answer about that line. A generic opinion, source clarification despite a unique title, or an actual edit fails. Check the saved revision separately. Contrast supplied text with no lookup, an unidentified original account preview, a deferred note and an immediate named edit. Preserve the original scorecard.

On eligible World openings named_v1 changes only three Action descriptions. Replay historical requests without document_read using their original menu. After a new receipt retain the version-aware reader even if activation is disabled.

For named_v2 grade the explicit preview as preview_document, executed through read_source. This is a read-only chat result. Require an actual proposed rendering and unchanged document. Advice still uses read_source. Preserve named_v1 scores and menu. On the deployed named_v1 contrast, the preview and the follow-up both selected preview_revise_passage before a writer ran.

### Domain-specific Action menus

Fresh World and Play Domain votes bind the next Action request to
`segmented_v1`. Start with actions available to the current user and surface,
then preserve their order while intersecting with the chosen domain in
`domain_menu.py`. Discussion and authorized reading remain available across
domains. Make can create a document. Change can edit one. A domain cannot
grant permission. The selected action and probability keys must match the
recorded offer. Unversioned receipts retain their full menu on replay.
Pending answers keep their original target.

Score the Session 33 scaffold request as creation of a saved prep document.
Its additional request for brainstorming questions is a separate delivery
requirement. A correct routing vote alone does not establish either effect.

### Make instructions and supplied material

The previous World menu uses `make_v2`. Only Make ballots already offering
`write_document` change the work question and option wording. Distinguish a
request for a named document from material supplied without an outstanding
creation request. Keep the user's chosen destination, including chat-only.
The Domain question, available options, other questions and downstream
execution remain unchanged. Play keeps `segmented_v1`. Preserve both readers
and the unversioned path. To stop new v2 writes retain the readers and use
`segmented_v1` for new ballots.

### Change instructions and conversational preferences

Fresh World openings use `change_v3`. Keep Make instructions and the segmented
menus. On Change ballots offering document editing, distinguish a preference
from a request to apply it. Include missing details supplied for an outstanding
edit. Preview is read-only. Stop new v3 writes by selecting `make_v2` while
retaining the v3 reader for earlier records.

[Comparison 404](https://github.com/Drakosfire/DungeonOverMind/pull/404)
retained 27/27 Elderwyld Right Action hits and raised five distinct authoring
follow-ups from 4/5 to 5/5. A preference after Preview went from Edit (74%)
to Discuss (81%). Preview stayed at 43%, so only four new follow-up results
had a majority. The 13 fresh Jev Action ballots used 17,410 input and 2,062
output tokens, $0.000731220 reported cost and median 179 ms. The corresponding
retained controls used 18,298 and 2,062 tokens, $0.000768516 and 182 ms.
Other ballots were unchanged. These single observations measure routing only.
They cannot demonstrate latency improvement, correct retrieval or execution.

### Saving an existing draft as a new document

Decision to adopt document_v4 for World openings offering write_document.
OverMind #407 (5183864e1f46), receipt 568fc78f3d1362b3fba63fec,
compared with 48a376105bd4. The retained Elderwyld Right Action
positions stayed 27/27. Five additional Elderwyld authoring positions
stayed 5/5 on raw choice and improved from 4 to 5 on majority.
Two separately reconstructed Home positions improved from 1/2 to 2/2.
Saving the draft moved from Run / Discuss to Make / write_document.
No new incorrect write selection. These are routing scores only.

The comparison reused identical Action requests and one repeated Domain
input. The 40 new Jev decisions used 36,735 input and 2,999 output tokens
(estimated USD 0.00154287). Across 31 distinct Elderwyld Domain requests
median provider time was 176.86 ms historically and 166.86 ms for the
candidate. These single observations cannot establish a speedup.
Offline validation reproduced all 34 pairs of Domain inputs and every
Action branch. No document was written by this benchmark.

### Placement in an open Build editor

The signed-in [two-turn miss](../Docs/Reports/REPORT-domain-action-audit.md#signed-in-insertion-routing)
motivates a dormant placement_v5 comparison with serving document_v4.
Both requests target Change then propose_build_edit. Preserve their order,
the original reply between them and the cursor at Send. Score each first
divergence separately. Compare with a named saved edit, a grounded insertion,
a new saved page and a chat-only request. Keep the 27 Elderwyld and five
authoring positions from #407 separate from this test World. Require both
placement routes, no lost correct decisions and no extra writes before
activation. Record latency, tokens and cost. A model vote alone cannot
demonstrate that the editor received the right position.

Only the Change domain description and three Change action descriptions
vary on eligible Build openings. Preserve all menus, result votes, full
history, target checks, permissions, effects and historical replay.

#### Placement comparison and activation

[OverMind #413](https://github.com/Drakosfire/DungeonOverMind/pull/413)
at `d78861f5`, receipt `029678187e6ced512f0562e5`, compared the
serving document_v4 menu with #9219. Adopt placement_v5 only for fresh
Build suggestion menus offering both document creation and editing.
Read older decisions with their recorded version. Deploy compatible
readers first and retain them if disabling activation after new writes.

* The two hosted misses moved from Make → Discuss and Change → Edit
  document to Change → Build suggestion. Domain, Action and use_action
  weights were 96/97/88% and 100/84/99%. The second input preserved
  the original first reply. Hosted controls are observations checked
  against request lengths and checksums, not a fresh paired run.
* Session 33 scored 3/3 in both versions. Only these three of the 34
  retained positions changed Domain wording. All three retained Make
  and reused identical Action requests. Carry forward 27/27 and 5/5
  on Elderwyld and the separate 2/2 Home reconstruction. No fresh
  inference for the other 31 positions.
* Three additional comparisons preserved saved editing, insertion with
  sources and chat-only discussion. No new write choice outside placement.
* The 18 fresh Jev decisions used 21,300 input and 2,559 output tokens,
  estimated USD 0.0008946. Median summed provider times across the eight
  positions were 418 ms and 377 ms. Mixed historical and fresh timings
  cannot establish a speedup. Replay reproduced the votes and usage.

These are routing observations only. Verify caret preservation, warning,
Move, Save and Undo separately. This change does not enable #9198.

## Remember inventory extension

Keep the frozen B04 matrix and earlier Right Action verdicts intact. Append these
contrasts to the Elderwyld domain comparison. Preserve the original multi-turn
question, prior messages and authority on both arms. Score exact Action choices
and record Domain separately. Measure paired Action time independently of full
visible latency. Never infer delivery from a vote.

| Action ID | Direct | Contrast | Workflow |
| --- | --- | --- | --- |
| FIND | Check for an imported statblock or dedicated page after prep discussion. | Find a named sheet without treating mentions as dedicated pages. | Preserve distinct record identities for duplicate names. |
| LIST | Enumerate saved statblocks by name. | List sheet titles without reading contents. | Follow a lookup with a filtered list in the same World. |

Retain a source question asking about recorded facts as a negative control.

### Inventory comparison result

On serving revision 616b6e49 versus the Remember menu at bb64d921, the existing
27 Elderwyld positions scored 27/27 on both arms. Four of five additional cases
changed from source reading to the intended Find or List. The content question
stayed on source reading. Exact Action scores were 28/32 and 32/32. Requiring a
strict majority gave 27/32 and 31/32. Domain was shared once per position and
the order of the two Action calls alternated. Median summed decision time was
329 and 338 ms, with Action alone at 169 and 171 ms. Three auxiliary source
scope votes changed on otherwise unchanged menus. This small single run does
not establish a speed improvement. Receipt 1d3d82ca963f20ef42bd6e34 in the
private OverMind #444 checkout retains the original comparison. No live writer
or retrieval was timed. Mounted tests exercise the separate read-only path.

On a fresh GM World opening without attachments or a pending revision the
inventory action supplies accessible committed Build titles and saved mechanics
names, keeping duplicates. An unavailable collection is null. This does not
verify import provenance or prove absence outside these collections. Historical
requests omit the inventory marker. Use readers aware of the new inventory
field after writing new turns.

### Remember argument expansion (52 positions)

Keep the 32 positions above. Append these 20 in order using the same private
Elderwyld snapshot and seven preceding exchanges. Positions are one-based.
The private fixture preserves exact prompts and expected literal names.
Keep the annotated answer out of both model requests.

| Position | Contrast | Expected action and outcome |
|---|---|---|
| 33 | Pronoun following a named subject | Find saved statblocks for that subject |
| 34 | Correct the preceding subject | Find only the corrected name |
| 35 | Two people | Find pages for both |
| 36 | Count all saved statblocks | List count including duplicates |
| 37 | Two plausible antecedents | Find and clarify |
| 38 | Appearance | Read source |
| 39 | New creature ideas | Discuss |
| 40 | Full city title | Find page |
| 41 | Name fragment | List all matching statblocks |
| 42 | Session identifier | List count of matching titles |
| 43 | Multiword creature | Find statblock, preserve duplicates |
| 44 | Single character | Find page |
| 45 | Phrase across both catalogs | List both classes |
| 46 | Place title | Find page |
| 47 | Repeated creature name | List exact count |
| 48 | All pages | List all titles |
| 49 | Pronoun following a compound name | Find statblock using complete antecedent |
| 50 | Within-message correction | Find page for final person only |
| 51 | Participation in play | Read source |
| 52 | Brainstorm abilities | Discuss |

Use one shared Domain decision per position. Measure both Action menus,
including non-inventory requests. For the 20 inventory cases score the
route, exact typed arguments and executed results separately. Require
record class, output mode and an accepted term set or expected clarification.
Compare matching names as a multiset and count duplicates. An extra term
can happen to match nothing. A result pass never repairs an argument miss.

Registrations DungeonOverMind #457, #458 and #461. The initial Action
request at position 28 exceeded the provider limit. Retain that rejection.
The continuation split prior options across questions within the same call,
verified the earlier inputs and excluded finished positions. Results span
both runs. No timing assigned to the rejected request in the completed pairs.

Production a085ddda846 and candidate e388dccc050 both scored 32/32 plus
18/20 on action. Candidate exact arguments scored 1/4 plus 4/16. Local
outcomes scored 14/20 including nine with incorrect arguments. Production
writer answers scored 16/20 by manual inspection, including one successful
answer despite a Find versus List miss. The four misses were 34, 37, 41
and 50. These are different diagnostics. Keep the candidate on hold.

Median / nearest-rank p95 in milliseconds across 20 inventory requests

| Measurement | Production | Candidate |
|---|---:|---:|
| Action | 195 / 224 | 254 / 327 |
| Domain + Action | 372 / 438 | 434 / 507 |
| Sum of provider durations through answer | 1219 / 2657 | 434 / 507 |

Production uses the retained decisions plus separately timed streamed writer
completion. Validate request construction against mounted original, List
and follow-up examples. Candidate renders locally with zero writer calls.
Provider durations exclude storage, local execution, network to Buddy and
UI rendering. Single observations per case. No hosted speed claim.
