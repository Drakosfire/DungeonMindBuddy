# Recover a verified writer result with invalid citation spans

**PROPOSED design slice; no runtime activation or write lease yet.** The
user authorized the general recovery objective through deployment and the
ordinary blank-page workflow. On live Buddy `b7f6eebb270d2be3f60f93d917eb5d03d4ce9185`,
a signed-in fresh request on a separate Elderwyld test page reached the writer
and retained its response, but failed while preparing the proposal. The
private diagnostic identifies `writer_dispatch` and the proposal owner's recap
citation validation. Read-only inspection of the retained result showed six
citation `supports` values describing claims rather than copying text from the
replacement; none matched the replacement verbatim. Reconstructing the
writer's evidence and work frames produced hashes matching their stored writer
authorization. All six cited source handles appeared in that reconstructed
evidence frame, but none of the quotes matched its corresponding passage exactly.
Their longest contiguous exact matches were only 7–15 characters for quotes
of 73–317 characters, so whitespace or punctuation normalization is not enough
to establish an intended quote. The selected handles mapped to later-session
recaps, and all 14 recap excerpts in that frame were labeled sessions 12–28.
The reconstructed work frame also included an existing authored chronology page
whose text overlaps the replacement, but none of the six quoted strings exactly
matched that page. This inspection did not reconstruct and hash the complete
serialized writer request, so its exact contents remain unproven.
This does not establish what the other Graph evidence contained or why retrieval
made those choices. An authored chronology is not an original session recap.
The proposal is terminal
`failed`, the page remains unmodified, and this is not a successful production
acceptance. Do not alter or resend that turn while its recovery path is unknown.

## Desired outcome

A valid generated replacement with an invalid citation association can move
forward through a bounded correction of the association, preserving the source
and page evidence checks. A correction may identify exact source quotes and
exact replacement spans within the originally selected source and replacement;
it cannot invent source evidence, change the page text, choose another page or
create page or effect authority. A correction provider call requires its own
separate authorization. The same mechanism must handle related-page and
recap citations, without corpus, name or utterance rules. A valid response
should need no extra call. A repeated or unknown correction outcome must not
cause another provider dispatch or duplicate proposal/page effect.

This is not permission to attach a quote to arbitrary page text, drop a failed
citation while claiming the material is fully sourced, bypass access/claim
checks, or guess semantic correspondence from wording. Original writer output
and authorization are immutable. The existing owner requires the admitted source
handle, quote in both the offered passage and original source, and exact
replacement support; those checks continue to apply to any corrected result. Invalid source, empty or
ambiguous mapping, stale page, revoked access, a changed conversation or
unresolved provider outcome must preserve the retained result and expose an
honest recovery state rather than apply a mutation.

## Semantic and historical limits

Exact substring checks establish identity, not whether a quote entails a claim
or whether the proposed page is comprehensively supported. Preserve the full
ordered original citation instances, source identity and multiplicity as
immutable writer evidence. For same-source correction, a corrected quote may
differ only when it is an exact admitted passage and original-source substring.
A separately authorized source-rebinding path may instead select a different
source already offered in the writer packet, with its own exact source proof and
explicit attribution; it must not rewrite the original citation. Assign
a unique request-local alias to each citation instance, and reject omitted,
added, swapped or duplicated instance mappings, exact duplicate normalized
citation records, and conflicting or ambiguous span mappings. Multiple
distinct citations may share the same source handle, including related-page and
recap citations with different quotes or supports. The design must explicitly
decide how to handle uncertain or
wrong semantic associations and coverage: abstain, qualify the result, use an
independently authorized verification, or request review. Do not claim that
string matching or a model correction alone proves semantic support.

The observed record is already terminal `failed`, and the existing transition
map has no successor from that state. A retained raw response does not prove
the associated turn, source authorization and claim are recoverable. Inventory
the exact response acknowledgment, source evidence/access, writer proof,
turn and claim first. A historical recovery needs an explicit audited owner
transition or linked attempt with claim/CAS semantics; otherwise surface an
honest separate retry. Never silently rewrite or reopen the terminal record.

## Two independent proofs

The existing citation owner binds the raw output to the original writer's
acknowledged response hash, and stored-proposal validation independently
reconstructs the proposal from that same raw response and authorization.
Replacing the raw JSON with corrected text would break the original proof;
leaving it unchanged cannot establish the corrected association. A new reader
must discriminate historical records from the correction form and verify both:
the exact original acknowledged bytes and authorization, and the separately
authorized correction outcome plus its permitted transformation. Proposal
reconstruction, turn completion, History and citation reopening must agree on
that same result without weakening either proof. Cover already prepared and
in-flight work as well as direct decoding. Prove that old readers reject the
new representation safely, or establish a tested compatible reader floor and
activation fence before a producer can create it. This is a design requirement,
not an assertion that the existing reader or rollback image already supports it.

## Reader candidate and owner implications

A candidate design uses distinct strict corrected-record codecs for the
ordinary and prose-boundary families, retaining their existing reservation and
output semantics. A host-only proof would bind the original writer attempt and
raw digest, ordered citation instances and original source handles, a separate
correction authorization/outcome, and exact corrected quote/support mappings.
The reader would verify both proofs and reconstruct one result for completion,
History and citation reopening; it would emit no new records or provider calls.
This is a candidate for owner design, not a selected wire or storage authority.

The current proposal table's `build_proposal_schema_variant` constraint admits
only the existing v1, image v2 and prose v3 variants, and the frontend checks
only v1/v3. New persisted discriminators therefore need a compatible storage
and client rollout; the proposed codec pair cannot be assumed migration-free.
An alternative using an existing field must prove that field's owner and
historical semantics, not repurpose provider observations as an untyped receipt.

The current v1/v3 records forbid extra fields and use literal schema tags. The
proposal and review owners also contain exact-type prose-boundary branches; a
new subclass must not silently take the ordinary route. The advance operation
accepts a fixed field set and has no transition from `failed`. Turn completion
and provider event unions are strict as well. Before implementation, audit all
codec dispatch and exact-type branches, original response hashing, completion
and readback, citation reopening, review/apply and client projections. Select a
versioned proof and turn lifecycle that is actually accepted by those owners;
prove that old readers and rollback do not silently hide or misinterpret new
records. The current proposal list silently filters unknown schema versions,
while direct decode rejects them and retry logic has version-specific checks.
A decoder-rejection test alone is therefore insufficient: verify old list,
get, review, History and interrupted recovery, and prevent a rollback from
hiding a pending proposal and triggering regeneration. Require a compatible
reader floor or an independently reviewed traffic/record fence before producer
activation. Do not treat a model annotation as a durable correction receipt.

## Existing provider boundary

The native execution owner requires the configured writer identity to use its
specific selected-read authorization codec; generic provider authorization
cannot impersonate that role. The provider fold counts attempts and tokens
within the accepted execution policy and rejects new attempts after unresolved
outcomes. The design must select an explicitly authorized correction role and
codec, account for its budget, and prove its ordering and compatibility with the
existing writer and completion validators. A second model call is not authorized
merely because the first response was received, and an exhausted policy cannot
be reset. Do not assume a generic retry or append is accepted by the turn owner.

## Proposed serial slices

1. **Reader and durable contract.** The proposal and turn owners select a
   versioned representation for at most one bounded correction attempt, its
   original response binding, immutable original citation/source mapping,
   exact replacement, authorization/outcome, and terminal result. The reader
   must preserve old records and be deployed before any producer emits a new
   representation. Inspect existing lifecycle and retained-evidence owners
   before choosing fields or storage; do not assume a new database table or
   migration. Prove old/new readback, unknown and interrupted outcomes, and
   rollback compatibility at the real owner. This slice alone performs no
   provider call or page mutation.
2. **Correction producer and continuation.** Only after the reader is live,
   authorize one independently bound correction for invalid associations after
   an exact response-received writer result. Use request-local citation aliases
   and meaningful task content; keep host IDs, hashes, receipts and telemetry
   out of model input. The correction may choose only exact nonempty spans from
   the unchanged replacement and an exact quote from each already-admitted original
source. Do not change the original source choice. Atomically bind
   the response to the original, rerun the full source/quote/support and page
   checks, and continue through the existing proposal, review and save owners.
   A known-not-sent, unknown, stale or lost-acknowledgment state must reconcile
   at its owner before any retry; never reopen a terminal failed claim by guess.
   Distinguish fresh automatic continuation from deliberate user retry and
   preserve the one-correction limit across process restart and concurrency.
3. **Already-admitted source rebinding.** When the writer chose an incorrect
   handle but other evidence was actually offered in its packet, allow an
   independently authorized bounded assessment to select a different already
   admitted source and exact quote/support spans. Require proof that the source
   appeared in the exact serialized writer request, bound to its read receipt,
   World, revision, excerpt bytes, source kind and current access; an item merely
   in a host inventory is insufficient. Preserve both original and corrected
   citation-instance associations and separate correction authorization. Reject
   unoffered, revoked, foreign or ambiguous sources;
   do not represent an authored summary as an original recap. Exact matching is
   not semantic proof: where support or coverage is uncertain, qualify, abstain
   or seek review. This is a separate capability requiring its own owner and
   proof, not an implicit extension of same-source formatting correction.
4. **Bounded evidence reacquisition.** When the selected and admitted source
   material cannot substantiate the requested claims, do not force a quote or
   present the correction as grounded. Continue through an independently
   authorized, read-only source-discovery path under the original task and
   current access, scope, claim, budget and citation owners. New evidence must
   have fresh receipts. The original writer's allowed evidence is derived from
   its pre-writer execution prefix, so later reads cannot be retroactively
   attributed to that response. Use a newly authorized, separately bound
   writer/review or an explicitly verified re-grounding contract that references
   the new evidence; never copy aliases across frames or mutate the original
   proof. Preserve the original outcome and reconcile unknown effects before any
   new write. If no safe output/effect can be authorized, return a qualified
   limitation and retain the existing draft.
   Explicitly handle unavailable sources and bounded no-progress without a
   corpus-, session- or prompt-specific rule. This capability needs its own
   pinned owner, reader/rollback contract and review; it is not silently included
   in the citation-only producer above.
5. **Production acceptance and generalization.** Qualify the joined ordinary
   signed-in workflow, original Stafl scenario, a separate unseen case, exact
   source reopening, saved page and fresh reopen, and interruption/uncertainty
   controls. Retrieval time and session relevance are separate observed issues;
   do not claim they are solved by citation repair. The broader general-purpose
   recovery loop, including reload and durable no-progress limits, remains open.

The slices are serial; each runtime capability requires its own pinned owner,
reader/rollback floor and authorization before activation. The first correction
slice cannot be claimed
to fix incorrect source selection or a request whose relevant sources were never
admitted. The one-correction limit must compose across same-source correction,
rebinding and reacquisition: select a durable per-original-turn recovery budget,
or explicitly scoped separately authorized budgets, before any producer is
enabled. Strategy changes, ambiguous outcomes, concurrent workers and restarts
must not reset or multiply that budget. Exact base/head, files, leases, reader
shape and owner-specific validation must be pinned before implementation.
The current live source and the separately advancing retrieval branch must be
rechecked; publication through the live-based recovery release branch must
retain the actual live parent and a compatible rollback. Relevant current open
lanes #3824, #3867, #4474, #5241 and #5250 were inspected for proposal-owner
path collisions; #5250 retains an `agent_turn_service.py` overlap and is parked.
Check current ownership again before choosing any shared turn or provider file.

## Validation boundary

Exercise the real persisted proposal/turn owner and ordinary authenticated
Build route using controlled provider responses, not only a helper function:
valid unchanged citations; paraphrased quotes, paraphrased support, and both;
one and multiple citations, including distinct citations to one source; exact Unicode and Markdown; multiple identical spans; unknown or swapped
source; an authorized exact corrected quote versus quote or replacement
tampering after proof, a quote outside the offered span, or original-output
mutation; missing or duplicate instance aliases; stale page, claim and
access; response lost before/after durable acknowledgment; simultaneous workers;
restart at each receipt boundary; exhausted budget; and readback/rollback of
both historical and new records. Check the actual model-visible packet for host
metadata and run independent exact-head review. For rebinding, exercise valid alternate admitted related-page and recap sources,
wrong-source, swapped-instance and unoffered-but-retained source controls,
same labels across related pages and recaps, source-kind attribution, wrong
World, revoked access, insufficient or contradictory support, semantic
uncertainty, and cross-frame provenance. For reacquisition,
exercise frozen principal, World, source and time scope; revoked, foreign or missing
sources; empty, ambiguous and equivalent repeated evidence; timeouts and
restarts without resetting the budget; and no subsequent writer or page effect
while an earlier effect is unknown. Prove new reads cannot validate an old
writer prefix, each later output has its own authorization and receipt, and
reload or an older reader cannot lose or fabricate provenance. Synthetic results
must be reported separately from real-provider and signed-in production evidence.
