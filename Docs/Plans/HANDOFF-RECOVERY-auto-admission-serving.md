# Port bounded automatic retry admission to serving

## Current live-parent re-anchor

ACTIVE serial admission on `codex/recovery-auto-32-admission`, based on the
merged accounting port #5448 at `7c01fbe385f331a09eefdee9e7b09a595a1ecf44`
in `codex/recovery-auto-serving-32-base`. The base starts from deployed
`32a16598e172fa64eac0409939bc3054c940511d`. Re-port #5436's 0223 grant
and guarded admission, re-run focused PostgreSQL and ordinary HTTP owner tests,
and obtain exact-head review. Editor continuation follows serially. The reader
fence, qualified forward recovery and signed-in acceptance remain open; this
slice does not by itself deploy or start automatic continuation.

## Historical 849-based serving assignment

Previously ACTIVE serial serving admission on `codex/recovery-serving-849-admission`, based on `codex/recovery-serving-849-base` after accounting reader #5435 merged at `6e498d49e4c790a8187fc3598596226ef9c678c9`. The base originates from the verified live revision `849bac84263c1d45f1e1f2c389477359919c171d`; the separate retrieval serving lane is outside scope. Carry the previously reviewed #5332 grant/admission and 0223 migration. The source editor #5311 has merged; its serving port follows this slice serially against the actual merged predecessor.

Verify the real PostgreSQL grant, replay, expiry, scope, downgrade and newer-turn admission boundaries, plus the ordinary HTTP synthetic-provider path. Preserve the existing newer serving tests when resolving their shared file. Independently review the exact head. The 0221-to-0223 release still needs the documented reader-fence path, drain, backup, compatible forward recovery and signed-in acceptance. This server slice alone does not activate or deploy automatic continuation.

**Historical assignment:** Under the operator's recovery-through-production objective, `codex/recovery-auto-admission-serving` was rebased on accounting reader #5330, merged at `615d39ecf5a7b893e9a99a854196640e659dd5c7`. Its image is published but its reader-fence migration is not yet deployed. Repeat exact-head checks and independent review before merge; do not deliver this slice ahead of the qualified accounting reader. Main #5307 merged at `bca95c68f4c7b747af8446b0db927e6ba70b31e9`. Recheck the live image, schema and runtime lease before delivery.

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
