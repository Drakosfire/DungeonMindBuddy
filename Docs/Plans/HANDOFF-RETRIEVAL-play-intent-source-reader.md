# Read intent-owned Play source settlements

ACTIVE reader-first serial slice at serving-source 73a289bd1a26c6705c23096b4937a68ade464a7f.
The write set covers the Play pending receipt and settlement codec, shared
query/source/citation projections, focused reader tests, and this handoff.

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
