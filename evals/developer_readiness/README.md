# Developer Agent Readiness Benchmark

The benchmark evaluates coding agents working on DungeonMindBuddy. Buddy's
product-agent evaluations have their own runners and results.

## Pre-change repository baseline

The [inventory](baseline-inventory-v1.json) records Buddy at 17c6bcfa3896,
before the first readiness PR. Reproduce it from any checkout that has that
commit. The command uses Git objects and requires neither service startup nor a
model call.

```sh
python3 evals/developer_readiness/snapshot.py 17c6bcfa389607e2e81efbd30d81e1bbb74010d5 \
  | diff -u evals/developer_readiness/baseline-inventory-v1.json -
```

Pass a different commit to inventory a candidate. The JSON identifies its tree,
counts tracked files, classifies plan paths by location, and records the root
policy and dependency lock blobs. Counts measure tree contents. Use issues, PRs,
and owning documents to determine whether a particular handoff remains active.

The original checkout passed 241 curated documentation link checks and 20
focused tests in an existing Python 3.13.12 environment. The checked boundaries
were Scope-B recap fixtures, canvas paths, and external PR review parsing. These
observations establish the pre-change repository inventory and focused
verification control. Fresh-agent effectiveness and clean-room startup require
separate paired trials.

## Comparative trials

Pin both repository revisions, task inputs, independent scoring and the
executing agent settings before running a comparison. Use equivalent tool
access, fresh sessions, and the same configuration on both sides. Include a
lower-cost model. Keep expected answers and evaluator logic outside the
candidate workspaces. Follow the
[shared research preflight](https://github.com/Drakosfire/DungeonOverMind/blob/main/Research/preflight/README.md)
for admission and provenance.

### Navigation pilot v1

See the [paired baseline and after results](navigation-results-v1.md).

[Navigation tasks](navigation-v1.json) cover World conversation admission, Plan
editing, interrupted delivery, and handoff authority. The pilot exercises
discovery only. Every task starts a fresh, ephemeral Codex session with a
read-only checkout, no approvals, a pinned CLI version, and exact requested model and
reasoning settings. The provider's execution model is unknown from these events. There are no product model calls or application starts.

The launcher runs each arm only after admission to the shared research catalog.
Use `python3 -m evals.developer_readiness.navigation --help` for arguments. Start
with `--describe` to obtain the observed pins, then use `--check` for admission.
Use a fresh, full checkout without working-tree changes or local data. Keep
other candidate refs out of the control checkout. Place receipts outside it. Compare the same model and
reasoning configuration across revisions. Run a separate pair for the
lower-cost model, with the same tasks and judgment standard.

The launcher records raw Codex events and stderr, elapsed seconds, input,
cached input and output tokens, completed command count and the cited answer.
Raw events can contain repository excerpts. Keep them in the private receipt
directory and publish aggregate results. The separate evaluator follows the
[fixed rubric](navigation-review-v1.md). Keep expected answers outside the trial
checkout, review responses without the arm identity when feasible, and record
incomplete arms and environment differences before drawing conclusions.

The run receipt lists the planned case order. Agent failures get a failed case
receipt, and later cases still run while the checkout stays pinned. A case
missing from the results file was unattempted or interrupted before it could
write its outcome.
