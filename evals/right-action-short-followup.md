# Jev short follow-up routing benchmark

**Draft protocol. An expanded 54-case pilot has run. Qualification is pending.**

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

## Comparison

Use the same pinned Jev model, option definitions, and request settings in
each arm. For the context arms, use Buddy’s Build conversation projection.
Freeze the current page title and any unrelated context across matched cases,
and keep the final user message as the current request in all three arms.

1. **Final message only.** Omit conversation history.
2. **Recent dialogue.** Supply the final prior user–assistant exchange.
3. **Normal Build context.** Supply the available conversation through the
   ordinary Build projection. Capture the actual model request and record which
   messages survived projection.

The middle arm tests whether the last exchange is enough. Include held-out
cases whose deciding detail appears earlier so the normal-context arm can show
whether extra history helped. Do not add a gold hint to recover a dropped turn.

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
input size, provider latency and model identity for each arm.

Proposed qualification gates for the normal-context arm are at least 85% recall
on each choice, at least 80% of matched sets wholly correct, and at least a
20-point accuracy gain over final-message-only on the same cases. Report paired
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
