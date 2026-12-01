# Batch progress after one settled source group

ACTIVE serial successor to #5291 at `9aab5fbdd1753822d616ce30c2f806f37781c1e8`.
The shared goal authorizes deleting per-section trace round trips for
completion observations from one already-settled source-read group. Scope
covers shared navigation trace calls, collector, App trace store and
adapter, the existing trace and collector fixtures, and this handoff.

Store the same ordered decisions in one existing trace payload append.
Keep each grant and observation checkpoint, start progress, trace identity,
claim fence, reserve, and exact observation readback. Near capacity, reject
the batch before writing, then use the existing ordered single-observation
path to retain the admissible prefix. The trace contract stays unchanged.

Q13's retained trace had 154 progress observations and 170 measured trace
appends taking 3.78 s cumulatively. Verify that a grouped append writes once,
preserves order and exact replay, rejects stale claims, and retains ordinary
Build and Stafl recovery behavior. Use one disposable evaluator clone.
