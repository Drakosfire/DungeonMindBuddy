# Bounded assignment cycle

Use this guide when explicitly assigned responsibility for designing or reviewing
a bounded capability. [Repository policy](../../AGENTS.md) governs authorization
and delivery. The existing roadmap, issue, or PR owns scope and current state.

## 1. Re-anchor

Read the governing contract, the owning work record, current integration head,
and overlapping PRs. If current authority conflicts, reconcile the owning
records before dispatching dependent work. Establish what the predecessor actually delivered, the
invariant and failure cases for the next slice, and what remains unproven.
Historical evidence is useful when it answers a specific question. Assess its
revision and limits before relying on it.

Record the outcome, owner, expected write paths, runtime resources, verification,
prerequisites, open decisions, and next action in the existing owner. Mark a
blocked dependency there. A proposed or blocked slice carries no write lease.

## 2. Decompose candidate capabilities

Keep one coherent outcome and its tests, migrations, and documentation in a
reviewable PR. Check ordinary success, stale state, authorization, persistence,
retries and interference as applicable. If discovery changes the invariant,
introduces a separate contract, or materially changes the review burden,
checkpoint and split the work or resolve the boundary with its owner.

## 3. Plan lane allocation and PR topology before dispatch

### PR topology — default serial

Use one open implementation PR per workstream unless the assigned owner has
authorized a stack or parallel-independent delivery. Record each stack parent,
base, and merge/rebase order. If dependent PRs have already accumulated without
an authorized topology, stop dispatch and record a serial drain order with
the owner. Authorize a successor only after its predecessor
and state updates are verified.

### Safe parallelism

Check code paths, runtime and database ownership, dependencies, and existing
PRs and worktrees before dispatch. Confirm that one merge cannot silently
invalidate the other lane. Resolve an overlap by assigning a clear owner,
isolating resources, splitting scope, or serializing the changes.

### Mechanical preflight

Check the existing issue or PR, open PR file lists, worktrees, target revision,
and runtime leases. State unavailable or unverified evidence explicitly.
File overlap is evidence for review; the named owner decides substantive
compatibility and readiness.

## 4. Activate and dispatch

Start implementation after prerequisites and authorization are satisfied.
Identify the owning issue or PR, exact base, branch and worktree, expected
writes, resources, known conflicts, focused verification, and stop conditions.
Review any material scope or topology change with the owner before absorbing it.

## 7. Review by invariant, not file order

Inspect the cumulative change at the exact head against its target branch.
Keep author-local checks, independently rerun checks, CI, and browser evidence
distinct. Require each finding to name the affected behavior, owning boundary,
and specific fix or evidence. Revisit prior findings on a later head and
repeat review after material changes.

## 10. Merge and close the cycle

When dependencies, exact-head review, and required checks clear, merge using
the repo policy. Re-read the new integration head, synchronize the owning
roadmap, issue or PR, and check remaining lanes before starting dependent work.
Use the existing owner to keep an accepted result and its limits, any outstanding
acceptance condition, and the next action. A merged change and live verification
are separate claims.
