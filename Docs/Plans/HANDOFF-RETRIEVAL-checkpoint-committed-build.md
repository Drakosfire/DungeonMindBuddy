# Use the retrieval checkpoint on committed Build

ACTIVE under the [action and retrieval decision](../Design/DECISION-action-and-retrieval.md). Serial after #5217 at `f99a09ea5f05`, branch `codex/retrieval-checkpoint-committed-build` in the existing shared-selected-graph-reads checkout. Covers the App conversation service, its existing ordinary Build HTTP case and this handoff.

Activate the existing retrieval checkpoint when committed Build admits its first selected source grant. Subsequent appends use that same checkpoint until writer admission or terminal teardown settles it. Preserve existing locks, exact admission, wire and citation semantics. The committed producer needs this before taking over fresh Build requests.

Verify the actual committed Build HTTP route with an observed stable root prefix across source writes, ordered authorization and outcome suffixes, full readback and exact citations, and no leftover checkpoint after writing. Keep the existing Play and pending Build behavior under their focused controls. Use one disposable evaluator App clone and independent exact-head review.
