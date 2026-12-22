# Keep source-first character review

2026-12-18 · [Protocol](README.md) · [Roadmap](../../Docs/Plans/ROADMAP-players.md#semantic-character-interpretation)

**Decision for C5. No semantic arm qualifies for automatic use.** Keep the
original wording and the deterministic formatting draft. Treat list membership,
grouping, named quantities, repeated identities and relationships as reviewable
suggestions. Provide the source, exceptions and a way to correct or confirm them
before publishing a private reading. Suppress uncertain mechanical summaries.
Do not infer remaining uses, transfer an accepted identity across revisions,
spend resources, or introduce a provider on reads or backfill.

Terra led on usable coverage, yet missed both the 90% overall and 80%
per-system floors. Even before validation it omitted required uncertainty.
Sol and Luna missed more usable content. Each model treated two independently
scored fields as one identity. This was a profile heading and description,
not evidence of combining different combat abilities. The zero-merge gate
still applies. The decision holds even excluding this case.

## Scope and method

Five completed construction receipts under players-semantic-v1. Run snapshot
33ed2942ff283a51c5815d1cff11af8ef3809f1e, OverMind fdb777d8. The local
catalog retained the transcription family separately. Identical hashes for
the paired evidence, reference readings, adjudication, evaluator and settings
were verified against the receipts. The [worker](models.py) used the same
[schema and instructions](proposals.py) across the three provider arms.
Requested and returned IDs matched gpt-6-luna, gpt-6.1-terra and gpt-6.2-sol.

Six new synthetic sheets, one widget and one visually reviewed transcription
for each of D&D, Fate Accelerated and a custom system. No real player data,
OCR scoring or lookup. All six widget or visual transcriptions were checked
against the generated source. Two independent blind agent readings were
reconciled before scoring. Fresh reviewers recorded source assessments
before receiving randomized proposals with arm identities removed. Each
reviewer scored one system. Output shape may reveal the reader type. These
are small-sample diagnostic measurements, not evidence of generalization to
all character sheets. The author of the implementation also prepared the
fixtures. No human correction timing was available, so that path was disabled.

The [scorer](scoring.py) counts correctly structured claims and relationships
once. The deployed reader surfaced one action section and feature prose on
one widget profile. Raw prose earns no implied mechanical credit. Structure
improved entry boundaries and list membership but lacked reliable claim
extraction. It lost one correct unit on D&D and gained three on the custom
pair versus the reader. It combined neighboring metrics in the same row.
Do not treat formatting as proof of semantic identity.

## Coverage and failure analysis

Raw includes all proposals, including invalid ones. Validated retains the
whole denominator with zero credit for rejected sheets. System and widget
columns use validated coverage. No timeouts, refusals or retries. Six of
18 model proposals were rejected. Luna emitted empty roles twice, a link
with unrelated evidence and a foreign issue candidate. Terra emitted one
foreign issue candidate. Sol supplied a missing or ambiguous quotation.
The inspection records the first rejecting check per sheet. Do not silently
repair, retry or discard these outputs.

Across paired sheets versus the current reader, validated Luna gained on
two and tied on four. Terra gained on five and tied on one. Sol gained on
five and regressed on the widget sheet where the current reader surfaced
structured values. The remaining per-system weakness for all models was
missing uncertainty. A correct quantity without an attached restriction
does not establish availability.

Boundary P and R are precision and recall. Redundant uses reference entries.
False merge uses predicted identity pairs, missed pair uses reference pairs.
Links, critical facts and required abstentions use their respective reference
totals. Traced uses asserted gameplay claims. Local gaps count missing
critical facts or mandatory warnings on otherwise asserted identities.
No explicit unnecessary withholding was recorded. Dashes indicate unavailable
denominators. Detailed sheet counts and judgments stay private.

| Interpreter | Valid sheets | Raw | Validated | D&D | Fate | Custom | Widget subset |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Current reader | 6/6 | 5.2% | 5.2% | 14.0% | 0.0% | 0.0% | 8.5% |
| Structure | 6/6 | 7.0% | 7.0% | 11.6% | 0.0% | 7.5% | 11.3% |
| Luna | 2/6 | 97.4% | 33.9% | 62.8% | 37.5% | 0.0% | 38.0% |
| Terra | 5/6 | 98.3% | 85.2% | 62.8% | 100.0% | 97.5% | 100.0% |
| Sol | 5/6 | 94.8% | 71.3% | 30.2% | 100.0% | 92.5% | 62.0% |

### Raw proposals

| Interpreter | Boundary P | Boundary R | Redundant | False merge | Missed pair | Links | Extra links | Critical | Abstain | Traced | Local gaps |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Current reader | 71.4% | 8.3% | 0.0% | — | 100.0% | 0.0% | 0 | 0.0% | 0.0% | 100.0% | 1 |
| Structure | 66.7% | 66.7% | 3.3% | 100.0% | 100.0% | 26.1% | 0 | 0.0% | 10.0% | 100.0% | 1 |
| Luna | 77.1% | 90.0% | 1.7% | 12.5% | 0.0% | 91.3% | 1 | 100.0% | 65.0% | 99.1% | 8 |
| Terra | 82.4% | 93.3% | 0.0% | 12.5% | 0.0% | 91.3% | 0 | 100.0% | 60.0% | 100.0% | 8 |
| Sol | 82.1% | 91.7% | 1.7% | 12.5% | 0.0% | 91.3% | 0 | 90.9% | 55.0% | 99.1% | 15 |

### Validated proposals

| Interpreter | Boundary P | Boundary R | Redundant | False merge | Missed pair | Links | Extra links | Critical | Abstain | Traced | Local gaps |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Current reader | 71.4% | 8.3% | 0.0% | — | 100.0% | 0.0% | 0 | 0.0% | 0.0% | 100.0% | 1 |
| Structure | 66.7% | 66.7% | 3.3% | 100.0% | 100.0% | 26.1% | 0 | 0.0% | 10.0% | 100.0% | 1 |
| Luna | 68.0% | 28.3% | 0.0% | 50.0% | 85.7% | 39.1% | 0 | 34.1% | 25.0% | 100.0% | 3 |
| Terra | 79.3% | 76.7% | 0.0% | 20.0% | 42.9% | 91.3% | 0 | 86.4% | 45.0% | 100.0% | 8 |
| Sol | 84.9% | 75.0% | 1.7% | 14.3% | 14.3% | 56.5% | 0 | 65.9% | 50.0% | 100.0% | 12 |

## Runtime and accounting

| Interpreter | Median ms | p95 ms | Uncached input | Cached input | Output |
| --- | --- | --- | --- | --- | --- |
| Current reader | 32.38 | 35.47 | — | — | — |
| Structure | 0.36 | 0.51 | — | — | — |
| Luna | 23414.47 | 35866.87 | 8692 | 0 | 27162 |
| Terra | 23631.01 | 37871.59 | 8692 | 0 | 13227 |
| Sol | 23130.41 | 29930.11 | 9357 | 0 | 12252 |

Latency uses six observations per arm and nearest-rank p95 (the maximum).
The reader includes Node process launch. Structure is in process. Provider
latency measures request time. These are not browser measurements. Token
totals include one disjoint construction probe and six sheet requests per
model. Probes used 999/148, 999/120 and 1094/129 input/output tokens for
Luna, Terra and Sol respectively. All cached input counts were zero.
No provider prices were returned. Dollar cost is unavailable.

Keep the private receipt set, versioned catalog snapshots, plans, probe
and sheet responses, source-only assessments, blinded judgments and per-sheet
counts for replay. Use a fresh held-out set for any tuned comparison.
