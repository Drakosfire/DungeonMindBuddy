# RETRIEVAL: Open selected Build Graph records outside App locks

Status: ACTIVE under #5188. Serial successor to merged #5198, base `5a722af07f44`, branch `codex/retrieval-detach-build-graph-reads` in the existing shared retrieval checkout. The write lease covers the shared object navigator, Build’s unresolved grant handling, the closed Build selected-record observation owner and service entry, their ordinary and guard tests, and this handoff.

Share the actual public Core read across Build, Plan, and Play after the exact grant commits and before the observation transaction begins. Build keeps its own App access, current claim, and conversation checks when the detached result arrives. Retain current event and citation shapes. On replay, verify the same detached outcome without another Core read. Unknown results after a durable grant remain fenced.

Verify on the existing ordinary Build object turn with an independent SQL row-lock probe and exact citation reopening. Verify rejected detached results for changed App access, stale or conflicting replay, and loss of the append CAS. Run one isolated evaluation clone with recorded provider decisions.
