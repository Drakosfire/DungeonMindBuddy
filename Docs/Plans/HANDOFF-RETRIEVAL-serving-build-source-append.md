# Serving Build source append

Status: ACTIVE. The active shared retrieval goal authorizes the serving port.
This is a serial slice after the #5237 serving merge
`ebf542fa23a71a537d7c3b8b45fba56302669722`. The target branch is
`codex/conversation-image-8ab-base`. The isolated lane is
`codex/serving-build-source-append`.

An ordinary Build turn opens selected sources and continues from the same
admitted passages. The App owner can reuse its validated locked prefix when
appending a closed source batch suffix. Use the typed suffix from #5224 and the
existing PostgreSQL checkpoint in this release lineage. Historical pending reads
continue through their existing validation. Source readers, permissions,
claim checks, fenced replay, writer assembly, and SQL stay with their existing
owners.

This lane owns this handoff, `native_execution.py`, `service.py` in the
application state conversation package, and the focused case in
`tests/test_build_source_free_protocol.py`.

Compare full-codec and suffix validation, including malformed suffix and missing
grant. Check stale claim, changed prefix, revoked access, and partial repeat at
the service owner. When an evaluator slot becomes available, use one disposable
App clone and the ordinary Build selected-source fixture to confirm the same
writer bytes and exact citations across short and materially longer prefixes.
Measure lock and revalidation, suffix storage, and acknowledgement separately.
Exercise rollback and recovery at the App checkpoint. Require independent
exact-head review and local owning-boundary evidence before merge.
