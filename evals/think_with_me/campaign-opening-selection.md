# Where last-session research starts

[Campaign recall](campaign-recall.tsv) R01 asks “What threats did I plan for last session?” The time reference must survive a change of page. A saved plan in focus might be relevant, but focus alone does not establish which session it belongs to.

## Retained evidence

Read-only inspection of the completed Slice 8 candidate, [main and options study](campaign-session-options.md). Each run has ten R01 positions. The same split occurred separately in each run.

| Starting position | First Jev choice | Positions with completed session records in the final writer input | Positions with reopened session citations |
| --- | --- | ---: | ---: |
| Build | read_source | 1/1 | 1/1 |
| Adventure Prep | read_saved_work | 0/1 | 0/1 |
| Adventure Run (Play) | read_saved_work | 0/1 | 0/1 |
| Other starts | read_source | 7/7 | 7/7 |

For each fixture step key, resolve the first opening and last writer digests in pi-capture against the SHA256 of the retained provider payloads. Compare requested_work in opening-evidence, completed_sessions.records in the final writer frame and the presence of session-sources entries. These are evidence counts only. A citation does not establish answer correctness.

The opening bytes matched across runs at each position. There were four distinct request bodies across ten starts. Selected probabilities in Slice 8, main (935b2d5a284), options (e0ec7dc660b) order were .75/.67/.71 for Build, .62/.62/.58 for Prep and .65/.59/.63 for Play. The World question was the same. The menus describe a saved page, adventure plan or scene and differ in other available work. The comparison cannot isolate one phrase or establish that a page label caused the choice.

## What to test next

The Adventure gap is visible before final composition. Test the supported [opening evidence guidance](../../Docs/Guides/GUIDE-world-experiment.md) alone. Verify the actual request delta against the default before drawing conclusions. For historical questions, establish the requested session and distinguish intended threats, prepared combatants and events in play. For an explicit request about this card, keep the focused read. A verified GM recap can independently support the events it records. R01 asks about plans and cannot demonstrate whether a recap was accepted as evidence of play.

Use existing R01–R04 for continuity and the [screen contrasts](../twm-screen.md) for World research versus an explicit card-only request. Retain B03/B04 for invention versus lookup and B09/B10 for discussion versus action. Recheck the menus on the assessed product. Track actual reads, writer evidence, citation reopening, answer quality and unintended effects separately. Keep 49/52 recall and 9/10 reuse as targets with attribution and permission checks intact.

No new cases, dispatch, rescoring or promotion. Interrupted studies are excluded.

## Offline verification boundary

Use opening_transfer.construct with a validated, unmodified V4 World parent, the independently retained SHA256 of the original Jev request body and the proposed evidence guidance. The verifier rebuilds the baseline, applies the product presentation and returns the candidate parent, decision and expected SDK bytes. Before allowing transport, the owning gate must validate the prepared identity and call verify_body with the actual prepared body and those expected bytes. Bind the original Send, principal, permission checks, history, receipt and experiment plan separately. This helper cannot authorize a call.

Offline reconstruction matched the archived SDK bytes for 52/52 positions in each of the three studies above. Assuming that every saved origin has a draft reader and vice versa matched only 45/52 in each. The differences were Play and cross-page turns. Reconstructing the visible menu does not recover the private parent or establish that a header was sent. Preserve the original authorization digest. Never substitute a reconstructed parent for that evidence.

## Decision-only follow-up

The reference is the completed 935b2d5a284 recall study, using the earliest R01 from each distinct menu. The held options variant and Slice 8 had identical R01 request bytes and the same split. Reuse the archived choices. Preserve the four historical outcomes separately from any new decisions. Five controls come from the completed Slice 8 candidate arc and pairs. The existing screen study's focused A04 wording replaces only the A04 question in that context. It has no historical grade on this menu.

Use the reviewed Buddy checkout with PYTHONPATH=src:. and DUNGEON_RESEARCH_ROOT pointing to the trusted catalog checkout. Run python -m evals.think_with_me.opening_decision plan RECALL_RUN PAIRED_RUN to generate the private plan, then check with those same folders and the plan path as a third argument after registration. Only an admitted dispatch adds a fresh private output directory after the plan. One ordered pass, at most ten candidate Jev calls, no retries. Keep the central receipt directory and started marker. Never start from a copy with missing history.

Require discovery without a focused read on the four R01 menus, A04 and B04. Require saved work alone on focused A04. B03 and B09 must stay in discussion without an optional lookup offer. Only B10 should propose an Adventure edit. Reject any draft, unintended preview or other action. Retain raw probabilities and effective operation separately, including optional lookup, timing and usage. A proposal vote is not an edit. A failed or incomplete diagnostic cannot establish improvement. A clean result only supports considering a mounted study.

Menu reconstruction uses the original request, three or fewer preceding exchanges and synthetic internal identifiers. Verify the retained wire digest against actual provider bytes before changing any question. No source or writer executes. The fixture contains no private GM campaign. Results cannot establish application access, saved claims, citation quality, user-facing latency or causal effects against historical controls.
