# Port bounded automatic retry admission to serving

**ACTIVE stacked serving admission.** Under the operator's recovery-through-production objective, `codex/recovery-auto-admission-serving` is rebased on accounting reader #5330 at `4afca9dfa40d3af8018a4ffedfefb06217fa577d`, after #5321 and #5293. Publish and verify #5321, merge and rebase #5293 and #5330 in order, then rebase this slice on its actual serving parent and repeat exact-head checks and review. Main #5307 merged at `bca95c68f4c7b747af8446b0db927e6ba70b31e9`. Recheck the live image, schema and runtime lease before delivery.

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
