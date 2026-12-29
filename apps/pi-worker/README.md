# Conversation worker

A fresh World Send starts in Pi Agent Core before Jev selects work. Buddy supplies admitted dialogue and the authorized opening menu. In one `runAgentLoop`, the host-backed `streamFn` requests Jev, then `finishTurn` consumes the validated choice. Ordinary discussion continues directly to the writer in that loop. The host settles the selection, authorizes and streams the GenerationEngine request, and owns the durable reply. Pi emits the committed prose as its terminal assistant message. No Python phase loop or `apply_selection` tool participates in that path.

The World host supplies a `reads` array. The named subset of offered World reads runs in this same loop. A World choice without a registered owner is invalid. Revision replies, chat drafts and interface previews stay in that invocation. Earlier work-bound entries and recovered writers retain their existing protocols below. Buddy owns authentication, budgets, admitted evidence, the provider envelope and recovery.

Use Node 22.23.0. Run `npm ci --ignore-scripts` then `npm test` here. The tests build the production bundle and exercise it as a child process with an empty environment and read access to the bundle. Only the bundled module belongs in the runtime image. Pi's package graph includes provider dependencies for development. The bundle supplies an explicit host transport and has no default provider.

## Host contract

Lease one process exclusively until its terminal frame. Each line is one UTF-8 JSON object. Host frames and worker control replies are bounded to 1 MiB before LF. The single writer input reply can use up to 4 MiB for the two admitted frames and nested JSON escaping. Provider budgets still apply. Start a fresh World turn with `{"phase":"world","messages":[{"role":"user","content":"…"}],"menu":["discuss","read_source"]}` using the exact ordered Jev options. Outstanding work uses `resume` with the original ballot digest and its operations, or a pending revision digest. A named action alone may start at `decide` with a finite offer. Prepend complete user/assistant pairs in chronological order. An empty resume offer with no pending revision continues only the authorized writer. Never send credentials, receipts, record IDs or raw tool results.

Worker frames contain an event and a process-wide sequence starting at 1. Reply once per request with the same sequence, for example `{"sequence":1,"result":"written"}`. For World, bind `world` to the SHA-256 hex digest of compact UTF-8 JSON `[messages,menu]`. Append the registered lists in order (`reads`, `proposals`, `actions`, `responses`), then the optional revision objective digest, omitting absent fields. Append the choice to this same array for the selection digest. The choice has `work` (an offered label, or null only for an already resolved pending answer) and `revision` (true for continuation). Reject any mismatch before dispatch. Other starts bind model requests to ordered role and content pairs. Validate phase, sequence and digest before dispatch. Use Buddy's authoritative inputs and existing provider checks. The digest checks fidelity and grants no authority.

| Event | Host work | Allowed success result |
| --- | --- | --- |
| world | Run the authorized opening once and retain the full event. | choice |
| session_write | Deliver the immutable Adventure session packet bound to the selection and the authorized session digest. | written |
| document | Bind the original messages, ordered menu, eligible actions and admitted work digest. Run the document decision once or restore its verified receipt. | work label and selection digest |
| document_work | Resolve scope only for the selected document tool. A registered effect instead goes directly to the action owner. | target offer, settled question, receipt or next retrieval grant |
| target | Bind the actual document decision and its first permitted read operations. | selection digest and authorized operation, or null operation for placement |
| document_place | Recheck the authorized location against the original document. | next retrieval grant or settled writer |
| context | Settle the admitted choice. Supply authorized work fields, rules and evidence. | material |
| write after context | Verify the returned input and authorize the exact writer request once. | `{"written":"…"}` with the exact saved assistant text |
| revision | Compare only the admitted objective, or recover its verified receipt. | selection digest or replayed |
| revision_write | Use the authorized revision writer or reply to the pending offer. | written or reassess |
| revision_reassess | Resolve a confirmed no-effect wording response on the unchanged target. | written |
| choose on resume | Run the exact offered ballot. | operation and selection digest |
| read on resume | Apply the bound operation and refresh available tools. | offers, basis and objective |
| decide | Resolve one authorized named tool. | name and arguments or declined |

Reply with `cancel` or `failed` to terminate at any request boundary. Terminal events are `complete`, `cancelled` and `failed`. Never acknowledge a terminal event. On a protocol violation, process loss, in-flight cancellation or timeout discard the lease. Reconcile through Buddy's ledger. A lost terminal event cannot invalidate a saved outcome or authorize another dispatch.

The host can request reassessment once per invocation after confirming that the first wording response had no effect. World keeps the bound revision selection digest. Resumed work uses the same revision writer and reassessment boundary. Bind its original role and content pairs to the initial grant, then chain each choice and renewed grant into the digest. The host continuation owns fresh validation and changed input. The worker never receives proof or invokes a provider. Ordinary completions, failure and cancellation cannot resume.

## Registered World reads

Append the ordered `reads` list after the menu in both initial digest arrays, before the choice. A read must be in the opening menu and in that list. An accepted revision can read sources within its own authorized scope. Pi emits one typed tool call for the selected batch. The tool has no free arguments. The host already holds the validated model selection and checks the binding before doing work.

* `read` consumes exactly that selection. Respond with `{observation,offers}` in that order. The observation is a nonempty model-safe string. Offers are a fresh list of at least two available retrieval operations including `finish_retrieval`, or empty when the host has closed retrieval. The host enforces access, progress and budgets.
* `prepareNextTurn` takes the actual tool result and replaces the executable tools. An open offer requests `choose` for one authorized decision. Respond with `{operation,selection}` where selection is the lowercase SHA-256 of the retained decision. Only an offered operation can proceed. A closed offer or a finish decision proceeds to `context` without another ballot.
* Bind each subsequent event to SHA-256 of compact JSON `[previousDigest,result]` for each read and choice result in sequence. Context and write share the last digest. Repeated identical open observations with the same offers, invalid tools and tool errors stop the loop. Cancellation and failure cannot generate a recovery call. The next invocation has fresh state.

## Ordinary World writer input

After a discussion choice, `convertToLlm` asks the host for the current authorized material. The host sends model-safe work and evidence fields encoded individually as canonical JSON and one rules frame. It withholds the conversation and current question from this second message. The worker already has them. The Jev opening retains its own narrower history policy.

`transformContext` keeps the admitted messages and removes the internal Jev completion. `convertToLlm` preserves each speaker and exchange once inside `dialogue_reference`, retains the existing rules and evidence fields, and places the last user message in `user_question`. Existing decisions and pending options stay in their admitted roles. Source text has no instruction authority. The host-backed `streamFn` returns the three actual provider input messages in the private `write.input` field. Never log the socket or this payload. No provider secrets or host identities enter the worker.

The host checks exact frame contents against the native admission, binds the accepted input digest and checks the SDK-prepared body again before dispatch. The worker result supplies the request. The verifier cannot repair it or prepend history. A mismatch ends the lease without sending a substituted request. Revision writers and recovery of previously frozen requests retain their original input contracts.

## Named Graph operations

A named start includes an `offer` with finite argument choices. A dependent request may also include one distinct `nextOffer`. The host provides the selected name and aliases or declines. Pi validates the call before emitting `invoke` with the digest of the name and arguments. A verified `committed` outcome with explicit `advance: true` unlocks that next offer once. Every other status terminates the request. Neither a second call first nor a repeated first call is valid.

The initial Jev choice covers the complete explicit pair. The host stores the additional target, predicate and operation key in the native creation journal before committing. Only the verified created ID can fill the second source. Recovery checks the native receipt under the first key, then reconciles the dependent key. A missing second operation enters Pi with only the remaining bound connection. The host uses the original child revision so intervening Graph changes cannot silently change the target. No further provider call is needed.

## Host activation

The [World bridge](../live_control_server/services/pi_world_loop.py) registers
the source, saved work, draft and combined read choices actually available on
this Send. These reads no longer transfer to a second Pi invocation or the
Python specialist phase dispatcher. Each tool call consumes one acknowledged
selection. The host returns the next authorized Jev state or closes with
the sealed material from the native writer projection. Host grants, exact
source access and citation checks still apply. No ballot or observation
is an instruction or a grant. Actions, active revisions and previously
authorized writer recovery keep their explicit owners.

## Reviewing a read

For an evidence review, Pi keeps the latest successful selected batch as a tool
result after removing internal menu updates. Its text contains the entire
admitted review snapshot. The private `review.input` carries this exact text.
The host compares the full frame with the offer and checks the projection
against current state before using it for inference. Never log the frame.
Earlier snapshots, candidate menus and role-like text inside records cannot
supply additional speaker messages.

Only an open World source search can offer a review. A settled, reviewable
batch must have read a page or session and have another candidate. The host
skips mixed Rules batches and oversized observations. The same Pi loop can
ask the configured reasoning model through GenerationEngine before
streaming. At most two reviews can run per attempt. The second requires
a new candidate selection and newly settled page or session evidence after
the first review identified a missing fact. Each review has a distinct
provider attempt and event. A finished, stale or interrupted review cannot
be repeated. The request includes projected records, dialogue and remaining
labels. It carries no effects. The review can finish, suggest a clarification
or request a missing fact through one native `read_source` function call.
The worker accepts the original `call_id`, `name` and argument string. Pi
executes that ID once with the validated detail. A text reply naming a
function grants no authority. On a second inference with a read offer,
the initial question and history appear once. A `function_call` with the
original argument string precedes its `function_call_output` with the same
ID, additional admitted pages and sessions, and the updated remaining menu.
If a previous record no longer matches the authorized prefix, that exchange
cannot be replayed.
Jev still chooses from authorized candidates. The missing fact is untrusted
advice. The review cannot enlarge a card-only scope or supply a citation.

The attempt, request digest, response digest and last authorized event bind
the review to this turn. The host renews the claim and rechecks World access.
A malformed or stale response stops the lease. The final writer receives only
the authorized projection and any bound clarification. A review never replaces
the writer, and a recovered writer does not revisit the review.

Discussion binds the admitted speaker sequence directly from Pi's original
prompt prefix. The host verifies the same history digest at `context`.
The first turn and follow-ups both proceed directly to reply. History
requires no tool call and grants no permission to read World sources.

## World suggestion placement

For an offered Build or Adventure suggestion, append the ordered `proposals`
array of `{name,source}` entries after `reads` in the initial frame and digest.
Only a retained suggestion can invoke `place_proposal`. A source-backed
suggestion first completes its authorized read choices in the same invocation.
If the last read closes the offer, bind that closure to the selected batch.
The verified writer projection still carries the actual authorized evidence.

At `place`, the host verifies the original selection and resolves the target.
It returns only `{bound:true}` or `{bound:false}`. Bind that result into
the digest for both `context` and `write`. A missing, stale or ambiguous
target can still receive a chat reply. No suggestion applies an edit.
Neither an ordinary discussion nor a source read grants placement access.
Writer recovery continues from its retained reservation without another
placement request.

## Registered operations

The World envelope appends an ordered list of actions to the digest after
any proposal menu. Each work choice maps to its owner. A null work choice
belongs only to the admitted pending question. Previews, direct requests
and answers must match the original decision before the owner receives a
claim. Only the host can authorize or settle that claim.

At the action request the host either returns the owner's final outcome
or offers finite argument choices. Pi validates a named call against the
current choices. A successful observation can replace the choices. A
dependent step requires the committed result and the exact previously
offered step. Each step uses its own journal identity. A question closes
the invocation. A later answer starts a new Send.

The terminal receipt carries only the owner and outcome. A failed
acknowledgment after durable completion cannot trigger another invocation,
provider dispatch or effect. Recovery checks the original operation.

### Domain before World Action

A registered World opening can specify `domain: "v1"`. Inside the same
invocation Pi first emits `domain` bound to the existing opening basis
with `"domain_v1"` appended. The host verifies the complete Jev response
and supplies `{selected, receipt}`, in that order, with the primary domain
and a lowercase SHA256 commitment to the vote. Pi appends that object to
the basis before requesting `world` (Action). Only Action may choose
from the existing menu. The vote never adds tools. An absent version
keeps the previous protocol. Resume does not request a new domain.

When an earlier question is open, its registered null-work owner may
resolve the message before the Domain request leaves the host. In that
case Pi binds `{continuation: owner}` instead of a vote and accepts only
that owner's null-work answer without revision. A topic change still
takes the full Domain and Action path. An explicit question control goes
straight to the existing owner.

For a fresh World Find or List response, the worker requests `inventory`
with the selected action digest. The admitted writer binds records
and terms in one `search_corpus_catalog` request using the original dialogue
and question. Find also binds whether the target is one object, an
explicit set of objects or unresolved. Spelling variants of one name
are distinct from alternative targets. An unresolved target clears all
terms before any read and the host asks for clarification. List retains
its flat query. The writer receives no catalog. The host compares normalized title
and statblock name substrings and returns both names and counts. It
checks access before reading and commits the result with its exact local
answer. Pi receives `{written: text}` and completes without another writer request.
Historical catalog snapshots retain their writer-based replay. Use a reader
that understands local inventory results after the first new completion.
