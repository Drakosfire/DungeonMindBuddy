# Buddy agent policy

The user’s request authorizes scoped work. Handoffs are optional. Honor existing holds, dependencies and exclusive assignments. On transfer, leave the next action and unresolved decisions in the existing issue or PR.

Buddy owns product behavior. DungeonOverMind owns cross-repository decisions. Before editing, reviewing or merging, fetch `origin/main` and check overlapping PRs and shared resources. Start fresh branches from fetched main. Keep local main unchecked out.

Deliver one reviewable outcome per PR. Verify, inspect the cumulative diff, commit, push and open the PR. Merge when dependencies have landed, required checks pass and acceptance gates are satisfied. Executable changes require independent approval of the exact head. Documentation and policy permit self-review. Merge by expected SHA and verify.

A production fix authorizes routine cutover. Follow the [deployment runbook](Docs/Runbooks/RUNBOOK-buddy-production-deployment.md), verify rollback compatibility and exercise the requested workflow live, signed in when required.

## Review and verification

Prove the changed behavior and failure cases at their owning boundary. Use the real user action for product claims. Derive corpus behavior from source material. Keep gold evaluation-only and test generalization on unseen cases.

## Local verification standard and hosted pause

Use [focused checks](Docs/Guides/GUIDE-development-verification.md). Never run full backend contracts, frontend suites or project suites locally. Use owned disposable test data. Preserve branch protections and the [hosted CI rollback gate](Docs/Plans/HANDOFF-CI-local-verification-standard.md).

## Agent action catalog

Update the [action catalog](evals/plan-authoring-benchmark.md#action-catalog) when behavior or evidence changes and the [owning benchmark](evals/README.md) when action selection or permission changes.

## Model prompt context boundary

Keep host metadata out of serialized model inputs, including tool results. Resolve model-facing aliases on the host. Follow the [prompt policy](https://github.com/Drakosfire/DungeonOverMind/blob/main/Docs/Guides/GUIDE-model-prompt-context-boundary.md).

Paid calls are authorized for assigned work. TypeSafe Jev and Buddy’s configured OpenAI writer may receive the request and Buddy-selected Elderwyld context. Isolate benchmarks, disable the writer for retrieval benchmarks, keep gold and evaluator notes local, and record usage and available costs.
