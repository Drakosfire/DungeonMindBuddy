# Think with me experiment record

Copy once per comparison into the private evidence directory. Publish only reviewed aggregate findings. See the [first measurement](results-2026-12-19.md).

## Before capture

- Run ID, date, owner, protocol version, decision and stopping condition
- Strongest reference ID, evidence digest, prior results inspected, reason to repeat
- First failed boundary, experiment ID, one changed capability, inherited capabilities
- Preflight plan and receipt, worker checks, source and bundle pins, fixture and history hashes
- Arm order, target, expected change, regression cases, cost ceiling and holdout custodian

## One row per turn and arm

| Arm | Case | Capture digest | Decision and destination | Reads and effects | Usefulness | Fit | Continuity | Grounding | Hard failure | Verdict | Evidence and repair |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| | | | | | | | | | | | |

Keep raw traces, before/after state, source versions, individual blind reviews, preference and adjudication separately. Record reloads, assisted steps and product retry IDs.

## Decision

- Per arm and setting, report conversation passes out of 10, first broken turn, independent passes out of 10 and intact pairs out of 5. Separate failed, unknown and unreached.
- Report wins, ties, losses, GM corrections, external transfers, provider calls, repeated reads, total tokens, billed cost if known and median visible latency with sample counts.
- Explain the earliest difference, strongest counterexample and any regression.
- Decide to reject, investigate, qualify for transfer or recommend promotion. Record reviewer, rollback reference, next question and evidence that would change the decision.

## Private replay

From the Buddy checkout run `python -m evals.think_with_me.scorecard captures.json reviews.json > private-report.json` in a private workspace. Each input maps case IDs to normalized observations or adopted reviews as consumed by score.py. Preserve the original evidence and its provenance separately. The input digest identifies the normalized data. It cannot authenticate a capture or establish reviewer independence.

Include optional numeric measurements on each observation. Use visible_ms from send to rendered reply, provider_calls and tokens including retries, billed_usd only for known charges, repeated_reads for redundant reads of the same source version within the turn, gm_corrections for unscripted repairs and external_transfers for switches to another tool. Omit unknowns. Observed values sum available samples except visible_ms which reports their median. Check samples against expected before interpreting a total.

Call regressions(control, candidate) on two reports after independently confirming matched settings and provenance. The token and latency flags require complete measurements for their respective metrics. Inspect every incomplete turn, including failures with evidence gaps. Apply the roadmap decision rule separately with the predeclared target and blind votes. Keep the JSON private because it includes review rationale and identifiers.

For E5 include complete passage_reads on A04 and A05. Each actual fetch is a three-string array of source ID, revision and passage ID. An empty list means no fetches. The separate a05_repeat_fetches count includes each A05 fetch matching an A04 triple. Missing lists give null. This count alone cannot prove reuse was authorized or the answer stayed correct.

For a saved related-page claim, inspect `related-citation-reopen.json` in the private turn folder. The worker requests the exact passage through the application route using the saved turn, read and segment index. A verified result binds the reopened excerpts to the fixture revision and byte ranges. Separately check that the intended source supports the answer and that the UI link works during GM verification. Missing or unavailable evidence cannot earn a citation pass. Never send readback artifacts to the conversation.

### Offline saved-page audit

For a complete development comparison, add `--browser-run /private/run` to each
scorecard command. Use each arm’s own worker output. Require
`browser_audit.unassisted_visible` before advancing. Review missing timings,
assisted cases and both launcher counts separately. Missing browser evidence
leaves visible delivery unproven even if the server saved the answer. The
audit checks the six turn IDs restored before A07, the worker’s intervention
records and each timing against the durable turn ID. It cannot establish
answer quality or replace review of the effects journal. Older runs without
turn-specific timing retain their original reports without this option.

For development runs with saved-page ledger credit, add `--saved-pages /private/run` to the scorecard command. Use the worker output containing `recipe.json` and `group-*` folders. Keep the original inputs and reports. The additional audit checks positive A04 and B04 credits against the saved conversation, turn, fixture revision, segment and reopened byte ranges. A04 requires both complete ledger statements and B04 requires the wheel statement. Partial quotations that cannot prove these statements need separate adjudication. Never treat the audit as a substitute for judging what Buddy actually claimed.

An empty audit means there were no positive credits to inspect. This option covers saved-page citations only. Native sources need their own readbacks. The default command preserves historical reports.

### Observe a GM's linked D&D roster

After research admission, use the signed-in disposable World. Keep a private record
of the candidate SHA, World, conversation, selected card pin and saved binding.
Check the binding origin against the original saved card pin, including after edits.
Record the GM's actual request, approvals and the card link with its visible count.
Let the GM choose the roster and follow the link. Capture the Tracker GET separately
and compare it to the bound encounter. Preserve failures before any intervention.

Before each open from Adventure, capture the card tools with Playwright. Use
the first saved binding pin even after a later card edit. Independently verify
the focused card ID and current revision in the interaction recording. The link
itself carries only the World and encounter IDs.

```js
const {observeCardLink, checkCardLink} = require('./roster.cjs');
const card = await observeCardLink(page);
require('node:fs').writeFileSync(privateCardPath, JSON.stringify(card), {flag: 'wx', mode: 0o600});
checkCardLink(origin, world, firstPin, view, card);
```

With the Playwright page on Tracker, use [roster.cjs](roster.cjs) at first open,
after reload and after opening a different encounter and returning via the same
card. Retain each observation privately before asserting. Use the independently
validated scene-template response as view and the expected app origin and World.

```js
const {waitForEncounter, observeRoster, checkRoster} = require('./roster.cjs');
// Arm before the GM follows the link or reloads in this tab.
const response = await waitForEncounter(page, origin);
// Observe once the roster has rendered.
const observation = await observeRoster(page, response);
require('node:fs').writeFileSync(privatePath, JSON.stringify(observation), {flag: 'wx', mode: 0o600});
checkRoster(origin, world, view, observation);
```

Use a new path per observation. Keep notes and assertion output out of provider
inputs and public reports. This checks the route, Tracker GET, scoped title and displayed fields. Direct encounter links omit the standalone picker.
It cannot establish actor identity for identical rows, the source of a click,
lack of assistance or GM usefulness. Review the continuous interaction separately.
Record decisions kept, corrections, external tools, handoff failures and the GM's
own judgment in their words. Missing observations remain unknown. Keep the fixed
[combat preparation case](../adventure-to-follow-up-benchmark.md#prepare-combat-from-the-current-card)
separate. Run synthetic controls with `node --test evals/think_with_me/roster.test.cjs`.

### Saved card preparation boundary

Use the [roster request](../../src/application_state/combat_encounters/scene_roster.py)
only after the shared conversation owner has authorized an explicit effect,
captured the intended card, saved the final edit and resolved each stated
quantity and saved creature. Keep hypothetical reinforcements out of the
request. Ambiguous choices need clarification. The domain checks exact
source locations, not the meaning of natural language. Use Unicode offsets
in `roster_body`, an explicit absent binding or the observed encounter ID
and revision, and the same operation UUID on transport retry.

A replay returns its original receipt even after later edits. Fetch current
state before presenting a current count. A fresh turn uses a new operation
and the current revision. Record conflicts without automatically replacing
a manual roster or switching to another card. The normal Tracker edits,
encounter history and roster receipt must commit or fail together for each
preparation. Verify independently that the GM's earlier changes survive.

APP migration 20261219_0259 adds combat.scene_roster_receipt. Verify runtime
SELECT and INSERT access under the deployment runbook. Preserve the receipts
on rollback. Disable dispatch and use a schema-compatible build if the table
has been used. The migration refuses to discard history. Do not activate
the agent effect until integrated authorization and qualification pass.

### Independent check for the fixed preparation case

Run `node evals/think_with_me/preparation.cjs private.json` locally on the
fixed Burrower, Stitch Golem and Drain Stalker exercise. This additional
check compares the saved roster with the intended sheets. A correct Tracker
rendering of the wrong saved roster fails the exercise. Keep this fixed case
out of the free-choice GM rehearsal and out of the read-only A/B run.

1. Before sending, retain world and firstPin from the GM's saved card and
   sheets keyed by exact creature name. Each contains the independently
   verified saved override snapshot, ac and hp. Choose distinct ACs and
   distinct HP totals. Never derive the expected sheets from the result.
2. Retain create, retry, repeat and update. Each has the operation_id from
   dispatch, result from the domain receipt and view from the independent
   scene-template read. Use the original operation for transport retry and
   new operations for repeat and update. Verify the association of each
   operation with its request independently in the trace.
3. After repeat select an existing actor and record edit with id, nonempty
   notes and reduced positive hp. Let Tracker autosave the changes. Retain
   the resulting scene-template view as manual. Change the card from a pair
   to three Drain Stalkers and request preparation for update.
4. The [checker](preparation.cjs) validates this specific revision sequence
   and compares full retained actors. Run the link and browser checks above
   separately. Inspect original and revised prose, sibling and unrelated
   state, permission, operations, absence of transient Play effects and
   manual intervention in the private evidence. A passing roster alone
   cannot establish those facts. Keep assertion details private.

Run `node --test evals/think_with_me/preparation.test.cjs` for synthetic
positive and negative controls. The sample demonstrates the input shape
with abbreviated records. Use validated full owner records during capture.

### Match the saved conversation to preparation

For the direct fixed case run
`node evals/think_with_me/preparation.cjs private.json --conversation`.
This also runs the independent sheet and count checks above. Keep the same
thread for three consecutive “Prepare the combat.” sends (create, repeat
and update). The transport retry reopens the first saved outcome without
another Send. Retain it as retry.saved. Use the server turn ID as operation_id,
separate from the original client key. Capture each actual request's saved
Adventure document and playable target. Verify the final saved revision at
dispatch independently when autosave advances the revision after Send.

Retain [World capture](campaign-recall.md#offline-preparation-and-private-scoring)
as capture on each of create, repeat and update. Record before at completion.
After the ninth opponent is added, reload once. Use the same final history
response for all three captures and collect after for each sequence with
visible(page, sequence). Keep rosterLabels separate from assistant prose.
The expected historical counts are eight, eight and nine. The current card
link and Tracker should show nine. For read-only checks pass no receipt
expectation. A prepared_roster effect on a read-only answer fails even if
no opponents were added. A cited prepared_roster source remains permitted.

The direct case assumes unambiguous saved sheets. Assess clarification on
its own path, retaining the original card across any subsequent navigation.
Neither a receipt nor a matching answer proves the GM authorized an action.

For the direct roster path on this contract the exact saved outcome omits
citation_preview. The active history projects details_required with reason
unsupported_completion. Keep the raw responses. Reject changed citation
metadata and a question continuation presented as a direct request.

### Preparation before autosave

For the fixed eight-to-nine case, send immediately after the first edit.
Record the editor generation at Send in `capture.expected.generation`.
For create, repeat and update independently read `step.committed` from the
saved Adventure before another edit. Include object `revision` and a `pin`
shaped like `firstPin`. Never derive this evidence from the conversation.
Keep every draft_requested frame in `capture.draftEvents` and every
draft-reply exchange in `capture.draftReplies` with method, path, status
and parsed request body. Include empty arrays for settled sends.
Expect one saved_scene exchange with a null draft on create, a settled
repeat and a newer committed edit on update (pending or settled).
An older discussion origin cannot replace the receipt. This offline
check does not establish when the model chose preparation.

### Independent first-attempt evidence for World captures

For new recall and fixed preparation captures, retain the original Send key
before delivery. Read ungrouped v5 history with `retry_lineage=true`.
After recovery and before scoring, use the authorized disposable App reader
to collect `capture.attemptRows` with the query below. Bind World, conversation
and original client key. Preserve every row, including failures, and serialize
UUIDs as strings and counts as numbers. Never reconstruct rows from the UI.
Missing access or missing evidence prevents credit. Preserve historical scores.

```sql
SELECT t.world_id, t.conversation_id, t.turn_id, i.client_turn_id,
       t.sequence, t.status, t.attempt, p.predecessor_id, n.successor_id
FROM agent.turn t
JOIN agent.turn_client_identity i ON i.turn_id = t.turn_id
LEFT JOIN agent.turn_retry p ON p.successor_id = t.turn_id
LEFT JOIN agent.turn_retry n ON n.predecessor_id = t.turn_id
WHERE t.world_id = %s AND t.conversation_id = %s AND i.client_turn_id = %s
```

Reading back the same completed result counts once when the original terminal
response was captured. A lost stream with only a recovered saved outcome
must be recorded separately and cannot earn first-attempt credit.
An explicit retry, linked successor or later product attempt cannot rescue a
failed turn. Keep the original outcome and report any assisted continuation
separately. Independently requested repeats have their own original client
keys. Continue auditing the Send log for unlinked operator resubmissions.

### Free-choice GM rehearsal · saved card to encounter

Use [handoff.verify](handoff.py) offline on a private evidence packet for each successful creation, reuse or additive preparation. This is an evidence check within a separately admitted rehearsal. It never opens a session or dispatches a model. Use the GM’s own words, opponents, counts and chosen edits. Keep the fixed eight-to-nine exercise separate.

1. Before preparation, privately retain `world`, the GM’s chosen Adventure and scene, and `intended`, a list of `{snapshot, count}` for the actual desired saved creature sheets. Obtain the full saved override snapshots from independent authorized records. Preserve the GM’s approval or clarification separately. Never infer the intended lineup from Tracker.
2. Capture `before`, the full scene-template view or null for creation. For an existing encounter retain `prior_actors`, the actors map from its most recent preparation receipt, including when Tracker has saved manual changes since then. Preserve ordering. After the GM’s final edit obtain `markdown` and `pin` from the independently verified committed Adventure revision at dispatch. Check the original Send, any save fence and clarification against that choice. The original link binding can be older.
3. Retain the typed domain `command` in JSON form, or reconstruct it independently from the saved inputs and actual selection trace, including operation ID, title, prior version and ordered text ranges. Compare the whole command against the digest in `receipt`, the matching combat.scene_roster_receipt row with UUIDs serialized as strings. Its digest differs from the template creation digest. Never guess missing fields or substitute the proposed response. Record top-level `client_turn_id` and canonical `conversation_id` independently from the admitted preparation Send. When clarification completes the preparation, use the answer’s client ID in the original conversation. Keep the opening and choice chain for separate review. Never copy expected identifiers from the outcome. Retain `saved` from the completed historical World turn and `after` from the scene-template read at that exact encounter revision.
4. Run privately with the locked Buddy Python environment and repository root and src on PYTHONPATH. Keep validation failures private because they may include campaign text.

```python
from evals.think_with_me.handoff import verify
summary = verify(packet)
```

[Examples and negative controls](../../tests/test_think_handoff.py) exercise the real roster assembler with synthetic sheets. The managed count excludes manually added allies. The historical total includes them. Reductions, conflicting edits and refusal paths need separate review. Missing evidence is unknown. A mismatched receipt or changed actor fails the handoff. Never reconstruct a success by resending.

Separately check the original conversation and reloaded transcript, counted card link, Tracker view, permissions and transient effects. A consistent packet cannot prove provenance, authorize an edit, certify a quotation’s meaning or show that a human used the UI. Record the GM’s kept decisions, corrections, outside tools, handoff failures and usefulness judgment in their own words. Retain all disagreements. No automatic release credit.

Record the intended sheet revision before sending. The [HTTP checks](../../tests/application_state/test_think_handoff_http.py) distinguish automatic selection of the original accepted sheet from a simulated clarification that offers a manual revision. They check the saved turn and receipt and reject the other revision even when the roster count matches. Verify the actual menu and the GM’s choice separately during signed-in use.
