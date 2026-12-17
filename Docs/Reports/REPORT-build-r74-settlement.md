# R7.4 · Completing a request with review holds

The mixed publication regression in test_build_ingestion_r0 reproduced the
old contract. A reviewable extraction published one item, rejected one and
held one. The publisher returned false on a hold. An unchanged Graph and
source epoch made the next lease return false again. The reader skipped the
transaction that finishes the operation and timestamps the work. The
receipt therefore requested another refresh even though its decisions were
ready. Build showed Checking… ahead of the partial outcome.

For a deliberate request, a durable review decision ends the machine's work
on that candidate. Review may remain open. Legacy automatic imports retain
their epoch-based retry policy. No schema migration or manual update is needed.

## Recovery and dry run

Use the existing authorized document receipt to identify one current requested
operation and run. Inspect the current revision, binding, lease, profile,
attempt, publication counts, Graph support and refresh flag. In a read-only
snapshot, use the exact retained preview's node, edge and source observation
keys and read_publication_candidates for that work ID and binding version.
The pure _review_ready predicate in automatic_markdown_publication.py tests
journal eligibility without writes. Run the mixed regression for an isolated
rehearsal. The predicate alone grants no permission to settle work.

Only the ordinary worker may settle a current job. It checks the lease,
ownership, revision and binding and reopens the retained extraction. The
completed journal path bypasses assessment and Graph publication. Missing
decisions, prepared packets, unknown holds and conflicting runs do not
qualify. Never force completion from elapsed time or a reviewable run alone.

Compare run ID, journal, counts and Graph head before and after recovery.
Expect one finished operation, no pending work and no further status polling.
The held evidence stays available. An interruption before completion must
recover on the next lease without a second provider call or Graph write.
