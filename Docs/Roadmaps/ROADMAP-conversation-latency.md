# Conversation latency

Production verification · 2026-12-19 · Adventure and shared Build paths

Measure from desktop Send to the later of actual context readiness and the
end of the visible preparation state. Halve the matched median, target under
four seconds and pursue two where practical. Improve p95 and time to usable
and saved replies. Keep answer quality, scene and revision accuracy, owner
checks, recovery and editing capabilities intact.

## Production findings

On the same disposable Adventure scene, median readiness fell 51% and
p95 fell 52% from #7669 to the pooled #7747 runs. Both 20-send runs
independently cleared the 696.5 ms median threshold. These were warm
repeated questions in a long conversation. Each answer cited both scene
facts once. The verbatim excerpt used two sentences despite the request
for one. The historical 8.51 s report was a different, two-decision turn.

| From Send, ms | #7669 median / p95 (20) | #7747 median / p95 (40) | #7767 median / p95 (20) |
| --- | ---: | ---: | ---: |
| Context ready | 1393 / 1845 | 681 / 881 | 684.3 / 857.7 |
| First usable reply | 2399 / 3659 | 1545 / 2171 | 1519.5 / 1901.3 |
| Saved reply | 2991 / 5385 | 1846 / 2560 | 1828.9 / 2232.1 |

[Production run 50496177037](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50496177037)
confirmed the cumulative gain on #7767. Across 20 consecutive warm repeats,
dispatch took 17.3 ms median and the visible preparation state ended at
295 ms median (359 ms p95). Context readiness came later every time.
Median readiness fell 50.9% against #7669 and p95 fell 53.5%. All 20
answers retained both facts and the same sentence-count limitation.

Each send made one transcript request and one routing call. No measured
storage operation opened a connection. Median HTTP entry to trace start
was 29.6 ms. Routing began 254 ms after trace start and took 245 ms
through SDK completion. Keep routing for intent and tool selection.
Requested and returned models matched (jev-1.14.0 and gpt-6-luna).
Usage totaled 163,640 input and 3,778 output tokens. Cost and cache split
were unavailable. This sample establishes neither cold-start percentiles
nor the isolated effect of connection reuse.

The visible preparation state cleared by 444 ms median and 597 ms p95
on #7747, before actual readiness in all 40 cases. The largest remaining
cost after readiness was writer generation. Keep authoritative revision
and owner checks, the recovery commits and the second routing decision
when the first cannot resolve scope. Expanded diagnostics reproduced
an eight-second wait under load. The original durable trace accounts for
the full interval with bounds, but cannot isolate ingress from scheduling
or prove the same cause. See [the reconstruction](#original-adventure-delay-reconstructed-from-durable-observations).

### Replacement worker and routing checks on #7758

[Production activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50487274515)
replaced the worker with the Adventure composer still focused. The first
keystroke triggered one zero-body 204. The worker spent 528 ms warming
before Send. The first Send then took 46 ms for history, including 4.3 ms
decoding versus 392 ms in the cold #7756 observation. These are individual
observations. They do not isolate total latency savings. An immediate
paste and Send can still race the hint.

| Single production checks, ms | Cleared | Ready | Usable | Saved |
| --- | ---: | ---: | ---: | ---: |
| Scene question | 660 | 1109 | 2503 | 2836 |
| Unspecified warning | 506 | 698 | 2302 | 3008 |
| Explicit append | 511 | 1379 | 2937 | 3120 |
| Explicit append with conditional clarification | 525 | 1222 | 2770 | 2985 |

The question cited both scene facts. The unspecified warning received
a focused question about wording through discussion. It did not reach
placement, so the reply alone cannot establish an edit handoff. Both
fully specified edits reached placement and finished retrieval there.
Each showed one proposal. Dismissing both preserved the original scene.
Requested and returned jev-1.14.0 and gpt-6-luna matched. Across the four
turns 48378 input and 1208 output tokens were reported. Cache split and
aggregate price were unavailable. These checks supplement the earlier
distribution and do not replace it.

## Baseline in milliseconds

| Production sample | Send to dispatch | Dispatch to context | Context from Send | Terminal from Send | First usable and saved DOM |
| --- | ---: | ---: | ---: | ---: | ---: |
| Reported Adventure turn, n=1 | 543 | 7969 | 8512 | 11484 | 11743 |
| Disposable saved scene, n=1 | 397 | 3131 | 3528 | 8241 | 10084 |

These are different requests. Neither is a distribution or evidence of an
improvement. DOM marks precede paint. In the disposable run the status was
still visible at 6.87 s and absent by 9.16 s. Its fallback depends on busy
state and the availability of a durable activity turn. The context event
only marks transport timing. The Plan read took 390 ms versus 528 reported.
A 1835 ms active-message read followed the terminal event versus 248 reported.
The earlier refresh overlaps generation. Do not add overlapping intervals.

## Delivery order

1. Keep timings accessible if the deferred viewer fails. The reported message
   identifies the viewer boundary after a successful read. Import failure and
   render failure are both possible. Verify saved inspection after reload.
   Two older fixtures returned empty captures. Investigate retention separately.
2. Align visible status, stream events and server spans. The disposable trace
   records controller authorization at 0.3 s, response at 0.8 s, writer
   authorization at 2.3 s and validated reply at 4.5 s relative to capture.
   Correlate admission, persistence, retrieval, model calls and delivery before
   attributing the original gap. Check buffering and work outside capture.
3. Remove measured blocking work. Check committed revision reuse against
   changed and unsaved scenes. Check whether a terminal reply can render
   before the transcript refresh while retaining exact receipt verification.
4. Repeat matched signed-in desktop sends on fresh and warm conversations.
   Record sample counts, median, p95, visible transitions, answer checks,
   failures and release revisions. Verify shared changes in Build. Continue
   until remaining costs have measured explanations.

## Terminal reply delivery

The Plan writer emits context readiness immediately before generation.
That signal cannot establish when the busy indicator disappeared. In the
disposable run, a usable answer waited behind the 1835 ms transcript read.
For fresh, validated Plan replies without streamed prose, use the existing
preview while waiting for history. Require the original active conversation,
scope and presentation fence. Replays and mismatches stay on the saved path.
Only the correlated history row supplies citations and the saved-render mark.
This changes delivery after preparation. Measure it separately from readiness.

## Follow-up replay and preparation accounting

On the trace recovery release, one signed-in Adventure follow-up reached
dispatch at 223 ms, context at 2708 ms, usable prose at 4238 ms, terminal
at 5059 ms and saved DOM at 5302 ms. The committed revision GET spent
167 ms on the host including 28 ms principal, 67 ms access, 31 ms revision
read and 35 ms binding. No original receipt matched the current container.

For this repeat only, 2485 ms separated dispatch and context. HTTP ingress
to trace start took 150 ms. On the trace clock, opening history ran from
302–346 ms, acceptance from 353–594 and claim from 596–854. Controller
authorization and capture ran from 994–1100, the provider response arrived
around 1646 and observation work continued through 1762. Writer packet
composition ran from 1818–1920, client setup from 1920–2269 and SDK
preparation from 2269–2309. The readiness signal precedes SDK authorization.
Do not interpret the later writer-ready log mark as this browser event.
The 26 ms residual includes transport and scheduling. Investigate work before
history, durable transaction cost and client setup across warm and cold turns.

The follow-up combined a verified authored excerpt with discussion. Both
receipt and provenance hashes matched. The client rejected the combination,
so terminal validation went unobserved and saved details showed a Graph error.
Replay both turns through the live and saved validators. Keep the nonempty
dialogue requirement for mixed Plan discussion and verify the exact source
revision, excerpt shape, status and citation checks independently.

## First writer setup

A fresh process on the serving image took 41 ms to construct the transport,
1 ms for the provider and 364 ms on first Responses resource access. The
second access rounded to zero. The earlier 349 ms setup span is consistent
with that cold cost. These are component observations, not a browser delta.

After returning an authorized newest-message page, import the SDK resource
once per process using Python's module cache. No application startup wait,
client creation, credentials, network call or shared user state. Page reads
without a conversation also cover the first Send. A direct Send that races
this import can still wait for it. Verify writer setup in the first live
turn after deployment and compare warm turns separately.

## Production comparison and committed Plan access

Signed-in desktop, same disposable question and scene in successive turns.
One observation per release. History accumulated and server load varied.

| Release | Dispatch | Context | Visible status gone¹ | Usable DOM | Saved DOM | Writer client setup |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| #7633 | 1448 | 6006 | 11692 | 11587 | 11887 | 415 |
| #7634 | 224 | 2487 | 5551 | 5508 | 5804 | 20 |

¹ Browser automation click through observed disappearance in milliseconds.
DOM marks use the Send handler clock. Both answers had the correct scene facts
and citation. Both rendered before saved history. The formerly rejected
follow-up reopened with quoted material and its 3.3 second trace. These are
not median or p95 results. The setup difference alone cannot explain the
end-to-end change. Browser-only marks were absent after reload.

The slower committed revision GET took 1390 ms on the host. The instrumented
World access, revision read and binding stages used seven connections and
17 SELECTs, including 476 ms connecting. The faster GET took 169 ms on the
host. Reuse the established owner check at both Plan authorization boundaries.
Dynamic admission verifies the current owner in its grant query. Static grants
still require the separate current owner lookup. Do not cache admission between
checks or skip the post-read ownership check. Measure the connection counts
again on the same World.

## Opening history

Three warm Adventure sends on #7634 reached context at 2773, 2413 and
6001 ms. The visible preparation status disappeared at 5572, 4766 and
8315 ms. Usable replies appeared at 5518, 4652 and 8288 ms. Saved DOM
followed at 5851, 5026 and 8807 ms. All cited the correct scene.

For the slowest repeat, dispatch to context took 5218 ms. Host ingress to
trace start took 1091 ms, including 354 ms principal and 594 ms World access.
On the trace clock, opening history ran from 950–1299, receipt preparation
1300–1470, accept and claim 1471–2735, controller authorization through
dispatch 2934–3309, response recording 3572–3649 and final writer SDK
preparation ended at 4048 ms. This leaves about 79 ms outside the two clocks.
The first 950 ms of the trace and time between measured operations still
need attribution. Provider latency alone does not explain this repeat.

Opening history used two connections, with 147 ms connecting on that turn.
Check the installed schema on the history transaction as the active-page
reader does. Preserve transaction authorization, exact pagination, opening
offer lineage and failure on a schema mismatch. Verify the connection count
on the live follow-up independently of model latency.

The same extra readiness connection preceded idempotency reconciliation
on every new submission. Check schema before transaction authorization on
both reads. A sampled warm request spent 210 ms in reconciliation and 214 ms
resolving the committed Plan. Those are whole phases, not potential savings.
The #7635 revision read used five connections and 13 SELECTs on all four
observations. Warm median dispatch improved from 507 to 252 ms while median
visible wait increased from 5572 to 6084 ms (three per release).

## Adventure follow-up revision read

After #7636, opening history used one connection in all three correlated
server traces. On the same saved scene, three warm sends had median dispatch
245 ms, context ready 2678 ms, visible wait 5677 ms, first usable reply
5618 ms and saved reply 5912 ms. The revision GET alone took 682, 239 and
227 ms. These samples cannot establish a p95 improvement.

Reuse just the identifiers from the preceding validated non-replay answer
within the same mounted Plan, revision and active conversation pointer.
Consume once and require a new verified reply to renew them. Skip the
redundant markdown download. The server still locks and verifies the
current Plan and reads working-copy divergence. A changed Plan must fail
closed. Keep the same recovery envelope and selected-card checks.
Verify that subsequent sends omit the GET and retain correct scene answers.

## Repeated turn validation

After #7637 the first signed-in Adventure request dispatched in 243 ms.
Three follow-ups dispatched in 13.7, 13.5 and 13.9 ms with no repeat Plan
download. Median context, visible preparation, usable and saved reply were
2290, 4676, 4549 and 4833 ms. All four answers identified both scene facts.
One repeat took 6736 ms visibly. These samples do not establish p95.

Six phases on the last repeat spent 228, 196, 200, 218, 207 and 226 ms
in SQL mutations across acceptance, claim, writer authorization, outcome,
reply capture and completion. Production uses a 1.37 MB turn validation
function with JIT off. In two isolated PostgreSQL 16 sessions a temporary
empty-row probe of the migrated trigger took 53 and 55 ms on first use,
then 6–8 ms across four subsequent transactions. This probes session
startup cost only. Compare the same production phases before attributing
savings to the trigger.

Extend the existing source append connection scope to synchronous writes
during one turn. Keep the connection idle between transactions and close
on exit. Never share across requests or worker threads. Leave reads,
nested transactions and different database targets independent. Recheck
authorization and schema as before. Verify dispatch, context, visible wait,
usable and saved timings alongside access, rollback and lost-response tests.

## Production session reuse and hosted access

After #7639 the first scene send after reload had context at 2650 ms,
visible wait 4261 ms, usable answer at 4165 ms and saved reply at 4489 ms.
All four checks returned the two correct facts and loaded their traces.

| Same saved Adventure, warm medians (3 per release) | Context | Visible wait | Usable | Saved |
| --- | ---: | ---: | ---: | ---: |
| #7637 | 2290 | 4676 | 4549 | 4833 |
| #7639 | 2065 | 3453 | 3333 | 3691 |

Visible waits were 3346, 3453 and 3757 ms. In three correlated warm traces
the four late SQL mutation phases each took 16–24 ms. Acceptance and claim
still cost 214–252 and 176–194 ms respectively. Reuse did not eliminate
the first cost of each operation. No p95 or 50% reduction claim follows
from three repeats. Preserve distinct first and warm samples.

Ingress to trace start still took 188–241 ms. Both hosted conversation
admission routes used a full World record only for identity and ownership.
Use the existing owner-only check at admission and recheck at use. Dynamic
grants already verify current ownership. Static grants still require the
separate owner lookup. Keep guest access, exact World routing and the
authorization failure boundary. Verify reads, sends, trace access and transfers.

## First send after opening Adventure

After #7640 the three warm sends had median dispatch 14 ms, context 1940 ms,
visible wait 3264 ms, usable reply 3216 ms and saved reply 3612 ms. Ingress
to trace start was 162–212 ms. The first request after reload still spent
493 ms before dispatch, reaching context at 2960 ms and ending visible
preparation at 4823 ms. All 27 turns in the retained diagnostic export
had complete trace capture and both expected scene facts.

The editor already reads the committed revision while choosing its body.
Return its identifier and revision number with active committed Plan
snapshots. Use only a clean matching World, document and object revision
for ordinary questions. Leave selection verification, recovery, draft
capture and server-side ownership and current-revision checks in place.
Keep fresh reads for missing or malformed pins, references, continuations,
explicit operations, retries and guest discussion. Compare the first send
after reload separately from warm follow-ups.

Production after #7641 dispatched four first questions in 13–15 ms
without a second revision download. One new chat reached context in
2.17 s. Three first sends after reload had medians of 1.62 s to context,
4.24 s to visible preparation ending (browser automation estimate),
4.17 s to usable answer and 4.37 s to saved answer. All four answers
retained both scene facts. This small sample cannot establish p95.

## Trace writes during reply delivery

The slowest reload reached context in 1.62 s but displayed its answer
at 5.53 s. Trace appends took 771 ms across that turn. Writer reply,
draft, usage and completion phases recorded 171, 69, 74 and 158 ms
of connection time respectively. These clocks can overlap. Ordinary
trace appends bypassed the turn connection. Route them through the
service transaction and keep independent commits, live schema and
claim checks. Compare writer connection counts and visible timing
after deployment before attributing any end-to-end gain.

After #7643 the same four writer phases opened 1, 0, 0 and 1 connections
on each of four turns, down from 2, 1, 1 and 2. All answers and traces
were correct. Three reloads had median context 1618 ms, estimated visible
wait 3128 ms, usable answer 3059 ms and saved answer 3259 ms. One warm
follow-up measured 1690, 2917, 2866 and 3155 ms respectively. Provider
variation prevents attributing all elapsed differences to connection reuse.

## Writer schema checks

On that follow-up, reply capture and completion still opened connections
for 13 and 10 ms. Check schema readiness in the transaction that opens
the Rules ledger, records each provider event or completes the base turn.
Check before authorization even on reused sessions. Verify separate commits
and rejection after a schema change. Expect fewer connections, with limited
impact on median latency. The same follow-up spent 241 and 232 ms in
acceptance and claim SQL mutations, the larger remaining storage costs.

After #7644 none of four live sends opened additional writer connections.
Three first sends had median context 1486 ms, visible wait estimate 2719 ms,
usable reply 2580 ms and saved reply 2772 ms. One warm send measured
1736/3142/3033/3932 ms, including an 899 ms active messages refresh.
All traces loaded and both facts were retained. Investigate refresh outliers
separately from preparation.

## Share turn validation across acceptance and claim

Production SQL mutations took 206–249 ms on acceptance and 174–200 ms
on claim (four sends). Different triggers call the same large function.
On temporary empty-row PostgreSQL 16 probes in four fresh sessions,
alternating the original and shared implementations in ABBA order,
the first update after insert took 46.2/46.5 ms before and 4.5/4.5 ms
with the shared typed row function. This isolates plan reuse and does
not predict production latency. Preserve both ALWAYS triggers, the
conditional update predicate and the exact installed validation body.
Check a populated upgrade, SQL rejection, replay and claim fencing.
Release 0257 through the App reader fence with candidate forward recovery.
Compare live claim and acceptance separately on the same Adventure.

After 0257 (#7645, #7646) the four live claim mutations took 41/34/58/34 ms.
Median acceptance plus claim fell from 431 to 322 ms. Acceptance alone
still took 228–306 ms. All four answers retained both scene facts and
loaded traces. Three subsequent sends had median context 1546 ms,
estimated visible wait 2931 ms, usable answer 2824 ms and saved 3104 ms.

## First hosted Pi exchange

The first observed send after cutover took 4073 ms to context, 7926 ms
visible wait, 7821 ms to usable answer and 8322 ms to saved answer.
The Pi exchange took 722 ms, controller round 1315 ms and writer call
about 2.8 seconds. These timings do not establish a sum or p95.
Bring up one idle Node process on successful hosted startup, overlapping
bundle loading with the existing garbage collection and readiness work.
Send no dialogue or warmup request. Keep the normal lease, liveness
check, turn validation and shutdown path. Compare first exchange and
overall delivery separately, including any cost to deployment readiness.

After #7650 Node was present before any logged Pi turn. The first
exchange took 20.8 ms (previously 722 ms). Staged to live was 34.5 s
versus 29.5 s on a different release. The first send still took 3264 ms
to context, 8041 ms visible wait, 7973 ms usable and 8206 ms saved.
Reload and warm sends took 1823/3137/3067/3368 and 1412/2523/2431/2672 ms
respectively. All three retained both scene facts and loaded traces.

## Warm shared dependencies on editor entry

First vs warm Jev client setup took 202 vs 1 ms. The provider module
was still unloaded after the existing Responses resource warmup in a
fresh local process. Schedule both after an authorized Build or Adventure
editor snapshot. Retain the newest message page as a fallback for a
conversation without a document. Coalesce concurrent work, retry failed
imports, and never create a provider client or pass document or user
state to the task. Measure actual imports before Send and compare
first setup timing. Keep investigating packet composition (860 vs 79 ms)
and writer dispatch to SDK result (2889 vs 544 ms) separately.

### Editor warmup results and repeated history validation

On #7652, before chat opened, Jev decision, dispatch and Responses imports
ran once (241, <1 and 948 ms). First Jev setup fell from 202 to 20 ms.
First packet composition also fell from 860 to 92 ms and writer time
from 2.7 to 0.9 s. These single samples cannot isolate causality.

| Adventure, ms | Context ready | Visible wait (approx.) | Usable | Saved DOM | Opening history |
| --- | ---: | ---: | ---: | ---: | ---: |
| First after release | 1596 | 3550 | 3458 | 3638 | 144 |
| Reload | 1585 | 3140 | 3048 | 3238 | 143 |
| Same tab | 1986 | 3134 | 3100 | 3367 | 211 |

The 19–21 prior turns were all native completions. Preserve fresh reads
and access checks for every Send. Reuse only successful validation of
identical native opening inputs up to 32 KiB, bounded to 64 process-local
entries. Return independent copies and continue checking current summaries
and proposals. On a disposable fixture a copy cost 0.19 ms versus 0.89–0.93
ms for validation (best of three batches of 20). Compare first and repeated
history reads live, including the extra copy on misses. Visible wait and
tail latency still need separate measurement.

### Prepare Adventure history after the newest message page

On #7655 the first, reload and repeat sends took 2412/1795/1402 ms to
context, approximately 4984/3062/2417 ms visible, 4915/2931/2398 ms to
usable and 5260/3107/2723 ms to saved. All answers retained both facts
but used two sentences when asked for one. Validation took 220/39/57 ms
with 22–24 prior turns. The first miss still paid for validation and a copy.

When the latest completed message is from Adventure, prime that exact
decoder after returning the active page. Share Build's nonblocking lock,
bounded selection tracking and pointer check. Skip older pages and pending
turns. Avoid repeating this read on every new reply. Selection tracking
is best effort, since validated rows can be evicted independently.
Send still reloads current history and verifies every changed input.
Check production for one completed warmup before Send and compare cold
validation, visible wait and delivery. No inference is requested by warmup.

### Bind activity to the admitted Adventure turn

A dock test reproduced a history read at dispatch before a durable turn
existed. Even a manual refresh with a matching accepted or running row
failed to start inspection. The submitted message lacked its correlation
key while Send had already computed it. Bind that result to the same
request and retire the separate lookup through the recovery list.

For a streamed Adventure Ask, move the pending read to the context-ready
event. Preserve terminal reconciliation and refresh on uncertain failure.
Require matching scope, work, message and request identity before starting
live inspection. Test a foreign message with the right key and disconnect
before readiness. Record both time to genuine live activity and actual
usable and saved answer times. Earlier activity alone is not faster delivery.

### Production activity and cross-turn database startup

Release 3146390 (#7658 and #7659) ran the Adventure warmup once (417 ms).
First/reload/repeat opening validation took 31/56/108 ms. The first
activity read began within 2 ms of context readiness. Live activity
preceded each answer. Browser automation observed the preparation fallback
gone by 3335/2347/3157 ms. Context arrived at 1846/1867/2754 ms, usable
answers at 4197/3399/4433 and saved answers at 4383/3775/4797 ms.
All three traces loaded and answers retained both facts in two sentences
despite the request for one. These samples do not establish a p95 change.

Acceptance mutations still took 268/539/308 ms. The third turn also spent
129 and 125 ms in acceptance and claim SELECTs. On disposable PostgreSQL,
alternating separate Worlds with fresh sessions versus one fully reset
session gave 55/51/52/51 ms fresh acceptance versus 63 ms initial and
28/28/30 ms reused. Including setup, claim, trace start and cleanup, fresh
took 81/78/76/76 ms versus 92 ms initial and 46/67/48 ms reused.

Revise the earlier one-request connection lifetime only for hosted turn
writes. Retain at most one idle connection per app. Use DISCARD ALL
between requests and disable automatic statement preparation because the
server forgets statement names on reset. A narrower reset measured 6–8 ms
but leaves additional session state. Keep independent transactions,
authorization and schema checks. Close failed or excess leases and
discard stale or mismatched connections before use. Never replay turn
work. Compare acceptance, claim and reply delivery live before attributing
any savings to reuse.

### Selected prose before settlement

On #7662 first/reload/repeat acceptance took 272/156/145 ms, claim
89/41/34 ms and controller 838/546/461 ms. Context arrived at
1860/1291/1290 ms, visible preparation ended by approximately
2345/1723/1816 ms, usable answer at 4166/2532/3149 ms and saved answer
at 4439/2813/3554 ms. All three retained the facts but used two sentences.
The first visible wait exceeded two seconds. Three runs cannot establish p95.

Streaming was enabled but none of those three traces recorded first
preview. SDK result to writer completion took 322/215/210 ms. The live
offsets do not identify the provider phase. The SDK can select a single
unphased answer, while the delta observer correctly requires final_answer.
Preserve that rule. For already eligible ordered discussion only, when no
prose has been published, project the normalized answer after reply
capture while settlement continues. Never concatenate raw provider items.
Check first preview timing, pre-terminal rendering, saved convergence and
disconnected observers. This targets delivery after preparation.

The saved scene fixture's writer schema offered factual prose as an
authored excerpt selection without a text field. The source block has
two sentences. The model received the one-sentence instruction, but
selecting this exact block reproduces both. Keep the source wording
and attribution intact. Use the normalizer's resolved text for the
preview. Skip mixed Rules, pending source authorization, revision and
authoring paths. The preview has no authority to settle a turn.

### Overlap Adventure activity with controller work

On #7664 the signed-in first/reload/repeat sends reached context in
1546/1222/1243 ms. Visible preparation ended by approximately
2025/1620/1607 ms. Usable excerpts appeared at 3502/2717/2290 ms,
before terminal delivery at 3936/2894/2419 ms and saved rendering at
4366/3161/2831 ms. All three traces loaded. Both facts survived in
two sentences despite the one-sentence request.

The 303 ms first-to-repeat context difference included 202 ms more
Jev transport (463/332/261 ms) and 95 ms more acceptance mutation
(224/121/129 ms). These measurements do not establish a warmable 303 ms.
Never submit a speculative question or persist an unrequested turn.

For Adventure discussion, opt into a request-correlated activity signal
after the claim and trace exist. Overlap the existing message page read
with Jev. Retain the same message, work, World and request checks before
inspection. Context-ready remains independently measured and starts the
read if no earlier signal arrived. Verify one pending read, real activity,
context, usable prose and saved rendering separately. Watch for added
contention or premature history changes on first use.

An unreserved first send keeps its original observer until terminal
reconciliation. Discovering the pointer earlier would retire its preview.

### Build activity and first-send evidence

On #7666 Adventure first/reload/repeat pending reads began at 1170/485/587 ms.
Visible fallback ended by about 1943/799/898 ms. Context was ready at
2917/1174/1280 ms, usable at 4956/2221/2631 ms and saved at 5666/2780/3140 ms.
All three traces loaded and both facts survived. SDK imports finished before
the first send. Its Jev transport took 836 ms versus 339/326 ms. Earlier
inspection does not imply a faster controller.

Build answered the distinct saved-page question correctly twice. First/repeat
context took 5185/2687 ms, usable prose 7744/4556 ms and saved 9268/6001 ms.
The fallback persisted to about 9033/5616 ms. The second pending read began
19 ms after Send, before admission. Use the same claim signal for Build.
Keep retry and recovery demand-driven. Compare live history reads with
context and reply times. Four versus one Jev calls and 2118/1167 ms of
execution append work warrant separate investigation. Do not sum nested spans.

### Opening mixed Build and Adventure conversations

On #7667 the Build activity read started at 1205/883/863 ms. Context
arrived at 3200/1950/1884 ms and usable prose at 6622/4694/4317 ms.
The two sends started from an idle composer showed activity by about
1724/1319 ms. The middle click waited for the previous Send to settle.
All three correctly distinguished the Build schedule from the Adventure
scene. Saved rendering was observed at 6405/5959 ms on the last two.

Switching to Adventure with 42 prior turns cost 737 ms in opening validation
and 2535 ms to context. After the first Adventure answer, a 43-turn reload
took 104 ms in validation and 1256 ms to context. The process had only
warmed Build before the switch. These samples do not isolate causality.

On the newest authorized message page, inspect the returned World window
for prior Adventure use even when Build is newest. Reuse the existing
once-per-pointer warmup and exact bounded decoder for Build projection
misses. Keep current database reads, verification and independent mutable
copies. Skip speculative inference and extra reads for Build-only chats.
Check first switch after release, repeated sends and stale data rejection.

### Hosted worker catalog connection

On #7668 Adventure warmup finished before the first Send even though
Build was last. Opening validation took 154/225/168 ms for 45/46/47 turns.
Visible fallback ended by about 1629/2234/1726 ms, context arrived at
2098/2525/2024 ms, usable prose at 3967/3601/3000 ms and saved prose at
4651/4234/3582 ms. Three correct scene answers and loaded traces. This
sample cannot establish p95. Worker route authorization and World
resolution cost 120/152 ms and 115/162 ms in the last two samples.

The middleware, streaming preflight and delayed worker each independently
check access. Preserve those checks. Within a hosted worker only, reuse
the existing reset turn connection for current owner, dynamic grant and
World metadata reads. Every operation opens a separate transaction with
its existing schema check. Leave the native source lease untouched.
On disposable PostgreSQL the grant, owner, World and write transactions
committed independently on one connection. Test transfer inside an older
snapshot, revocation and schema drift. Compare live worker auth and owner
phases separately from preflight and delivery.

### Production distribution after #7669

Release d67bb34d0d3, deployment 50424573789. Twenty signed-in desktop
sends of the same saved-scene question in one mixed conversation starting
with 48 turns, first after cutover and 19 repeats. Loaded earlier messages
as needed to verify the test label. All 20 traces loaded and both facts
matched the cited source. The exact excerpt still spans two sentences
despite a one-sentence request. No independent first-chat distribution.

| From Send, ms | Median | Nearest-rank p95 | Maximum |
| --- | ---: | ---: | ---: |
| Dispatch | 14.9 | 16.1 | 16.2 |
| Visible fallback gone, approximate | 1157 | 1466 | 2604 |
| Context ready | 1393 | 1845 | 4171 |
| First usable DOM | 2399 | 3659 | 6018 |
| Terminal | 2603 | 4233 | 6160 |
| Saved DOM | 2991 | 5385 | 6519 |

The browser measured the first transition from the fallback to activity
using the automation click clock. On the first sample opening live Trace
briefly showed the fallback again. Subsequent checks opened Trace after
settlement. Context was later than the first transition on all samples.
19/20 reached context under two seconds. The earlier single observations
cannot establish a matched median or p95 reduction. At n=20 the p95 is
the second slowest observation, so retain the maximum.

The 20 correlated traces showed median worker authorization 3 ms and
World resolution 2 ms, maxima 17 and 5 ms. Acceptance and claim medians
were 162 and 38 ms. The 4171 ms outlier included opening decode 814 ms
and 612 ms of SELECT work in one pre-dispatch storage phase. Across turns
the medians of those per-turn pre-dispatch maxima were 156 and 16 ms.
Several unrelated operations slowed together. Investigate shared load and
repeated decoding before attributing the outlier to any single query.
The 40 reported model calls used 160861 input and 3820 output tokens.
Pricing and cache breakdown were unavailable.

### Avoid copying execution records to read dialogue

The same 50-turn opening can reconstruct an entire mutable execution
tree per cached turn to produce role/content strings. Keep all admitted
history and supplemental offer evidence. For a standard service opening
without graph bootstrap, project inside the repository after the same
fresh reads and checks. Only the detached revision objective, new
message dictionaries and prior graph-save digest leave that boundary.
Full history callers and retained graph navigation still get independent
turn copies. Preserve before-sequence recovery. Compare validation and
total Send times against the 20-send sample, including slow runs.

### Cover larger native turns in the existing opening cache

On e988d22, seven signed-in Adventure sends in the same growing chat
returned both correct facts as two sentences and loaded all traces.
Median visible wait / context / usable / saved was approximately
1125 / 1459 / 2549 / 3083 ms. First context after reopening was 1969 ms.
This small sample does not establish a tail improvement.

Of 50 fresh native inputs, 44 fit 32 KiB, 49 fit 64 KiB and all fit
80 KiB (14,313–75,912 bytes, 914,639 combined). In an isolated process
replaying the same read-only rows, 32 KiB took 441.5 ms cold and 93 ms
on repeat. Raising the limit to 80 KiB took 87.2 ms filling six misses,
then 7.7 ms with all 50 hits. This measures decode and row checks only.
Keep 64 entries, at most 5 MiB of wire keys plus decoded models per
process. Retain fresh provenance, summary checks and uncached validation
above the bound. Compare live opening validation and full reply times.

### Production after larger history entries (#7672)

On bcaed96, repeat the same scene question in the growing chat for
20 signed-in desktop sends (seven after release, 13 after reopening).
All browser diagnostics loaded. Nearest-rank p95 is the second slowest.
These successive samples differ in history and server load.

| From Send, ms | Median | p95 | Maximum |
| --- | ---: | ---: | ---: |
| Dispatch | 14.75 | 15.9 | 16 |
| Context ready | 1174 | 2439 | 3792 |
| First usable DOM | 2216 | 4699 | 4734 |
| Terminal | 2481 | 4869 | 5867 |
| Saved DOM | 2874 | 5185 | 6791 |

Against the previous 20, median readiness improved by 219 ms but p95
worsened by 594 ms. First usable p95 also worsened. 18/20 reached
context within two seconds. Visible fallback disappeared by about
1025 ms median in the first seven. Exclude the second batch's visual
stopwatch because the helper reused a stale reading. Browser Send
marks were independent. One slow send opened Trace before settlement,
so its later delivery may include diagnostic work.

All 20 displayed both facts. Nineteen displayed a citation with an
exact two-sentence excerpt despite the one-sentence instruction. The
remaining answer was one sentence stored as discussion without an
excerpt. The screen reader label grouped discussion with limitations.
Do not attach a citation without an evidence binding. The 40 model
calls used 165280 input and 3828 output tokens. Price unavailable.

Median pre-dispatch maximum turn decode was 15 ms, maximum 53 ms,
down from 156 and 814 ms. The slowest preparation included 164 ms
before trace start, 2180 ms from trace start to Jev dispatch and
642 ms to SDK result after dispatch. History SELECT took 212 ms.
Admission took 435 ms including 293 ms mutation and 125 ms SELECT.
Claim took 156 ms and trace start 254 ms. These nested timings must
not be added twice. The slowest saved answer was another turn with
892 ms writer packet composition and 320 ms trace append. Investigate
shared database and worker contention before increasing cache size
again. Measure fresh-chat sends separately from long-history repeats.

### Trace startup on the worker session

The 20 bcaed96 traces show first Jev trace startup at 41.5 ms median,
68 ms p95 and 254 ms maximum. Ten-minute host averages cannot identify
contention on individual requests. Remove the separate schema connection
and run the same revision check inside the independent trace transaction,
before authorization. Use the worker session when available and preserve
the locked claim, attempt identity and validation before commit.
Compare trace startup and end-to-end delivery separately.

### Production trace startup and remaining session overhead

On 3dc12d6, 20 signed-in desktop sends in the same growing Adventure
conversation (five after deployment and 15 after reopening) returned
both facts as a two-sentence excerpt with citations. Reload reopened
the same provider attempt. Trace start median/p95/max fell from
41.5/68/254 to 5/23/24 ms. Forty calls reported 166780 input and
3800 output tokens. Cost unavailable.

| From Send, ms | Median | p95 | Maximum |
| --- | ---: | ---: | ---: |
| Visible fallback gone, approximate | 919 | 2074 | 2074 |
| Dispatch | 14.65 | 15.3 | 15.6 |
| Context ready | 1110 | 2550 | 3014 |
| First usable DOM | 2182 | 5151 | 5185 |
| Saved DOM | 2675 | 5635 | 5967 |

Median delivery improved over bcaed96 but tail delivery worsened.
The two slowest sends preceded host sampling. During later sends,
one-second CPU steal reached 35.71% during a cluster of slower replies.
Other delays occurred without that spike. No single cause established.

A disposable native anchored Plan discussion profile attributed 19 of
27 ms of writer composition to the Rules frame. Both checkpoint guards
opened separate schema connections. Route all native session guards
through the existing worker transaction owner, checking schema on the
same connection before authorization and committing independently on
each side of Rules work. A repeat profile measured 4 of 11 ms. These
single local observations guide the change. Compare production packet
composition and end-to-end reply latency separately.

### Warm the remaining runtime imports on editor entry

On 64cb832 the same five signed-in Adventure questions produced cited
two-sentence excerpts. Writer packet composition median was 29.7 ms.
Context ready / usable / saved medians were 1180 / 2234 / 2701 ms.
Visible fallback disappeared by approximately 2627/1036/922/931 ms
on four sends. The fifth visual transition was missed, with complete
browser marks recovered from Diagnostics. Ten calls used 41565 input
and 940 output tokens, price unavailable.

The first send reached context at 3220 ms. HTTP start to trace was
451 ms, trace to Jev dispatch 1692 ms and Jev dispatch to SDK result
774 ms. Runtime creation within that path took 190 ms then rounded to
zero on four repeats. A local probe including the hosted startup import
of build_jev_runtime and the existing SDK warmup found Build loaded,
while Plan and Play harness imports still cost 3.9 and 0.11 ms locally.
Include those two in the authorized background task without constructing
a runtime, opening a connection or requesting inference. Check actual
production order and timing. The 190 ms phase also includes runtime
construction and descriptor selection.

### Preserve internal trigger plans across hosted turns

On 20c3a49, Plan and Play imported in 26.7 and 1.1 ms before the
first signed-in Adventure send. Runtime creation rounded to zero on all
five sends. The first reached context at 1496 ms. Median visible wait,
context, usable and saved were 1032/1147/2234/2883 ms. All five traces
loaded with both facts cited in two sentences. Ten calls reported
41331 input and 980 output tokens. The first-send difference spans
several phases and cannot be attributed solely to imports.

Admission mutations took 234/128/136/147/127 ms versus 3–5 ms of reads.
On disposable PostgreSQL, repeat the same native Plan admission with
rollback before commit, changing only the reset between attempts.
Full reset A vs retaining internal plans B in order AAABBBABAB took
60.26/29.31/27.25/7.91/8.75/27.80/31.20/7.46/29.35/7.91 ms, excluding
reset itself. This is a small local diagnostic, with a cold first A.

Use the [PostgreSQL reset sequence](https://www.postgresql.org/docs/current/sql-discard.html)
except DISCARD PLANS. Keep the single idle slot, clear role and other
session state including named prepared statements, and close on failure.
Recheck this list when upgrading PostgreSQL. Each transaction retains
fresh authorization and schema checks. Compare production admission
writes separately from first-send and total latency.

### Measure the preparation indicator at DOM commit

On 924ca43, 20 signed-in Adventure repeats retained both cited facts
as two sentences. Median/p95/max from Send in ms were 1118/3131/3355
to context, 2175/4568/5035 to usable and 2708/5435/5469 to saved.
Admission writes took 227 ms first and 20 ms median on 19 repeats.
Forty calls reported 164379 input and 3780 output tokens. Only four
visual transitions were observed (1145/817/820/1988 ms). Missing
observations cannot establish that the indicator was absent.

Two claims took 586 and 617 ms. The first included a 550 ms locked
load. The second spent 303 ms mutating and 296 ms selecting. Locked
load includes the whole SELECT and decoding, so it does not identify
a lock wait. Across a separate 12 successful server turns the claim
took 29–119 ms. No active lock waits appeared in 2600 aggregate samples
roughly 77 ms apart. The earlier spikes did not recur during sampling.
Browser automation timed out on the latter six. Count only server
evidence for those. The extra 24 calls used 98438 input and 2256 output
tokens. No price available.

Measure the first mounted preparation status and its first removal on
the current open surface alongside context-ready and saved-reply marks.
Do not infer clearance from a closed pane, recovered send or a server
event. These are DOM commits before paint, not cumulative time across
later appearances. Keep the indicator and activity transition unchanged.

### Stream authorization connection reuse

On #7679, desktop Adventure measured these milliseconds from Send to
DOM changes before paint and arrival of the context event.

| History | Sends | Preparation cleared | Context ready | Usable | Saved |
|---|---:|---|---|---|---|
| Fresh | 4 | 640/766/685/1350 | 993/1184/1096/1635 | 2265/2415/2032/2633 | 2699/2966/3850/3083 |
| Long | 3 | 1025/661/675 | 1599/968/831 | 3282/2533/1747 | 3882/3033/2213 |

All seven traces loaded and replies cited both facts in two sentences
despite the one-sentence request. Four fresh traces survived export.
Fourteen calls used 33131 input and 1316 output tokens. Price unavailable.

HTTP entry to trace took 127 ms on the fresh opener and 424 ms on the
slowest follow-up. Stream authorization alone took 26 and 106 ms.
Borrow the worker's idle slot independently for preflight. Release it
before starting the worker and repeat authorization there. Compare
preflight timings and total delivery after release. This leaves middleware
World access (54 and 239 ms) for separate investigation.

### One grant check per chat authorization boundary

On #7681 the long conversation cleared preparation at 1013/630/968 ms,
reached context at 1651/864/1347 ms, usable text at 3767/1981/2483 ms
and saved text at 4352/2684/2983 ms. Three traces loaded with both
facts cited in two sentences. Six calls used 24486 input and 564 output
tokens. Price unavailable. Preflight took 18/4/12 ms. Middleware World
access took 40/36/65 ms. These small samples cannot establish a p95 change.

The built-in chat resolver performs the full grant and current owner
check. Avoid repeating the grant within middleware after selector matching.
Keep independent stream and worker checks, and retain the generic check for
any other resolver. Compare live World access and delivery after deployment.

### Fresh turn claim reads

On #7682, 20 signed-in sends on the same long Adventure conversation
(first after deployment and 19 repeats) had median/p95/max in ms from
Send of 732/2295/2828 to preparation cleared, 1003/3012/3217 to context,
2059/4101/4252 to usable and 2641/4817/4919 to saved. DOM before paint,
nearest-rank p95. All 20 traces loaded with both facts and citations.
Forty calls used 162668 input and 3760 output tokens, price unavailable.
World access median/max was 21.5/91 ms and stream preflight 4/16 ms.
The slowest context sample spent 37 ms in World access, 463 ms in
acceptance and 435 ms claiming, versus 36 ms each for acceptance and
claim on a fast repeat. The spread spans multiple storage operations.

Keep the acceptance commit and claim fence independent for recovery.
Only running turns need a database clock read to check expiry. A shared
opening without events creates its marker directly after claim settled
any old checkpoint under the same root lock. Draft capture can already
have a marker and retains the existing lookup. Verify insert readback,
locked image capture, lease fencing and interrupted opening recovery.
Compare claim and end-to-end timings separately. Two fewer queries
do not explain all of the observed variation.

### Bound event timestamps in the write acknowledgement

On #7683, 20 signed-in Adventure sends in the same long conversation
had median/p95/max in ms from Send of 731/1685/2207 to preparation
cleared, 966/2505/3289 to context, 2059/4468/5435 to usable and
2625/5885/5986 to saved. All traces loaded and replies cited both facts.
Forty calls reported 161862 input and 3760 output tokens, price unavailable.
Claim median/p95/max was 37.5/57/83 versus 40.5/275/435 previously.
Saved p95 worsened. These samples do not isolate the effect of the change.

The slowest context sample spent 33 ms claiming but 637 ms authorizing
the provider, including 594 ms in write readback. The next slowest spent
606 ms starting the trace. On the slowest saved reply, prompt and reply
capture took 677 and 498 ms. Large stalls move across operations.

Replace two database clock queries per event append and writer settlement
with the UPDATE statement start and RETURNING evaluation bounds. Preserve
the independent locked image check, lease predicate and execution proof.
Test rollback on backdated and future timestamps. Compare provider SQL
SELECT counts, preparation, first answer and saved delivery separately.

### Active message refresh after the terminal response

On #7685, 20 signed-in sends in the same long Adventure conversation
had median/p95/max ms from Send of 704/2469/2685 to preparation cleared,
944/2959/3370 to context, 1967/4668/5150 to usable and 2458/5736/6720
to saved. All 20 traces loaded and both scene facts appeared with citations.
Forty calls used 161680 input and 3760 output tokens, price unavailable.
Tracked SELECT counts fell from 160 to 150 per send. Tail latency varied.
The first send in an existing tab after deployment spent 840 ms validating
history. Opening the transcript normally schedules this work. Investigate
warming after worker replacement separately.

Terminal response to saved DOM was 345/1404/1443 ms. Forty active message
requests had median HTTP response start of 219 ms including World access
52 ms, route scope 48 ms and snapshot 73 ms. All 40 opened two connections
in route scope. Use the existing idle session for independent catalog checks
and release it before the repeatable-read snapshot. As on Send, avoid
repeating the built-in resolver's grant inside middleware. Preserve route
reauthorization, alternate resolver checks and all snapshot validation.
Compare connection counts, scope timing, saved DOM and Send latency.

### Isolate refreshes from warmed turn sessions

On #7686, 40 active message requests opened 20 route-scope connections
instead of 80. Median World access / scope / snapshot / HTTP start in ms
was 22/21/78/160. Terminal to saved DOM improved to 265/431/967 ms
(median/p95/max). But median acceptance rose from 38 to 254 ms and
writer completion from 112 to 230 ms. Twenty signed-in sends in the
same Adventure gave 968/1689/2832 ms to preparation cleared,
1243/2682/3316 to context, 2234/4968/5185 to usable and 2774/5450/5785
to saved. All traces loaded and both facts were cited. Forty calls used
161680 input and 3760 output tokens. Price unavailable.

A refresh overlaps the worker. The first connection returned fills
the idle slot, so a short catalog read can displace the worker session
and its compiled trigger plans. Use one separate lazy idle slot per
hosted process for refresh scope only. Same reset and shutdown rules.
Check for fewer refresh connections and recovery of warm acceptance
and completion costs without attributing all host variance to this race.

### Warm process imports when a server replaces an open tab's worker

On #7688 only one of 40 message refreshes opened a scope connection.
Median scope fell to 7.5 ms and response start to 134 ms. Acceptance
and writer completion recovered to 35 and 96 ms median. Twenty signed-in
Adventure sends had median/p95/max ms of 607/1701/3902 to preparation
cleared, 868/3160/4824 to context, 1835/4634/6035 to usable, 2266/5000/6521
to saved and 251/411/540 from terminal to saved. All 20 traces loaded
with both cited facts. Forty calls used 161680 input and 3760 output
tokens. Price unavailable. The first send missed the four-second target.

First-send history validation took 648 ms. Jev client setup took 908 ms.
The Responses SDK import took 779 ms about 50 seconds after startup,
during the first send. Avoid waiting for another authorized page read
to trigger process-only imports. Launch the existing nonblocking loader
on a thread in hosted lifespan, retain surface entry retry and join on
shutdown. No client construction, model calls or private history reads.
Verify readiness, import order and first client setup independently.

### Idle Adventure composer focus

On #7689 all five process imports finished 1.30 seconds after hosted
startup, before the first Send. Three sends from an open Adventure tab
took 21/0/1 ms for Jev setup versus 908 ms on the previous first send.
History validation took 386/4/17 ms. Preparation cleared 1297/673/653 ms
after Send, context arrived at 1766/955/1456, usable text at 3183/2117/3767
and saved text at 3668/2502/4767. All traces loaded with both facts cited.
Six calls used 24252 input and 564 output tokens. Price unavailable.

When a signed-in Adventure composer regains focus after two minutes
without a successful history refresh or hint, send a low-priority hint
for the displayed conversation and pointer revision. This initial interval
limits background reads during ordinary editing. No polling or prompt text.
Use the existing authorized active-message route with mutually exclusive
warm selectors. Respond with no content and let the existing bounded
warmup verify the selection before decoding. Never publish the result
or wait for it on Send. Verify cold pointer recovery, repeated focus and
the unchanged normal history and Send paths. A tab already focused when
a server is replaced can still encounter cold validation.

### Distinguish per-surface history warmup outcomes

On #7691 opening Adventure primed 50 rows in 510 ms. After 133 seconds,
composer focus returned 204 with zero bytes and already_warm. Immediate
keyboard refocus made no second request and all 50 rendered articles
kept their text. Three sends validated history in 4/14/15 ms, cleared
preparation in 886/546/578 ms, reached context at 1468/806/834 ms, usable
text at 3450/2350/2216 ms and saved text at 3983/2799/2665 ms. All three
traces loaded with both facts cited. Six calls used 24252 input and 564
output tokens, price unavailable. This tested a warm worker only.

The normal read reported not_scheduled despite the completed Adventure
warmup. Use the measured wrapper on both paths and record a map of
outcomes by surface so a later Build task cannot hide the Adventure
result. No scheduled task yields an empty map. Check the retained tab
against a replacement worker before opening history or sending.

### Use the refresh session for an independent transcript snapshot

On #7692 after worker replacement, the existing signed-in tab primed
50 turns in 622 ms before Send with a zero-byte response and no change
to the rendered transcript. History validation then took 5/13/15 ms.
Three sends cleared preparation at 887/548/555 ms, reached context at
1313/801/819 ms, usable text at 2667/1833/2051 ms and saved text at
3166/2166/2432 ms. All traces loaded with both facts cited. Six calls
used 24252 input and 564 output tokens. Price unavailable.

Six 50-message refreshes each opened an additional snapshot connection
(11–18 ms). Median snapshot time was 68 ms and HTTP response start
125 ms. Both pending and terminal reads verify the active pointer,
retry lineage and mutable presentation metadata. Keep those reads.
Use the dedicated refresh session across authorization and the separate
repeatable-read, read-only transaction. Restore the Python row factory
before releasing the session. Verify snapshot consistency, connection
counts and delivery timing. No change to worker or background leases.

### Check deferred publication versions without parsing the graph

On #7694, 20 warm Adventure repeats in one conversation produced median /
p95 / maximum milliseconds from Send of 582/943/1803 to preparation
cleared, 857/1578/3360 to context, 1800/3267/4668 to usable and
2141/4134/5068 to saved. All traces loaded. Both facts were cited in
two sentences despite a one-sentence request. Forty calls used 161680
input and 3760 output tokens. Price unavailable.

The slowest pre-dispatch interval (1127 ms from HTTP start to Jev)
overlapped about 1031 ms of Buddy CPU with 4% host steal. Container
samples include concurrent work and have approximately 200 ms resolution.
Periodic spikes continued without test sends. In a separate 55-second
observation, ingestion run scans overlapped a burst of roughly 5.4 CPU
seconds over ten seconds. Eight pending documents had 43 deferred
candidates, all pinned. This correlation does not isolate reader cost.

Compare current head and native source epoch directly on the existing
journal shortcut. Keep scan cadence, explicit settlement, binding checks
and fresh admission on version changes. Compare CPU during idle scans
and signed-in delivery separately before attributing any tail improvement.

### Reuse live sessions without an explicit probe transaction

On #7695, a complete idle scan coincided with 1.34 Buddy CPU seconds
versus 5.4 previously (one window each). Twenty signed-in Adventure sends
in the same conversation gave median/p95/max milliseconds from Send of
567/993/1020 to preparation cleared, 864/1498/1650 to context,
1791/2950/3166 to usable and 2150/3650/3750 to saved. Both facts were
cited and all traces opened. Worst waits shortened but preparation p95
rose 50 ms. This does not isolate a latency effect. Twenty jev-1.14.0
calls used 88800 input and 2720 output tokens with unknown cache split.
Twenty gpt-6-luna calls used 72820 cached and 60 uncached input tokens
and 1040 output tokens. Price unavailable.

The shared idle slot checks liveness before starting authorized work.
A SELECT 1 inside an explicit transaction requires separate BEGIN and
COMMIT exchanges on each reuse, including the active-message reads.
Run only that probe in autocommit, restore normal transaction mode
before handing out the connection and retain reset and replacement on
failure. Check actual probe mode and transaction state, disconnected
sessions, reset failures and independent history snapshots. Verify live
Send and saved delivery separately. Expect small savings per reuse.

### Read processing intent with the scheduled document

On #7696 the first three Adventure sends reached context in 2229/929/1074
ms and saved DOM in 4385/2084/7455 ms. On the third, reply capture spent
427 ms in commits and 470 ms in SELECTs. Completion included 478 ms in
turn decoding. Host counters were unavailable for that interval.

Twenty subsequent repeats gave median/p95/max milliseconds from Send of
579/612/823 to preparation cleared, 871/995/1198 to context, 1768/2150/2150
to usable and 2102/2533/2533 to saved. All traces loaded and both facts
were cited. Each repeat used the same two models and token counts as the
previous sample. The first three used 24252 input and 564 output tokens
combined. No price available. The earlier stall did not recur.

At 100 ms sampling resolution, the slowest preparation overlapped 559 ms
of Buddy and 396 ms of PostgreSQL CPU before Jev dispatch versus medians
185 and 166 ms. Host steal was 3%. These container totals include other
work. No CPU throttling. Periodic reader work remains one source of load.

The reader already has the allocation-time processing requirement on the
verified saved page. Use it, and read the operation in that repeatable-read
snapshot before dispatch. Keep the advisory lease and fresh publication
fences. Enrolled pages without a receipt must stay pending. Status reads
do not need the operation. Compare database session counts over complete
idle sweeps and check live Adventure delivery independently.

### Verify paired extraction outputs in one snapshot

On #7697, two full idle windows with 78 document work scans and 92 run
scans each coincided with 156 and 161 new PostgreSQL sessions versus
177 and 172 before. Mean reduction 16. CPU remained variable. Three
signed-in Adventure sends cleared preparation at 1223/687/581 ms, reached
context at 1877/1025/831, usable at 3334/2114/1633 and saved at
3901/2448/1950. All traces opened with both facts cited. Three calls
per model used the same per-turn counts as #7695. Price unavailable.

Each review loads the span index and candidate graph separately, opening
a schema connection and a run connection per output. Check the schema
and both bindings in one read-only repeatable-read transaction. Verify
each payload digest against its exact binding. Single-output reads also
check schema on their own transaction. Keep source ownership separate.
Compare full idle scans, retry warnings and signed-in replies after release.

### Separate writer connection setup from waiting for response headers

On #7698 three complete windows each had 78 work scans, 84 run scans
and 124 database sessions. No reader deferral warnings. Three signed-in
Adventure sends cleared preparation at 1167/538/549 ms, reached context
at 1734/824/824, usable at 4385/1917/1667 and saved at 5168/2267/2017.
All traces opened with both facts cited. Three calls per model used
the same per-turn counts as #7695. Price unavailable.

Writer dispatch through response headers took 1069/472/275 ms. Headers
through SDK result took 1157/375/375 ms. Only the first interval includes
connection setup. Measure TCP completion, TLS completion and request
body sent on the existing admitted transport before deciding whether
connection reuse warrants a longer-lived transport. Retain only offsets
on the exact attempt. Preserve existing trace hooks, never record event
details and leave absent marks unknown. No speculative network calls.

### Warm the admission validator on the hosted worker session

On #7699 five signed-in Adventure sends gave 1023/565/557/709/589 ms
to preparation cleared, 1459/876/763/1230/891 to context, 3083/2234/
2000/2151/1802 to usable and 3568/2567/2334/2553/2167 to saved. All
traces opened with both facts cited. Five calls per model used the
same per-turn counts as #7695. Price unavailable. Writer TCP plus TLS
took 22/11/13/14/13 ms, upload 1–2 ms, waiting for headers after upload
711/777/563/247/456 and headers through SDK result 625/354/407/282/194.
Keep the current transport lifetime. Retaining a socket addresses little
of this wait and cannot improve preparation before writer dispatch.

First acceptance spent 207 ms in seven mutations versus 20 on repeat.
On disposable PostgreSQL compare fresh sessions in ABBAABBA order with
identical native Plan admissions rolled back before commit. Apply the
normal session reset in both arms. Cold A took 60.72/52.40/56.82/55.71
ms. B first called the shared validator with typed null rows in a
read-only transaction (47–53 ms), then admission took 12.07/12.30/11.98/
12.26 ms. These are local measurements across four samples per arm.

Run the probe once after hosted imports in the background. Set connect
and statement timeouts, check schema and reuse the normal reset and
single idle slot. No model call, user input, new turn, or readiness wait.
A competing send can proceed cold. Failure must leave normal cold startup
available. Verify production probe timing and the first actual mutation
cost separately from repeated turns and end-to-end delivery.

### Load shared command routing before first Send

On #7700 the read-only probe completed in 311 ms before any admission.
Acceptance mutations took 39/27/18/19/17 ms versus 207 ms on the prior
first turn. Five signed-in Adventure sends cleared preparation at
1057/815/573/518/524 ms, reached context at 1535/1193/808/792/779,
usable at 2898/2367/1600/1784/1500 and saved at 3233/3084/1918/2085/1817.
All traces opened with both facts cited. Five calls per model used the
same per-turn counts as #7695. Price unavailable.

Trace offsets place 360 ms between owner resolution and reconciliation
on first use versus about 1 ms on repeats. This includes lazy conversation
routing imports, command detection and intent construction. A local
process after normal imports measured 5.3 ms to load routing and 0.09 ms
to classify the disposable question. These do not explain the full
production gap. Include the shared routing module in the existing hosted
warmup and skip the Build-only lore import outside governed Build.
Check the production import log and exact phase gap before attribution.

The older test_turn_service_plan_harness_delivers_and_replays_without_another_call
fixture fails before dispatch on unchanged main and this branch because
it submits a retired Plan contract. Use the current shared guidance
admission and replay fixture. Keep the retired contract closed.

### Preserve completed browser timing across reload

On #7701 five signed-in Adventure sends cleared preparation at
992/528/564/529/517 ms, reached context at 1604/970/845/866/811,
usable at 3635/2300/1831/1933/1601 and saved at 3986/2635/2153/2300/1900.
Owner resolution to reconciliation fell below 1 ms on first use. Routing
import measured only 20.8 ms, so the entire prior 360 ms cannot be
attributed to it. First trace start to Jev dispatch fell from 755 to 439 ms.
Both facts were cited in all five answers, split across two sentences
despite the single-sentence request. Five jev-1.14.0 calls used 22200
input (cache unknown) and 680 output tokens. Five gpt-6-luna calls
used 18205 cached and 15 uncached input and 260 output. Price unavailable.

Reload preserved provider details but lost browser phases. At the saved frame
retain only elapsed marks and correlation IDs for the latest completed
timing per surface in tab storage. Require matching conversation and turn.
Check identical marks after reload. For delayed key matching keep the first
frame of the same row and answer while still requiring exact correlation.

Two signed-in current-page Build questions on #7701 cleared preparation
at 903.5/605.4 ms, reached context at 4990.3/3855.2, usable at
6769/5501.3 and saved at 8000.3/7585.5. Both answered correctly but
only the first exposed the document source. Inspect the four and three
Jev calls respectively before choosing which retrieval work to remove.

### Separate Build page attribution from retrieval scope

On #7704 the first signed-in Adventure turn reached dispatch at 18.2 ms,
cleared preparation at 1080.7, reached context at 1536.1, usable at
3336.4 and saved at 3719.2. All ten phase rows and both provider identities
matched after reload. Both facts were cited in two sentences. Jev 1.14.0
used 4382 input and 136 output ($0.000184 list estimate), gpt-6-luna
3600 input and 52 output (price unavailable).

The two #7701 Build openings advertised draft availability without its text.
Both chose lookup (0.82 and 0.52). Both selected the same seven candidates
and then one more. Only the cited turn had another ballot selecting none.
The captured writer inputs showed matching draft and saved page facts in
both turns. The visible difference was dialogue history. This does not prove
history caused the citation difference. Controller jev-1.14.0 used 13864/2056
and 10373/1587 input/output, cache unknown. Writer gpt-6-luna used 2434/176
and 2442/196 with 0 and 1222 cached inputs respectively. Prices unavailable.

Clarify citation priority when an offered saved source supports the same
answer as the draft. Keep draft-only details separate. Repeat the same
question before changing retrieval. Next investigate limiting the opening
to current saved sections while retaining broader lookups for mixed requests.

### Limit factual Build page questions to their saved revision

On #7708 both signed-in repeats cited the saved page and returned the correct
facts. Dispatch took 16.7/16.6 ms, preparation ended at 1891.1/1806.2,
context arrived at 6932/6047.6, usable at 9325.1/7871.7 and saved at
11006/9522.7. Three Jev calls each used 10187/1587 and 10220/1587 input/output
($0.000427/$0.000429 list estimates). Writer used 2439/178 and 2447/175
(price unavailable). Attribution improved in this pair. Speed did not.

Add current_page_only to ordinary discussion with a mounted draft and no
attached references. Preserve the opening decision through recovery. Offer
only the captured revision via the shared saved page reader, with no World
catalog discovery or native settlement. Require the same World, page,
visibility, revision and content digest. Keep broader and draft-only work
separate. Check the actual source, number of ballots and delivery times.

### Bind the read directly to the opening decision

On #7711 both signed-in sends selected current_page_only. A redundant
second controller call then excluded the sole page twice. Both answers
were factually correct but showed Evidence limitation without a citation.
Preparation ended at 2235.8/1924.8 ms, context arrived at 4043.1/3432.3,
usable at 6521/5987 and saved at 7970.9/7851.7. Jev used 3392/352 and
3376/352 input/output ($0.000143/$0.000142 list estimates), writer
1807/138 and 1797/199 (price unavailable).

Use the recorded work resolution to select its only saved page. Keep the
catalog and read checkpoints, access checks, digest and revision checks.
Resume from either checkpoint. An existing retrieval authorization keeps
its own selection semantics. Verify attribution and timing together.

### Pass citation instructions with projected Build pages

On #7713 two signed-in turns used one controller decision apiece. Preparation
ended at 2683.5/1721.7 ms, context arrived at 3748.2/2686.1, usable at
6036.9/4425 and saved at 7786.7/5837.5. First citation reopened correctly.
The repeat answered from the draft despite an exact page read. Jev 1.14.0
used 1909/236 and 1961/236 input/output ($0.000080/$0.000082 list estimates).
Writer gpt-6-luna used 1899/182 and 1950/202, including 0/1215 cached inputs
(price unavailable). Runtime to admission was 899/655 ms. Jev call durations
were 1480/1352 ms including host authorization. Avoid adding nested spans.

The discussion writer looked for related_authored_pages.pages on the model
input. Build projects those reads to build_work.related_pages. Supply the
claim and quote instructions for populated reads and check repeat attribution
through the actual source control. No retrieval or permission change.

### Resolve Build identity once when no head is read

On #7715 all three signed-in repeats opened the exact saved passage.
Preparation ended at 2007/1803/2330 ms, context arrived at 3171/2745/3368,
usable at 5119/4512/4920 and saved at 6787/6223/6419. Jev 1.14.0 used
5861 input and 708 output tokens ($0.000246 estimated). Writer gpt-6-luna
used 5987 input and 621 output (price unavailable).

Source binding took 100/165/367 ms. Deferred and pinned observations
resolved identity twice around local field copies. Keep the second check
around every Core head read, including missing heads. Keep both World
access checks and subsequent source authorization. Compare the binding
span and full delivery separately after deployment.

### Keep the current page checkpoint through Rules and writer authorization

On #7716 three signed-in repeats cited the saved revision. Binding took
76/68/187 ms. Preparation ended at 2560/1864/1884, context arrived at
3622/2795/3006, usable at 6099/4287/4920 and saved at 8007/5805/7138 ms.
Median usable time was flat and saved delivery slower. Jev 1.14.0 used
5836 input and 708 output tokens ($0.000246 estimate), gpt-6-luna
5959 and 662 (price unavailable).

Writer authorization took 354/314/337 ms. Rules opening discarded the
private page checkpoint and the writer reloaded the turn. Reuse the
checkpoint for current_page_only at both boundaries. Lock and verify
storage each time, refresh the image after Rules open, retain access and
claim checks, and reject storage changes before dispatch. Compare live
authorization separately from reply capture (664/479/523 ms).

### Reuse the worker session for the pending Build writer

On #7719 three signed-in Build repeats cited the saved revision.
Preparation cleared at 1995/1749/1365 ms, context at 3043/2551/2271,
usable at 6688/4020/3836 and saved at 6688/5592/5453. The first saved
answer had no terminal or validation mark. Browser timing accepts later
marks even after a saved frame. A saved answer alone cannot prove transport
completion. Jev 1.14.0 used 5850 input and 708 output ($0.000246 estimate),
gpt-6-luna 5978 and 634 (price unavailable).

Rules opening took 45/45/50 ms, writer admission 304/262/329 and SDK entry
856/279/278. Entry spent 724/206/211 ms in SQL mutation and opened two
connections each time. Admission and entry bypassed turn session reuse.
Use the existing append transaction for both, keeping separate commits and
checking schema on the connection doing the write. Check connection counts,
SQL mutation and end-to-end delivery. Reply capture took 315/393/467 ms.

### Reuse the worker session around catalog and saved-page reads

On #7721 three signed-in Build repeats cited the correct revision. All
terminal marks appeared. Preparation cleared at 2661/1561/1724 ms,
context at 3495/2398/3037, usable at 5004/3720/4436 and saved at
6337/4920/6154. Jev 1.14.0 used 5851 input and 708 output tokens
($0.000246 estimate), gpt-6-luna 5986 and 697 (price unavailable).
Writer admission took 112/77/142 ms, SDK entry 189/68/106 and capture
74/76/337. SDK entry mutation fell to 131/15/24 ms. Hosted connections
remained at 2/1/1 for admission, entry and capture. End-to-end medians
did not improve.

Catalog took 118/99/149 ms with four connections per turn. Saved-page
reads took 132/104/168 with five. Move the four surrounding transactions
to the existing worker session. Keep discovery and materialization outside
locks and recheck storage, claim, World access and schema. Measure hosted
connections and latency separately, including visible and saved delivery.

### Reuse the worker session for the Build opening decision

On #7724 three signed-in repeats cited the saved revision. Catalog took
52/47/52 ms and page reads 103/63/66 ms. Together they opened five
connections instead of nine each time. Preparation cleared at 2022/1435/1615
ms, context arrived at 2878/2068/2347, usable at 4671/3686/3403 and saved at
6688/4923/4638. Jev 1.14.0 used 5847 input and 708 output tokens
($0.000246 estimate), gpt-6-luna 5985 and 628 (price unavailable).
Provider times also varied.

Prompt admission, SDK entry and controller outcome opened two connections
each and together took 260/307/512 ms. Use the existing append transaction
for each, retaining separate commits and schema checks. Preserve atomic
prompt capture and one-shot dispatch. Compare hosted connection counts,
phase times and full delivery separately.

### Share one independent catalog connection within a hosted turn

On #7726 three signed-in repeats cited the correct revision. Controller
storage took 131/235/231 ms with three new connections per send. Preparation
cleared at 2151/1449/1554 ms, context arrived at 2926/2185/2397, usable at
5103/4320/3739 and saved at 6320/5704/4870. Jev 1.14.0 used 5848 input
and 708 output tokens ($0.000246 estimate), gpt-6-luna 5983 and 689
(price unavailable). Overall delivery did not improve.

All three traces counted 21 connections across measured storage operations.
A World grant check inside a busy transaction opened its own connection
each time. Lazily retain one independent connection until turn exit. Never
reuse a grant or snapshot. Keep nested reads independent when both sessions
are busy. Verify peer revocation and transfer under repeatable read, target
isolation, rollback and cleanup. Compare production counts and latency.

### Reuse the worker session for opening intent and Rules

On #7727 three signed-in sends each opened nine measured connections,
down from 21. All cited the correct revision. Controller storage took
94/160/214 ms and catalog plus page read 73/61/62. Preparation cleared at
1870/1521/1559 ms, context arrived at 2494/2045/2090, usable at
4304/3970/3137 and saved at 5486/5088/4436. Jev 1.14.0 used 5842 input
and 708 output tokens ($0.000246 estimate), gpt-6-luna 5975 input
including 3819 cached and 740 output (price unavailable).

Recording opening intent took 57/68/48 ms and opening Rules took 58/45/49.
Each opened two connections. Use the worker append transaction for each
with separate commits and live schema checks. Test lost acknowledgment
and reopening the exact Rules scope. Compare both spans, connection counts,
visible preparation and full reply delivery.

### Share the worker session for startup binding and dialogue

On #7728 all three signed-in repeats cited the correct revision. Measured
connections fell to five per send. Opening intent took 32/19/17 ms and
Rules open 17/13/15 with no connections opened at either step.
Preparation cleared at 2107/1468/1222 ms, context arrived at 2842/2070/1782,
usable at 4454/3203/3270 and saved at 5774/4221/4540. Jev 1.14.0 used
5846 input and 708 output tokens ($0.000246 estimate), gpt-6-luna
5983 and 646 (price unavailable).

Source binding took 117/188/111 ms and opening dialogue 195/106/112.
Connection setup accounted for 94 and 63 ms respectively on the first
send. Use the existing World statement transaction for the binding when
no explicit source reader is active. Check schema on the dialogue read
connection. Preserve both fresh reads and the existing history validation.
Compare connection counts and both spans against end-to-end delivery.

### Warm Build dialogue on idle composer focus

On #7729 three signed-in sends cited the correct saved page. Binding took
23/24/52 ms and dialogue 301/90/56. Neither opened connections. Each
turn opened three measured connections overall. Preparation cleared at
2096/1578/1611 ms, context arrived at 2658/2089/2279, usable at
4735/3269/3586 and saved at 6039/4436/4768. Jev 1.14.0 used 5838 input
and 708 output tokens ($0.000246 estimate), gpt-6-luna 5973 and 531
(price unavailable). No overall gain established.

First dialogue validation took 275 ms in a retained Build tab. Extend
Adventure's two-minute focus throttle to signed-in Build. Select the
six-slot Build reader once per worker and pointer, separate from both
Adventure and normal history refresh keys. Keep Send independent. Verify
a zero-body response, surface choice, repeated focus and saved citations.
A normal reload already warms history, so separate that result from a
retained tab after a worker replacement.

### Reuse an idle session for private conversation evidence registration

On #7730 a normal reload primed both histories. Build focus after 133 s
sent one hint (204, zero bytes, Build ready in 54 ms). Immediate refocus
did not repeat it. One signed-in send took 12 ms for dialogue, cleared
preparation at 757 ms, reached context at 1509, usable at 2901 and saved
at 3835. The citation reopened correctly. Jev 1.14.0 used 1938 input and
236 output ($0.000082 estimate), gpt-6-luna 1981 including 1273 cached
and 223 output (price unavailable). Check the retained tab against the
next replacement worker before sending.

Three measured connections remained. Opening prompt and writer prompt
capture included 11 and 10 ms of setup. Reuse only the idle connection
from this thread, turn and database. Preserve the separate registration
commit before file creation and the parent lock during creation. Test
rollback, erasure and a busy worker. Compare counts and reply timings.

### Production checkpoint after #7731 · 2026-12-19

Deployment 50464369927 served a738a25c147. On a retained Build tab,
focus before the first Send warmed the replacement worker in 167 ms
(204, no body). Opening dialogue took 12/9/13 ms. Measured connections
fell from three to two per turn. Both model requests reopened on the
first trace. All three replies cited the correct revision.

| Signed-in Send, ms | Dispatch | Preparation cleared | Context ready | Usable | Saved |
| --- | --- | --- | --- | --- | --- |
| Build, n=3 | — | 798/661/564 | 1375/1107/959 | 4186/2802/1951 | 5214/3885/2986 |
| Adventure after Build, n=3 | 19/17/17 | 643/937/662 | 1137/1406/931 | 2072/2369/1970 | 2736/2786/2471 |

The Adventure test switched surfaces in a 400-turn conversation. This
was a running worker. The preparation label disappeared 269–495 ms
before context, so use context for readiness. All three traces opened.
All three answers cited both facts in a two-sentence excerpt despite
the one-sentence request. The first also paraphrased them separately.
Preserve the exact excerpt when evaluating answer presentation.

Adventure opening history took 88/76/104 ms including 41/21/42 ms
for three SELECTs and 15/16/18 ms validating 50 turns. Keep the full
window. Earlier warming cannot remove the fresh reads. Writer completion
took 92/153/90 ms. Terminal to saved DOM added 245/248/379 ms. Keep
this separate from provider time when investigating the larger Build
usable-to-saved gap (1028/1083/1035 ms).

Build used 5814/708 input/output tokens on jev-1.14.0 (estimated
$0.000243) and 5942/614 on gpt-6-luna. Adventure used 13423/408 on
jev-1.14.0 (estimated $0.000564) and 10629/176 on gpt-6-luna. Writer
pricing unavailable. Provider durations varied. These checks establish
workflow behavior only. Retain the 20-repeat sample on #7696 for tail
timings. The later reconstruction below uses the durable context trace.

### Desktop Adventure acceptance check · #7731 · 2026-12-19

Signed-in production a738a25c147. Twenty consecutive saved-scene sends
after switching from Build, starting at 403 turns in the same mixed chat.
The worker was running. Every preparation indicator cleared before context.
All traces opened. Reloading and reopening the last reply recovered its
turn identity, both provider records and all nine observed browser marks.

| From Send, ms | Median | Nearest-rank p95 | Maximum |
| --- | ---: | ---: | ---: |
| Dispatch | 16.85 | 17.9 | 19.7 |
| Preparation cleared | 676 | 965.5 | 1197 |
| Context ready | 977.3 | 1338.7 | 1608.3 |
| First usable DOM | 1819.1 | 2669.8 | 2802.7 |
| Terminal | 1967.75 | 2802.8 | 2924.9 |
| Saved DOM | 2243.05 | 3086.1 | 3270.1 |

The earlier #7669 sample included the first turn after cutover and
started at 48 turns. Its context median/p95 were 1393/1845 ms. The
current sample is 30%/27% lower and all 20 met two seconds. Half that
median is 696.5 ms. The smaller three-turn warm #7637 median was 2290 ms.
Keep those comparisons separate. Neither establishes a distribution for
the original single report. The faster warm #7696 sample also excluded
the first three turns. No causal claim across releases or host loads.

All answers contained both facts. Turns 6 and 13 answered in one
sentence without a citation. The other 18 showed the cited two-sentence
excerpt. Keep discussion distinct from evidence and investigate writer
selection before changing output. Browser and server totals agree on
161543 input and 3816 output tokens across 40 calls. Browser breakdown
was jev-1.14.0 90096/2720 and gpt-6-luna 71447/1096. Combined cost
unavailable.

Median/p95 ms on the server were 59.5/74.5 from HTTP entry to trace,
410/742 from trace to Jev dispatch, 352/467 for Jev through SDK result,
and 193/253 from there to writer dispatch. Writer dispatch can follow
the browser readiness event. Do not sum percentiles. Median history,
acceptance and claim inside pre-dispatch were 98/46/45 ms. Investigate
the pre-dispatch tail before changing routing. The refresh projection
comparison on #7732 saved only 0.10 ms in synthetic Build and added
0.18 ms in Adventure. Keep existing SQL.

The three slowest dispatches were turns 2, 5 and 7. History took
231/86/235 ms, claim 149/84/52 ms and committed Plan resolution
38/130/59 ms. Different phases dominated. Start with history, which
also has the largest measured median of these three storage operations.

### Warm Adventure through the Send projection

The idle reader requested detached full turns and discarded them.
Use the same opening context projection as ordinary Send. Keep fresh
pointer checks, scope, validation, supplemental offer accounts and the
50-turn window. Graph navigation still requests complete turns. Verify
mixed history, failed retries, focus, cache isolation and a retained tab
on a replacement worker. This removes background copying only.

### Avoid generating duplicate scene answers

On #7734 the first signed-in reply repeated a cited passage in discussion.
It generated 76 writer tokens versus 52 for the typical excerpt on #7731.
That difference also includes other output. Ask the Adventure discussion
writer to use the shortest sufficient offered scene excerpt once. Preserve
draft-only requests and keep Rules, Build, Play and World profiles unchanged.
Check actual SDK instructions, saved citations, duplication, generation and
delivery timing. Do not infer support for paraphrases or rewrite quotations.

### Separate Jev connection setup from provider wait

On #7735 all five Adventure answers cited the scene once. Browser
preparation cleared at 651/544/512/511/563 ms. Context arrived at
1247/814/816/783/861 ms. All five writer results used 52 tokens.
The four warm Jev calls took 362/368/355/384 ms through SDK return.
Before introducing a long-lived transport, measure the share through
TCP connection, TLS and body upload separately from waiting for headers
and finishing the response. Share the existing writer hook. Preserve
any previous observer and retain only offsets on admitted attempts in
private logs. Check interrupts, vetoes, hook cleanup and live timings.

### Reuse the hosted Adventure routing connection

On #7736 dispatch through TLS took 87/83/69/66/82 ms. Waiting for
headers after upload took 451/267/242/203/206 ms. Keep one idle HTTP
transport on its own event loop per hosted app for Plan opening scope
decisions. Recreate the SDK client, authorization gate and task context
per call. Keep the original worker thread and use independent connections
on contention. Discard the runner on failure or unfinished tasks and close
it at shutdown. Leave injected clients and other surfaces unchanged.
Check real socket reuse, per-call denial, cookies, shutdown and production
timing. Missing connection events alone cannot establish a speedup.

### Reuse hosted sessions for middleware World checks

On #7737 twenty signed-in Adventure sends including first use and a
33-second pause had median/p95 ms of 549/685 to preparation cleared,
791/996 to context, 1685/2368 to usable and 2045/2719 to saved. All
traces opened with both scene facts cited once. Dispatch through upload
took 96 and 114 ms on new connections and 1.75 ms median on 18 reuses.
Jev used 90541/2720 tokens and the writer 75391/1040. Total cost unknown.

HTTP entry to turn trace still took 44 ms median. Middleware ownership
ran outside the session used by preflight and execution. Borrow the
existing turn or history slot on the thread doing the first check.
Keep each boundary independent and release before proceeding. Verify
owner transfer, schema and grant changes, error disposal and live timing.

### Share the idle routing connection with Build

On #7738 five signed-in Adventure sends had median ms of 588 to clear
preparation, 837 to context, 1886 to usable and 2202 to saved. All five
cited both facts once and the latest trace survived reload. HTTP entry
to trace took 37.4 ms median versus 44 previously. This small sample
demonstrates no overall speedup. Jev 1.14.0 used 22554/680 tokens and
gpt-6-luna 18881/260. Total cost unknown.

Plan opening sends literal dialogue. Repeated fixture text may exaggerate
the savings of deduplication. Defer prompt changes until varied history
shows a benefit and exact replay is covered. Instead extend #7737 to the
hosted Build opening decision. Borrow only for that decision, release
before retrieval and writing, preserve injected transports and keep
independent authorization per call. Check first and repeat sends, exact
page answers, connection timing and retained receipts in production.

### Project Build dialogue without copying execution records

On #7739 three signed-in Build sends cited both correct page facts in
the shared Adventure conversation. Latest trace and timing survived
reload. First Jev dispatch through upload took 94.5 ms, then 2.5 and
1.5 ms without new TLS. Preparation cleared at 776/800/871 ms, context
arrived at 1448/1209/1239, usable at 3037/2099/2764 and saved at
4153/2916/3765. Jev 1.14.0 used 5799/708 tokens (estimated USD 0.000243)
and gpt-6-luna 5985/474 (cost unavailable). This proves connection
reuse. The sample cannot establish an overall speedup.

Acceptance plus claim took 196/298/252 ms, including variable SQL reads
and writes. Retain independent commits for recovery. On a Build dialogue
cache miss the shared decoder also deep-copied the entire private Turn
before extracting fresh text pairs and serialized cards. Use the existing
projection-only path. Keep fresh history reads, full validation on changed
inputs and detached full-turn reads. Check cache isolation and same-revision
drift. This only avoids copies on eligible misses, including surface switches.

### Reduce turn acceptance writes

On #7740 signed-in Build → Adventure → Build sends cited their active
documents. Preparation cleared at 1000/864/1222 ms, context arrived
at 1934/1145/1668, usable at 3794/1974/2479 and saved at 4611/2324/3418.
Latest trace and timing survived reload. Jev 1.14.0 used 8336/608 tokens
and gpt-6-luna 7699/330. Total cost unavailable. History took 16/80/66 ms.
No speedup established.

Acceptance plus claim took 203/268/284 ms, including 107/108/120 ms
in mutations and 8/9/18 ms in commits. Keep both commits, replay checks
and lock order. Lock existing World pointers directly and initialize
missing rows only on the existing creation path. A fresh statement
locks the winner after a racing insert. Insert primary, ordered supporting
and selected references together. The plain PostgreSQL fixture now
requires three mutation statements for 0, 1 or 32 supporting references.
Verify rollback, first command races and duplicate submissions. Compare
hosted mutation counts separately from elapsed time and total delivery.

### Keep trace navigation stable during saved reply loading

On #7741 all four signed-in sends (Build, Adventure, Build, alternate
Adventure question) cited the correct document. Acceptance used four
mutation statements each, down from seven. Acceptance plus claim took
197/167/172/186 ms. Preparation cleared at 973/796/844/873 ms, context
arrived at 1735/1108/1237/1159, usable at 3650/2007/2361/1919 and saved
at 4734/2364/3311/2255. Jev 1.14.0 used 12829/744 tokens and gpt-6-luna
11419/434. Combined cost unknown. First saved delivery was slower.
The sample establishes fewer writes, without isolating their time effect.

Diagnostics twice needed another click. Controlled hydration retained
selection and focus. Live measurement found the tab shifting from x=807
to 1014 at y=728 when Show citations disappeared. Execution timeline
then occupied its old position. Hide both receipt shortcuts while Trace
is open and loading the same receipt. Keep direct citation and page review
actions when closed, defaults, keyboard controls and retry. Verify rendered geometry,
first-click selection and retained browser timings after reload.

On #7742 the strip measured 423 px during the fetch but only 325 px
in the first native open frame, before React processed toggle. An
immediate Diagnostics click still missed. Use the native open attribute
to hide the adjacent shortcut immediately. Compare the first frame,
loading and loaded positions and check the closed shortcut separately.

On #7743 native open and loaded width held at 423 px and Diagnostics
stayed at x=1014. Older replies still missed vertically. With scrollTop
unchanged the cited answer grew from 88 to 135 px, moving the tabs
from y=681 to 728. Preserve the visible tab strip position when the
full receipt replaces the preview. Skip closed, offscreen, resized and
manually scrolled readers. Measure before and after an immediate click.

### Defer offscreen trace reads during Send

On #7744 four saved turns retained Diagnostics on first click. The
strip held x=1014 and y=681–682 through hydration. At 344 px wide the
second row remained readable. A click during new reply settlement still
needed a second selection once.

Twenty signed-in sends with earlier diagnostics left open gave
median/p95/max ms from Send of 3030/4005/7732 to preparation cleared,
3413/4544/8171 to context, 4412/5742/9140 to usable and 5326/6627/10086
to saved. Dispatch median 17 ms. All cited both facts once, using the
two-sentence excerpt despite the one-sentence request. Combined input
162322 and output 3760 tokens, cost unavailable.

On the slowest turn HTTP entry to trace took 412 ms, then 7261 ms
to first model dispatch including 1749 acceptance and 2447 claim.
Jev took 285 ms. The host sampled 28 runnable tasks on two CPUs.
During the last six sends a 42-second access log window counted 256
context-trace requests. These measurements cannot identify the cause
of the original untraced report.

Every mutation retires private observations. Each expanded reply then
requested the trace again even far above the viewport. Keep invalidation,
live polling and focus. Defer fresh reads for offscreen terminal replies
until they intersect the viewport. Check repeated sends with earlier
traces open, scrolling back, credentials and reload. Compare request
counts alongside reply times to separate inspection overhead from Send.

### Coalesce automatic trace reads during a conversation request

On #7745 six previously expanded traces followed by twenty signed-in
Adventure sends gave median/p95/max ms from Send of 741/1043/1051
to preparation cleared, 968/1451/1525 to context, 1768/2502/3787 to
usable and 2069/2811/4136 to saved. All cited both facts once. Timing
survived reload and revisiting the first retired panel loaded fresh
Diagnostics. Combined usage 161960 input and 3760 output, cost unknown.
Last six sends generated 30 trace reads for eight turns versus 256 for
26 on #7744. Host load uncontrolled.

Across all twenty sends, 16 turns each generated five trace reads.
Transport invalidates at mutation start, response headers and stream
settlement. Keep all invalidations. Wait for conversation settlement
before automatically replacing a visible terminal observation. Preserve
explicit opens, tab selection and running-turn polling. Compare twenty
sends with the same six expanded traces and check reload and replay.

### Preserve trace selection when the previous reply remounts

On #7746 the same twenty sends made 74 trace requests for 21 turns.
Median/p95/max ms from Send were 617/791/1065 to preparation cleared,
895/1397/1429 to context, 1786/2452/2618 to usable, 2099/2827/2946
to saved. All cited both facts once. Combined 162870 input and 3760
output tokens, cost unknown. No overall delivery gain established.

A separate production Send changed the previous reply from Diagnostics
to Evidence immediately. React remounts the previous streamed row when
its temporary key retires. Restoring native open also emits toggle, which
was treated as a deliberate inspection. Remember only the selected tab
with the open World and turn. Infer inspection from a closed to open
transition or explicit tab choice. Keep active progress polling and fresh
authorization. Check selection during the next Send, direct reopening
and the same twenty-send comparison.

### Signed-in desktop comparison · #7747 · 2026-12-19

Production 8f3b817eac8, activation 50479119809. Same Adventure scene
and question, first send after release plus 19 repeats in the mixed
conversation, now starting at 532 turns. Six prior traces expanded.
Every preparation indicator cleared before context. The final reply
retained all nine timing marks and both usage records after reload.
All 26 open panels kept Diagnostics selected, including after manually
closing and reopening the previous reply before Send. Returning to the
oldest panel loaded its capture. Twenty sends made 59 trace reads across
21 turns versus 74 on #7746. These include live progress, deliberate
inspection and replacement of authorized visible observations.

| From Send, ms | Median | Nearest-rank p95 | Maximum |
| --- | ---: | ---: | ---: |
| Dispatch | 17.1 | 17.5 | 17.5 |
| Preparation cleared | 444.05 | 624.3 | 907.4 |
| Context ready | 684.5 | 1114.5 | 1232.8 |
| First usable DOM | 1544.75 | 2519.2 | 3085.6 |
| Saved DOM | 1873.35 | 2871.3 | 3475.7 |

Against #7669 (20 turns, 1393/1845 ms median/p95 context), median
fell 50.9% and p95 fell 39.6%. Median usable and saved times fell 35.6%
and 37.4%. This meets the numerical targets in this run. The median
is only 12 ms inside the half-time threshold. Host load varied and
this is not a guarantee for other scenes, requests or deployments.
DOM observations precede paint. The original 7969 ms interval lacks
a matching container log. The #7744 outlier above demonstrates a
mechanism for a similar delay without establishing its original cause.

Measured server medians in ms, with nested spans kept separate:

- HTTP entry to trace 24, then 254 to controller dispatch. Committed
  Plan resolution took 18, durable acceptance 34, claim 32 and controller
  authorization 35. Keep the live revision, durable recovery and owner
  boundaries. The browser no longer waits on a separate revision GET.
- Controller dispatch to SDK result 259. Subtracting HTTP entry through
  this result from each browser dispatch-to-context interval leaves
  147 median and 182 p95. This includes transport and work to publish
  context. Controller lifecycle and selection acknowledgements took
  44 and 33. Writer packet composition took 28. The later writer
  dispatch is not the browser readiness event.
- Controller result to writer dispatch 203, then 704 to first preview
  and 72 from preview to writer completion. Writer generation remains
  the largest measured cost after routing. Do not sum medians.

All answers cited both facts once. The literal excerpt spans two
sentences despite the one-sentence request. Requested and returned
models matched for all calls. Twenty jev-1.14.0 calls used 88800 input
and 2720 output tokens. Twenty gpt-6-luna calls used 74340 input and
1040 output tokens. Cache split and cost unavailable in aggregate logs.

### Repeat verification · #7747 · 2026-12-19

Repeat on the same deployment after reload with six traces open. The
decision was whether the first median below 696.5 ms reproduced on the
same scene. The worker was warm. Retain the first sample independently
because only it included the first request after release.

| From Send, ms | Repeat median / p95 / max (20) | Both runs median / p95 / max (40) |
| --- | ---: | ---: |
| Dispatch | 17.25 / 17.8 / 18.6 | 17.2 / 17.7 / 18.6 |
| Preparation cleared | 445.5 / 522.9 / 597.3 | 444.05 / 597.3 / 907.4 |
| Context ready | 671.5 / 813.6 / 880.8 | 680.8 / 880.8 / 1232.8 |
| First usable DOM | 1534.2 / 1884.5 / 1952.4 | 1544.75 / 2171.3 / 3085.6 |
| Saved DOM | 1835.9 / 2198.4 / 2251.9 | 1846.1 / 2559.5 / 3475.7 |

Both runs independently cleared the half-time target. All 40 preparations
cleared before context and all answers cited both facts once. The added
20 calls per model used 88800/2720 input/output tokens for jev-1.14.0
and 74340/1040 for gpt-6-luna. The alternate Build page in this World
then returned its own two facts with the correct revision on both sends.
Diagnostics selection survived close, reopen and Send. Build cleared at
564/551 ms, reached context at 1034/943, usable at 2052/2069 and saved
at 3003/3069. Two Build calls per model used 3870/472 and 3997/388 tokens
respectively. Requested and returned models matched. Aggregate cost and
cache splits unavailable. Build checks establish behavior only.

The serving host retained only the current Buddy service container with
Docker json-file logging. No matches for the four supplied browser receipt
identifiers. The durable context trace below survived container replacement.
The reproduced slow turn and paired measurements above are separate evidence.

### Original Adventure delay reconstructed from durable observations

The four browser request identifiers belong to adjacent reads. The
database preserved the turn independently of the missing container log.
A read-only comparison found two turns for the supplied committed Plan
and WorkRevision. Exactly one matched the primary revision, object revision,
content digest, supporting scene identity, marker version and quoted answer
status together. It had one attempt and 16 observations, capture complete.
No content, private identifiers or provider payloads are reproduced here.

Dispatch to terminal was 10941.1 ms. Acceptance to completion was 7902.5
ms, leaving 3038.6 ms **combined** before acceptance and after completion.
Context arrived 2971.8 ms before terminal. The writer path signals ready
after routing and before writer authorization. The browser observes it
after transport. Using the trace start timestamp and monotonic event
offsets on this fresh attempt gives the following approximate accounting.

| Work | ms |
| --- | ---: |
| Acceptance to capture start | 1364 |
| Capture start to first controller authorization | 369 |
| First authorization to first response observation | 732 |
| First response to second authorization | 733 |
| Second authorization to second response observation | 983 |
| Second response to final controller accounting | 404 |
| Before acceptance plus final accounting to browser readiness | 3383 |

The rounded rows cover the 7969.3 ms dispatch-to-ready wait. The two
response intervals include host work. Usage observations describe the
same calls and must not be counted twice. The controller finished at
3222 ms on the capture clock. Writer authorization followed at 4265 ms,
first writer response at 6072 and validated answer at 6301. The writer
response therefore came after the readiness signal.

Completion was about 2273 ms after writer authorization. Of the 2972 ms
from browser readiness to terminal, at most about 699 ms could follow
completion assuming negligible clock drift and ordered delivery. Thus
roughly 2340–3039 ms preceded acceptance, and roughly 344–1043 ms
separated final controller accounting and observed readiness. These are
bounds, not individual HTTP or SQL timings. No retained data separates
the original ingress, storage and scheduling costs further. In particular,
CPU pressure on a later reproduction cannot be attributed to this turn.
The repeat benchmark used a different scene and one controller call,
so it cannot establish the speedup of this exact two-call request.

### Reuse the Adventure connection on semantic follow-up

The original execution recorded a conversation-only scope with unresolved
work (clarify). Its next decision resolved discussion and finished retrieval
without selecting any candidates. The repeat fixture resolved discussion
in the first decision. It is unsafe to force an uncertain turn into direct
discussion, particularly with edit options. Keep both decision gates.
The hosted harness borrowed the idle transport for scope but opened a new
connection for requested work. Borrow independently for that decision
too. Keep overrides, fresh SDK authorization, busy fallback, shutdown
and failure disposal. Never retain the turn, prompt or client on the slot.
Check actual second-call TLS and upload timing separately from provider
wait on a disposable ambiguous question. No claim about the historical
TLS duration is possible.

### Observe readiness for nonstreaming Adventure clarification

One ambiguous saved-scene question per release selected clarification
twice and finished retrieval. On #7751 dispatch to second upload fell
from 72 ms with TCP and TLS to 1 ms with neither. Preparation cleared
at 512 then 556 ms. Usable reply took 2887 then 3653 ms. No overall
speedup established. Jev 1.14.0 used 9521/277 then 9507/277 tokens,
gpt-6-luna 3437/75 then 3430/52, cost unavailable. The second reply
quoted the scene instead of asking what the user wanted.

Both browser captures lacked context readiness. The writer previously
used preview permission to determine whether to notify the stream.
Signal at the same prepared-request boundary for Plan clarification
without enabling provider streaming or publishing unvalidated prose.
Keep terminal rejection and ordinary answer behavior. Verify a genuine
two-decision clarification, reload and a cited discussion separately.

### Placement-aware clarification

The two production attempts used the current placement catalog, which
selects a separate clarification task. Include this task in readiness.
The earlier successful question used the proposal text field. The second
writer selected an excerpt instead. Give the placement task one question
instruction in the existing proposal format without general citation
guidance. Preserve Rules, related-page instructions, other specialized
tasks and saved schema validation. This is a prompt constraint, not a
new guarantee on generated text. Check live question form, timing before
terminal and a normal factual answer with a saved citation.

### Include nonstreaming Plan suggestions in readiness

On #7753 a signed-in two-decision clarification asked one question,
cleared at 535 ms, reached context at 1280, usable at 2636 and saved
at 2790. Reload preserved the timing. The next factual answer followed
the original clarify to discuss route, finished retrieval and cited both
facts once. It cleared at 453 ms, context 1102, usable 2151, saved 2485.
Second uploads took 1.3 and 1.1 ms respectively. Different scene and
question from the historical report. A direct discussion took 1271 ms
to context. Four turns including the suggestion below used 53937 input
and 1412 output tokens across Jev and writer. Combined cost unavailable.

The edit suggestion cleared preparation at 467 ms. Its writer recorded
readiness 1682 ms from trace start and dispatch at 1719. The browser
had no context mark. First usable was 4072 and saved 4271 from Send.
Report prepared context on the shared Plan writer path independently
of text streaming. Preserve revision-specific handoff, placement,
draft validation and review. Check exactly one notice across committed
proposal and replay, no premature prose, and readiness before terminal
on signed-in production. Discard the test suggestion without applying it.

### Finish source-free Adventure edits with placement

On #7754 a signed-in append cleared at 494 ms, reached context at 1784,
usable at 3304 and saved at 3525. Reload retained timing. Dismissing the
single proposal preserved the page. A conditional request instead routed
to discussion, so investigate that separately from explicit placement.

The append used three decisions. The last opened a connection (82 ms
through upload) just to finish an empty offer. Reuse the explicit finish
vote only on plain Plan openings with retained conversation-only writing
intent, no candidates or discovery, and resolved current-page writing.
Retain the original policy for replay and leave other scopes unchanged.
Check two decisions, one reviewed proposal and unchanged saved text.

### Commit first Adventure intent and trace together

On #7755 both production append attempts used two routing calls and one
writer. Both produced the requested suggestion, discarded without changing
the scene. Cleared 658/1258 ms, ready 1936/2358, usable 4271/4322, saved
4435/4506. Jev 1.14.0 and gpt-6-luna matched, combined 31674 input and
722 output tokens, cost and cache split unavailable. Fewer calls did not
establish a speedup. First routing dispatch at 452/894 ms from trace start.

History took 62/180 ms including 19/34 in SELECTs and 6/57 in decoding.
Keep fresh checks. All 50 stored rows sampled were below 23 KiB before
projection. Row size alone does not establish a cache hit. The activity
refresh followed claim, so it cannot explain slow earlier history reads.
First authorization, prompt capture and SDK entry took 34/21/40 ms then
56/101/142. The second prompt included 60 ms storing private evidence.
Keep evidence registration and filesystem sync. Combine first intent
authorization with the prompt and grant trace append under the existing
turn transaction and lock. Preserve independent SDK entry and outcomes.
Force a failure after trace write and verify neither record commits and
no inference runs. Check production trace on reload and timing separately.

### Warm a retained composer without a focus transition

On #7756 both signed-in Adventure answers cited both facts once. The
first took two routing decisions and the repeat took one. The combined
grant and prompt committed once in 50/27 ms. Cleared 1135/525 ms, ready
2346/857, usable 4236/2353 and saved 4620/2669. Timing and provider
observations survived reload. Jev 1.14.0 and gpt-6-luna matched with
21487 input and 522 output tokens total. Cost and cache split unavailable.

The retained tab already had keyboard focus after worker replacement.
First history took 450 ms with 392 decoding, repeat 44 with 5 decoding.
The first warmup completed only after reply. On the first change from
empty in Adventure and Build, reuse the focus hint and two-minute limit.
Check one zero-body hint during typing, unchanged text, no extra reads
on continued typing, independent Send and fresh history. A rapid paste
and Send may still run cold. Do not infer fresh worker savings from a
worker primed by a normal page load.

### Preserve conditional scene edits during direct routing

On #7757 the focused Adventure and Build tabs each issued one 204
zero-body hint after 120 seconds idle. Continued typing preserved the
draft without additional requests. Adventure was already warm. Build
primed its own history. Two scene replies cleared at 716/584 ms, ready
1245/878, usable 3153/1834, saved 3456/2169. Build cleared at 550,
ready 1088, usable 2303, saved 3438. Each cited its own two facts.
Jev 1.14.0 and gpt-6-luna matched. Combined 20405 input and 769 output
tokens. Cache split and price unavailable.

The earlier conditional scene edit bypassed placement because the first
vote selected discussion with no lookup. Keep the direct discussion path
for actual questions. Distinguish edit instructions with a request to ask
if unclear from requests for advice. Preserve previous prompt replay,
explicit modes, source choices, placement and review checks. Verify both
paths and the retained first-edit hint across worker replacement.

### Ask for missing wording before reserving an edit

On #7758 an explicit request for a question followed by wording alone
gave a clarification and a correctly placed, reviewable suggestion.
Cleared 513/615 ms, ready 1294/1311, usable 2669/4704, saved 2905/4904.
After dismissal the ambiguous conditional request instead reached
current-page writing. Context was ready at 1470 ms but delivery failed
after 3879 ms. The writer returned zero answer segments and one limitation.
An empty edit is invalid. Do not weaken completion validation or rerun
the model automatically. Guide the existing placement decision to ask
for missing details reserved by the author. Retain earlier decision
wires and check no action or reservation is created for clarification.
A model instruction does not guarantee compliance.

### Reuse validation of exact terminal failure records

On #7760 the failed request reached clarification in production. The
short answer with wording alone produced one correctly placed proposal.
Dismissal preserved the scene. A factual follow-up cited both facts and
reopened with its timings. Cleared 1167/468/579 ms, ready 2301/1184/1392,
usable 4187/3055/2468 and saved 4354/3236/2786. All three took two
routing calls. Combined 41748 input and 1082 output tokens.

The next 20 signed-in sends on the same scene each took one decision,
cited both facts once and returned these browser median / p95 / max ms.

| From Send | Median | p95 | Max |
| --- | ---: | ---: | ---: |
| Dispatch | 17 | 18 | 18 |
| Preparation cleared | 510 | 688 | 708 |
| Context ready | 722 | 991 | 1008 |
| Usable reply | 1544 | 2118 | 2119 |
| Saved reply | 1885 | 2453 | 2552 |

Median readiness missed the 696.5 ms target by 25 ms. The repeat used
163200 input and 3760 output tokens. Both groups matched jev-1.14.0 and
gpt-6-luna. Cache splits and aggregate prices unavailable.

History took 58 ms median, with 20.5 ms decoding. One interrupted
native execution was present in all windows and ineligible for reuse
despite its unchanged input. Extend the same exact 80 KiB decoder bound
to failed and interrupted native executions without completions. Retain
fresh reads, detached exports and uncached running state. Verify the
failure stays outside dialogue and compare before it leaves the window.

### Reuse default writer trust setup on the worker

On #7761, 20 signed-in Adventure repeats gave median / p95 / maximum
milliseconds from Send of 17/18/18 dispatch, 446/640/897 preparation
cleared, 706/1090/1227 ready, 1544/2136/2287 usable and 1861/2617/2701
saved. All cited both facts once with one routing call. History decoding
fell from 20.5 to 14.7 ms median and history from 58 to 50. The median
remained 9.55 ms above target. Same models as above, 163040 input and
3760 output tokens, price and cache split unavailable.

A repeat showed 10 ms writer setup before readiness. In four local
groups of ten constructions (default, reused, reused, default), median
transport setup was 1.86/0.001/0.001/1.75 ms and provider plus client
under 0.06 ms. Reuse the verified default TLS context per thread while
the certificate bundle is unchanged. Preserve custom HTTPX settings,
fresh gates, transports and socket lifetime. Compare live setup and
end-to-end timing separately.

### Identify running Adventure turns without fetching the transcript

On #7762, 20 signed-in Adventure repeats including the replacement worker's
first send gave browser median / p95 / max ms from Send of 17/18/18 dispatch,
449/625/812 preparation cleared, 665/1411/1443 ready, 1477/2552/3503 usable
and 1785/2869/3903 saved. All cited both facts once in two sentences.
One routing call per send, same models, 163275 input and 3760 output tokens,
cost and cache split unavailable. Writer setup median fell from 10.9 to
0.5 ms. Readiness p95 rose from #7761. Turns 1 and 13 waited 758 and
452 ms from routing upload to headers. Turn 13 also took 548 ms to
dispatch from trace start. Several independent storage operations slowed.

The activity event followed claim but triggered a full message page just
to identify the running turn. Send the claimed Plan identifiers after
checking World, work, surface, text and request key. Require matching
client request, World, document, conversation and correlation before live
inspection. Keep the pending read for unavailable or mismatched evidence,
terminal reconciliation for every result and independent failure recovery.
Unreserved sends still wait for terminal history. Compare active message
request counts and actual readiness separately from activity onset.

### Keep preparation separate from explicit trace inspection

On #7763 all 20 signed-in Adventure repeats issued one active message
request each. Median / p95 / max ms were 17/18/19 dispatch, 307/405/617
preparation cleared, 673/1197/1295 ready, 1493/2152/2902 usable and
1793/2543/3218 saved. Live activity appeared earlier. Median readiness
and delivery were similar to #7762. One routing call per send, both
facts cited once in the same two-sentence excerpt. Same models, 164060
input and 3760 output tokens plus 16406/376 for two shortcut probes.
Cache split and cost unavailable.

Explicit inspection fetched a running row and opened the correct trace.
The timeline survived reload. Opening the trace hid its shortcut and
incorrectly redisplayed preparation. Only show that fallback without a
bound activity turn. Confirm closing restores the shortcut without
another transcript read. No change to readiness or delivery timing.

### Share document activity with Build

Use the claimed document identity for saved Build work too. Bind on
surface and source before inspection, including when the same conversation
moves between editors. Require the same message, World, request key and
conversation checks as Adventure. Keep pending history for absent or
unmatched identities. Check one ordinary terminal read, inspection on
demand and retained recovery. The Build rollback test now fails after
the actual draft append in the claim transaction. Its previous persistence
hook no longer ran on that path.

### Reuse the worker connection for the committed Page snapshot

On #7765 three signed-in Build questions made one terminal message
request each. Preparation cleared at 370/392/313 ms, context arrived at
934/1017/764, usable at 2302/2785/2267 and saved at 3198/3514/3095.
Explicit inspection took two reads and 253/808/2351/3260 ms respectively.
All cited both facts on the correct revision. Across both surfaces,
opening a running trace no longer restored the preparation fallback.
Adventure inspection gave 376/1435/3624/3986 ms on the replacement
worker. Switching back from Build gave 266/658/1468/1854 ms and one
terminal message request. The timeline survived reload. Same models,
15743/1653 input/output tokens in Build, 16407/376 in Adventure. Cost
and cache split unavailable.

Each of four Build page reads opened one connection (15.6/16.8/8.9/21.6
ms), with five commits and 31 SELECTs each. The Page snapshot bypassed
the existing hosted transaction factory. Share that factory with World
reads. Keep schema checks and a new read-only repeatable-read transaction
per snapshot, independent nested reads and fresh materialization outside
claim locks. Verify peer saves, rollback, revision drift and grant checks.
Compare connection counts and actual delivery separately.

### Reuse one independent grant connection across hosted sends

On #7766 four signed-in Build sends opened zero new connections during
page reads, down from one each. Each read retained five commits and 31
SELECTs, taking 41/36/31/48 ms. Every answer cited both page facts and
the final supporting passage reopened on revision 14. Browser ms from
Send were 446/333/362/300 preparation cleared, 1945/859/808/947 ready,
3236/1835/1837/1853 usable and 3875/2965/2816/2749 saved. Same two models,
15770 input and 1593 output tokens, price and cache split unavailable.

First routing dispatch through upload took 99 ms. Upload through response
headers took 973 ms vs 191/177/157 ms. The trace cannot separate provider
work from network delay. Do not make speculative calls. The remaining
measured connection opened during Build prompt authorization on all four
sends (19/12/13/10 ms). While the turn transaction holds locks, an
independent transaction must see current grants. Retain at most one
additional reset connection per hosted worker for this purpose. Use the
existing nonblocking lease, target check, disconnect probe and reset.
Discard both connections on failed turns. Keep history separate. Check
revocation between turns, peer changes, nested reads and shutdown, then
compare live connection counts separately from latency.

### Warm the validator through the automatic planning decision

The first hosted Adventure follow-up spent 357 ms in acceptance mutations
and 1.3 ms committing. This alone does not identify the cause. On independent
read-only hosted connections the existing typed-null warmup took 202–216 ms.
The fifth subsequent probe took 122–148 ms. Six calls in one startup statement
took 442–452 ms, with the next six probes each taking 11–25 ms. Keep the
two-second timeout and the existing cold fallback. Leave PostgreSQL settings
unchanged. Forcing generic plans on fresh local sessions delayed writer dispatch.

On disposable PostgreSQL, alternate the original statement (A) and six calls
(B) in BAABBAABABBA order. Use the direct Adventure streaming fixture with
test providers and a freshly warmed idle session per Send. Verify that turn
writes use that session and one completed turn is saved. Including the first
process-cold B outlier (858 ms), median dispatch was 160/144 ms and request
completion 255/204 ms. Background warmup took 68/125 ms. Expect a benefit
only while a retained session is reaching its first planning decision.

Compare cold and repeated hosted Sends separately. The three-case Adventure
baseline (opening, follow-up, ambiguous question) had median first visible
text at 3012 ms and saved UI at 3409 ms. Provisional median budgets are
2500/3000 ms and p95 budgets 3500/4000 ms. Three cases cannot measure p95.
Verify overlap, citation resolution and recovery alongside timing. Measure
populated recall separately before setting its budget.

### Separate the first final-answer delta from preview text

On the hosted Adventure warmup comparison all six first previews preceded
the SDK result. This rules out normalized fallback for those replies.
On the new worker, response headers preceded first preview by 631, 88 and
563 ms. The three cases had different provider timings and the ambiguous
request took a different route, so the comparison cannot isolate a UI gain.

Use the private writer timing log for one admitted attempt. The optional
first_answer_delta_offset_ms marks the first nonempty final-answer text
chunk passed to the projection. This can be JSON structure. The gap from
headers includes upstream generation, transport and SDK processing. The gap
to first_preview_offset_ms includes waiting for later chunks with prose.
Neither interval measures parser CPU alone. Normalized fallback can produce
a preview after sdk_result without any eligible delta. Keep missing marks
absent for interrupted attempts. Compare both gaps with browser delivery on
the same prompts before changing the stream or writer.

### Reuse the retained catalog connection for direct source groups

Five consecutive groups opened ten record connections in a populated recall
turn. Give the catalog a read-only connection for the direct batch. Keep
fresh transactions for admission and release. A new publication must still
invalidate the old grant. Close the connection with the batch on failure
or completion.

Three paired local browser replays used copies of one indexed fixture and
fixed provider responses. The five provider requests matched between arms.
Median group time fell from 224 to 164 ms and first visible text from 1601
to 1515 ms. Saved UI time was essentially unchanged at 1851 and 1849 ms.
Both citation passages reopened. The live-provider comparison made different
read choices. Verify hosted latency separately before attributing a user
gain. The next independent cost is opening App connections for display
metadata and schema checks.

### Keep Page checks scoped to the revisions offered

A mixed catalog loaded all source metadata again to check ordinary Page
passages. For the offer, revalidate only the registered Page pairs through
Core. For one selected Page, reconstruct all its references from the pinned
membership and require an exact match. Keep the full catalog for unscoped
coverage. A filtered offer cannot establish completeness. Retain the fresh
binding, source release, document policy and span checks.

The second fetch went from 55 revisions to 3 on the indexed recall fixture.
Candidate preparation improved in all 14 local pairs with fixed responses.
The first six pairs overlapped other test work and split evenly on first
text. In eight isolated pairs, median candidate preparation fell from
138.6 to 112.8 ms. First visible prose fell from 1258.5 to 1239 ms and
the completed row from 1395.5 to 1373.5 ms. All five provider inputs,
saved answers and both citations matched across arms. Record completion
when the visible row changes because polling can add hundreds of milliseconds.
Verify live-provider results separately.

### Reuse validated source identity during a turn

The indexed Elderwyld replay parsed artifact and revision JSON 1,746 times
while recording writer dispatch. Within a turn session, retain the four
immutable identity fields derived from an exact pair of canonical JSON strings.
Every interval, current access decision, withdrawal check and catalog digest
still needs independent verification. Public artifact and revision reads
continue to return detached Core models. Discard identities on session exit.

A transaction-only experiment added work to uncached reads and lost three of
four first-text comparisons. The session version leaves uncached field reads
alone. In ten alternating pairs with scripted providers, median first visible
text fell from 1361.5 to 1339 ms and visible completion from 1512 to 1471 ms.
Both improved in nine pairs. The five provider inputs, saved reply and two
citation passages matched in each pair. Verify hosted behavior separately.

### Separate writer receive time from local stream handling

Three hosted Sends with the same Page question spent 132, 664 and 1004 ms
between response headers and the first answer delta. Measure how much of
that interval the SDK spent asking the HTTP transport for the next chunk.
The private writer log freezes receive_to_first_delta_ms at the first
nonempty answer delta for that attempt. It excludes time processing yielded
chunks. Buffered responses and turns without a delta can omit this measure.

Receive time includes remote work, network transit, transport processing
and task scheduling. It overlaps the existing headers-to-delta interval.
Compare its remainder with delta-to-preview and browser delivery before
changing the writer. Keep payloads and transport objects out of the trace.

### Prepare response event schemas before hosted traffic

The first hosted writer spent 3 ms pulling HTTP chunks in a 699.8 ms
headers-to-delta interval. The next writer spent 2.3 ms of 7.4 ms there.
This leaves SDK work and scheduling in the remainder. A local profile
with in-memory input showed first-use Pydantic event schema construction.

Prepare the pinned event variants before serving requests. Retain the
SDK's default behavior if warmup fails. Never create a provider client
or read credentials to warm schemas. In six fresh-process pairs using
identical in-memory responses, median headers to first answer delta fell
from 119.9 to 15.8 ms. This adds a median 77.2 ms before local readiness.
Both second-stream medians were under 1 ms. Check the first hosted turn
after rollout and keep steady-state timing separate.

### Keep a second warmed session for overlapping hosted Sends

In six pairs across two hosted test Worlds on c2618ed0, the faster member
spent a median 65 ms accepting and claiming the turn. The slower member
spent 279 ms. The six SQL writes accounted for 35–65 and 243–283 ms
respectively. The slower World varied. The hosted counters do not identify
which statement waited.

On disposable PostgreSQL hold the warmed session idle with no competing
transaction. Alternate a cold connection and a second warmed connection
for a direct streaming Adventure Send with test providers. In six trials
per condition on d8970961bf2e the median turn insert fell from 51.2 to
5.3 ms. All six writes together fell from 60.5 to 11.3 ms. This isolates
a cold-session cost without claiming it explains the full hosted gap.

Warm and retain up to two reset turn sessions per hosted worker. This
costs at most one extra idle database connection and a second background
read-only warmup. History and catalog each retain one independent slot.
Every lease remains exclusive, with fresh authorization and transaction
boundaries. Overflow opens a connection without waiting. Close excess or
failed sessions and drain both retained sessions on shutdown.

Compare paired hosted Sends after rollout. Check first text, saved rows,
and context after a scene change, including a repeated follow-up where
the correct answer has changed. Track retrieval and citations separately.

### Reuse both World Jev sockets after concurrent Sends

On serving revision 3d709cff7c16, the slower acceptance and claim in
each of six pairs fell from a median 279 to 91 ms. In the five pairs
after the opening, one Jev request per pair took 61–77 ms from dispatch
to upload while its peer took 1.5–3.2 ms. The transport retained only
one idle socket when both calls completed.

Keep two idle connections in the hosted World transport with the same
30-second expiry. Active requests remain independent without a pool
concurrency limit. Each request still owns its SDK client, authorization,
context and outcome. Leave the separate opening runner unchanged.

Verify both socket identities across repeated simultaneous requests,
expiry, cookies, denial, cancellation and shutdown. Check dispatch to
upload on the same hosted pairs and measure first text and completion
separately. The library follow-up repeated a prior scene answer on both
previous revisions, so keep it in the comparison.

### Keep World Jev sockets through a short pause

Four matched anonymous probes from hosted Buddy used the existing Jev
gateway route. After 35 or 55 idle seconds, the 30-second pool reopened
its TCP and TLS connection every time. A longer-lived pool reused the
socket in all four pairs. Median dispatch-to-request-send saving was
87 ms. The probes measured transport and used no model inference.

Use a 60-second idle window for the hosted World pool. The separate
opening runner uses its existing 30-second window. Measure first text
and saved delivery separately on ordinary Sends that pause between turns.

### Release source reads during unrelated World activity

A synthetic Page read can cross a new Core source epoch while a background
publication affects a different World. The previous release guard rejected
the read even when the selected World and all admitted evidence were stable.
The same guard correctly rejected an overlapping withdrawal of selected
evidence.

Keep the existing fresh access check. If the epoch advanced, use Core's
bounded receipt proof to release the original read only when every intervening
change belongs to another World. A same-World change, missing receipt, or
unclassified operation still fails the check. A two-World PostgreSQL witness
preserves the selected bytes and original scope through the unrelated
publication and rejects the selected withdrawal.

### Reuse the Send session for saved reply delivery

The terminal reply opens another App connection after the answer commits.
In a hosted read-only process, alternating fresh and reused connections
on 18 saved test turns over three passes returned identical projections
in all 54 pairs. Median readback fell from 29.55 to 12.93 ms. Median
paired saving was 15.53 ms. This measures only the final read.

Use the existing turn session for that lookup with a fresh repeatable
read, read-only transaction. Keep the independent schema check, World
access, conversation match, source withdrawal check and compact answer
comparison. Outside the session or inside another transaction the normal
independent connection fallback still applies.

Verify recovery and withdrawal on disposable PostgreSQL. Check streamed
and reopened replies on hosted Adventure, including overlapping Sends.
Measure terminal delivery separately from first text, which precedes
the changed read. Browser impact remains unverified.

### Read document support on the existing Send connection

Three direct Page reads in a synthetic Adventure opening opened ten App
connections for current document support. Two alternating hosted read-only
replays each improved all six pairs by borrowing the World read transaction
factory. The second series reduced the median for the three reads from
340 to 186 ms with ten policy checks and six release checks in both arms.
This isolates direct reads, excluding the wider search and generation.

Keep each visibility, digest and recap floor query in its own transaction.
Use independent reads when a write is open. Preserve the standalone path
and leave reconciliation writes unchanged. Verify committed edits, hidden
and discarded sources, nested writes, and saved Page citations. Check the
effect on hosted first text and saved delivery separately after release.

### Direct reads followed by a final search

When one selection ends with direct record reads and an immediately
following lexical search, retain the two idle Core connections until
selection exit. Commit the direct observations and search grant before
searching. Each read must open fresh transactions and recheck current
access and withdrawal. Never retry a failed search or retain a decision.

In a hosted read-only comparison, both prompts used the same retained
Page revision with newly verified access. The original source epoch had
changed. Results matched across all 12 alternating pairs with four
release checks per run. Opens fell from four to two. The median paired
saving including teardown was 35 ms and nine pairs improved. This isolates
the reads. Verify the changed path on a hosted Send with saved citations.

### Browser timing in World conversation

For a locally sent reply, open Trace → Inspector → Browser reply timing.
Elapsed times start when the controller accepts the message. Delivery start
includes time waiting in the queue. The first nonblank preview and verified
completion measure browser receipt. Rendering samples text in the message
viewport on an animation frame before paint. A final-only response can
supply both render marks. These are browser observations, not server spans
or proof of physical display. Keep the tab and conversation visible during
comparisons. Treat absent observations as missing data.

Clocks belong to the local message, including a separate clock for a retry.
They stay out of saved history, recovery data and requests. Reloading the
conversation discards the measurements. Verify the five marks on a hosted
streaming Send and compare them with server traces before attributing delay.

### Search metadata after direct Page access

Two alternating hosted read-only experiments on a synthetic Page question
and follow-up reduced connection opens from five to two during search.
Each improved seven of eight pairs with identical results and two release
checks per search. Median search time went from 207 to 185 ms with broader
reuse and 346 to 179 ms with reuse limited to metadata. The baseline varied
substantially. These observations exclude generation and browser delivery.

Scope reuse to admitted sources and current Page passages during record
search. Keep transactions separate and verify that discarding a Page between
searches hides it immediately. Compare first text and saved delivery on the
same hosted question and follow-up after release.
