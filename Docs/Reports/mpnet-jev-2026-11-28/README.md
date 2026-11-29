# Live MPNet-seeded Jev comparison

All 186 turns were attempted across 31 pinned Q/D/F questions with the writer stopped at local transport. The arms shared Buddy’s evidence policy, which has no hard final packet token cap. Q16 at depths 10 and 20 stopped on trace-binding validation. All 47,963 citations in the other 184 packets reopened to exact pinned spans. The Core inventory was unchanged and the App clone was removed. Billed cost was unavailable.

| Arm | Writer-ready | Gold | Graph recovery beyond seeds and direct passages | Jev input tokens | Median writer tokens (est.) | Median / p95 |
|---|---:|---:|---:|---:|---:|---:|
| Ordinary Jev | 31/31 | 119/119 | 2 | 553,153 | 11,023 | 7.34 / 12.50 s |
| MPNet 10 | 30/31 | 95/119 | 12 | 574,709 | 9,170 | 7.31 / 13.73 s |
| MPNet 20 | 30/31 | 93/119 | 11 | 691,722 | 8,982 | 6.90 / 16.66 s |
| MPNet 30 | 31/31 | 93/119 | 7 | 998,261 | 7,749 | 6.98 / 16.70 s |
| MPNet 40 | 31/31 | 99/119 | 5 | 1,048,629 | 7,749 | 6.94 / 24.04 s |
| MPNet 50 | 31/31 | 101/119 | 5 | 1,093,422 | 6,506 | 7.05 / 15.50 s |

Depth 50 matched all 33 D items and missed 14 Q items and four Forest items. At depth 10, Graph reads recovered the unanswered transfer to Professor Tealeaf in D01. In WF01, every seeded depth recovered that the ditch fires caused the Forest to turn east. The [per-case comparison](comparison.json) includes missing Gold IDs, Graph contribution, exact citation counts, duplicate spans, reported usage, and paired latency deltas.

Keep ordinary Jev as the default. When this work resumes, trace where the 18 depth-50 misses dropped out before testing semantic hints as Graph starting points. [Registered experiment](../../Experiments/EXPERIMENT-CPU-Decision-Models.md)

## Retained trace inventory

The repository preserves the scored comparison. Raw prompts, receipts, and exact citation proof records remain in the Projects workspace. The original capture directory is `Projects/.codex/aw-journal-evidence/DungeonMindBuddy/.lavish/mpnet-depth/full-qdf/live-z5uTAY`. Look under `capture/members/<case>-k<depth>` for a case. These digests identify the supporting files if the capture is moved.

| Retained file | SHA-256 |
|---|---|
| `cohort.json` | `3b18b3f565b25dc9d2df057353f3d5911bd70035e8ae64cb75278a96977c6983` |
| `capture/members.json` | `ea2459b339d7f88547f91201f2ddf8fcdac26f1e937b4fe4208301eb8b25065a` |
| `fresh-citation-readback.jsonl` | `672f664738f8de98ef1ea0fbf96a74c3d640e33c8b12ac0044fe80d06b5bb4f8` |
| `experiment.patch` | `660a984e77b64ba262bf36e8f17f66dba5104144200c8d99fd82c2c6086d9121` |
