# R7 • Build authoring

The shared route bar and surface contribution remain the only persistent rows. New page groups Blank and Import, the folder opens Build documents, Toolbox opens Rules, Statblocks, Link node and Images. The existing editor owns selection formatting and keyboard shortcuts. Page details holds layout, headings when present, deletion and narrow title editing. The legacy context sidebar, manual extraction workflow and separate header no longer occupy the writing surface in this variant.

## Controlled activation

Serve App through 0252, the R4 worker, R5 writer and R6 receipt endpoint together. Set DMB_BUILD_AUTOSAVE=1 on the server. Build the UI with VITE_BUILD_AUTOSAVE=true, VITE_BUILD_RECEIPTS=1 and VITE_BUILD_AUTHORING=1 for an authorized cohort. Verify World access and a registered campaign. Use a new ordinary authored page, confirm Saved after typing and zero work before deliberate processing. Import retains its previous policy. Existing pages stay on their recorded policy. Legacy requests support lookup without replay. No new migration.

To roll back rebuild without VITE_BUILD_AUTHORING. The compact surface also requires the receipt flag. Keep the receipt endpoint and enrolled writer available. Resolve pending first allocations before disabling new enrollment in the frontend then server. Keep drafts and operation records, do not clear storage or change enrollment on existing pages. Removing VITE_BUILD_RECEIPTS separately hides its UI. The New page, Open and Toolbox consolidation from #7488 stands independently.

## Rendered evidence

Chromium with a synthetic persisted recap, local identity and World fixture, disposable PostgreSQL, Vite and loopback application server. Each row measures the paper top from viewport origin including both bars, borders and spacing. Whole CSS pixels, rounded. Available height is viewport minus paper top. Before is the pre-R7 paper edge, including the old header but excluding its internal formatting block. This understates reclaimed space. The floating conversation launcher no longer reserves a separate row.

| Viewport | Before | After | Share | Canvas | Horizontal overflow |
|---|---:|---:|---:|---:|---:|
| 1920 × 1080 | 248 | 80 | 7.41% | 1000 | 0 |
| 1440 × 900 | 248 | 74 | 8.22% | 826 | 0 |
| 1180 × 960 | 248 | 79 | 8.23% | 881 | 0 |
| 942 × 952 | 278 | 78 | 8.19% | 874 | 0 |
| 820 × 768 | 317 | 63 | 8.20% | 705 | 0 |
| 601 × 720 | 356 | 59 | 8.19% | 661 | 0 |
| 600 × 720 | 349 | 59 | 8.19% | 661 | 0 |
| 390 × 844 | 461 | 70 | 8.29% | 774 | 0 |
| 360 × 740 | 482 | 61 | 8.24% | 679 | 0 |
| 320 × 640 | 482 | 54 | 8.44% | 586 | 0 |

The smallest case is about one pixel above the target to retain 24px targets. Normal writing had no missing action row or extra reserved band. Titles and campaign summaries can ellipsize. Open the target to inspect the full selection. At 600px and below routes collapse behind the compass. High text scaling, expanded menus, recovery and active navigation can occupy more height. Tested default, deep teal and Wayfinder with original and dossier pages, long title, sky accent, 125% root text at 590×480, keyboard menu navigation, Escape and selection formatting. Accessible names and status roles were checked programmatically. No independent GM, screen reader hardware, production account menu or live provider trial.

## Behavioral checks

- New starter persisted after a pause. Twenty saves reached revision 21. Campaign and session metadata reached 22. Adventure and Graph return preserved the page. The final dirty edit flushed at 23. No processing before Process. Lost acknowledgement after reservation, cleared storage and reload recovered the same queued operation. One execution, seven deterministic passes and journal counts of one published, one deferred and one rejected. Verified evidence URL and separate reader authorization tests.
- Editing revision 4 into 5 during processing prevented stale publication. A two-client conflict protected the local copy, preserved the remote commit and blocked processing. Lost write acknowledgement, offline edits, edits during saves, continuous typing and undo/redo exercised the existing persistence boundary. HTML 502, malformed JSON and access loss triggered no dispatch.
- Markdown import preserved destination and content under the existing policy. All four Toolbox entries opened their production tools. No live asset generation. Focused tests cover historical and pending recovery, current World links, navigation and receipt identity. Automated checks and visual assessment cannot establish unaided GM comprehension.

R8 should consume authorized receipt and evidence identities, open the exact source after reload, group held and corroborating evidence, and pass only a verified campaign, session and source revision to Adventure. Recheck denial after World and membership changes. Keep legacy adoption and quality experiments separate.

## Hosted activation

Dockerfile.production enables the three frontend settings. After App 0252 the production ASGI worker defaults DMB_BUILD_AUTOSAVE to 1 at startup. An explicit 0 disables new enrollment. Keep container environment keys unchanged during App cutover. For a UI rollback build with VITE_BUILD_AUTHORING=0. To stop new enrollment separately, set the build argument VITE_BUILD_AUTOSAVE=false and follow the allocation drain procedure above. Preserve the migrated database and use a compatible forward recovery image.
