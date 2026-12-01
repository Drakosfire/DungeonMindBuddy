# Reuse source authority while preparing native navigation

ACTIVE serial successor to #5277 at serving-source f92820cb7baf3939e3cb9f01b9d2ebd5d6a3008a.
Write set is the shared navigator, expansion reader, focused candidate-scope
fixture and this handoff.

Remove the duplicate authority resolution in the navigator constructor and
avoid recomputing the expansion handle when no expansion was selected.
Retain exact matching against the active scope if expansion was selected.
No change to persisted observations or the source read/access transaction.
Verify ordinary Build citations and the expansion filter with absent, stale
and exact handles. This slice does not by itself establish a latency result.
