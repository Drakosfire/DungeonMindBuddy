# RETRIEVAL: Reuse Plan writer work binding

ACTIVE under the [shared retrieval decision](../Design/DECISION-action-and-retrieval.md).
Serial successor to #5213 on Buddy `e5542721f5f7`. Branch
`codex/retrieval-reuse-plan-work-binding` in the shared retrieval checkout.
Write scope is the Plan writer work projection, its native writer caller, and
this brief.

Use the existing Plan work projection after the native writer verifies the
same receipt, execution and provenance. Keep strict standalone validation,
all exact source/work checks, writer authority, and historical packet codecs.
No prompt, decision, transaction or schema changes.

Use focused writer and placement tests to check exact admitted work,
checkpoint rollback and recovery, and rejection of altered bindings. Measure
the eliminated validation on retained Q05, Q06 and Q08 without provider IO.
