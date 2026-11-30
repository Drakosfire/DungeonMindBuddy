# Committed source-body I/O outside App locks

ACTIVE under the thread goal implementing the shared action and retrieval
decision (#5188). Serial after #5191, base `c863d1581ae0`, branch
`codex/retrieval-unlock-committed-source-body` in the shared selected-read checkout.

The existing selected corpus body group commits its grants before I/O. On the
committed path, run the existing Core materializer without holding the App row
or claim-renewal lock. Pass detached authority, member and immutable text to
the current observation owner, which revalidates the group and commits its
ordered observations. Reuse the existing event shapes and claim, authorization,
replay and exact excerpt checks. Pending Build still uses its current
materialization until caller migration. Discovery, direct document reads and
other source families have separate acquisitions.

Write set: this handoff, `corpus_source_navigation.py`, `native_reads.py`,
`agent_conversation/service.py`, `test_agent_native_corpus_sources.py`, and
`tests/application_state/test_native_corpus_sources.py`.

Verify at the ordinary Plan route that the grant is durable and an independent
App connection can lock the turn row while the Core reader runs. Verify exact
writer evidence and citation reopening, stale outcome and source substitution
rejection, atomic failure, and retained-grant recovery. Use the isolated App
evaluator on 32769, synthetic transports and pinned Core dependencies. No primary
writes, live calls or serving changes in this slice.
