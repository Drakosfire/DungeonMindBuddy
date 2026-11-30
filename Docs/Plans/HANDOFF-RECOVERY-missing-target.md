# Recovery: continue when a Build destination is missing

**HOLD; all write leases released. Do not merge or deploy this draft.** The
user clarified that Buddy should recognize a blank active page as a destination
and start writing without asking for placement. The clarification-only reader
below does not satisfy that outcome. Its investigation and evidence are retained
for redesign; the serial successor must re-anchor and establish its own bounded
assignment and delivery sequence. The broader recovery goal remains active.
The user's one-shot questions about the former assumed behavior and existing
page placement tools have been answered; continue the revised investigation.

The exact failed turn's persisted draft capture was read in a read-only
transaction: its Markdown was one whitespace character, hence blank. Ordinary
Send uses `contextualProse` to decide whether to include a write capability;
`supportsRootProse` requires nonempty root paragraph text, so the standard
empty paragraph is excluded. The existing contextual catalog selects among
actual prose passages; a blank page has no such passage. Page-body/page-end
capture additionally calls a Markdown admission function that rejects blank
input. A successor must exercise the complete empty-page path, not merely
remove the frontend eligibility check. #3867's plain-page/ordinary harness
work is parked, but its historical prose lease and other current ownership
must be reconciled against the exact changed paths before activation. Preserve
explicit discussion, nonblank/unsupported pages, target identity, stale draft,
retry and receipt safeguards. This source inspection and the capture are not
end-to-end verification or a deployed fix.

The former ACTIVE investigation and contract slice was as follows. The
user authorized the general recovery objective through production. This serial
lane is `codex/recovery-missing-target-serving` at serving base
`ebf542fa23a71a537d7c3b8b45fba56302669722`, in the current isolated checkout.
The design predecessor is main #5242 (`9910b9bb0851166229872118e8bb49c240f5b912`).
The unmarked Stafl turn selected current-page writing and source lookup but had
no write capability; the serving harness returned 409 before source acquisition.
Exact-turn read-only inspection found no retry marker or incoming retry edge.
Marked-retry drafts #5243 and #5244 are on HOLD with their leases released;
they do not fix this incident. #5241 owns shared source-append persistence and
must not be edited here. Recheck current serving and all active leases before
each dependent implementation or release.

## Outcome and safety

When the author sends a request and Buddy cannot determine an authorized page
destination, the conversation must not lock or end in a generic interruption.
If the intended deliverable can be determined as a source-backed answer in chat,
complete it with admitted evidence and citations. If the author actually wants a
page edit but placement is essential, ask a focused inline question and preserve
the original request for an explicit continuation. A model's writing vote alone
is not permission to insert, save, or silently replace an explicit edit with a
chat-only answer. No source lookup is admitted merely to resolve a placement
question; explicitly requested research remains available after its action and
scope are resolved. Preserve source access, selected-target and retry fences.

## Contract work and delivery topology

1. Characterize the existing inline question, source-free terminal and persisted
   completion/readback owners. Propose a general, versioned distinction between
   missing capability, ambiguous edit destination and independently requested
   research. Prove how answers resume the original work and how old records and
   rollback readers remain valid before choosing a producer design. Do not
   introduce a corpus-specific branch or reinterpret historical records silently.
2. If a new persistent or prompt contract is necessary, deliver a reader-first
   prerequisite before its producer. Name the exact parent and merge/rebase
   order in an amended handoff; do not dispatch the producer before reader
   qualification. A reader may recognize the future shape but must not emit it.
3. Deliver the smallest ordinary Build path with owning HTTP and UI coverage,
   then integrate and deploy against the actual serving parent. Verify signed-in
   user action, cited answer or explicit clarification, continuation, page
   unchanged before a separately authorized edit, and reload. This is one slice
   of the overall recovery loop, not completion of the broader goal.

## Reader-first lease and sequence

The frozen Build menu digest distinguishes the proposed behavior from historical
turns. A reader may register a new general menu and interpret only its missing
current-page target as an inline clarification; all older menus retain their
current interpretation. The new guidance distinguishes asking for research from
an explicit page edit. The existing producer continues to select its old menu;
no new record may be emitted until the reader and compatible rollback are live.
An explicit edit receives a question, not a page mutation. The question must
also allow answering in conversation, so an incorrectly selected writing vote does
not force the user to invent a page location. It carries the original request
through the existing inline clarification continuation.

This reader-first branch targets `codex/conversation-image-8ab-base` at
`ebf542fa23a71a537d7c3b8b45fba56302669722`; after its independently reviewed
merge and live reader qualification, the producer starts from that actual merged
serving revision, not this unmerged head. Deliver and verify the reader first,
then rebase the separately reviewed producer on it; recheck the serving parent
and #5241 before each merge and activation. This lane owns only
`src/application_state/agent_conversation/build_intentional_response.py`,
`tests/test_build_intentional_response.py`, and this handoff. #5241 owns its
separate execution/persistence paths; #5243 and #5244 have released their leases.
The reader does not change source-free admission or the producer. Prove the new
menu is recognized, old menus and stored completion reconstruction are unchanged,
and the missing-target projection is selected only by the new menu with the exact
barrier and questions capability. No provider call or database is needed for these
reader-only controls. Ordinary HTTP, fresh decision behavior, action catalog and
benchmark coverage belong with the producer.

No ports, provider, database or scratch are allocated at start. Use one owned
disposable App clone for serial database cases; never use production data as a
fixture. Verify marked and unmarked requests, explicit edit versus research,
missing and stale targets, source/permission denial, unknown outcomes, duplicate
dispatch and unmodified page, plus unseen controls. Keep model votes and actual
source evidence intact. Check current and rollback readers on stored records.
Collect focused evidence at exact head, independent code review, required checks,
and release/rollback qualification before production activation.

## Initial characterization

On serving `ebf542fa`, `placement_question` requires a captured capability and
an unresolved placement. `selected_contract` projects such a selection to the
existing clarification contract, and the writer asks one inline question. The
source-free terminal allows that placement question without source acquisition.
The UI continuation includes the original request and the author's answer; the
Stafl fixture checks both page-body and anchored placement continuations. These
are existing component and synthetic workflow evidence, not a live acceptance
claim for an absent capability.

For the reported shape, placement is absent rather than unresolved, so
`placement_question` returns none; the harness raises before the writer, and the
source-free terminal does not accept a `source_lookup` vote with this barrier.
Removing only the exception would therefore not establish a useful response.
Changing `placement_question` or the terminal in place would also alter how
historical executions are interpreted by selected-contract and writer validation.
Any proposal must explicitly fence old behavior and prove compatible readers,
including interrupted and completed turns; it must not merely relax source or
completion validation. Existing unknown-outcome, author intent and explicit
page confirmation controls remain unchanged.

The serving harness may settle its deferred Graph query after the source-scope
ballot but before `_native_completion` examines `placement_question`. Therefore
the future producer must explicitly suppress that settlement when the bound
future-menu question is the terminal action; changing the later terminal alone
does not prove zero acquisition. Verify actual dispatch attempts, including
failed and cancelled attempts, and preserve lookup when the author continues
with a research answer. This is a producer requirement, not reader evidence.

## Decision-only development probe

On reader head `eea7f6864219`, one paired Jev call per arm was made for each
of five frozen development requests: the reported utterance, explicit chat
research, explicit page edit, a generic future-page research request, and an
explicit ask-first request. Both arms had identical synthetic page context,
options, model, zero transport retries and a 30-second deadline; only the menu
guidance differed. The reported utterance used a generic page title, not the
exact original application context. The frozen host-side input file SHA-256 was
`4bc26119463b523bec68e48c32661fe095415440f5ffc6debec9639862c1a233`;
case/arm labels and expected judgments were not sent in the model request.

Both arms chose page writing for the reported utterance, discussion for the
explicit chat research, and page writing for the explicit edit. The generic
future-page research control changed from page writing to discussion. Both
chose discussion for the explicit ask-first control, rather than clarification.
Thus the guidance alone did not fix the reported vote, and the ask-first control
is an unresolved routing miss. These are one-sample exposed development probes,
not held-out accuracy, ordinary workflow, or production acceptance evidence.
The candidate must still handle an incorrect writing vote without inventing a
write destination. No source, writer, App database or page mutation was used.
Ten TypeSafe Jev calls used 21,329 input and 2,075 output tokens; provider cost
was unavailable. Disposable input and runner files were removed.

### Continuation decision probe

A separate exposed development probe used the UI's continuation message shape
with the proposed question, the reported utterance or a generic harbor request,
and an explicit answer-in-chat or page-end answer. The same synthetic page
context and options were used in baseline and candidate arms; each case/arm had
one Jev call with zero transport retries and a 30-second deadline. Both arms
selected discussion for both chat answers and current-page writing for both
page answers. The page cases deliberately had no captured write target in the
synthetic state; the votes grant no insertion or Save authority. The host-side
input SHA-256 was `3e432f02c1c14df30fa90436c61227c11cd535d4668554dcd4dc87984f6f2860`;
case/arm labels and expected judgments were not sent in model-visible input.

This measures only one decision sample per arm, not the mounted UI, real
continuation, retrieval, target capture, writer or saved page. Eight TypeSafe
Jev calls used 17,560 input and 1,660 output tokens; provider cost was
unavailable. No source or App data was read, and disposable input and runner
files were removed. Reproduce through the ordinary app with fresh controls
before claiming continuation works.
