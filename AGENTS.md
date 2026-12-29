# Buddy agent policy

Buddy owns the GM-facing application and its product behavior. DungeonOverMind
owns cross-repository decisions. Follow the [documentation map](Docs/README.md)
to the governing contract, implementation owner, and verification for the
capability. Use the [README](README.md#run-locally) to initialize the checkout.
Read the relevant contracts before coding and resolve or report code that
conflicts with them.

## Scope and delivery

Prioritize the user's goal and observable results. Get the ordinary workflow
working end to end and verify it early. Keep infrastructure work proportional
to the risk. Before expanding it, name the concrete failure it prevents or
the result it makes possible. Once the required checks pass and that risk
is covered, return to the goal. Defer speculative hardening that would
delay delivery. Preserve required safety, access and data integrity checks.

The user's request authorizes scoped work. Before designing or opening a new
delivery lane, check the existing roadmap, issue, or PR that owns the outcome.
Honor recorded holds, dependencies and exclusive assignments. Record the
next action, verified result, open acceptance and unresolved decisions in that
owner. Resume from the [current work record](Docs/Guides/GUIDE-work-and-evidence-navigation.md)
and recheck its PRs and revisions before changing direction.

Before editing, reviewing or merging, fetch origin/main and check overlapping
PRs and shared resources. Start an isolated branch from fetched main and keep
local main unchecked out. Plan reviewable slices with their boundaries,
dependencies, merge order and checks before nontrivial work.

Deliver one coherent outcome per PR with its required tests, migrations and
documentation. Verify, inspect the cumulative diff, commit, push and open the PR.
Unless the user narrows the assignment, merge by expected head SHA once
dependencies, review and required checks clear. Re-anchor after merge and
settle superseded PRs while preserving unique evidence.

For shipped product changes, follow the [deployment runbook](Docs/Runbooks/RUNBOOK-buddy-production-deployment.md)
and verify the requested workflow live while signed in. Routine cutover is
authorized. During a release hold, continue unaffected authorized work.

Backward compatibility is opt-in for internal APIs, schemas and stored formats.
Preserve saved user data and use forward recovery when an older image cannot
read current state. Keep required backup, recovery and correctness checks.

## Buddy tool behavior

Favor action when mistakes are easy to reverse. A clear current instruction
authorizes the requested operation. Use admitted conversation, GM corrections
and verified records to supply its details. Let Buddy choose editable defaults,
show the result and offer correction or Undo. Avoid making the GM repeat
known details or approve routine saves.

### Resolve tool arguments from typed data

After Domain → Action selects a tool, bind its arguments through a typed
contract. Reuse structured selections, receipts and verified data directly.
For meaning expressed in prose, resolve the fields against the current request
and relevant admitted conversation, including corrections and follow-ups.
Do not extract intent, names, roles, direction or destinations with regex,
keyword lists, punctuation tests or sentence templates. Never run a second
intent classifier in validation. Missing fields stay unresolved or use a
documented editable default. Never silently change tools or save half a request.

Models resolve meaning into typed arguments. Buddy executes the operation.
Keep authorized lookup, filtering, matching, counting, sorting, identity checks
and effects in application code. Give the writer verified results, scope and
gaps. Never send an entire catalog for the model to search or count. An
explicit enumeration may return the requested list. Semantic disambiguation
may use relevant candidates. Test the provider input with unrelated records
present and verify they stay out of the request.

Validate the resulting data independently. Keep permission, identity, source,
revision and effect checks. Pattern matching is appropriate for formal syntax
and literal evidence checks. A typed wrapper around a prose parser fails review.
For new or changed bindings, update the argument inventory in
`tests/test_jev_retrieval_contract.py` and test equivalent phrasings, a
contextual follow-up and a contrasting request through the actual binding.
Review the [migration audit](Docs/Reports/REPORT-typed-arguments.md) when
touching a legacy path. Do not extend legacy exceptions.

### Name model actions precisely

Use verb + scope + object for model-facing actions. Prefer explicit names over
brevity when nearby actions could be confused. Describe the data searched,
what the operation returns and which questions require a different tool.
Keep menu labels, instructions, schemas and response validation consistent.
Test the actual wire and replay prior versions with their original names.
See the [Remember naming contract](Docs/Design/DESIGN-jev-first-pi.md#model-facing-action-names).

### Select evidence by reference

For every tool, let the model select evidence by typed local ID. Buddy derives
the source, exact quotation and location from the authorized revision shown
to that call. Never require the model to transcribe a quote or pair it with
a separate source guess. Reject unknown IDs. Keep authored claims distinct
from literal excerpts and retain historical readers for saved records.

### Retrieve the smallest useful evidence

Discovery establishes relevance. Document type establishes authority. Neither
justifies forwarding a whole page. For ordinary questions, send only coherent
supporting passages with their qualifiers. Never substitute a whole source
for missing support. A whole-document task requires explicit user scope or
a demonstrated need recorded in the trace. Follow the stricter
[recap passage rules](Docs/Design/DECISION-action-and-retrieval.md#retrieve-passages-never-whole-recaps).
Apply this to saved pages, indexed and Graph evidence, direct references,
tool results, review calls, writer inputs and citation schemas. Verify actual
provider requests in a populated World. Report evidence precision, tokens,
latency and cost. Unnecessary expansion is a regression even on a correct answer.

### Limits and interruptions

Do not impose token or turn caps without demonstrated need. This includes
history windows, output budgets and equivalent silent truncation by character
count. Apply the same test to inherited limits. Document the measured failure
or verified external constraint, alternatives, smallest effective restriction
and impact on task completion, latency and cost. Keep pagination independent
of what the agent can use. See the [audit](Docs/Reports/REPORT-reversible-tool-audit.md).

Before adding a blocking check, identify the concrete harm, how recovery
works and the evidence or invariant that warrants the interruption. Compare
the cost of correction with the cost of blocking a valid request. Test both.
Preserve access, World and target identity, unsaved work, explicit previews
and irreversible-action protections. See the [conversation decision](Docs/Design/DESIGN-unified-world-conversation.md#reversible-work).
This principle governs Buddy’s product behavior. It grants no additional
operator or repository permissions.

## Review and verification

Prove the changed behavior and failure cases at their owning boundary. Select
[focused checks](Docs/Guides/GUIDE-development-verification.md) and use only
owned disposable test data. Run full backend contracts, frontend suites and
project suites only in hosted qualification. Preserve branch protections and the
[hosted CI rollback gate](Docs/Guides/GUIDE-development-verification.md#hosted-ci-rollback).

Use the browser for in-app checks on local and hosted Buddy. Start from the
normal user entry point and verify the rendered outcome. For chat and dogfood,
follow the [test conversation and cleanup rules](Docs/Guides/GUIDE-development-verification.md#buddy-test-conversations).

For executable changes, spawn an independent Codex review subagent on the exact
cumulative head against the target branch. Ask for actionable defects and
missing boundary coverage with file and line references. Resolve findings,
repeat review after material changes, and record the result. Documentation and
policy permit self-review. Follow the
[blind review procedure](evals/AGENTS.md#independent-assessments) when applicable.

## Domain contracts

- The [World runtime ownership contract](Docs/Design/DESIGN-pi-execution-ownership.md#world-runtime-contract)
  governs conversation extensions, experiments and production boundaries.
  Read it before changing those paths and flag conflicting implementation.

- For conversation, surfaces, routing, access, recovery or tools, follow
  [conversation admission and runtime verification](Docs/Guides/GUIDE-agent-context-and-runtime.md#conversation-admission).
- For UI work, follow the [frontend instructions](apps/live-control-ui/AGENTS.md).
- For model inputs, prompts, tools, retrieval, action selection or structured
  output, use the [runtime guide](Docs/Guides/GUIDE-agent-context-and-runtime.md).
- For evaluations, follow [evaluation instructions](evals/AGENTS.md). Keep gold
  and evaluator inputs isolated and test generalization on unseen cases.

## Model prompt context boundary

Keep host metadata out of serialized model inputs, including tool results.
Resolve model-facing aliases on the host. Follow the
[shared prompt policy](https://github.com/Drakosfire/DungeonOverMind/blob/main/Docs/Guides/GUIDE-model-prompt-context-boundary.md)
and [provider input boundaries](Docs/Guides/GUIDE-agent-context-and-runtime.md#provider-inputs-and-benchmark-routing).
Before research implementation, benchmarking or inference, use the
[shared research preflight](https://github.com/Drakosfire/DungeonOverMind/blob/main/Research/preflight/README.md).

## Open-source publication

Assigned work may be committed, pushed and published to DungeonMindBuddy,
DungeonOverMind and RulesIngestion under the user's standing authorization for
project-owned code, documentation, research and evaluation artifacts, including
aggregate findings from private evidence. Exclude credentials, personal data,
private material and third-party material without redistribution rights. Preserve
blind evaluation, explicit holds, and each repository's review and merge rules.

## Reporting

Report the smallest result that preserves evidence, caveats and blockers.
Distinguish implementation, verification, merge and deployment. Answer one-shot
questions once and continue from the latest verified state.

## Retrieval performance is a correctness requirement

Keep ordered groups batched through storage. Do not open one transaction per
entity when a batch reader exists. Reuse verified immutable facts and wire
digests while checking current permissions, dependencies, withdrawals and
release authority on every read. Never cache an access decision.

For reader replacements and storage migrations, demonstrate matching evidence
and performance on the same populated corpus before retiring the previous
reader. Exercise deterministic work counts in CI. Measure retrieval separately
with model calls disabled and report median, p95 and change from the accepted
baseline. Investigate regressions instead of silently resetting the baseline.

See [the Graph performance contract](Docs/Design/DECISION-action-and-retrieval.md#graph-discovery-performance-contract).
