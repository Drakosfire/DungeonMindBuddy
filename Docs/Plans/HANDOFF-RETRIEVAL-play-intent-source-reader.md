# Read intent-owned Play source settlements

ACTIVE reader-first port to `main` at
`7bf49fcf29bb9339a407bb3fa0dc1e0e81f7ad00` after #5407. The source reader
landed on the release branch in #5280. Isolated branch
`codex/play-deferred-source-reader-main` owns the Play receipt and settlement
codec, shared query, source, writer and citation projections, focused reader tests and
this handoff. Preserve main's existing source discovery grant shapes.

The existing first Play request carries no evidence candidates, but its
producer resolves Core before intent. This reader prepares the rollback floor
for deleting that eager preparation. It does not activate the producer.
A pending receipt carries only the exact Run-bound question and World. The
reader joins a start to the acknowledged intent and a settlement to that
start. Source-free completion needs no settlement. A second evidence ballot
requires the exact settlement. An interrupted start does not imply acquired
sources. Historical receipts keep their original authority and wire.

The next serial producer will move Core preparation behind the settled
Play intent, persist start and outcome and call shared bounded discovery.
It must exercise ordinary clarification and source-needed turns, exact
citation reopening and stale access, then qualify storage on the deployed
and rollback reader lineages before activation.
