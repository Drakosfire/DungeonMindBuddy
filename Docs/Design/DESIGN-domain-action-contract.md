# Domain → Action governs conversation

**Target architecture.** The [current opening and replay rules](DESIGN-jev-first-pi.md#world-domain-v1-contract) are in service. The [downstream audit](../Reports/REPORT-domain-action-audit.md) tracks where execution still disagrees. This contract governs new work and migration under the [Agent Intelligence roadmap](../Roadmaps/ROADMAP-agent-intelligence.md).

## Two decisions about intent

1. **Domain.** Jev identifies the help the GM wants now. Remember retrieves what happened, Understand explains it, Imagine opens possibilities, Decide weighs them, Make produces something new, Change modifies something existing, and Run operates the game or application. Keep the recorded name Change until a measured, versioned change to Edit. Domain supplies context and narrows the authorized Action menu. It grants no access. When reported weights tie for first place, use Jev’s explicit top-ranked selection alone. Require all seven weights and a normalized tie within the existing 0.02 tolerance. Never merge menus or pick by order. Preserve historical unique winners and the original trace.
2. **Action.** Use Flash for [eligible Remember requests](DESIGN-jev-first-pi.md#hosted-remember-enrollment), including typed argument resolution in the same call. Jev handles the other six domains. The Action model selects the requested outcome from the actual available menu, using the domain and the same ordered conversation. Distinguish discussion, reading, drafting in chat, previewing, proposing, committing and reversing. A request to Make can end in chat. A request to Run can save a document. The action owns the outcome.

Preserve every exchange, its speaker, corrections and the current utterance. Distinguish GM instructions from quoted text, evidence and assistant suggestions. No arbitrary turn or token cutoffs. Make any missing context visible. If a GM asks to create a recap, Buddy asks for notes and the GM supplies them, the creation request is still open. If Buddy merely refreshed the GM on earlier sessions, the same notes alone do not request a save. Completion, cancellation, deferral or supersession ends the original mandate. A new instruction can resume work.

Downstream components may bind targets, verify permissions or request missing information. Preserve the effective action and scope. If execution cannot proceed, show the reason or ask for clarification. Record the selected action, actual reads and committed effects separately so a correct answer cannot hide an unrequested operation.

For World reads, carry the opening read verb on the selection record and verify it against the original Action result. The writer receives that verb in `requested_work` alongside any resolved arguments. A subsequent lookup during discussion leaves the original discussion intact. The verb grants no permissions and proves no actual read. Historical records without this field retain their original writer input.

## What crosses the boundary

Keep one linked record per Send. Reuse the existing records where they already carry these facts.

- Bind actor, World, conversation, original client turn, attempt, original surface, focus, selection and saved or draft revision. Record parent question, outstanding instruction and accepted correction by reference when relevant.
- Retain both exact requests and responses, model and prompt versions, offered options, selected labels, available probabilities and provider IDs. Keep raw votes separate from the effective action. Any difference needs an explicit rule, reason and corresponding trace event. Preserve historical decoders.
- Carry the settled action, requested effect scope and original references through every subsequent call. A helper may choose **how** to do that work. It cannot ask again **whether** the GM wanted that work. A later model can report insufficient information without substituting a different task.
- A real new request gets a new route. A clarification supplies a missing argument to the bound request. A retry or recovery consults durable state before execution. Never transfer authority from a prior completed turn.

## Selecting evidence

Bind each offered passage ID to the exact visible text in one authorized read.
The model selects a passage and explains what it supports. Buddy resolves the
source revision and reproduces the excerpt. Preserve distinct citations across
accounts, even if their titles or wording overlap. Reopening uses the saved
revision. Never search another source to rescue a failed binding. A valid
selection establishes provenance only. Assess claim accuracy separately.

### Saved lineup at Send

An original World question can retain `saved_lineup` with only the encounter
ID and saved revision. Combat Tracker uses its admitted workspace. Adventure
also supplies the settled saved scene through `origin_work`. The coordinates
are untrusted, confer no access or action authority, and participate in the
original intent fingerprint. A discussion retry inherits them from its parent.
Omission preserves the earlier request format. Keep the browser producer off
until all active readers support the field, including recovery after a write.

A selected read must recheck access, World, exact revision and any scene link.
[Read the saved lineup](../../src/application_state/combat_encounters/roster_evidence.py)
only for that target. A card plan, historical preparation and played events
answer different questions. Neither matching counts nor similar titles make
those sources interchangeable.

## Execution contract

| Stage | Question it may answer | Boundary |
| --- | --- | --- |
| Resolve | Which object, passage, sheet, content or title? | Use conversation and receipts. Default editable details. Clarify genuinely competing targets or material missing facts. Keep original focus across navigation. |
| Gather | What evidence is needed to perform this action? | Respect no-lookup and scope. Preserve provenance through selection, observation, writer and citations. A recap can establish reported play. A plan or roster alone cannot. |
| Compose | What text or arguments fulfill this action? | For creation choose composition, a referenced copy or an explicitly empty page. For editing supply a revision-bound change. No fresh discussion versus write election. |
| Validate and execute | Is this exact operation valid, authorized and still safe? | Recheck actor, access, target, revision, schema and constraints. Distinguish missing input, conflict, denial and invalid output. Never convert a preview into a save or a failed operation into an unrelated success. |
| Deliver and recover | What actually happened? | Bind visible, saved and reopened answers to the receipt. Verify effects by readback. Preserve Undo, idempotence, explicit review requests and permanent destruction safeguards. A lost acknowledgement is not permission to repeat a write. |

A tool result can change the plan for fulfilling the action. For example, an ambiguous document title can cause a targeted question. A source contradicting a premise can change the answer. Neither authorizes a different effect. Ordinary reversible changes need no extra approval.

## How to judge a turn

Find the first disagreement between the GM's requested outcome and the observed chain. Record later rescues and failures separately. A mistaken save vote rescued by a writer is a routing miss and a correct no-write outcome. A correct save vote followed by an unexplained refusal is a downstream miss. A correct refusal of an unauthorized target is a permission success. Missing evidence stays unknown.

Show the selected domain and action first in the explorer. Group retrieval by loop, expose the selected evidence and preserve expandable alternatives, exact calls and application transformations. Keep private campaign data in scoped traces. Publish aggregate results only.

Before retiring a duplicate decision, prove both positive execution and negative non-execution on the same existing cases. Keep the prior behavior available for historical replay. A low-confidence score alone neither grants permission nor justifies adding a new veto.

## Typed arguments

After Action selects a capability, resolve arguments from the current request and complete admitted conversation using one typed contract for all phrasings. A host may verify literal provenance, supported values, permissions, identity, revision, and receipts. Do not parse English command syntax or use punctuation to reroute the request. Report ambiguity against the selected operation and never silently save a subset. See the [tool audit](../Reports/REPORT-typed-arguments.md).

### Explicit replacement on the open Build page

When a fresh edit has no competing saved destination and the original Build
editor offers an unselected page, expose exact replacement alongside cursor
insertion and clarification. The writer supplies the GM’s explicit reference
to the open page, original text and replacement. Keep the document body out
of that request. Focus alone grants no write. Buddy binds the original Send
and saved revision, checks the live draft and applies the literal patch only
to a unique span. Repeat the checks under lock before writing. Preserve the
normal revision receipt and Undo. Missing, stale or ambiguous matches leave
the document unchanged. Named pages, prior results and pending questions
retain their existing target rules.

### Answering an edit destination question

When Edit needs the destination, retain the original instruction as a typed
question. On the immediately following Send, a whole, unique title can fill
that argument. An explicit answer on the current question card also works
after intervening chat. A different ordinary request gets a fresh opening.
A bare title after intervening conversation cannot silently resume an older edit.

The prior selection owns the edit. Do not run a new Domain or Action election
for a bound answer. Give the edit writer the original instruction and admitted
conversation, retaining campaign and session requirements. Recheck the exact
question, actor, title, document identity, revision and permissions at commit.
A missing or competing destination confers no permission to choose a page.
Keep historical rejected questions readable without synthesizing pending claims.

### Index reader before activation

App 0295 admits an Index origin only in the same draft-free World branch
as workspace. The stored origin remains `index` with the original instance.
The editor draft origin type stays unchanged. A World receipt must identify
the same World and origin. This migration replaces the two origin checks in
the installed turn validator without rewriting rows or replacing triggers.

This reader does not route fresh requests. The existing complete-only
Index path still owns legacy operations. Activate fresh routing separately
after verifying the installed validator, reader compatibility, historical
receipt replay and original-operation retry. Keep a compatible reader
after new Index World writes and recover forward. Never resubmit a saved
command as a new user request.

### Index activation after App 0295

Fresh draft-free Index requests for the current World follow Domain → Action.
The Graph owner can offer Add and Create-and-Connect through the same catalog
as Connect. The selected tool resolves typed arguments. Graphless legacy
requests cannot initiate Graph writes. The regular Home composer uses workspace.

On ordinary World openings offering Graph Add, graph_domain_wording=v1
distinguishes creating a new object (Make) from connecting existing objects
(Run) and revising existing content (Change). The requested object determines
the distinction even when a relationship is mentioned. This changes only
Domain descriptions. It grants no tools and leaves the segmented Action
menus and argument resolution unchanged. Reconstruct unmarked decisions with
their original wording. Retain a compatible reader after new writes.

For an existing v1 Index receipt only, match the original submitted fields.
A journaled direct write used graph mode none. Preserve that normalization
only for its old fingerprint and reject newly attached references. Reopen
the original result or recover its owner receipt without a second write.

## Editor placement history

After Action selects a Build or Adventure suggestion, the placement request uses every complete, admitted user and assistant pair in order. Preserve exact content, including corrections late in an exchange. An incomplete message cannot supply a missing speaker. The current instruction and original editor identity remain separate. History supplies references and grants no permission to save.

New placement reservations retain history_format=complete_v2. The writer verifies the same admitted exchanges before using the target. Unmarked reservations reconstruct the original three-pair, 1,200-character projection for replay only. After writing a new reservation, recover forward with a reader that recognizes this format.

### Opening a saved document change

The saved-passage read accepts an edit_document turn using the same owner
checks as a paragraph correction. The server verifies the committed journal
entry and its immutable versions in a single read snapshot. Only unchanged
saved bytes can receive a highlight. A nested Undo can restore those bytes.
The browser must also match the document and committed digest. An undone
edit or a stale document cannot redirect the reader to a nearby passage.

An insertion points to the added blocks. A move can point to the relocated
blocks when the preceding insertion and the result share a base and identical
payload. Other edits show the affected line interval. A pure deletion with no
surviving line has no highlight. The original document link remains available.

### Current saved lineup

A settled Combat Tracker encounter or a saved Adventure scene with a linked
encounter can supply an encounter ID and revision at Send. Only an eligible
GM Remember ballot can offer `read_saved_lineup`. These coordinates confer no
authority. Buddy checks the original World, current access, exact encounter
revision and any original card binding inside the completion transaction.
It renders the saved title, revision, count and names in order, retaining
duplicates. No catalog query, writer call or encounter mutation is needed.
An unavailable or changed target cannot substitute another encounter or
session. Earlier preparation and played events still use session evidence.

When the GM asks a follow-up about preparation or play, carry the session
forward. Naming Combat Tracker or an encounter identifies where the work
happened. It does not establish that the GM switched to the current lineup.
The Remember Action menu distinguishes these readings before tool selection.
A live encounter with identical names still cannot prove a historical roster.
