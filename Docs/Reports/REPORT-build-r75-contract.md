# Build progress v1

The Build coordinator owns the receipt interface and paired fixtures in
test_build_ingestion_r0 and documentProgress.test. Recheck both consumers
before integration. The optimization track owns the dispatch wake path and
receipt cadence. The reading track owns the optional reader, passage lookup
and rendering. Neither changes the request identity or publication rule.

A successful authorized document-receipts GET provides a full snapshot.
Only requested work gets progress v1. Scope to the current World, page,
acknowledged revision, digest and operation. Receipt reads already fence
subject, binding and campaign. Use the newest request only, drop state on
access change or a conflicting revision and retain last known data as stale
only on transient failures. Reconnect by fetching the full snapshot. A
request alias can recover the same operation. Never issue a new POST from
a status read. Earlier revisions remain history.

Use scheduled_at for elapsed work since durable scheduling, independent of
polling, reload or lease recovery. Stop at completed_at. This is distinct
from the browser click clock in the replay, which includes the final save.
An interrupted or unconfirmed job has no reliable live clock. Absence of
a v1 clock is unknown. Do not invent an elapsed value or percentage.

The server lease and operation establish queued, reading and publishing.
Only finished, nonrefreshing, reviewable work with a completion timestamp
and a completed or partial outcome is settled. Publication and current
Graph support remain separate. Use the original receipt for failure details.
The earliest safe source inspection is an authorized reviewable run, which
can precede publication. Resolve exact run, artifact, campaign, session,
page and digest again on the server. Use verified source intervals only.
A fast worker can skip intermediate observations. Preserve the same final
evidence access. Operator traces and internal identifiers stay out of UI.

The packaged replay on the prior slice also recovered a dropped reservation
response with one run and seven calls. Acceptance took 127 ms and completion
10.727 s. A separate untimed control at the same queue position took 10.731 s
with the same dispositions. A single pair cannot establish timer overhead.
