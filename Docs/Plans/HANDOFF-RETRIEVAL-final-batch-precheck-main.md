# Reuse the acknowledged Turn for final batch precheck

ACTIVE after #5412 on main at `7f2e2ae39107b5a85b896e8c4618b1cf9b2135c3`.
Branch `codex/reuse-acknowledged-final-batch-main` owns the retrieval runtime
precheck and this handoff. Port the reviewed #5348 precheck from `3420f74275`.

Use the already acknowledged Turn for the early closure predicate. Preserve
the locked App proof, current access check and fresh acknowledgement.
Verify the ordinary Stafl final batch and locked closure paths. The retained
replay measured 32–62 ms of duplicate CPU per batch. Compare the integrated
latency separately.
