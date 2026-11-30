# RETRIEVAL: Preserve corpus batch boundaries across surfaces

ACTIVE under the [shared retrieval decision](../Design/DECISION-action-and-retrieval.md). Serial successor to merged #5204 on Buddy main `2b44c70f1114`. Branch `codex/retrieval-shared-source-dispatch` in the shared retrieval checkout. The write set is this brief, the shared retrieval runtime, its pending Build and Plan/Play dispatch callers, the legacy receipt compatibility guard in the batch-closure predicate, and the existing mixed dispatch test. #5199 ranking has separate ownership.

Share the grouping of acknowledged corpus selections. Preserve the recorded boundaries when Graph, Rules or navigation operations occur between source reads. Navigation choices change the view through their persisted selection. They never authorize a source read. Keep graph-first dispatch, the Rules and saved-content owners, exact source grants, recovery codecs, and the current startup and release behavior.

Verify mixed Graph, corpus and Rules dispatch with the recorded Jev selection fixture. Verify successful and interrupted pending Build source acquisition through its ordinary turn, including exact citation reopening and no silent source replay. Use the local disposable App fixture and fixture transports. No providers or primary services are required for this slice.
