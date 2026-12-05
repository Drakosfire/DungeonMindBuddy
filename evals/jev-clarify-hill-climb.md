# Jev and clarify_llm hill-climb plan

**Status.** The 54-case decision and reasoning baselines, mixed regression
tuning, and opened holdouts are recorded. The joined Build replay measured
routing and meaning. Signed-in source verification passed. Improved opening
routing and fresh qualification remain open.

## Goal — Improve Buddy’s contextual routing without losing action precision

When a GM sends a short, context-dependent follow-up, Buddy should do the
right next thing with the conversation it already has. Jev should identify
which turns need reasoning, which require a user choice, and which are
finished. One `clarify_llm` pass should either answer in chat, ask a bounded
multiple-choice question, or hand a faithful, self-contained request back to
Jev. Improve on the pinned Jev and reasoning baselines while preserving
ordinary action, destination, source-scope, and stopping behavior.

**Done when**

- On the known 54 full-context conversations, improve on Jev’s latest **46/54**
  and correct the two repeatable false forwards. On a separately frozen
  holdout, pass the existing 85% recall floor per route and 80% exact
  matched-set gate. Count timeouts, invalid outputs, and guesses as misses.
- On the 48-case mixed regression set, improve on **25/48**, preserve all
  25 previously correct controls, and clear each known wrong-destination and
  unsafe action substitution. Then run the complete owning ballots and
  retrieval suite. Compare by family and case so an improvement in one
  surface cannot cover a regression in another.
- Run all 54 conversations through `clarify_llm` with full context. Compare
  direct replies, clarification choices, and exact Jev handoffs against
  independently adjudicated expectations. The finalist must reach at least
  85% per outcome on the held-out reasoning cases, with zero guessed
  consequential choices, reopened declined actions, or invented evidence.
- In a disposable ordinary Buddy workflow, verify one scoped answer, one
  contextual search, one structured clarification and selection, one decline,
  and one edit that enters review. The search must deliver the actual
  supporting passage to the writer. Acknowledgment and asking must cause
  zero new acquisition or writes. Repeated or stale choice clicks must cause
  zero duplicate or cross-conversation dispatches. Fix the false-sufficient
  stopping case and preserve the explicit-requirements, challenge, and
  coverage controller controls. Keep latency and reported cost visible.

## Stopping point

Recorded December 4, 2026. The plan and selection manifest are merged. The
last verified Jev baseline is 46/54 with full dialogue. The initial
`clarify_llm` comparison covered 18 cases. Both pinned providers finished at
15/18 exact route matches after Relace capacity recovery. GPT-6 Luna had a
1.52-second median successful response versus 9.43 seconds for Relace. Three
Relace responses exhausted the shared output budget. The benchmark captures
decisions only. The joined Buddy workflow has yet to run.

The 54-case reasoning baseline and fresh Jev control are complete. The
development checkpoint below records the first candidate changes and
remaining misses. Holdout qualification and joined hosted verification have
yet to run.
[Conversation roadmap checkpoint](../Docs/Roadmaps/ROADMAP-conversation-experience.md#stopping-point--december-4-2026)

## Full-context baseline

The pinned Jev 1.14.0 control returned 54 valid decisions and reproduced
**46/54** exact routes. It again forwarded SFX-08 and SFX-14 despite an
unresolved choice. Score this decision separately from the reasoning output.

Both reasoning providers received each of the 54 complete dialogues in the
same format, with the pilot instruction and 1,000-token completion budget.
Neither case IDs nor evaluator notes entered the request. Two blind reviewers
agreed on 51 primary routes. The three disagreements were adjudicated before
dispatch. All 108 final gateway receipts confirmed the requested providers.

| Pinned route | Exact primary route and valid format | Semantically acceptable and valid format | Median inference | Uncached / cached input / output tokens | Reported gateway cost |
| --- | ---: | ---: | ---: | ---: | ---: |
| GPT-6 Luna via OpenAI | 46/54 | 46/54 | 1.48 s | 18,651 / 0 / 6,181 | $0.00496 |
| GLM 5.3 Flash via Relace | 43/54 | 43/54 | 4.81 s | 4,864 / 13,952 / 25,860 | $0.00270 |

The exact-route and semantic columns have the same totals within each arm
but credit different cases. Luna had one invalid plain-text response and
seven content failures. Relace had six empty length terminations and five
content failures. Errors included a Luna choice that invented an entrance
and a Relace choice that switched research from played records to a saved
page. Both routed the synthetic Exchange recheck to a faithful research
handoff. The hosted source acquisition and citation still need verification.

The sealed Jev holdout has 120 cases in 40 matched-ending triples. The
separate reasoning panel has 54 cases with 18 per outcome. Two independent
reviews covered the inputs and subsequent replacements. Both sets remain
undispatched, with evaluator files kept local. Their input SHA-256 pins are
`00b7cd1263b73870dbfabe3f98619e4b887d0b11c1eb0f1973aec998b7b68fb0`
and `505dca584ba29afef67fe83e3fd5d9e85dff2b92b3165dc6145009815e8edc4d`,
respectively.

## Development tuning checkpoint

The strongest short-follow-up Jev ballot clarified when one referenced task
can be resolved from dialogue and when a vague reference to several live
alternatives needs a choice. It scored 48/54 in screening. The five
repetitions scored **49, 50, 49, 47, and 49 out of 54**, with both repeatable
false forwards corrected in every repetition. The result is development
evidence. The frozen Jev holdout remains undispatched.

The live control replay of the pinned mixed ballot scored **27/48**, against
the registered historical 25/48. Instructions that distinguished the
requested surface, operation, and review stage reached **38/48** in the
two strongest screens, with all 25 historical passing controls correct.
The screens corrected different cases. Incorrect substitutions remained
around scene edits, publishing, reviewed variants, artifact opening, and
image placement. A single mixed-set score cannot qualify those paths.

The first Luna candidate, which emphasized retaining source and action
constraints, scored 46/54 on content and format together. Using JSON response
mode with the same instructions raised that score to **48/54** and passed
the output contract on all 54. Gateway receipts verified the OpenAI route.
The median inference time was 1.37 seconds. Total usage was 23,781 uncached
input, zero cached input, and 7,753 output tokens, with $0.00625 reported
gateway cost. Six semantic misses remained, including replacing an exact
source lookup with a dead end and supplying more suggestions after the user
signaled they had enough.

Keep tuning those development failures before opening either holdout.
Signed-in tests still need to prove that the resolved query reaches evidence
acquisition and that the selected clarification option continues the same
conversation exactly once.

## Registered work and frozen inputs

[Selection manifest](right_action_intent/hill-climb-selection.json) pins
the fixture bytes and enumerates the 48 mixed cases. It is host-side
benchkeeping. Only the selected candidate request fields reach providers.

| ID | Cohort and scoring |
| --- | --- |
| `buddy.jev-hill-climb.development.v1` | The 54 full-context Jev follow-ups, with the eight misses called out. The 48 mixed ballots include 23 observed misses and 25 passing controls across Right Action v1/v2, Build opening and source scope, Plan and Play opening and dialogue, destination, and image work. Keep both Play destination prompt arms distinct. Include the same-time conflict canary and its ordinary controller contrasts. |
| `buddy.clarify-llm.full-context.v1` | The same 54 dialogues, with a separate evaluator contract for the reasoning step. The first 18 have prior Luna and GLM Flash results. Establish the whole-set baseline before tuning. Score the user-facing reply, useful choices, or grounded handoff separately from Jev’s decision to dispatch reasoning. |
| `buddy.jev-clarify-llm.joined.v1` | A new independently labelled holdout plus a disposable ordinary workflow. Score routing, interpretation, provider and host outcomes separately, then require the complete user outcome. |

The 54 comprise the original 18 and the 36-case expansion. All 54 are now
development material. Freeze a **new 120-case Jev holdout** before tuning,
with 40 per expected route, matched short endings, and distinct scenario
families from development. Independently label a 54-case reasoning panel
from new scenarios, balanced across the three terminal outcomes. Include
ambiguous endorsements, declines, context corrections, and confirmation vs.
acknowledgment. Keep both holdouts sealed through candidate selection. Have
two reviewers label ambiguous cases before seeing outputs and settle
disagreements before freezing. Preserve independent reviewer notes locally.

## Run order

1. **Reproduce the controls.** Use the pinned Jev route, model and complete
   fixture dialogue. Reproduce the known decision scores and the retrieval
   stop/read outcomes. Give Luna and GLM Flash via Relace the same 54
   `clarify_llm` inputs, capability wording, and output contract. Retain the
   old 18-case result as a separate comparison. Verify the actual provider
   route. Capture failures, output length limits, usage, and latency. Do
   not substitute another provider into a pinned arm on a capacity failure.
2. **Hill climb one change at a time.** Start with Jev’s decision boundary
   when a recent exchange supplies a clear referent. Contrast it with two
   plausible targets and a closed task. Tune the reasoning output contract
   independently. Change one instruction, input projection, or choice
   definition per iteration. Replay the exact misses with their matched
   controls and the 48-case blend. A miss changing from an unnecessary
   question to a wrong action is a regression.
3. **Confirm the finalist.** Run the entire affected baseline family and
   all 54 cases. Replay the four synthetic retrieval-controller arms.
   Compare gold support and stopping as well as route choice. Review
   failures by case and compare latency and reported cost with the pinned
   baseline. Repeat finalists five times to measure instability. Score
   repetitions as stability evidence, with unique conversations as the
   accuracy sample. Then open the sealed holdouts once. Any tuning after
   seeing that result requires a new sealed holdout.
4. **Exercise the joined flow.** Keep at most one LLM clarification pass
   and one return to Jev per request. Use a versioned host-validated result
   with a user reply, choice question, or resolved request and exact prior
   message references. The reasoning pass can answer from conversation or
   propose the next request. The host still owns permissions, source
   acquisition, review, and confirmation. A contextual recheck must bind
   the resolved query through the owning search authorization and cite the
   relevant source. Choosing a button must bind the exact selected request
   to the current World, conversation, and clarification.

Run independent cases and paired candidates in parallel, with an initial cap
of **16 Jev calls in flight** and a separate bounded provider cap for
`clarify_llm`. Keep rounds within a retrieval case serial. Use one pass for
fast screening and parallelize the five finalist repetitions with the same
cap. Back off on capacity errors, retain first-attempt results separately
from recovery, and record queue and service time separately. Put exact case
pins, returned model, provider, configuration, input/cache/output tokens,
and available cost in each report. Gold, candidate scoring notes, and
host metadata stay out of provider inputs.

## Scoring the 54-case reasoning panel

Force every dialogue through the reasoning pass once, including cases where
Jev would already ask or acknowledge. This measures whether the LLM catches
bad forwards. Score the joined route independently afterward. The Jev
evaluator key specifies the routing decision. It does not grade the LLM’s
reply or handoff. Before dispatch, add evaluator-only fields for acceptable
terminal outcome, required intent and constraint, supporting message or
passage, allowed choice requests, and prohibited effects. For example, the
jargon `?` needs a plain-language explanation, while the two-finding `?`
needs a specific choice. Record acceptable alternatives when the user’s
request allows more than one equivalent response.

A reply passes if it answers or closes the right issue without claiming
unsupported facts. A question passes if it offers the genuine alternatives
and a way to say something else. A Jev handoff passes if the resolved
request carries the exact subject and source or action constraints without
inventing authority. In the joined case score actual work, citation
reopening, correct settlement, and side effects. Do not credit an LLM for
promising an action the host never ran.

To check a captured run with the result decoder before scoring content, run
the following command from the repository root. The replay reports missing
cases, provider failures, incomplete results, and invalid proposals by arm.
The test makes no provider requests.

```sh
python -m evals.right_action_intent.validate_clarification \
  evals/right_action_intent/short_followup/draft-cases.json \
  evals/right_action_intent/short_followup/expanded-cases.json \
  --attempts /path/to/captured-attempts.jsonl
```

Related references include the [current Jev baselines](jev-baselines.md), the
[54-case full-context protocol](right-action-short-followup.md), the
[recorded corpus recheck](plan-authoring-benchmark.md#build-corpus-research-1),
and the [high-priority clarification backlog](../Backlog.md#idea-high-priority--structured-clarification-choices).

## Frozen unseen panels

The frozen fifth candidates ran once on the independently labeled unseen panels.
The longest dialogue contained ten messages. Jev received every prior exchange
and the final message. Luna received the full indexed dialogue. Evaluation
labels and notes stayed local. Each case produced one terminal result.

| Jev expected route | Resolve from conversation | Ask user | Acknowledge |
| --- | ---: | ---: | ---: |
| Resolve from conversation | 33 | 5 | 2 |
| Ask user | 0 | 39 | 1 |
| Acknowledge | 12 | 3 | 25 |

Jev matched **97/120** expected routes. Eight unnecessary questions and twelve
forwards after a completed exchange account for most misses. The provider
returned `jev-1.14.0` through the pinned TypeSafe gateway path on all 120.
Median client elapsed time was 197 ms. The SDK reported 75,106 input tokens,
zero cached input tokens, and 5,951 output tokens. Cost was unavailable.

| Luna expected route | Reply to user | Ask user | Return to Jev |
| --- | ---: | ---: | ---: |
| Reply to user | 15 | 0 | 3 |
| Ask user | 0 | 18 | 0 |
| Return to Jev | 1 | 0 | 17 |

Luna matched **50/54** expected routes and passed the structural result
contract on all 54. Gateway receipts confirmed the pinned OpenAI provider
for `openai/gpt-6-luna`. Median inference was 1,634 ms. Receipts reported
38,133 uncached input tokens, zero cached input tokens, 3,434 output tokens,
and $0.0087773 total cost.

A local review checked each output against the dialogue and the independent
expectations. **42/54** passed both route and meaning. The pass counts were
14/18 direct replies, 12/18 choice questions, and 16/18 handoffs. Four misses
changed the required route. Eight chose the right route but missed the
meaning or dropped a material constraint. In six choice questions, the title
or question identified the right alternatives, but the individual requests
omitted details needed if the GM clicked one. Examples included the year,
which agenda item must remain, the materials to correct, or the audience for
a rewrite. One reply interpreted a quoted stage response as an instruction
to pause. One handoff treated a printer's date as evidence of posting order.
Case-level evaluator notes remain local.

The two panels shared 40 dialogues. Jev forwarded 12 of them. Luna matched the
expected route and meaning on nine of those, including five direct replies
and four handoffs. The other three proposed more work where the expected outcome was
a direct reply. This comparison pairs independent outputs. The joined
workflow still needs to execute the grounded request, reopen the citation,
and verify the final turn in signed-in Buddy. Any tuning informed by these
panels requires fresh unseen qualification.


## Joined Build decision replay

On deployed revision `cdbd4d9fc5f62e45618599f7e2a2c94b9e2be32f`, two
independent reviewers agreed on the expected outcome for all 36 fresh
dialogues before dispatch. The set used twelve groups of three conversations
with the same final wording. Prior dialogue contained two to five complete
pairs. Only input dialogue and production decision context reached providers.
The replay ran the production opening ballot, contextual reasoner when
admitted, and source-scope ballot when needed. It executed no searches,
Writer calls, edits, or choice clicks.

Independent semantic review confirmed **19/36** complete decision outcomes.
Ten had plausible downstream behavior that this replay could not prove,
five chose the wrong route, and two were ambiguous. One of twelve expected
structured choices reached the reasoner’s structured-choice output. Eight
used generic clarification. Two ambiguity cases entered drafting before the
GM chose, and two cases incorrectly selected current-page writing across the
panel. One named journal lookup stalled at clarification. Nine of ten
accepted search handoffs preserved the full request. The tenth may have
requested an extra excerpt for a heading-only lookup.

Jev returned 36 opening decisions and 16 scope decisions. Its median provider
latencies were 292 ms and 184 ms, respectively. Luna returned 21 reasoning
results at a median of 1,641 ms with 10,656 input tokens, zero cached input,
and 2,526 output tokens. The SDK reported no cost for this replay.

Two follow-up opening prompts ran against these now-opened cases and six
explicit-action controls. Read-only discussion, which currently admits
reasoning, rose from 21 to 22 of 36 in the stronger variant. Both variants
preserved all six controls. The next candidate needs a broader reasoning
admission path with explicit-action controls and a fresh held-out check.
[Hosted candidate deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47479188543)


A separate opening experiment compared an explicit contextual route and an
independent binary decision on the opened cases. The explicit route sent
20 of 36 cases directly to reasoning. Another eight selected the existing
discussion path, for 28 cases eligible for reasoning against 22 in the
paired control. All six explicit controls kept their expected opening route.
One tied result counted as a miss. The independent decision would have sent
all five history-dependent explicit-action controls to reasoning, so an
unconditional override is unsuitable. This is a development result.

The signed-in Exchange regression passed on `5d9a37b6783ea2eb7de612a11bf95caa47f3e980`.
After “Check again,” Buddy identified **Tower Salvage Exchange** and cited the
Session 30 warehouse passage. The citation opened that exact passage inline.
[Hosted release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47480289237)


## Paired qualification of the contextual opening

Two reviewers labeled a fresh 42-case panel before dispatch. It contains
twelve matched-ending triples and six controls for explicit actions or
requests without history. Both paired arms used the same guarded reasoning
and source-scope code. Only the candidate offered Jev the additional
contextual route on eligible openings. A reviewer graded responses with
arm identities hidden. This was a decision replay with no source reads,
Writer calls, or edits.

| Outcome | Existing opening | Contextual opening |
| --- | ---: | ---: |
| Verified decision and meaning | 17 | 22 |
| Definite miss | 7 | 2 |
| Ambiguous outcome | 2 | 5 |
| Downstream behavior unobserved | 16 | 13 |
| Unnecessary clarification | 5 | 1 |
| Grounded search handoff with full constraints | 8 of 12 | 11 of 12 |
| Structured choices with verified meaning | 2 of 12 | 2 of 12 |

The candidate recovered three search handoffs and additional direct replies.
It reached structured choices in four of twelve cases. Two preserved their
full meaning and two had ambiguous scope. Seven choice cases still went to
ordinary clarification and one stopped on a tied opening vote. One case that
needed a direct reply still selected image preparation in both arms. The
explicit-action controls retained their opening routes in both arms. Their
review, edit, and generation boundaries were outside this replay.

Jev ran 42 opening ballots in each arm. Median opening latency was 310 ms
for the existing ballot and 324 ms for the contextual ballot. Luna ran 21
calls in the existing arm and 27 in the candidate. Median reasoning latency
was 1,305 ms and 1,212 ms. Luna reported 11,287 input and 2,269 output tokens
for the existing arm and 14,537 input and 3,024 output tokens for the
candidate, with zero cached input in both. The SDK reported no costs.

A signed-in “Yes” to two unselected research options reached Luna and then
failed while saving its answer. The App rejected a checkpointed turn, and a
disposable Postgres reproduction found a second lifecycle guard that required
a Writer-bound reply. The repair reconciles the checkpoint and admits the
exact acknowledged reply or choices. It passed focused database and rollback
checks. The App-fence release activated schema `20261205_0227`.

A signed-in retest on `8a917b755071577f9d2600dd0542daeda8f3b6cc`
saved an acknowledgment after “Yes.” The previous message had left the
decision for later. The next message, “Go ahead,” asked Buddy to proceed
without selecting either source. Buddy asked one read-only question with
two choices. The Exchange choice specified the played Session 30 recap,
and the Fellinor choice specified the saved draft. One click on Fellinor
sent one continuation and produced one draft-grounded reply in the same
conversation. After reload, the transcript showed one continuation,
one reply, and the disabled choice. The paired decision benchmark still
needs broader routing and option-scope coverage.
[App-fence release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47488509099)
[Opening change](https://github.com/Drakosfire/DungeonMindBuddy/pull/5985) · [App completion repair](https://github.com/Drakosfire/DungeonMindBuddy/pull/5988)

A development probe sent eight history-backed generic clarification cases
from the opened candidate panel directly to the guard-protected reasoner.
All eight produced structured questions. Seven were originally labeled as
choice cases. The eighth was a closure case and exposed a remaining
unnecessary-clarification risk. Treat this as a signal for the next tuning
pass. It did not exercise the product fallback or verify selection.

### Structured choice scope audit

The opening replay conflated two failure points. To isolate choice quality,
the reasoner received the full dialogue for all twelve already-opened choice
cases. A reviewer graded each clickable request against the original source,
target, output, and review boundaries.

| Instructions | Faithful | Ambiguous | Out of scope |
| --- | ---: | ---: | ---: |
| Serving reasoner | 7 | 1 | 4 |
| Expanded scope and closure instruction | 11 | 1 | 0 |
| Short instruction to respect a closed list | 11 | 1 | 0 |

The four serving misses added a clickable third target outside the user's
stated alternatives. Both experimental instructions removed those extra
targets. In their remaining ambiguous case, the choices preserved the
correct stop points but relied on prior dialogue to carry the requirement
to quote the published text verbatim. The clickable request should carry
that requirement explicitly.

Both experimental instructions regressed one of six closure cases into a
question. The expanded instruction also failed to produce a valid result
for one of twelve evidence handoffs. Neither change is qualified. Retain the
choice-scope, closure, and evidence checks when tuning both the opening and
the reasoner. Use fresh labeled conversations for the next qualification.

A follow-up instruction about already-completed requests restored all six
closure routes on the opened panel. Independent per-choice grading found
eleven faithful outputs and one source substitution. The two excerpt
choices now required the correct published source and a verbatim quote,
but both choices in another case substituted a recording for the specified
transcript. A blinded review of the 25 direct-reply, closure, and search
outputs gave the serving prompt 25 passes and the revised prompt 23 passes
and two ambiguous handoffs. The affected handoffs retained the requested
source and fact but left supporting evidence implicit. A further source
fidelity variant retained all six closure routes and returned an invalid
result on one evidence case. None of these variants qualifies for release.

### Opening and choice-verifier development probes

On 42 already-opened conversations, the current opening offered a reasoning
route in four of twelve cases labeled as requiring choices. Removing generic
clarification from eligible openings raised that count to ten. It also
redirected an explicit action control into reasoning, which rules out that
opening variant.

Two finite Jev ballots reviewed the same 24 existing reasoner proposals.
When the exact clickable request appeared in its own question, the ballot
kept at least two alternatives in 16 of 18 proposals graded fully faithful.
It rejected the unsolicited third alternative in three cases while retaining
both named alternatives. That count measures filtering only. It does not
verify every retained request. In the known source substitution, the ballot
accepted both recording options even though the user asked for a transcript.
The earlier ballot, which put the requests only in shared state, kept at
least two choices in one of the 18 faithful proposals. Neither ballot is
qualified. Any subsequent candidate must preserve explicit actions and
reject source substitutions while retaining valid choices.

The requested and returned decision model was Jev 1.14.0 through the
configured TypeSafe gateway. The paired opening used 106,602 input and
13,209 output tokens across 84 votes. The shared-state and exact-request
reviews used 18,080 and 17,511 input tokens respectively, with 1,692 output
tokens each across 24 votes per arm. Cached input and cost were unavailable.
These are development results on opened cases.
