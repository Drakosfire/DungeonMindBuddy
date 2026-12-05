# When Buddy may retrieve

The [retrieval rebuild and regression audit](../Reports/REPORT-retrieval-rebuilds.md) traces the measured Plan baseline, shared surface migration and production release lineage.

The [reviewed recap candidate](../Reports/REPORT-retrieval-rebuilds.md#the-reviewed-recap-reader-reached-69-of-72-evidence-items) passed the byte bounds on 15 ordinary writer-off Build turns with 69/72 required evidence items and an 8.903 s median. The coverage, time and live surface gates remain open.

The [Q12 follow-up](../Reports/REPORT-retrieval-rebuilds.md#the-shorter-matching-direct-passage-recovered-q12) recovered 4/4 through one shorter exact direct passage under the existing grant and cap. Keep its selection tied to an already selected companion on the same ballot and its fallback within the charged byte budget.

The [Q15 follow-up](../Reports/REPORT-retrieval-rebuilds.md#one-published-proof-replaced-two-q15-ranges) recovered 9/9 through one published proof that covers two adjacent shortlist ranges. Reuse the existing nomination and retain the exact range, terms, priority and byte allowance. Recover unavailable compound reads through the original exact ranges within the same reservation.

The [Q13 follow-up](../Reports/REPORT-retrieval-rebuilds.md#q13-recovered-the-historical-proof-and-missed-its-early-finish) recovered 3/3 with the exact historical proof and no additional read at that direct choice. Its requested early finish failed after Jev chose an unrelated recap on an identical second request. Preserve exact read settlement. Compare request-owned lexical discovery with the separate search ballot on the ordinary scoped route before adding more selection work.

For a retrieval review after a settled batch, identify the next decision and the new information in the actual Jev request. An examined label can prevent a repeated offer. Judging whether a passage answered the question requires its evidence. In the slow Build captures, later reviews sent labels and sometimes keywords while all measured required evidence was already in the final packet from the first two retrieval ballots. Keep the existing prospective finish and exact settlement check. Test removal of surplus review as its own slice, with a productive follow-up and a partial batch as controls. [Exact request and acquisition timing](../Reports/REPORT-retrieval-rebuilds.md#the-reviewed-recap-reader-reached-69-of-72-evidence-items)

**Design authority for Build, Plan and Play.** This decision governs when a turn may acquire evidence, how acquisition finishes, and which work can be deleted. It describes the target architecture. The [action catalog](../../evals/plan-authoring-benchmark.md#action-catalog) owns action availability and fulfillment evidence. The [context compilation decision](DECISION-agent-context-compilation.md) owns model-facing context. A change to a decision below belongs in this document and its affected benchmark contrast before a handoff relies on it.

## The ordinary path

```mermaid
flowchart TD
    A[User sends a message or activates a control] --> B{Bound operator control?}
    B -->|Yes| X[Existing action or recovery owner]
    B -->|No| I[Choose intended action using only supplied context]
    I -->|Clarification needed to proceed| Q[Ask and wait]
    I -->|Capability unavailable| H[Explain or offer supported handoff]
    I -->|Inputs sufficient| F[Fulfill the chosen action]
    I -->|Needs external evidence| G[Identify missing support and allowed source scope]
    G -->|Exact source known| R[Acquire selected passage or batch]
    G -->|Discovery necessary| D[Discover within scope and select]
    D --> R
    R -->|Sufficient or useful partial answer| F
    R -->|Specific unresolved gap and useful next step| G
    R -->|Exhausted or unavailable| U[Report gap or ask for missing input]
    F -->|Review required| V[Stage proposal and await operator decision]
```

1. **Bound controls dispatch to their owner.** Confirm, Apply, Save, recorded roll and explicit Generate each retain their own permission, target, revision, effect and replay contract. Confirming a reviewed page requires zero Jev calls, writer calls and fresh evidence acquisitions. Generate may use its image provider. Retry of a question starts a fresh attempt on the same entry. Recovery of a mutation with an uncertain outcome checks its receipt before considering another effect.
2. **Intent selection has no acquisition capability.** Use the utterance and relevant admitted surface, selection, conversation and outstanding work available at Send. A short “do that” can require earlier dialogue. Resolving that reference grants neither search nor confirmation. An absent action capability yields a supported handoff. A missing preference may require a question. If the user asks for research or an answer in chat, paragraph placement is immaterial. When only an optional later write is ambiguous, complete the requested answer first. If they ask to insert at an ambiguous anchor and placement blocks the edit, clarify first.
3. **Sufficient inputs go straight to fulfillment.** Discussion, a chat draft, a staged edit, an image direction or a supported direct action each has its own destination. Loading authorized retained dialogue or resolving an exact target may be necessary. Preserve the full conversation's usable evidence, including earlier passages outside the recent-turn window. Conversation claims can support a conversation-based draft; source-attributed claims need admitted evidence with reopenable citations. Drafting grants no permission to save, publish, generate or place. Opening a tool and completing its action are separately observable.
4. **Only a concrete evidence need enables acquisition.** The decision to acquire is distinct from choosing the user's action. No combined intent-and-read ballot, catalog preload, Graph preparation, lexical inspection or speculative read before this boundary. This imposes no mandatory second model call: a bound explicit request to read a known saved source can go directly to its reader. A requested different source or current revision must be honored even when retained evidence is topically sufficient. Use the narrowest eligible owner, including the distinct public Rules and World owners when both are requested. Contradictory optional read votes cannot override anchored scope.
5. **Each round has an exit.** Honor Jev's prospective finish when the selected batch settles successfully. A partial, unavailable or conflicting result cannot satisfy a required witness. Continue only for a specific outstanding need with a new eligible acquisition. A repeated selection without progress, exhausted scope or spent budget yields a qualified answer, a focused question or a reported gap as appropriate. No automatic widening of scope. This permits genuine second hops without rewarding repeated review of identical offers.

The host enforces the chosen scope at the acquisition entry points, including calls made during request preparation. Mentioning a named entity, opening a surface or selecting an edit action supplies no read grant. Keep action, evidence scope and permission to mutate independent through retries. Use the same contracts across unseen subjects and surfaces.

## One acquisition implementation

Surface adapters bind the principal, World, conversation, target, revision and capability. Source owners continue to authorize and return exact passages. One committed retrieval coordinator serves every surface and returns admitted evidence to the chosen action owner. The writer receives relevant passages, dialogue and citation aliases once. Host identifiers, grants, timings and receipts stay outside serialized provider input.

- Reuse retained evidence after verifying current access and the requested freshness. Deduplicate exact authorized source revisions and spans within the turn. A catalog match, a previous model assertion or a text mention cannot stand in for a passage.
- Commit the selected batch grant before source I/O. Release App row locks during acquisition. Commit outcomes under the current principal, target, claim, revision and access fences; preserve exact per-source successes and failures. Revoked or stale results cannot reach the consumer. Each ordinary batch has one grant commit and one outcome commit. Independently governed external operations retain their own recovery contracts.
- Validate the new events against their authorized predecessor and advance the ordered checkpoint atomically. Keep full reconstruction for recovery, historical inspection and integrity verification. Exact retries resolve once; a partially acknowledged batch cannot be silently replayed. Preserve citation revision, span, conflicts and gaps through review and reload.
- Keep the existing readers, measured batch acquisition and explicit final-batch closure. Delete duplicate pending admissions, drivers, writers of retrieval state, fallback dispatch, repeated full-history validation on append and unused catalog construction. Introduce no replacement event ledger, global evidence cache, ranking service or surface-specific retrieval loop. Historical codecs remain readable while retained records require them. Retirement concerns App retrieval execution; Graph publication remains with its owner.

### Intent before placement and source preparation

Resolve the requested action before requiring an edit destination or paragraph placement. Editor state supplies context and candidate targets. Apply the placement requirement only when an intended edit depends on it. A question or chat draft can proceed without an edit destination.

The surface owns intent, target and access policy, including Build's page-only scope and saved-page coverage decision. When admitted evidence is sufficient, exit before Core source resolution or Graph preparation. When lookup is authorized, pass the admitted World, scope, requested revision and evidence need to one shared preparation owner. That owner resolves and verifies the source and Graph bindings, prepares or reopens the query, and binds it to the turn. Reuse the recorded decision and verified immutable bindings wherever their identity and scope are proven. Enforce current access and claim checks at the acquisition and commit boundaries.

Recover the existing selective Core preparation for eligible source-required
turns under that owner, after intent. PR #4362 qualified one scoped source
and Graph read with exact ordered output and a 374 ms paired median
preparation saving. Intent-first routing in #4987 bypassed that helper for
deferred Plan. Restore it only on a qualified exact Graph activation. Keep
the same-revision ordinary reader on activation miss, the distinct source-only
and recovery boundaries, and the no-preparation exit for anchored turns.
The current Core fixture reproduced both retained Build queries with about
80 ms less repeat preparation on each. Verify selected evidence and timing
inside the same ordinary route before enabling the serving path.
[Selective preparation lineage](../Reports/REPORT-retrieval-rebuilds.md#intent-first-routing-bypassed-the-proven-selective-preparation-path)

An ordinary Build scope ballot offers `anchored` or `source_lookup`. A factual
discussion can require new evidence even when the question names no source.
An explicit Page-only instruction restricts the answer to that material even
when a fact is missing. Resolve an unclear task through the opening
clarification action. A tied discussion scope stops before preparation and
asks which evidence the user wants considered. Require the acknowledged scope
decision before opening a source. [Ordinary decision controls](../../evals/right-action-intent.md#explicit-build-surface-in-the-ordinary-intent-wire)

A settled Build `source_lookup` authorizes source preparation and can lead
to direct or Graph-only reads. The exact selected lexical handle is the
first existing Build decision that requests a corpus search. Plan's separate
request-owned search requires its own admitted opening. Keep those grants
and the anchored exit. Earlier Build discovery requires an explicit lexical
choice in an already necessary decision, with no extra Jev round. Once
admitted, use the existing grant and observation owner. Reuse a settled
observation and refuse to resend an unobserved grant after interruption.
Verify zero searches on anchored, direct-only and Graph-only controls, and
show how the changed first ballot retains the later evidence it replaces.
[Discovery comparison](../Reports/REPORT-retrieval-rebuilds.md#early-build-discovery-changes-the-first-ballot)

A no-match result without a publication completeness proof keeps the batch
open. The Q13 fixture lacked that proof. Keep its existing prospective finish
rule until the active corpus can establish the difference between an empty
search and an incomplete read. [Q13 closure comparison](../Reports/REPORT-retrieval-rebuilds.md#separate-complete-recap-searches-from-failed-reads)

### Retrieve passages, never whole recaps

The [restoration sequence](../Roadmaps/ROADMAP-shared-retrieval.md#2-restore-passage-only-retrieval-and-proven-batching) is the active retrieval goal's top priority. It starts with exact bounded recap geometry, then moves through passage-only admission and the proven batching changes.

Ordinary Buddy retrieval in Build, Plan and Play uses exact, bounded passages from recaps. Source names, match terms and Graph links can nominate those passages. A whole recap is ineligible at offer, grant, acquisition and writer admission, including direct-source shortcuts, lexical fallbacks, and authored recap references. A read batch can combine selected spans under one verified authority. Enforce limits on individual passages, cumulative bytes per recap and total packet bytes. Apply the per-recap limit across batches so adjacent selections cannot reconstruct the recap.

The shared cap must also prevent near-whole coverage. Measure the union of
acquired ranges against the substantive recap body under the exact source
revision. Source passage and Graph support paths share that allowance before
they acquire text. Cap both individual spans and cumulative unique coverage
at the lesser of 4 KiB and 80% of the authenticated substantive body. Refuse
frontmatter and ranges without an authenticated extent. Keep cumulative
physical transfers, including repeated bytes, below the stored body size.
[Priority and
acceptance cases](../Roadmaps/ROADMAP-shared-retrieval.md#prevent-near-whole-recap-reads)

When a ballot selects both lexical search and Graph reads, qualify any order
change against the exact required evidence already present in the packet. A
net coverage gain can conceal the loss of previously covered items. The
three-case Build replay gained five items and lost two. The losses first
appeared in lexical discovery and in a committed Graph selection. The cap
draft remains held. A truncated inferred episode window can mix chronology
and literal nominations in the same shortlist while preserving the transfer
order. Keep explicit route landmarks on their existing priority path.
[Ordinary comparison](../Reports/REPORT-retrieval-rebuilds.md#moving-selected-lexical-search-ahead-of-graph-reads) · [Held shortlist correction](../Reports/REPORT-retrieval-rebuilds.md#keep-literal-nominations-available-beside-an-inferred-episode-window)

Use an indexed passage or another bounded Core read path for discovery and acquisition. Build the index at publication or preparation independently of live corpus search. Preserve exact original byte ranges and revision identity. Split heading-free recaps into bounded passages, keep frontmatter out of offers, and retain the distinction between played and planned text. A reference to a recap can scope lookup to that document. The explicit document viewer remains available to the user. Historical replies reopen the evidence they actually cited.

For literal discovery, derive the existing normalized terms from the exact
published span once. Bind them to the artifact, source revision, body digest,
byte interval, and slice digest. Reuse that data while the span proof is current.
At Send, enforce Core's current access and admission limits and nominate from
the terms without scanning candidate prose. Open only the selected exact
ranges. When more than 32 ranges are eligible, the cap candidate ranks
general matches by the prevalence of their terms across exact source
revisions. Multiple passages from one revision count once for prevalence.
The existing rare-name priority still applies. An inferred episode window
breaks ties between equal literal counts at admission. An explicit route
keeps priority through transfer. The shared byte allowance and the
smaller-first rule for other contended same-revision ranges still apply.
[Held shortlist comparison](../Reports/REPORT-retrieval-rebuilds.md#use-named-evidence-before-the-published-passage-cutoff)
[Fixed and ordinary shortlist verification](../Reports/REPORT-retrieval-rebuilds.md#shortlist-source-prevalence-recovered-the-repaired-catalogue-losses)

Treat a passage acquired for lexical navigation, one shown in a decision,
and one selected as writer evidence as separate boundaries. Keep metadata
offers as the ordinary default. A bounded preview must reuse an exact,
currently scoped capture, preserve every eligible choice and still require
the selected-read grant. Prove that its prompt cost buys evidence or avoids
work before using it on ordinary turns. The parked comparative producer
grew the search record and hid choices. In a matched Q15 decision pair,
short prefixes exposed the missing text, added 746 metered Jev input
tokens, and still left the containing passage unselected. Keep the
metadata wire on the ordinary path.
[Preview evidence and costs](../Reports/REPORT-retrieval-rebuilds.md#bound-the-q15-preview-idea-before-adding-prompt-work)

Qualify shortlist admission after a publication change even when source
digests and existing term matches remain identical. The #5939 repair
exposed useful new evidence and displaced earlier passages at the 32-slot
shortlist. Keep the verified ranges and preserve earlier required
evidence through nomination, grant and the writer packet. Pin the publisher
and the indexed passage inventory with the Graph and source epoch.
[Fixed 464-to-498 comparison](../Reports/REPORT-retrieval-rebuilds.md#the-repaired-catalogue-exposed-a-shortlist-regression)

On the held recap-cap candidate, when an acknowledged ballot selects both a
fresh corpus search and fresh native Graph records, settle that search before
issuing the first Graph grant. Both reads keep their own grant and observation.
Previously settled choices and request-owned opening discovery retain their
existing owners. A retained mixed selection keeps search-first ordering until
it has a durable Graph grant. An unresolved grant still prevents reopening.
Retain partial results and verify both kinds of evidence in
the final packet. [Held mixed-ballot allocation](../Reports/REPORT-retrieval-rebuilds.md#account-for-what-the-pre-search-reads-contribute)
Count acquired recap bytes across all source and Graph reads in the
turn. Qualify evidence survival and exact reopening as well as the removed
reads. Moving the same scan into PostgreSQL increased fixed-input nomination
time. [Matched timings and retained term parity](../Reports/REPORT-retrieval-rebuilds.md#compute-literal-passage-terms-at-publication)

For an explicit route question, rank the verified campaign and session window
before opening its passages. Multiple exact passages may hold the landmarks
at one endpoint. A single-character interior match keeps its ordinary lexical
rank. Tied windows keep the ordinary order. This changes which pins can reach
the existing search cutoff and leaves the same source authority, grants, and
shared recap allowance in force. [Fixed shortlist replay](../Reports/REPORT-retrieval-rebuilds.md#the-cumulative-recap-cap-held-and-q09-lost-evidence)

On the recap-cap candidate, a direct source grant can use its slot for an
adjacent passage with a new matching term when the same contiguous source
batch also includes a later selection of the cached winner's exact section.
The later body grant uses the existing exact passage reader and rechecks
current authority. Both reads share the turn's recap allowance. A captured
search offer alone does not establish that its text will reach the writer.
[Ordinary Q06 and Q07 verification](../Reports/REPORT-retrieval-rebuilds.md#reuse-a-direct-slot-when-the-cached-section-is-already-selected)

The prepared reader is live for the already published ranges. The ordinary
checks separate component savings from the full-turn timing and retain the
interrupted Build attempt. [Serving trace and remaining gates](../Reports/REPORT-retrieval-rebuilds.md#ordinary-turns-after-the-term-cutover)

New recap admission publishes passage geometry in the existing Core source
command. The producer uses the shared recap parser, excludes frontmatter, and
seals each selected UTF-8 byte range and its planning status as context evidence.
The budget is 63 passages of up to 32 KiB each. Longer sections split without
changing source bytes. A passage equal to the whole body is ineligible. The
intake proof marks coverage partial when the cap omits later ranges or there
are no eligible passages. The receipt still includes that proof for admission
recovery. This work runs at publication. The retained Q04 and Q09 evaluator
ballots already have proofs containing all four checked witness occurrences.
The bounded lexical reader lost them at its candidate and result limits
under the tested source order. Reuse existing proofs and preserve the
ordinary Graph route. Qualify nomination and exact reopening at the shared
ballot before switching acquisition. Publish missing ranges when retained
proofs leave a demonstrated coverage gap.
[Retained passage coverage and nomination checks](../Reports/REPORT-retrieval-rebuilds.md#retained-recap-passages-already-exist-for-the-two-historical-misses)

For an ordinary direct choice of a registered recap, the source offer scopes
one revision. After App commits the exact source grant, the shared reader uses
Core's published terms to rank eligible passages and opens only the highest
match. Keep content words from source titles eligible. Generic recap and
session markers and the admitted session number serve as scope when the
question has separate content terms. For equal matches prefer the broader
bounded passage. Evaluate up to four Core term batches of words up to 64
characters. A query beyond these limits leaves the direct read unavailable
and keeps later bounded discovery available. Core rechecks the same pin,
range, digest and source length. The selected range spends from the same
allowance as later lexical and Graph reads. An older proper span can still
qualify if its source has a verified substantive extent. An empty or
unmatched request produces an unavailable read.

Use the same-attempt lexical capture when fresh Core nomination returns its
exact pin under the same authority and source epoch. Rebuild the direct
observation with current source presentation. Verify that the exact range is
already covered by the shared allowance. The direct grant adds neither new
coverage nor physical transfer bytes. Charging this reuse as a transfer
can make already admitted evidence unavailable and defeat the existing
prospective finish proof. Changed authority or an unmatched pin requires the
ordinary fresh path. Saved citation reopening still checks current access and
bytes.

Limits can leave other evidence unexplored. App keeps the same grant and
settlement boundaries and stores the chosen passage identity with the exact
text. The saved citation viewer reopens that range under current access.
Line numbers are relative to the published passage. New proofs distinguish
planned text from text outside the planning section. An older proof without
the marker leaves the status unknown. Broad lexical nomination, authored recap
references and the cumulative per-recap budget still need independent checks.
[Named recap release, exact reopens and timing](../Reports/REPORT-retrieval-rebuilds.md#direct-choices-open-published-recap-passages) · [Direct-read budget regression and repair](../Reports/REPORT-retrieval-rebuilds.md#rank-direct-recap-passages-before-transfer)

Classify recaps before lexical acquisition. Nominate tagged passages from
published terms and keep a verified name as scope for an exact bounded
passage read. Leave unprepared recaps unexplored and expose that coverage in
the search receipt. Keep unrelated non-recap sources eligible. Direct source
choices use the same recap classification and require a proper passage.
An optional Event match needs a verified containing passage before it can
nominate that span. Historical citation reopens keep their original evidence.
[Preparation and rollout gate](../Reports/REPORT-retrieval-rebuilds.md#whole-body-lexical-fallback-retirement)

After lexical discovery, the shared new ballot prefers an offered proper
section over an automatic whole nonrecap read of the same exact revision
and digest. If a larger read is needed, the existing metadata expansion
restores the whole option. Keep named and user-adopted sources in view.
Keep the whole-source fallback when scope or earlier reads leave no
proper section on the ballot. Apply deferral after current scope filters
and never on the already acknowledged selection's execution path. App
still validates the selected handle and current source authority before
issuing a grant. This lets mixed batches settle in the same order and
preserves the existing recovery path.
[Authenticated offers and controls](../Reports/REPORT-retrieval-rebuilds.md#distinguish-whole-article-offer-timing-from-writer-selection)

Jev selects a passage by its ordinary section handle. The current grant names
its exact catalog and section. One ordered Core batch reopens each consecutive
run of selected published ranges under refreshed access. A legacy read keeps
its position in a mixed group. App settles only the known prefix after failure.
The writer and saved citation viewer use the same commitments as direct recap
reads. Match a covered selection by exact geometry when published passages use
relative line numbers. Keep the broader candidate-ranking and cumulative
per-recap budget checks before qualifying passage-only retrieval for the cohort.
[Named lexical release and timing limits](../Reports/REPORT-retrieval-rebuilds.md#named-recap-lexical-discovery-uses-published-ranges) · [Live Build host partition](../Reports/REPORT-retrieval-rebuilds.md#host-partition-of-the-slower-build-turn)

Broad lookup needs passage nomination before source body I/O. The current
publication geometry contains the checked historical occurrences. The earlier
lexical-only ranking left them outside its first 32. The later ordinary
published-range Q09 turn acquired both occurrences and lost them at the
separate writer relevance decision. Preserve Q04's qualified Graph support
and carry admitted Q09 support into the writer packet. Apply work and return
limits after considering the available nomination signals, then record exact
passage grants and partial coverage when a limit cuts off evidence. [Geometry and nomination comparison](../Reports/REPORT-retrieval-rebuilds.md#what-publication-alone-would-preserve)

In the default serving mode, a registered recap with a coverage marker or
published recap passage annotations uses its annotated proper ranges.
A retained evidence extension can publish passages without rewriting
the original coverage marker. Such a source reports partial coverage.
Core considers up to four
waves and returns exact pins and matched terms. Buddy reuses its chronology
rule where campaign and session are verified for the exact source, then
opens at most 32 nominated ranges in the existing bounded batch. A partial
publication, work cap, or result cap leaves omitted ranges unexplored.
Discovery keeps the existing App search grant and observation. The selected
read still needs its own durable grant and exact reopen. Older unnamed
recaps without published passage geometry still use the legacy discovery path
until retained publication and ordinary Q04/Q09 qualification. The optional
Event mode keeps its existing source scope so a nonlexical Event can still
nominate a passage. Combining Event and bounded lexical nomination requires
an exact containing passage for Event matches outside the lexical shortlist.
[Core nomination boundary and measured work](https://github.com/Drakosfire/DungeonMind/pull/329)

The published-range pair reassembled one recap per turn across ordinary
acquisition despite zero whole-body requests. Discover using match metadata
when available. The ordinary execution adapter owns a shared counter for
Graph support, lexical and Event passage acquisition, direct recap choices,
and selected passage reads. Core checks the admitted proof and its full body
size in the existing metadata pass. Refuse any transfer that would bring the
sum for an exact recap revision and digest to its full body size. Charge
repeated transfers and reservations whose reads subsequently fail. Omitted
ranges stay unexplored. Term-only nomination consumes no prose budget.

Grant-before-read, authority checks and exact citation reopening keep their
existing owners. Keep exact discovery passages in the active navigation
owner after its observation commits. A later selected read can reuse those
bytes after its grant commits and a fresh access check confirms the same
catalog and source epoch. An epoch advance returns to ordinary bounded
reading. Automatic statement reads also reuse verified spans within the
same pinned revision, source epoch and audience. Explicit authored
attachments and user-initiated citation reopening have separate entrances.
Qualify the actual distinct byte union and cumulative transferred bytes, the exact
proofs that survive to the writer, and how often Jev decides evidence
relevance after the original selection. Keep broad activation gated on
both acquisition and evidence coverage.
[Exact reader qualification](../Reports/REPORT-retrieval-rebuilds.md#whole-body-lexical-fallback-retirement) · [Core reservation seam](https://github.com/Drakosfire/DungeonMind/pull/332)

For a finished source discussion with proper acquired passages and no
legacy saved-section vote, use the shared writer packet directly when it
contains published recap passages and fits the bounded writer envelope.
Build's captured draft belongs in the exact writer work frame and in the
same budget. Its presence alone requires no relevance vote. Account for
the complete input with the existing offline estimator. The
estimate plus at least 4,096 output tokens must fit 128,000. Packets outside
that scope go through the existing relevance decision. Exact writer
authorization commits the work frame and read identities, closes acquisition
and provides the recovery boundary. The saved-page owner still controls
related authored pages. Test identical cited support after reopening, one
exact draft in the provider request, duplicate delivery without provider work,
a forged over-limit authorization, and the ordinary over-limit fallback.
[Fixed and live Build measurements](../Reports/REPORT-retrieval-rebuilds.md#forward-bounded-build-passages-with-the-captured-draft)

The request-owned Plan opening keeps published passage matches that pass
the existing source scope. Their discovery batch has already applied its
work and result limits. The opening lexical shortlist still narrows legacy
sections. In the retained Session 5 Plan turn, the shortlist reduced 345
source offers to eight and dropped all four published passages, including
the top-ranked match and its exact supporting text. Keep the bounded
offers in the initial Jev decision without another discovery or expansion
call. Cutoff, source and campaign scope, and the prior-read filter continue
to apply. [Deployed miss and exact ballot](https://github.com/Drakosfire/DungeonMindBuddy/pull/5881#issuecomment-7407156179)

Apply an explicit session cutoff before the shared discovery body batch.
Reuse the capture's registered recap origin, revision and digest to establish
its session. Skip bodies for verified later recaps. Keep unknown and stale
placement eligible for the existing handling. Ordinary offer filtering still
uses the same cutoff after expansion. An explicitly adopted source reference
keeps its independent grant. The same discovery grant and observation own the
filtered capture. [Fixed cutoff comparisons](../Reports/REPORT-retrieval-rebuilds.md#skip-post-cutoff-recap-bodies-before-lexical-capture)

In the shared offer projection, supplement the keyword view for a standalone
cutoff when one campaign has a topical match through all three eligible
sessions ending at that cutoff.
Keep both the window's eligible matches and the existing keyword-qualified
alternatives. An endpoint-only view can hide relevant earlier passages.
Replacing the keyword view with the window can hide relevant alternatives.
Honor separate source or campaign hints and the existing expansion. An
excluded recap cannot establish continuity for an offer window.
[Q15 offer projection](../Reports/REPORT-retrieval-rebuilds.md#ordinary-q15-recovered-the-passage-and-lost-coverage-at-selection)

For a session cutoff, if the recap budget refuses a shortlist slot, prefer
an eligible adjacent match with a less-represented term in that same
revision's admitted shortlist spans. Sort once against the projected
shortlist before any refill. Use the narrower span on a tie. The existing
priority tier, exact proof, substantive cap, and physical limit still apply.
The term counts already come from nomination. They guide what to open.
The acquired prose determines evidence coverage.

For a standalone session cutoff with one verified campaign window, the
shortlist may replace a repeated term signature with a proper passage
from that exact revision and priority tier. Prefer a term absent from the
admitted shortlist and supported by fewer nominated source revisions.
Keep another passage with the repeated signature. Use that slot only
when the new passage would exceed the remaining byte allowance as an
addition and fits as a replacement. This uses existing nominations and
does not create another read, slot, or source grant.

After a Graph assertion grant, the shared reader opens its admitted text
support in one Core snapshot. Core plans up to four physical transfers from
one proof lookup. Each transfer is bounded by 128 spans and 256 KiB. The
source-wide byte count spans all four transfers and stays below each body's
size. The consumer settles in grant order and keeps recap evidence omitted
by a limit unexplored. An integrity or storage failure refuses the read without
retrying individual spans. Authorized non-recap support can still reopen from
the exact-read owner when its published proof covers the entire source. A user
reopening an existing saved citation can see the exact originally cited bytes
under current access. That explicit viewer path is outside retrieval and
writer inputs.
[Matched assertion acquisition](../Reports/REPORT-retrieval-rebuilds.md#exact-graph-assertion-batches)

Check both acquisition and admission on fresh ordinary routes. The first ballot has zero whole-recap offers, the committed grants and observed extents have zero whole-recap reads, and the exact provider inputs contain zero whole-recap text, including reassembly through adjacent selections. Count distinct and cumulative admitted bytes per source, and compare total writer packet size. Report partial coverage when bounded evidence leaves an unresolved gap. Qualify required evidence, a productive second hop and exact citation reopening before claiming the passage route is ready. The historical #5260 writer guard and #5320 geometry are evidence for parts of this contract. Passage-only acquisition is live. Near-whole coverage across passages and Graph support remains the cap release gate. Explicit recap attachments still need separate bounded selection. [Serving-branch audit](../Reports/REPORT-retrieval-rebuilds.md#serving-branch-recovery-sweep) · [Current release evidence](../Roadmaps/ROADMAP-shared-retrieval.md#prevent-near-whole-recap-reads)

The capped lexical search keeps the existing term-ranked shortlist and
exact section catalog. When several shortlisted ranges from one revision
would exceed its remaining substantive or physical allowance, that revision
tries its smaller ranges first within the same chronology or rare-name
priority tier. Other revisions keep their slots. The shared reservation
owner authorizes each transfer. The ordering check performs no reads and
does not consume the allowance. The fixed Q10 replay kept the 951-byte
covering range and reduced the transferred union from 3,568 to 2,715 bytes
for that revision. The ordinary retest recovered both lost items with the
same five Jev calls. Q10 still lacks one required item.
[Retained Q10 evidence](../Reports/REPORT-retrieval-rebuilds.md#smaller-contended-ranges-restored-q10-coverage)

The last Q10 witness fits within a 635-byte published passage and the
existing shared allowance. Its lexical rank was 188, before the 32-slot
shortlist. The later direct grant reused a different exact passage from the
same source. Keep the bounded transfer and reuse rules. Qualify selection
changes by the evidence their slots make available under the unchanged cap.
[Exact shortlist replay](../Reports/REPORT-retrieval-rebuilds.md#q10s-last-item-fell-outside-the-lexical-shortlist)

The old Q10 section retained more term signal than any of its five
published children. A complete-line prefix of 3,829 bytes retains that
signal and all six required ranges under the cap. Require an exact new
proof, cap eligibility and ordinary writer evidence before retaining a
broader bounded publication range. Its priority must account for the
physical and substantive budget it shares with the child ranges.
[Historical section geometry](../Reports/REPORT-retrieval-rebuilds.md#the-earlier-q10-result-used-one-larger-exact-section)

The isolated publication preserved all original pins and verified the nine
bounded prefixes exactly. Publishing them alone took useful candidates out
of Q09 and Q10. Scanning prefixes first recovered Q07 and Q10 lexical
coverage and still lost two Q09 items. Core's term scan uses the cumulative
same-source range-width limit before reading indexed terms. Keep that limit
on text transfer. Qualify an independent metadata work bound and verify
shortlist coverage before changing it in the term reader.
[Exact Core and Buddy replay](../Reports/REPORT-retrieval-rebuilds.md#published-prefixes-expose-a-core-term-scheduling-regression)

Keep the existing term schedule and the 32-slot limit. All-row metadata
replay changed the shortlist and lost previously available evidence on
Q07, Q08 and Q10. The held cap candidate can refill a slot predicted to
fail the actual attempt budget with an adjacent, disjoint term match from
the same exact source revision. Preserve the successful original order
and the existing priority tier. Core still verifies and charges each
transfer. The wider evidence set stays partial and can reduce allowance
for later reads. An ordinary Build Q10 check delivered all six required
items with the same five Jev calls and four source groups. Gate activation
on the remaining ordinary cases, surfaces and serving cohort.
[Refused-slot replay](../Reports/REPORT-retrieval-rebuilds.md#reuse-a-slot-the-recap-budget-would-refuse)

Keep optional section tails out of the ordinary term schedule. A confirmed
standalone cutoff can use one term-only batch for section tails from
already corroborated revisions when the ordinary window swap has no
eligible replacement. A tail cannot establish the window. It can replace
one slot only within the same exact revision and priority tier, while
preserving the existing matched terms and fitting both byte allowances.
Retain the original shortlist when no swap qualifies. The held controls
preserved Q16's ordinary swap without a secondary lookup and recovered a
newly coverable Q14 item. Measure the added lookup and writer-ready result
in an ordinary turn before activation.
[Section-tail qualification](../Reports/REPORT-retrieval-rebuilds.md#keep-q14-publication-separate-from-term-scheduling)
[Ordinary Q10 qualification](../Reports/REPORT-retrieval-rebuilds.md#ordinary-q10-reached-all-six-required-items-after-refill)

The opening source offers in 19 retained Build ballots contained labels and
matched terms and carried zero prose preview bytes. The lexical owner still
opens the ranges to build exact selectors and derive App's matching and
distinctiveness rank. Of 214 ranges opened during seven Build searches, 181
later had an exact body or same-pin direct observation. A deferred offer
should use the proof pin until selection. Verify mixed legacy membership,
Plan's line label and matched terms against the existing offer, then bind
the same exact selected citation and retain reuse between selected reads.
[Offer audit](../Reports/REPORT-retrieval-rebuilds.md#unopened-offers-in-the-retained-build-ballots-carry-no-prose)

### What every successor must preserve

After intent and access are settled, the coordinator owns offer construction, selection, acquisition, progress and the handoff to the writer. A surface supplies its authorized scope and constraints. Given the same question, scope, source revisions and prior evidence, all three surfaces must produce equivalent eligible passages and apply the same progress and finish rules. A difference required by page access, scene visibility or requested source scope belongs at that boundary. Verify the first ordinary ballot and the final writer packet on each affected surface. Calling the same loop did not ensure either property in the previous migration.

Count progress in newly usable evidence. Once the writer has an exact passage, remove it from subsequent offers, including lexical matches. A newly eligible passage from a previously searched recap can still add support. Keep discovery and writer admission distinct. Demonstrate how the bounded writer packet preserves the required evidence. Exact reopening of everything selected proves integrity. Coverage also depends on what the system offered and what Jev chose.

Treat execution order within a mixed Graph and source ballot as part of the
shared recap cap. Three captured turns opened Graph support before lexical
discovery and excluded five otherwise eligible lexical witness intervals.
Reopening those five under an empty allowance does not establish that Graph
support survives the opposite order. Qualify both proof sets and final packet
coverage on held committed selections. Preserve grant-before-read and recovery
at each owner. Keep publication gaps, nomination and shortlist exclusions
separate from this allowance decision.
[Exact replay and review](../Reports/REPORT-retrieval-rebuilds.md#exact-lexical-replay-locates-thirteen-missing-intervals)

Recheck the value of a final relevance vote on mixed settled evidence. In the
registered Build Q09 run, one automatic non-recap full-document read forced a
vote over 39 acquired reads. The vote dropped a necessary verified excerpt.
An offline bounded passage projection recovered the missing item with the same
Graph support and more than doubled the evidence frame. Qualify a bounded
admission rule on the actual writer input. Keep explicit attachments and any
required saved-page context under their authorized owners, and verify packet
size, evidence coverage, exact reopening and recovery before removing the vote.
[Observed failure and offline projection](../Reports/REPORT-retrieval-rebuilds.md#registered-build-run-failed-coverage-and-latency-qualification)

### How a change earns adoption

Use the existing harness, manifests and traces. Compare the release candidate with both its serving parent and the last implementation qualified for the behavior being changed. Identify the ordinary entry point, surface, source revision, model, budget and clock boundaries for each comparison. Where those differ, record the observed difference and use a matched comparison before assigning a cause.

- **Evidence.** Trace a lost witness from authorized source through offer, selection, committed observation and writer packet. Fix the first boundary where it disappears. A paragraph absent from every ballot requires a nomination change. A passage offered ten times without selection requires examining the information Jev actually saw. After a repeated miss, locate that boundary before another full cohort or ranking experiment. Keep Gold local and verify the general change on unseen cases.
- **Speed.** Preserve six seconds as the optimization target. For the registered 15-question cohort require 15 writer-ready contexts, all 72 required items, exact reopening of every offered citation and median dispatch-to-writer-ready ≤6.54 s. Keep the productive second hop and report the slowest case. Pair this ordinary measurement with a fixed-selection replay to distinguish cost per batch from number of batches. Record Jev calls, selected batches, grant and outcome commits, packet size and writer-ready latency. A component saving qualifies that component only. The historical 5.85 s Plan result is evidence for Plan; Build and Play require their own ordinary-route proof.
- **Critical path.** Report dispatch-to-writer-ready wall time and distinguish exclusive host work, provider waits and unaccounted time. Mark nested and overlapping spans. Measure source preparation by policy lookup, identity resolution, source verification, Graph preparation and App settlement. Separate locked load, codec and validation, write and commit inside settlement. Count necessary model calls and any extra calls caused by repeated offers or decisions. Support a bottleneck claim with measured critical-path time on an ordinary route. Use the [Buddy handoff](../Plans/HANDOFF-RETRIEVAL-buddy-event-passage-consumer.md#intent-order-and-preparation-timing) for the focused preparation checks.
- **Serving and retirement.** Inspect the candidate's actual caller and writer proof against the qualified source. Verify that validated-prefix reuse, work-binding reuse, batch acquisition and final-batch closure are reached on fresh turns. Preserve saved user data and forward recovery for current and interrupted turns. Verify older-image readers when explicitly required. Remove superseded fresh producers as their last callers move. Record the deployed revision and signed-in route evidence separately from branch merges and isolated qualification. A dogfood release with an open gate carries that gap forward alongside the last qualified baseline.

The [regression ledger and release map](../Reports/REPORT-retrieval-rebuilds.md#regression-ledger) record the failures behind these requirements. Keep the [qualified performance wins](../Reports/REPORT-retrieval-rebuilds.md#qualified-retrieval-performance-wins) current as work is batched, reused or made concurrent. Record which work disappeared, the measured boundary and the exact output and recovery checks. Retrieval experiments stop at the verified writer-ready packet with writer transport off. Amend this decision and the affected benchmark contrast before adopting a successor that needs a different invariant.

## Trace the whole turn from Send to visible reply

The [shared retrieval execution roadmap](../Roadmaps/ROADMAP-shared-retrieval.md) captures the goal, the observability gate, and the evidence required before moving to the next slice.

The Send-to-saved-reply study records the traced boundaries, unallocated time, and the qualification evidence still needed. It links the deployed images, joined Build, Plan and Play traces, and the paired diagnostics measurements with their uncertainty. [Findings and corrective order](../Reports/REPORT-send-to-saved-reply-observability.md#findings) · [Cross-surface coverage and remaining verification](../Reports/REPORT-send-to-saved-reply-observability.md#cross-surface-coverage-and-remaining-verification) · [Production matrix](../Reports/REPORT-send-to-saved-reply-observability.md#current-signed-in-matrix) · [Ordered turn ledger](../Reports/REPORT-send-to-saved-reply-observability.md#ordered-production-turn-ledger) · [Build ledger with activity GETs](../Reports/REPORT-send-to-saved-reply-observability.md#reconciliation-on-the-current-source-path) · [Paired diagnostics with ordinary polling](../Reports/REPORT-send-to-saved-reply-observability.md#current-serving-image-repeat-with-ordinary-polling) · [Paired diagnostics with controlled polling](../Reports/REPORT-send-to-saved-reply-observability.md#current-source-pairs-with-controlled-polling) · [Tracing cost with terminal contention](../Reports/REPORT-send-to-saved-reply-observability.md#paired-timing-with-a-competing-terminal-history-read)

Use the ordinary signed-in Build, Plan and Play routes. Trace one correlated turn and attempt across the browser, server, App, Core and provider boundaries. Keep two distinct measurements. Retrieval experiments stop at the verified writer-ready packet with writer transport off. Product delivery evidence follows the real response through rendering and a saved transcript. Keep the retrieval clock and six-second target separate from Send-to-visible timings.

| Boundary | Record |
| --- | --- |
| Browser Send to request | Send gesture or submit-handler entry, with the available boundary labeled. Record request assembly, local draft reservation and identity checks, waiting on browser work, and request dispatch. Include a correlated terminal outcome when a submitted request is blocked before dispatch. |
| Request to first model call | Record server ingress, authentication, durable acceptance and claim, intent-input preparation, App authorization and actual transport entry. Record the first response capture separately. A policy decision, attempt authorization and outbound network entry are distinct events. |
| Intent through retrieval | For every decision, record its purpose, transport entry, response capture and acknowledged result. Identify intervening work by owner, including placement, scope, source and Graph preparation, catalog scans, selected source reads and settlement. Split App time into connection or pool wait, locked load and row transfer, codec and validation, SQL write, acknowledgement and commit. Record calls, physical reads, grants, outcomes, SQL and durable commits separately. |
| Writer-ready through delivery | Record verified packet readiness, writer transport, first usable answer fragment produced, terminal response outcome and durable reply settlement on the server. On the browser, record first usable fragment received, first reply DOM update observed at a frame, terminal payload received and verified reply rendered from the saved transcript. Use the route's actual streaming or terminal-only behavior. Progress frames, response headers and a pre-paint callback measure different events. |
| Failure and recovery | Preserve the last reached milestone and classify cancellation, failed admission, failed or interrupted stream, timeout, retry and recovery. Record the visible failure or recovery state and correlate later attempts separately. A missing event is unknown. A route that deliberately skips a stage records it as skipped. |

Use monotonic elapsed time within each process. Join browser and server capture through the existing request, turn and attempt identities. Use measured clock alignment and report its uncertainty when attributing time across processes. Keep separate intervals where alignment is unavailable. Compare ordered milestones against wall time. Attribute exclusive work, overlapping spans, provider waits and unexplained time; retain gaps and name the next probe needed for the largest one. Report every repeated operation as a count and a duration at the owning boundary, including its purpose when it changes a latency claim.

Reuse the current browser marks, agent trace and [latency waterfall](../../evals/README.md#latency-waterfall). Send only allowlisted timing and outcome metadata through existing host diagnostics. Keep prompts, responses, Gold and source text in their existing owners. The measurement itself must add zero App or Core reads, durable writes and provider calls to an ordinary turn. Keep capture bounded and attach it to existing turn artifacts.

The host trace's `jev_transport` rows use the durable provider attempt ID and offsets from the server trace start. Dispatch marks entry to the wire transport. Response headers mark the transport return, acknowledgement marks the existing App callback's success, and body completion marks consumption by the existing SDK reader. The headers-to-body interval on a streamed response includes the acknowledgement wait. An interruption can leave later milestones absent. The retention count records when the bounded log omits attempts.

The shared writer records `writer_timing` offsets from that same server trace clock. `ready` follows exact SDK request authorization and matches the writer-off stop boundary. Wire entry, response headers, the first usable Build preview, SDK result, accepted reply capture and durable completion each have their own mark. A terminal-only reply first becomes usable after completion. The browser's Build context-ready notification occurs before SDK authorization and measures the delivery signal. Use the server ready mark for the verified packet. Keep the last completed milestone visible when the writer fails.

The host trace's `app_storage` rows cover foreground admission and claim, fenced settlement, prepared-prompt capture, writer reply capture and writer completion. Each operation has a wall interval and the counts and elapsed times observed on the existing App connections in that scope. SQL categories come from driver result tags. An `executemany` is counted as a batch, and a `SELECT` tag can include a function or a data-modifying CTE. Count successful top-level commits and rollbacks by their returned PostgreSQL command tags. Locked load, Turn decoding and validation, execution validation, and write/readback are inclusive owner spans that may contain SQL or one another. The Build source materialization callback has its own inclusive span within settlement. It runs between the App transactions and includes external preparation. The scope excludes background lease renewal and App work outside these operations. The primary allowlisted log record carries up to 80,000 UTF-8 bytes in the rotating `json-file` sink. If the direct-source child intervals exceed the primary budget, one companion record can carry up to 16,000 UTF-8 bytes in the same sink. Join by trace ID and verify the durable turn and attempt where present. Match the zero-based App row index, operation, and parent offsets before accounting for the child intervals. Use both records' original counts to identify omissions and report any residual explicitly.

Qualify one ordinary anchored control and one source-required turn per surface through both browser entry and the correct terminal UI state. Use existing controlled transports to verify milestone ordering, scope and attempt correlation, streaming and terminal-only replies, cancellation, failure and supersession without paying for a retrieval benchmark writer. Keep a real signed-in production observation separate. Report Send→first usable reply and Send→saved transcript render, plus the dispatch→writer-ready subset, for comparable successful turns. For failures, report Send→visible failure and the last confirmed stage. A server or benchmark-only trace cannot qualify a user-visible latency claim. See the [current observability gaps](../Reports/REPORT-retrieval-rebuilds.md#send-to-reply-observability-gaps).

## Justify every step after Send

Once the ordinary route has correlated Send-to-reply observability, begin the review assuming every step after Send is needless latency. This applies to first-time work as well as repeated work, including browser staging, admission, model calls, retrieval, writing, settlement and rendering. An existing contract or implementation is a starting point for tracing the step's purpose. The burden of proof stays with retaining the step on the critical path.

For each step, record its owner, what it contributes to the verified context package or delivery, and its exclusive wait and operation counts. Show what changes when it is bypassed in a controlled comparison. Context work must improve usable evidence, exact citation support or packet construction. An authority or durability check must enforce a specific invariant at the boundary that owns it. Delivery work must advance the requested visible or saved result. If a step is necessary, show why it must run at that moment and what the cheapest equivalent proof or result is.

Delete work with no demonstrated contribution. Reuse a proof that still holds. Combine or overlap required steps when their dependencies permit it. Require runtime evidence for the resulting path, with the same authorized scope, required evidence, exact citation reopening and recovery. Choose the fastest measured path that meets those requirements. When evidence quality differs, show the change in usable evidence and exact citation support alongside the latency change. Preserve failures and unknown spans. When instrumentation is missing, close the measurement gap before claiming a step is cheap or a removal is a win.

### Ordinary retrieval decision table

The table follows an ordinary conversation Send. An **anchored** turn can answer from admitted dialogue, editor content, the saved Plan or the current Run. A **source-required** turn needs a specific additional source or Graph fact. A user-selected external reference still follows its exact read owner. Bound actions such as Confirm and Apply use their own action owner. [Ordinary action rules](#the-ordinary-path) · [Action catalog](../../evals/plan-authoring-benchmark.md#action-catalog)

These signed-in witnesses locate the routes. They use separate serving revisions, requests or provider results and include the live writer. Read the clocks independently. POST starts at server ingress. Send starts at the browser submit handler. The writer-off gate starts at dispatch and ends at verified writer-ready. Driver tags include read-only commits. Materializations count timed physical work scopes. A selection can produce several grants or materializations. [Interval and clock accounting](../Reports/REPORT-send-to-saved-reply-observability.md#ordered-production-turn-ledger)

| Witness | Send → dispatch / saved DOM | POST → first Jev / writer-ready | Jev / materializations | Foreground SELECT / commit tags |
| --- | ---: | ---: | ---: | ---: |
| Build anchored, title on `0fa349969ba` | 6.4 ms / 10.110 s | 1.687 / 4.726 s | 2 / 0 | 387 / 37 |
| Build source, recap on `0fa349969ba` | 7.3 ms / 54.306 s | 1.990 / 37.727 s | 5 / 1 | 938 / 87 |
| Plan anchored, title on `74b14d64bfd` | 477.7 ms / 24.747 s | 3.348 / 17.299 s | 2 / 0 | 223 / 38 |
| Plan source, recap on `75b9c5fae52` | 443.3 ms / 38.884 s | 2.636 / 27.205 s | 3 / 3 | 376 / 58 |
| Play anchored, saved scene on `b5dc7c45ef2` | 6.8 ms / 10.673 s | 2.718 / 5.519 s | 1 / 0 | 156 / 28 |
| Play source, recap on `b5dc7c45ef2` | 1.7 ms / 52.112 s | 5.398 / 39.211 s | 3 / 2 | 508 / 60 |

The Build anchor recognized the draft heading and left the saved title unconfirmed. The Plan anchor retained no preparation or materialization rows. The corrected Play anchor selected discussion and skipped both preparation owners. The earlier Play saved-heading route ran preparation and acquired no fresh bodies. Each listed source reply reopened its supporting recap. The Build run reopened all four displayed citations, Plan's receipt supports one reopen, and the Play receipt supports an exact quoted sentence. Those checks leave evidence coverage and the contribution of a second hop open. [Build](../Reports/evidence/live-build-ballot-schema-0fa349969ba.json) · [Plan anchor](../Reports/evidence/send-to-saved-reply-ledger-v1.json) · [Plan source](../Reports/evidence/live-shared-prompt-activity-75b9c5fae52.json) · [Play](../Reports/evidence/live-play-source-scope-b5dc7c45ef2.json)

#### Send, admission and preparation

For a fresh Build turn with an editor draft, claim, trace start, and draft
capture already commit together. Reuse the claim readback for the typed draft
append while that transaction still holds the Turn row. The trace insert does
not change the row. A transaction-authorization callback can change what is
current, so that path loads the Turn after the callback. The draft hash and
saved basis must still match, both append checks must see a live claim, and a
failed capture must roll back the claim and trace together. [Claim and capture
owner](../../src/application_state/agent_conversation/service.py) · [Atomicity
and duplicate-claim checks](../../tests/test_surface_native_build_decision.py) ·
[Fixed and deployed claim comparison](../Reports/REPORT-retrieval-rebuilds.md#reuse-the-build-claim-readback-for-draft-capture)

| Material step and owner | What the ordinary route does and what it costs | Decision and regression check |
| --- | --- | --- |
| Browser Send in `WorldPlanAgentConversation.submit` or Play's `submitPlay` and `dispatchSavedPlayTurn`. [Browser owner](../../apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx) | Build captures editor and submission context. Plan can verify a committed document revision before dispatch. Play carries the Run context. The server consumes the resulting request and the browser retains request identity for reconciliation. One signed-in Plan revision GET occupied 274.6 of 280.7 ms before dispatch and logged 21 SELECT and six read-only commit tags on its own host receipt. [Joined GET](../Reports/REPORT-send-to-saved-reply-observability.md#ordered-production-turn-ledger) | **Reuse a verified working basis** while the document ID, committed revision, Run target and World match. A stale editor revision can point at a different paragraph, and an active pointer can move after local capture. Keep the server's exact binding check and the browser's recovery identity. Establish whether a pre-Send or already retained revision proof can serve without accepting a stale basis. |
| POST ingress and hosted authority in the agent route, then `execute_agent_turn`, `_accept_world_turn` and the App claim. [Route](../../apps/live_control_server/routes/agent.py) · [Turn owner](../../apps/live_control_server/services/agent_turn_service.py) | All surfaces check the request principal, bind the active conversation and work, then accept a durable request and claim a live attempt before provider entry. Earlier source samples logged 61/11/7 Build, 44/9/9 Plan and 49/12/9 Play SELECT/mutation/commit tags across named pre-first-Jev App rows. These totals also include prompt and provider lifecycle work. [Pre-dispatch attribution](../Reports/REPORT-send-to-saved-reply-observability.md#app-work-before-first-dispatch-in-production) | **Retain one durable accepted request and live claim.** A duplicate Send must resolve to the same entry, an expired worker must lose the right to append, and an interrupted worker must leave a durable attempt to reconcile. Browser identity cannot fence another worker. Use the active pointer and claim owner at admission. Delete repeated identity resolution where its World, principal and basis remain bound. |
| Opening context and intent in Build's harness, Plan's `_interpret_opening_intent` and Play's opening selection in `PlanJevDriver`. [Build](../../apps/live_control_server/services/build_jev_harness.py) · [Plan](../../apps/live_control_server/services/plan_jev_harness.py) · [Play](../../apps/live_control_server/services/plan_jev_driver.py) | The first decision consumes the user request and already available dialogue and surface state. It chooses the intended work before new acquisition. On a local Plan continuation a full history path returned one earlier turn in 9.65 ms, four SELECTs and one read-only commit. Two Play fixtures read empty history in 6.4–6.5 ms each. Production Plan's earlier 3.419 s pre-acceptance gap remains unattributed at this granularity. [Admission fixtures and limits](../Reports/REPORT-send-to-saved-reply-observability.md#local-admission-call-attribution) | **Retain one decision when work is ambiguous.** An edit and a chat answer can share the same words. The admitted intent determines which owner can proceed. Reuse it on recovery of the same request and attempt. Reuse already admitted dialogue by exact context and revision. The next proof for history cost is the actual conditional read and returned row count on the ordinary route. |
| Post-intent placement and source need in Build's scope ballot and actual Plan requested-work path. Play's admitted intent decides whether its driver prepares sources. [Build scope owner](../../apps/live_control_server/services/build_pending_source_scope.py) · [Plan harness](../../apps/live_control_server/services/plan_jev_harness.py) · [Play selection](../../apps/live_control_server/services/plan_jev_driver.py) | A Build anchor on `6b03ecc1821` took 2.290 s from intent append to scope resolution, including one more Jev request and its App lifecycle, then 313.3 ms for one prior-body check. The Build placement fixture asserts an acknowledged intent before the placement gate. A Plan recap took a separate Graph-need decision. Corrected Play saved-scene discussion used one opening call and no source preparation. [Build trace](../Reports/REPORT-send-to-saved-reply-observability.md#saved-context-controls-across-surfaces) · [Placement controls](../Plans/HANDOFF-RETRIEVAL-buddy-event-passage-consumer.md#intent-order-and-preparation-timing) · [Play contrast](../Reports/REPORT-send-to-saved-reply-observability.md#corrected-play-intent-live-acceptance) | **Gate placement on a placement-dependent edit. Skip acquisition when the admitted scope is sufficient.** A missing insertion target can put an edit in the wrong place. Clarify only when it blocks the edit. A later Jev call must resolve a remaining scope or target question using the admitted intent and any newly resolved target or evidence. When the first choice and saved binding already settle scope, test a one-decision continuation with unchanged grounding and authority. |
| Source and Graph preparation in `plan_source_turn.prepare_source_and_graph`. Build's pending source owner, Plan's `settle_graph_need` and Play's deferred query keep their own admission and settlement. [Shared preparation](../../apps/live_control_server/services/plan_source_turn.py) · [Build](../../apps/live_control_server/services/build_pending_source.py) · [Plan](../../apps/live_control_server/services/plan_graph_need_dispatch.py) | The admitted need and pins give the next ballot a verified source authority and prepared Graph binding. One Plan source run spent 379.4 ms resolving source authority and 1,307.9 ms in the statement query after Graph-need. Corrected Play's source preparation was 4.121 s versus zero in its saved-scene control. The controlled Build source preparation was 80.9 ms, including 69.8 ms in App outside measured callbacks, versus a 0.8 ms anchored exit. The older 747 ms cohort median has no matching breakdown. [Plan](../Reports/REPORT-send-to-saved-reply-observability.md#current-plan-source-turn) · [Play](../Reports/REPORT-send-to-saved-reply-observability.md#corrected-play-intent-live-acceptance) · [Build](../Plans/HANDOFF-RETRIEVAL-buddy-event-passage-consumer.md#intent-order-and-preparation-timing) | **Use one preparer after authorization and reuse exact bindings.** A different World, source or Graph revision, authority epoch or requested scope invalidates the relevant binding. An expired claim or revoked access refuses admission. Recovery can reopen the committed basis and continue without selecting a newer head. Keep the surface policy and settlement that identify which basis won. Measure the locked load, decode, write and commit before proposing changes to App settlement. |

Plan uses the opening work choice `clarify` when the author must resolve the
request before retrieval. The source choice distinguishes current context,
a saved authored Page, and outside evidence. Only the outside-evidence path
can ask whether it also needs Graph facts. A recap or Rules question can still
need its own source when Graph is unnecessary. Saved and conversation-only
controls must skip fresh corpus and Graph preparation. Retained Graph
decisions are verified against the ballot recorded for the attempt.
[Plan ballot checks](../../evals/plan-authoring-benchmark.md#plan-authoring-and-conversation-only-cohort)

#### Evidence selection, acquisition and recovery

Graph discovery still asks Core which assertions the current query may offer.
An assertion admitted by this query can reuse a wire digest computed when the
same immutable record was offered before. The shared preparer keeps digests
for one Graph snapshot, keyed by World, revision, schema and payload hash.
It verifies membership in the actual parsed snapshot before looking up a
digest and retains at most 8,192 hashes. Current access, Core admission, scoped
labels and witnesses run per query. Selected reads still validate the exact
grant and evidence. [Shared Graph reader](../../apps/live_control_server/services/native_graph_reads.py) ·
[Digest parity and revision checks](../../tests/test_native_plan_assertions.py) ·
[Pinned and deployed offer timings](../Reports/REPORT-retrieval-rebuilds.md#reuse-immutable-graph-offer-digests-across-surfaces)

| Material step and owner | What the ordinary route does and what it costs | Decision and regression check |
| --- | --- | --- |
| Offer projection and candidate catalog in `PlanJevDriver`, `NativeBodyNavigation.offered` and `native_object_navigation.object_candidates`. [Driver](../../apps/live_control_server/services/plan_jev_driver.py) · [Source navigation](../../apps/live_control_server/services/corpus_source_navigation.py) · [Graph navigation](../../apps/live_control_server/services/native_object_navigation.py) | The controller consumes eligible handles and the scope of already examined or admitted evidence. One retained Build source pass spent 3.043 s in settled offer projection after a selection. Stable ordered offers and updated read exclusions affect which passage gets selected. Saved-only exits avoid fresh offers. [Source selection ledger](../Reports/REPORT-send-to-saved-reply-observability.md#source-and-graph-ownership) | **Reuse the exact catalog within the admitted epoch.** Change in authority, scope, source or Graph pins, or newly admitted or unavailable evidence invalidates the affected offer set. Keep newly eligible sections available. A duplicate of an already received exact extent adds no evidence. Measure physical catalog opens and compare the first ballot and ordered follow-up offers before deleting or merging work. |
| Retrieval Jev decisions in `PlanJevDispatch.authorize` and `acknowledge`. [Shared controller](../../apps/live_control_server/services/plan_jev_dispatch.py) | The first acquisition ballot consumes the authorized scope and eligible offers. A follow-up consumes newly admitted evidence or a reported gap and chooses the next acquisition or closure. In the deployed Build witness, five Jev transport windows totaled 4.583 s from dispatch to SDK result. This includes overlap with App callback work. Plan's three dispatches on the earlier traced source route began at 2.051, 4.430 and 16.027 s on the POST clock. The middle call retained its body and lacked an SDK result mark. [Build receipts](../Reports/evidence/live-build-ballot-schema-0fa349969ba.json) · [Plan dispatch](../Reports/REPORT-send-to-saved-reply-observability.md#current-plan-source-turn) | **Require every continuation to change the next action.** The batch choice controls which exact handles can be read. The next ballot earns its wait by consuming a new fact or pursuing a specific gap with an eligible new read. Repeating a failed choice or a finish already earned adds no evidence. Verify a productive second hop by tracing its new extent to a used writer citation. The live materialization counts alone cannot prove that. |
| Ballot validation and acknowledgement in App. Pending Build uses `authorize_pending_native_retrieval` and `record_pending_native_selection`. Plan and Play use `authorize_plan_jev_provider` and `record_plan_jev_retrieval_selection`. [Boundary decisions](#jev-retrieval-ballot-admission-and-recording) | App binds the actual request and the later protected response to the current claim, World and scope. Four Build operations took 1.892 s on `0fa349969ba`, with twelve connection opens and four commits. #5792 removes the second full Turn codec and #5795 removes the separate schema connection in each ordinary Build admission. The ordinary locked decode and exact input and result proofs still run. [Production evidence](../Reports/REPORT-send-to-saved-reply-observability.md#after-moving-the-schema-guard-onto-the-write-connection) | **Keep one durable authorization before entry and one chosen outcome before acquisition.** An uncertain send must be distinguishable from an unsent request. A foreign response or stale scope must refuse selection. App can compare the new request or result against the already verified locked state. A fresh transaction or open callback requires fresh proof of equality. Check the live schema on the guarded write connection before acquiring locks. Retain current access and claim checks around proof. |
| Protected prompt capture and SDK-entry acknowledgement in the shared collector and App lifecycle. [Collector](../../apps/live_control_server/services/agent_context_trace_collector.py) · [Dispatch proof](#app-proof-of-captured-dispatch-bytes) | The verifier consumes the exact captured bytes and the admitted provider identity. On the cross-surface recap check there were five/four/four prompt captures totaling 1,324.8/529.7/849.1 ms on Build/Plan/Play. Each capture logged two connections, six SELECT tags and three commits. An entry acknowledgement belongs to the actual transport transition. [Cross-surface captures](../Reports/REPORT-send-to-saved-reply-observability.md#batched-prompt-reference-and-authorization-activity) | **Preserve capture and one-shot entry while deleting unrelated trace work.** Compare the one matching observation and its digest, combine its reference with existing authorization activity, and keep the entry and outcome evidence on their proper side of the network call. A stale attempt or altered dispatch bytes must refuse. Check narrow result transfer and exact request bytes before changing storage queries. |
| Ordinary context snapshot in `TurnContextTraceStore.append`. [App trace owner](../../src/application_state/agent_conversation/context_trace_store.py) | The trace consumes the saved snapshot. The generic append also reconstructs execution. Reusing #5284's predicate removed one SQL statement, with identical observations and a 0.281 ms median paired component saving in a local split-checkpoint fixture. [Paired evidence](../Reports/REPORT-retrieval-rebuilds.md#count-trace-snapshots-whose-execution-result-has-no-consumer) | **Remove reconstruction when the append has no execution consumer.** Keep the live claim, trace identity and earlier-turn lookup. A same-turn retry can use its earlier passage only with the current execution's matching inclusion. Execution readers still reject a corrupt checkpoint. Qualify the same-turn retry route before restoring this removal. |
| Grant, physical read and observation in `NativeBodyNavigation` and `read_selected_objects`. The shared loop groups corpus handles in `selected_corpus_batches`. [Corpus reader](../../apps/live_control_server/services/corpus_source_navigation.py) · [Graph reader](../../apps/live_control_server/services/native_object_navigation.py) · [Batch coordinator](../../apps/live_control_server/services/native_retrieval_runtime.py) | One earlier Graph grant-to-observation handoff respectively took 1,337.1/702.1/895.9 ms on Build/Plan/Play. Those windows include materialization and current-access work, and exclude the preceding grant and following App observation. #5491's matched 12-pin direct-body comparison reduced median materialization from 851 to 288 ms with identical ordered digests. The ordinary follow-up decisions still determine how many groups are opened. [Graph handoff](../Reports/REPORT-send-to-saved-reply-observability.md#selected-graph-grant-to-observation) · [Fixed body batch](../Reports/REPORT-retrieval-rebuilds.md#qualified-retrieval-performance-wins) | **Batch exact reads under one granted scope and settle one ordered outcome for that batch.** Grant must be durable before I/O. After I/O the access and claim fence can change. Persist the individually verified successes and failures so a crash cannot silently rerun a partially observed batch. Release App locks during reads and reuse exact authorized spans. Reuse admitted extents after checking current access and claim. Honor explicit source or current-revision requests through their read owner. Preserve exact reopening and varied batch sizes. |
| An empty bounded Graph support result in `_bounded_assertion_passages` and `_read_assertion_text_span`. [Shared Graph reader](../../apps/live_control_server/services/native_graph_reads.py) | The fallback distinguishes an eligible whole non-recap proof from an unavailable exact span. A fixed Q06 replay removed 80 fallback catalog calls and 320 SQL execute calls with the same ordered 402 observations and 80 unavailable assertions. Median reader time was 587.2 → 112.8 ms on the read-only fixture. | **Reuse Core’s classification for a recap refused by the current batch’s transfer reservation.** This proof lasts only for that pinned batch. A fresh batch checks authority and classifies its own exact support. Keep the fallback for unknown misses, where a whole non-recap proof can still be eligible. Verify exact evidence and the same refusal after a failed or capped read. [Matched replay](../Reports/REPORT-retrieval-rebuilds.md#shortlist-source-prevalence-recovered-the-repaired-catalogue-losses) |
| Source activity and progress capture in `observe_native_retrieval`, the trace collector and browser activity feed. [Progress owner](../../apps/live_control_server/services/native_retrieval_activity.py) | These records let activity and diagnostic readers identify the read stage and outcome. Two progress appends on one Build recap took 379.351 and 43.786 ms, each with four SELECTs and one commit. The shortest useful comparison holds the exact selected-source grants and outcomes fixed. [Progress partition](../Reports/REPORT-send-to-saved-reply-observability.md#live-source-progress-capture) | **Co-locate or defer progress when the grant or outcome already proves it.** Keep the durable grant, observation and recovery reference. Before removing a progress write, check the signed-in activity view on running, successful and interrupted turns. A distinct visible state can earn a mark without requiring another blocking database transaction. |
| Shared batch finish and recovery in `conclude_final_batch`, the App closure producer and checkpoint append. [Closure decision](#locked-selected-source-batch-closure) · [Append owner](#keep-durable-append-work-proportional-to-the-new-events) | A successful prospective finish consumes the settled grant outcomes and closes without a finish ballot. A retained Build close took 1,409.1 ms, including 871.3 ms in disjoint decode, validation and binding. #5753 removed the second binding. A signed-in Plan close took 245.5 ms in its own run. Checkpoint appends store the suffix rather than rewriting the prefix, and recovery reconstructs the committed sequence. [Build closure](../Reports/evidence/live-build-locked-batch-closure-0e273269450.json) · [Plan closure](../Reports/REPORT-send-to-saved-reply-observability.md#current-plan-source-turn) | **Keep one durable closure outcome after a qualified batch.** It may share an observation or writer-authorization commit if the same transaction proves the outcome and preserves interruption recovery. A missing or revoked selected read cannot witness a successful finish. Current App must verify the committed grant and observation set and distinguish a partial batch. Reuse the admitted prefix and exact success rows. A changed event sequence, pointer, revision, attempt or expired claim invalidates reuse. Recovery must resume after the last committed observation without appending the same closure twice. |
| Claim renewal in `renew_turn_claim` and the active Plan session. [Lease decision](#lease-renewal-during-a-live-turn) | A long-lived attempt can renew in the background while foreground writer work needs the claim lock. One Build writer-prompt capture waited 1,016.6 ms for that holder. #5767's fixed pair reduced two decodes to one and seven SELECT tags to five, keeping one commit. Two later live holds did not overlap a retained foreground wait. [Renewal proof and coverage](../Reports/REPORT-send-to-saved-reply-observability.md#after-deleting-the-extra-renewal-turn-reconstruction) | **Retain the fenced renewal and move only unnecessary work out of the hold.** Check real expiry after the root lock and move the checkpoint revision atomically with the claim. Otherwise a late worker could renew an expired claim or pass an outdated fence to recovery. Charge renewal to foreground only when a matched wait intersects it. Compare a different schedule with identical packet and recovery, including a late provider. |

The prepared `NativeCorpusContext` owns one lazy Core source metadata catalog for both `NativeBodyNavigation` offers and capture-time source presentation. Core's catalog lists the same admitted pairs, checks their metadata and reads their span proof records at the prepared Graph revision and source authority epoch. Repeating the list on that context yields no new authority or evidence. A new prepared context, including a refresh or recovery, enumerates it again. Navigation rebuilds its handle and label maps on context replacement. Source capture and navigation resolve App display metadata separately because a page title can change or an optional label lookup can recover between those points. Selected reads and exact citation reopens still obtain their own current authority and body proof. [Catalog owner](../../apps/live_control_server/integrations/dungeonmind/native_corpus_source.py) · [Regression check](../../tests/test_native_source_navigation_labels.py)

In the fixed writer-off Build lexical case, Core catalog enumerations fell from seven to six. All seven Jev inputs and the 89,836-byte writer request matched exactly, with two source observations and 90 App commit tags in both arms. The anchored case enumerated zero catalogs in both arms. The catalog time in this three-source, in-memory Core fixture was 2.58 → 2.01 ms total. Dispatch to verified writer-ready was 1.209 → 1.119 s for lexical and 0.400 → 0.389 s for anchored. The single ordered pair establishes one removed enumeration and exact packet parity. It cannot account for the 6.502 s live Play lexical capture or establish a serving latency gain. [Fixed and live qualification](../Reports/REPORT-send-to-saved-reply-observability.md#after-sharing-the-pinned-core-source-catalog)

Construct each admitted corpus member once. The shared lexical and direct acquisition owner receives the exact Core artifact, revision and opened interval. Verify the detached body's digest and UTF-8 interval using that typed revision before resolving optional App presentation. Construct the final immutable member with presentation in the same validation. Keep the canonical metadata checks where the member is constructed or independently decoded. The builder needs the full-body digest check because it joins the opened body to a separate provenance snapshot. It can read the digest from the typed snapshot without decoding its own serialization. A changed pair, body, interval, epoch or World binding still refuses. The fixed Build lexical case cut artifact and revision parses per acquired member from **2 / 3 to 1 / 1** across six identical member payloads. It kept seven exact Jev inputs and an identical **89,836-byte** writer packet. The anchored pair constructed zero members. [Historical restoration](https://github.com/Drakosfire/DungeonMindBuddy/pull/5326) · [Corrupt detached body and validation count check](../../tests/test_native_corpus_source_access.py)

Compact selected Graph assertion support in its typed form whenever the observation or authored reference stores immutable source locators. App revalidates a detached dump of the complete Core result before dropping copied text. A mutated nested span, changed evidence closure, or foreign PDF region must refuse before App persists the locator. Validating the existing model instance would trust fields that could have changed since its original construction. The full typed validation needs no intermediate JSON wire. The independent compact record validation and current Core access and exact reopen checks still own their boundaries. Pending Build observations that retain full V1 reads do not compact at this boundary. [Compaction owner](../../src/application_state/agent_conversation/native_plan_assertions.py) · [Observation owner](../../src/application_state/agent_conversation/native_reads.py) · [Exact locator checks](../../tests/test_native_assertion_source_locators.py)

#### Writer-ready, delivery and reload

| Material step and owner | What the ordinary route does and what it costs | Decision and regression check |
| --- | --- | --- |
| Evidence selection for the writer. Build's `WriterSelectionDriver` and App pending writer-selection methods. Plan and Play use the admitted inputs in `PlanJevWriter._compose_packet`. [Build selection](../../apps/live_control_server/services/build_jev_writer_selection.py) · [Packet owner](../../apps/live_control_server/services/plan_jev_writer.py) | Build may ask Jev which of the newly settled evidence is relevant to the writer. Empty catalog closes deterministically. #5787 removed two prospective codecs and two SELECT tags on a fixed source replay with 68 commits and the same 6,746-byte packet. This is distinct from acquisition selection. [Exact selection proof and measurements](#reuse-the-locked-prefix-for-writer-selection) | **Reuse the validated prefix and pass admitted evidence once.** Build's vote earns a wait only when it selects from newly settled evidence and improves the final packet. Test omitting it on a deterministic eligible read set with identical required coverage and citations. Preserve protected response binding for ballots that remain. A changed terminal disposition, exact request, actual response or evidence set invalidates selection. |
| Compose, verify and authorize the exact writer request in `PlanJevWriter` and App `authorize_native_writer` or pending Build writer admission. [Shared writer](../../apps/live_control_server/services/plan_jev_writer.py) · [App and Rules proof](../../src/application_state/agent_conversation/service.py) | The writer receives the ordered selected passages, dialogue and aliases. On a Play source turn, one App admission took 2,404.678 ms, with one connection, 21 SELECTs, three mutations and one commit. The exclusive phase table includes 1,085.233 ms of packet verification and 727.701 ms of Turn persistence. The writer-off harness stops at the verified request and separately checks the local transport guard. [Writer admission partition](../Reports/REPORT-send-to-saved-reply-observability.md#writer-admission-timing) | **Keep one exact packet proof at the writer boundary and reuse still-current inputs.** An altered format, receipt, scope, Rules ledger, or evidence extent can admit the wrong context. The writer boundary consumes the final bytes after all choices, so earlier validations cannot establish final packet equality. Keep the durable prepared-writer authorization to fence a replay. Compare packet bytes, readback volume, exact citations and dispatch-to-ready before any change to the proof. |
| Writer SDK, first usable reply, terminal capture and durable reply in `capture_native_reply`, the App completion owner, and `turn_stream`. [Writer](../../apps/live_control_server/services/plan_jev_writer.py) · [Stream route](../../apps/live_control_server/services/build_construction_stream.py) · [App completion](../../src/application_state/agent_conversation/service.py) | The live Build recap was ready at POST 37.727 s, writer-dispatched at 38.641 s and durably complete at 52.175 s. Its browser first usable and saved DOM marks were 41.720 and 54.306 s from Send. The Plan and Play recap witnesses first showed usable content at the saved DOM mark. [Build](../Reports/evidence/live-build-ballot-schema-0fa349969ba.json) · [Plan and Play](../Reports/evidence/live-shared-prompt-activity-75b9c5fae52.json) | **Deliver usable content as soon as its route can emit it and settle the verified final output once.** A partial SDK result cannot stand in for a saved reply. Commit terminal success or interruption under the exact claim and writer identity so reload cannot publish another attempt's result. Keep local transport-guard timings separate from the real writer and browser timings. |
| Running publication and activity polling in `WorldPlanAgentConversation` and App `read_active_messages`. Full history and Build retry context use the conversation-library routes. [Browser](../../apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx) · [App read](../../src/application_state/agent_conversation/library.py) · [HTTP routes](../../apps/live_control_server/routes/conversation_library.py) | On deployed #5770, Build made 22 active-message reads and started zero full-history or retry-context requests before durable completion. The fixed running-phase pairs removed one of each with exact packet and reply parity. Read durations can overlap foreground work. [Measured deletion and remaining activity](../Reports/REPORT-send-to-saved-reply-observability.md#after-skipping-full-receipts-for-running-turns) | **Keep lightweight publication and defer full reconciliation for running turns.** The browser needs a durable ID to show live activity and may recover a saved reply after stream loss. Reuse a projection only while pointer, request and row revision match. A running row cannot authorize retry or settle an unresolved request. Measure shared polling cost and foreground contention before changing cadence. |
| Terminal recovery on reload. The browser joins its pending request to the exact durable receipt, with retry-context only where required. [Browser owner](../../apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx) · [Recovery decision](#reply-delivery-and-recovery-reads) | A signed-in interrupted Plan turn on `7a1e08b7189` matched 11 recovery GETs, reopened the same saved reply without Retry and used zero new model calls for replay. The publishing active-message GET began 16.263 s after durable completion, consistent with observed 24 s poll spacing. [Joined reload receipt](../Reports/evidence/live-plan-joined-reload-7a1e08b7189.json) | **Read the exact terminal receipt on demand and shorten recovery wait only with a matched control.** A foreign turn or different work basis must stay unresolved. The durable receipt distinguishes recovery of the same effect from an authorized new attempt. Lightweight saved render can proceed when the saved row is verified. Check interrupted delivery, exact request correlation, resumed browser timing and absence of duplicate sends. |

#### Open decisions and release evidence

- **Check for the previously removed locked loads at checkpoint append.** #5812 restored one admitted proof for the direct-source grant and eliminated the three full JSON owner passes in the fixed Build replay. Follow the ordinary checkpoint append callers and compare #5285's verified load removal. Establish which calls still take the full-load path before selecting a change. [Deployed grant evidence](../Reports/REPORT-send-to-saved-reply-observability.md#after-binding-the-direct-source-grant-once) · [Work queue](https://github.com/Drakosfire/DungeonMindBuddy/issues/5778)
- **Account for intervals by their owning clock.** Split POST into disjoint intervals before assigning changes to App or Jev. Subtract overlaps by interval union. Report work outside those spans as other measured work and unassigned time where the trace supports that split. The largest per-case sum of uncovered POST intervals in the earlier six-turn matrix was 2.089 s for Plan source, and full retention still leaves work inside App envelopes unallocated. Probe only a named unknown that changes the next keep or remove decision. [Production interval union](../Reports/REPORT-send-to-saved-reply-observability.md#ordered-production-turn-ledger) · [Trace coverage limits](../Reports/REPORT-send-to-saved-reply-observability.md#cross-surface-coverage-and-remaining-verification)
- **Keep the cohort gate open.** Historical ordinary Plan #5214 reached 72/72 and 5.85 s. Historical ordinary Build #5376 reached 15/15 packets, 70/72 required items, 3,139 exact citation reopens and 7.871 s median. The later Event-off Build Q04 and Q09 checks covered their 12 required items with 714 exact citation reopens, taking 25.219 and 36.987 s dispatch to verified writer-ready. These runs establish different properties. The serving candidate still needs all 15 packets, all 72 required items, every exact reopen, median ≤6.54 s, the slowest case and work counts, and a genuine second hop whose new evidence the writer uses. [Historical and current evidence](../Reports/REPORT-retrieval-rebuilds.md#measurements-and-evidence-inventory) · [Two-case check](../Reports/REPORT-retrieval-rebuilds.md#current-q04-and-q09-on-the-ordinary-build-route)
- **Hold the substantive recap cap draft.** The integrated ordinary Build candidate at `70eefc4da326` recorded 15/15 packets, 72/72 required items, 3,570 exact reopens and every measured automatic cap invariant. Its 9.795 s median exceeded the 6.54 s gate. Signed-in all-surface and bounded explicit recap attachment coverage remain open. [Integrated cohort](../Reports/REPORT-retrieval-rebuilds.md#the-integrated-recap-candidate-recovered-all-evidence-and-missed-the-speed-gate)

### Move required work off the critical path

- **Warm resources and reuse known context.** Use existing clients, verified immutable artifacts and previously authorized material relevant to the known context. Key reusable evidence to its exact source revision and extent. Recheck current scope, access and requested freshness at use. Allow resource warmup and work already authorized by the current view before Send. New evidence acquisition still requires a concrete need.
- **Use the client and background delivery where they own the work.** The browser can stage already-visible context or prepare an exact selection. The host verifies it through the existing owners before admitting evidence or committing an effect. Overlap independent work or defer work that the current result can safely omit. Keep persistence and settlement on the path when they are necessary for recovery or for the product's saved state. Measure the moved work, wasted warmups, misses, invalidation and foreground contention alongside the critical-path gain.

## Do each proof at its owning boundary

For any repeated proof, name the new fact, its owner and the change that can
invalidate the earlier proof. Reuse or delete a repeated operation when the
earlier proof still holds.

- **Validation and reads.** Reuse decoded immutable revision and binding proofs, verified body bytes and derived catalogs within their proven scope. Read only selected exact identities and extents. Resolve original membership once per batch. Refresh mutable access where it can change, invalidate cached membership when its authority epoch changes, and fence settlement against current access. Avoid rescanning the same catalog for each selected article, parsing the same body twice, or rereading already covered bytes.
- **Settlement.** Keep one durable grant and one outcome commit per ordinary selected batch, with individual exact results. Fold observations and acknowledgements into those boundaries when one owner can prove ordering and recovery. Require a distinct external effect, newly acquired fact or recovery boundary for any extra commit. Report actual SQL and commit counts. Event counts do not establish either.
- **Offers and decisions.** Each post-intent ballot needs a decision that changes the next action. Reuse acknowledged choices. One verified source or sufficient retained evidence should avoid a new vote. End a successful final batch without a redundant finish ballot. Require a specific uncovered evidence need before another round.
- **Concurrency.** First eliminate repeated work, then overlap independent reads that remain. Bound in-flight work within one granted batch. Use isolated read contexts, preserve deterministic result order, enforce current access and preserve completed observations if a sibling fails. Record wall time and work counts before claiming a gain.

The six-second gate applies to the ordinary writer-off path. Use a fixed replay to locate waste before making more model calls. Each PR should remove a measured operation or an identified bypass and retain its before/after evidence in the performance record.

### Locked selected-source batch closure

In the signed-in source-required Build trace, locked closure took **1,409.1 ms**. Disjoint Turn decode, two execution validation scopes, and producer owner binding took **871.3 ms**. The second owner binding took **243.6 ms** of that time. This is one measured turn. Use matched writer-off runs to measure the effect of deletion. [Production interval partition](../Reports/evidence/live-build-locked-batch-closure-0e273269450.json)

| Step and owner | Decision and reason |
| --- | --- |
| Host preflight in `native_retrieval_runtime.conclude_final_batch` | **Retain for now.** The controller uses a negative result to continue a partially settled batch, including on recovery. Removing it requires the locked owner to distinguish an incomplete batch from invalid or revoked evidence. |
| App's locked Turn admission in `_pending_native_read_operation` | **Retain one admitted prefix.** The current pointer, Turn revision, attempt and claim fence govern the append. A moved pointer or an expired claim can make the host snapshot stale. Reuse the verified receipt and execution only in this transaction with the same prefix. A new transaction or changed receipt, execution, pointer, revision, attempt or claim requires fresh admission. |
| Pending closure producer in `native_batch_completion` | **Delete the second full Turn round trip.** The producer consumes the App-admitted receipt and execution under the same lock. Keep the selected-read proof, which binds the exact selection to its successful grants and observations. A missing excerpt, unresolved grant or changed replay identity can fail here even when the prefix is valid. Generic Plan and Play admission continues to use the surface owner and the same closure proof. |
| Current access, claim checks and Rules gate in App | **Retain at admission and append.** The immutable prefix does not prove current access or lease expiry. An unresolved Rules read prevents closure. Access can be revoked while the proof runs. |
| App suffix validation and commit | **Retain one closure append.** The codec verifies the new event against the admitted prefix. The committed event lets recovery resume after already-completed reads and a same-event replay return without a second append. Source grants and observations retain their own ordering around actual source I/O. |

The regression check is one pending owner validation per close with the same ordered evidence, verified writer packet and citation reopens. Exercise a fresh close, exact replay and refusal after stale state, revoked access or incomplete proof. [Shared producer](../../src/application_state/agent_conversation/native_batch_completion.py) · [Locked App path](../../src/application_state/agent_conversation/service.py)

The deletion shipped in #5753. A fixed-response writer-off pair produced identical 6,746-byte requests with five Jev calls. The separate Stafl pair reopened identical citation content and excerpt digest. Production recorded one close with zero second owner bindings and the same 24 SELECT tags, two mutation tags and one commit as the earlier live witness. Recovery checks passed after both grant and observation. [Matched and production evidence](../Reports/REPORT-send-to-saved-reply-observability.md#after-removing-the-second-locked-owner-proof)

### Jev retrieval ballot admission and recording

The two native authorizations and two selection recordings on the retained source-required Build turn took **8.746 s** in disjoint App windows. Each recorded one locked Turn decode and one commit. The additional ballot owner round trip ran inside the enclosing operation without a separate timer. The whole window is the upper bound, and fixed replies isolate the removal. [Operation windows and exact counts](../Reports/REPORT-send-to-saved-reply-observability.md#native-retrieval-admission-before-writer-selection)

| Step and ordinary path | Decision and reason |
| --- | --- |
| `PlanJevDispatch.authorize` and `acknowledge` route pending Build through `authorize_pending_native_retrieval` and `record_pending_native_selection`. Plan and Play use `authorize_plan_jev_provider` and `record_plan_jev_retrieval_selection`. | **Keep one input proof and an exact result proof at App admission.** The request proof binds the bytes to the current action, source and Graph pins and authorized controller. The result proof joins the new response to the current authorization, one-shot SDK outcome and protected response capture. A later ballot, fabricated choice or changed response must refuse. At recording, the original input is checked against the current binding. Removing that replay needs a narrower proof of equality to the admitted request. |
| App locks the World pointer, active conversation and Turn for pending Build before the native ballot owner reads its source settlement. | **Reuse the locked Turn for that binding.** The storage codec already joined the receipt, execution and source settlement. Repeating the full JSON codec proves the same facts while the ordinary access owner keeps the Turn private. An open callback can mutate the Turn before the proof and still needs the strict round trip. Crossing the SDK call starts a new admission under the new lock. |
| App validates the new event, checks access and the claim, and appends the suffix. | **Keep distinct recovery points around transport.** Authorization must be durable before provider entry. After the response, commit the selected choice before granting evidence reads. A claim can expire or access be revoked during proof. Exact replay must not append again. |

Check identical requests, source grants, observations, writer packet and citation reopens. Count the removed ballot owner codecs separately from the remaining locked Turn decodes. Exercise stale claim, revoked access, substituted bytes and interruption after a source observation. [Shared ballot proof](../../src/application_state/agent_conversation/native_retrieval.py) · [Ordinary dispatch](../../apps/live_control_server/services/plan_jev_dispatch.py) · [Locked App admission](../../src/application_state/agent_conversation/service.py)

The local fixed-response source pair removed **two full ballot owner codecs** with five identical Jev requests, one batch and the same 6,746-byte writer packet. The saved-page pair removed four codecs and reopened the same exact excerpt. SQL, mutation and commit counts matched in each pair. The anchored control took neither native ballot path and skipped preparation in both arms. Ballot binding accounted for 1.68 ms in the first parent run and 10.38 ms in the saved-page parent run. The observed 339 ms reduction to writer-ready on the single source pair exceeds the measured component saving and has no isolated causal estimate. The pending path now uses the same in-transaction schema guard as the shared append. Check shape and counts before reusing a new storage owner. [Deployed checks and remaining App work](../Reports/REPORT-send-to-saved-reply-observability.md#after-reusing-the-locked-ballot-owner)

Build's two pending ballot operations now use the same guarded transaction as Plan and Play. Read the live schema stamp before loading or locking a Turn. A schema mismatch refuses the authorization or recording before any ledger read or write. The check still runs on every admission. The fixed-input source pair opened **four → two** connections across two ballot operations and preserved every SELECT, mutation and commit count, five Jev requests, one batch and the same 6,746-byte writer packet. In the saved-page check, four operations opened **eight → four** connections with identical ballots, writer requests and reopened excerpt bytes. The affected App scopes took **33.8 → 21.6 ms** in the source pair and **63.2 → 50.1 ms** in the saved-page pair. These are single parent-first observations. The source writer-ready result was **1.433 → 1.093 s**. The anchored control reached neither operation, opened zero fresh sources, and took **0.484 → 0.556 s**. Those wall-time variations do not isolate a connection cost. [Shared transaction and pending owners](../../src/application_state/agent_conversation/service.py)

### Saved-scene Play answers

The retained ordinary Play question asked to use only the saved current scene and excluded outside search. Its exact opening menu described `read_source` as consulting Rules or saved sources. The durable opening chose `read_source` and ran source authority and Graph preparation with the start and settlement appends. These operations spent **1.859 s** before any fresh materialization. That turn performed zero fresh materializations. [Trace and timing](../Reports/REPORT-send-to-saved-reply-observability.md#current-play-anchored-control)

| Step and owner | Decision and reason |
| --- | --- |
| Resolve the saved Run context in the Play work owner | **Retain.** The writer needs the text and selectors of the exact current moment and its saved Scene note. A changed Run revision or target invalidates those bytes. The approved frame is the source of evidence and citation identity for this reply. |
| Opening intent in the shared action catalog and Play controller | **Retain one decision.** The opening sees the user request and dialogue. Its existing `discuss` action covers an answer from the admitted current scene. `read_source` covers permitted lookup beyond that context. An outside Rules or recap question about the current scene can still require acquisition. The controller uses the choice before planning reads. |
| Fresh source authority, Graph query and preparation appends in the shared driver | **Skip on saved-scene discussion.** The loaded work is sufficient for that scope, so the opening can finish retrieval. Keep preparation for the admitted `read_source` decision. A fresh source lookup requires current authority, and its settlement gives the next ballot and recovery an exact acquisition basis. |
| Explicit human references and prepared writer packet | **Retain their current owners.** A selected external reference can need its own exact open even when the answer is delivered in chat. The writer still verifies the admitted Run and reopens the same cited scene or selected source after save. |

Qualify the saved-scene request through ordinary Play with zero World preparation, one admitted intent and exact scene reopening. Also qualify a fresh recap lookup and an explicit reference control. [Play menu](../../src/application_state/agent_conversation/surface_action_catalog.py) · [Shared acquisition driver](../../apps/live_control_server/services/plan_jev_driver.py)

Treat evidence scope and reply destination as independent. An explicit request to consult a named recap or Rules still requires source acquisition when the user asks for the reply in chat and leaves the scene unchanged. The first menu revision handled the saved-scene control but misclassified the recap in the isolated provider check. Keep both sides of the contrast in route and live qualification. [Exact opening-only contrast](../Reports/evidence/play-opening-source-scope-contrast.json)

On deployed #5764, the same saved-scene question selected discussion, skipped both preparation owners and reopened the saved excerpt. The named recap question selected source lookup, performed two materializations and reopened the quoted sentence from the full recap after reload. These two live controls qualify the route and preserve the broader writer-off cohort gate. [Live acceptance](../Reports/REPORT-send-to-saved-reply-observability.md#corrected-play-intent-live-acceptance)

### Lease renewal during a live turn

The shared claim renewer held the foreground lock for **1,016.6 ms** while a source-required Build turn waited to capture its writer request. The hold included two full Turn decode and validation scopes totaling **554.2 ms**. These component times are inside the measured wait. Short turns that finish before the renewal tick incur no renewal read. [Joined Build hold and wait](../Reports/evidence/live-build-prompt-capture-renewal-0e273269450.json)

| Step and owner | Decision and reason |
| --- | --- |
| Pre-update App load in the shared claim service | **Delete the first full Turn reconstruction on success.** Lock the exact World, conversation and turn and decode only the existing timestamps the update replaces. The root lock must precede the expiry check. A row lock held by another worker can outlast a live lease without changing the row. The Turn's evidence, provenance and Rules state are validated on readback inside the transaction. Use the full classifier only after a refused update on the owned root. |
| App claim update and commit | **Retain one fenced update and readback.** Status, revision and database-clock expiry decide whether this worker can extend the lease. A stale or expired worker cannot renew. The commit moves the live fence and any checkpoint to the same revision, so a foreground append or later recovery has one current owner. Invalid readback rolls both writes back. |
| Active Plan checkpoint session | **Retain its locked image check.** The session holds an admitted execution prefix and requires proof that renewal did not change that image. An unexpected mutation seals the session. The ordinary claim service's readback has no admitted prefix to preserve. |

Verify one full Turn readback on successful ordinary renewal, exact checkpoint suffix preservation and expiry after a lock wait. Keep the lease duration and tick schedule fixed in timing comparisons. Compare foreground overlap separately from the renewal hold.

The deletion shipped in #5767. The fixed-response pair kept the exact writer packet and citation reopen and removed one Turn decode and two SELECT tags per renewal. Both live Build renewals kept one decode and one commit. The live turn took longer overall with different Jev decisions and acquisition. [Matched and live results](../Reports/REPORT-send-to-saved-reply-observability.md#after-deleting-the-extra-renewal-turn-reconstruction)

### Reply delivery and recovery reads

The signed-in Build recap turn observed **19** active-message requests. The retained history included repeated exact receipt reads during the POST, with one taking **4.08 s** including its dependent work. These reads overlap the turn. Their summed durations do not measure foreground contention. [Production delivery evidence](../Reports/REPORT-send-to-saved-reply-observability.md#after-deleting-the-extra-renewal-turn-reconstruction)

| Step and owner | Decision and reason |
| --- | --- |
| Active-message refresh in the shared Build, Plan and Play conversation | **Retain the lightweight read.** Before the first admitted row, the client request UUID cannot identify a saved turn. The active page joins World, conversation, request correlation, user text, surface and work target to a unique durable ID for activity. It also publishes saved replies when the stream terminates or disconnects. Changed conversation pointer or row revision invalidates the previous projection. |
| Full exact receipt and Build retry-context reads on pending refresh | **Skip for accepted and running rows, including after disconnect.** The lightweight row supplies current activity identity and a running status cannot settle recovery. Before this change Build and Play hydrated a full receipt and Build also loaded retry context for matching running rows. Plan skipped the full read only while the local request owned dispatch. |
| Exact terminal reconciliation and explicit details or retry | **Retain on demand.** A lightweight terminal row can render a reply. Releasing an unresolved request needs the correlated full receipt and original work basis. A wrong revision, source or conversation must keep the request unresolved. Opening details or retry needs the specific saved receipt. Refresh never resends a request. |

Verify admitted activity keeps its durable ID with zero automatic full reads for accepted or running rows. Exercise a lost stream followed by its exact terminal result, preserve same-text and foreign-source refusals, and reopen the saved reply and citations. Compare first usable and saved render with identical provider responses and report concurrent read counts separately.

The deletion shipped in #5770. Three fixed-response Build pairs removed the same two requests in the running phase with exact output parity. The live Build witness kept the same admitted turn through render and reload. The host recorded no full-history or retry-context requests before durable completion. [Matched pairs and live receipt](../Reports/REPORT-send-to-saved-reply-observability.md#after-skipping-full-receipts-for-running-turns)

### App proof of captured dispatch bytes

In an earlier Build recap, five guarded controller SDK entries totaled **2.660 s** inside the foreground App scope. Its writer-selection settlement took **1.641 s**. Both use the captured prompt-reference proof. These totals include lock, commit and append work. They do not isolate the prompt read. [Production trace](../Reports/evidence/live-build-lightweight-delivery-6be1fc0be96.json)

| Step and owner | Decision and reason |
| --- | --- |
| Protected prompt-reference lookup by the App trace store | **Project only the matching references in SQL.** The caller consumes one typed reference and fails on a second match. Transferring and decoding complete traces also moved source passages and unrelated model observations. Scan the same Turn's attempts because a new attempt can depend on its original opening reference. Two distinct captures for the same provider attempt make the proof ambiguous. |
| Locked request-byte proof at pending work and SDK entry | **Retain.** Match UTF-8 size and digest plus the provider attempt, model, API mode and serializer to the recorded authorization. A changed SDK body or missing or conflicting capture must refuse before transport. Keep this lookup inside the caller's claim and authorization transaction. Do not reuse a projected reference across calls. |
| Capture used to prove selected evidence and the protected controller response | **Retain the separate projection for its consumer.** Writer selection verifies which acquired evidence was offered and the exact response supporting the settled selection. A single prompt reference cannot supply these observations. |

Verify one projection query, a valid reference retained across an attempt change, duplicate and malformed capture refusal, and exact prepared request parity through the writer-off stop. Compare projected payload size and local query time with the old read and preserve the latest signed-in trace.

#5774 shipped this projection. The fixed Build pair moved 120,874 → 5,209 result bytes with identical requests and writer packet. The small pair's verifier took 3.107 → 4.141 ms in total. The large synthetic trace verifier took 1.522 → 0.200 ms median. The live route still had 845 foreground App SELECT tags and 91 commit tags. [Paired and live measurements](../Reports/REPORT-send-to-saved-reply-observability.md#exact-captured-prompt-proof)

### Capture the prepared request and its authorization activity together

The shared native dispatch adapter records a required exact prompt reference and an informational authorization marker before controller or writer transport. The deployed Build trace recorded both appends for each of five captures, totaling ten schema checks and **1.325 s** across the five capture scopes. Each scope also covers prompt blob storage and claim-lock wait. [Production trace](../Reports/evidence/live-build-prompt-projection-46d98905b32.json)

| Step and owner | Decision and reason |
| --- | --- |
| Exact prompt evidence and App trace admission | **Retain.** A missing or wrong request capture must prevent dispatch. Match the captured bytes against the durable authorization under the current claim. The required prompt reference must survive when the trace has room for only one record. |
| Authorization activity from the same native dispatch | **Batch.** The activity shows which admitted request is waiting on transport. Derive it from the same provider attempt, provider and model and append it directly after the prompt reference in one trace transaction. It adds no dispatch authority. A known capacity refusal can preserve the standalone required prompt. Propagate stale claims and indeterminate commits. |

Verify ordered observations before transport, one append and schema check per usual pair, exact replay and changed-pair refusal, and the prompt-only capacity case. Keep the paired writer-ready packet and citation reopening exact. Callers with a separate activity publisher continue to record their own event.

#5780 shipped this batch. The matched writer-off Build pair removed five trace appends, five commits and 20 SELECT tags with all Jev requests and the writer packet exact. All 13 retained prompt captures across deployed Build, Plan and Play used one trace schema check. The live Build saved reply took 64.040 s versus 55.722 s in the earlier independent run. Capture elapsed was about 1.325 s in both. [Matched pairs and shipped evidence](../Reports/REPORT-send-to-saved-reply-observability.md#batched-prompt-reference-and-authorization-activity)

### Reuse the locked prefix for writer selection

In the deployed Build recap at `40a1ce26907`, App took **1,853.0 ms** to authorize the writer-selection request and **1,911.9 ms** to record its actual response. The operation counters included **167.2 and 255.5 ms** in prospective execution validation after a locked Turn decode in each operation. [Production trace](../Reports/evidence/live-build-opening-checkpoint-40a1ce26907.json)

| Step and owner | Decision and reason |
| --- | --- |
| App admission and exact selection proof | **Retain before and after transport.** The authorization binds the exact prepared request to all admitted evidence. The later receipt binds the actual response, terminal decision and evidence closure used by the writer. A changed claim, authority, evidence set or response invalidates the earlier proof. A saved-only turn with empty evidence records its deterministic closure without a provider vote. |
| Prospective execution validated before checkpoint append | **Reuse within the transaction.** For shared pending Build with its exact World access owner, the locked prefix has already passed the full codec and stays private to App. Strictly decode the new authorization or receipt and validate its relationship to the prefix. Open access callbacks can mutate the Turn and retain the full validation path. The historical receipt family retains its admission path. |

Compare the suffix against the full codec, preserve exact writer requests and citation reopening, and exercise a callback that changes the prefix after proof. The projection of selection trace data and construction of its evidence catalog remain separate measured candidates.

#5787 shipped this reuse. The matched source-required pair used two fewer full prospective codecs and SELECTs with an exact writer packet. The backend-equivalent live replay recorded 72.3 ms less prospective validation across the two scopes and took 35.365 s longer to verified writer-ready, with 25.384 s of that difference before selection authorization. [Matched and deployed evidence](../Reports/REPORT-send-to-saved-reply-observability.md#reuse-the-locked-writer-selection-prefix)

### Reuse the writer work projection's prefix proof

App's shared native writer verifier checks the stored authorization against the execution, slices the prefix before that authorization, and validates the receipt and prefix when constructing work. The evidence projection uses that same checked pair. Current Plan prose already does this. Apply the same rule to the other writer carriers. Standalone projection still validates its inputs, because it has no preceding work proof. [Work and evidence verifier](../../src/application_state/agent_conversation/native_writer.py) · [Admission and persistence](../../src/application_state/agent_conversation/rules_authority_store.py)

The retained proof is local to one verification. A changed receipt or prefix requires a new binding check. A changed request, ordered evidence, work frame, or output schema still fails exact packet verification. The authorization and Rules declaration still settle atomically before writer I/O. Recovered and historical attempts enter the verifier with their own records and prove them again.

Slice the producing prefix from the decoded writer execution, then pass the pair returned from its context binding to both work and evidence projection. Eliminate the extra JSON encode and decode in Build and Play before that binding. Plan already skipped this round trip through [#5213](https://github.com/Drakosfire/DungeonMindBuddy/pull/5213), and its work projection already uses the helper introduced in [#5214](https://github.com/Drakosfire/DungeonMindBuddy/pull/5214). The complete execution proves the appended authorization. The prefix binding checks the producing state before that event, including its settled context. The older pending Build codec still uses JSON within its binding. Keep exact packet and citation parity and exercise rejected work and authority at App admission. [Shared verifier](../../src/application_state/agent_conversation/native_writer.py)

On the fixed Build source comparison against `6936434b98b`, the removed pass serialized 113,531 bytes. Both arms kept the same 89,836-byte writer request, five Jev requests, one source batch closure and 69 route commit tags. The verifier span was 7.6 ms before and 6.1 ms after. The 212 ms difference in dispatch to verified writer-ready includes earlier scopes. A separate Stafl replay reopened the same exact passage and removed the extra round trip in both of its writer admissions. The deployed Build, Plan, and Play controls reopened all 13 citations and reached writer-ready later than the previous live witnesses. [Deployment and comparison](../Reports/REPORT-send-to-saved-reply-observability.md#after-reusing-the-decoded-writer-prefix)

Build's surface work projector uses the decoded execution from writer composition and App packet verification. The connected-page origin reader uses the exact producing prefix it just decoded. The projector still matches the saved basis, selected reads and captured draft, and the writer still checks submission identity and exact packet bytes. A changed prefix or receipt needs its own binding. Standalone raw work and proposal citation readers keep their own decode because they receive no validated producing slice. The fixed large Build comparison removed one 113,531-byte round trip in composition and one at App. The exact 89,836-byte writer request, five Jev requests, source batch closure and 69 commit tags matched. The saved-work arm still skipped preparation, the Stafl passage reopened exactly, and the signed-in Build turn reopened all four citations. [Build work projection](../../src/application_state/agent_conversation/build_primary_context.py) · [Connected-page reader](../../src/application_state/agent_conversation/connected_page_origins.py) · [Deployment and measurements](../Reports/REPORT-send-to-saved-reply-observability.md#after-reusing-the-bound-build-work-projection)

The shared host composer binds its receipt and producing execution once for evidence and work across Build, Plan and Play. Both projections consume the same detached pair within that composition. A later receipt or execution must bind again. Keep standalone projection admission, exact writer authorization in locked App, and the Build digest's claim and work-basis fence. Those owners compare different inputs or protect a later state transition. The fixed Build source and anchored packets stayed byte-exact, and Plan and Play matched the composed messages, schema and work and evidence frames from their same ordinary prefixes. Live Build, Plan and Play reopened all 13 citations. [Shared host composer](../../apps/live_control_server/services/plan_jev_writer.py) · [Deployed comparison](../Reports/REPORT-send-to-saved-reply-observability.md#after-binding-the-shared-writer-composition-once)

The source navigator projects offered and examined rows from one captured Turn per ballot. It shares the event scan and acquired extents, and derives pending Build's keyword and expansion scope from the already validated receipt, execution and source pins. Current selection eligibility uses a separate fresh Turn and shares that view with its offer check. A new ballot after a committed acquisition derives its coverage again. The scope digest omits the event history, so it cannot establish freshness. Recovery reprojects the current view, and actual reads still require the current App claim and authority, a durable exact grant, and fresh Core authority. [Source navigation](../../apps/live_control_server/services/corpus_source_navigation.py) · [Settled driver](../../apps/live_control_server/services/plan_jev_driver.py) · [Fixed and deployed checks](../Reports/REPORT-send-to-saved-reply-observability.md#after-reusing-the-source-navigation-view)

With fixed Build inputs, the source-required and anchored verifiers each went from three full execution binding passes to two. The Stafl replay went from 15 to 10 across five verifier invocations and reopened the same exact citation. The source arm kept a 6,746-byte packet, five Jev calls, one source batch closure and 68 commit tags. The removed pass was about 1 ms in that source fixture. The single source pair reached verified writer-ready sooner and the single anchored pair took longer. Those differences exceed the measured verification change. #5800 is live, with Build and Play source reopens and Build and Plan anchored controls. Duplicate Rules packet construction and other execution checks remain separate candidates. [Production verification and limits](../Reports/REPORT-send-to-saved-reply-observability.md#after-reusing-the-writer-work-proof)

### Index acquired extents once for a source offer

A source offer pass groups its acquired extents by exact artifact, revision and body digest. The candidate checks only those extents. A single acquired interval must enclose the candidate, so adjoining excerpts cannot suppress a larger offer. Plan can still select a section after reading the full document. Explicit full-document read exclusions, lexical and Event nominations, labels and order follow their existing rules. A later ballot or fresh selection check rebuilds the index from its current Turn view. This restores the deletion from #4547 without carrying cached coverage across a committed read. [Historical offer comparison](https://github.com/Drakosfire/DungeonMindBuddy/pull/4547) · [Cross-source and surface boundary checks](../../tests/test_native_reference_navigation.py) · [Fixed work and output comparison](../Reports/REPORT-send-to-saved-reply-observability.md#after-indexing-acquired-source-extents)

### Bind the complete writer execution once at locked admission

The shared App writer admission for Build, Plan, and Play validates the prospective receipt and execution together, including the appended authorization. It hands the same detached pair to the Rules and native packet verifier and persists the execution after verification. The full binding proves the new event's writer role and exact settled read inventory. The sliced pre-writer prefix still establishes work and evidence at its own boundary. A different receipt, suffix, or committed attempt requires a fresh full binding. Standalone packet and completion readers establish that binding from their own records.

The transaction still checks the active capture and claim, current surface access, exact packet bytes, and the Rules ledger. Pending Build rechecks access and expiry before persistence. Play resolves its actual Run owner. A commit establishes the one-shot authorization and its Rules inclusion together. Replay checks the stored authorization without granting another send.

The larger fixed ordinary Build source fixture kept an 89,836-byte packet, five Jev requests, one source batch, and 69 commit tags. Complete authorized execution bindings went from two to one, with the prefix binding retained. The short source and anchored controls had the same reduction and exact packet parity. The Stafl replay reopened the same citation and kept 111 commit tags across its calls. #5802 is live, with verified source reopens and saved-context controls. Writer client setup explains most of the larger reverse pair difference before App admission. [Matched inputs, run order and production receipts](../Reports/REPORT-send-to-saved-reply-observability.md#after-binding-the-complete-writer-execution-once)

### Carry the composed work commitment into the SDK callback

The ordinary shared writer computes the Build work digest while composing the packet. Its SDK callback uses that digest while World, conversation, turn, attempt, submission identity, receipt, provenance and complete execution prefix still match. A lease-only renewal with equal inputs may advance the claim revision. A changed attempt, receipt or prefix refuses the prepared packet. The work digest stays host-side and is checked again against the current locked execution by App before provider I/O. Separate proposal and image inputs continue to use their own authoring packet producers.

With an 89,836-byte fixed Build packet, writer authorization stopped reconstructing the host work frame. Composition and the App verifier still each projected work once. The commitment span went from 4.287 ms to 0.007 ms and work-frame composition went from 4.156 ms to 4.390 ms. The exact writer and Jev bytes, source batch, App work counts, and anchored preparation skip matched. Each arm's work digest was checked against its own locked record because the fixtures generate host-only IDs. The separate Stafl proposal replay kept its exact citation and authoring proof. On deployed #5804 the source commitment scope fell from 580.8 ms to 0.1 ms, and the source turn had longer total foreground wait. [Production receipts and interval partition](../Reports/REPORT-send-to-saved-reply-observability.md#after-carrying-the-composed-writer-work)

### Carry the final writer selection into locked App admission

Pending Build publishes the final writer selection and its acknowledged checkpoint to the existing one-shot slot after the transaction commits. The same slot carries the earlier controller response to retrieval selection. Each consumer requires its own terminal event and the current World, conversation, Turn, revision and attempt. An intervening append or lease renewal discards the retained image and uses the normal durable load. With the same claim, the locked root and exact checkpoint marker must match. A changed root, rewritten marker, or stray suffix fails admission. Failed and uncertain commits publish no reusable image.

App guards the checkpoint before using the typed Turn and hands the guarded image to the existing writer settlement. Only the closed World access adapter can reuse this Turn. App still checks current access and expiry, joins protected capture, reads current Rules independently, and proves the exact packet. The atomic writer and Rules commit still owns the next dispatch and recovery point. Plan's guarded session and Play's ordinary settlement use the same checkpoint repository.

In the fixed 89,836-byte Build pair, writer admission removed one full Turn decode and three SELECT tags, with the same packet, five Jev requests, source batch, mutations and 69 commit tags. SELECT result payload fell from 131,489 to 13,392 bytes, excluding PostgreSQL framing. The guard took 1.069 ms, final selection kept 21 SELECT tags, and the combined selection and admission scopes went from 96.3 to 90.9 ms in that pair. Dispatch to writer-ready went from 870.6 to 877.7 ms. The anchored pair skipped acquisition, the Stafl replay reopened the same citation, and a lease advancement restored the ordinary decode with exact packet parity. Signed-in #5807 confirmed guarded source and saved-page admission and the lease fallback. [Production traces and comparison limits](../Reports/REPORT-send-to-saved-reply-observability.md#after-guarding-the-committed-writer-selection)

## Keep durable append work proportional to the new events

Every ordinary Build, Plan and Play retrieval route uses the same append owner.
Changing the surface, intent flow or read adapter must preserve the qualified
append path. A fallback for historical records or interrupted turns needs a
named trigger and a targeted test. A fresh ordinary turn must demonstrate that
it does not take that fallback.

Carry the validated live retrieval state through Jev decisions, source reads and writer preparation while the active owner can prove that state is current. Persist the events that establish recovery and the final result. At each handoff that reloads or materializes accumulated state, name the guarantee requiring it and measure the load, decode, validation, write and commit separately. The original Plan session reused admitted state and its durable checkpoints stored the suffix. Build later detached before writer preparation, reconstructed the frontier and transferred a median 1.53 MB outbound. The Plan checkpoint change was 109 ms slower at the paired median, so each surface needs ordinary-route latency and recovery evidence. [Original session and checkpoint qualification](../Reports/REPORT-retrieval-rebuilds.md#reconstruction) · [Build transfer and paired measurements](../Reports/REPORT-retrieval-rebuilds.md#measurements-and-evidence-inventory)

### Keep the admitted prefix in memory between steps

The shared execution owner carries one typed, validated prefix for the active attempt across Build, Plan and Play. Reuse that prefix when constructing the next Jev ballot, admitting the recorded result, or handing evidence to the writer. Serialize only the bytes required at provider, persistence and delivery boundaries. Stage each new suffix separately and advance the in-memory prefix only after App confirms the checkpoint commit. Discard a rolled-back suffix. Release the lock and connection before Jev or source I/O.

At the next admission, verify current access and claim expiry and prove the retained prefix still matches the exact committed execution checkpoint for the same World, conversation, turn and attempt. A changed checkpoint requires re-admission from durable state unless the lock proves only the fence advanced and the execution is identical. A lost claim or revoked access refuses the operation. Worker loss or uncertain commit recovers from the last durable checkpoint. Keep exact request and response binding, source grant before I/O, and a separate durable observation after I/O. Reconstruct for recovery and at boundaries that cannot prove equality.

Make this the **first design optimization after deleting redundant work at the affected boundary**. Delete the repeated reconstruction or copied state that reuse makes unnecessary in the same PR. The active attempt owns the retained state and releases it on completion, abandonment or loss of ownership. Use the guarded Plan session and shared suffix writer where they establish the needed proof. A surface-specific boundary needs a named reason and an owning-route check. A cross-turn cache would need a separate design decision.

The earlier work removed internal JSON round trips in execution and work-context reconstruction, then carried the typed execution through one Plan session. Preserve both lessons. An incremental checkpoint lowers the cost of writes, and reusing the admitted prefix lowers the cost of the next read. Each has its own work and timing proof. The old Plan checkpoint change had a **109 ms slower paired median**, so retain the actual latency even when a slice removes work. [Execution codec #2261](https://github.com/Drakosfire/DungeonMindBuddy/pull/2261) · [Work codec #2269](https://github.com/Drakosfire/DungeonMindBuddy/pull/2269) · [Plan session #2304](https://github.com/Drakosfire/DungeonMindBuddy/pull/2304) · [Historical measurements](../Reports/REPORT-retrieval-rebuilds.md#measurements-and-evidence-inventory)

Carry state across **one measured handoff per PR**. Final writer selection to App writer admission is live. Use the deployed trace to choose the next same-prefix reload in the shared path. Count full-prefix loads, bytes, codec passes, guard reads, staging copies and peak retained bytes per attempt where material. Prove exact packets and citation reopens with matched writer-off runs and keep the recovery and authority failures in the comparison. The design is delivered when each ordinary Build, Plan and Play handoff either consumes the current admitted state or names and tests the condition that requires reconstruction. [Priority and acceptance](../Roadmaps/ROADMAP-shared-retrieval.md#high-priority-after-redundant-work-removal--keep-live-retrieval-state-in-memory)

#### Carry the committed controller response into selection recording

The pending Build controller stages an App-owned copy and the checkpoint image already acknowledged by the append. Publish it to the moving claim only after the response commit. Consume it once at selection. Reuse Plan's locked image guard for the root, receipt, provenance and Rules fields. Under the locked root, compare the checkpoint revision, attempt, counts and acknowledged PostgreSQL row version. Check the bounds of the append-only suffix with indexed probes. A matching revision alone leaves room for a rewritten marker or stray event. A new claim generation discards the retained value and takes the ordinary load. Changed storage in the same generation refuses reuse. The ordinary access adapter keeps the admitted Turn private from external callbacks. [Shared checkpoint store](../../src/application_state/agent_conversation/repository.py) · [Pending admission](../../src/application_state/agent_conversation/service.py) · [Claim handoff](../../apps/live_control_server/services/agent_turn_service.py)

Selection still verifies the exact admitted request and captured actual response, checks current access and expiry, and durably commits the new selection before granting source reads. A failed response transaction publishes no prefix. An uncertain send or worker loss is recovered from App. No lock or connection crosses the handoff. Guarded Plan keeps its existing session. Play and an ordinary cold retry use their existing admission.

With the handoff switched off and on in the same fixed-response Build source fixture, selection used **one → zero** full Turn decodes and returned **40,082 → 22,899 bytes** of PostgreSQL SELECT values, excluding protocol framing. The five Jev requests, one source batch, 6,746-byte writer packet and 68 commit tags matched. Across the saved-page fixture's two selection operations, SQL result bytes were **138,466 → 75,890**, with exact ballots, writer requests, and citation reopens. Selection scopes took **10.2 → 7.5 ms** on the first pair and **27.0 → 19.3 ms** on the saved-page pair. The first pair's summed controller-outcome scopes took **55.8 → 59.0 ms**, which includes staging the retained copy. Dispatch to verified writer-ready was **1.148 → 0.832 s** in the single source pair. That difference exceeds the changed operation timings. The anchored pair reached neither selection operation and skipped fresh preparation. The deployment confirmed the removed decode and two SELECT tags per selection, with a slower live recap and unchanged selection scope total at the precision of this comparison. [Production work counts and timing](../Reports/REPORT-send-to-saved-reply-observability.md#after-carrying-the-committed-response-into-selection)

#### Carry the committed direct-source grant into observation

The source navigator commits the ordered grant group before Core reads and commits the known observation prefix afterward, including when a later read fails. Source progress capture writes a separate trace row under the current claim. Core reads use detached grants and refresh source authority. There is no App lock held during Core I/O. A source observation still verifies the exact ordered group, current selection, result identity, World access, and lease. Each commit creates its own recovery point.

The ordinary pending Build owner stages the exact grant checkpoint in the existing claim handoff and publishes it after acknowledged commit. Observation consumes it under the root and checkpoint locks and keeps one admitted owner proof for selection and source authority. A lease advance uses the durable load. A changed root, rewritten marker or stray suffix discovered under the same revision refuses reuse. The Build access wrapper exposes only the World ID. Open callbacks keep their detached proof. The shared direct-source producer resolves the current selection from the execution it has already admitted. Plan's private session already guards its admitted prefix. Play keeps its ordinary locked append because this slice does not establish a retained checkpoint for Play's moving claim. [Shared producer](../../src/application_state/agent_conversation/native_reads.py) · [Navigation and recovery](../../apps/live_control_server/services/corpus_source_navigation.py)

In two signed-in Build recaps on `9e9e8e8657c`, direct-source observation took **1,456.240 and 951.250 ms**. The full Turn decode took **208.673 and 107.853 ms**. Separate owner validation before the producer then took **152.520 and 134.722 ms**. The producer's owner, selection and authority spans took **436.582 and 352.117 ms** combined. Suffix validation took **118.358 and 78.676 ms** and stays with the append. On #5809 the guarded ordinary Build observation used zero full decodes and two fewer SELECTs. Plan and Play both reached the shared producer and reopened exact citations. The fixed replays isolate the removed work and preserve both faster and slower total times. [Signed-in and fixed-input comparison](../Reports/REPORT-send-to-saved-reply-observability.md#after-carrying-the-direct-source-grant-into-observation)

#### Bind the direct-source grant once under the App lock

Grant and observation use the same source-owner and current-selection proof. The pending Build group producer receives the private App-admitted execution and its joined source settlement from the exact World access owner. Standalone producers establish their own owner proof. Resolve the current controller against that execution and retain exact consecutive handles, source identity and replay validation. A changed selection can invalidate a grant even when source authority has stayed the same. World access and claim expiry stay in the active transaction. The ordered grant still commits before the first Core read, and the observation still commits the completed prefix after I/O.

The preceding live Build grant spent **1,882.455 ms** with about **784 ms** in the owner, selection and authority scopes, which include both repeated and necessary work. Keep storage loading and acknowledgement separate from the producer proof in the matched comparison. [Live grant partition](../Reports/REPORT-send-to-saved-reply-observability.md#after-carrying-the-direct-source-grant-into-observation)

#### Reuse the locked owner for selected Graph observation

After an authorized Graph read returns from Core, the pending Build observation already reads and validates the current Turn under the App lock. With the closed World access owner, the observation reuses that exact receipt and execution to find the current selection, check the unique retained grant, and construct the typed observation. The earlier path encoded and decoded the full Turn at App entry, at observation entry, during selection lookup, and again when constructing the observation. Plan and Play use the same typed observation constructor through their existing App owners. [App entry](../../src/application_state/agent_conversation/service.py) · [Observation owner](../../src/application_state/agent_conversation/native_reads.py)

Keep the exact grant commit before Core I/O, the current lock and claim check after I/O, and a fresh check before persisting the observation. A different controller or grant cannot settle an earlier result. An identical prior outcome replays, while a changed outcome refuses. The generic access callback still gets a detached guard because it can change the Turn. Reuse ends with this transaction and is invalid after a changed claim, pointer, or event prefix. The suffix validator and storage compare-and-set still own the append.

The fixed writer-off Build Graph replay removed **four → zero** repeated full Turn codecs at one observation and held three assertion reads, four exact Jev requests, a **7,262-byte** writer packet, one batch close, and 59 commit tags unchanged. The observation took **16.229 → 12.720 ms**. The wider dispatch-to-ready difference includes other work. [Ordinary exact citation and lock check](../../tests/test_surface_native_build_ordinary.py) · [Merged and serving evidence](../Reports/REPORT-send-to-saved-reply-observability.md#after-reusing-the-locked-graph-observation-owner)

#### Bind the lexical source owner once per App transaction

The ordinary lexical grant and observation use the same source-owner constructor as direct reads. Pending Build reuses the receipt, execution and source settlement already established on its locked Turn through the closed World access owner. It resolves the selected controller from that admitted execution. A caller that receives a mutable Turn keeps the detached prefix comparison and establishes its own source proof. Plan and Play establish authority from their current receipt and execution. Plan's initial and request-owned search variants still check their respective start conditions.

The grant still commits before the Core call. The observation binds the current locked Turn after Core returns and matches the exact grant, current selection and capture. Only a pending capture at the same authority with a qualifying later epoch can differ from the retained epoch. The exact prepared query, lexical and Event result, suffix validation and compare-and-set still govern persistence. An identical replay returns the saved result, while a changed result or newer owner refuses. No in-memory proof crosses the Core call.

The writer-off pair removed three full Turn codecs from each App transaction. Each kept one binding of its already freshly decoded Turn. Grant and observation elapsed **15.256 → 11.131 ms** and **20.045 → 14.972 ms** with the same observed catalog, ordered excerpts, Jev and writer bytes, and durable work counts. [Fixed comparison and live baseline](../Reports/REPORT-send-to-saved-reply-observability.md#after-binding-the-lexical-source-owner-once)

#### Reuse the locked owner for selected body batches

The closed pending Build owner also supplies the selected body grant and
observation with the exact receipt, execution and source authority already
validated in that transaction. The live named recap trace spent **4.112 s**
in the grant and **3.076 s** in the observation. Both producers previously
resolved the same pending owner again. Each continues to check the selected
handles and ordered grants. Observation receives detached Core material and
checks the new suffix under the current lock. This deployed binding reuse
ends at each transaction.
Keep the detached guard for an access callback and the surface's existing
owner on the shared Plan and Play routes.
[Live host partition](../Reports/REPORT-retrieval-rebuilds.md#host-partition-of-the-slower-build-turn) · [Deployed change and measured limits](../Reports/REPORT-retrieval-rebuilds.md#selected-body-transactions-reuse-the-current-owner) · [Pending App owner](../../src/application_state/agent_conversation/service.py)

The recap draft carries the committed body grant into observation through
the existing one-use checkpoint. The current root image, claim, World, ordered
grant and access checks precede settlement. A renewed claim uses the durable
load. Ordinary fixture verification removed two SELECT tags and one full Turn
decode from observation while both commits and exact reads survived.
[Matched operation counts and recovery check](../Reports/REPORT-retrieval-rebuilds.md#carry-the-committed-selected-body-grant-into-observation)

### Use the shared checkpoint from ordinary Build's opening authorization

In the deployed Build recap turn, the first two controller outcome mutations rewrote the inline execution in **215.1 and 280.4 ms**. Later checkpoint outcome mutations each took **4.9–5.2 ms**. The later calls ran at different phases with different prefixes. Compare the same request, packet and source reads across the change before attributing elapsed savings. [Production trace](../Reports/evidence/live-shared-prompt-activity-75b9c5fae52.json)

| Step and owner | Decision and reason |
| --- | --- |
| Opening authorization and exact prompt capture | **Retain one atomic commit.** A crash before it must leave neither a grant nor a trace witness. A crash after it must leave both, bound to the same attempt. Start the shared suffix checkpoint in this transaction for the ordinary Build owner that keeps its locked Turn private. An older receipt or an open callback lacks that reuse proof and follows its existing admission path. |
| SDK entry and observed response | **Store the suffix.** The entry consumes the one-shot grant and the later outcome records whether the request returned or became uncertain. Recovery can distinguish them without rewriting the prior events. Keep separate commits around actual transport. Preserve exact prepared bytes, access, claim expiry and sequence checks. |
| Checkpoint read and terminal materialization | **Retain at the owning boundary.** The current admission still requires a reconstructed, validated prefix under its lock. Lease renewal advances the marker revision. The writer frontier, failure or reclaim settles the prefix before the marker is retired, so saved and recovered readers see the same events. An anchored turn may use this storage path with zero fresh source preparation. |

Verify ordinary source and anchored turns with fixed provider responses, exact request and writer packet parity and citation reopening. Test a failure between writing the authorization and saving its prompt, plus interruption after provider entry. Count inline versus suffix mutations, reads and total waits through writer-ready to detect a cost shifted into checkpoint checks or settlement.

On the matched local source-required replay, verified writer-ready was **1.860 / 0.843 s** with five identical Jev requests and an identical 6,746-byte writer packet. The anchored pair was **0.713 / 0.391 s** with one Jev request and zero source preparation in both arms. The source replay recorded **604 / 732 SELECT tags**, **56 / 70 mutation tags**, and **68 commits** per arm. The shared append adds marker and storage-image checks while reducing whole-execution writes. Earlier activation still reconstructs the prefix on later admissions. These local times compare one pair per path.

The deployed source-required Build turn recorded the two early outcome mutations at **12.4 ms combined**, versus **495.5 ms** in the earlier same-question trace. The signed-in anchored control saved with zero fresh preparation. [Production and matched comparisons](../Reports/REPORT-send-to-saved-reply-observability.md#start-the-shared-checkpoint-at-build-opening)

- **Delete redundant history work.** Reuse the validated prefix while its
  transaction or guarded session proves current storage equality. Decode and
  validate the new suffix strictly. Run checks that depend on history against
  that exact prefix. Remove full-turn copies, serialization, decoding,
  reconstruction and revalidation when the result is already owned and proven.
  Keep full reconstruction for initial admission where required, recovery,
  historical inspection, and final settlement when its exact proof requires it.
- **Remove redundant storage work inside each commit.** Inspect repeated
  checkpoint reads, row locks, database round trips, transfers of unchanged
  root, provenance and Rules payloads, and post-write readback. Reuse the
  checkpoint read under the correct lock when it proves the same state. Prefer
  an exact database-side post-write comparison and a compact acknowledgement
  over transferring the whole image to compare again. Preserve the byte-level
  proof, including SQL NULL versus JSON null, and keep any fallback needed
  when the compact proof cannot establish equality. Keep suffix-only ordinary
  writes and compact terminal transfer where already qualified.
- **Preserve recovery semantics.** The grant commits before source I/O and
  its observation commits separately. Keep every per-read checkpoint, event
  order, fresh access check, World/conversation/turn/attempt/revision fence,
  expiry check, atomic rollback, and recovery from the last committed
  observation. A shortcut must fail closed on changed storage, revoked access,
  a stale or expired claim, or an unresolved or partially acknowledged batch.
  Verify exact packet bytes and citation reopening after retry.

Treat the following as a regression when it reappears on an ordinary route
without a new correctness requirement: rewriting the entire execution to
append a suffix, reconstructing or decoding an already validated prefix,
re-reading a locked checkpoint without a new observation to establish,
or returning a full storage image when an exact compact acknowledgement
suffices. For each such step, delete it or name the invariant it uniquely
proves, the work it performs, and the narrower proof considered.

For any change to append ownership or routing, record the exact build and
ordinary Build, Plan and Play routes exercised. Use the existing harness and
matched retained inputs. Compare a fixed grant and observation batch against
short and long valid prefixes. Record commit and SQL statement counts,
full-turn load and codec counts, bytes transferred in each direction,
lock wait, validation, SQL write and acknowledgement, commit time and
dispatch-to-writer-ready. Identify overlapping spans and missing measurements.
Compare to the last qualified append implementation as well as the current
parent, so a regression already present on the parent cannot become the new
baseline. A focused failure blocks the affected boundary. Do not claim a cohort
speedup until ordinary writer-off evidence demonstrates it.

## Evidence that can falsify the design

| Decision under test | Owning benchmark and required observation |
| --- | --- |
| Choose an action before acquiring anything | [Right Action](../../evals/right-action-decision-benchmarks.md) separates utterance-only choice, context effects and anchored enforcement. Keep paired short continuations, supplied edits with contradictory optional votes, and an edit requiring an exact external lookup. These three protocols are registered and unrun at adoption. |
| Skip unnecessary reads without suppressing necessary ones | [Negative retrieval](../../evals/negative_retrieval/README.md) covers Shepherd, early-context reuse, partial answers and different-source controls. From Send count attempts, including speculative, failed and cancelled work, at every acquisition owner. An observed forbidden read fails. An incomplete journal leaves zero unproven. Report retained-context loading, target validation, and evaluator citation reopening separately. |
| Fulfill the action with exactly the requested effects | [LONG-CHAT-PAGE-1](../../evals/README.md#long-chat-page-creation) and [AW10](../../evals/plan-authoring-benchmark.md#aw10--maelthor-from-the-conversation) check draft, review, confirm, reload and retained citations. Long-chat probes currently cover part of acquisition. [Conversation to image](../../evals/README.md#conversation-to-image) distinguishes direction, generation and placement. Use the catalog's operator controls for receipt replay, stale targets, unavailable actions and absence of premature effects. |
| Preserve multi-hop speed and evidence | The [ordinary retrieval cohort](../../evals/README.md#ordinary-retrieval-benchmarks) measured **6.541 s median dispatch to writer-ready, 15/15 contexts, 72/72 evidence items**. Use it as the reference, with six seconds the optimization target. Keep the case requiring round two. Report median, slowest case, per-case timing, calls, package size and exact reopened support. The historical [combined opening ballot](../Plans/HANDOFF-RETRIEVAL-opening-batch.md) performed lexical discovery even on writing requests. Its timing qualifies the reference; its eager admission is retired by this design. |
| Detect host cost and user-visible regressions | Replay identical selected reads at short and long execution prefixes. Separate connection, lock wait, row transfer, validation, materialization, write/readback and commit using the [latency waterfall](../../evals/README.md#latency-waterfall). Report uncovered wall time and overlapping spans. Exercise the [Stafl trace](../Experiments/FIXTURE-Stafl-retrieval-continuation.md) and unseen contrasts with ordinary Jev and real source owners. Capture writer-ready and visible completion separately. |

## Delivery and deletion

Deliver serially. First qualify fenced batch acquisition on one existing committed owner with matched evidence, crash/retry, revoked access and short/long-prefix timings. Then adopt it on ordinary Build, Plan and Play with the no-retrieval exits above, removing each superseded producer as its callers move. Verify current, concurrent and rollback readers against retained records. Account for outstanding grants before disabling the last pending producer. Retain only compatibility justified by stored or in-flight state.

A routing or speed claim requires ordinary, unscripted evidence and the affected held-out contrasts. A controlled replay isolates costs. A signed-in smoke on the deployed candidate establishes what the user can do. For this migration, verify a no-retrieval action, a long-chat reviewed creation and an actual multi-hop request through the app. Preserve the one-clone evaluation protocol. Record measured regressions and missing owner observations against the existing benchmark. Any exception to the acquisition boundary requires a reviewed change to this decision with a counterexample and an acceptance case.
