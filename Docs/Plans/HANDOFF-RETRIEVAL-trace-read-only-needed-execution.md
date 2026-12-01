# Read execution only for trace evidence checks

ACTIVE serial successor to #5283, based on `9b5b59174cb7099008193cc9332018e9f9878224`.
The active shared retrieval goal authorizes this deletion. Scope is the App
trace append owner, its existing PostgreSQL tests, and this handoff.

Remove full execution reconstruction for ordinary observational snapshots,
earlier-turn historical snapshots, failure records, and passages that this
entry point already rejects. Keep the exact trace claim and historical source
checks. Prompt, Graph, authored-reference and same-turn retry observations
still retrieve their existing durable proof. The trace storage format and
readers are unchanged.

All 22 Q09 snapshots and all four Q02 snapshots in the retained 788878973
qualification lack historical source references. These are known unnecessary
reconstructions. The focused database check observes that a snapshot and
failure persist without a reconstruction query and a stale claim still
fails. Run the existing durable prompt, authored proof and historical
reference boundary controls in the same disposable App clone.
