# Port bounded automatic retry admission to serving

ACTIVE under the operator's recovery-through-production objective. Branch
`codex/recovery-auto-admission-serving` is stacked on serving accounting reader
[#5330](https://github.com/Drakosfire/DungeonMindBuddy/pull/5330) at
`5940bfdc107694be88d29be27e50ef0688603d05`, after #5321 and #5293. Merge and
rebase in that order, then rebase this slice on the actual serving parent and
repeat exact-head checks and review. Reconcile the actual merged main admission
[#5307](https://github.com/Drakosfire/DungeonMindBuddy/pull/5307) and its
parents before delivery; recheck the live image, schema and runtime lease.

Outcome: port the host-issued, scoped successor grant and guarded atomic retry
admission. The owner rechecks a settled, unapplied failed Build, fresh capability,
conversation sequence, identity and lineage, then consumes the grant with the
single automatic edge. Replay and ordinary manual requests retain their existing
contracts; expired identities remain refused. This server slice does not initiate
retry. A later editor producer requires separate review and qualification.

Exclusive writes: this handoff; one serving migration after `20261201_0222`;
the automatic grant and admission regions of
`src/application_state/agent_conversation/retry.py`; the authenticated retry
route in `apps/live_control_server/routes/conversation_library.py`; and focused
retry-owner and ordinary HTTP tests in the existing test files. The main #5307
and serving #5330 parents are serialized with this lane. #5241 and parked #5250
own different retrieval paths. No provider, prompt, source or page write behavior
is changed by this port.

Verify on a uniquely owned disposable PostgreSQL App database: issuance/reuse,
expiry and scope, old/manual behavior, guarded downgrade, competing successors,
newer-turn fences at grant and admission, atomic grant consumption, exact replay,
failed citations and fresh capability through ordinary synthetic HTTP. Inspect
the exact cumulative diff and obtain independent review. Old-image compatibility,
rollback floor, mixed-version writers, real providers and signed-in delivery are
separate evidence; do not activate automatic dispatch on these tests alone.
