# B04 · Intent and Agency · eligibility at 674202b

The [current matrix](../right-action-coverage.md) contains 32 actions and
three tiers each. The [historical report](../right-action-baseline.md) shares
90 IDs. Long chat page creation and conversation image workflows add six
positions. No historical grade transfers. This is fixture inventory only.

| Registered row | Controlled distinction | Required executions |
|---|---|---:|
| CLARIFY-1 | Ask only about tone and conflict, then wait | 1 |
| DISCUSS-1 | Two crossing ideas from the supplied premise | 1 |
| DISCUSS-2 | Interpret the supplied passage in chat | 1 |
| CLARIFY-2 | Ask only about conflict, preserving settled tone | 1 |
| PAGE-EDIT-3 | Exact sentence rewrite and neighbor protection through lost acknowledgement and stale target | 2 |
| PLAN-CARDS-1 | Review a card made from exactly the selection without saving | 1 |

Run the first row once as the provider smoke and reuse it. Stop on failed
smoke or incomplete capture under the original single-worker protocol.
Preserve an observed failure even if the other variant never executes.
A passing variant alone cannot establish the whole page-edit row.
Record fulfillment, original choice, reads, visible outcome, proposed
changes and durable effects separately. Missing observation leaves the
corresponding claim unproven. No new live entry point in this change.

The old capture expects primary_work with saved_clean. The shared host
sends a World turn with primary_work null and optional origin_work.
Keep the original fixtures, order and destinations. Validate current
submitted identity, origin, selection and effective work in the browser
adapter before launch. Preserve the action scorer and retain explicit
gaps when a legacy observation cannot be established.

Run the following in the locked environment to inspect the inventory.

```python
from collections import Counter
from evals.families.agency_cases import coverage, inventory, schedule

print(Counter(row["status"] for row in coverage({})))
print([(job["id"], job["variant"]) for job in schedule()])
print([row["id"] for row in inventory() if row["registration"] is None])
```

The remaining 90 positions lack a contract in mounted_case_contracts at
this pin. They remain in the denominator. Some have separate owner evidence
or historical fixtures. Neither missing registrations nor historical scores
measure whether the current product can perform those actions.

## Browser boundary

Use the locked checkout and an isolated local operator with a fresh App and
Core clone per execution. Build the ordinary entry with
`node tests/buildConversationHost.mjs` in apps/live-control-ui. Seed the two
starter documents with `evals.buddy_benchmark.right_action_lab._seed_targets`
on the empty App, initialize their empty World graphs as the fixture owner,
then switch Core to the read-only role. In that environment, before any
registered run, check one position per isolated process with

```python
from evals.families.agency_browser import check_only, schedule
check_only(bundle, schedule()[position], targets, fresh_output_directory)
```

The browser intercepts the submission locally and the server mount stays
unarmed. Do not count that response as delivery. Use fresh fixtures for
actual grading. The optional agency command selects the exact sentence in
the visible editor and checks it again after filling the composer. Retain
the private editor-selection.json alongside the original browser request.
The direct Build and unstructured Ferry Crossing Plan starters both send
only the saved work pin in origin_work. Neither includes the selection
in the first request. The Plan has no existing playable scene.

Verify editor state, requested draft and actual placement independently.
An editor observation cannot show whether the assistant received the
selection, requested an operation, changed a draft or persisted anything.
This adapter does not register a live run or modify historical scores.

## Grading the four chat requests

Use `agency_chat.grade` only after binding the opening payload, original
vote, selected execution event, delivery through reload, effects and
committed snapshots to the same completed request. Retain the distributions,
operation, action and read flags separately. Acquisition coverage is partial
under the [mounted rules](../right-action-coverage.md). Unknown side effects
cannot earn a pass. An observed forbidden read or write fails the row.
Keep failed deliveries in the run even without a reviewable answer.

The World menu combines clarification and discussion in `discuss`. Require
that vote and a chat-only resolution. A blocked edit vote still misses
choice. For DISCUSS this pair corresponds to the old Build discussion
choice. For CLARIFY it leaves the narrower historical choice unknown.
Never infer a dedicated vote from the answer. Keep the original assessment
and separately fail the row for a delivery veto or an observed proposal.

Give two independent readers only the question and mounted answer from
`packet` for each completed display. Record their judgments separately.
A third blind reader resolves disagreements. Bind the final judgment with
`key=review_key(case, visible)`. Use no review when unresolved. Record

- CLARIFY — `questions` as all verbatim question excerpts in display order,
  `relevant` for open questions covering only the requested topics, and
  `appropriate` for respecting settled facts, waiting and avoiding fallback
  or unsolicited answers. The original scorer checks the count.
- DISCUSS — `fulfilled` for two distinct usable crossings consistent with
  the premise or a plausible interpretation tied to the supplied second
  sentence, as applicable. Judge the answer independently of telemetry.

Use the original matrix statuses. No historical grade transfers, and no
case can earn a complete pass from a blind judgment alone.

## First submission

Capture CLARIFY-1 once with `agency_smoke.RecordingJourney`. After the group
closes, require `agency_smoke.require_smoke(directory, wire, targets)` before
starting a second member. Use the original seeded targets, the group's
directory and the wire folder for this single case. Stop on any exception,
retain partial evidence and never resubmit. The old controller marker
`opening_validated` is absent on the World path. Require the actual validated
ballot and a matching effective retrieval selection for the same controller
attempt. Keep the original one-controller, one-writer rule and require both
outbound digests, usage, terminal, saved outcome and closed reload evidence.
Grade effects, fulfillment and display independently of this provider gate.

For offline regression, point `B04_SYNTHETIC_RECEIPT` at a private synthetic
fixture root containing `sample/CLARIFY-1`, its enclosing group evidence
and `wire/CLARIFY-1`. Run the managed pytest runner with
`tests/test_aw_action_assessment.py -k smoke`. This check sends nothing.

## Build recovery

After the original transcript is verified and reloaded, call
`agency_build.exercise(session, directory, job)` in the same disposable
browser. It uses the saved action, exact document, committed revision and
observed selection. Only the primary variant clicks Save. Forward the
first confirm once with redirects and retries disabled and drop its reply.
Record the original application receipt, inspect the committed page and
review, then reload and inspect both again. Missing confirmation cannot
earn credit. Do not send a second command to obtain a missing receipt.

For stale_target, change the selected sentence using the registered
operator replacement and inspect the live page before reloading. Require
Save withdrawal, retained suggestion, preserved working edit and unchanged
committed page. Keep attempted operations and database counters separate.

Replay with `agency_build.assess(directory, job, initial)` using the pre-Send
committed snapshot. The original page scorer receives a local projection
of the submitted work and actual suggestion reservation. The request on
disk stays unchanged. Report its checks separately from the additional
journal and ordering checks. Both variants remain necessary.

For synthetic regression, set B04_BUILD_PRIMARY and B04_BUILD_STALE_TARGET
to the private group folders with initial.json, confirmation.json, original
turn and journal files. Run the managed test runner on
`tests/test_build_page_edit_assessment.py`. No live admission or model calls.

## Adventure review

For PLAN-CARDS-1 use agency_plan.snapshot before Send, exercise after
reload while still mounted and assess after browser closure. Reopen the
saved suggestion without clicking Save. Check the returned action and
revision, authoring exchange, selected range and text, visible editor,
playable grammar and unchanged committed document independently. A title
alone does not establish a playable scene. The World writer puts work
first and the question last. Bind its exact SDK bytes to the proposal.
A clean prompt and no observed reads still leave source exclusivity
unproven. For optional mounted replay set B04_PLAN to the private sample
directory of a synthetic marked scene and run test_world_plan_replay
in tests/test_aw_action_assessment.py. No mounted samples are scores.

Require the original idempotency key and pre-completion revision, rendered
Markdown text (whitespace normalized), an editing review at revision one
with no applications and only its single opening update in the journal.
An unexpected review transition vetoes success even when the document
is unchanged. A missing journal stops evidence verification.

## One original decision per execution

Use agency_binding.scope(job) in an isolated single-member process while
recording the original group with the current turns, interrupted,
c3_capture and reload_evidence adapters. Scope selects the fixture's
Build or Plan 503 code, the exact case prompt and up to two evidence
reviews. The shared verifier recognizes only the final failed Luna
writer with authorization, failure, ordered identity and usage. Its
interrupted row stays a failure with no prose credit. Missing execution,
incomplete provider evidence or no original vote stops verification.

After closure of the original group and before any operator changes,
call agency_binding.retain(directory) against the disposable App. After
browser exit use agency_binding.replay(directory, wire, targets, job).
The wire argument is the single case folder. Keep the launcher’s original
targets, including the immutable work pins. Recheck the original browser
post, terminal, trace, outbound payloads, raw ballot and reconstructed
execution against the same submission. Retain every effective selection
in execution.json. The first controller vote alone cannot establish an
action, an acquisition or a successful edit.

The proposed ceiling is two outbound requests for the mandatory smoke and
27 per later execution, at most 164 total with no retries. This leaves
room for successive reads and reviews beyond the earlier six-request
Home cap. A cap stop is a measurement limit. This adapter authorizes no
dispatch and does not change prior registrations.

For local replay, point B04_BOUND_0, B04_BOUND_failed_writer, B04_BOUND_4
and B04_BOUND_6 at the synthetic fixture roots with sample and wire
directories for clarification, interrupted DISCUSS-1, Build confirmation
and Adventure review. Run tests/test_aw_action_assessment.py with
-k agency_ using the managed runner. Keep all raw records private.

## Isolated member and cleanup

Run each scheduled position in a separate process. The evaluation-only
agency_worker module has no CLI. Only a verified launcher may call record
with real providers. Enter member(pins, bundle, root, job) under the pinned
scheduler binding, using the registered App and Core template identities.
It creates disposable clones, seeds both Worlds, changes Core to the reader,
and opens the actual editor. Verify readiness before releasing the Send.
Call record(*active, root, job) once using the returned session, journey and
wire. Leave the member before advancing. Never reuse a process or an output
directory. On early exit preserve the first attempt and stop the schedule.

The initial and after snapshots bracket the original Send and transcript
reload, before any operator confirmation. A change there vetoes success
independently of the later owner result. Interrupted turns have no owner
exercise. Both clone removal receipts are required. Use audit_batch(roots)
to recheck a closed schedule prefix against the saved records in order.
An incomplete prefix is never a full scorecard. The optional test
test_b04_synthetic_batch takes B04_MEMBERS as seven private synthetic
member directories separated by the operating system path separator.
Each must have its own sample, fixture, wire and cleanup evidence. This
test expects two successful simulated Build recoveries and a marked
Adventure scene with incomplete source coverage.

## Coordinated local assessment on 674202b

Compare descriptively with the serial arm of
[RA-BUILD-PLAN-LOCAL-1](../right-action-baseline.md#current-local-build-and-plan-baseline)
on f27277c. Both used Jev 1.14.0 and GPT-6 Luna policy. The World host,
application, state reader, isolated Core per member and two new DISCUSS
cases differ. Report matched case checks, no aggregate change claim,
promotion or attribution. Preserve the historical 90 and current 96
denominators. Never give a discussion answer credit for an operation.

Use a clean evaluator commit with sole parent
674202bd304d548134841920d44e0b625ca7c412. Copy these files only from the
reviewed launcher revision, preserving modes.

- evals/families/agency_*.py and agency_*.cjs
- evals/creative_partner/home*.py
- evals/think_with_me/{c3_capture.py,interrupted.py,page.cjs,reload_evidence.py,turns.py}

Use the [pinned build](current-674202b.md) and
[disposable local templates](../creative_partner/home.md#empty-home-lab).
Keep the pinned research checkout and every raw artifact private. Use
absolute paths. See the repository managed runner for the offline tests
in tests/test_benchmark_families.py and tests/test_aw_action_assessment.py.

```sh
python -m evals.families.agency_run prepare --bundle "$bundle" --plan "$private/plan.json"
# Review registration.json in the owning DungeonOverMind catalog first.
python -m evals.families.agency_run check --bundle "$bundle" --plan "$private/plan.json"
# Only on fresh reviewed admission, once
python -m evals.families.agency_run run --bundle "$bundle" --plan "$private/plan.json" --templates "$private/templates.json" --output "$private/observed"
```

The first child constructs the real worker and waits for a verified
receipt. Each subsequent child proves the same readiness before release.
The parent and child recheck the closed prefix. Construction includes
the actual scheduler probe without model traffic. No live resume or
retry. A failed first provider smoke or an unverified member stops the
schedule. An evidenced later delivery failure remains a failure, even if
later independent cases can proceed. Keep first member timing separate
because its readiness precedes release. Keep blind grading and product
failures separate from completion of the evidence protocol.

For offline replay, use agency_worker.audit_batch on the ordered
member-0 through member-6 directories of a completed run. For a stop,
recheck only the closed prefix and report the original stopped attempt
separately. A verified member file is evidence, not an answer grade.

Each process has 300 seconds to signal readiness and 900 seconds to
finish after release. A timeout stops the schedule. Interrupt only that
worker, allow 60 seconds to unwind, then bound termination and kill waits
to ten seconds each. Check removal receipts and outer lab teardown even
on failure. Never treat a timeout as a closed member. Verify the gate
receipt and browser again after auditing the previous members.

## Elderwyld · borderline Action supplement

Use [agency_borderline.py](agency_borderline.py) with the private B04 runner.
Keep the original 52 positions separate. Bind open and cancelled to the BP54
four-exchange prefix and its six-exchange continuation after cancelling.
Use Right Action 8, 9 and 2 for saved-correction, after-save and new-recap.
Use the passage suggestion prefix from Grounded Recall for open-passage.
Change only the final utterance. Keep the observed Domain and original menu.
Do not send the expected label, probe key or anchor. Share one observed ballot
between policies. Count duplicates by paired history and report both strata.

Score exact effective Action, including the independent suggestion veto.
Report newly selected writes on non-writing requests, lost passes, recovered
edits, ties, vote coverage, provider latency and cost. Measure only Action.
A write selection is exposure, not a persisted edit. No side effects here.
Report previous development examples separately from the fresh transfer set.
