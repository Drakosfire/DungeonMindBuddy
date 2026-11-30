# Share Build selected source acquisition

ACTIVE under #5188. Serial after #5193, base `09c453393eb9`, branch
`codex/retrieval-share-build-source-outcomes`. This slice joins the production
Build direct-document and section paths to the existing shared acquisition
loop. It reuses the same readers, grants, grouped outcomes, and stored records
that Plan and Play use. Current Build App access still gates both the grant
and settlement; current Core access still gates the actual read. Search,
Graph acquisition, pending turn retirement, intent, and ranking are separate.

Write set: this handoff, `corpus_source_navigation.py`, conversation
`service.py` and the existing Build source checkpoint and owner tests. Check actual
App lock release, exact citation reopen, stale claims, and interrupted
observation replay in the isolated evaluator. No live or primary writes.
