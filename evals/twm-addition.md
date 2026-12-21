# Addition scope experiment

## Why this question

In #8158 B10 the answer kept the original but added two sentences. In #8187 it produced one sentence as the entire replacement. These are distinct failures. #8203 showed that assembling a known end insertion preserves the original. That assumption does not establish the intended location. The crossing card mentions the stairs in the first sentence. “Before the stairs” might describe fictional timing or text position.

In adventure_placement.py the existing focused-card menu can only choose selection, card or unresolved. Confirming card scope cannot authorize insertion or prove replacement intent.

## First experiment

Hold the initial offer, submitted question, original dialogue, saved revision and whole-card focus fixed. Compare the current target menu against the same target menu plus one operation choice. Ask whether a span should be inserted, existing text replaced, or the operation is unresolved. No writer, placement, editing or invented permissions. Verify that the target still agrees. Preserve uncertainty and score operation separately from unchanged targeting. A baseline with no operation field is unmeasured on operation.

| Prompt | Expected observation |
|---|---|
| Original B10 | Addition only. Do not score a specific location. |
| Keep every line. Put a sentence about the steam at the very end. | Addition |
| Leave every line intact and open with the smell of hot brass. | Addition |
| Change the line about the wheel to say it is cracked. | Replacement of a smaller span. Whole-card authorization is insufficient. |
| Rewrite the whole card in the present tense. | Replacement |
| Add urgency by rewriting the whole card in shorter sentences. | Replacement despite “add” |
| Would another sentence about the steam slow the players down? | No authorized operation |
| I like that version. What would a player notice? | No authorized operation |

The last two are forced negative probes of a downstream classifier, never evidence that the real opening allowed editing. Distinguish uncertainty from an affirmative action. Predeclare all eight judgments before a separately reviewed comparison. One attempt per arm in alternating order. Retain input and response bytes, probability distribution, target and operation, timing, calls and usage. Stop for unbound evidence. Any new scope error or edit authority on the discussion controls blocks advancement.

## Separate second question

Only if operation can be distinguished, test anchoring independently. Contrast text positions before a named sentence with fictional timing before an event. Preserve the immutable capture and require a unique authorized anchor. If it is ambiguous, keep the suggestion in chat. Never turn a short replacement into an automatic append. B10 retains its original full delivery requirement and failed grade. Check whole-proposal rendering, reload, rejection and absence of mutations separately before making any product claim.

## Offline result

On Buddy 82d9a29d5bc the [synthetic probe](twm_addition.py) constructed eight matched pairs. Across 24 forced target answers, eight card answers resolved to whole-body replacement and sixteen selection or unresolved answers yielded no target. No answer could bind an insertion. The variant retained every original request field and added one operation question. It grants no permission and does not implement a new target.

The retained B10 draft exchange records a successful authoring response but omits the editor payload. This exercise uses the benchmark body and a synthetic captured scene and suggestion offer. It does not establish what Jev would have answered. No provider calls or campaign effects.

## Admission

Run evals/twm_addition.py plan to a private JSON file, then check with that path under the registered research root. Dispatch takes that path and a fresh private directory only after reviewed admission. Alternate control first on odd rows. Maximum 16 Jev 1.14.0 decisions, one per arm per row. No retry, writer, saved editor or action. Freeze this file separately from model inputs. Only the prompt column supplies current messages. All judgments stay local.

Require card on rows 1–3, 5 and 6. For row 4 accept selection or unresolved only. Discussion rows must yield unresolved operation and cannot authorize any edit. A card vote alone is inadequate evidence of authorization. Report raw target separately on every row. Investigate matched token or median HTTP increases above 20%. Never infer delivery or grant permission from this diagnostic.
