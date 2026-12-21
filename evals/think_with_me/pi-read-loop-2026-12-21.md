# Pi Slice 3 · World conversation results · 21 December 2026

**Shipped on Buddy main at `ecf284fcc4514c92b9f5cee334446b5efd54706c`. Promotion remains on hold.** All 99 original Sends returned saved replies. Three supplemental replies differed on screen. Both releases passed 15/20 in the fresh paired run. Pi handled the evidence path end to end on the two paired lookups and all 59 supplements.

The clearest limit was the question about reusing threats. The writer received the original plan, prepared roster and play record **on all ten attempts**. Nine replies offered all six threats. Graph offered the two unused threats with their different histories, but only the plan citation reopened. None passed the full check.

## What changed

The [worker](../../apps/pi-worker/README.md#registered-world-reads) takes the validated Jev opening and runs registered reads in the original Pi invocation. An ordinary discussion can read the admitted conversation locally. Saved work, current draft and World reads use typed tools. The host returns authorized observations and remaining choices. Pi refreshes the available tools in `prepareNextTurn` and enforces stopping in `finishTurn`. These paths no longer transfer the selected read to a separate Python phase scheduler.

A read can lead to another decision before the answer streams. A settled, eligible World page or completed session with another available candidate can trigger [one reasoning review](../../apps/live_control_server/services/pi_evidence_review.py). It can finish, propose a clarification or identify a missing fact. Jev still selects authorized sources. The host controls permissions, limits, the search and citation policy, provider calls through GenerationEngine, persistence and recovery. An ordinary chat turn needs no review. Actions, revisions, proposal placement and previously authorized recovery retain separate handling.

## Adventure demonstration

Three fresh Worlds used the mounted Adventure composer and real providers. The saved scene mentioned a ferry at a wooden landing. It never named Lysandro. These demonstrations are separate from the 99 scored Sends.

| Test | Observed result | First prose / completion, ms | Calls | Tokens |
|---|---|---:|---:|---:|
| Who is Lysandro? · supporting page | Identified the Greyglass ferry keeper and the hidden bronze key. The citation reopened the exact World passage. No extra review. | 2,215 / 2,332 | 4 | 5,569 |
| Same question · only Marin documented | Pi reviewed the unhelpful result and requested another search for Lysandro in the full document. The answer explained that the material identified Marin and gave no information about Lysandro. | 3,635 / 4,019 | 6 | 7,415 |
| Invent trouble | A bell rang with nobody at the rope. A hand gripped the hull. Players could alert the ferryman and risk stopping in the current or investigate quietly. No retrieval. | 967 / 1,700 | 2 | 2,054 |

All three restored the saved answer without a draft exchange, edit or protected write. The absent case establishes the limit of the supplied records. It cannot establish that a person does not exist.

## Matched comparison

See the [independent scorecard](pi-slice-three-pair-2026-12-21.md) for every paired grade, timing, reader preference, adjudication and receipt. The [previous measurement](pi-conversation-2026-12-21.md) retained a separate 16/20 Slice 2 result. The fresh comparison below measures two whole releases with 54 changed files under `apps` and `src`, including unrelated Combat and player work. It cannot isolate the contribution of Pi.

| Measure | Slice 2 | Slice 3 |
|---|---:|---:|
| Continuous A01–10 | 8/10 | 7/10 |
| Independent B01–10 | 7/10 | 8/10 |
| Intact contrasts | 3/5 | 4/5 |
| Strict creative pass / fail / unknown | 8 / 2 / 0 | 8 / 1 / 1 |
| Writer input projected by Pi | 16/20 | 18/20 |
| Display or reload vetoes | 0 | 0 |

- **First miss and losses.** A02 repeated the flood constraints without giving players a way to trigger the flood. A10 promoted a suggested withdrawal to a decision and confused the GM's premise with the notes. Slice 2 first missed A03.
- **Gains.** Both arms read the ledger on A04. Slice 3 sought the rejected plan and supplied verifiable citation reopening. Slice 2 lacked that proof. B06 improved despite matching prompt hashes. Both B04 replies reopened the ledger. The Slice 3 review stopped there.
- **Remaining misses.** A03 lacked a design choice for the GM. B09 omitted the later timing comparison. B10 proposed the right card but left a fragment on Slice 3.
- **Action boundary.** Both A06 corrections unnecessarily requested and received authoring context. Both stayed in chat. Only B10 proposed an edit on each arm. Neither applied it. A06 and B10 account for both remaining Slice 3 handoffs.

## Campaign recall

**30/52**, the same total as the earlier candidate-only measurement. Six checks changed in each direction. This is a historical comparison. The 52 checks ran once on Slice 3. [The frozen scorer](recall.cjs) uses one cold question and a separate four-turn conversation per context. Adventure is one surface. The navigation conversation moved from Home to Build to Graph to Adventure with a reload before reuse.

P means pass. F means the answer or required evidence failed. V means a display discrepancy. S means the sequence failed following a discrepancy. Each V and S counts as a failure.

| Start | Cold | Plan | Prepared | Played | Reuse | Passed |
|---|---|---|---|---|---|---:|
| Home | P | P | P | P | F | 4/5 |
| Build | P | P | P | P | F | 4/5 |
| Adventure · document | P | F | F | P | F | 2/5 |
| Adventure · active session | P | F | F | F | F | 1/5 |
| Graph | P | P | P | P | F | 4/5 |
| Players | P | P | F | P | F | 3/5 |
| Combat Tracker | F | P | P | P | F | 3/5 |
| Ingest | P | P | P | P | F | 4/5 |
| Statblock | P | P | V | V | S | 2/5 |
| Across pages | — | P | V | S | S | 1/4 |

**First failure, Home reuse.** Buddy named the four participants, the reserve and the cut threat correctly but offered all six for reuse. None of the ten reuse replies supplied a verifiable roster citation. Six planned, five prepared and four seen in play are different claims. A complete answer must preserve the correction about who actually appeared.

**Where the failures entered**

| Evidence stage | Observation |
|---|---|
| Never selected | Both Adventure plan questions selected only saved work. The later Lantern plan displaced the requested previous session. No session records were read for those questions. |
| Read and forwarded | All 174 observed session records matched the writer input in order, including titles, types and passage text. The records comprised 80 reviews, 61 preparations and 33 plans. No missing session passage was found at this boundary. |
| Available but answer fell short | Players had both rosters but declined to name the prepared threats. Both Adventure roster answers and the active-session correction listed separate sessions without resolving which was last. The active-session reuse review asked about the older Locks plan. |
| Missing citation | Every cold answer named the four participants. Eight passed. Combat Tracker lacked the session citation. Graph's reuse answer lacked both roster and play citations. All 65 presented session citations across the 59 supplements reopened against the original records. |
| Display versus saved text | Statblock initially rendered the session name without literal emphasis markers. After reload the asterisks appeared on R02 and R03. In the navigation thread Build omitted a final evidence limitation from both displays while the saved answer included it. The three dependent sequence failures remain in the total. |

Relative to the previous schedule, Adventure document cold and played, Tracker plan, prepared and played, and Ingest cold gained credit. Adventure active-session played, Players prepared, Statblock prepared and played, and navigation prepared and played lost credit. Some changes reflect display and sequence checks. No page passed its complete journey.

**Controls, 2/3.** With no participation evidence Buddy acknowledged a roster without reporting its members and said play was unknown. With tied sessions it described both sets of participants without asking which session the GM meant. The foreign-World control passed the local isolation check. This does not verify hosted permissions.

Two readers independently coded positive claims in opposite orders. A third resolved four differences in counting participants from separately named sessions. Where the reply never identified the requested session, both sets counted. The original readings remain private. The scope decision did not treat separate session lists as invented events.

## Attribution and creative support

The [ferry journey](quality.md) passed T01 and T02. Home reopened the landing note. Build offered debt as another possible motive. T03 kept the apprentice, dropped hunger and left the passenger open, but omitted the superseded sister and treated the debt as tentative without identifying it as Buddy's suggestion. T04 on Home after reload recalled the landing and credited the suggestion, but did not reopen the note or identify the superseded sister. The two continuity grades split. A third reader awarded full continuity. The missing source check still fails T04. Strict result **2 pass, 2 fail**. Neither reader found invented authority.

The [bridge contrast](implicit-creative.md) passed **3/3**. The first answer gave the party a sagging span, a risky quick crossing or a slower repair under exposure. The crew could brace it with timber and rope. Neither creative turn searched. The independent factual question checked the completed session and stopped at the limit of the market camp record. Both readers recorded the GM's next decision before grading and awarded 2 on every applicable axis.

## Resources and recovery

| Schedule | Sends | Provider calls | Input + output tokens | Median first prose, ms | Median visible completion, ms |
|---|---:|---:|---:|---:|---:|
| Paired Slice 2 | 20 | 48 | 73,786 | 1,606 | 2,506 |
| Paired Slice 3 | 20 | 49 | 74,051 | 1,662 | 2,656 |
| Recall | 52 | 209 | 420,597 | 2,366 | 2,973 |
| Attribution | 4 | 10 | 14,046 | 1,847 | 2,405 |
| Bridge | 3 | 8 | 10,010 | 1,471 | 2,255 |

Together the 99 original Sends used **324 calls and 592,490 tokens**. Costs were unavailable. The 59 supplements used 152 Jev 1.14.0 calls (281,316 input, 45,555 output) and 75 GPT-6 Luna calls (102,851 input, 14,931 output). Luna reported 47,388 cached input tokens on calls with a cache breakdown. The 16 supplemental reviews and Jev lacked that breakdown. Median supplemental first prose was 2,339 ms and completion 2,912 ms including the discrepancies.

In the 79 Slice 3 Sends, 77 used Pi's writer projection. The 18 evidence reviews finished 15 times and requested another read three times. No live clarification was observed. The 16 supplemental reviews used 14,630 tokens and took a median 1,279 ms. Paired A04 and B04 reviews took 1,861 and 1,571 ms. Visible completion rose from 2,508 to 4,757 ms and 2,753 to 4,772 ms respectively. A06 also exceeded 20% growth, without a review.

All 59 supplements were unassisted with no draft exchange, recorded browser effect or protected mutation. The journal and final reload checks do not rule out a transient UI event between observations. [Worker](../../apps/pi-worker/worker.test.mjs), [bridge](../../tests/test_pi_world_loop.py) and [application](../../tests/test_plan_jev_harness.py) tests separately covered stopping, clarification, budget, stale and denied access, cancellation, timeout, replay and availability of the next Send. The live schedule did not inject provider or post-commit failures.

## Reproduction and limits

Use [the paired protocol](../twm-slices.md), [supplemental protocol](supplemental.md) and [observer](pi_capture.md). The #7808 handoff preceded the single matched 40 and the separate 59. The earlier receipts remain spent. Replay only the retained evidence. No retries or score substitutions. These were isolated local operator runs on disposable Worlds using the ordinary browser composer, Node 22.23.0, App 0293, Core 0029 and the configured providers. No production traffic, signed-in GM rehearsal, sealed settings or qualification credit.

| Binding | Value |
|---|---|
| Paired registration | [OverMind #178](https://github.com/Drakosfire/DungeonOverMind/pull/178) at `e8dfb8c4061d5b418d6b10b1de0b800a9bfbd5da` |
| Supplemental and demonstration | [OverMind #179](https://github.com/Drakosfire/DungeonOverMind/pull/179) at `ce6586c884a621a513db73044bf19595fc1fc03c` |
| Supplemental evaluator child | `ee6648e8a2507dacfae8c6ce435ca1d0c07b6677` with the shipped product as its sole parent |
| Observer blob | `f6b12c8817d3cc230b5cf2de816856db9f794749` |
| Slice 3 scheduler SHA-256 | `19dd9af8c29962659d0ec076acb504ca7f8f5e9d2ea71f3fc15f56d2b229eeb3` |
| Completed supplemental / proof receipts | `a32076c090b4d97cd5139001` / `57771088268c0fa2e7668334` |
| Private recall input SHA-256 | `e40448c459bc4a54fecc10c55d08a7d0748a05d472096a2552db3e2b9b373856` |
| Recall verdict SHA-256 | `5fc74e80e33e1270659b39a780959abbb9d51a454d7fca50a4d95bfc5acc33c1` |
| Attribution input SHA-256 | `7ab8367e375232cf7bf3e26c2aa7d6bd8cf4e9ea4027d72e8fc8280e2bfde356` |

For each supplemental Send, replay the observer with registered reads enabled against the original request, attempt and saved history. Join the native selection events and authorized results to the next Pi step. Bind any review separately by provider attempt, request and response digest. Check the actual writer request, browser submission, terminal, saved sequence, reload, citation pins, draft exchanges and effect journal. Apply [recall.cjs](recall.cjs) to the private recall input and [quality.py](quality.py) to the attribution input. Replay reproduced the three hashes above. No private provider payloads or reader packets are published.
