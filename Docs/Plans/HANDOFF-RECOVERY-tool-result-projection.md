# Recovery: legacy tool-result projection

**ACTIVE for implementation; no merge or production activation.** The user
authorized the recovery objective. This serial prerequisite is one bounded
outcome: a legacy Build turn can receive insertion and image-preparation results
without sending host-owned action IDs to the model. Preserve the existing
schema, status, useful message, parent-owned records, capability/turn/owner
fences, idempotent replay and exact argument/output validation.

Branch `codex/recovery-tool-result-projection`, initially based on
`c3fdd10cd663c8807c8a3c5ea2cb378d554e8f5e` plus the design brief at
`f8466163b27154ff1bd266ba612406016dd9db82`; checkout
`/home/drakosfire/Projects/.codex/70b8/DungeonMindBuddy`. Exclusive write set:
this handoff, `apps/live_control_server/services/build_insertion_tool.py`,
`apps/live_control_server/services/build_image_tool.py`, and their focused
`tests/test_build_insertion_tool.py` and `tests/test_build_image_tool.py` cases.
No database schema, live data, production provider or shared service is leased.
Use one disposable App clone for DB-backed tests, and tear it down on completion.
#5253 and #5249 are parked with leases released; #5250 owns
`agent_turn_service.py` and must not be edited. Review other active work before
merging. The companion [legacy design](HANDOFF-RECOVERY-legacy-prompt-boundary.md)
remains BLOCKED and controls no implementation lease.

Independent critique found the broker forwards these outputs opaquely, the
validators compare exact arguments and result bytes, and no production caller
was found parsing the result IDs. Test the actual host record and foreign owner,
capability, turn/attempt fences, repeated and changed arguments, unknown outcomes,
two distinct capabilities/conversations, and no second dispatch or page write.
Capture the actual serialized continuation envelope for both tools, including
success and unavailable/unknown paths; assert synthetic host IDs absent, status
and useful content retained, admitted output/arguments accepted, and tampering
rejected. Exact-byte matching must not accidentally allow a different action to
borrow an identical sanitized result. Establish or explicitly retain a limit for
in-flight old-format continuations across restart/deployment; in-memory permitted
sets alone do not prove continuity, and old pods may continue emitting IDs until
drained. Independent review of the exact cumulative head and focused owning
boundary checks are mandatory.

Delivery remains serial: this prerequisite, legacy writer proof and safe
reader/producer sequence, requalified #5253, blank-page capture, then automatic
placement and the broader recovery objective. No PR in this sequence may be
activated until the mandatory production prompt-boundary and compatible rollback
gates are resolved. The intended integration base is the configured serving
branch, currently `5a5ff8f95ee195444f51fca7e959da481a193c4f`; the last successful
deployment is `c3fdd10cd663c8807c8a3c5ea2cb378d554e8f5e`. The publisher requires
the actual live source as first parent or an identical-tree ancestor. Re-anchor
and reconcile that mismatch before merge or release; never deploy unrelated
changes or bypass the publisher to make the sequence work. The requested
signed-in workflow remains unproven.
