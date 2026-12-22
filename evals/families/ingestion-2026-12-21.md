# B08 · Saved-page ingestion · 2026-12-21

**One of two original imports finished.** Both source files reopened
byte for byte after import. The World job stopped before publication.
Eight campaign entities published with exact source support. No campaign
relationship published. The diagnostic missed its completion target.

| Original page | Extracted nodes | Extracted edges | Published | Rejected | Verified new candidates |
| --- | ---: | ---: | ---: | ---: | --- |
| Mirathorn World | 45 | 44 | 0 | 0 | No decisions |
| Longmont campaign | 16 | 11 | 8 | 19 | 8/8 |

The first failure occurred after the fourth World extraction pass.
The [launch](https://github.com/Drakosfire/DungeonMindBuddy/blob/674202bd304d548134841920d44e0b625ca7c412/apps/live_control_server/services/build_worldbuilding_launch.py#L132)
stored null for an absent campaign. The [extractor](https://github.com/Drakosfire/DungeonMindBuddy/blob/674202bd304d548134841920d44e0b625ca7c412/src/graph_memory/extraction/graph_preview_runner.py#L393)
substituted an empty string. The [publication check](https://github.com/Drakosfire/DungeonMindBuddy/blob/674202bd304d548134841920d44e0b625ca7c412/apps/live_control_server/services/native_recap_preparation.py#L611)
refused the candidate with `candidate_document_scope_mismatch`.
The job remained in publishing with an empty decision journal at readback.
No recovery was attempted. Use a consistent representation for absent
campaigns and preserve rejection of genuinely different campaigns.
A separate synthetic reproduction exhibited the same failure.

Longmont's campaign ID matched throughout. All eight published nodes
reopened across 24 assertions and 19 distinct evidence references. The
journal rejected five candidates for unsupported new identities, four
for lack of exact support and ten for rejected relationship endpoints.
All eleven edges were rejected. These decisions warrant a source audit
before attributing lost relationships to extraction or publication.
Exact byte provenance alone does not establish factual accuracy.

## First-attempt accounting

Buddy 674202bd304d548134841920d44e0b625ca7c412, local operator, App
20261220_0293 and Core 0029_deletion_decision. Both jobs used source_import
and were queued as authored Markdown. The original World and campaign
pages were lore, with no recap. Requested gpt-5.4-mini, returned
gpt-5.4-mini-2026-03-17 for every call. Cached input was zero.
Costs are estimates from the pinned price table. Reader times include
publication and exclude fixture preparation and the independent audit.

| Page | Reader seconds | Calls | Input | Output | Estimated USD |
| --- | ---: | ---: | ---: | ---: | ---: |
| World | 43.030 | 4 | 45,328 | 9,346 | 0.076053 |
| Campaign | 28.664 | 7 | 19,242 | 3,806 | 0.031559 |

| Page and pass | ms | Input | Output | Estimated USD |
| --- | ---: | ---: | ---: | ---: |
| World actor | 9725 | 9308 | 1959 | 0.015797 |
| World location | 9123 | 9290 | 2009 | 0.016008 |
| World collective | 6313 | 9318 | 1233 | 0.012537 |
| World edge | 17000 | 17412 | 4145 | 0.031712 |
| Campaign actor | 6473 | 2169 | 707 | 0.004808 |
| Campaign location | 3662 | 2151 | 570 | 0.004178 |
| Campaign collective | 4631 | 2179 | 791 | 0.005194 |
| Campaign edge | 6410 | 5825 | 1333 | 0.010367 |
| Campaign grounding 1 | 1311 | 2537 | 133 | 0.002501 |
| Campaign grounding 2 | 1278 | 2341 | 139 | 0.002381 |
| Campaign grounding 3 | 1519 | 2040 | 133 | 0.002129 |

The three grounding batches each contained twelve claims. Both disposable
database clones were removed. The [seeded control](ingestion-control-2026-12-21.md)
has different denominators. There is no comparable historical live score.
No PDF, OCR, timeline, identity snapshot, retrieval or hosted credit here.

## Reproduction and replay

[Buddy #8403](https://github.com/Drakosfire/DungeonMindBuddy/pull/8403)
at 660ff56e7125523fab742c83b3dae3233372cd5c and
[OverMind #204](https://github.com/Drakosfire/DungeonOverMind/pull/204)
at 96bcf1e8497e3f5d32a7cd5a895feda635fe1c53. Completed diagnostic receipt
`7494cf42861098d004249451`. Preserve this spent registration.
The [launcher](ingestion-run.md) mistakenly checks new execution eligibility
on replay. Use the dedicated file-only reader from this report checkout
with the same clean product, interpreter, environment, private folder
and registered research checkout. No credentials or database needed.

```sh
python "$report_checkout/evals/families/ingestion_replay.py" "$folder"
```

The reader checks the frozen plan, completed receipt, construction metrics,
original inventory and score, then recomputes both grades from the retained
records. Score SHA256
`26e56d7e70fdb4aa8585120ec0d0d3f5bdee99d83a0a1152a31095249e0db00e`.
