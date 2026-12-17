# Bounded benchmark database allocation

**ACTIVE.** The operator's storage goal authorizes an isolated implementation
on `codex/five-database-allocator` from `ea7cd997fa55cc9e7140b98dc73e318ad67308e5`.
This slice owns the new bounded allocator, its focused tests and this handoff.
It is parallel-independent of #5248 and #5255. The parked #5250 retains its
lease on `evals/buddy_benchmark/workflow.py`; this slice does not edit it.

The allocator must serialize admission across every configured benchmark
cluster, count all non-system databases including disabled databases and
refuse allocation above five. A missing or identity-mismatched cluster must
fail closed. A claimed database needs an exact, durable owner receipt before
creation and recoverable teardown after process interruption. Tests must prove
concurrent admissions, refusal, exact cleanup and interrupted ownership at
real PostgreSQL boundaries. Configuration and admin credentials remain on
the host; no benchmark worker or model prompt receives them.

The implementation must address the independent design review: a host file
lock alone cannot fence a PostgreSQL backend still completing a create after
its allocator dies. Hold PostgreSQL session advisory locks in a consistent
order across the registered clusters, including the create session; durably
record the reserved identity before issuing DDL and fail closed on uncertain
creation. Cluster identity must account for copied physical clusters, not
only PostgreSQL's system identifier. Recovery must establish that the whole
worker scope is gone and prevent reconnection before exact-identity teardown;
an idle-session snapshot by itself is insufficient. The supervisor performing
that check cannot be inside the worker scope it waits to empty.

This slice alone cannot establish a global cap while older callers retain
database-creation credentials. A dependent integration must move every
benchmark caller to the allocator and restricted worker identities, including
the parked workflow's owner when its lease is available. Do not change the
live evaluator, revoke an active role, or claim the cap is enforced until that
integration, review and runtime verification are complete.
