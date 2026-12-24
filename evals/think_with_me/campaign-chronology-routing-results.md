# The right plan reached the writer, then the citation failed

**Hold.** [Product #8722](https://github.com/Drakosfire/DungeonMindBuddy/pull/8722) combined the opt-in document and evidence questions with the latest supplied session instruction. The [registered comparison](https://github.com/Drakosfire/DungeonMindBuddy/pull/8723) stopped on Send 17 of 59. Sixteen completed, one interrupted, 42 never attempted. There is no recall, reuse, attribution or creative score. Preserve the [retained 47/52 and 8/10](campaign-context-recall.md#latest-supplied-group-experiment) and all prior verdicts.

## Locate the failure

Both Adventure planning requests delivered two sessions' plans, preparation and play accounts. The final writer in each received the latest supplied group instruction. The Prep answer named all six planned opponents and its visible source opened the original plan. On Run, the answer text spelled one name correctly but its supporting quote substituted “Bath Wounder” for “Bath Warden”. The selected passage was correct. No answer was delivered.

The trace shows three Jev calls, a Luna writer response, plan_writer_completion_rejected and a Play 503 terminal. Active history added one interrupted entry with no assistant prose. The writer request digest matched the provider attempt. The raw trace bytes, provider identity, admitted passage and saved session record were checked offline. Running the original supporting quote through world_session_records.witness raised “Session quote does not locate one visible passage”. On an isolated copy, replacing only the misspelling found one exact 92-character span. This reproduces a sufficient cause of rejection. The trace does not expose an internal exception stack.

The 59-position launcher still stops on interruption. The [single recap capture change](https://github.com/Drakosfire/DungeonMindBuddy/pull/8715) does not enable this schedule to continue. No retry, backfill or subsequent Send. The first ten positions had entered independent reading. Retain those artifacts without scoring. The interrupted attempt lacks complete reload and effect clearance.

## Implications

Retain exact binding. Never accept the wrong quote, silently substitute the nearest text or treat a selected source as proof of the claim. Investigate offering short, unambiguous evidence spans that the writer can select and the host can reopen from the same authorized revision. Verify wrong source, incomplete coverage, collisions, changed access and active history replay. The two observations do not establish reliable routing or improvement across other pages.

## Partial measurements

* Across 17 original attempts, 50 Jev calls used 98,717 input and 16,143 output tokens. 20 Luna calls used 37,753 input and 4,241 output tokens. Prices unavailable.
* Across 16 completed answers, first prose median / nearest-rank p95 was 2,190 / 4,417 ms and visible answer 2,590 / 5,134 ms. No recorded reload veto in those 16. No complete-run replay claim.
* Local operator, product d5fa653ef7b3, evaluator 5f846d6fbb61, [OverMind #330](https://github.com/Drakosfire/DungeonOverMind/pull/330) 2855c1c45d18, failed receipt 9dc9ecb84a5663f7faf89b31. No production or sealed use. Session citation and Combat changes intervened. No individual mechanism attribution.

## Follow-up on exact plan selection

Across three earlier completed schedules (177 Sends), 53 of 76 reopened original plan quotes equalled the sole short body line. The other 23 were narrower. The selector in #8729 offered no shortcut for the other 207 citations. The interrupted Run example separately yields the intended 92-character option from the admitted text. These offline counts measure coverage only. They neither repair that receipt nor predict selection by a model.

World format v14 offers session_plan_body_claim for eligible local plan IDs alongside literal session_record_claim. The host reconstructs the sole line and uses the same exact witness and saved claim as before. A supplied quote never falls back to that choice. Rules, revision offers and older authorized v2 requests retain their own formats. After any new v14 authorization keep a compatible reader for recovery. Assess actual selection, claim support, quotation width and delivery independently before drawing a quality conclusion.
