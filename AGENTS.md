# Buddy agent policy

The user’s request authorizes scoped work. Handoffs are optional. Honor existing holds, dependencies and exclusive assignments. On transfer, leave the next action and unresolved decisions in the existing issue or PR.

Buddy owns product behavior. DungeonOverMind owns cross-repository decisions. Before editing, reviewing or merging, fetch `origin/main` and check overlapping PRs and shared resources. Start fresh branches from fetched main. Keep local main unchecked out.

Unless the user explicitly narrows the task, completion includes merging the PR. For changes to shipped Buddy behavior, also deploy to production and verify the requested workflow live.

Keep PRs tight and easy to review: deliver one coherent outcome per PR, with required tests and documentation. Use commits that make the implementation easy to understand and review. Group related mechanical changes by purpose. Avoid commit and PR fragmentation that increases delivery overhead without improving reviewability. Verify, inspect the cumulative diff, commit, push and open the PR. Once dependencies land, required checks pass and acceptance gates are satisfied, merge by expected head SHA and verify. For executable changes, spawn an independent Codex review subagent to review the cumulative diff at the exact head against the target branch. Ask for actionable bugs and missing boundary coverage with file and line references, wait for its findings, resolve actionable findings, and re-establish review if the head changes materially. Record the review and preserve required GitHub checks and branch protections. No named Bugbot subagent, CLI login, or GitHub approval is required by this policy. Documentation and policy permit self-review.

The assignment authorizes routine cutover. Follow the [deployment runbook](Docs/Runbooks/RUNBOOK-buddy-production-deployment.md) and test live while signed in when required. If blocked, report the gate and what remains.

Backward compatibility is opt-in. Allow breaking changes to internal APIs, schemas and stored formats. Skip compatibility shims, old-reader support, dual-format rollout and older-image rollback verification unless the user explicitly requires compatibility. Preserve saved user data and use forward recovery when an older image cannot read the current state.

## Optimize for delivery

Default to implementation once the problem and intended behavior are clear. Recover and adapt proven work from existing implementations, research, benchmarks and decisions before starting a new investigation.

- Organize each PR around one coherent behavioral or architectural outcome. Keep the mechanical changes that deliver it together.
- Delete unnecessary operations, state, abstractions and validation before optimizing their execution.
- Add temporary migration machinery only when correctness requires it. Preserve required behavior and invariants. Existing implementation details alone do not establish requirements.

## Proportionate verification

Use the least expensive verification that establishes correctness. Preserve required independent review, repository checks, data integrity, live workflow verification and explicit acceptance criteria.

- Use focused tests, fixed inputs, operation counts and applicable existing evidence for mechanical changes and redundant-work removal.
- Reserve comprehensive benchmarks, production measurements and comparative experiments for architectural milestones, unresolved performance questions and final acceptance.
- Reuse applicable evidence for unchanged behavior. Add instrumentation only when the result could materially change an engineering decision.

## Avoid process overhead

Use existing documentation and tooling when they suffice. Avoid redundant reports, handoffs, trackers, verification frameworks and dependency structures. Record consequential decisions, their rationale and regression checks in the owning documentation.

Resolve integration dependencies promptly. Avoid accumulating stacks of independently qualified changes. During a release hold, continue implementation and local integration within the authorized scope. Avoid artificial PR fragmentation and repeated release rehearsals.

## Bias toward completion

Before additional analysis, experimentation, instrumentation or optional verification, identify the specific unresolved question and how its answer could materially change the implementation. If it would make no material difference, proceed with the work. When a proven solution exists, default to implementing it.

## Review and verification

Prove the changed behavior and failure cases at their owning boundary. Use the real user action for product claims. Derive corpus behavior from source material. Keep gold evaluation-only and test generalization on unseen cases.

Assigned work and goals that require independent blind audits authorize spawning fresh Codex subagents for those audits without separate approval. Give each reviewer only the assigned source material and review instructions. Withhold candidate outputs, gold, expected answers, and prior findings until the independent review is recorded. Keep the audit within the assigned scope.

## Buddy design patterns

For UI work, start with the [Buddy design patterns](Docs/Guides/GUIDE-buddy-design-patterns.md). Reuse its shared components and follow the linked surface contracts. Update the guide when a change establishes a shared pattern.

Before implementing a shared control, agree on its placement across surfaces,
default state, and narrow layout. Bring unclear decisions to design discussion
before implementation and record the outcome. Follow
[shared control placement](Docs/Guides/GUIDE-buddy-design-patterns.md#shared-control-placement).

Review every implemented UI change in the rendered interface. Verify that it works, follows Buddy’s design patterns, and feels usable and delightful in the actual workflow. Look for clear next actions, consistent placement, timely feedback, and unnecessary friction. Check that text is easy to read against its actual background in the affected themes and states, including secondary labels and status messages. Controls and keyboard focus indicators must be easy to distinguish. Record what you observed alongside the functional checks.

Use screen space deliberately. Keep controls sized to their purpose and easy to activate. Review desktop and narrow layouts for oversized buttons, excess gaps, and control groups that wrap awkwardly or push meaningful content down. Keep primary content and actions easy to find, with enough spacing for readable text and comfortable interaction.

Use a simple, recognizable symbol for every button whose action it can convey clearly. Follow the [button guidance](Docs/Guides/GUIDE-buddy-design-patterns.md#button-symbols).

## Local verification standard and hosted pause

Use [focused checks](Docs/Guides/GUIDE-development-verification.md). Never run full backend contracts, frontend suites or project suites locally. Use owned disposable test data. Preserve branch protections and the [hosted CI rollback gate](Docs/Plans/HANDOFF-CI-local-verification-standard.md).

## Buddy test conversations

Create a dedicated conversation for chat tests and hosted dogfood. Prefix its visible title with `[TEST]` and include the workstream or fixture name. Keep a list of the exact conversation IDs created by the run. Use a disposable World when it can exercise the required behavior.

After capturing the evidence needed for review or replay, delete the run’s test conversations through Buddy’s normal conversation controls and verify they no longer appear in the library. If testing Trash, restore, or permanent deletion, complete the required checks before cleanup. If a failed run needs its chat for debugging, keep its test label and record the reason and cleanup trigger. Leave user conversations and shared fixtures outside the run alone.

## Agent action catalog

Update the [action catalog](evals/plan-authoring-benchmark.md#action-catalog) when behavior or evidence changes and the [owning benchmark](evals/README.md) when action selection or permission changes.

## Model prompt context boundary

Keep host metadata out of serialized model inputs, including tool results. Resolve model-facing aliases on the host. Follow the [prompt policy](https://github.com/Drakosfire/DungeonOverMind/blob/main/Docs/Guides/GUIDE-model-prompt-context-boundary.md).

Paid model calls are authorized for assigned work and goals, including experiments, controls and retries, without per-call approval. TypeSafe Jev and Buddy’s configured OpenAI writer may receive the request and the user's corpus context selected for the task, including Elderwyld. Isolate benchmarks, disable the writer for retrieval benchmarks, keep gold and evaluator notes local, and record usage and available costs.

This standing authority also covers rules-ingestion work through Buddy’s configured DeepSeek V4.1 Flash route. It may receive the source passages and intermediate extraction context selected for the assigned run. Keep gold, expected rulings, and blind-review notes local. Record the requested and returned model IDs, uncached input, cached input, output tokens, and available cost by arm and pass. Honor any user-set spending cap. Keep Writer out of rules-ingestion evaluations.

## Reporting

Use the fewest output tokens that convey the result accurately and completely.
Include evidence, caveats, and blockers that affect the user's decision. Answer
one-shot questions once.

Resume from the latest verified state. Keep the goal text, previous replies,
and answers to one-shot questions as working context. Share new evidence,
completed changes, changed blockers, decisions that need user input, and final
completion. An automatic continuation alone does not call for a status recap.

When nothing material has changed, continue authorized work or poll the
confirmed running task. Surface the same blocker again only when user action
becomes necessary or the goal status changes. Keep required escalation and
completion checks in force.
