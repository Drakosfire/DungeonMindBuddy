# Commit Build source acquisition on the shared record

ACTIVE after #5223 at `dcd27428af69`. Serial on `codex/retrieval-commit-shared-build-sources` in the shared-selected-graph-reads checkout, under the [action and retrieval decision](../Design/DECISION-action-and-retrieval.md). Scope is the acquisition transaction, shared source/selection validators, Build's source preparation adapter, and existing focused acquisition tests. The receipt producer is a successor.

Apply the existing claim, active pointer, current access and exact scope checks using the original observation on either stored Build receipt. Settlement and reopening keep physical reads outside App locks. Selected grants, observations and closure advance the existing shared checkpoint in order. Preserve legacy in-flight recovery and current compact Graph observations. Verify ordinary acquisition boundaries on an isolated shared-shaped Turn, including stale and replay cases. No provider or primary data changes.
