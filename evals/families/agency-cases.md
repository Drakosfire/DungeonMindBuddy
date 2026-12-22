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
