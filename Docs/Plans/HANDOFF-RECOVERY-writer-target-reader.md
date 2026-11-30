# Recovery: read privacy-safe Build edit targets

**ACTIVE reader-only serial prerequisite.** The user authorized the recovery
goal through production. Independent review of held #5249 at `9cfbeaf763f4`
found that the current native Build writer projects the host-owned `caret` into
model-visible `edit_target`; page-wide offers also contain numeric extents.
Do not activate the held blank-page producer until the writer projection and
its readers are compatible. The observed serving source is
`ebf542fa23a71a537d7c3b8b45fba56302669722`, image
`sha256:1b0d3252da9e8c875f058329ce79936e9d657e260e01dd84be89a77f531e7e54`.
This branch is `codex/recovery-writer-target-reader` in the current isolated
checkout, based on that source. Recheck serving and active ownership before
merge and deployment.

## Outcome and scope

Teach the existing exact-work proof readers to validate a future semantic
captured edit target without exposing host coordinates. Preserve author-selected
text when a selection exists; expose only meaningful insertion/selection kind
and text. Host editor identity, offsets, receipts and hashes stay with their
existing owners. Historical serialized requests must reconstruct byte-for-byte
as before. Unknown or forged shapes, selection text, or host bindings fail
closed. A structurally distinct, closed semantic target shape must let the
reader distinguish future and historical records without a model-visible
version or a second provenance authority. Do not infer a new form from source
text or scrub arbitrary model input.

This reader slice must not change the producer or emit the future shape. It is
limited to `src/application_state/agent_conversation/native_build_work_view.py`,
`build_primary_context.py`, `native_writer.py`, focused tests for those owners,
and this handoff. Page-wide offers are explicitly outside this initial contract
unless an owning-boundary proof shows they can be admitted without expanding
the slice; the subsequent design must retain their host-only offsets. Check
open PRs and applicable leases before any other path or schema change. #5241
owns source append; #4973 and #4979 concern retrieval; their current base-to-head
diffs do not touch these files. #4975/#4976 and #4723 are merged predecessor
work, not active leases. Preserve their exact evidence and citation joins.

## Delivery order and proof

Serial, no unmerged parent: (1) this reader PR, reviewed and qualified live with
a compatible rollback; (2) a separately pinned producer based on the reader's
actual deployed revision, with final serialized-request audit and ordinary
workflow proof; (3) reconsider and rebase #5249's blank-page producer onto the
actual producer release; (4) the automatic-placement successor and any separate
page-wide offer work. Re-anchor each serving parent and pin rollback readers
that understand every record the candidate may emit. No new emitter or release
is authorized by this reader alone.

Verify both current historical and future semantic forms at the real native
writer authorization/reconstruction and Build work reader boundaries, including
completed and interrupted records, selection text, wrong or modified kind,
forged offers, changed host snapshot, wrong owner and exact stored bytes. Audit
the complete serialized future packet and nested tool/state material for host
metadata. Use focused tests in the locked environment, one disposable App clone
when needed, and independent exact-head review. Distinguish packet tests from
ordinary SDK/HTTP and signed-in production acceptance. Never weaken source
access, receipt, CAS, replay or citation checks. The broader recovery goal is
not complete until the reviewed behavior is live and the user workflow passes.

## Development evidence

On the initial uncommitted implementation, 20 selected Python cases passed
(98 filtered) using Python 3.13.12 and the locked Core `85d8835`, WorldKeeper
`1eeb283` and GenerationEngine `bd4abcd` sources. They exercise historical and
semantic target reconstruction, selected text, competing authorities, forged
targets, existing SDK work-proof controls, complete-work commitment and
authorization-downgrade controls. The default producer still uses the
historical projection.

The authenticated HTTP regression uses a test-only future producer and one
owned disposable App clone with in-memory synthetic Core, scripted decisions
and writer output. It passed historical and future cases (2 passed, 2 Pydantic
serializer warnings), including stored-turn readback, exact native writer proof
verification and a simulated old verifier refusing the future request. The
future packet audit asserts that captured caret and specified host identity and
digest keys are absent from its nested JSON. It is not an exhaustive audit of
all product prompts. A first version incorrectly expected merely loading a turn
to revalidate its writer proof and failed; the corrected test explicitly invokes
the proof verifier. The same owned clone was reused for the retry, then closed
and removed with the container and scratch. No actual provider, production data,
new producer activation, historical database migration or release was used.

After adding an actual selected-passage control, the same focused authenticated
test passed three cases (historical, future insertion, future selection; 3
Pydantic serializer warnings) using one disposable App clone. The semantic
selection preserves `An` while omitting its numeric endpoints; both future
forms verify against the exact stored host commitment and are refused by the
simulated old proof reader. This is scripted SDK/HTTP and readback evidence,
not a deployed or interrupted-turn claim. The owned container and scratch were
removed.

The three-case HTTP check was then repeated with each future writer execution
truncated after its actual authorized event and reparsed as an in-flight prefix.
Both new projections and completed records verify; the simulated old verifier
rejects both. The three cases passed with three serializer warnings on one
disposable App clone, which was removed. This is a valid synthetic execution
prefix derived from a completed test turn, not a separately persisted
interrupted production turn or a live rollback qualification.

The HTTP regression then added a real persisted synthetic interruption after
the writer response and before completion. All four cases passed (historical,
future insertion, future selection and future interrupted; four serializer
warnings) on one disposable App clone. The current reader verified the stored
interrupted writer proof, and the simulated old verifier rejected it. The
clone, container and scratch were removed. This does not qualify live rollback
or an actual provider.

The HTTP cases were moved into the existing classified
`tests/test_native_build_work_view.py` owner so this slice does not change the
shared classification registry. The short inventory remains red on three
unclassified generated-image test files and a duplicate
`tests/test_build_source_free_routing.py`; all four conditions were verified in
the serving base. This is inherited inventory failure, not a green check.
After the move, 24 selected proof and HTTP cases passed (98 filtered, four
serializer warnings) on one owned App clone with the locked Python sources.
The clone, container and scratch were removed. The test-only producer and
simulated old-reader limitations remain unchanged.
