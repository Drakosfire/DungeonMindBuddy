# RETRIEVAL: Reuse the validated Build source settlement

ACTIVE under the [shared retrieval decision](../Design/DECISION-action-and-retrieval.md).
Serial successor to #5210 at Buddy base `d295f3c9def6`. Branch
`codex/retrieval-reuse-pending-settlement` in the shared retrieval checkout.
Write set is the pending Build owner, its native read and retrieval callers,
the recovery fixture, and this brief.

Use the source settlement already validated by the stored Turn codec when
admitting and navigating Build reads. Keep the stored Turn reconstruction,
unsettled rejection, lifecycle and grant fences, independent validation of
raw receipt/execution pairs, exact citations and existing event schemas.

Verify the ordinary Stafl packet and citations, materialization and access
failure, direct source identity, and recovered settled-batch stop using the
existing focused tests and one local disposable App fixture.
