# Agent operating policy

DungeonMindBuddy owns Buddy product/runtime behavior. This file is the repository's
agent policy; slice-specific authority lives in a durable pinned handoff. Legacy
`.cursor` rules and skills are not required reading or additional policy gates.
When consulting historical process material, apply this policy and explicit user
instructions rather than conflicting legacy requirements.

## Start here

Use the [documentation index](Docs/README.md) to find the owning contract.
Read the active handoff before implementing, and use the verification standard
below for the affected boundary. The [lab guide](evals/README.md) points to
experimental runners and their inputs.

## Ecosystem execution core — overmind-agent-core-v1

These rules are intentionally shared across active DungeonMind ecosystem repositories. Repository-specific law may add constraints, but it must not weaken this core.

1. **Re-anchor before action.** Fetch the current remote default branch and inspect relevant open PRs/active work before editing, reviewing, or merging. Chat history, stale handoffs, and local `main` are not current authority.
2. **Respect ownership boundaries.** Cross-repository architecture and sequencing belong in DungeonOverMind; runtime/product implementation belongs in the repository that owns the capability. When a change crosses owners, name the contract.
3. **Handoffs are portable bounded contracts.** A handoff may live on `main`, a branch, a PR, or another durable pinned ref/location. Its location alone neither activates nor invalidates it. Execution authority comes from explicit authorization/status, a pinned authority/ref, and bounded scope/write ownership. Do not require a handoff to be merged to `main` unless the specific workstream explicitly makes that a gate.
4. **Finish authorized implementation work all the way to a PR.** Once implementation is authorized, ordinary completion includes: implement → test/verify → inspect the cumulative diff → commit intended changes → push the branch → open or update the assigned PR. If no PR exists, open it. Do not stop with intended work only local, uncommitted, or unpushed and wait for another prompt to commit/push/open the PR.
5. **Merge follows the repository process.** Buddy grants standing merge authority for qualifying PRs within an authorized assignment. Follow the gates in [Scoped merge authority](#scoped-merge-authority).
6. **Use isolated Git lanes.** Do not develop on local `main`. Use a branch/worktree or equivalent isolated checkout, and treat file/runtime/state collisions as coordination problems rather than relying on Git conflicts.
7. **Keep slices bounded.** One implementation slice should deliver one independently useful capability. A second capability, new durable/public contract, or unplanned extra PR is a stop/split signal unless explicitly authorized.
8. **Verify at the owning boundary.** Review the exact cumulative base→head diff and prove behavior at the layer that owns the invariant. A green helper test is not evidence for a boundary it does not exercise.
9. **Settle after merge.** Re-anchor, synchronize mutable authority that now became stale, and prune superseded process/transition scaffolding. Git history is the default archive; preserve a separate archive copy only when it carries unique durable evidence.

## Scoped merge authority

Agents may merge a Buddy PR within their authorized assignment without
requesting per-PR confirmation. Before merging, confirm that:

- The cumulative diff, target branch, and dependency order stay within the
  assignment, and any required predecessor has landed.
- Required checks pass on the exact current head SHA, and actionable findings
  and applicable acceptance gates are resolved. For code changes, independent
  review must also approve that head. If the head changes, re-establish the
  applicable review and check evidence.
- The user or handoff has placed no applicable hold, reserved the merge for
  another owner, or required separate acceptance. Existing GitHub branch
  protections and required checks apply in full.

Merge using the expected head SHA and verify the resulting merge. If a gate
fails, report the specific blocker and continue work within the assignment.
Standing authority covers the merge itself. Deployment, production access,
and other actions follow their own authorization and delivery gates.

## Handoff and lane authority

The designer or owner named in the bounded assignment authors or adopts its handoff before dispatch. Responsibilities derive from that assignment, not a standing Steward role. This wording grants no additional merge, runtime, provider, or model authority. An implementation worker consumes the pinned authority; it may redesign or activate it only when explicitly assigned that design work.

- `BLOCKED` records a concrete design with unresolved gates. It grants no write
  lease and does not allocate an implementation lane.
- `ACTIVE` means the slice is authorized to start, not ready to merge. Record
  explicit authorization, a durable pinned assignment, the bounded write set,
  and any actual start prerequisite. If there is no prerequisite, work may start;
  do not wait for evidence the work itself is meant to produce.
- Record how the slice will be verified at the owning boundary. Collect results
  during implementation and require the applicable evidence and approvals at
  review, merge, or delivery. Only a named prerequisite (such as an unmerged
  dependency or an unresolved write/runtime collision) can block start.
- Reuse an existing pinned handoff or assignment if it already records the
  scope and ownership. Routine, explicitly authorized, single-PR work may use
  a short pinned brief; no separate handoff PR or full template is required.
- The ACTIVE allowlist is an exclusive expected write lease. Other lanes may
  read those paths but must not edit them without an explicit transfer or split.
- For a product slice, name the ordinary user action and visible result. Connect
  the smallest safe path through the real app entry point early. Add supporting
  infrastructure when a concrete boundary or failure case requires it. If that
  prerequisite grows before the app path works, checkpoint the scope and
  deliver the smallest independently useful outcome the user authorized.
  Helper evidence does not complete a product slice.
- Before activation, critique the invariant and its failure cases. Re-anchor when
  gates change; record newly knowable facts without silently changing the mission.
- A lane names its branch/base, isolated checkout, handoff, write set and relevant
  ports, services, databases, output directories and external state.
- Inspect open PRs and active leases before dispatch. Shared routing, registries,
  lockfiles, root configuration, schemas and sequencing documents are collision
  hotspots. Split, serialize or explicitly transfer overlapping ownership.
- If required paths or contracts exceed the lease, return to the named owner before
  editing. Git conflicts are not an ownership protocol.

Use **serial** unless explicitly choosing another topology. Record the exact
parent/order for stacked work or the concurrent lanes checked for parallel work:

- **serial** (default): one open implementation PR in the workstream. A successor
  may be pinned as BLOCKED; it is not dispatched until its recorded gates resolve.
- **stacked**: name the exact unmerged parent/head and merge/rebase order.
- **parallel-independent**: no unmerged behavioral dependency and safe, explicit
  write/runtime ownership; name the concurrent lanes checked.

A newly discovered capability does not authorize another PR. Fix an in-scope defect in the current
PR; otherwise the named owner decides whether to amend the slice, split it or change
its topology. Preserve useful work and evidence when superseding a lane.

## Git and checkout safety

Start every new project and fresh worktree from `main`. For a new repository,
create `main` and commit the project instructions there before creating feature
branches. For an existing repository, fetch `origin/main`, read its current
`AGENTS.md`, and branch from that fetched revision. Never develop on or leave
local `main` checked out:

```bash
git fetch origin main
git switch -c codex/<slice> origin/main
# Or allocate a separate checkout:
git worktree add -b codex/<slice> <path> origin/main
```

Use release revisions for release verification and recovery. A release-only fix
requires an explicit assignment scoped to that fix. Bring the fix back to
`main` before starting follow-on development.

If this checkout is on `main`, fetch and detach at `origin/main`. Before finishing,
`git branch --show-current` must not report `main`. Do not remove a checkout used
by an active task or runtime. Coordinate ownership and verify its replacement
before pruning it. Separate checkouts do not isolate ports or databases.

## Generalizable solutions

Write objectives so success means solving a class of problems across TTRPG
corpora and Buddy workflows. Use shared logic and derive corpus-specific
knowledge from source material. Never add hand-written rules, lookup lists,
overrides, or branches tailored to an individual corpus, question, workflow,
or benchmark miss to make a goal pass.

Use hand-authored gold evidence and fixtures for evaluation only. Verify
generalization on unseen cases and, where relevant to the claim, across
corpora and workflows. State the limits of the evidence.

## Review and verification

Review the cumulative base→head diff. For changes limited to documentation,
benchmark records, or agent policy, the author may self-review. Check consistency
and affected links. Executable changes, including scripts, schemas, migrations,
and runtime or workflow configuration, require independent review of the exact
head and verification at the boundary that owns the behavior. Preserve required
human acceptance and branch protections.

For benchmark comparisons, fix the baseline workflow, cases, scoring, and
resource limits. Vary the factor under test. Use the integrated workflow for
end-to-end claims and label isolated measurements as diagnostics.

When an authorized benchmark requires blind review, use a fresh reviewer with
only the frozen questions, permitted sources, and citation instructions. Record
their rulings and citations before revealing the answer key or scoring retrieval.
The assignment authorizes this step. Honor user holds and named reviewers.

One complete formal judgment against one distinct head SHA is one review cycle.
Fix commits, comments and CI reruns alone are not new cycles. Request another
review for a material code, evidence or authority change; avoid status-only
commits and repeated unchanged HOLD loops. Review count is learning telemetry,
not a target or a reason to stop before correctness.

`scripts/review_external_pr.py` is optional transport tooling. Inspect the chosen
subcommand before use: helpers may stash edits, switch checkouts or update local
`main`. Do not use helper behavior that conflicts with isolation, ownership or
merge authority. Direct Git/GitHub tools are valid when they preserve these rules.
The pinned ACTIVE handoff and cumulative change are the review contract; the PR
body is its transport summary.

## Local verification standard and hosted pause

Use focused local verification. The long Hosted validation and World ownership
workflows remain manually dispatchable. Short regression and security checks
remain automatic. Required GitHub checks and branch protections still apply.

Before running or delegating a check, identify the changed behavior, its failure
cases, and the smallest checks that establish both at the owning boundary. Use
the owning locked environment and an isolated exact-SHA checkout when required.
Run product tests for documentation changes only to resolve a specific behavior
question. Record revision, commands, environment, coverage, failures, and limits.

Handoffs, skills, and reviewer requests can identify what needs proof. Local
suite limits apply to every invocation. Inspect wrapper selection first. Use
a narrower entry point or record the gap if a wrapper selects prohibited tests.
Stop any prohibited run and record it as incomplete. Repeat checks only to
resolve a material gap in source, coverage, isolation, or credibility.

Do not run an entire named backend contract, a full frontend hosted or discovered
suite, or a blanket full-project test run for local agent verification. Membership
of a focused test in a broad contract is not a reason to run the contract. Preserve
required auth, principal, CAS, rollback, history and graph draft-loss protections
with focused checks when affected. Do not delete or disable tests to make checks
pass. If separate full-suite evidence is required for release, record it as
missing; focused checks do not satisfy it and no gate is bypassed or claimed green.

Honor `/tmp/dungeonmind-frontend-verification-<uid>.lock` for focused local
frontend tools. For browser, build, or database checks needing substantial scratch,
verify the Projects filesystem before allocating a task directory. Use
`mktemp -d "$HOME/Projects/.codex/buddy-check.XXXXXX"` and keep that task's scratch
and caches there. Before allocating substantial storage, identify its owner, purpose,
expected size, and cleanup point. Remove disposable outputs, dependency installs,
caches, and task directories when their work ends, including after failed or
abandoned work. Close owned processes, database connections, and mounts first;
verify identity and active use before deleting. After interruption, recover and
clean only allocations whose ownership and inactivity can be established.

Retain evidence only while it has a concrete current use. Record its owner, reason,
and expiry or review event in the handoff; keep compact results where they prove
the required boundary. At that event, remove it unless a current use justifies a
new bounded retention period. Do not create an archive merely to avoid deciding.
Git history is the default for committed work. Preserve active work, live data,
necessary recovery material, and material the user explicitly asked to keep.
Report unresolved ownership or cleanup failures instead of silently retaining them.
An exact-head check establishes only the revision tested.
For evidence carried into a serving revision, follow [Delivery and deployment](#delivery-and-deployment).
Record incomplete, stale, and failed checks accurately.

For local foreground pytest work, when installed, use
`"$HOME/.local/libexec/run_managed_test.py" -- <pytest command>` so the user
timer can stop that exact worker if Codex records an interruption. Use it only
when pytest descendants should not survive the shell call. The timer does not
clean files, databases, unmanaged tests, or workers that ignore SIGTERM. If the
wrapper is unavailable or a test intentionally outlives its shell, supervise
and verify its teardown explicitly. See the [interrupted-worker guide](https://github.com/Drakosfire/DungeonOverMind/blob/main/scripts/README.md#interrupted-codex-test-workers).

Database checks use one explicitly owned disposable App clone per workstream,
reused across serial cases and retries. Prepare/reset fixture state between cases;
close workers and connections before final exact-clone teardown after acceptance
or abandonment. Use the existing read-only Core snapshot where required. Never
use operator/live data or providers, allocate per-case App clones, or run full
contents scans merely to inventory an exclusively owned benchmark database.
Record database isolation, cleanup, and exit status with the verification evidence.
Treat missing release qualification as a blocker for the gate that requires it.
Report hosted check status separately from local results. Changes to the paused
workflows follow the [CI rollback procedure](Docs/Plans/HANDOFF-CI-local-verification-standard.md)
and require an explicit reviewed rollback decision. Preserve branch protections.

## Delivery and deployment

**Production delivery is the completion condition.** When the assignment is
to fix or deliver behavior in production Buddy, finish when the reviewed fix
is live and the requested workflow passes in the production app. Verify the
ordinary user action while signed in when the workflow requires a session.
Merge, image publication, staging, and readiness are milestones. Keep the
assignment open until the live behavior passes. If a gate prevents deployment
or verification, report what remains and the specific blocker. Honor any
explicitly narrower assignment, such as review, merge only, or staging only.

**Name the gate.** State whether a blocker affects implementation, merge,
staging, activation, or product acceptance. Record the affected behavior or
risk, the missing evidence or operator action, and its owner. Continue
authorized work outside that gate. An inherited failure, historical HOLD, or
unfinished platform qualification blocks a delivery only when it affects the
candidate or an applicable gate explicitly requires that evidence.

**Use the routine path for reversible image updates.** Follow the approved
deployment path. Verify the current serving parent, the exact candidate source
and image, and a compatible rollback. Check readiness and smoke the changed
user workflow where applicable. Use the relevant first-deployment or change
procedure when the release affects schemas or persisted data, permissions,
networking, proxy configuration, or recovery compatibility. Preserve applicable
release, security, and operator gates. Keep local verification focused as
specified above.

**Reuse evidence on serving ports.** Compare the reviewed change and serving
candidate for the behavior being carried over. Reuse evidence when the
relevant code, configuration, schema, and runtime assumptions still match.
Check the differences that can affect behavior and record both source and
serving revisions. Verify the actual live release separately.

**Carry authorization through delivery.** An instruction to fix production
Buddy and verify it in the live app authorizes routine cutover for that bounded
change. Record the reviewed candidate revision, immutable image pins, and
compatible rollback pins, then proceed through the approved deployment path
as soon as its gates pass. Building a new candidate within the same authorized
scope does not require asking the operator to approve its SHA separately.
Honor explicit holds and candidate-specific restrictions. Seek a new decision
when the target, scope, data impact, or recovery plan changes materially.
When the workflow requires an operator-controlled step, prepare the exact
candidate and evidence and identify the action the operator must take.
Report the milestones reached and the result of production verification.

## State settlement and documentation

Name mutable authority documents that need to record the completed predecessor
in the consuming implementation handoff's write lease. Include that truthful,
backward-looking sync in the implementation PR when already knowable. Never
pre-mark the in-flight slice complete, invent its merge SHA/review count or claim
an unfinished successor is done.

Facts learned after merge normally travel with the next dependent implementation.
If no suitable successor exists or delay would leave authority materially
misleading, the owner named in the assignment performs a guarded state sync after re-anchoring. Keep the whole sync
coherent before dependent dispatch. Stable architecture/reference documents
change only when their claims change.

Routine status bookkeeping does not need a separate PR. Explicitly requested
policy changes and design/architecture artifacts explicitly requested in the assignment may have
focused review PRs. `DOCUMENTS` is retired as a generic standalone flow.
Handoffs use `HANDOFF-<FLOW>-<short-slug>.md`; PR titles use `<FLOW>: <capability>`.
FLOW names the owning workstream, not a fixed enum. PR numbers are transport
metadata, not naming authority. Git history is the default archive.

## Agent action catalog

The [Buddy action catalog](evals/plan-authoring-benchmark.md#action-catalog)
is the canonical inventory of actions Buddy can choose, actions the operator
can complete through Buddy, and requested capabilities. Other READMEs,
handoffs and benchmark documents link to this inventory.

Before changing an action, its routing, or its review, confirmation or
recovery boundary, check the catalog. The owning lane must update the
affected entry in the same PR when an action is added, changed, removed,
or its evidence status changes. Record the surface and action owner, the
strongest verified boundary and its evidence link, and any remaining gap.
Distinguish ordinary agent turns, operator actions, component tests, and
requested behavior. A shipped route or passing component test alone does
not establish ordinary workflow proof.

When a change affects which action Buddy should choose or when it may act,
use the [benchmark catalog](evals/README.md) to identify the owning benchmark
and update its coverage in the same PR. Use its fixture and scoring rules for
the selected cases and apply the local verification scope above. Apply the state-settlement rule
above when new evidence arrives after merge.

## Reporting

Use the fewest output tokens that convey the result accurately and completely.
Include evidence, caveats, and blockers that affect the user's decision. Answer
one-shot questions once. On continuation, resume from the latest verified state
and report material changes, required user action, or completion. Otherwise
continue the authorized work or poll the running task.

## Efficient investigation

Use focused symbol/route search and small context packs when available; otherwise
use `rg` and targeted reads. Keep Git, search, test, and log output focused.
Preserve failures, stack traces, compiler and migration errors, and
destructive-command risks.
Fetch and compare exact remote refs when state matters. Obtain explicit approval
for destructive actions unless already authorized by the user.

## Standing model-call authority

Agents may run paid model calls for any authorized task, experiment, control, or
retry without per-call approval. TypeSafe Jev and Buddy’s configured OpenAI
writer may receive the request and the Elderwyld context Buddy selects. Keep the
writer off for retrieval benchmarks, Gold and evaluator notes local, and
benchmark data isolated. Record provider usage and available costs. This
authority stands until the user changes it.

## Model prompt context boundary

Host-side metadata is not context and must never be sent in product model prompts.
Follow the [ecosystem prompt policy](https://github.com/Drakosfire/DungeonOverMind/blob/main/Docs/Guides/GUIDE-model-prompt-context-boundary.md).
Keep identifiers, hashes, receipts, execution bindings, accounting/capacity policy
and telemetry in their existing host owners, outside model-visible input. Preserve
meaningful task/evidence context, user constraints and all host checks. Use local
aliases when models must select or cite items; the host resolves exact identities.
Audit final serialized requests, including nested state and tool results. Do not
replace this boundary with regex scrubbing, another prompt channel or a new
provenance authority.
