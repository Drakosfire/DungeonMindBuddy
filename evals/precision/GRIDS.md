# Direct table lookup on automatic H

**Reject both ranking variants.** The independent title and header search
found each of the two unbound target tables at least once. It missed one
of three question–table pairs. Neither approach improved complete cases.
Keep these diagnostics out of the runtime. Hold automatic graph admission.

[OverMind #156](https://github.com/Drakosfire/DungeonOverMind/pull/156)
and [#157](https://github.com/Drakosfire/DungeonOverMind/pull/157)
pin the two comparisons. Both use the same 113 questions and H plus one
support pass. The reviewed L reference is 429/440 groups and 104/113
complete. The prior H section expansion reached 384 and 80.

| Lookup | Hits | New tables | Target pairs | Groups | Complete | Median tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Support only | — | — | — | 379 | 76 | 12,754 |
| Title and body | 226 | 131 | 0/3 | 379 | 76 | 13,396 |
| Title and distinct column cue | 148 | 92 | 2/3 | 380 | 76 | 13,277 |

Hits count table occurrences including overlap with earlier stages.
Tokens use page labels and actual blank lines. Neither trial lost a group.
Reported groups require every physical unit of one accepted alternative.
They do not establish row interpretation, rule ownership or attribution
correctness. A target pair counts one unbound physical table per question
across all alternatives. The lookup sees only the question and index.

- Receipt 93a53f79a64a4edb6d1785cc returned two results on
  every query. Nine unbound grids returned themselves
  in a separate construction probe using their own text.
- Receipt cc842091fc58d9560b6e7146 had 28 abstentions and 216 header
  cell cues. Eight unbound grids passed the same self-lookup probe.

Both constructed 243 grids with 9,352 cell addresses and 705 column-header
cells. The adapter checks the native page, reference inventory, source key,
span dimensions and the rendered H body. It uses flat passage labels,
including provisional ones. It never assigns a parent. A held grid is
available as a whole source for inspection only. Cues are traceable to the
native cell, without admitting any inferred row tuple or semantic edge.

## Reproduction

Use only for a justified repeat. Copy grids.json or grid_headers.json
and add repeat_reason. Use the Buddy environment with a local o200k_base
cache and trusted OverMind checkout. ARCHIVE contains 3B-full-srd and
3D-precision. OUT is a new private report file. The second plan requires
the flag. No model, OCR or extraction runs.

```sh
python -m evals.precision.grid_audit "$PLAN" "$ARCHIVE" "$OUT"
python -m evals.precision.grid_audit "$HEADER_PLAN" "$ARCHIVE" "$HEADER_OUT" --header-first
```

Reuse the recorded scores. No further ranking tuning on these questions.
