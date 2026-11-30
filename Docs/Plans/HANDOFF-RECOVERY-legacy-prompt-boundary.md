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
to reconstruct every check, including the original capability idempotency key;
if not, design a minimal host-only evidence carrier with exact immutable binding.
Do not weaken or infer a missing binding, add prompt metadata, or rewrite old
records. Proposal and image writers may require different reader contracts.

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
behavior. Cross-version rollback evidence must run the actual older reader and
state exactly which persisted record forms it accepts. Evidence from scripted
providers does not establish live model quality or signed-in acceptance.

Known collisions: #5253 is parked with its lease released; #5250 owns
`native_writer.py` and `agent_turn_service.py`, and #3824 includes `routes/agent.py`
and `build_proposal/images.py`. Do not edit those paths without a reconciled
lease. Before activating any lane, inspect all active handoffs and open PRs,
identify its owner, exact checkout/base, expected writes and runtime resources,
and obtain independent critique of the invariant and failure cases. Blank-page
delivery and the user's production workflow remain open.
