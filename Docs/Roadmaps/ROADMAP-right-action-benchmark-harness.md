# Right Action at the Right Time benchmark harness

**Status: Local Build and Plan baseline complete.** Smoke gates, mounted
capture, comparison and bounded parallel execution are in use. The promoted
baseline covers four registered local cases. Fresh signed-in Build evidence,
additional surfaces, source and effects journal coverage, and cleanup of the
recorded production witness remain open in the baseline record.
[Promoted local baseline](../../evals/right-action-baseline.md#current-local-build-and-plan-baseline)

## Outcome

Run Buddy's [action coverage matrix](../../evals/right-action-coverage.md) against the ordinary product path. For each case, show what Buddy chose, what it did, which target it affected, and what the operator saw. Preserve enough evidence to reproduce each verdict and compare it with the same case in an earlier release.

The routing probes in [Right Action intent](../../evals/right-action-intent.md) exercise Jev directly. Keep their scores as diagnostics. Establish the workflow baseline from mounted Buddy in controlled state and use signed-in production cases to verify that the deployed path behaves as expected.

## Starting point

The [ordinary benchmark workflow](../Guides/ordinary-benchmark-workflow.md) already defines capture, offline reporting, and independent assessment. Reuse the [browser capture driver](../../evals/buddy_benchmark/browser_capture.py), [disposable App database](../../evals/buddy_benchmark/disposable_database.py), [artifact and checkpoint support](../../evals/buddy_benchmark/artifacts.py), and [action scorer](../../evals/buddy_benchmark/action_assessment.py). Keep the coverage matrix as the action inventory and link each executable fixture to its matrix row and tier.

The first benchmark attempt recorded 210 provider errors while returning a successful process exit. A one-case smoke exposed a missing Jev credential in the worktree environment. The smoke and subsequent cohort runs succeeded when the runner loaded the primary checkout's credential file explicitly. A signed-in CLARIFY-1 smoke returned the two requested questions alongside a misleading no-answer message. The absence of a captured retrieval trail left the zero-read assertion unresolved. These observations motivate the first two slices.

## Delivery sequence

Each slice is independently reviewable. Merge and verify slices 1 through 4 serially. Capture adapters for independent capabilities may land in parallel after slice 2. Optimize the measured runner in slice 5 after a reference run exists. Start each slice from its merged dependencies.

| Slice | Outcome and scope | Acceptance | Depends on |
| --- | --- | --- | --- |
| 1. Smoke gate and failure reporting | Add a shared per-route one-case smoke to the existing runner. Resolve explicit credential inputs without displaying their values. Validate target and fixture pins before starting paid work. | Unavailable configuration, provider failure, malformed output, and a valid decision each produce distinct results. A smoke failure starts zero cohort requests and exits nonzero. A post-smoke provider outage preserves partial results and makes the run incomplete. | Existing routing runners and captured failure evidence |
| 2. Case contract and clarification pair | Extend the existing manifest with a case ID, matrix tier, frozen input and state, required and forbidden operations, and expected UI result. Run CLARIFY-1 and a close contrast in fresh isolated conversations. | Both cases enter through Buddy's composer. Report the question count, relevance, side effects, and rendered message separately. Inject a known fresh read to prove the zero-read assertion catches it. Missing journal coverage makes the zero-read result unverified. | 1 |
| 3. Review and execution | Add reusable steps for selecting an exact target, staging review, approving a reviewed mutation, refreshing, and reopening the receipt. Start with selected-page review and one confirmed save. | Review leaves the original state intact. Confirm modifies only the expected target once. A stale target is rejected. An interrupted acknowledgement can be recovered from the original command receipt without duplicate effects. | 2 |
| 4. Cohort runs and baseline promotion | Run cases by ID, tier, or surface. Emit per-case verdicts and a comparison against the last compatible baseline. Expand by action family once its fixture and evidence are qualified. | Every matrix case has an explicit coverage state. Scored differences are reproducible from retained observations. Record at least one signed-in production witness per supported surface before claiming broad deployed coverage. | 2 and 3 |
| 5. Runtime and cost | Profile startup, fixture restore, queueing, model calls, UI wait, evidence capture, and cleanup. Apply only optimizations that preserve results and isolation. | Compare serial and tuned runs on identical fixtures. Report wall time, time to first case, p50/p95 case time, provider calls and tokens, available cost, and fixture cleanup. Repeat the correctness sentinels under parallelism. | First qualified run from 4 |

## Evidence and verdicts

Pin source and image identity, dependency and schema versions, provider route and requested/returned model, fixture and prompt digests, World and surface, permissions, and scoring version. Capture the admitted input separately from what was visible in the browser. Keep evaluator-only expectations and gold out of model inputs. Run production witnesses separately from isolated runs and record which revision actually served them.

Collect events at the owning boundaries. Distinguish supplied-context loading, exact reference or receipt resolution, new discovery, and new source acquisition. Record proposals separately from durable writes. Compare before and after state for the intended target and protected adjacent state. Carry one turn and command identity through browser, server, and persisted evidence.

Report these dimensions independently.

- **Choice** records whether Buddy selected the expected action family under the available permissions.
- **Effect** records target identity, ordering, expected and forbidden side effects, and deduplication.
- **Delivery** records the answer, review, handoff, or visible waiting state.
- **Evidence completeness** records whether the journal covers each assertion. A zero-operation verdict requires a complete witness for that boundary.

Give each case a terminal result of pass, product failure, setup failure, provider failure, incomplete evidence, or unrun. Preserve partial evidence. Keep a failed setup distinct from a failed product case. Check semantic relevance against an evaluator-only rubric where deterministic assertions cannot decide it. Keep the initial review independent of the candidate's expected answer when the benchmark calls for blind assessment.

## Optimization order

1. **Avoid unnecessary runs.** Smoke once per route and release configuration. Validate manifests and dependency pins before provisioning runtime state. Reuse retained captures for offline scoring only when every binding matches, including upstream checkpoint and scorer inputs.
2. **Reuse immutable inputs.** Build the browser bundle once per source/configuration and share checked fixture archives and read-only Core data. Give each mutating workstream an owned App clone and its own command namespace.
3. **Parallelize independent work.** Add bounded workers after the serial reference. Serialize dependent stages and cases sharing mutable state. Measure provider rate limiting, tail latency, and cleanup before increasing concurrency.
4. **Keep reporting cheap.** Derive summaries from compact event journals and retained receipts. Keep full traces when required for scoring or diagnosis. Re-run only changed or inconclusive cases during development and run the qualified cohort for baseline acceptance.

## First release and ongoing comparison

The first release must run the clarification pair and the review/confirm cases through mounted Buddy with complete evidence, then compare a fresh rerun from the same pins. An unchanged run establishes repeatability. A changed run lists matched-case improvements, regressions, and coverage changes. Publish the numerator, denominator, failure categories, and setup gaps rather than averaging unlike cohorts.

Promote a named baseline only for the measured lane and qualified cases. Retain the prior baseline, the run manifest, and a link to per-case evidence. New cases extend coverage and establish their own reference result. Report a change in fixture, permission, provider route, or scoring as a changed experiment. Keep disposable state until evidence is saved, then verify cleanup using the owning API or clone lifecycle.
