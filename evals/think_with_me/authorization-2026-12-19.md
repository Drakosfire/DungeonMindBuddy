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
