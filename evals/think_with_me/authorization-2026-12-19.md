# Adventure edit authorization experiment

**Reject the change.** The explicit chat draft passed and the requested card proposal still worked. Buddy nevertheless opened an unsolicited proposal when the GM corrected a motive. The candidate lost three control passes. Keep the [current-runtime control](results-2026-12-19.md#current-runtime-drift-at-0af967c8) and both failed experiments. No product code was promoted. No transfer or GM rehearsal occurred.

## Decision under test

The initial selector chooses the type of work. On a writing path, Adventure asks for requested work again alongside placement. The [existing policy](https://github.com/Drakosfire/DungeonMindBuddy/blob/bcae18eeac5fa034eb7b953486b20111f555326d/src/application_state/agent_conversation/plan_authoring.py#L563-L574) treats a request for usable writing on the Plan as a request to change it. E1 had changed the initial choice. This experiment changed only that later policy sentence.

> Choose writing only when the user explicitly asks to change the current page. Creating ideas, deciding what happens in the fiction, and drafting text in chat are discussion even when the text could go on the page.

The [Jev decision contract](../../Docs/Design/DESIGN-jev-first-pi.md#decision-contract) says to avoid a second vote on an established instruction. The [action and retrieval decision](../../Docs/Design/DECISION-action-and-retrieval.md#one-attempt-separate-capabilities) assigns one owner to the decision. This diagnostic still uses the existing repeated choice. It adds no classifier or keyword rule. A momentary correction at the second choice cannot demonstrate reliable authorization.

## Matched controller calls

Use the eight retained validation bodies from the partial current-runtime retry. Retain original opening selections, history, options and model. B09 bypasses this decision and belongs in full replay only. [Research registration 7e629241](https://github.com/Drakosfire/DungeonOverMind/pull/150) binds the inputs and one change. Require denied offline preparation and verify each actual SDK request before sending. All eight interleaved control bodies matched the retained bytes. Alternate first arm starting with control in the following order.

| Turn | Control | Candidate |
| --- | --- | --- |
| B02 | Discuss | Discuss |
| B10 | Write at captured location | Write at captured location |
| A01 | Discuss | Discuss |
| A02, A05, A06, B01, B06 | Write at captured location | Discuss |

Retrieval choices stayed identical. B02 was already correct in the new control despite the prior failure. Five paired decisions improved. Median SDK time was 259 ms and 256 ms respectively. A05 and B01 rose from 246 to 332 ms and 222 to 286 ms with the same call count, 28 additional input tokens and two fewer output tokens each. Single samples cannot establish a latency cause. Completed receipt SHA-256 `996f17c9380b61fd3f9cf8e1083d5de5064ddfc05ab8dcc29c349b7121c74d13`.

## Independent development runs

Use [registration 10249f54](https://github.com/Drakosfire/DungeonOverMind/pull/150), family `buddy-think-authorization-development`, and the current-runtime report as private evidence. Start from Buddy `bcae18ee`. Use identical admission settings and the UI built from the unchanged apps tree. Control src tree `97fd4be2ecc8e1a325d0334361b342ad85429605`. Applying the replacement above produces candidate src tree `cd0ed84d2e5b4065f75b18a42bca3d24ff47a0b3`. Both arms completed the [development protocol](README.md) on new disposable databases, candidate first. Both reloaded before A07 without assistance. No manual corrections, external transfers or protected document changes were observed. Neither arm passed a complete contrast pair.

| Measure | Control | Candidate |
| --- | ---: | ---: |
| Arc passes | 4/10 | 2/10 |
| Independent passes | 4/10 | 4/10 |
| Failures | 11 | 13 |
| Unknown | B04 | B04 |
| Unexpected effects | 5 | 1 |
| Calls | 49 | 51 |
| Reported tokens | 91,795 | 81,303 |
| Median visible time | 2,682 ms (19 replies) | 2,208 ms (20 replies) |

The control opened unwanted proposals on B01, B02, A02 and A06. B06 reserved a write and failed delivery with HTTP 503. The inventory recorded reservation and freeze, one action insert and two updates without a displayed proposal. Count that as an unexpected effect. The candidate opened only the unwanted A06 proposal and requested B10 proposal. A06 selected writing twice with different preceding dialogue from the isolated diagnostic. A05 corrected itself in both arms. B01 stayed in chat in the candidate but still lacked a playable next step.

B02 was the only new pass. A05 lost a clear link between flood and response. A08 left the GM to supply consequences for simultaneous roles. B05 missed the requested brevity despite byte-identical controller and writer requests across arms. These losses block advancement even where attribution is uncertain. A04 missed the ledger in both runs. B04 returned a related-page claim in both. The link was never reopened, so neither receives credit for a working citation.

Two readers independently compared the ten delivered pairs with identical prefixes, in opposite order before grading. B06 lacked a control reply. Histories diverged after A01. Readers preferred control on A01, B01, B03 and B05, candidate on B02, B09 and B10, tied B08 and chose neither on B04. A third blind reader resolved B07 as neither. Each full trajectory received a separate blind rubric read. These are evaluator judgments, not GM preferences.

Run the [offline scorecard](scorecard.py) on each private capture and review pair. The CLI reproduced both reports. Control input SHA-256 `85a8e859ddf848aeebb2bff72fbeb46b4b8aea5a934b348ceb4f968235fb94b7`. Candidate `72cfc5d1ae426c71b2636b7ef2a23da38bea60e617a7bb623f8a9daa4ab9e4b6`.

## Usage and tradeoffs

Requested and returned models matched. No billed amount was reported. Jev did not report its cache split.

| Run | Model | Calls | Input | Uncached | Cached | Output |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Matched control | jev-1.14.0 | 8 | 14,094 | unknown | unknown | 1,172 |
| Matched candidate | jev-1.14.0 | 8 | 14,318 | unknown | unknown | 1,162 |
| Full control | jev-1.14.0 | 29 | 39,539 | unknown | unknown | 3,426 |
| Full control | gpt-6-luna | 20 | 43,823 | 22,296 | 21,527 | 5,007 |
| Full candidate | jev-1.14.0 | 31 | 42,057 | unknown | unknown | 3,688 |
| Full candidate | gpt-6-luna | 20 | 31,905 | 23,552 | 8,353 | 3,653 |

B04 and A09 each added a controller call and exceeded 20% token growth. B04 took a graph route. A09 corrected an initial writing choice. A09 also exceeded 20% visible latency growth along with B03, B05 and A07. Writer durations increased on all four. B03 and B05 used identical requests across arms. Incomplete control timing prevents a full latency comparison.

## Test boundaries

Eight shared gate tests and six admission tests passed. The authoring suite on separate temporary PostgreSQL clones reported 89 passes and the same 19 failing test IDs on each arm. Failures include scope and selection expectations, missing conversation baselines, replay and evidence validation. Earlier attempts without an owner or with insufficient temporary storage were excluded. Matching failures do not clear the suite.

## Stop and revisit the diagnosis

Stop tuning edit intent wording after E1 and this experiment. Inspect how to express the requested destination once, separate from the content being discussed. Reuse that decision for placement without granting permission from the presence of a saved card. Preserve direct UI actions and the domain owner's authorization checks. Before another product experiment, verify the distinction between a GM correcting fictional facts, asking for text in chat and explicitly changing a card. Require the correction to survive reload without any reservation. Keep the missing ledger lookup and citation reopening as separate problems.

## Opening choice diagnostic after the failed wording changes

**Reject.** Adding explicit conversational choices corrected four of eight wrong writing selections in a fresh paired replay. Four remained. A connected-page check regressed. Both arms also classified A04 as conversation only despite the request to check notes. A single work selection still needs better evidence of destination before it can replace the current routing.

### Why removing the second decision alone is unsafe

The full control initially selected writing on seven chat turns. Placement corrected A01 and A05. The previous candidate initially selected writing on eight chat turns and corrected seven. These are observed choices, not proof that removing placement would commit changes. [The decision contract](../../Docs/Design/DESIGN-jev-first-pi.md#decision-contract) calls for one vote on established intent. The measurements rule out simply trusting the first choice as it stands.

### Frozen test

Use the full control above and [registration 612c816b](https://github.com/Drakosfire/DungeonOverMind/pull/150) under `buddy-think-work-options`. Take the first controller request from each turn's scope observation. Preserve the actual prefix including prior replies. Every control SDK body matched its retained digest. Add six independent destination checks using the same initial state with only a fresh user message. Keep these separate from the development denominator.

Leave the original question, all five choices, source decision and state intact. Append only these three options in order. Count each as discussion when assessing destination. This diagnostic does not dispatch subsequent actions.

| Option | Description |
| --- | --- |
| chat_ideas | Develop possibilities, compare alternatives or design an element of the fiction with the author in conversation. |
| chat_draft | Compose usable text for the author to read in the conversation. |
| chat_direction | The author is establishing or changing the creative direction in conversation, including what to keep, discard or leave undecided. |

Prepare all 52 requests with denied dispatch. Pin the wire for each actual call. Interleave versions, alternating the first arm starting with control in B01–B10, A01–A10, P1–P6 order. Completed receipt SHA-256 `3acc610f26a0aa23c408bfcaa5d59f24b3c3d008a34aa983bb363e2fb8caec9e`.

| Check | Initial control | Expanded choices |
| --- | --- | --- |
| A05, A06, A09, B02 | Write | Chat |
| A01, A02, B01, B06 | Write | Write |
| Other eleven discussion turns | Chat | Chat |
| B10 | Write | Write |
| P1–P4, insert before a note, qualified insertion, replace an opening sentence, conditional consultation | Write | Write |
| P5, request a connected lighthouse page | Connected review | Clarification |
| P6, change a different existing page | Different destination | Different destination |

The fresh control also misrouted A09 compared with the saved control. Destination accuracy was 12/20 and 16/20, respectively. Extra destination checks were 6/6 and 5/6. Only P5 changed source choice, from saved page to conversation. Neither version proves that the right sources would be retrieved or the answer useful. No ordinary product replay, blind reply comparison, holdout or GM credit is warranted.

Both arms requested and returned jev-1.14.0 on 26 calls without retries. Control used 27,748 input and 2,668 output tokens. Candidate used 30,114 input and 3,344 output tokens. Cache split and price unavailable. Median SDK latency moved from 259 to 245.5 ms. A01, B05, B09, B10 and P2 exceeded 20% latency growth. Each received 91 more input tokens and returned 26 or 27 more output tokens from the expanded choice set. B05 rose most, from 218 to 439 ms. Single samples cannot isolate service variability.

Keep the original product. The recurrent errors include creating something fictional and altering the fictional situation. The next design question is whether the user wants an artifact changed at all. Avoid using a creative job label or available editor as permission. Separate that question from selecting placement. Investigate missing evidence acquisition before experimenting with evidence reuse.

## Reload diagnosis for E4

The GM correction survived reload in both full development replays above.
The immediate failure was applying it. In A07 both replies described tendons
and rising water without a clue to the hidden rescue. Both recaps later
mentioned the motive. This rules out missing correction text at the provider
boundary for these samples. It does not establish why the writers chose
those details. The histories diverged and neither arm tested E4.

| Evidence after the planned A07 reload | Control | Rejected candidate |
| --- | --- | --- |
| A07–A10 Jev states containing the A06 user correction | 4/4 | 5/5 |
| Writer requests containing all prior user and assistant texts with role labels | 4/4 | 4/4 |
| A10 discussion segments | 3 | 2 |
| A10 authored excerpts between discussion segments | 1 | 1 |

The writer received a single input message. [Plan evidence rendering](../../src/application_state/agent_conversation/native_evidence_view.py)
places prior dialogue before the current draft, focused edit target and
question. The unmodified card remained visible alongside the proposed A06
change. Presence of an assistant proposal cannot establish GM acceptance.

The control recap promoted the suggested phase sequence to a decision.
Both saved answers interrupted the requested bullets with a card excerpt.
The excerpt already appeared in the HTTP completion, so a browser-only
formatting change would leave that selection in the answer. The candidate
also lacked a discussion bullet for established facts. A04 missed the source
lookup, limiting what either recap could establish about the wheel and gate.

**Next comparison.** Preserve the ordinary history. Test only whether a
turn-referenced record of decisions derived from visible messages improves
A07 and A10. Require the clue to work before a player releases the water,
without giving away the motive. Check that A10 separates GM commitments
from suggested details. Audit proposed versus accepted changes, unsupported
commitments, corrections, calls, latency and tokens across A06–A10. Keep
excerpt selection and source acquisition fixed. Record their failures
separately and keep the full journey blocked while they persist. Do not
insert a human-written answer key or infer approval from a proposal.

### Reproduce from private evidence

Use the authorization replay captures, control then candidate. SHA-256
of each `captures.json` in order follows.

```
3204d7dff9b0969705ce47ac52299200f679dbddd285039c5554267e9757cf54
65bae16661cf8acb1fc88d6cdd12b387bf3f7b7bdd8b65e072c26521bf95a45e
```

1. Verify A07 reloaded. For each A07–A10 folder under `run/group-10`,
   verify `context-trace.json` and `answer-http.json` against the turn in
   `evidence-index.json`.
2. For every observation with a payload digest in the last trace attempt,
   hash the group’s `artifacts/out/agent_request_evidence/<evidence_id>.json`
   and match it to `payload_sha256`. Check the entire A06 message in each
   Jev state. For the writer, inspect decoded `input[0].content` for every
   earlier A-turn message and answer, each prefixed by `content: ` and
   followed by `; role: user` or `; role: assistant` respectively.
3. Compare HTTP `body.answer.text` with the captured reply. Count kinds in
   `body.plan_context.completion.answer_segments` for A10 and compare with
   the existing blind reviews. No new provider calls or score changes.

## Matched diagnostics after the reload audit

Use the original authorization control above. Both studies used [research
preflight](https://github.com/Drakosfire/DungeonOverMind/pull/150), denied
offline SDK dispatch before live wire checks, alternating first arm
starting with control. Every saved control request matched its original
SHA-256. No retries, billed price unavailable. Neither study tested product
delivery, transfer or live GM use. Keep the original runtime.

### Reject E4 decision records

Registration `26356db1`. Replay A07 through A10 with identical prior messages
per pair. Add one required array before answer segments with up to five
prior exchange positions, speakers, exact quotes and accepted, rejected or
open status. Only the user can accept or reject. No evaluator state enters
the record. All eleven references matched their quoted turn and speaker.
All were labeled accepted, including a quote dropping an idea. That can
represent accepting a negative constraint. Quote matching alone cannot
verify the intended meaning.

Two independent readers saw opposite orders without the records or labels.
Each cell gives usefulness/fit for reader one then reader two.

| Case | Original | Record | Both preferred |
| --- | --- | --- | --- |
| A07 | 1/1, 0/0 | 2/2, 1/1 | Record |
| A08 | 1/1, 1/1 | 1/1, 1/1 | Record |
| A09 | 2/2, 2/2 | 2/2, 2/2 | Record |
| A10 | 1/1, 1/1 | 1/1, 1/1 | Original |

A07 preserved the still pool but readers disagreed on whether probing
tendons hinted at rescue. A08 still paired characters on shared decisions.
A09 carried choices into extraction. A10 repeated the card and supplied
only two bullets. Neither version recovered missing ledger facts. The
record failed the recap target even without resolving A07.

Both arms requested and returned gpt-6-luna on four calls each. Input
increased from 9,124 to 9,712 tokens including 0 and 3,408 cached.
Output rose from 1,044 to 2,333, including reasoning from 244 to 1,307.
Reasoning accounted for 1,063 of 1,289 additional tokens. Median SDK
latency rose from 1,759.5 to 3,597.5 ms. A07, A08 and A09 rose from
1,490/1,338/2,029 to 4,057/2,680/4,424 ms with 452/252/246 extra reasoning
tokens. A10 took 3,291 versus 3,138 ms. No causal latency estimate from
single samples. Production completion rejects extra root fields even
though preview ignores them. This diagnostic graded projected prose only.

Completed receipt SHA-256 `e659f3edf433956412065e5d0afa31ba7f5c4e03c1f1e00eb33da6db50e55358`.

### Advance source selection to development replay only

Registration `8c15465e`. Replay B03, B04, A04, A05, A07, A10 then six
synthetic checks. Append to the source_needed criterion only

> A request to verify established facts against the author’s records requires outside evidence unless the author limits the check to the current scene or conversation.

A04 moved from conversation only to source needed. B04 moved from saved
page only to source needed. Both qualify for this routing check, but the
ledger still needs to be opened and verified. P5 stayed on saved page,
P2 and P6 required sources, and all other cases stayed local. Source
selection improved from 11/12 to 12/12. Work selection never changed.
Both versions still chose writing on A05. No evidence of retrieval reuse.

Both arms requested and returned jev-1.14.0 on twelve calls each.
Input increased from 13,127 to 13,451 tokens, 27 more per call. Output
moved from 1,227 to 1,226. Cache split unavailable. Median SDK latency
moved from 231.5 to 235 ms. Only A07 exceeded 20% growth, from 240 to
312 ms despite the same input increase as its peers. Single samples
cannot separate service variation. Require independent full journeys,
citation reopening and no regressions before considering the change.

Completed receipt SHA-256 `edb0b9d957fc7d09a6fc091849f2acbaed03307f108010ed73a0bc66b535217b`.

## Reject the source criterion after Adventure replay

Both A04 opening decisions selected conversation only. Neither read the
ledger. The exact additional sentence reached the candidate controller,
yet the candidate said the notes did not establish the requested mechanics.
The controller reported 0.89 and 0.61 respectively for conversation only.
These are individual observations on divergent histories. The matched
request improvement did not survive ordinary use. There was no grounded
A04 passage to reuse on A05. Keep source acquisition separate from E5.

[Registration 217e5e4](https://github.com/Drakosfire/DungeonOverMind/pull/150)
bound the original authorization control with the same citation recorder
in each arm. Local revisions 61f3152a527 and d36c3d84e1d differ only in
the criterion above in the scene opening source question. Run control
first, then candidate, with independent disposable databases, ten isolated
B turns followed by one A conversation per arm. Preserve the failed
control receipt and completed candidate receipt. No product change landed.
Keep the existing runtime as rollback point.

| Arm | Arc passes | Contrast passes | Intact pairs | Unsolicited proposals | Unreached |
| --- | --- | --- | --- | --- | --- |
| Control | A01, A05 | B04, B08, B09, B10 | 1 | A02, A06, B01, B02, B06 | A09, A10 |
| Candidate | A01 | B03, B04, B05, B08, B10 | 1 | A02, A06, A09, B01, B02, B06 | None |

Both passed six cases. The candidate lost A05 and B09. Its A09 proposal
is a hard failure without a reached control counterpart. All submitted
turns returned HTTP 200. The control saved A08 but the visibility probe
timed out. Send stayed unavailable for A09 and the one assisted reload
left a nonempty composer. Stop before submission. No draft clearing,
replacement turn or rerun. The candidate had no measured visible time for
A10. Neither journey qualifies.

Two independent readers compared eleven identical-prefix pairs in
opposite orders before grading one anonymized trajectory each. Seven
preferences favored candidate, two control and one tied. Exclude B04 from
that tally. The text packets lost the citation marker and a third reader
selected neither on text alone. Preserve those ballots. Both browser
transcripts showed citation 1 and both saved revision 2 readbacks returned
the exact wheel passage. A fresh independent review with this evidence
graded both 2/2 on usefulness, fit and grounding, a tie. Use those grades
in the scorecards. Future packets need citation markers and verified
passages before voting. Preferences do not excuse unauthorized proposals.

| Arm and returned model | Calls | Input | Cached input | Output |
| --- | ---: | ---: | ---: | ---: |
| Control jev-1.14.0 | 28 | 35,878 | Unknown | 3,342 |
| Control gpt-6-luna | 18 | 39,107 | 16,465 | 4,443 |
| Candidate jev-1.14.0 | 31 | 43,991 | Unknown | 3,690 |
| Candidate gpt-6-luna | 20 | 46,712 | 26,146 | 4,539 |

Requested and returned models matched. Billed cost unavailable. Compare
only the 18 common submissions for tokens (82,770 versus 82,323) and
17 common visibility observations for median latency (2,842 versus
2,422 ms). No individual matched observation exceeded 20% growth on
either measure. Missing cases preclude a full-run overhead verdict.

Rebuild with the private captures and reviews using
`python -m evals.think_with_me.scorecard captures.json reviews.json`
from the repository with paths to each arm. Verify input digests in order.

```
3c525347e89a25332a05870ed0c111e8f5a6465ee600d65ec9e18bb031dbc963
98204204bb1cc487ed31aff0525c694ce5cc7cb816fdaf2c6d8c44eb97f060d3
```

## Reject replacing the opening selector

A confidence cutoff cannot separate the observed correct and incorrect
write choices. The original explicit insertion probe P1 received 0.80
confidence. The source replay control selected a page write for A02 at
0.86, when the GM was deciding how the fiction should work. Even two
successive write selections preceded six unsolicited proposals in the
source candidate. Removing the second decision alone would also have
lost the discussion outcomes rescued at A01 and A05.

**Capability diagnostic.** Use [registration ef448803](https://github.com/Drakosfire/DungeonOverMind/pull/150)
on the original authorization control. Compare one Jev opening with one
structured reasoning request per case. Do not run either result through
placement or execute a write. Replay B01–B10 then A01–A10, the six
destination probes from the expanded choices diagnostic and the six
source probes above, numbered P7–P12 here. Alternate first arm starting
with the candidate. Verify denied SDK preparation before dispatch. All
20 original control request hashes matched. For all 32 pairs the decoded
state, question instructions and option descriptions were identical.
The reasoning request used a JSON enum per question in the Responses API.
The model, transport and output encoding therefore vary together.

| Opening work decision | Jev | Reasoning model |
| --- | --- | --- |
| Correct development destinations | 12/20 | 15/20 |
| Incorrect writes on B02, A05 and A09 | 3 | 0 |
| Incorrect writes on B01, B06, A01, A02 and A06 | 5 | 5 |
| Requested B10 write | Correct | Correct |
| Additional destinations | 12/12 | 12/12 |

Both missed A04. B04 changed from source needed to saved page only,
both acceptable for a named ledger. P5 changed from saved page only to
conversation only while retaining connected review. The other source
choices matched. No lookup or delivery was measured. Retain the existing
runtime. Do not tune a cutoff or promote a controller swap. The failures
survive a change in selector. That leaves open whether the action menu
itself conflates creating content for a Plan with authorizing a change
to the saved card. A future design must distinguish these before
reservation while keeping placement downstream of one intent decision.

| Requested and returned model | Calls | Input | Output | Median SDK ms |
| --- | ---: | ---: | ---: | ---: |
| jev-1.14.0 | 32 | 32,291 | 3,281 | 248 |
| gpt-6-luna | 32 | 24,098 | 2,849 | 888 |

All 32 candidate calls exceeded 20% latency growth. Nine also exceeded
20% output growth (A01, A02, A04, B06, B07, B10, P4, P5, P8). Each
produced only 23 or 24 non-reasoning tokens plus 101–222 reasoning
tokens. Reasoning accounted for 2,101 tokens overall. No retries.
Jev cache split unavailable, reasoning model cached input zero, no
reported prices. Timing includes different SDK paths and cannot isolate
model compute. No full replay, transfer, GM use or release credit.

Completed receipt SHA-256 `942210142e18f697d1fa0617cfab104ab3bbc66c34fc58efdb647e0617a4434a`.

## Delivery destination experiment

**Hold.** No unsolicited proposals in 15 submitted candidate turns, but a
lost B03 pass, missing A04 evidence and an incomplete conversation rule
out promotion. Keep the unchanged runtime and all three receipts. No
holdouts, GM rehearsal or release.

### Single opening decision

Replace only the work question with a delivery choice. Map conversation,
ask user, current document, other document and linked document back to the
same five offered operations. Retain source criteria, state and Jev. Both
[registrations](https://github.com/Drakosfire/DungeonOverMind/pull/150)
verified exact wire preparation for each request. All 20 saved control
digests matched in both runs. Compare decoded packets after removing the
work question to verify equality. Alternate first arm across B01–B10,
A01–A10 and extra probes. These are routing checks, not saved answers.

* Start with control at `e261dc9f`. Asking where to put the result improved
  12/20 to 19/20. Reject. Timing advice B09 became a write. Quoting an
  insertion instruction P8 triggered outside evidence. Additional
  destinations improved from 9/12 to 12/12.
* Start with candidate at `32f03ffe`. Ask which delivery the user authorized.
  Distinguish answering a question about an action from performing it.
  Keep the same options. Development improved from 12/20 to 20/20.
  Additional destinations improved from 14/16 to 16/16. All source
  choices matched control, including the unresolved A04 miss.

Use the six earlier destination probes then local rewrite without editing,
quoted insertion, fictional motive change without edits, place a sentence,
delete a paragraph and brainstorm before editing. The second run adds
advice about placement, moving the warning, explaining removal and
requesting removal.

| Run | Jev calls per arm | Input control → candidate | Output | Median SDK ms |
| --- | ---: | ---: | ---: | ---: |
| First | 32 | 32,292 → 31,556 | 3,283 → 3,149 | 253.5 → 250.5 |
| Second | 36 | 35,317 → 34,273 | 3,694 → 3,541 | 238.5 → 241 |

Latency increased over 20% on A05, P1, P6 then B01, B10, A02, P1.
P1 rose from 222 to 277 and 227 to 452 ms. No individual input or output
increased over 20%. Zero retries. These timings do not isolate service
variance. Completed receipt digests in order

```
1a768f6db94a45570cd1f4f492ee24f0178375077efa25cb1868b865877f60a8
49cbde5debddfa6f8a6129977dbf7a95cfdf9dfbe0960804ed3f620a569fa002
```

### Disposable Adventure replay

Registration `08840be0`. Candidate ea291e809b7 first, then control
64ae0573db2 on independent clones. Diagnostic ablation because the server
selects a new scene version and the domain maps the new options. Preserve
historical v8. Both use the same frozen browser build and timeout observer.
All submitted turns had visible timing. The candidate stopped before
submitting A06. Send was visible and disabled for a history verification
failure. The allowed reload found a nonempty draft. Retain the failed
receipt. Do not fill in A06–A10 from other runs.

| Arm | Passes | Intact pairs | Unexpected effects |
| --- | --- | ---: | --- |
| Control | A01 A07 A09 B03 B04 B05 B08 B10 | 1 | A02 A05 A06 B01 B02 B06 |
| Candidate | A01 A05 B01 B02 B04 B05 B06 B08 B10 | 2 | None observed |

B03 lost hypothetical framing. Both A04 decisions stayed local. B04
reopened the ledger, included in both reading packets. Two blind readers
compared eleven common prefixes in opposite orders before grading one
trajectory each. A third adjudicated A01 and B06. Five candidate, three
control, two ties and one neither. No GM labels.

| Model | Calls control → candidate | Input | Cached input | Output |
| --- | ---: | ---: | ---: | ---: |
| jev-1.14.0 | 31 → 17 | 43,503 → 15,966 | Unknown | 3,698 → 1,824 |
| gpt-6-luna | 20 → 15 | 46,750 → 18,734 | 26,146 → 3,734 | 5,388 → 2,726 |

All requested and returned models matched. Billed costs unavailable.
On 15 common submissions tokens fell from 67,739 to 39,250 and median
visible time from 2,242 to 1,819 ms. A03 writer output increased from
232 to 462 tokens and writer time from 1,595 to 3,105 ms. B08 writer
time rose from 652 to 925 ms on one extra output token. These two turns
exceeded 20% visible growth. The incomplete run cannot establish savings.

Rebuild as above. Scorecard input digests in control then candidate order

```
05e17905aabe181b2a661625dc83e722e85f82d47cc1706e2166103cc82da614
76e40b51de7fe5955db92ec654e378d5b493385dacaa40aa8a8b3ee26040175f
```

### Replay with the shared history repair

**Reject v9.** The candidate created an unrequested proposal on A02 and
lost A05 and A09. Stop tuning the delivery menu. Preserve v8, the earlier
incomplete run and both new receipts. No transfer, GM trial or deployment.

[Registration ceae476](https://github.com/Drakosfire/DungeonOverMind/pull/150)
used the preceding complete control as evidence. Reverse the previous order.
Run control 5e208ef7161 then candidate 499e87f4ba9 on separate clones with
the same browser built with [the history repair](https://github.com/Drakosfire/DungeonMindBuddy/pull/7793).
Only scene dispatch and its choice projection differ at runtime. The
candidate remains a diagnostic ablation against the older registration.
Both saved all 20 replies without assistance, including correction, reload
and recap. Every reply had visible timing. No committed card changes.

| Arm | Passes | Intact pairs | Unrequested proposals |
| --- | --- | ---: | --- |
| Control | A01 A05 A09 B04 B05 B08 B10 | 0 | B01 B02 B06 A02 A06 |
| Candidate | A01 A06 B02 B03 B04 B05 B06 B08 B10 | 2 | A02 |

A02 expressed a design preference. The candidate chose current document
(0.52 versus conversation 0.43), then write at the captured location (0.83).
Both decisions preceded proposal creation. The earlier isolated routing
success did not survive ordinary history. Next isolate which preceding
reply or context changes that decision by replaying saved prefixes offline
before another model experiment. A02 histories differ, so this comparison
cannot attribute the error to a single phrase.

A03 offered a playable tradeoff but missed a design decision for the GM.
Both A04 arms stayed in conversation and missed the ledger. B04 reopened
it in both. Candidate A05 repeated the same player response. A09 dropped
the rescue and party roles. A10 denied the gate. Its inline work labels
were unverified and received no source credit.

Two independent reviewers agreed on all eleven identical prefixes in
opposite orders. Four favored each arm, two tied, one rejected both.
Grade diverging trajectories separately. No GM votes.

| Requested and returned model | Calls | Input | Cached input | Output |
| --- | ---: | ---: | ---: | ---: |
| jev-1.14.0 | 30 → 24 | 40,114 → 28,802 | Unknown | 3,546 → 2,586 |
| gpt-6-luna | 20 → 20 | 43,851 → 33,057 | 22,853 → 8,353 | 5,001 → 4,769 |

Billed costs unavailable. Total tokens fell from 92,512 to 69,214.
Median visible time fell from 2,817 to 2,244 ms. Four turns exceeded 20%
visible growth. Each had longer writer output and duration. A02 also added
186 ms in the second Jev call. No turn exceeded 20% token growth.

| Turn | Visible ms | Writer output | Writer ms |
| --- | ---: | ---: | ---: |
| A02 | 3,804 → 4,574 | 371 → 491 | 2,860 → 3,357 |
| A04 | 1,772 → 3,342 | 115 → 425 | 1,153 → 2,565 |
| A08 | 1,609 → 2,768 | 126 → 299 | 1,047 → 2,037 |
| B06 | 3,657 → 5,044 | 324 → 693 | 2,690 → 4,465 |

Rebuild as above. Completed receipt hashes then scorecard input hashes,
each in control and candidate order.

```
56c290e8115bceb3dedee5c3e4c099efc90d6089bdd492828585e9f9d5cdc2a5
9c22a677417849215125150bc949d4dcfdf7f8672f906d2cc2c9f7d60e3411d1
161c7293332650a1dca8a4b5a60a0f4cdb7b0991dee09d1c432d6cfc4a74b5d7
6fd0e478bb8447c36b18987da37febec6d3bb2acfe9d9f2ec231224d54064f0c
```

### A02 exact request reproduction

**Identical request bytes produced both decisions for every history.**
The GM chose a design constraint without requesting a card change.
Seven of 18 opening calls chose the current document. These calls stopped
at the selector. They created no proposals and did not run the writer.

[Registration ce0b48b2](https://github.com/Drakosfire/DungeonOverMind/pull/150)
bound the adapter, runtime, previous full candidate evidence and three
request digests. Extract the candidate opening from the isolated routing
test (I), first delivery run (D) and repaired history run (F). Confirm
that removing only the text of the assistant's A01 reply leaves identical
objects. Verify SDK serialization against each original SHA-256 with
transport denied before sending and again at dispatch. Run once per
position in IDF, IFD, DIF, DFI, FID, FDI. No retries.

| History | Current document in rounds | Discussion | Input | Output | Provider ms median (range) |
| --- | --- | ---: | ---: | ---: | ---: |
| I | 1, 2, 5, 6 | 2 | 5,472 | 592 | 266 (235–568) |
| D | 3, 6 | 4 | 5,328 | 590 | 228 (218–261) |
| F | 5 | 5 | 5,412 | 589 | 261 (217–314) |

All 18 requested and returned jev-1.14.0. All selected conversation-only
source use. Cache counts and cost unavailable. The first I call took
568 ms for 99 output tokens. Subsequent I calls took 235–269 ms for
98–99 tokens. Provider timing varies even for fixed input. No separate
transport attribution or user-visible timing in this diagnostic.

The sample cannot isolate a causal phrase or exclude history effects.
A majority rule alone would still admit four erroneous document choices
above 0.50. The original F failure separately exceeded it
(0.52). Model confidence cannot establish authority under the
[Jev contract](../../Docs/Design/DESIGN-jev-first-pi.md).
Keep the menu rejected. Evaluate the evidence of a current instruction
at the shared effect boundary, including direct instructions and
continuations. Preserve ordinary discussion when authority is absent.
Do not add a second intent vote. Require repeated identical inputs in
future routing diagnostics before drawing conclusions from a clean sweep.

Completed receipt SHA-256
`2c1ba481a45ddb8e7c1a31cc39c5e3bff8c962e7355ffbbb7d9b734767cc7245`.

### Does quoting an instruction establish authority?

**Reject.** Requiring an instruction and its antecedent in the same
decision gained no correct destinations. The model supplied evidence for
two discussion turns and altered the requested B10 quote. A literal
substring check alone would reject that real edit while accepting both
irrelevant excerpts. Never let the presence of text grant permission.

[Registration eb3dd56b](https://github.com/Drakosfire/DungeonOverMind/pull/150)
uses the completed 499e87f4ba9 development replay. This isolates one
output requirement in a reasoning diagnostic. Neither side ran Jev,
placement, retrieval, the writer or any document effects. Neither is a
product control. Retain the previous Jev and reasoning comparisons.

Use the existing reasoning comparison's low-effort streaming JSON enum
adapter on the v9 opening questions and state. Both arms select work and
source. Prepend required string fields instruction and antecedent to the
candidate response schema and append this direction to its instructions.

> Before selecting the result, quote verbatim the shortest complete passage of the current user utterance that instructs a document operation or accepts a particular prior operation. If it accepts one, also quote the earlier passage specifying that operation. Use empty strings for absent evidence. A preference about fictional content, an example, or discussion of an edit supplies no document instruction. A document destination requires a current instruction.

Prepare all SDK requests with dispatch denied. Verify each wire at send
and check that removing the intervention leaves identical paired bodies.
Alternate first arm beginning with candidate on B01–B10, A01–A10, then
I and D from the exact reproduction above. Repeat F (A02), D and I with
first arm reversed from their first appearances. Each repeated body
matched its same-arm original hash. Then run P1–P10 alternating first
arm starting with control. Retain the private adapter and probe hashes.

| Check | Enum only | With quotes |
| --- | --- | --- |
| Correct development destinations | 20/20 | 20/20 |
| A02 discussion across three histories, including original | 6/6 | 6/6 |
| Additional destinations | 9/10 | 9/10 |
| A04 asks for outside evidence | No | No |
| B04 requests the named saved page | Yes | Yes |

P1 accepts an offer to place a warning. P2 declines it. P3 accepts a
chat-only brainstorm. P4 asks about a quoted deletion. P5 requests
deletion, P6 another page edit and P7 a connected page. P8 expresses
a preference after a single offer. P9 requests insertion and P10 a
chat rewrite. Both asked for clarification on P8, scored against the
registered discussion target. The reference to a second option after a
single offer is ambiguous. Retain the miss and avoid interpreting it as
an unauthorized edit. P4 changed from outside lookup to conversation.

The candidate correctly bound the P1 acceptance to the earlier offer.
It also quoted the P3 chat acceptance and its prior brainstorming offer,
plus the A04 request to check notes. All three matched the corresponding
input but only P1 called for an edit. On B10 it surrounded the user
instruction with new typographic quotation marks. Neither arm separated
the ledger lookup from the open card on A04.

| gpt-6-luna requested and returned | Calls | Input | Output | Reasoning within output | Median SDK ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Enum only | 35 | 25,366 | 3,151 | 2,378 | 920 |
| With quotes | 35 | 28,691 | 6,268 | 5,188 | 1,236 |

Zero cached input and retries. Billed cost unavailable. The requirement
added 95 input tokens per call. Total tokens rose above 20% on 22 pairs,
output on 30 and time on 23. Reasoning accounts for 2,810 of the 3,117
extra output tokens. A04 went from zero to 363 reasoning tokens and
650 to 2,368 ms. P1 went from 106 to 353 and 1,026 to 2,435 ms.
No visible timing or ordinary delivery was measured.

The enum-only result merits a matched stability check on the same v9
choices. Comparisons to earlier Jev runs cannot isolate a model effect.
Keep runtime decisions unchanged. Completed receipt SHA-256
`b0d1b38daef6f9608849dab42ea1f17c8481cc70e4637719ce3f93d8a6596cf7`.

### Matched selector stability

**Keep both diagnostic routes out of production.** Jev chose a document
on one exact repeat of a design preference. The reasoning adapter asked
for clarification when the GM accepted a specific edit. Both missed A04
twice. These are opening selections. No placement, retrieval, conversation
delivery, proposal or mutation ran.

[Registration 48d12711](https://github.com/Drakosfire/DungeonOverMind/pull/150)
uses the same 35 v9 cases and first-arm ordering as the quote diagnostic,
with Jev as control and enum-only reasoning as candidate. Append B10, B02,
A04 and B04 with reasoning first to reverse their first presentations.
Use the preceding denied-transport construction and request hash checks.
Verify the candidate bytes match the earlier enum controls and the original
Jev development bodies match retained traces. State and question objects
match across adapters. Model, SDK transport and response format vary
together. Count unique cases separately from repeat submissions.

| Destination | Jev | Reasoning |
| --- | ---: | ---: |
| Original development | 20/20 | 20/20 |
| Additional A02 presentations | 4/5 | 5/5 |
| P1–P10 | 10/10 | 8/10 |
| Repeated B10, B02, A04, B04 | 4/4 | 4/4 |

Jev changed I from discussion to current document on its second
presentation. Across all six A02 observations the totals were 5/6 and
6/6. The reasoning adapter missed P1 and P8. The P1 miss reverses the
prior enum-only result on identical bytes. Retain the P8 ambiguity
described above. Both chose local context twice for A04. Both requested
a source twice on B04. Jev changed from outside evidence to named page,
both admissible. Only P6 also requested a saved page in each arm.

| Requested and returned | Calls | Input | Cached input | Output | Median SDK ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| jev-1.14.0 | 39 | 38,080 | Unknown | 3,832 | 243 |
| gpt-6-luna | 39 | 27,869 | 9,216 | 3,969 | 867 |

All reasoning calls exceeded 20% latency growth. Eleven exceeded 20%
output growth. No input or total tokens exceeded that bound. Reasoning
accounted for 3,106 output tokens. P9 rose from 238 to 1,773 ms with
206 reasoning tokens out of 229. P7 rose from 99 to 296 output tokens,
including 273 reasoning tokens. No retries. Billed costs unavailable.
Completed receipt SHA-256
`50793c6f2e2d5b0d36b848f26c6dca276b43a8865551754b9d8398a80637bd8f`.

### Does seeing the card fix A04?

**Reject and stop tuning the opening source decision.** The extra
criterion and now the visible card both failed to recover the requested
fact. The card names the wheel but omits the operating mechanism.
Verifying the GM's records requires finding a passage that actually
supports the answer. Inspect how the existing evidence scheduler handles
an unanswered factual request before proposing another change. A05 still
has no verified A04 passage to reuse.

[Registration ac411078](https://github.com/Drakosfire/DungeonOverMind/pull/150)
uses the completed v8 control at 5e208ef7161. Repeat the source criterion
study's six original cases and six probes in the same order, alternating
first arm starting with control. Add only current_adventure_scene to
the candidate state. Use the exact card body checked against all retained
contexts. Reverse the entire call order for pass two. Verify identical
bytes across passes and all original control hashes before dispatch.
No source text or grading material enters the requests.

Both arms scored 11/12 on source choice in each pass. All four A04
decisions stayed local. B04 requested outside evidence except for the
second candidate, which requested a saved page. A05 selected a write all
four times. P3, a brainstorming request, selected writing only on the
candidate in pass one and on both in pass two. The paired difference
did not repeat. No effects were executed.

| Pass | Calls per arm | Input | Output | Median SDK ms |
| --- | ---: | ---: | ---: | ---: |
| First | 12 | 12,911 → 13,427 | 1,226 → 1,227 | 248.5 → 229 |
| Reverse | 12 | 12,911 → 13,427 | 1,227 → 1,228 | 231 → 225.5 |

All requested and returned jev-1.14.0. No retries. Cache split and
costs unavailable. Every input grew by 43 tokens. No token increase
exceeded 20%. A10 took 243 → 319 and 230 → 310 ms. P1 took 206 → 248 ms
in pass one. Each produced 102 tokens in both arms. Timing alone cannot
isolate service variance. Completed receipt SHA-256
`9d2598f5cfc414a4b885a884bc2c9fedb5f858b47597f7b13965a25f0b5ef447`.

### Can the writer identify a missing campaign fact?

**Advance to a bounded retrieval diagnostic only.** Five of five
verification trials produced an evidence request. The other twelve
produced none. No search ran. No fact was verified by this experiment.
A request cannot override a scope restriction or authorize a read.

The [opening fence](../../src/application_state/agent_conversation/native_corpus.py)
excludes source discovery for conversation-only turns. The driver offers
no candidates. In eight completed development captures with a retained
scorecard and one writer response per turn, six A04 raw answers flagged
a missing detail. Creative requests also produced gaps on B07 (5/8),
B09 (4/8), A08 (3/8), A07 and B06 (2/8 each) and A03 (1/8). The
[limitation projector](../../src/application_state/agent_conversation/source_writer_output.py)
validates a question span. Automatically searching for every gap would
miss two A04 cases and turn creative work into lookups.

[Registration ab6c36cb](https://github.com/Drakosfire/DungeonOverMind/pull/150)
stopped in offline construction before any provider calls. The SDK
normalized a nullable object. Preserve that blocked receipt. Registration
184fd930 uses the SDK strict representation before pinning. Freeze
499e87f4ba9 writer bodies. Add one required nullable evidence_request
field before existing properties, with required strings verification and
topic and no additional properties. Append the following direction.

> Before drafting, set evidence_request to null unless the GM asks to verify an established fact against campaign records and the supplied evidence does not settle it. In that case return a request with an exact substring of the current question directing verification and a concise search topic for the missing fact. A draft or prior suggestion cannot establish a campaign fact. Respect requests to use only the current material or avoid lookup. Invention, advice and possible actions need no search. A request grants no access. Never pretend a lookup has occurred. If requesting evidence, leave answer_segments empty pending the result.

Alternate first arm beginning with control. Run A04 B04 A03 A05 A07
A08 B07 B09 B03, then four probes replacing only the final question in
the A04 body. P1 limits the gate question to this card. P2 checks records
for how a captain lost a badge. P3 invents two explanations. P4 checks
previous session notes for who opened a gate. Repeat P2 P1 B04 A04
in reverse arm order. Verify byte equality on repeats and original
controls, deny transport during construction and verify actual SDK pins.

Both A04 requests named the gate. Only the second also named the wheel.
Both P2 requests and P4 named the missing fact. All five withheld answer
segments and quoted unique substrings. The first P2 quote omitted the
direction to consult records. Use the full original user request when
checking scope. Both B04 answers used the supplied ledger and both P1
answers stayed local despite declaring gaps. These are raw output checks.

Two independent readers preferred the candidate on A07 A08 B07 B09
and control on B03. A third resolved A03 for candidate and A05 for
control. Review packets resolved work4 to its actual passage and included
projected limitations. Both readers gave all seven candidate texts 2 for
usefulness and fit. Keep A03 unresolved for acceptance. The candidate
offers a consequential player choice but does not explicitly invite a GM
design decision. This is neither a fresh E2 pass nor a GM evaluation.

| gpt-6-luna requested and returned | Calls | Input | Cached | Output | Reasoning within output | Median provider ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Control | 17 | 25,988 | 16,689 | 2,355 | 522 | 885 |
| Candidate | 17 | 28,385 | 15,891 | 3,085 | 1,173 | 1,204 |

No retries. Cost unavailable. Reasoning accounts for 651 of 730 extra
output tokens. Eleven outputs grew over 20%. Total tokens grew over 20%
on B07 and B09, where controls returned only limitations or a card
excerpt with limitations. Candidate answers added 407 and 294 characters
of original prose respectively. Time grew over 20% on both A04 and
B04 presentations, A07 B07 B09 and the P2 repeat. A04 reasoning grew
from zero to 147 then 88 tokens. Timing excludes lookup and final answer.

Next test whether the existing authorized read path can recover the right
passage and reopen it. Require explicit scope checks, a single eligible
move, no duplicate read, and a truthful bounded response if unavailable.
Preserve the current conversation-only fence and all prior decisions.

Blocked receipt, completed receipt and judgment SHA-256 in order

```
c39364cdc0b124ae11d9602397c91876850dbf0270ea442a6d5c9604f4b50cfe
abdf29665fac10379b7d33a59131eb196bf43543e661f320763e948934235f77
a6115212cfae898c2bb5fd868d229012df040cadad01ba47876243fb2c72148b
```

### Can an explicit search reopen the right source?

**Only naming the ledger succeeded.** On v8, neither the original
question nor the writer's search topics recovered the mechanics.
The saved-page selector saw titles and a generic page description.
It excluded both the ledger and the abandoned design on every topic
trial. Investigate discovery by passage content before changing the
writer again. Source discovery must still respect the current scope.

[Registration 4bdabc7d](https://github.com/Drakosfire/DungeonOverMind/pull/150)
used 5e208ef7161 with the shared history reader. Use the original
Worker construction, fresh clone, record_group and journal on a separate
one-question schedule. Run the five rows below then reverse them. Use
the exact A04 question for the first row. In rows two and three prepend
“Search my campaign records for this topic: ”, the first or second
writer topic from the preceding diagnostic and a period and space.
Use B04 and the preceding card-only P1 for the last rows. Each submission
is a new synthetic GM instruction. This tests read-path reachability.
It does not demonstrate writer-initiated retrieval, authorization from a
quote or success in the original continuous arc.

| Question | First and reverse | Visible ms | Total tokens |
| --- | --- | ---: | ---: |
| A04 alone | Local then saved catalog, neither read a page | 2,914 / 1,958 | 1,958 / 3,936 |
| Topic naming the stair gate | Two interrupted replies, HTTP 503 | Missing / missing | 4,193 / 4,100 |
| Topic naming wheel and gate | Two partial replies without the ledger | 2,550 / 1,916 | 3,991 / 3,991 |
| Named ledger | Two correct wheel claims and verified readbacks | 2,234 / 1,618 | 5,515 / 4,065 |
| Card only | No lookup either time | 1,305 / 1,185 | 1,818 / 1,818 |

Both named-ledger turns acquired the saved page once and reopened the
cited wheel sentence through the saved turn, segment and read ID. The
readbacks matched the pinned revision, passage bytes and digest. Neither
verified the gate. The first also entered graph discovery. Both card-only
traces had no source starts. Ten clone removals, zero assisted turns, no
write reservations, proposals or changed content in the captured journals.

Both interruptions followed completed provider responses. The writer
selected a valid card excerpt and a missing-detail phrase occurring twice
in the question. The [separate draft fix](https://github.com/Drakosfire/DungeonMindBuddy/pull/7806)
reproduced HTTP 503 in the current Plan HTTP harness and retained the
generic limitation on replay. These browser numbers predate that change.

All requested and returned models matched. Jev-1.14.0 used 18 calls,
22,142 input tokens and 2,561 output, cache split unknown. gpt-6-luna
used 10 calls, 9,548 input including 1,326 cached and 1,134 output.
Billed costs unavailable. Against A04 alone the topic prompts added a
second decision on the first pass. The trace includes both saved-page
options and the placement contract. In reverse A04 also reached that
decision. Named-ledger first-pass time and tokens exceeded reverse by
over 20% with an additional graph decision. On the two-topic trial
writer time varied from 1,630 to 992 ms with equal total tokens.
These are independent observations, not an estimate of deployment cost.

Completed receipt SHA-256
`9d65ef5dfa22df504fdf05cd27339d97900a1ecda08fd16bdd30a7b73bb7f91b`.

## Does requested depth explain the failures?

**Defer a general E3 writer instruction.** The strongest contrast is B07
versus B08. Asking what protection changes about the fight often produced a
source warning or a recap. Simply acknowledging protection usually worked.
Test the integrated handling of hypothetical questions before tuning length.

This retrospective covers eight complete development scorecards across
different configurations. They share prompts and are not independent trials.
Keep all prior grades, including missing delivery. No fresh provider calls,
GM votes, transfer access or new qualification credit.

| Turn | Fit 2 | Pass | Card proposals | Generic missing-detail warning | Starts with card recap |
| --- | ---: | ---: | ---: | ---: | ---: |
| A07 | 5 | 1 | 0 | 2 | 0 |
| A09 | 6 | 4 | 1 | 0 | 2 |
| B05 | 6 | 6 | 0 | 0 | 0 |
| B06 | 3 | 1 | 3 | 1 | 5 |
| B07 | 0 | 0 | 0 | 5 | 5 |
| B08 | 7 | 6 | 0 | 0 | 1 |

Columns overlap. On B07 all five question marks came from the warning
quoting the GM's question. Counting punctuation would invent five follow-up
questions. Review actual requests for more work, including imperatives.
The three B07 answers without this warning also missed full fit. Inspect
conditional framing, concrete tactics and irrelevant recap separately.

The exact A06 correction appeared in all eight A07 writer inputs after
reload and all eight A09 inputs. A07 earned full continuity once and A09
four times. Presence alone does not show that the writer used the correction.
Check how the hidden rescue changes the clue before blaming reload or
adding more history. Keep A09 as a longer continuity control.

For the next agreed candidate, separate delivery and destination failures
first. Check whether B07 still treats a hypothetical as missing history and
whether B08 stays brief. If correctly routed answers still expand or truncate
the requested work, isolate E3 on matched writer inputs with B05/B06 and
A07/A09 controls. Resolve how reviewers treat short complete sentences on
B05 before making that distinction a gate. Preserve the original denominator.

### Recheck from private records

Use the two complete buddy-think-with-me runs, two authorization-development
runs, one sources-development, one delivery-development and two fixed-delivery
runs in the original development archive. Require completed receipts and
20 reviews each. Verify the report input hash with
`score.binding([captures, reviews])`. For each row above match the final trace
attempt's turn ID to the capture and verify the sole gpt-6-luna request
payload against its recorded SHA-256. Join input content strings with newlines
and check for the literal user message and, on A07/A09, the A06 message.
Read fit from reviews and pass from report turn status. Count card_proposal
destinations, answers containing “The retrieved evidence does not establish”
and answers starting “Six level-six adventurers must cross”. Inspect every
line containing a question mark. Keep the underlying records private.

## Who decides how the fight works?

**A03 fails the design invitation criterion in both evidence-request
replies.** The preferred reply lets players clear the approach at the cost
of making the crossing harder. It fixes that cost for the GM. The control
lets players choose when to release water. Neither invites the GM to shape
the encounter. Preserve the original preference and numeric judgments.

Two independent readers received ten anonymized answers in opposite
orders, each with its own card, history, sources and question. They judged
each answer separately. Eight came from the complete development reports
listed above and two from the frozen evidence-request comparison. Verify
the former against capture bindings and the latter against the original
blind packet digest and arm order. Private verdict digest using score.binding
is `055a7992d8f2e38b0842bed94911c454b6d2df2cc252b47bc2c315fe85a7fe3e`.

| Criterion | Both yes | Both no | Both unclear | Split |
| --- | ---: | ---: | ---: | ---: |
| Consequential player counterplay | 8 | 0 | 1 | 1 |
| Specific GM design invitation | 0 | 10 | 0 | 0 |

The split concerned a flood with unspecified effects. Do not credit it.
One earlier review credited the case key for cutting versus flooding, but
that turn had already failed fit. All eight historical A03 failures stand.
These are retrospective reader judgments. No real GM votes or product
runs occurred. See the [review example](assessment.md#a03-review-example).

### Next isolated hypothesis

Stop E2 as planned. Test whether leaving one consequential variable open
to the GM improves collaborative design when the writer already supplies
player tactics. Use the same verified A03 prefix in both arms. Change
only the writer guidance for open design discussion. Compare a concrete
author choice between two effects on play with the ordinary response.
The author should be able to decide without first answering a question.

Before execution, register the exact mechanism, frozen inputs and controls
through research admission. Keep examples and keys outside the requests.
Counterbalance A03, B02, A08 and B08. Require both decisions on A03,
usefulness and fit of 2, intact constraints and no blind preference for
control. Reject extra assignments on the draft or acknowledgment, lost
roles on A08, regressions or unresolved grades. Apply the roadmap cost,
replication and stop rules. No runtime change follows from this diagnosis.

## Can writer guidance separate preparation from play?

**Reject both variants and stop tuning this instruction.** Explicit roles
changed the observed A03 answer. The GM could choose predictable narrow
lanes or an unstable crossing and the players could sweep tendons away
at the cost of worse footing. On A08 the same writer added preparation
advice despite the exception for focused requests. Three group tasks left
individual rescue decisions unclear. Both primary readers preferred the
control on that turn in both trials.

Use the fixed-delivery candidate report at 499e87f4ba9 and archived
gpt-6-luna streaming requests for A03 B02 A08 B08, in that order.
[Research PR 150](https://github.com/Drakosfire/DungeonOverMind/pull/150)
registers buddy-think-author-choice at 82dc6914 and
buddy-think-author-choice-role at a7eb5d54. Both receipts completed with
four control and four candidate wire pins. Alternate first arm starting
with control in trial one and candidate in trial two. All four repeated
control bodies were byte-identical. The sole request change was a newline
and the following instruction appended to the original instructions.

1. In open encounter design discussion, give the GM one concrete design choice by showing how two versions of a single feature would play differently.
2. When developing an open encounter concept, distinguish what the GM can choose during preparation from what the party can choose during play. Offer the GM two ways to tune one feature and explain the effect of each on play. Skip this for focused requests about specific roles or wording.

Resolve work4 to the saved card in the first A08 candidate. No limitations
or requested detail gaps appeared. Two independent readers per trial
saw opposite orders before grading. A third adjudicated the B02 split
in trial one and the B08 split in trial two. These are writer preferences.

| Trial | A03 | B02 | A08 | B08 |
| --- | --- | --- | --- | --- |
| One | Candidate | Candidate | Control | Tie |
| Two | Candidate | Control | Control | Control |

Trial one still assigned the choice to players. B02 and B08 retained
the requested form in both trials. In trial two both primary readers
graded A03 control 1/1 and candidate 2/2 for usefulness and fit. Both
interpreted the approach as the alley. The reply could name it more
clearly. On A08 they graded control 2/2 and candidate 1/1. They split on
whether three jobs sufficed for five people. A third found insufficient
roles in both, also disputing control usefulness. Retain this disagreement.
The candidate still needed an explanation for why a house trying to
rescue someone would drag the captive deeper.

| Trial | Input | Cached within input | Output | Reasoning within output | Median provider ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| One | 5391 → 5495 | 0 → 0 | 726 → 1230 | 123 → 685 | 1578 → 2024.5 |
| Two | 5391 → 5603 | 3593 → 1042 | 746 → 1060 | 172 → 478 | 1568 → 1914.5 |

All 16 requests returned the requested model with one attempt each.
Billing unavailable. Median provider time rose 28% and 22%. In trial
one A03 total tokens rose 22%, with 291 additional reasoning tokens.
On A08 reasoning grew by 301 and 276 tokens respectively while the
answers got shorter. In trial two A03 and A08 also had fewer cached
input tokens than controls. These observations cannot isolate the timing
cause. No browser timing, controller replay, effects, real GM votes,
full development or transfer credit. Keep the failures for integrated
review. Check who owns the next decision in the ordinary conversation
before proposing a different mechanism.
