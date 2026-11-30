# Recovery: legacy Build writer prompt boundary

**BLOCKED design; no implementation lease or production activation.** The
recovery owner is investigating the prerequisite to parked
[#5253](https://github.com/Drakosfire/DungeonMindBuddy/pull/5253). This brief
records a design question, not an approved codec or release order. The user
authorized the recovery work and production delivery. The last successful
image-only deployment is `c3fdd10cd663c8807c8a3c5ea2cb378d554e8f5e`
([run 143](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46520424616));
the serving branch has since advanced to `5a5ff8f95ee195444f51fca7e959da481a193c4f`.
Recheck both before any release. The image publisher requires the actual live
source as the candidate merge's first parent or an identical-tree ancestor;
do not assume multiple unreleased serving merges can be published together.

The direct GM proposal route and `BuildInsertionTool` can call the non-native
proposal writer, which includes the full `source_basis`, target offers and
potential origin in model-visible input. The legacy image harness can call
`build_image_writer` without native rules; its packet includes the entire
captured capability and basis. Static call paths establish reachability in code,
not which path a current production configuration exercises. No host identifier,
offset, digest, receipt or authorization belongs in the new model-visible
packets. Preserve task, page, selection, reference and dialogue meaning, and
keep exact identities and permission/authorization checks host-side.

The image case is not just a projection change: `validate_stored_image` reads
the old packet's captured capability and basis to verify the selected capability
digest, source, action identity and pointer. Removing those fields without an
equivalent host-owned proof breaks completion and recovery. Investigate whether
the existing durable reservation, receipt and execution retain enough material
to reconstruct every check. The legacy image reservation stores
`uuid5(original_key, "image")` and omits the draft; the writer request supplies
both, so that reservation and digest alone do not establish reconstruction. If
other durable owners lack them, design a minimal host-only evidence carrier.
Do not weaken or infer a missing binding, add prompt metadata, or rewrite old
records. Proposal and image writers may require different reader contracts.

Both parent tool outputs can expose raw action IDs in the next provider request,
including an unavailable insertion result. Design host-owned aliases or omission
with exact resolution, permitted-result proof and association, preserving
idempotency and visible proposal behavior. The final continuation envelope, not
just the isolated writer packet, must be tested for both tools. An explicitly
bounded successor may own this work; the #5250 lease must be respected, and the
gate remains open while a reachable model input carries host metadata.
The bounded tool-result change is parked in
[#5257](https://github.com/Drakosfire/DungeonMindBuddy/pull/5257); its focused
review and checks do not qualify the writer or production release.

`BuildImageService.prepare` persists the image record only after the writer
returns. `BuildImageWriterProof` is a strict model that forbids extra fields, so
an old decoder cannot be assumed to accept a future embedded proof carrier.
The legacy turn policy retains the captured capability digest, but that digest
does not recover the original key or draft. Investigate a host-owned pre-dispatch
capture that can be checked against the already selected capability digest and
authorized request, while preserving the existing outcome/claim CAS and erasure
boundaries. A trace is not automatically an authority: establish its durability,
scope, tamper checks, atomicity and lifecycle before relying on it, or use the
appropriate existing transactional owner. No carrier has yet been selected.

Candidate sequence, subject to independent critique: (1) a reader that accepts
historical records unchanged and verifies an explicitly discriminated future
host-side proof; (2) a producer that sends semantic-only inputs while preserving
the exact source, selection, target, principal, output and dispatch bindings;
(3) rebase and qualify #5253; (4) blank capture and automatic placement. Before
implementation, pin each actual parent/base, exclusive write set and PR order,
and establish how the reader can become a compatible rollback floor without
activating an unsafe prompt route. An atomic alternative requires proof that its
predecessor can safely reopen all new records or an independently qualified
forward-recovery plan. Resolve the advanced serving branch and publisher gate;
the numbered stages are dependencies, not permission to bypass release checks.

For each writer, test the actual fully serialized provider request, including
nested references and tool results, with synthetic host identifiers and distinct
text; preserve meaningful task content. Exercise historical completed and
interrupted records, future completion and recovery, forgery, stale/foreign
principal, unavailable targets, unknown dispatch outcome and duplicate request,
and verify no provider call or mutation during readback. Exercise both direct
HTTP and harness callers at their owning boundaries, and preserve image-only
behavior. Bind any new host evidence to the authorized attempt and complete
serialized request before provider dispatch, with atomic/CAS semantics or an
explicit recoverable interrupted state. Test before/after authorization and
dispatch, concurrent duplicates, tampered evidence and mismatched request
digests. Refusing redispatch for an unknown outcome is not successful recovery.
Cross-version rollback evidence must run the actual older reader and
state exactly which persisted record forms it accepts. Evidence from scripted
providers does not establish live model quality or signed-in acceptance.

Known collisions: #5253 is parked with its lease released; #5250 owns
`native_writer.py` and `agent_turn_service.py`, and #3824 includes `routes/agent.py`
and `build_proposal/images.py`. Do not edit those paths without a reconciled
lease. Before activating any lane, inspect all active handoffs and open PRs,
identify its owner, exact checkout/base, expected writes and runtime resources,
and obtain independent critique of the invariant and failure cases. Blank-page
delivery and the user's production workflow remain open.
