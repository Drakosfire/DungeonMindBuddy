# World-first conversation and authoring

**Complete · 2026-12-12 · A1a.1 through A8** · [Acceptance evidence](#a8-final-reconciliation) · [Saved-path baseline](#saved-path-baseline) · [Design, diagrams and code audit](../Plans/PLAN-world-first-authoring.md) ·
[Roadmap index](README.md)

A GM can open Build or Adventure, ask about their World, write the first line
with Buddy, revise it, save and continue the same conversation. A new page
requires no preliminary save, source selection or routine review.

The [completed shared retrieval follow-up](archive/ROADMAP-shared-retrieval.md#world-first-retrieval-and-execution) records retrieval parity and conversation execution costs after A8. The workspace and first-save contracts below still apply.

## Gates for every slice

Use the [capability owners](../Plans/PLAN-world-first-authoring.md#independent-lifecycles-and-capability-owners)
for every entry point. Preserve one Adventure workspace across preparation and
execution. Apply the [first-save contract](../Plans/PLAN-world-first-authoring.md#first-save-and-recovery)
from A2 onward. Remove superseded gates, branches and contrary tests in the
same PR that replaces them. Record removals or explain any retained dependency.

### Ordinary World question

Use a question requiring World evidence without a page reference or edit.
Compare the same authorized World, question and evidence on Build and Adventure,
first with no saved work, then with a populated editor. Separate initial load
from work caused by Send. A question about the current page is a separate control.

- Require zero document creates, zero editor serializations, zero document
  snapshot requests for the workspace and zero authoring preparation per
  ordinary question. Assert these counts in focused tests with instrumented
  boundaries. Evidence reads for a requested citation remain valid.
- Require zero duplicate acquisitions of the same history or retrieval for
  the same turn. Distinguish legitimate follow-up queries, revision changes
  and recovery from repeated identical work. Include call counts in evidence.
- From A1a.1 capture the existing saved-path baseline. From A1b record
  [browser timing](../../apps/live-control-ui/src/agentInteraction/browserReplyTiming.ts)
  from Send to first usable reply rendered in view, in milliseconds per
  surface. Exclude spinners and progress indicators. Report sample count,
  cold versus warm state and comparable before/after values. Mark the first
  successful empty-workspace measurement as its baseline. Investigate and
  resolve repeatable regressions before closure. A blocked turn has no latency
  baseline. For service-only slices use route counts until the UI is available.

## Delivery order

Deliver A1a–A8 in order, one serial PR at a time from freshly fetched main.
The dependency column names the minimum prerequisite. The sequence keeps
shared conversation and editor changes out of competing branches. Each PR
includes focused tests and relevant documentation. A milestone closes only
when all its rows have evidence. Do not defer safety or recovery for a new
operation to A7.

| PR slice | Depends on | Outcome and scope | Proof before closing |
| --- | --- | --- | --- |
| A1a.1 · Capability decisions | Current main | Establish the shared capability view and reason codes on existing paths. Capture baseline timings and call counts. | Test each owner's allow and deny cases, including stale identity. Show saved paths still work and checking readiness initiates no editor or retrieval work. |
| A1a.2 · World retrieval and execution | A1a.1 | Admit explicit World-only Build and Adventure requests through authorized retrieval, provider execution and durable receipts. Keep saved variants strict. | On both routes cite evidence without primary work, persist absent-work provenance, reject forged scope and verify saved paths. Check ordinary question counts. |
| A1a.3 · Delivery and recovery | A1a.2 | Extend streaming, terminal validation and pending-turn recovery to World-only identities on both surfaces. | Interrupt delivery and recover the same receipt without duplicate execution. Reject wrong-thread responses. Cover saved and absent work. |
| A1b · First message | A1a.3 | Remove save-first controls and submit gates on both surfaces. Preserve World history, references where authorized and useful errors. | Signed in, ask from each unsaved workspace, follow a citation, ask a follow-up and reload. Pass the ordinary question gates and verify no ingestion or mutation. Switch away from a saved page and prove its context cleared. |
| A1c · Deliberate Graph writes | A1b | Expose the existing supported owner command on both empty surfaces, including Plan admission. Keep one writer and original receipt. | Brainstorm without writing. Create and connect in one command, open both links, reload Graph and retry without duplicates. Deny unauthorized writes. |
| A2a · Scoped draft identity | A1b | Adapt both workspace identities and distinguish empty, populated, dirty, saved and unavailable targets. Resolve Build’s null World scope for local IDs before any draft-aware turn. | Reopen the same local ID across users and Worlds. Test storage fallback, unbound draft preservation, discard, stale registration and guest isolation. No unauthorized draft reaches Buddy. |
| A2b · First save | A2a | Bind the original local draft and generation to the verified saved document on acknowledgment. Keep the conversation and unsent message independent. | On both surfaces test a delayed save with newer edits, uncertain creation, retry, reload and switching targets. Preserve newer text, one document and the same conversation. |
| A3 · Empty workspaces | A2b | Give both surfaces a blank start. Offer the mill as an opt-in Build example. Preserve existing drafts and saved pages. | Open fresh, recover a populated draft, discard it and start again. No example content in an ordinary prompt or save. Verify desktop and narrow layouts. |
| A4 · Draft-aware discussion | A3 | Supply bounded current text and selection for requests that need them. Separate draft, saved evidence and history. | Ask about an unsaved change and a conflicting saved fact. Verify attribution and citations. Switching targets cannot leak draft text. No write on discussion. |
| A5a · Write the first passage | A4 | Apply a requested title or first prose to either empty editor as an undoable local change. | Ask Buddy to start a page, undo, redo and recover locally. Typing or switching while Buddy replies prevents stale application. No automatic placeholder record. |
| A5b · Revise and append | A5a | Share selection replacement and append through native editor operations. Preserve unrelated content. | Revise one passage and append another on each surface. Move the selection mid-turn, retry and check that no replacement or insertion happens twice. |
| A6a · Build tools | A5b | Connect Build structure and authorized references to the draft. Keep saved-only operations scoped to verified revisions. | Insert a World reference, save and reopen it. Check eligible related context through existing ingestion. Brainstormed alternatives stay out of Graph. |
| A6b · Adventure tools | A5b | Author scenes and conditional encounters using Adventure structure. Preserve the saved edition requirement for Play. | Save a conditional encounter, start the correct Run in the same Adventure and conversation and check fresh chat against actual recap evidence. No planned event reported as played. |
| A7 · Continuity | A1c, A6a, A6b | Prove the A2 contract across all delivered operations, navigation and the transition into a session. Resolve integration gaps. | Delay a reply across first save, switch documents and return. Recover an uncertain save once. Verify one document, one turn, no stray edit and isolation after changing Worlds. |
| A8 · Final reconciliation | A7 | Reconcile per-slice removals, capability ownership and performance evidence. Close residual gaps. | Run the journey below, verify saved Build, Plan and Play regressions, inspect remaining save gates and record why each retained gate is needed. |

## Workspace lifecycle and performance lane

The optimization audit owns L1–L6. The World-first authoring thread owns
**A1a** and the A sequence, including admission, composer readiness, working
context, editor bridges, provider execution and conversation continuity.
The audit can measure these paths. Coordinate changes to shared contracts
and files before editing. Neither lane waits for unrelated PRs in the other.

| Scope | Responsibility | Evidence |
| --- | --- | --- |
| L1 · Shell | Keep navigation and projections compact across workspaces. | Measure usable desktop space and first usable content on cold and warm entry. |
| L2 · World library | Browse and permanently delete Worlds and objects with explicit confirmation. | Verify owner, affected and protected records, stale versions, interrupted operations, retry and readback using disposable data. |
| L3 · Lifecycle | Open, switch, close and recover work without stale selections. | Check pending edits, first save, back navigation and isolation across Worlds and accounts with the authoring owner. |
| L4 · Data acquisition | Remove redundant requests, snapshots, SQL and blocking reads. | Compare request counts, rows and elapsed time on the same workloads. Preserve authorization and revision checks. |
| L5 · Performance | Establish desktop Build and Adventure baselines before and after relevant A milestones. | Measure composer readiness and first visible reply. Check that a World question needs no placeholder save, draft serialization or edit preparation. |
| L6 · Retirement | Remove duplicate paths as replacements prove themselves. | Record retained checks and reasons by revision and line range. Reconcile with A8 and current main. |

Start with the PDF folder and direct-open release ([#6833](https://github.com/Drakosfire/DungeonMindBuddy/pull/6833),
[#6834](https://github.com/Drakosfire/DungeonMindBuddy/pull/6834)). Then integrate
[confirmed World, graph and PDF deletion](https://github.com/Drakosfire/DungeonOverMind/issues/119).
Buddy owns local dependencies, confirmation and recovery. WorldKeeper verifies
the operation and DungeonMind owns durable native deletion. Keep production
purge disabled until the paired releases, migration and recovery checks pass.
Continue independent lifecycle and measurement work while dependencies settle.

Track the [full repository audit](../Reports/Buddy-performance-audit-2026-12-11.md)
separately from A-row acceptance. Preserve file and line coverage, purpose,
disposition, before/after evidence and remaining gaps across revisions. Close
each change with focused checks and production verification for shipped behavior.

## Signed-in acceptance journey

Use an owned disposable World with known lore, an existing faction and a
session recap. Use dedicated test conversations and retain their exact IDs.

1. Open blank Build. Ask which settlements have temples, open a citation and
   brainstorm three orders. Verify that discussion alone created no page or
   Graph object.
2. Ask Buddy to put one idea on the page, revise it, undo and continue.
   Explicitly create a leader connected to the existing faction. Reload Graph
   and follow the receipt. Save the page, then check its eligible source links.
3. Continue in an empty Adventure in the same World. Ask where play ended,
   outline three scenes and make combat conditional. Save and start the session
   from that edition in the same Adventure. Verify the thread survives, edits
   target the session copy and the prior Build document remains untouched.
4. Reload and continue the thread. In a fresh conversation verify the leader,
   the relationship and the recap citations. The hypothetical combat must
   remain hypothetical. Switch Worlds and check that no draft or turn follows.

## Saved-path baseline

Before A1a.1, signed-in desktop, one first Send per fresh conversation on a
loaded saved editor in the Graph Corpus Roadmap test World. Both asked
“What do we know about Tamsin Reedvale in Harrow Gate? Cite the session
evidence.” Browser Trace measures the first usable DOM render before paint.
These single observations establish controls, not a speed comparison.

| Surface | Dispatch | First render | Saved render | Active message requests | Result |
| --- | --- | --- | --- | --- | --- |
| Build, Harrow Gate return | 14.4 ms | 13,538.5 ms | 16,457.0 ms | 7 | Cited the session one ledger and session two letter. Captured working context in 1.5 ms. |
| Adventure, A1a Harrow Gate preparation | 220.6 ms | 5,467.0 ms | 5,467.0 ms | 3 | No answer or retrieval trail. Captured context in 2.4 ms, requested the committed Plan revision in 215.8 ms and bound authoring context. |

Build reported 16,967 input and 3,279 output tokens across four calls.
Adventure reported 1,343 input and 234 output across two. Available list-rate
estimates totaled $0.000507 and $0.000029 respectively, excluding the final
unpriced call on each surface. Pending history polls every three seconds.
Trace counts alone cannot classify duplicates. See A1a.2 for the positive
evidence case and A1b for first-message timing. The missing answer is
excluded from successful response comparisons.

### A1a.1 release check

[PR #6839](https://github.com/Drakosfire/DungeonMindBuddy/pull/6839) merged
as `addf296aae2`. [Deployment 49028320214](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49028320214)
confirmed that revision live. Independent review found two silent rejection
paths. Added explicit-write basis and pending conversation checks, then
passed re-review, inventory, frontend discovery, 31 focused cases and
targeted TypeScript diagnostics. Removed divergent Send, keyboard, readiness
message and Plan save checks. Retained operation-time target validation.

On a loaded editor, the same question by Enter in Adventure and click in
Build added one turn each to the existing one-turn test conversation.
New conversation and Send disabled during dispatch. At 1280×720 and 390×844
the dark composer showed readable text, a gold focus indicator and distinct
Send controls. Narrow Build required scrolling past the toolbar and editor.
Track layout under L1. No theme styles changed.

| Warm, shared thread, one sample each | Dispatch | First render | Saved render | Active message requests | Reported input / output | Known partial list cost |
| --- | --- | --- | --- | --- | --- | --- |
| Adventure | 636.0 ms | 7,047.2 ms | 7,047.2 ms | 4 | 1,529 / 295 | $0.000033 |
| Build | 11.0 ms | 6,664.1 ms | 8,781.4 ms | 4 | 2,750 / 886 | $0.000061 |

Adventure again found no evidence and spent 628.3 ms requesting its saved
revision. Build described the draft without citing the sessions. Each made
two provider calls, the second unpriced. A1a.2 tested the same authorized
World evidence in fresh and continuing conversations. No latency gain is
inferred from differing history and missing answers.

### A1a.2 service evidence

The non-streaming HTTP route admits a current-World question without
primary work on Build and Adventure. [Route checks](../../tests/test_agent_turn_route.py)
cover scope and saved-work restrictions. [Execution checks](../../tests/test_plan_jev_harness.py)
use disposable PostgreSQL, published fixture data and synthetic provider
transports. Each surface cites the published assertion on a fresh turn and
a follow-up. A source-only question cites admitted text with Graph unavailable.
Each Send prepares the source once, queries Graph once and
calls the writer once. The controller selects evidence then concludes
retrieval. The follow-up reads history once. Replaying the same key
returns the stored citation without another acquisition or provider call.
Unavailable sources permit discussion. Unauthorized requests stop before
source preparation. No work or historical document resolver runs.

Removed the requirement to resolve a page for this operation, duplicate
provider checks and separate source pin assembly. APP 0243 retains the
saved checks and binds the new work-free receipt to its actual workspace.
Use forward recovery after storing these receipts. No saved rows change.

[#6843](https://github.com/Drakosfire/DungeonMindBuddy/pull/6843) shipped
`83e7658d06d` through the [APP 0243 release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49031446752)
after backup 49030677337 and fence [#6846](https://github.com/Drakosfire/DungeonMindBuddy/pull/6846).
Verified migration, parity, removal of the temporary secret and signed-in
Adventure reload with three prior turns. Current saved Build, Plan and Play
controls passed. Two older harness cases submit retired Plan v1 requests
and stop before dispatch. They cannot prove current Plan behavior.

### A1a.3 delivery evidence

The same six service cases now consume both retrieval and reply streams, drop the
terminal after commit and read the exact saved turn. Wrong conversation
returns 409. Readback and replay preserve citation presence, one retrieval
and one writer. The saved-work control switches the active conversation
before readback. All six synthetic route responses also passed the client
validator. The focused client checks cover altered receipts, changed owners,
thread mismatch, account isolation and a newer pending request.

Removed a redundant surface allowlist from source navigation and shared
the execution validator with saved Plan. The composer switches to this
delivery path in A1b, including visible timing and citation checks.

[#6851](https://github.com/Drakosfire/DungeonMindBuddy/pull/6851) shipped
`5b0d74b7ff5` in [49033715253](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49033715253).
Seven service and 56 client checks passed, including the hosted GET
allowlist and ordered reply preview before terminal delivery. Reopened
the saved Adventure and its transcript after cutover.

### A1b first message

Removed the Build source picker prompt, Adventure save prompt and saved
Plan history prerequisite. Both use the existing transcript, Send and
Enter. Context describes the World and excludes unsaved text. Run admission,
saved editing and guest access retain their own checks.

In focused composer tests both surfaces issued one World request and
zero document creates, snapshots, saved-turn submissions or history reads
before the reply. No draft or authoring capture enters the payload.
Switching Build back to empty removed the previous source. A lost Adventure
reply resolved with one outcome read and no second send. Six service cases
now include the captured pointer and both Graph follow-ups use the original
conversation.

[#6854](https://github.com/Drakosfire/DungeonMindBuddy/pull/6854) shipped
`f6fb769a56d` in [49035156955](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49035156955).
From a saved page, New page cleared the saved context. The signed-in Build
question cited both sessions, opened the red ledger recap and answered
the follow-up about the sealed letter. Both turns survived reload on the
untitled editor. Each had one active message refresh. Desktop, one sample each.

| Unsaved Build | Dispatch | First render | Saved render | Input / output | Partial list cost |
| --- | ---: | ---: | ---: | ---: | ---: |
| First completed turn | 12.3 ms | 15,884.8 ms | 17,449.8 ms | 19,325 / 3,086 | $0.000642 |
| Warm follow-up | 19.5 ms | 6,699.2 ms | 8,047.5 ms | 10,683 / 2,058 | $0.000376 |

The writer is unpriced. Compare the first turn against the saved baseline
with care. It searched multiple sources and spent 13,333.9 ms reaching
context ready. Adventure showed the same transcript but two sends produced
zero saved turns. Its local editor key was 165 characters for this World,
over the transport limit of 128. The repair uses the turn UUID on both
surfaces and the existing wrapping recovery notice to avoid clipping the
buttons at 390 px. The recovery layout has focused coverage.

[#6857](https://github.com/Drakosfire/DungeonMindBuddy/pull/6857) shipped
`47add46aba6` in [49036404723](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49036404723).
Eleven focused UI cases passed. Signed in on New Plan, the same question
cited both sessions and opened the sealed letter source. At 390 px the
follow-up distinguished evidence from inference. Text wrapped, focus was
visible and Send stayed separate. Reload retained all four turns and New
Plan. One sample each on the warm shared thread, one message refresh each.
Writer costs remain unknown.

| Unsaved Adventure | Dispatch | Context ready | First render | Saved render | Input / output | Partial list cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Desktop | 9.4 ms | 6,902.7 ms | 8,737.8 ms | 10,380.9 ms | 12,186 / 2,021 | $0.000365 |
| Narrow follow-up | 13.3 ms | 9,006.1 ms | 10,911 ms | 12,502.5 ms | 11,902 / 2,037 | $0.000381 |

### A1c deliberate Graph writes

Removed the unsaved command rejection and the saved Build receipt
dependency for verified commands without work. The existing Graph writer
and transcript links serve both surfaces. Focused service checks cover
owner denial, streaming, interrupted execution, same-key retry, replay
and both record IDs. Client checks cover readback and deliberate retry.
[#6860](https://github.com/Drakosfire/DungeonMindBuddy/pull/6860) shipped
`2689c9966f0` in [49038022430](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49038022430).
24 service and 71 UI cases passed, including conversation switches and
mismatched retry roots. In the signed-in test World, brainstorming Sable
Merefin left the revision and 27 objects / 4 relationships unchanged.
One Adventure sample reached first render in 6,135.8 ms with one refresh,
5,911 input / 1,133 output tokens and $0.000205 partial list cost.

Explicit commands on New Plan and New page respectively connected Sable
and Edda Quillfield to Lantern County. All four links opened the correct
records through reload. Totals reached 29 objects / 6 relationships.
Same-key retry was exercised in focused tests. The wrapped Build edge link
opened with Enter after a center click missed. [#6863](https://github.com/Drakosfire/DungeonMindBuddy/pull/6863)
shipped `486fe69360f` in [49038797096](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49038797096).
The shared action row kept the links separate with visible focus. Desktop
center click and keyboard activation at 390 px opened the correct edge.

### A2a scoped targets

Removed the Build local ID exception that discarded World identity and
the Adventure fallback that admitted ownerless drafts across accounts.
The editor registration exposes identity, generation and state without
serializing content. Focused checks cover the same ID across scopes,
unassigned recovery, changing accounts while mounted, guest boundaries,
blocked browser storage, discard, saved editors and stale registrations.
[#6865](https://github.com/Drakosfire/DungeonMindBuddy/pull/6865) shipped
`e681bf27307` in [49040066272](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49040066272).
23 focused cases passed. The signed-in Build draft recovered its title
and paragraph after reload and Back. A second New page was separate.
Adventure autosaved Beacon patrol and reloaded its own text. Returning to
Build restored the unsent message and both Graph receipts.

### A2a saved Build isolation

The old browser key identified a document alone. Current ownership cannot
prove who wrote an older local copy. Scope all hosted Build recovery keys
through the existing canvas storage adapter. Six focused checks cover a
real edit across two accounts, return to the original account, independent
World and journal keys, untouched unassigned bytes, local and guest flows.
[#6869](https://github.com/Drakosfire/DungeonMindBuddy/pull/6869) shipped
`432fa25a4b3` in [49040822289](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49040822289)
after two SSH timeouts. The signed-in Lantern beacon fixture reopened
with its saved paragraph. Reload during Unsaved changes recovered the
exact edited text and dirty status. Autosave subsequently completed.
The thread and Graph links survived first save but the unsent composer
message was missing on the saved page. Carry that regression into A2b.

### A2b first save

Deliver serially within this row. First expose retryable World allocation
on the existing creation routes. Then adopt it in Build and Adventure
in separate PRs, each with first-save, late reply and composer checks.
Nine focused service cases passed, including concurrent allocation,
changed inputs, padded World IDs, owner denial, retries after rename or
deletion, ordinary creation and
connected-page controls. Two fingerprint controls passed.
[#6872](https://github.com/Drakosfire/DungeonMindBuddy/pull/6872) and
[#6874](https://github.com/Drakosfire/DungeonMindBuddy/pull/6874) shipped
APP 0244 at `2973a58ef5b` in [49042933350](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49042933350).
Restore rehearsal, readiness and retention passed. Temporary secret removed and checked.

Build replaces the locked body and duplicate destination dialog on retry
with an editable draft and one verified editor snapshot. Fourteen focused cases
and TypeScript passed, including lost response, reload, newer typing,
composer isolation, switching drafts, a changed destination and fresh
import after failed activation.
[#6877](https://github.com/Drakosfire/DungeonMindBuddy/pull/6877) deployed
in [49044198922](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49044198922).
Switching between two local drafts restored each message. The first hosted
Save retained the page on HTTP 500. Runtime lacked read and insert on the
new allocation table. [#6878](https://github.com/Drakosfire/DungeonMindBuddy/pull/6878)
granted only those operations. Verified duplicate insert handling under a
restricted role and denied update, delete and truncate. After reload, Save
on the original failed draft opened Keeper ledger. Its exact paragraph and
unsent message survived autosave and another reload.

Adventure replaces manual candidate selection for new saves with one
keyed transport retry. Keep recovery controls for pre-key uncertain work and terminal conflicts.
Sixteen focused checks cover storage failure, late acknowledgments, Back,
unsent message transfer, newer titles, reload,
conflict, history, prior recovery and unreadable HTTP errors. [#6880](https://github.com/Drakosfire/DungeonMindBuddy/pull/6880)
deployed at `8f53e086f36` in [49045859119](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49045859119)
after an SSH timeout. Signed-in New Plan started empty. Third signal
autosaved and reopened once with its title, paragraph, unsent message and
both prior Graph receipts. Lost response and delayed typing were exercised
in focused tests.

### A3 blank start

Build starts and resets to one empty paragraph. The mill is parsed only
on **Use mill example** and can be undone. Retained content is never matched
against the example. Title-only transfer skips the empty body write.
Adventure already starts empty. Fifteen focused tests and TypeScript passed.
[PR 6882](https://github.com/Drakosfire/DungeonMindBuddy/pull/6882)
shipped in [49046771030](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49046771030).
Signed in at 1280 and 390 pixels, the example fit without horizontal overflow.
At narrow width the command inserted the image, read-aloud block and clue
table. One undo returned to empty. Reload kept the empty page and disabled Save.

### A4 draft discussion

Removed the blanket exclusion of unsaved text. Explicit draft questions
share a bounded excerpt with the writer. Ordinary questions skip capture.
Twelve route and service cases and eleven UI cases passed with TypeScript.
[PR 6885](https://github.com/Drakosfire/DungeonMindBuddy/pull/6885)
shipped in [49047751103](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49047751103).
In Build, Buddy identified a violet sundial as my selected draft text.
Citation five opened the session-one recap and confirmed Tamsin carried a
red ledger. The paragraph and local URL stayed unchanged. One comparison
used 24,120 input and 4,119 output tokens, $0.000877 partial list cost.
Dispatch took 55.5 ms, validation 17,381.6 ms. First render was unobserved.

### A5a first passage

An explicit instruction can fill an empty title or body through the original
editor. Removed the discussion-only restriction on these two local operations.
Eight service and fourteen UI cases plus TypeScript passed. [PR 6889](https://github.com/Drakosfire/DungeonMindBuddy/pull/6889)
shipped in [49048972007](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49048972007).
Build accepted a title and first paragraph. Both supported undo and redo and
survived local reload. Adventure title undo and redo passed without creation.
Adventure returned the first sentence in chat but the empty document had
no text position. Reproduced with a mounted Plan. Inserting at zero broke
undo, so both surfaces now share the editor’s empty paragraph. Eighteen
focused tests and TypeScript passed. [PR 6892](https://github.com/Drakosfire/DungeonMindBuddy/pull/6892)
shipped in [49049801757](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49049801757).
“Put that sentence about the sleeping ferryman on this page” inserted the
prior sentence, autosaved River Watch and survived reload (7,460 input,
1,308 output, $0.000246 partial cost). First save reset Undo by remounting
the editor. Removed document ID from the mount key only. Eleven focused
cases passed including Undo, Redo, journal ownership and navigation.
[PR 6895](https://github.com/Drakosfire/DungeonMindBuddy/pull/6895)
shipped in [49050726760](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49050726760).
Night Ferry autosaved its opening. Undo removed the sentence, Redo
restored it and reload kept the paragraph and same ID. The turn reported
7,564 input and 1,210 output tokens and $0.000249 partial list cost.

| First live sample | Input / output | Partial list cost | Validated |
| --- | ---: | ---: | ---: |
| Build title | 18,395 / 3,060 | $0.000662 | 12,108 ms |
| Build opening | 7,167 / 1,234 | $0.000238 | 7,654 ms |
| Adventure title | 7,097 / 1,172 | $0.000234 | 6,182 ms |
| Adventure opening before repair | 7,351 / 1,249 | $0.000243 | 6,890 ms |

### A5b revise and append

Removed the first-passage restriction on local prose edits. Reuse editor
transactions on both sides of first save. A readback never inserts text.
Twelve service and twenty-four UI checks passed. [#6897](https://github.com/Drakosfire/DungeonMindBuddy/pull/6897)
served `5da98649fdf` in 49051682844. Night Ferry retained the bronze bell
and paper boat after reload. In Build, moving the selection kept the first
answer in chat. One early retry stayed unsent. Reselecting applied the word
once. Undo removed only the owl paragraph and redo survived reload.
Five turns used 39,203 input and 6,101 output tokens ($0.001278 partial
list cost excluding writer).

### A6a Build tools

One Document context picker now serves a signed-in local draft and a saved
page. Removed the empty registration outside the editor. A section uses
the existing insertion and undo path. Eleven UI and fourteen service checks
and type checking passed. [#6901](https://github.com/Drakosfire/DungeonMindBuddy/pull/6901)
served `0987926e281` in 49052831023. Crossing at Sunrise and Lantern County
survived local reload, Save and reopen. Graph showed the location’s related
page and its link returned to `7755c267-a217-5209-bc6d-d6791864e7a0`.
Keyboard preview opened the right object. Editor, Save and reference fit
at 390 px with context below the editor. Screenshot timed out. The section
used 8,119 input and 1,217 output tokens ($0.000262 partial list cost).

### A6b Adventure tools

A blank Adventure now accepts one explicit three-scene fork. Reused the
existing outline route and round-trip checks, removing the need to stage
plain notes and convert them separately. Eight UI checks, sixteen service
checks and type checking passed. [#6904](https://github.com/Drakosfire/DungeonMindBuddy/pull/6904)
served `b3d5763ac90` in 49053798302. The recap answer distinguished a
planned visit from the session endpoint. The first fork stayed in chat as
one paragraph. Explicit heading instructions saved a valid fork in Plan
`2eec1c3b-7ea1-5c69-b91a-7fb871dcf42d`. The repair removes competing
format instructions from every edit and gives the writer the selected
shape. Retest a natural request, the edition and fresh recap lookup.

| Live turn | Input / output | Partial list cost |
| --- | ---: | ---: |
| Recap | 28,160 / 4,670 | $0.001049 |
| Unstructured response | 15,551 / 2,455 | $0.000556 |
| Explicit shape | 8,903 / 1,387 | $0.000282 |

[#6906](https://github.com/Drakosfire/DungeonMindBuddy/pull/6906)
served `6e25bc43379` in 49054508407. Sixteen service checks passed.
The same ordinary request wrote three scenes in one edit. Reopened Plan
`02d28c7a-d9fd-51e1-8a4d-3360d16eb3f2` had peaceful passage and a fight
only on failure. Start Play opened the toll decision in Adventure Run
`f1451852-40dd-42bf-abc3-a16b2f495d05` with the same 24-turn thread.
A fresh chat cited the red ledger delivery and declined to infer combat.
Opened the original recap and verified the gate warden. One reload hit
a 502. Retry restored the session note and chat. The original Plan and Build
page were unchanged. Fork and lookup used 9,183 / 1,358 and 15,082 / 2,302
tokens ($0.000290 and $0.000482 partial list estimates).

### A7 Continuity

On signed-in Build, Save showed “Creating page…” with the reply still
working. The editor switched to saved and kept its original blue-token text.
The answer landed in chat once with an unchanged-page notice. The switcher
showed one matching page. Switching to Lantern Crossing and back returned
`c85c8786-e3ee-57ee-8814-85b74bef45b5` with one request and no insertion.
The turn used 11,126 / 2,477 tokens ($0.000428 partial list estimate).
Switching to the G6 test World hid both the new saffron draft and the
thread. Reopening the original draft URL restored both.

Twenty-one focused UI checks passed across Build, Plan, shared history and
delivery. They cover lost create acknowledgements, reload with the original
operation, newer edits, late World changes and one recovered reply. Reused
A2b’s live failed-create retry and service allocation checks. No additional
recovery path or migration was needed. A8 owns final measurements and cleanup.

### A8 Final reconciliation

[A7](https://github.com/Drakosfire/DungeonMindBuddy/pull/6909) landed in
`00e05824313`. [#6910](https://github.com/Drakosfire/DungeonMindBuddy/pull/6910)
shipped `84e7357bb33` in [49056024339](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49056024339).
Independent review caught explicit passage and ruling requests losing their
intent. Those buttons now take precedence and retain saved eligibility.
The final head passed 38 focused UI checks. Type checking and 19 service
checks passed. Follow-up main through `600acae9342` left the working
target, composer and turn service unchanged.

#### Signed-in result

- Blank Build reported insufficient temple evidence. Brainstorming left
  the page blank and the Graph at 30 objects and six relationships.
  “Put the second one on this page” inserted only the Veiled Star passage.
  Undo and redo worked. See [selection revision](#a5b-revise-and-append).
- The disposable World had no faction. Used its existing Harrow Gate
  location for the leader link. One deliberate command created Prior
  Neris Vale and one relationship. Both receipt links opened and reload
  retained 31 objects and seven relationships. A fresh conversation cited
  that location. A faction-specific predicate was not exercised.
- Tagging the prior before Save made the page appear in Related context.
  The link opened `e3e2b9f3-e856-5577-a3d9-f77d383309f3` with the passage
  and tag intact. See [Adventure through Play](#a6b-adventure-tools) and
  [isolation across saves and Worlds](#a7-continuity).
- Desktop showed the blank editor, chat and context side by side.
  At 390 px the controls wrapped and chat started below the editor.
  The L1 layout audit owns the narrow scrolling cost. One early Enter
  during a Plan switch stayed unsent. Send worked once history was ready.

#### Performance result

Same desktop question as the [baseline](#saved-path-baseline), one warm
shared thread. Each row had one active-message refresh and cited both
sessions. Times are milliseconds from Send. Each row is one observation.

| Editor | Dispatch | Context ready | First visible | Saved render | Input / output | Partial list cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Build saved | 5.4 | 5,945.0 | 7,223.0 | 9,285.7 | 14,264 / 2,331 | $0.000446 |
| Build blank | 13.0 | 6,730.4 | 8,178.9 | 10,083.1 | 14,613 / 2,330 | $0.000462 |
| Adventure blank | 12.9 | 9,614.0 | 11,331.8 | 13,648.6 | 15,098 / 2,369 | $0.000476 |
| Adventure saved | 10.6 | 12,997.0 | 15,354.0 | 18,578.5 | 15,648 / 2,301 | $0.000486 |
| Adventure blank repeat | 12.7 | 12,028.6 | 13,611.3 | 16,448.0 | 21,737 / 3,321 | $0.000743 |

The first tab stopped reporting animation frames. Repeated in a fresh
tab. Earlier checks including that tab used another 110,599 / 20,125
tokens ($0.003840). All estimates exclude unpriced writer calls.

Blank Build’s A1b first render was 15,884.8 ms. Adventure’s was 8,737.8 ms.
The earlier saved Adventure failed to cite evidence. Do not infer a
speedup from these samples. Both blank Adventure samples spent longer
acquiring evidence. Time from context to first render was 1,718 and
1,583 ms versus 1,835 ms at A1b. Trace showed distinct retrieval decisions
over 39, 30 and 29 candidates on the repeat, followed by one writer.
No repeated request for the same candidate set. The independent L5 audit
owns provider variability and retrieval depth. Avoid cutting evidence for
a latency target.

The [composer checks](../../apps/live-control-ui/src/agentInteraction/WorldAgentConversation.planPlay.integration.test.tsx)
verify one dispatch and zero editor captures, authoring preparation,
workspace snapshots, revision checks, creates or history reads before
dispatch on both saved and unsaved surfaces. The [service checks](../../tests/test_plan_jev_harness.py)
verify one acquisition and writer across delivery and replay.

#### Retained checks at 84e7357bb33

| Owner and lines | Why the check remains |
| --- | --- |
| `WorldPlanAgentConversation.tsx` 5928–5995 and 7652–7678 | World authorization, history, single active turn and explicit evidence intent. Removed redundant preparation flags and the saved-editor detour for clear World questions. Ambiguous follow-ups retain workspace context. |
| `workingTarget.ts` 30–80 and 120–179 | Exact editor, account, World, generation, selection and saved basis before a local write. No replayed insertion. |
| `BuildSurfaceShell.tsx` 282–313 and `BuildReferenceCapability.tsx` 68–118 | First-save identity, matching World for a draft tag and verified saved identity for document-specific tools. |
| `PlanSurfacePage.tsx` 1600–1630 and 2343–2378 | Retry the same allocation. Require a clean verified edition before Run creation. |
| `models/agent_turn.py` 305–326 and `agent_turn_service.py` 7694–7704, 7840–7880, 8474–8483 | Separate absent-work discussion and explicit Graph commands from revision-bound operations. Preserve server authority and replay. |

#### Cleanup

Buddy reported four permanently deleted, zero failed and zero skipped.
Refreshed recent, archived and Trash inventories were empty.

| Test thread | ID | Turns |
| --- | --- | ---: |
| Adventure baseline | `5c508382-8c0a-4d4b-aafa-eb275dac461b` | 3 |
| World first | `3bbe13cf-abc2-4aa4-891e-4b8c4fa7ab1d` | 24 |
| Fresh Moon | `072b9001-757b-42fc-86df-63b8124169e9` | 7 |
| Verify Neris | `a66ef6e2-04cd-4b2f-827c-937efeef37fe` | 8 |

The earlier Build baseline was verified by name and empty inventory only.
Its ID was unavailable after deletion. Preserved disposable World fixtures.
Verified the original local database container ID and zero clients before
stopping it. Confirmed container and scratch directory removal.

## Evidence and closeout

For each row, update this file in the delivery PR or its immediate evidence
follow-up. Record status, PR and merged revision, focused checks, hosted
release and observed result, performance evidence, retired checks, cleanup
and the next open row. Distinguish service-only verification from a
user-visible workflow. Record failures and
specific remaining gates. Never mark a row closed on merge alone.

Follow [focused verification](../Guides/GUIDE-development-verification.md),
[Buddy design patterns](../Guides/GUIDE-buddy-design-patterns.md) and the
[deployment runbook](../Runbooks/RUNBOOK-buddy-production-deployment.md).
Use independent exact-head review for executable changes. Check changed UI
with keyboard, desktop and narrow layouts in the affected themes. Update the
[action catalog](../../evals/plan-authoring-benchmark.md#action-catalog) and
[owning benchmark](../../evals/README.md) as behavior and permissions change.
Delete and verify only the run's own test conversations after recording proof.

| Date | Scope | Status and evidence | Next |
| --- | --- | --- | --- |
| 2026-12-12 | Planning | Source audit and design recorded. The [Graph and corpus predecessor](ROADMAP-graph-writing.md) closed independently in [#6830](https://github.com/Drakosfire/DungeonMindBuddy/pull/6830). | A1a.1 |
| 2026-12-12 | A1a.1 | [Live and measured](#a1a1-release-check). Build test deletion confirmed by title and empty inventory. Adventure baseline deleted at A8. | A1a.2 |
| 2026-12-12 | A1a.2 | [Live service and release](#a1a2-service-evidence). | A1a.3 |
| 2026-12-12 | A1a.3 | [Live delivery and recovery](#a1a3-delivery-evidence). | A1b |
| 2026-12-12 | A1b | [Composer verification](#a1b-first-message) including Adventure repair. | A1c |
| 2026-12-12 | A1c | [Graph command checks](#a1c-deliberate-graph-writes). Pointer retest passed. | A2a |
| 2026-12-12 | A2a | [Scoped targets](#a2a-scoped-targets) verified. | Saved Build isolation |
| 2026-12-12 | A2a follow-up | [Saved Build isolation](#a2a-saved-build-isolation) verified. | A2b |
| 2026-12-12 | A2b allocation | [First-save service](#a2b-first-save) and Build verified. Adventure verified. | A3 |
| 2026-12-12 | A3 | [Blank start](#a3-blank-start) verified. | A4 |
| 2026-12-12 | A4 | [Draft discussion](#a4-draft-discussion) verified. | A5a |
| 2026-12-12 | A5a | [First passage](#a5a-first-passage) verified. | A5b |
| 2026-12-12 | A5b | [Revise and append](#a5b-revise-and-append) verified. | A6a |
| 2026-12-12 | A6a | [Build tools](#a6a-build-tools) verified. | A6b |
| 2026-12-12 | A6b | [Adventure tools](#a6b-adventure-tools) verified. | A7 |
| 2026-12-12 | A7 | [Continuity](#a7-continuity) verified. | A8 |
| 2026-12-12 | A8 | [Final reconciliation](#a8-final-reconciliation) verified. | Closed |

### Live World discovery

The signed-in Adventure baseline for Prior Neris Vale showed source searches
and exclusions while the saved replay contained two additional Graph hops.
World questions resolve discovery before admission. After the fresh turn wins
its claim, stream its recorded hops through the existing trail. Skip empty
queries and resumed turns. Do not issue a second discovery query or wait for
animation playback. Reduced motion keeps the static trail. The stream tests
cover empty discovery and the World discussion test compares emitted edges
with the admitted query on both surfaces.

### Citation response time

In an active signed-in conversation, prepare only the first eligible marker
(number 1) of the newest answer after 100 ms. Elsewhere in the same chat,
100 ms of pointer or keyboard intent can prepare that marker. Use the ordinary
authorized, pinned reader for text sections, body excerpts, clauses and
non-PDF Graph assertions. Share pending work with clicks and retain verified
text in the mounted disclosure for up to one minute. Failures remain retryable.
A mutation, changed answer, account or conversation, hidden tab or unmount
discards the cache. Do not rewarm history on every autosave. Guest access,
PDF rendering and mutable page reads stay outside this optimization.

Measure from activation to readable content. Separate first open, reload,
switch and repeat. A click that beats preparation joins the existing request
and still waits for verification. Keep authorization and exact byte checks
in the reader. See CitationLatency.test.tsx for request counts and invalidation.

#### Signed-in checks for #6916 and #6917

In the disposable Graph Corpus World on 2026-12-12, blank Build and blank
Adventure showed a first recorded hop at 2.36 s and 2.33 s for the same
Prior Neris Vale question. Previously neither showed one. Saved Build showed
a hop at 5.57 s for the Tamsin Reedvale question. Answer timing varied with
retrieval and model choices. The stream adds no second discovery request.

For the same older Build replies, native click to rendered excerpt in ms
(including input dispatch and observation) was measured on each marker,
then on returning to the first marker and reopening it.

| Evidence | First and switch before | First and switch after, no hover | Repeat before | Repeat after |
| --- | --- | --- | --- | --- |
| Graph | 651, 634 | 604, 603 | 550, 610 | 33, 33 |
| Text | 759, 1271 | 717, 751 | 1141, 1227 | 22, 35 |

Fresh first Graph opens took 33 ms in Build and 32 ms in Adventure.
First opens after reload took 30 ms for Graph and 34 ms for text. A prepared
second Graph marker took 31 ms. Older direct taps can still exceed 500 ms.
Avoid loading every answer to hide that cost.

Saved Adventure also produced a pinned related-page passage. Include exact
saved sections, source passages and verified related-page excerpts in the
same scoped reuse. Use the indexed passage endpoint for excerpts. Verify
the title, revision, byte ranges and excerpt hashes against the pinned claim.
Keep full related-page reads on demand. SourceCitedAnswer and SavedCitationAnswer
tests check read counts, byte mismatch and excerpt boundaries.

### Keeping live discovery in view

In a long signed-in chat the trail started at y=896 while the transcript
ended at y=895. The animation existed entirely below the fold. Follow
the expanded live trail within the sending viewport as the lazy panel and
graph appear. Move only enough to reveal it, keeping the top visible when
the trail is taller than the viewport. Yield to a reader who scrolled away
after Send and to the existing prose positioning when the reply arrives.
Collapsed, interrupted and historical trails do not drive scrolling.

The saved Adventure passage from Harrow Gate return revision 6 reopened in
28 and 27 ms after #6920, down from 311 and 287 ms. First click after reload
took 325 ms versus 344 ms. The verified excerpt contained just the sentence
about the gate warden opening the sealed letter.
