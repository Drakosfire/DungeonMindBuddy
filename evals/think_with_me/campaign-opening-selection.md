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
