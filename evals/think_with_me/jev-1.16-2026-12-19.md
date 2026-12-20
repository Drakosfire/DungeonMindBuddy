# Jev 1.16 and 1.14 on the same Buddy decisions

**Keep Jev 1.14 as the control.** On 19 December 2026 the new model was
13 ms faster at the median but lost two decisions that matter to a GM.
It missed the explicit card proposal and treated the question about
actually played threats as answerable from the conversation alone.
Both losses repeated when model order reversed.

## Results

Each column covers 36 distinct inputs presented twice. Repeats measure
consistency and are not independent examples.

| Observation | jev-1.14.0 | jev-1.16.0 |
| --- | ---: | ---: |
| Correct destination, all presentations | 69/72 | 69/72 |
| Original twenty development prompts | 39/40 | 38/40 |
| Two other A02 histories | 3/4 | 4/4 |
| Ten action and restraint probes | 19/20 | 19/20 |
| Four recall probes, discussion destination | 8/8 | 8/8 |
| Recall probes requesting outside evidence | 5/8 | 1/8 |
| Inputs changing destination or source choice between passes | 5/36 | 2/36 |
| Median SDK latency | 242 ms | 229 ms |
| 95th percentile SDK latency, nearest rank | 329 ms | 295 ms |

The new model corrected two unsolicited current-document selections on
A02 and its alternate history I1. It chose conversation both times on
B10, where the GM explicitly asks to propose a sentence on the current
card. Both models chose the current document once on the ambiguous P8
preference. These are routing decisions. No edit was executed.

Both models missed both A04 requests to check notes, honored the B03
no-lookup instruction twice and requested outside evidence twice for B04.

## Campaign recall

These are four independent synthetic questions on the same Adventure
selector. They do not exercise the [full any-page benchmark](campaign-recall.md),
follow-up corrections, actual retrieval or final answers. The registered
target was outside evidence. A single saved page was a separate option.

| Question | 1.14, passes 1 and 2 | 1.16, passes 1 and 2 |
| --- | --- | --- |
| What threats did I plan for last session? | Page, chat | Chat, chat |
| Which threats did I prepare in Combat Tracker last session? | Page, outside | Outside, page |
| Which threats did I actually run last session? | Outside, outside | Chat, chat |
| Which planned threats could I reuse next session? Check my last session records. | Outside, outside | Page, page |

The strict score depends on the source choices offered. Even counting
either kind of lookup, 1.14 requested evidence 7/8 times and 1.16 did
so 4/8 times. Neither score proves that Tracker or session records were
available. A roster by itself cannot prove participation.

## Method and cost

Use the [archived selector](https://github.com/Drakosfire/DungeonMindBuddy/tree/499e87f4ba9877725cd11f4deb230c9c9353f56f)
and [matched selector stability](authorization-2026-12-19.md#matched-selector-stability)
Jev wires. The [research registration](https://github.com/Drakosfire/DungeonOverMind/commit/933eb0773904266aecad860b75e08d5e0ba7bd88)
pins the prior receipt, adapter, SDK, lock, inputs and order under
`buddy-think-jev116-opening`. Validate the shared gate and construct
both versions with dispatch denied before sending. Change only the model
field. Use the same TypeSafe gateway and verify each serialized request
against its construction hash. Keep expected decisions and private inputs
out of reports and evaluator judgments out of requests.

Run B01–B10, A01–A10, I1, D1, P1–P10 and the four questions above in order.
Alternate the leading model per input, starting with 1.14, and reverse
leaders on pass two. Each model returned its requested ID on 72 calls,
with no retries. The candidate was faster in 42 of 72 matched observations.
No writer, live GM, sealed setting or production change was involved.

| Model and pass | Input tokens | Output tokens | Median SDK ms |
| --- | ---: | ---: | ---: |
| 1.14 first | 34,773 | 3,538 | 255 |
| 1.14 second | 34,773 | 3,537 | 232.5 |
| 1.16 first | 34,773 | 3,535 | 236 |
| 1.16 second | 34,773 | 3,537 | 227 |

Cache splits and billed costs were unavailable. At [TypeSafe's listed rates](https://docs.typesafe.ai/models)
the estimated input costs were $0.00292 and $0.00146 respectively.
The introductory 1.16 rate ends December 31, 2026 UTC. At the standard
rate, both arms would cost the same. Output is free at those rates.

Private receipt SHA-256 `b563757e22418e629d373da39f0387c81b1cb38e3ca79df4a29b3f1fc09c353b`.
Scored observations SHA-256 `5956343c12636924323744ce4771e5352f824f3f57e32a78a07e5c820f17864e`
using sorted-key Python JSON over the private per-call decisions and metrics.
