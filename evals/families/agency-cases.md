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
