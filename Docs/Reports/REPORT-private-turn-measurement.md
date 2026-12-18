# Offline turn measurements, version 1

The trusted offline test host creates a fresh object capability and enters
`private_measurement.measure(owner, operation, turn, scope)` around one turn.
Supply the actual operation and turn identifiers and a canonical fingerprint
of principal, binding, revision, policy, epoch and cutoff from the fixture.
There is no API, server switch, environment flag or storage migration.
Do not install this context on a shared server or expose the capability.
An independent task without context propagation contributes no observations.

Read the returned snapshot function with the same capability before exit.
The first value marks an incomplete observation. Discard incomplete results.
The second contains immutable rows ordered by sequence, with elapsed
nanoseconds, lane, event and payload. Caller-retained copies require private
handling. Exit clears live rows, revokes access and destroys the HMAC key,
including for inherited contexts. Use no window to disable collection.

| Event | Meaning |
|---|---|
| turn | Operation, turn and scope tags under a new per-window key |
| begin, end, interrupted | Nested synchronous owner boundaries |
| queue, phase | Tagged claim wait or existing phase and duration in ns |
| offer | Query, World and revision tags, ordered assertions and statements |
| grant | Query and grant tags, family and ordered selected IDs after checks |
| joint, bounded | Required supports and individual bounded results |
| reservation | Source revision tag, proof tag, decision and before/after pairs of transfer charged and unique coverage bytes |
| refusal, restored | Observed reservation guard or recovered coverage. A refusal cannot prove integrity |
| cache_candidate, reuse, verified | Cache nomination, reuse and verified opens are distinct. The lane and event prefix identify the path |
| delivery | Grant, returned groups and unavailable IDs after final checks |
| commit | Command, turn, attempt and event links after the owner returns |
| writer_packet | Provider attempt, authorized request bytes fingerprint and ordered read references |
| clauses | Producing attempt, segment count and grouped citation bindings for native completions. Older citation maps retain ordered evidence and source references |
| usage, billing | Existing per-call observations and aggregate estimates. Repeated projections may refer to the same call. Never sum across replay. Missing amounts stay unknown |

All identity fields use scoped HMAC tags. No body, query text, prompt,
raw error, secret, source label or answer is exported. Existing public and
durable trace schemas remain unchanged. Charged bytes measure reservations,
not operating-system I/O. A cache candidate alone proves no delivery.

After the workload, map approved reference IDs with
`snapshot(owner, references=ids)`. Pass the complete snapshot, observed
query tag, family and mapped references to `first_losses`. Each expected
occurrence retains its position and all observed attempts. Absent offers,
missing grants, unavailable reads and interrupted attempts are distinct.
An ambiguous offer cannot be scored. Never feed this result into routing.

Run tests/test_private_measurement.py with an owned disposable App fixture
and built Pi worker. Compare ordered requests and results under disabled,
enabled and faulting collection. Stop on drift, disclosure, duplicate work
or unresolved coverage. No live capture or deployment follows.
