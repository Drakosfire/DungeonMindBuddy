# Send only the newly admitted writer event

ACTIVE after #5415 on main at `366780ba870480db5b8fe85c77b11e45c087dced`.
Branch `codex/compact-writer-settlement-input-main` owns the existing
repository writer settlement and its focused transaction tests.

Port the reviewed #5360 input transfer reduction. Append the writer event
to the locked PostgreSQL prefix only when its binary digest matches the
qualified host encoding. Preserve exact full-payload fallback, atomic
checkpoint retirement, current claim checks and the post-write comparison.
Verify the actual compact and fallback settlement paths and exact reopening,
including rollback and Stafl recovery. Retain the production cohort gate.
