# Buddy agent policy

The user’s request authorizes scoped work. Handoffs are optional. Honor existing holds, dependencies and exclusive assignments. On transfer, leave the next action and unresolved decisions in the existing issue or PR.

Buddy owns product behavior. DungeonOverMind owns cross-repository decisions. Before editing, reviewing or merging, fetch `origin/main` and check overlapping PRs and shared resources. Start fresh branches from fetched main. Keep local main unchecked out.

Unless the user explicitly narrows the task, completion includes merging the PR. For changes to shipped Buddy behavior, also deploy to production and verify the requested workflow live.

Keep PRs tight and easy to review: deliver one coherent outcome per PR, with required tests and documentation. Use commits that make the implementation easy to understand and review. Group related mechanical changes by purpose. Avoid commit and PR fragmentation that increases delivery overhead without improving reviewability. Verify, inspect the cumulative diff, commit, push and open the PR. Once dependencies land, required checks pass and acceptance gates are satisfied, merge by expected head SHA and verify. For executable changes, spawn an independent Codex review subagent to review the cumulative diff at the exact head against the target branch. Ask for actionable bugs and missing boundary coverage with file and line references, wait for its findings, resolve actionable findings, and re-establish review if the head changes materially. Record the review and preserve required GitHub checks and branch protections. No named Bugbot subagent, CLI login, or GitHub approval is required by this policy. Documentation and policy permit self-review.

The assignment authorizes routine cutover. Follow the [deployment runbook](Docs/Runbooks/RUNBOOK-buddy-production-deployment.md) and test live while signed in when required. If blocked, report the gate and what remains.

Backward compatibility is opt-in. Allow breaking changes to internal APIs, schemas and stored formats. Skip compatibility shims, old-reader support, dual-format rollout and older-image rollback verification unless the user explicitly requires compatibility. Preserve saved user data and use forward recovery when an older image cannot read the current state.

## Architectural decisions and contracts

- Before implementation, use the [documentation index](Docs/README.md) to identify and read the architectural decisions and contracts that govern the change.
- Consult the [canonical Jev-first action contract](Docs/Design/DESIGN-jev-first-pi.md) for agent behavior, including how the UI and runtime interpret requests and select actions.
- Read and apply the [canonical philosophy of prompt composition](Docs/Design/DESIGN-prompt-composition.md) when changing model instructions, context, tools or output contracts. Verify what reaches the model on both first and continuing turns.
- Check the proposed implementation against the established design principles before coding and verify the result during review.
- Flag conflicts between existing code and governing contracts. Cite the relevant rule, describe the conflicting behavior and explain how the change addresses it or what remains unresolved.

## Conversation first

For changes to Buddy conversation, surfaces, model routing, access, recovery or tools, verify [G0](Docs/Design/GOALS-conversation-experience.md) against the [admission boundaries](Docs/Design/DESIGN-unified-world-conversation.md#g0-admission-boundaries). Show that losing the affected capability preserves intake and the next question. Follow the [fault matrix](Docs/Roadmaps/ROADMAP-conversation-first.md#fault-matrix) and [focused checks](Docs/Design/DESIGN-world-conversation-cutover-inventory.md#g0-gate-inventory). Never use wording rules or an additional classification round to decide whether the GM may speak.

## Deliver the requested outcome

- Identify the user-visible finish line and check the existing implementation,
  runbook, and applicable evidence. Use the proven path once the intended
  behavior is clear. Remove unnecessary operations, state, and abstractions
  before optimizing their execution.
- Before adding a delivery prerequisite, name the failure it prevents, the gap
  in the existing workflow, and the evidence that clears it. Keep required
  backup, recovery, and correctness checks in the delivery path. Defer adjacent
  improvements. Add temporary migration tooling only when correctness requires it.
- Resolve dependencies promptly and land qualified work as its gates clear.
  During a release hold, continue authorized implementation and local
  integration. Reuse existing tooling and documentation. Record consequential
  decisions, rationale, and regression checks in the owning documentation.
- Use the least expensive evidence that proves the change. Reuse applicable
  evidence for unchanged behavior. Use focused checks for mechanical edits and
  reserve broader benchmarks for architectural milestones, unresolved performance
  questions, and final acceptance. Preserve required review, repository checks,
  data integrity, and live verification.
- Before another experiment, rehearsal, or round of instrumentation, identify
  what decision its result could change. If the next delivery step is already
  clear, take it.
- Keep each open PR, including drafts, tied to an owner and either a concrete
  next action or a blocker with a clear release condition. If work is deferred,
  capture the remaining outcome and unique evidence in the owning issue or
  backlog, then close the PR.
- After merging, check related PRs. Close superseded work in the same pass,
  link the replacement, and pin any unique evidence needed for review, replay,
  or recovery.

## Open-source publication

All project work is open source by default. For assigned work, the user grants
standing authorization to commit, push and publish project-owned code,
documentation, architectural decisions, roadmaps, research, benchmarks,
evaluation datasets, experimental results and implementation artifacts to
Drakosfire/DungeonMindBuddy, Drakosfire/DungeonOverMind and
Drakosfire/RulesIngestion on GitHub without further publication approval.
This includes aggregate results, timing, cost and failure analyses derived
from private inputs, gold datasets and independent reviews.

Exclude credentials, personal information, third-party material without
redistribution rights and anything the user designates private. Keep private
inputs out of published findings. Preserve blind evaluation, model input
boundaries, explicit holds and each repository’s review and merge rules.

## Review and verification

Prove the changed behavior and failure cases at their owning boundary. Use the real user action for product claims. Derive corpus behavior from source material. Keep gold evaluation-only and test generalization on unseen cases.

Use the browser for every in-app check on local and hosted Buddy. Start from the normal entry point, exercise the user-facing controls, and verify the outcome in the rendered app. Use API, database, and component checks as supporting evidence.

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

Save the evidence needed for review or replay, then permanently delete the exact test conversation IDs you created for this run. The user has already authorized this cleanup. Proceed without asking for permission again. Prefer Buddy’s authenticated deletion API when available.

**Both [conversation deletion controls](Docs/Design/DESIGN-conversation-experience.md) submit immediately.** There is no confirmation dialog. In the browser, stage cleanup by selecting only the owned conversations and checking their IDs and count against the run inventory. Stop before clicking either **Delete permanently** or **Delete selected permanently**.

If the browser tool independently requires action-time user confirmation, request it once for that exact selection before clicking. Carry it across turns. Once authorized, recheck the selection and click the applicable deletion control yourself. Never hand the browser to the user to perform that click. Verify that every recorded ID is gone before marking cleanup complete.

If testing Trash, restore, or permanent deletion, complete the required checks before cleanup. If a failed run needs its chat for debugging, keep its test label and record the reason and cleanup trigger. Leave user conversations and shared fixtures outside the run alone.

## Agent action catalog

Update the [action catalog](evals/plan-authoring-benchmark.md#action-catalog) when behavior or evidence changes and the [owning benchmark](evals/README.md) when action selection or permission changes.

## Model prompt context boundary

Keep host metadata out of serialized model inputs, including tool results. Resolve model-facing aliases on the host. Follow the [prompt policy](https://github.com/Drakosfire/DungeonOverMind/blob/main/Docs/Guides/GUIDE-model-prompt-context-boundary.md).

Paid model calls are authorized for assigned work and goals, including experiments, controls and retries, without per-call approval. TypeSafe Jev and Buddy’s configured OpenAI writer may receive the request and the user's corpus context selected for the task, including Elderwyld. Isolate benchmarks, disable the writer for retrieval benchmarks, keep gold and evaluator notes local, and record usage and available costs.

This standing authority also covers rules-ingestion work through Buddy’s configured DeepSeek V4.1 Flash route. It may receive the source passages and intermediate extraction context selected for the assigned run. Keep gold, expected rulings, and blind-review notes out of provider requests. Record the requested and returned model IDs, uncached input, cached input, output tokens, and available cost by arm and pass. Honor any user-set spending cap. Keep Writer out of rules-ingestion evaluations.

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

## Research preflight

Before implementation, benchmarking or inference for research, follow the
[shared preflight](https://github.com/Drakosfire/DungeonOverMind/blob/main/Research/preflight/README.md).
Name the strongest applicable baseline, locate its code and evidence, check
prior answers, state the unresolved decision and success criteria, and account
for every inherited or changed capability. A newer implementation cannot
silently replace the baseline. Use saved evidence first.

Require a validated plan before running. Bind the gate to the runner's actual
settings and inputs. For a new workflow register its baseline and wire the
gate before experimenting, including scratch runs. Declare intentional
ablations and justify repeats. Preserve receipts, report gains and regressions,
and promote only by an explicit reviewed decision. Keep private evidence local.

Verify inherited and replacement capabilities on the constructed worker before
benchmark queries. Require a shared receipt with live measurements. A plan,
mapped labels or raw graph counts alone cannot establish usable traversal.
