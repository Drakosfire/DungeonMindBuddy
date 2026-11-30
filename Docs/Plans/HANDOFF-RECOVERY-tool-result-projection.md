# Recovery: legacy tool-result projection

**PARKED; no merge or production activation.** The user
authorized the recovery objective. This serial prerequisite is one bounded
outcome: a legacy Build turn can receive insertion and image-preparation results
without sending host-owned action IDs to the model. Preserve the existing
schema, status, useful message, parent-owned records, capability/turn/owner
fences, idempotent replay and exact argument/output validation.

Branch `codex/recovery-tool-result-projection`, initially based on
`c3fdd10cd663c8807c8a3c5ea2cb378d554e8f5e` plus the design brief at
`f8466163b27154ff1bd266ba612406016dd9db82`; checkout
`/home/drakosfire/Projects/.codex/70b8/DungeonMindBuddy`. Its former exclusive
write set is released while the legacy writer proof and release topology are
designed:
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

Delivery remains serial: park this draft after its focused review, design and
qualify the legacy writer proof and safe reader/producer sequence, reconcile and
requalify this draft and #5253, then blank-page capture, automatic placement and
the broader recovery objective. Pin each successor's actual base, lease and
release order before implementation. A successor may start once its own named
start prerequisites and write lease are pinned. Do not merge or deploy a slice
before its applicable review and release gates, including the mandatory
production prompt-boundary and compatible rollback gates. The intended integration base is the configured serving
branch, currently `5a5ff8f95ee195444f51fca7e959da481a193c4f`; the last successful
deployment is `c3fdd10cd663c8807c8a3c5ea2cb378d554e8f5e`. The publisher requires
the actual live source as first parent or an identical-tree ancestor. Re-anchor
and reconcile that mismatch before merge or release; never deploy unrelated
changes or bypass the publisher to make the sequence work. The requested
signed-in workflow remains unproven.

## Development evidence

On the uncommitted candidate, 17 focused database cases passed and one failed
because the existing image test attempted to use a fixture's now-null filesystem
path. Replacing that assertion with the existing `page_text` owner check passed
the same no-page-mutation case. Two real parent-authorization seam cases passed
after adapting its older fake fence to the current checkpoint interface; they use
a fake ledger, not a complete production turn. The first two attempts at those
cases failed because the shared proposal fixture enabled prompt capture without
a trace, then because the fake fence lacked the checkpoint method. Neither is
passing evidence. Five offline real-agent cases passed for insertion ready,
unknown and unavailable, and image ready and unavailable: each captured the
second SDK request, checked the authorization input, and fed that continuation
to the parent authorization seam. Providers, Worlds and content were synthetic.
At `835aa69ecf3c1ed19e5dc3bb6cf2084547792c49`, 25 focused cases passed.
Two further uncommitted two-conversation cases passed: each tool's identical
sanitized result was rejected with the second context's empty permitted set,
then accepted after its own dispatch, with distinct durable records and no
page mutation. This checks host dispatch and result validation, not a complete
two-turn production session. Exact-head review and checks are still required.

The first disposable App clone was automatically cleaned before any test because
its runner stdin closed. Its receipt confirms exact cleanup. A second owned clone
was allocated and reused for the checks above. Cross-deployment continuation,
old-pod draining and live behavior remain unproven.
