# Advice first changed the opening and left the evidence problem unresolved

**Hold.** All ten reuse answers began with discussion. Two blind readers agreed that six gave a concrete future use for each eligible option. Five of those six also passed the existing reuse checks. Keep the [mounted reference](campaign-context-recall.md#latest-supplied-group-experiment) at 47/52 and 8/10. No change to product settings, prior scores or release status.

## Comparison

[Buddy #8739](https://github.com/Drakosfire/DungeonMindBuddy/pull/8739) at `d3734a22b5c` and [OverMind #336](https://github.com/Drakosfire/DungeonOverMind/pull/336) at `006beaf060f` registered one combined instruction for prospective advice followed by facts grouped by record. We reproduced the original 16 SDK requests from receipt `9bab0d921bafe0d1eedbd52a` and reversed the change to recover the original bytes. The candidate used the same evidence, prior dialogue, schema and GPT-6 Luna fast at low effort. Receipt `bccb5c31061e98f81f7aa229` closed once with 16 original attempts. No control resend, retry, tool, effect or mounted journey. The comparison cannot isolate ordering from the rest of the guidance or sampling.

| Final writer measure | Retained | Candidate |
|---|---:|---:|
| Reuse | 8/10 | 7/10 |
| Factual controls | 6/6 | 6/6 |
| Input tokens | 34,975 | 36,367 |
| Output tokens | 5,932 | 5,335 |
| Median provider duration | 2.532 s | 1.694 s |
| Nearest-rank p95 | 3.419 s | 3.427 s |

First prose median 1.072 s, p95 2.153 s. Candidate calls totaled 28.929 s. Dollar prices unavailable. The measurements come from separate runs and exclude the browser. No causal latency claim.

## What changed

Both content readers agreed on every outcome in opposite orders. Players and Statblock gained passes. The first loss was Adventure Prep, where the answer implied that a threat kept in reserve had appeared. Ingest recommended all six including four already used. The cross-page finish also offered all six and omitted every citation. That last answer shows how a creative opening can satisfy the separate future-use question while failing the original task.

A separate pair read the title, record class and exact quotation for each individual statement in opposite orders. All 30 quotes resolved to their authorized passages. No answer had both complete support and a reuse pass. The tenth answer with zero citations is missing evidence.

| Source | Fully supported | Exceeds authority | Insufficient | Split |
|---|---:|---:|---:|---:|
| Plan | 7 | 0 | 3 | 0 |
| Prepared roster | 1 | 4 | 4 | 0 |
| Scene note | 6 | 0 | 1 | 4 |

All four disagreements concerned insufficient evidence versus crossing source authority. They remain unknown. These are diagnostic grades separate from the frozen required-source checks.

A roster can show preparation. Whether a creature fought or stayed in reserve requires evidence about play. A single sentence often joined those facts under the roster citation. Short quotes also made some references to pairs or omissions impossible to verify. Before another wording change, check which premises can be verified from the full authorized passage, which require a second source, and which are absent entirely. Keep a recommendation optional and evaluate its implied history even when it sits outside a citation.

## Follow-up audit of the evidence already available

Two fresh independent readers in opposite orders assessed the same 30 statements with their original writer-visible records, attached selection and session grouping. They agreed on all 30 classifications. Each statement was read on its own. This asks what evidence was available to verify the words, without inferring model attention. The first panel's exact-quote grades and all original outcomes stand.

| Attached source | Its full passage suffices | Needs another same-session passage | Referent unclear |
|---|---:|---:|---:|
| Plan | 7 | 0 | 3 |
| Prepared roster | 4 | 4 | 1 |
| Scene note | 7 | 4 | 0 |
| Total | 18 | 8 | 4 |

All 14 previously supported statements retained support. Three additional roster statements and one scene note statement had support in their full passage. The new panel saw more context, so the difference cannot be attributed solely to excerpt length. No unambiguous statement required searching another session. Three uses of “both” and one of “it” remained unclear in isolation. The surrounding conversation might resolve them.

For each position, match the original writer records to the session ledger with writer_records. Bind the actual answer selections with claim_projector. Recompute _short_context and _related_indices from world_session_answers on those bound segments in original order. Check that each expanded quotation has exactly one match. Map the readers' required selection IDs back to the linked segments in that answer. All eight additional passages were linked under the same World, run and review revision. The helper provided the full passage for all 11 scene notes and five roster excerpts. The other four roster quotes were already complete. The three required plan links contained the full planned-threat list in their exact quotes.

This is an offline projection check. These isolated answers were never saved or reopened through a browser. Related links establish navigability, not which source supports a particular clause. Five answers had enough information across their cited records for every cited statement. One of those still recommended already-used threats. Four answers had an ambiguous statement and one had no citations. These figures cannot replace the reuse grade.

The next intervention should connect each historical premise directly to its record and name its subject. For example, cite preparation next to roster membership and cite the play note next to reserve status. Test the recommendation separately, including any implied prior appearance. More retrieval would not fix the demonstrated eight missing connections.
