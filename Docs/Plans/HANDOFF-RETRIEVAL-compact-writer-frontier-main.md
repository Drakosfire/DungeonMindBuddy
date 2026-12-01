# Compact the locked writer frontier acknowledgement

ACTIVE after #5413 at `6a612dc0bc2cf451d60603cb30e62715279b0aa5` on main.
Branch `codex/compact-writer-frontier-main` owns the repository acknowledgement,
its focused writer settlement test, and this handoff. Port only the storage
transfer reduction from #5334. Main already reuses the validated Turn.

Keep exact SQL payload equality, checkpoint retirement, locked post-write
comparison and current claim requirements. Transfer a 32-byte execution digest
in each acknowledgement and post-write image instead of the complete execution.
Test exact reopen, rollback before commit, recovery after commit, unexpected
suffix refusal and the ordinary Stafl interruption path.
