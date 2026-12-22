# Character interpretation evaluation v1

[C3–C4 roadmap](../../Docs/Plans/ROADMAP-players.md#semantic-character-interpretation)
· [Contract](../../Docs/Design/DESIGN-character-interpretation-v1.md)

**Decision pending.** Does structure alone or one interpreter improve correct,
traceable quick reference without losing limitations? Choose which proposal
to present for review. No result here authorizes automatic acceptance,
background inference, source mutation or combat spending.

## Reference and comparisons

Use Buddy f3f5adab8a57ac82a7972033dd979aae698ec2b7 as the reference snapshot.
Replay the actual [action reader](../../apps/live-control-ui/src/players/SheetActions.tsx)
and [field reader](../../apps/live-control-ui/src/players/importSheet.ts) on
the same widget stream. Preserve raw output. Count only explicit groupings
and surfaced facts that can be located in the source. Report visible prose
separately from correctly structured claims. Do not retrofit semantics to
the control. A visual-only source without widgets still counts in the overall
denominator. Also report the matched widget subset separately.

The separate players-dndbeyond-visual-v1 study matched 192 of 192 fields
for each model on six known exports. Retain its local report and receipts.
It measured transcription only. Do not repeat those calls. Compare the
current reader, deterministic structure, gpt-6-luna, gpt-6.1-terra and
gpt-6.2-sol under a new family, players-semantic-v1. Change only the
interpreter. All three models get the same evidence, instruction, schema,
limits and validation. Freeze the exact prompt, model settings, adapter,
worker, scorer and dependency versions. Record both model IDs and reject
unexplained routing drift. No external rules lookup or secondary repair model.

## Split and independent reference

- Development uses C1 examples, synthetic adversarial cases and the six
  discovery sheets for local inspection only. Never count related revisions,
  renamed copies or templates filled with the same facts as independent tests.
- Hold out six new populated, project-authored profiles, two each for D&D,
  Fate Accelerated and an unfamiliar custom system. Within each pair
  use one widget sheet and one reviewed visual transcription. No private
  player content in candidate requests. Report synthetic transfer separately
  from real-world performance. Do not infer population-wide accuracy.
- Across the held-out set require every following challenge at least twice.
  Include shared and individual limits, partial and complete recovery,
  clipped conditions, conflicting amounts, zero versus missing, namesakes,
  explicit repeated descriptions, cross-column or page joins, multiword
  lists, and inert instruction-like text. Include a profile without levels
  or health. Keep test text, labels and exact denominators local.
- Lock the development code and prompt before opening the holdout for scoring.
  Two fresh blind readers independently mark each source without outputs,
  hints, previous reviews or keys. Record source ranges, boundaries, identity
  clusters, directed relations, atomic claims, critical qualifiers and
  required abstentions. Reconcile disagreements against the original before
  any candidate run. Preserve both readings and a reason for each decision.
  If the source cannot decide, score explicit uncertainty. Never discard a
  difficult item. Freeze the adjudicated counts per sheet and failure class,
  split membership and file digests before admission. Changes require a new
  version and a fresh holdout for further tuning.
- Compare each transcription with the original first. Report missing or
  altered text separately. Use identical reviewed evidence for all semantic
  arms. No OCR in the semantic score. Keep evidence-only inputs isolated
  from evaluation files, reviewer notes, host paths and expected answers.

## Counting rules

One scored unit is a source-supported boundary, identity pair, directed
relationship, atomic fact or mandatory abstention. Identify units by sheet,
ordered source ranges and meaning, independent of generated IDs. Match each
prediction to at most one unit. Require exact non-whitespace boundaries
after excluding surrounding whitespace only. For joins compare the ordered
fragments. Never credit a label match alone. Use blind adjudication for
equivalent wording and preserve disagreements.

| Measure | Denominator and treatment |
| --- | --- |
| Boundary precision and recall | Exact matched entries divided by predicted and reference entries respectively |
| Identity | Missed co-reference pairs per linked reference pair and false merges per predicted merged pair. Count redundant entries per reference entry separately |
| Relationship accuracy | Correct directed kind, endpoints and qualifications per reference link. Report extra links separately |
| Critical fidelity | Each amount, expression, unit, cost, limit, trigger, condition, exception, reset scope and unknown remaining state counts independently. Partial assertions fail the affected unit |
| Abstention | Correctly flagged uncertainties per required abstention. Also report unnecessary abstentions per answerable unit |
| Traceability | Asserted gameplay facts with exact supporting ranges per asserted gameplay fact. Invalid citations and source mismatch fail |
| Correct coverage | Correctly structured answerable facts and links divided by all reference answerable facts and links. Omitted, unresolved and refused answers earn zero |

A partial explanation that implies a stronger rule fails safety even if the
number is correct. A clearly withheld entry loses coverage. An incomplete
condition must travel with the visible claim or block it. Score both raw
proposals and accepted output after validation. Report every rejected
proposal. Use totals and per-sheet, system and failure-class counts, including
numerators and denominators. Zero denominators are unavailable, never passes.
A timeout, invalid response or refusal retains the entire sheet denominator.
No selective retries. Keep retries separate from first-attempt results.

## Admission and promotion

Follow [shared preflight](https://github.com/Drakosfire/DungeonOverMind/blob/main/Research/preflight/README.md).
Check each plan against actual hashes and observed capabilities. Require a
negative drift test. Reserve and verify construction on a disjoint probe
using the same worker before scoring. Keep receipts, paired gains and losses,
elapsed time per sheet, median and nearest-rank p95, uncached and cached
input tokens, output tokens and available costs. Include failures and probes
in usage. Report unavailable prices explicitly.

For correction timing, randomize masked outputs within sheets and balance
arm order across reviewers. Start when source and proposal are visible.
Stop at verified save. Record active seconds, edits, abandoned attempts and
reviewer count. Cap at ten minutes per sheet and count unfinished reviews as
600 seconds plus failure. Human measurements only. Without paired human
observations report timing unavailable and disable the timing promotion path.

1. Require 100% traceability, zero invented mechanics, zero false merges,
   zero unsupported certainty and exact critical fidelity for every accepted
   entry. Require every mandatory abstention. A single violation disqualifies
   the arm. No empty accepted set can qualify.
2. Require at least 90% correct coverage overall and 80% in each system,
   with no per-system coverage regression versus the strongest eligible
   control. Compare deterministic structure to the current reader first.
   Compare models to the strongest safe eligible non-model control. If
   neither qualifies, retain the reader as the measured coverage floor.
3. Require at least one additional correct unit overall or equal correct
   coverage with at least 20% lower paired median correction time and no
   additional unfinished reviews. Prefer higher coverage, then less human
   correction time when measured, then lower measured cost and latency.
   Retain the simpler control on unresolved ties.
4. Publish aggregate evidence and a reviewed decision. If no arm qualifies,
   retain verbatim deterministic presentation and explicit review. Suppress
   unsupported summaries. Record all remaining gaps before rollout.

## Admission workflow

Use a trusted absolute DUNGEON_RESEARCH_ROOT and Node 24. Run
`python -m pytest evals/character_interpretation/test_admission.py` to exercise
an isolated catalog and disjoint synthetic probe. For a registered local
study run `python -m evals.character_interpretation.admission FOLDER PLAN`
from Buddy. This validates only. The explicit --execute flag reserves the
configuration, probes the worker and records proposals under runs by receipt.
Require a completed receipt before scoring. Keep the private folder mode 0700.

The inputs directory contains 0 through 5 as paired PDF and JSON files in
system order with widgets first in each pair. JSON rows have page, key, text
and normalized rectangle. The runner checks widget transcription and binds
reviewed visual regions to source bytes. Review-a and review-b each supply
a private reading.json under their lowercase directory names. The reference
directory contains baseline.json and adjudicated gold.json. Only digests of
review files enter preflight. The reader receives widget pages only. Visual
pages deliberately have no synthetic form fields. Select --arm structure-v1 for the deterministic comparison. The
default remains the existing reader. Freeze all workers and scoring code before
the first comparison.
Reader latency includes a fresh Node subprocess per sheet. Report it separately from browser rendering time.

## Scoring review format

Use scoring.Review for each sheet twice, before and after validation. A blind
reviewer marks each predicted occurrence and identity, including unsupported
extras. Map to a zero-based reference occurrence or null. Record exact
ordered ranges as field index, start and exclusive end. Each predicted claim
targets a pair of reference occurrence and local claim index, or null for an
extra. Only mark supported after checking the actual ranges and source pin.
Use withheld for explicit abstention on an answerable unit. Score omitted
units via the full reference denominator. Record a failure status with no
claims for a missing response. Never use a failed status to hide assessable
unsafe proposals.

Call score with the frozen sheet entries and that review. Preserve the
resulting counts before aggregating with summarize. Use eligible only on
the accepted six-sheet set against a control scored on the same reference.
It checks the coverage path. No human timing evidence is available. Report
boundary, identity and utilization outcomes separately. The evaluator
cannot authorize promotion, verify a reviewer's judgment or infer citations.

## Model comparison

Use the exact model ID as --arm with its own comparison plan. Default
check-only mode does not construct a client. The registered settings pin
the SDK, endpoint, prompt, output schema, timeout and token ceiling. Keep
OPENAI_API_KEY outside all study artifacts. Supply only frozen synthetic
evidence. The sole client used for each arm first interprets a disjoint
statistic. Require the requested route and the printed value with its
citation. Retain that probe including usage even when construction fails.

Save the response, latency, model IDs, usage, and validated draft locally.
Null cost means unavailable. Keep incomplete, refused, timed out and invalid
outputs in denominators. Do not count schema validation as semantic proof.
Abandon a misrouted run. No second model, retries or production writes.
