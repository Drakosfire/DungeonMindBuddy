# RETRIEVAL: Share selected Graph object acquisition

Status: ACTIVE under #5188. Serial successor to merged #5201. Base `236c22f7bcc5`, branch `codex/retrieval-unify-selected-object-acquisition` in the existing shared retrieval checkout. Write lease covers the native object navigator, its Build and Plan/Play consumers, the existing Build acquisition probe, and this handoff. Portable hybrid #5199 has independent ownership.

Resolve selected Graph object handles to exact statement and assertion grants through one runtime path. The durable ledger determines what has been acquired and prevents an unresolved grant from being retried. Keep the established statement-then-assertion order, existing source permissions and storage shapes, and the distinct surface action and citation owners. Keep older non-object read paths for compatible readers.

Use the ordinary Build object case and ordinary Play mixed and object cases to verify exact delivered support, re-entry fencing, and citation reopening. Use the Plan selected Graph fixture to verify the corresponding writer boundary. Run locally in an isolated App clone with retained or fixture provider decisions.
