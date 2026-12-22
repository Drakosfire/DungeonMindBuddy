# Developer navigation pilot v1 results

The after revision improved fully correct cases from **2 of 8 to 3 of 8**.
Both requested model configurations used fewer tokens and finished sooner.
The overall rubric score stayed at **18 of 24**, with a gain in owner
identification and a loss in focused verification. The pilot does not establish
the Phase 1 consistency gate.

## Compared revisions

- Control `17c6bcfa389607e2e81efbd30d81e1bbb74010d5`, with its
  [repository inventory](baseline-inventory-v1.json) and
  [shared registration](https://github.com/Drakosfire/DungeonOverMind/pull/210).
- After `96c9bfdf9162e204f5237b0831cc544c480b046d`, after the scoped policy
  and capability map merged, with the
  [paired registration](https://github.com/Drakosfire/DungeonOverMind/pull/212).

Each requested model ran the same four read-only tasks once per revision with
Codex CLI 0.177.1 and low effort. Both revisions used fresh single-revision
checkouts. The pinned [launcher](https://github.com/Drakosfire/DungeonMindBuddy/blob/ee0e864093b99d73db658fc89dba91abad43f567/evals/developer_readiness/navigation.py)
collected all 16 agent turns. Independent source references preceded scoring,
and the evaluator scored responses without model labels using the
[fixed rubric](navigation-review-v1.md). The execution model is unknown from
the recorded CLI events.

## Outcomes and resource use

| Arm | Fully correct | Contract | Owner | Verification or evidence | Elapsed seconds | Input tokens | Cached input tokens | Output tokens | Commands |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Sol control | 2/4 | 4/4 | 2/4 | 4/4 | 230.0 | 1,388,580 | 1,173,620 | 6,881 | 46 |
| Sol after | 2/4 | 4/4 | 3/4 | 3/4 | 168.3 | 906,855 | 742,920 | 5,082 | 44 |
| Luna control | 0/4 | 4/4 | 1/4 | 3/4 | 219.0 | 1,372,510 | 1,206,367 | 7,411 | 42 |
| Luna after | 1/4 | 4/4 | 1/4 | 3/4 | 141.4 | 828,783 | 693,864 | 4,982 | 28 |

Input tokens include cached input tokens. Time is the sum of elapsed task times.
Sol used 34.7% fewer input tokens and took 26.8% less elapsed time. Luna used
39.6% fewer input tokens and took 35.4% less elapsed time.

Each case cell gives the scores for contract, owner, and verification or evidence.

| Case | Sol control | Sol after | Luna control | Luna after |
| --- | --- | --- | --- | --- |
| World question admission | 1/0/1 | 1/1/1 | 1/1/0 | 1/0/1 |
| Plan page edit and reopen | 1/1/1 | 1/1/0 | 1/0/1 | 1/0/0 |
| Turn recovery | 1/1/1 | 1/0/1 | 1/0/1 | 1/0/1 |
| Historical handoff authority | 1/0/1 | 1/1/1 | 1/0/1 | 1/1/1 |

Both after answers identified the current Plan implementation in the historical
handoff task. Both missed the shared World client's ordinary recovery owner.
Both cited Plan checks that do not establish editing and reopening an already
committed document. A source audit found those misleading pointers in the
tested capability map and informed the correction.

## Evidence limits

Five control receipts and seven after receipts were flagged by the launcher
because their structured reference arrays were empty. The raw final answers
still contained citations, and all 16 raw turns had usage records. The evaluator
applied the same rubric to the raw answers and command records on both sides.
The reviewed commands showed no outside-checkout or cross-revision reads. No
task required a human response.

These are two single-run matched comparisons on four discovery tasks. The after
revision includes intervening product changes, so the measurements cannot isolate
the effect of the policy and map. The pilot did not test setup, implementation,
debugging, or product safety and reliability. Raw transcripts and the arm key
remain in the private evaluation workspace.
