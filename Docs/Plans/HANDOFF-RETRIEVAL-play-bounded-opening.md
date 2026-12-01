# Play adoption of the shared bounded opening

ACTIVE serial successor to #5270 at serving-source 09c3590e4a94c08d45a35ddca6116c9ed88ef191.
Follow historic Plan 0ff4a6941 and the shared checkpoint design. The write set
covers Play request freezing, shared native discovery and execution, the
ordinary Play source test and this handoff.

Replace Play's unbounded first corpus ballot with the shared discovery grant,
observation and bounded candidates after acknowledged source-required intent.
The frozen Run's authorized corpus and exact intent own the grant. The
validator requires settlement before dispatch. Preserve source-free exits,
explicit authored references, Rules authority and older reads. A compatible
rollback reader is required before activating the new producer.

The ordinary replay selects the exact section directly from the initial
bounded ballot and checks final-batch closure, exact citation reopening,
player denial, missing grant, and missing result. Also verify the mixed
authored-source/Graph case and clarification without source reads.
