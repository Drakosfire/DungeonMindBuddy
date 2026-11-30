# Dispatch the shared Build retrieval loop

ACTIVE after #5224 at `1737742c8680`. Serial on `codex/retrieval-dispatch-shared-build-loop` in the shared-selected-graph-reads checkout under the [action and retrieval decision](../Design/DECISION-action-and-retrieval.md). Scope is retrieval ballot dispatch, selected corpus and Graph navigation, final-batch closure, selected Rules access and ledger recovery, and their existing fixtures. Receipt startup, writer and deployment are later dependencies.

Route observation-based Build through the same ordinary selected-retrieval driver and transaction owner on either receipt format. Carry the existing current-access callback on every grant, observation, and closure. Keep the actual provider and selection receipt checks, and keep Core reads detached. Verify selected recap and Graph content, early closure, no duplicate recovery dispatch, and old-format controls. Use real Core fixtures and mocked providers, with no primary changes.
