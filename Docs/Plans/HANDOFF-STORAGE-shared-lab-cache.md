# Shared uv cache for Buddy lab runs

**ACTIVE.** The user's storage-prevention assignment authorizes this serial
slice on `codex/shared-lab-uv-cache`, based on `ea7cd997fa55cc9e7140b98dc73e318ad67308e5`.
It owns `scripts/run_local_lab.sh`, its existing focused tests,
`evals/README.md`, and this brief. PR #5256 is an independent database
admission prerequisite; #2308 owns separate candidate-lifecycle files.

An ordinary lab run uses the Projects-local shared uv package cache while
retaining its existing task-specific environment and scratch paths. Prove
the shared cache is identical across task slugs, existing task scratch and
environment paths still support resume, low-space and path checks fail before
allocation, and concurrent uv operations can use the cache without corrupting
it. Verify with focused tests and a small real-uv concurrent exercise.

This slice does not claim to pool environments, clean abandoned tasks, enforce
quotas, cover callers outside this launcher, or enforce the database cap.
Those outcomes remain part of the user's assignment and require separate
owning-boundary implementation and verification.
