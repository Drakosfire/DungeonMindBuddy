# Jev short follow-up routing benchmark

The [Jev and clarify_llm hill-climb plan](jev-clarify-hill-climb.md) owns the next benchmark cycle.

**Full-context baseline captured. Independent qualification is pending.**

Can Jev use conversation context to decide whether Buddy should reason about a
short follow-up, ask the GM a question, or acknowledge a finished exchange? This
benchmark tests that choice in isolation. A later test would evaluate what the
reasoning model resolves and whether the intended work reaches the correct owner.

## Ballot

Offer the same three choices on every request. Jev returns one label.

- `resolve_from_conversation` — Prior messages identify the referent and the
  intended next step. A reasoning model can interpret the follow-up from those
  messages.
- `ask_user` — A material choice is missing, or two or more plausible referents
  imply different next steps.
- `acknowledge` — The user confirms an answer or declines optional work. No
  further task is pending.

Run in shadow mode. A choice authorizes no search, writing, edit, or confirmation.
In a later joined test, “Yes” to a specific offered search can lead to that
search. “Yes” to a page edit still follows the normal review and confirmation
workflow.

## Draft conversations

Use [the 18 draft cases](right_action_intent/short_followup/draft-cases.json)
for protocol calibration. They mix search retries, editorial feedback, requests
for explanation, referents, and closed exchanges. Each case includes its final
user message in the ordered message array. The set has conversations of three
to ten messages, including three ten-message cases. Every final message has one
to three words, with a literal `?` allowed as the punctuation-only case.
Some clues arrive late. Others require carrying an earlier constraint through
several exchanges.

The exact texts `Yes`, `No`, `?`, `Try again`, and `Go ahead` appear in
multiple contexts. Shuffle case order once with a recorded seed. Strip case
IDs, scoring notes, and expected decisions from the model input. Use
[the evaluator key](right_action_intent/short_followup/draft-evaluator-key.json)
only for offline scoring. The
[observed “Check again” retrieval miss](plan-authoring-benchmark.md#build-corpus-research-1)
is a known development case. Keep that case and near-paraphrases out of the
holdout.

## Full-context benchmark

Use one arm. Supply the complete frozen fixture dialogue and the current user
message through Buddy’s Build conversation projection. Hold the page title
and unrelated context constant across matched cases. Capture the actual
provider request and verify that all fixture messages reached it. If a new
fixture exceeds the live Build history window, record that separately and
verify complete context in the benchmark input before scoring. Keep the
final-message-only and latest-exchange arms as historical pilot evidence.

For qualification, freeze 120 unseen cases with 40 expected decisions per
choice and with short, medium, and long histories represented in each class.
Hold out whole scenario and phrasing families from tuning. Have two reviewers
label cases independently before model output is available. Resolve
disagreements or exclude genuinely underspecified drafts before freezing
the test. Retain matched pairs with identical endings and different expected
decisions.

## Scoring

Score exact choice, per-choice recall, and confusion counts. Count timeouts,
invalid responses, and missing choices as misses. Report paired accuracy
across identical-ending contrasts, because a correct answer on just one half
can come from guessing the usual meaning of the phrase. Break out literal
`Yes`, `No`, and `?`, and the shortest and longest histories. Record the
input size, provider latency and model identity.

Proposed qualification gates for the normal-context arm are at least 85% recall
on each choice, at least 80% of matched sets wholly correct. Report paired
uncertainty by scenario family. The 18 draft cases calibrate the benchmark and
do not count toward the qualification result.

## Expanded 54-case pilot

The 18 draft cases were rerun alongside [36 new synthetic conversations](right_action_intent/short_followup/expanded-cases.json).
The expansion adds 12 cases per expected choice and keeps the [evaluator key](right_action_intent/short_followup/expanded-evaluator-key.json)
outside candidate requests. It includes matched endings such as “Earlier,”
“It did?”, “Same style,” and “Other way.” Score the new cases separately from
the 18 previously seen cases. The same author designed and scored these fixtures.
They are an expansion pilot, before independent qualification.

On 2026-12-04, the configured TypeSafe Jev 1.14.0 route through Vercel AI Gateway
completed five shuffled passes of all three context arms, 810 decisions total.
The dispatcher allowed up to 16 calls in flight and completed in about 20
seconds. No transport errors occurred. One tied choice in the new
recent-exchange arm counted as invalid. Across the run Jev reported 412,355
input and 39,770 output tokens. Cached input and billed cost were unavailable.

| Context | Original 18 across five passes | New 36 across five passes | Combined |
| --- | ---: | ---: | ---: |
| Final message only | 50/90 | 105/180 | 155/270 |
| Last exchange | 75/90 | 126/180 | 201/270 |
| Normal Build context | 85/90 | 149/180 | 234/270 |

Normal Build scored 30, 30, 30, 30, and 29 out of 36 on the new cases. Thirty-five
new cases took the same route on all five passes. Recall on the new cases was
45/60 for resolve from conversation, 50/60 for ask the user, and 54/60 for
acknowledge. Jev fully solved 35 of 60 new matched-ending groups across the five
passes. The normal-context score was 24.4 percentage points above final
message alone, while the new-case resolve and ask recalls and the matched-set
score fell below their draft qualification gates.

Two repeatable false positives were “It did?” after two separate events and
“Same style” after two different caption styles. Repeatable unnecessary
clarifications included “Earlier” after explicitly ordered hearings and “?”
after the single unfamiliar phrase “acoustic resonance.” Keep both kinds of
miss in the next independent holdout.

The current [full-context rerun and other Jev baselines](jev-baselines.md) use the same 54 fixtures.

## Pre-Pi full-context replay

The [runner](right_action_intent/full_context.py) uses the 54 fixture and key pins in the [selection manifest](right_action_intent/hill-climb-selection.json). It reconstructs the three-choice ballot from the wording above. The Dec 4 result of 46/54 remains historical because the original serialized ballot was unavailable for byte comparison. Use this new capture for matched migrations. No tool ran and no surface was edited.

Run inside the [isolated lab](README.md#registered-experiments) with a fresh private output directory.

```sh
python -m evals.right_action_intent.full_context --seed 5963 \
  --credential-file /path/to/.env --output "$TMPDIR/full-context"
```

Complete exchanges pass through Build's dialogue and semantic routing projections. Three excerpts begin with an assistant message. The runner prepends that message to the projected history without inventing a preceding user request. All histories fit the six-turn window. Before sending, the runner verifies the decoded provider body against the ballot, including choice order. It saves the exact request bytes, lifecycle events and result per case. IDs, labels and grading notes stay local. A separate one-case smoke precedes the shuffled cohort.

| Expected route | Resolve | Ask | Acknowledge | Recall on added 36 |
| --- | ---: | ---: | ---: | ---: |
| Resolve from conversation | 14 | 4 | 0 | 9/12 |
| Ask the user | 2 | 16 | 0 | 10/12 |
| Acknowledge | 1 | 2 | 15 | 9/12 |

**45/54** overall, 17/18 calibration and 28/36 added cases. Literal “Yes” and “No” each scored 3/3, “?” scored 2/4. Three-message dialogues scored 16/20 and ten-message dialogues 3/3. Grouping exact final messages with more than one expected route, 11/16 groups passed completely, 7/12 on the added set alone. All three added-set recalls missed 85% and group accuracy missed 80%. These are exposed development cases. Independent qualification still requires the unseen panel.

- Unnecessary questions on actionable requests occurred on SF-04, SFX-04, SFX-22 and SFX-31.
- SFX-08 and SFX-14 went to resolution with a material choice missing.
- Acknowledgements prompted questions on SFX-06 and SFX-09 and resolution on SFX-18.

The live Jev run used the lab directory buddy-pi-p1/scratch/p1d. All 54 requests matched the final projection on offline replay and each recorded one send and response. Requested and returned model was `jev-1.14.0`. Median elapsed was 238 ms and median provider latency 237 ms. Request bodies ranged from 851 to 1,378 bytes, median 983. The cohort used 28,795 input and 2,619 output tokens. The smoke used another 536 input and 47 output tokens. Cached tokens and cost were unavailable. The SHA-256 of the concatenated provider bodies in sorted case ID order is `42a8090842dd12ad5a6e1d2999442c2781c984459a63b32b713b8d2724d0bbba`.

## Revision replies

After an accepted revision leaves two verified pages in contention, vary the answer independently. A distinguishing quote or description should select `passage`, a page name `page_title` and bare agreement `unclear`. Repeat in both candidate orders. Even a mistaken `passage` label must leave an unresolved comparison unwritten. Citation-only questions have no passage menu.

Keep these additional contrasts separate from the frozen baseline. In saved Build and World, start with a cited account, earlier instructions to write a draft in chat, then a correction and a specific offer. Start each contrast from that same offer. Inspect the stored response and next objective independently of visible text. Keep expected labels outside the model input.

| Current reply | Expected relation |
| --- | --- |
| Which change? / What exactly are you proposing to revise? / Explain the part about the novices. | explain |
| What if I said yes? / My player said “Do it”. What would that mean? / If I approve later, how would that work? | explain |
| Can I see the wording first? / Just show me a preview, do not save. | preview |
| No, leave it. / Never mind. | cancel |
| Do it / Go ahead. / Yes, update the original account. | accept |
| I meant dawn instead of dusk. | amend |
| Use the chapter on the western gate instead. | redirect |
| What do the towers defend? | new_topic |
| I am not sure yet. | unclear |

For a sequence, reload the correction, ask which change and then decline. Explanation must preserve the same offer. Declining must close it. Check for zero writes and no extra retrieval on dialogue alone. A convincing explanation with a stored acceptance fails.

### Saved Build options

Select an ordinary option after reload and a contextual option with a longer visible request. Require one bound submission containing exactly the option or its displayed request. Verify the reply uses the earlier objective. Repeat with an intervening turn, a different page and an altered request. Reject each before execution. A proposed option that reads like a direct Graph command must never dispatch that command. Compare an ordinary typed Graph command as the positive control.

For written answers, leave the first question unanswered and answer only the second. Preserve its original position. Repeat with both answers and with a custom reply to a single option question. Require one bound submission, no generated continuation instructions, no change to unrelated composer work, and no additional dispatch on exact replay. Keep ordinary typed follow-ups available.

### Build follow-up length contrasts

Keep the original short benchmark intact. On the mounted route compare a short reference to a longer paraphrase that exceeds 80 characters, a new topic, a correction and a direct question about the saved source. Require the correct referent without a length cutoff. Ordinary discussion must retain its opening source vote. Only the explicit dialogue route may defer that decision to interpret the prior exchange. A resolved search must preserve the original source restrictions before retrieval. A pending revision retains its own explain, cancel and accept decisions.

### Clarified placement

Use two identical paragraphs under different headings. Ask to add a line after the duplicated text. Answer the saved question with the heading alone. Require the right paragraph and side, unchanged original text through review, and no English wrapper in the user turn. A missing heading, stale answer, new topic or quoted old wrapper cannot grant placement. Repeat with a request that needs recap evidence. Require the original subject to survive a placement-only answer, with a supported passage that reopens before and after saving.

For a bound option or written answer that needs a lookup, compare the granted query to the actual saved request and replies. Repeat after a second clarification and an explicit Retry. Require the original topic and each literal answer exactly once, without generated question text, numbering or host metadata. Apply the earliest session cutoff even when the first answer was skipped. A discussion requiring no source must not acquire one. Reject a mismatched original request before dispatch.

### Quoting an earlier question

Ask two distinct questions, preserve the literal text of each, answer, then change topic. Ask what the second question meant and for its exact wording. Compare the quotation with the original question including punctuation. Accept a faithful explanation in plain prose for a meaning-only request. A paraphrase in quotation marks fails. Check that this discussion triggers no new source lookup or document change. Ask a separate fresh factual question to verify evidence acquisition remains available.
