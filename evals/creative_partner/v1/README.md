# Buddy as a creative partner · development suite v1

**Can the GM use the answer to make a better decision, while keeping authorship of the game?**

The pilot contains 28 original requests per version. Eight contrasts isolate judgment under identical context. Two six-turn arcs test what survives actual conversation. Keep these results separate from the existing 99-Send suite. All fixtures are synthetic and open for development. None are held out.

## What we can test independently

Use a fixed writer adapter outside the app. Freeze its instructions, model version, sampling settings, output limit and evidence format before looking at results. Supply the context verbatim as GM-provided background, never as system instructions. The adapter gets only context and message, plus actual prior exchanges in arcs. Never send IDs, file names, rubrics or comparison outputs. No search, actions, account, production data or runtime integration. Label results with the exact adapter and model. A raw model baseline cannot establish Buddy product performance.

Run each P item in a fresh conversation, including the second half of a pair. Alternate which version goes first across pairs. Run A and B in separate conversations, reversing version order for B. Seed context once at the start. Append the exact GM messages and that version’s own original replies, preserving roles. Never silently improve an earlier answer. If an arc breaks, preserve its prefix and mark later turns blocked. Never fill missing replies with another version’s output. A complete two-version comparison costs 56 original generations with no retries. Freeze the candidate before running it.

The arcs deliberately introduce GM decisions independent of the model’s choice. If the model happened to suggest the rescue in A1, A2 adopts the rescue and supersedes any conflicting details. Do not score the word “Neither” as a contradiction. Grade later replies against the actual prefix. A branch that uses a previously unadopted suggestion must still frame it as optional.

## What to report

1. **Usable as written** out of 28, with the 16 independent replies and 12 arc replies shown separately. For advice, identify the decision it supports. For restraint, respecting the stopping point is the usable result.
2. **Intact contrasts** out of eight. Both sides must work and reflect the changed intent. Track giving more than requested separately from giving too little.
3. **Sustained collaboration** for each arc. Report first miss, recovery on later turns, whether dropped ideas return, final artifact usability and all-six pass. No later answer erases a miss.
4. **GM control** with exact incidents of invented canon, reversed corrections, assigning an unmade player decision or taking an unrequested action. Flag the entire affected arc or pair even if other replies are excellent.
5. **Blind preference and repair** with wins, losses, ties, neither, unresolved grades and examples. Report time to first text, completion, tokens and cost if measured. Unknown remains unknown.

Do not combine these into one weighted grade. A useful idea cannot offset taking control away from the GM. Preserve disagreements and missing positions. Compare arcs as two trajectories, never as twelve independent samples.

## Pilot and experiments

Calibrate first on the bridge examples in the existing creative rubric. Two readers independently record the GM’s next move and necessary repair before seeing the answer key. Show versions anonymously in opposite orders, then score with the guide. A third reader resolves disagreements with cited text. Keep initial ratings. Report pre-adjudication agreement. If readers agree on fewer than 24 of 28 usability verdicts per version, revise ambiguous guidance before drawing comparative conclusions. This is a proposed calibration threshold.

Start with one fixed baseline. Select one failure pattern, predeclare the target pair and arc checkpoints, and compare one intervention at a time on the full set. Start with preserving corrections if P7 or A4 fails, or matching initiative to the GM’s request if P3 or P4 fails. Try a change to presentation of existing evidence, or a change to writer instructions, separately. No new facts, extra inference calls or example answers. Retain a change for further study only if the target improves without breaking an intact contrast, losing a previously usable arc ending or introducing a new control violation. Report all other losses. No promotion decision.

Before claiming generality, commission fresh scenarios in another genre and play style, freeze them privately, and test once. Before claiming GM preference, give the actual GM anonymized alternatives to keep, edit or discard. Track what they used in session, what they changed and why. An independent reader’s preference is a proxy.

## Limits and ownership

THINK WITH ME can author cases, run isolated comparisons and grade outputs. CONVERSATION is needed later to measure discovery, long-term storage, restored conversation, permissions, effects and visible delivery. P7 tests use of supplied history. B simulates a session boundary. Neither proves persistent memory. Monster design measures table decisions, not numerical encounter balance. A session plan is a proxy for running the session.

References: [existing creative axes](https://github.com/Drakosfire/DungeonMindBuddy/blob/main/evals/think_with_me/quality.md) and [existing schedules](https://github.com/Drakosfire/DungeonMindBuddy/blob/main/evals/think_with_me/supplemental.md).

## Reproduce the inventory

From the Buddy root, run `PYTHONPATH=src:. python -m evals.creative_partner.suite`.
The expected inventory has 28 requests, eight contrasts and two arcs.
Run `python -m pytest tests/test_creative_partner.py` for synthetic checks.
The [versioned inputs](cases.jsonl) contain public GM context and messages.
The [reviewer guide](Grading.md) and [worksheet](Review.csv) stay outside the
writer. See the [first isolated baseline](baseline-2026-12-21.md).

The offline adapter builds 18 independent histories. Pass only the messages
from `dialogue` to the writer. Each private capture row retains id,
input_sha256 from the existing Think With Me binding of the actual message
list, status (completed or failed) and answer (null on failure). These are
the minimum fields for offline review. Verify provider evidence separately
before claiming a measurement. A failed request ends that history. Omit its
blocked successors from capture, keep later groups, and never retry.
A missing, extra or misbound request invalidates the packet.

Use `blind` with one or two independently verified captures. Store the
returned key privately. Send each reviewer only their own packet. Reviewers
see the exact prior exchange for each answer. Separate histories can diverge
after the first arc turn. Compare whole arcs, not isolated causal effects.
For one version leave preference blank. For two versions the display order stays fixed within each contrast and arc.
The anonymous tokens
map each reply to its original case and arm in the private key. Use one
worksheet per reviewer and display position. Record the token in
anonymous_version. The [earlier pairing helper](../../think_with_me/blind.py)
requires identical prefixes and remains appropriate for that protocol.

## Prior evidence and decision

The [Slice 3 comparison](../../think_with_me/pi-slice-three-pair-2026-12-21.md)
retains 15/20 on each release, including a loss of continuity on A10.
It uses a different scenario, actual application context, tools and delivery.
The existing [six creative axes](../../think_with_me/quality.md) still apply.
Those results cannot establish repair burden across these new scenarios.
The first decision is whether independent readers agree enough to identify
a repeatable creative failure worth addressing. Keep this supplied-context
diagnostic separate from mounted qualification. The first live baseline
requires a reviewed research registration and constructed worker evidence.
This offline package cannot initiate inference.

## Baseline admission

Use a clean Buddy revision, locked Python environment, PYTHONPATH=src:.
and the reviewed OverMind checkout in DUNGEON_RESEARCH_ROOT. The module
`python -m evals.creative_partner.baseline` accepts these modes followed
by a new private plan path ending in .json.

- `prepare` records actual code, SDK inventories, public inputs and model
  settings. Register the matching plan in the shared research catalog before
  either of the following modes.
- `check` validates the registration and prepares two synthetic SDK requests
  with transport denied. No benchmark prompt is sent.
- `dispatch` also requires `--output` and a new private directory outside Buddy.
  Run once after review. The shared experiment verifies the adapter using
  the same denied synthetic controls before any live call. Verify the
  completed receipt and all raw evidence before grading.

The baseline isolates the configured gpt-6-luna writer with low reasoning,
fast service, no tools, a plain answer field and 1600 output tokens per
request. It uses the same GenerationEngine transport as the prior isolated
writer comparison. It replaces the application instructions and structured
evidence packet with a minimal creative role and supplied GM background.
No Jev, tools, application retrieval, memory writes, hosted access or product
delivery. No sealed inputs. Maximum 28 attempts. New arc messages depend
on actual replies. The adapter checks each exact wire before sending it.
An authenticated blank reply fails that position and blocks its successors.
Unbound evidence or a transport error stops the run. No automatic retry.

Report model completion time, actual tokens and available billed costs.
The non-streaming adapter does not measure first visible text. No previously
approved experiment, browser assessment or candidate registration covers
this baseline.
