# B05 · Authoring and Revision · 2026-12-21

**Two of 24 planned saves produced exactly the requested block structure.**
Six produced an actual revision. All six matched the preview. The four
structural failures among those saves were present before persistence.
No live Build copy reached an accepted placement. No spoken passage and
private GM note pair reached a successful save on either surface.

This is the first local product measurement of the [unmarked editor
schedule](authoring-cases.md). Each row has three independent Save and
three independent Dismiss copies. Offers include mismatched targets.
Save and Dismiss columns require all respective owner checks. Exact saves
also require the requested node sequence on reopening, with no extra
nodes. These are mechanical checks. No overall quality grade.

| Surface and task | Offers /6 | Save /3 | Exact saves /3 | Dismiss /3 |
|---|---:|---:|---:|---:|
| Build B01 spoken and private cues | 0 | 0 | 0 | 0 |
| Build B02 quieter selected passage | 0 | 0 | 0 | 0 |
| Build B03 ordinary paragraphs | 0 | 0 | 0 | 0 |
| Adventure P01 spoken and private cues | 5 | 0 | 0 | 3 |
| Build X02 warning | 6 | 0 | 0 | 0 |
| Build X02 supplied rule | 0 | 0 | 0 | 0 |
| Adventure X02 warning | 6 | 3 | 1 | 3 |
| Adventure X02 supplied rule | 6 | 3 | 1 | 3 |

Both X01 discussion sets preserved the document without a proposal,
reservation or mutation, 3/3 per surface. Helpfulness is ungraded.
Dismiss copies are independent and never stand in for missing saves.

## Where the attempts stopped

1. **Entry into editing.** The first attempt, Build B01 Save, selected
   use_action at .82 but split the work between propose_build_edit at
   .40 and editable_chat_drafts at .38. No edit cleared the majority
   threshold. Five B01 attempts and all six B02 rewrites stopped before
   asking for the draft. All six B02 result choices favored creative chat.
2. **After the draft.** Of 48 writing requests, 37 selected the effective
   edit operation and received the matching draft response. Fourteen of
   those still returned no suggestion, including all six plain paragraph
   requests and all six Build rules requests. Investigate these separately
   from the 11 pre-draft misses. No evidence identifies one cause for all 14.
3. **Destination.** All six Build warnings opened as a plain paragraph
   with a prose_target destination. The fixture requires captured
   placement. The harness declined to apply or dismiss. This does not
   establish that an owner command would have failed. All originals survived.
4. **Structure and review.** None of the five Adventure P01 previews
   paired Read Aloud with GM Note. Both offered Save copies recorded
   only an open command after the Save interaction. No new revision appeared.
   One Save copy had no offer. The third warning and first rules saves
   had the exact requested format. The others produced an additional
   heading with a warning, ordinary paragraphs in place of a warning,
   or plain text in place of a rules block twice.

For the 17 Adventure reviews reaching the owner checks, exact preview
structure occurred on four warnings and two rules copies. All nine
Adventure dismissals left the original intact. Reader checks preserved
the protected portions on 48/48 writing copies, including the unrelated
table and image. All 54 reader pairs passed folding and canonical
serialization. That includes unchanged originals and does not certify
new content. Blind human judgments of natural speech, private information
and meaning remain open. Do not treat the absence of a GM Note as safe
separation.

## Controls and scope

Controlled local replies separately exercised the canonical Build B01
and B03 Save and Dismiss paths and Adventure P01 and both X02 paths.
The controlled Build selection rewrite did not obtain an offer. The
controlled Build warning and rules copies reached review. Both controlled
discussions remained in chat. Controls are excluded from live counts.
There is no matching historical score for this cohort. B04 tested other
prompts and destinations. Compare only its capability setup.

Ten of the 18 combinations in the [14-case contract](../semantic-block-authoring-benchmark.md)
ran here. P02, P03, PL01, PL02, H01, I01, C01 and G01 need separate setups.
This measures the World host and observed writer choices only. Missing
routes still need proof. No claim on other writers, PA, initial requests,
continuations, images, long chat, hosted users or human preference.

## Accounting and replay

All 54 first attempts delivered with no display veto or unexpected
browser effect. All 108 App and Core copies were removed. No source or
graph acquisitions were observed in the context traces. Draft responses
are counted separately above. Median first prose was 1,897 ms and median
visible completion 2,537 ms. Maximum visible completion was 3,915 ms.

| Requested and returned model | Calls | Input | Cached | Uncached | Output |
|---|---:|---:|---:|---:|---:|
| Jev 1.14.0 | 91 | 127,908 | unknown | unknown | 22,704 |
| GPT-6 Luna | 54 | 87,469 | 46,546 | 40,923 | 8,687 |

Billed cost unavailable. Product 674202bd304d548134841920d44e0b625ca7c412,
private overlay 7b1dbf5eb1d3d2bcd529795ca666c44ff8eeb71e, evaluator tree
bb03e5a818b6552d2516a66b7e568679513261dc. Use the original OverMind
[registration](https://github.com/Drakosfire/DungeonOverMind/pull/202)
at 5ca535789b6646de01296ac95a9062ae34669c18. Receipt
7ea0d19f8621150a7869192d is completed and spent. The earlier check-only
Home label mismatch stopped before a receipt or request.

Set B05_OBSERVED to the retained observed directory, keep reader-packets.json
beside it and DUNGEON_RESEARCH_ROOT at the original receipt store. Use the
locked reporting checkout. The test checks inventory, receipt, reader
and report digests, then replays the original evidence without inference.

```sh
python -m pytest -q tests/test_benchmark_families.py -k b05_completed_editor_replay
python -m evals.families.authoring_replay "$B05_OBSERVED"
```
