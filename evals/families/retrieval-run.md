# B03 · World packet schedule · 674202b

Run only under the reviewed OverMind catalog and trusted local receipt store.
Build a private, clean checkout with a single commit over
674202bd304d548134841920d44e0b625ca7c412 containing only the reviewed
retrieval_*.py evaluator files under evals/families. Use the locked
[build and settings](current-674202b.md), the original UI bundle from
node tests/buildConversationHost.mjs and compiled apps/pi-worker.
Apply the [lab protocol](retrieval-inputs.md) and offline oracle verification
separately. Never supply the oracle to this process.

Set DUNGEON_RESEARCH_ROOT, DMB_BENCHMARK_NODE, local operator settings
(LOCAL in evals.think_with_me.supplemental_run), B03_TEST_OWNER and
B03_LOCAL_READER. Give the runner the template identity as a private
JSON file with the five fields documented in retrieval-inputs.md.
Provide configured provider credentials for the single authorized run only.
Keep output outside the checkout. Use a fresh process per command.

```bash
python -m evals.families.retrieval_run prepare --manifest "$MANIFEST" --bundle "$BUNDLE" --plan "$PLAN"
python -m evals.families.retrieval_run check --manifest "$MANIFEST" --bundle "$BUNDLE" --plan "$PLAN"
python -m evals.families.retrieval_run run --manifest "$MANIFEST" --bundle "$BUNDLE" --plan "$PLAN" --template "$PIN" --output "$NEW_OUTPUT"
```

Prepare emits registration.json and the plan. Check requires the reviewed
entry and exact plan. Run consumes that fingerprint once. Before inference,
verify the scheduler probe, database snapshots, 48 recap extents at epoch
1441, ready app and ordinary clients. Each clone has its own write counters.
No hosted, UI delivery, final answer or claim accuracy credit.

Run saved Build, World Build, World Adventure and saved Adventure in that
order. Each uses Q01–10 and Q12–16 in original manifest order, one fresh
conversation per question. Keep first attempts. Each position may use up
to 24 decisions and two structured reviews within the product budget.
The writer always ends at the local transport. Record that expected 503
only with a matching interrupted record and exact packet. Stop the schedule
on missing evidence, unexpected effects, changed inputs, provider refusal,
reopening or cleanup failure. Never restart a spent schedule. Leave missing
positions unknown. Separate scorer and evaluator processes keep the 15
positions and 72 witnesses per route. Report exact support, whole bodies,
recap compliance, median, nearest-rank p95 and worst timings, calls and
usage independently per route. The diagnostic compares whole shipments.

## Replay after terminal receipt

Use the original clean, registered product checkout and locked environment
with the same UI bundle and node binary. Leave the evaluator overlay unchanged.
Load the reviewed retrieval_replay.py from a separate checkout. Use no provider
credentials. Set APP_DSN and CORE_DSN (the environment variable names defined
in evals.buddy_benchmark.cohort_capture) to the isolated App template and
read-only graph. Supply the private witness file only to this offline step.
Keep the resulting report private.

```python
import importlib.util
import os
from pathlib import Path
from evals.buddy_benchmark.artifacts import immutable_save

spec = importlib.util.spec_from_file_location(
    "evals.families.retrieval_replay", os.environ["B03_REPLAY_FILE"])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
report = module.replay(*(Path(os.environ[k]) for k in
    ("NEW_OUTPUT", "MANIFEST", "B03_ORACLE", "BUNDLE")))
immutable_save(Path(os.environ["PRIVATE_REPORT"]), "grading", report)
```

Only a matching final receipt allows replay. Closed positions must form a
contiguous prefix. A failed schedule stays failed. Report any partially
attempted position separately from untouched questions using its private
transport and HTTP files. Include its costs even if the evidence cannot
support a retrieval score. The recap audit checks the union of observed
body and assertion ranges per registered revision, including ranges omitted
from the writer frame. It does not infer attention or answer quality.
