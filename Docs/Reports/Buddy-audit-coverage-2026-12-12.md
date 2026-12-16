# Buddy audit coverage, 12 December 2026

[Baseline](Buddy-performance-audit-2026-12-11.md) · [Delivery lanes](../Roadmaps/ROADMAP-world-first-authoring.md)

## Scope and next work

Continue the desktop audit across L1–L6, starting with PDF acquisition and confirmed permanent deletion in the World library. A1a belongs to the authoring thread. Track time to usable content, redundant reads and retained correctness checks. Reconcile all changed blobs and uncovered ranges before closing the audit.

Each entry records evidence at that revision. Later entries supersede earlier observations. Candidate commits are separate from main. Everything outside explicitly reviewed ranges remains open. To reproduce inventory, compare recursive Git tree paths and blob IDs against 767fe504f92. Count blobs containing NUL as binary candidates. Count LF-delimited lines including a final unterminated line in other blobs.

## 26f3795e7e16

Inventory uses the #6563 baseline 767fe504f92. 9,911 paths, 2,727,927 lines in files without NUL, 116 binary candidates and 13 removed paths. Match unchanged blob IDs before carrying evidence. Inventory is not semantic coverage.

### Reviewed ranges

* src/application_state/content/deletion.py 1–67. Keep the typed document lock, linked-record checks and preview stamp (1–52). Session admission locks the same object. Lost/stale approvals cannot erase a later saved or draft version. Keep ordered removal (53–67) because the object points at a revision and layouts point at revisions. Clearing the current revision schedules support withdrawal before removing the Page. #6831 and #6832 include forced rollback, two layouts, reserved Page, support withdrawal, stale draft, wrong World and owner checks. Outstanding: hosted final commit exercised only against disposable PostgreSQL, broader protection for linked objects requires #119.
* apps/live-control-ui/src/workspaceLifecycle/worldLibrary.ts 1–52. Keep the folder map, opening links, revision targets and paired cursors. Confirmed on-demand, World scoped reads via #6827, #6829, #6831 and #6832. Follow up on 13–24 because Sessions requests all runs and PDFs drain the full inventory. Do not credit the underlying API implementations as reviewed here.

### Dependencies

DungeonOverMind #119, DungeonMind #340 and WorldKeeper #21 coordinate World, graph and PDF deletion. #339 conflicts on migration 0026. Never install both. Buddy must implement and verify the locked local inventory and durable confirmation journal with the final adapter. Existing recovery remains available. No user data destruction for verification.

## addf296aae22

Inventory relative to #6563. 9916 paths, 2728724 text lines, 116 binary candidates, 13 removed since baseline. Relative to 26f3795e7e16, 21 paths changed (+863/-66). Reuse unchanged blobs only. Other changed ranges remain open.

* apps/live-control-ui/src/workspaceLifecycle/worldLibrary.ts 1–56 re-reviewed. Retain lazy folder dispatch, run revision + plan identity, exact draft links, paired document cursors and separate PDF continuation. Sessions and Statblocks still read full lists. Measure large-World costs and trace SQL before deciding pagination. PDF removal needs exact revision and digest, currently only href and label.
* apps/live-control-ui/src/api/liveApi.ts 4270–4287 retain optional latest-only filter for other surfaces and per-row World assertions. Library requires all active runs. Follow server filtering and projection size.
* apps/live-control-ui/src/api/retainedPdfRegions.ts 56–75 keep last-record cursor check, exact revision shortcut and digest match. Evidence #6834 pagination test and production PDF navigation. Inspect cycles beyond immediate duplicate at caller.
* src/application_state/world_catalog/purge.py 1–97 retain owner gate and exact whitespace checks. #6838 four PostgreSQL regressions. SHARE locks on three tables are global. Measure contention before activation and avoid external waits while holding locks.
* Candidate 32df65bf4b8c8d9f6277a17a4b9fc1d5b45b3b6e src/application_state/world_catalog/purge_journal.py 1–34. Durable independent pin, scoped by subject and operation, competing readback test #6840. Pending adapter integration. No production activation.

## f92ffb17e703

Inventory covers 9919 paths, 2728986 text lines, 116 binary candidates. Seven changed files from addf296aae22, including three new. See addf296aae22. Journal callback now on main. No other changes to reviewed ranges below.

Sessions list via library. Keep hosted access, exact source and manifest checks. apps/live_control_server/routes/play_runs.py 193–211 and services/play_run_registry.py 865–893 normalize and serialize including source_titles. src/application_state/play/repository.py 95–135 active only, latest filter optional. src/application_state/play/service.py 67–84, 218–226, 484–530 verify every aggregate and deduplicate pins, batched manifests. src/application_state/content/playable_admission.py 147–220 locks object and revision, checks identity, active/discarded status, SHA and bytes. Keep checks but batch reads under existing transaction. Library filtering trashed rows redundant if no other listing provider. Scratch test_sessions9867.py and sessions9867b disposable PostgreSQL median of five list calls, distinct historical sources 1/10/30 cost 5/23/63 SELECTs, 1/10/30 FOR UPDATE statements, 5.54/7.74/11.01 ms. Excludes HTTP and rendering. Next compare identical fixture, retain corrupt pin and historical tests.

## eb68c24404f6

Inventory covers 9920 paths, 2729105 text lines, 116 binary candidates, 13 baseline removals. Reconcile f92ffb17e703 against six changed paths. APP 0242 production workflow 49029392111 attempt 3, protected restore and migration passed. Release fingerprint deploy/production/app-fence-releases/f92ffb17e7035c11e43cc48ee6bb6ce47a2164af.sha256 line 1 retained as protected release evidence. #6842 production 49030262790 attempt 2. Signed-in library first empty folder then two existing sessions. Opened Crossroads and verified original run ID, Opening scene and Which path? No edits.
Reviewed src/application_state/content/playable_admission.py 147–278, content/repository.py 61–87 and play/service.py 68–99,489–531. Retain owner and SHA checks and stream distinct pairs to avoid buffering all retained Markdown. Five reads at 1,10,30 distinct pins vs 5,23,63 previously. 18 focused tests, sessions9867f and batch9867d. See #6842. Unchanged ranges and prior outstanding items carry over. Recheck multi-user lock contention for much larger histories. No claim of full file coverage.
Pending #6844 pins 5874a6450ee3a27918ef39fc5c4efe9f38f62763. Exact merged deps, uv lock check, 21 Buddy checks + five paired tests, both CI checks passed. Production hold for 0026 runtime role, see DungeonOverMind #119 comment 7660594265. Disposable native PG buddy-native-pins-9867 retained for paired integration. No user records.

## 83e7658d06d4

Inventory covers 9921 paths, 2729578 text lines, 116 binary candidates, 13 baseline removals. The 24 changed paths since eb68c24404f6 belong to A1a.2 (#6843). Implementation stays with its owner. Re-review changed ranges later. Earlier reviewed library and session ranges unchanged.

Stacked recovery candidate #6845 d7044a35e7a8 on #6844 5874a6450ee3. apps/live_control_server/integrations/dungeonmind/purge_recovery.py lines 1–96 private recovery only. Keep actor and UUID lookup, immutable preview and consent comparison, recovery-only native guard, independent acknowledgement callback, final digest comparison. Never hold journal row across adapter call. Test evidence recover9867c, joined-{world,entity,assertion,pdf_revision}. Receipt and cleanup are separate commits. No production exposure. Unknown outcome must retain claim. Next: pre-dispatch inventory and writer exclusion. Native role verification and approval remain with OverMind #119. Rebase after pins land.

## f6b11231b7b7

Inventory covers 9922 paths, 2729640 text lines, 116 binary candidates, 13 removed since baseline. New APP 0243 release fingerprint from #6846 retained for protected release, pending validation. A1a implementation remains with its existing owner. See 83e7658d06d4.
* src/application_state/pdf_statblock_review.py 1–51. Keep World-scoped reads, stable review order, immutable regions and revision-checked writes. Replaced redundant separate database connection for schema validation with same transaction. Local payload regions remain a deletion dependency even if not shown in picker. Artwork field may contain additional references and requires inspection.
* apps/live_control_server/routes/agent.py 3103–3148. Retain World authorization and binding revalidation. Removed unconditional public catalog scan and unrelated hash retention. tests/test_build_pdf_source_routes.py 285–328 covers empty, partial, missing, digest drift and binding change. 201-document counts in #6847.
* tests/test_hosted_native_graph_access.py 2065–2092. #6848 removed obsolete mock list method, supplies current assertion-bearing entity. Retain no-render check. Combined 36 passes in pdfreview9867combined.
* apps/live_control_server/services/threat_draft_store.py 522–578. Unresolved. Every list page loads and validates every nonarchived draft across Worlds while holding exclusive file lock. apps/live-control-ui/src/api/liveApi.ts 3284–3295 repeats requests per 100 rows. Check exact identity, archive and corruption constraints before optimizing.

## 328e5d5e336a

Inventory covers 9922 paths, 2729697 text lines, 116 binary candidates, 13 baseline removals. Since f6b11231b7b7 changes only #6849 report, store and test. APP 0243 succeeded 49031446752. PDF picker release 49032077616 verified empty drafts and populated PDFs on hosted Build. Artwork at extraction is copied JPEG bytes with region index. Keep its review dependency even if original withdrawal obscures it.
* apps/live_control_server/services/threat_draft_store.py 68–147,180–216,538–594. Retain store locking, UUID normalization, archive and version filters, containment and identity errors. Removed repeated path resolution for regular files under the lock. Still O(all drafts per request). 604 to 2 resolutions, 13.27 to 7.02 ms local. 58 focused store and two hosted tests passed. Production 49032609032 loading verified on three empty test folders. Populated list remains disposable evidence.
* apps/live-control-ui/src/buildSurface/BuildDocumentSelector.tsx 84–108,138–165,253–270,410–419,425–448. Outstanding multiple catalog requests regardless of category. PDF and text buttons labeled Delete currently trigger withdrawal. apps/live-control-ui/src/api/liveApi.ts 4641–4647 and apps/live_control_server/routes/agent.py 2724–2771 route confirms only withdrawal. Replace when exact permanent provider ready, preserve saved data.

## 6fb98c0bfaa9

Inventory covers 9,922 paths, 2,729,870 text lines, 116 binary candidates and 13 baseline removals.

* src/application_state/pdf_statblock_review.py 29–91. Retain the transaction lock and fresh statement snapshot to exclude concurrent draft saves during inventory. Check pending claims and completed World or exact revision claims on late saves. Keep identical uploads independent. #6850 passed 13 focused tests. Production verification remains open.
* src/application_state/mechanics_revisions/types.py 45–66 and src/application_state/combat_encounters/types.py 150–167. Retain accepted review provenance for request and snapshot integrity. A draft can change after acceptance. Check historical regions independently of the current draft before allowing deletion. Trace initial acceptance, subsequent revisions and combat copies through their writers and test concurrent saves.
* DungeonMind #340 and WorldKeeper #22 are the provider pair. Hold #6844 for native 0026 migration and runtime privilege verification. An ordinary writer failed on INSERT without receipt access in the disposable database. See [the reproduction](https://github.com/Drakosfire/DungeonOverMind/issues/119#issuecomment-7660594265). Rebase #6845 after #6844 lands. Keep production deletion disabled pending complete inventory, exact confirmation, recovery and cleanup verification.

## 365ef071f7fb

Inventory covers 9925 paths, 2730506 text lines, 116 binary candidates, 13 baseline removals. #6850 included in production deployment 49033715253. Signed-in Home through World library to A Wild Sheep Chase PDF a92a7d6f and the empty Statblock drafts picker verified. No live save, purge or publication tested.

* src/application_state/mechanics_revisions/service.py 51–106, pdf_portraits.py 1–58 in the same package, src/application_state/pdf_statblock_review.py 29–100, apps/live_control_server/services/statblock_saved_revision.py 264–313 and apps/live_control_server/routes/agent.py 3250–3275. Preserve validation of recovered requests and digests. #6853 removes one independent portrait transaction on append. Reuse the write lock in the request transaction, and separately fence initial portrait publication. 83 focused tests passed, hosted role fixture unavailable for one test. Retain manual revision fast path. Inventory is linear in World operation history and only runs during deletion checks.
* src/application_state/combat_encounters/service.py 159–192, adoption.py 245–277, scene_templates.py 123–140 in the same package. Keep independent mechanics verification and explicit adoption. Verify combat.encounter inserts and CAS updates at repository boundary, plus template historical snapshots and copies. An adoption receipt retains the locator and transitions. Investigate ownership of session copies before activation.

## f88b75b7dd06

Inventory covers 9925 paths, 2730712 text lines, 116 binary candidates, 13 baseline removals.

* apps/live_control_server/services/statblock_acceptance_reconciliation.py 107–205,223–355 and statblock_mechanics_acceptance.py 450–550 in the same package. Keep draft lock before nonblocking review admission. Inventory must check retained records even after APP session disconnect. #6855 independent review requested reverse order test and verified the fix. 65 focused tests passed. Files are keyed by draft only, so this check currently traverses every retained acceptance directory. Measure on representative stores before enabling deletion. No per-save scan.
* src/application_state/combat_encounters/repository.py 49–84,150–184, scene_templates.py 31–55,233–246 and src/application_state/play/session_encounters.py 350–377. Current and historical records contain frozen resources. Both initial session materialization and scene copies enter via insert_encounter. Save and adoption go through cas_replace_draft. Cover both with batched PDF reference checks and retain digest validation on history. Core holds 0026 and reader pins under #119.

## 5b05aae14b4c

Inventory covers 9926 paths, 2731177 text lines, 116 binary candidates, 13 baseline removals. #6853 and #6855 deployed in release 49035156955. Verified signed-in Home through World library to test PDF a92a7d6f, rendered page one, source controls and empty draft picker. This did not exercise live publication or saves.

* src/application_state/combat_encounters/repository.py 32–157,222–259, src/application_state/play/session_encounters.py 117–129,206–304,350–382. Keep full history separate from current picker and run receipts. The preview only returns saved mechanics on demand. Check exact reviewed regions once per write and skip database checks for ordinary actors. World inventory streams both current and historical rows and deduplicates per encounter revision. Cost remains linear in retained history. tests/application_state/test_combat_scene_templates_postgres.py 265–end verifies redacted history, session copies, stale updates and corrupt digests. 25 focused cases passed, extended redaction test rerun. Release 49035859712 succeeded. Signed-in Combat navigation and World switches verified on two empty test Worlds. No production mutation.
* Core #341 candidate 2c2a106f on synthetic PG16.15 verified reader/write and negative ACL rollback controls, see DungeonOverMind #119 comment 7661285571. Do not infer hosted privileges or owner approval.

## c3fcb4ee0e2b

Inventory covers 9926 paths, 2731360 text lines, 116 binary candidates, 13 baseline removals. Authoring #6857 shipped separately before this release.

* apps/live-control-ui/src/buildSurface/BuildDocumentSelector.tsx 64–133, 207–278, 304–313, 389–478. #6858 shares one category-aware loader. Keep fresh checks on direct deletion, current revision identity and local recent history. Same fixture page-only Recent/Pages 5 to 0 auxiliary requests. PDFs 1 on single page. Extraction list uses only associations and PDF review summaries. 44 focused checks plus 3 switching cases passed. Local rendered at 1280 and 680 px, signed-in production release 49036796225. PDF page 1 through library. First Recent view, PDFs, drafts, suffix search, clear and dismiss verified. Open issues include O(n²) duplicate page title classification, paginated catalogs eagerly joined after demand, and withdrawal wording.
* apps/live_control_server/services/native_graph_inspection.py 409–454 and src/application_state/agent_conversation/build_saved_statblock.py 10–48, native_execution.py 1289–1306. PDF passage support is pinned to admitted graph evidence. Check Core _pdf_deletion.py 65–115 for native protection. Do not count the same evidence twice. Confirm all other direct citations separately, including retained review operations. Investigate stopping evidence resolution once all requested passages have been found.

## f407935a7e8c

Inventory covers 9,926 paths, 2,731,635 text lines, 116 binary candidates and 13 baseline removals. The counts include authoring changes in #6860. That work remains outside this review.

* apps/live_control_server/services/native_graph_inspection.py 409–456 and tests/test_build_pdf_region_render.py 73–150. #6859 stops after the first admitted passage per distinct region. One match reduced two evidence reads to one. Two distinct matches took two reads out of three. Missing support required all three. Keep the final source epoch comparison. 29 focused tests passed including disposable PostgreSQL publication.
* apps/live-control-ui/src/buildSurface/BuildDocumentSelector.tsx 20–38,132–202 and BuildDocumentSelector.test.tsx 410–434. #6861 counts normalized titles per campaign. Median of seven local Node runs of the old and new label functions with 100, 1,000 and 3,000 unique titles in one campaign fell from 0.344, 17.398 and 153.858 ms to 0.016, 0.163 and 0.344 ms respectively. Rendering excluded. 44 focused tests passed. Local desktop showed both duplicate qualifiers and a plain title in the other campaign.
* Keep #6844 and #6845 gated on [the coordinated release](https://github.com/Drakosfire/DungeonOverMind/issues/119). The receipt access correction requires migration 0027. Do not deploy 0026 alone. Remaining work includes checking all saved references, combining owner-scoped inventories, confirming exact versions and testing interrupted cleanup before activation.

## PDF import and deletion through 78dd3a66b4b0

Inventory at #6873 has 9,930 paths, 2,732,493 text lines, 116 binary candidates and 13 baseline removals. Open coverage includes #6863, #6865, #6869, #6872 and the #6874 release fingerprint.

### Merged changes

* #6864 (483aefef94d6) apps/live_control_server/services/pdf_purge_inventory.py 1–54. One exclusive owner transaction for exact native revision checks across reviews, acceptance files, mechanics operations and current plus historical encounters. Retain separate locks for callers that inspect just one store. apps/live_control_server/config.py 45–67, routes/statblock_storage.py 1–11 and deploy/production/compose.production.yaml 40. Require configured artifact root for purge to exclude code fallback. Verify mounts independently. tests/application_state/test_world_catalog_postgres.py 558–end, test_combat_scene_templates_postgres.py 323–389 and tests/test_statblock_mechanics_acceptance.py 1246–1293. 13 focused cases passed. No shipped entry point. Reopen at consent, match exact bytes, native epoch and provider dependencies, bind journal before dispatch. Do not treat counts alone as authorization. Keep #6844 and #6845 held per DungeonOverMind #119.
* #6871 (d5bce9e9aa72) apps/live_control_server/routes/agent.py 2804–2850 and apps/live_control_server/integrations/dungeonmind/native_world_source_admission.py 438–481. Retain the pre-provisioning parse only when no head exists and recheck the binding before genesis. The pinned DungeonMind vnext_sources.py 592–602 validates before writing. tests/test_build_pdf_source_routes.py 1–82 and 335–end. Nine focused cases passed. Disposable PG16 route exercised 200-page first and subsequent uploads and invalid file rejection. Parser calls 2 to 1 in initialized Worlds. Median of seven TestClient runs with real parser, stubbed auth/storage and 1/200/800 blank pages respectively, 1.19/8.18/29.84 to 1.10/4.53/14.81 ms. BuildPdfPreview.tsx 116–160, 480–572 uses a local preview before retention. Inspect redundant retained-byte reads during review and reopening next.
* Deployment 49041514516 exposed a silent failure in signed-in Build. A damaged synthetic PDF rendered locally, then Extract returned to idle with no retained file and no error.
* #6873 (78dd3a66b4b0) under apps/live-control-ui/src. Keep admission and receipt reuse in buildSurface/BuildPdfPreview.tsx 122–162 and 407–430. Move upload checks to api/retainedPdfRegions.ts 1–34. Keep a nonempty fallback in buildSurface/StartPdfStatblockReview.tsx 55–90 and 129. StartPdfStatblockReview.test.tsx 134–201 covers retry and interrupted saves. Fourteen focused tests passed. The API guard rejected oversized files. The preview already stopped them before reading the file, so this added no transfer savings in Build. A local browser fixture showed readable text below Extract with keyboard focus retained.

### Unreleased deletion candidates

These revisions used disposable PostgreSQL 16 with candidate Core migration 0027. Recheck after rebasing. The production migration, reader and deletion gates remain separate under DungeonOverMind #119.

* #6866 dc0fee35395b6bc8b373070b01b309752531058d on #6844 86be768c9b7cfb15a6f1dd3b8a61547dcb193319. apps/live_control_server/integrations/dungeonmind/pdf_purge_preview.py 1–72, tests/application_state/test_pdf_purge_preview.py 1–107, Docs/Guides/GUIDE-local-world-storage.md private preview and deployment sections, ci/test-classification.json added test entry. Preview only. Real pinned providers on fresh disposable PG16 with corrected Core #341 schema 0027 passed after dedicated nonlogin role provisioning. No native writes from preview, no APP claim. Tests for new dependencies, paired uploads, native and local evidence, missing host counts, ownership and stale digest. Recheck actual host publication and shared-byte authorities before wiring. No integration on main until provider approval and rebase. #6845 recovery is a sibling and should land before #6866.
* #6867 736afff8d1ec11646239d07bc5aa36a26b2ece04 on #6866. Reviewed apps/live_control_server/integrations/dungeonmind/pdf_purge_preview.py and tests/application_state/test_pdf_purge_preview.py in full. Owner lock through durable insert. Fresh confirmation rejected changed head, late review, duplicate, wrong actor, same-byte alternative upload. Real PG16 through Core candidate 0027. Separate joined check against #6845 recovered the pending row as unknown before dispatch. Further work requires independent host dependency coverage, writer fences and resolution for nondispatched claims. Core confirmed-native-deletion contract lines 72–95 and vnext_sources.py 596–631 show revision-private bytes. Buddy routes/agent.py 2807–2851 and integrations/dungeonmind/native_world_source_admission.py 438–445 send raw bytes directly to native storage.
* #6868 at 093af5cb49de64fc96ae721cd07d8ff089a2921f on #6867. apps/live_control_server/integrations/dungeonmind/pdf_purge_execution.py 1–82 and pdf_purge_preview.py 1–130. tests/application_state/test_pdf_purge_preview.py 1–235. First dispatch holds fresh exclusive binding, references and unacknowledged matching journal row until native commit. Independent ack follows lock release. Seven PostgreSQL 16 cases against paired pins and corrected migration, plus joined #6845 repeat readback. No live action. Cleanup after verified receipt, pending refusal resolution, host dependency proof and hosted UX remain open. Recheck against merged main after release gates.
* #6870 ef33b45a1090213dcf94ec4e6af423519d42f32e after refresh #6845 121edd57e81f5c961d238522abba4b3eb8cf3a2e. Reviewed apps/live_control_server/integrations/dungeonmind/purge_recovery.py 1–140, tests/application_state/test_purge_recovery.py 1–203 and Docs/Guides/GUIDE-local-world-storage.md recovery and cleanup. Verified receipt committed before checking storage, no forced removal of late dependents. Cleaned marker releases World PDF fence only. 9 recovery checks, 7 joined through #6868 on PG16 candidate 0027 including single dispatch and double retry. Keep gated until #119. Still need refusal resolution, trusted host counts, hosted integration and actual controls before activation.

A stale preview after the journal commits can leave a World fenced. Absence of a receipt cannot prove that an interrupted operation will never commit. Obtain a terminal provider decision serialized with confirmation before releasing that fence. Also verify publication and shared storage dependencies on the host before exposing any irreversible action.

## PDF extraction and reopening

Inventory at 8f53e086f36c has 9,931 paths, 2,732,989 text lines, 116 binary candidates and 13 baseline removals. Review the authoring changes in #6877, #6878 and #6880 separately. The earlier open coverage still applies.

### #6876 at 3be4b094d6b6

Keep the latest exact document reader and page raster within one extraction. Continue checking source withdrawal and authorization per region. Reviewed `apps/live_control_server/routes/agent.py` 3000–3098, `services/build_pdf_region_render.py` 1–81 in that package and `tests/test_build_pdf_statblock_extraction.py` 441–end.

* Rendering and extracting text from the first ten pages of an 800-page blank PDF took **706 ms before and 380 ms after**. Medians of three local runs with Poppler, excluding database, network, OCR and generation. PNGs and text matched. Independent review also checked rotated and cropped pages.
* Five focused tests passed. A separate three-page route fixture with simulated authorization and empty OCR recorded three access checks, three PNGs, one parse and the expected incomplete response.
* Production deployment 49043823017 attempt two included #6873. Signed-in Build showed the export instruction on the same damaged PDF that had previously failed silently. Extract became available again and the World PDF folder stayed empty. The extraction timings are local measurements.

### #6879 at bdb272e636df

Keep catalog paging for browsing. A saved Build link now opens the exact public revision in the selected World. A matching browser shortcut restores its validated crop. A stale digest opens page one. Region rendering and validation still require a complete locator.

* Under `apps/live-control-ui/src`, reviewed `api/retainedPdfRegions.ts` 39–149, `buildSurface/BuildSurfacePage.tsx` 52–71 and 119–127, and `buildSurface/BuildPdfPreview.tsx` 164–180, 216–242 and 474–570. Removed the URL lookup effect and the redundant paging generator. Keep cancellation when the selection changes.
* In `apps/live_control_server/routes/agent.py` 2853–2915 and 3536–3549 retain native visibility, withdrawal, digest and page checks and the final ownership check. Both metadata and bytes come from the same scoped record.
* In the same 201-document browser fixture, opening the last PDF went from three catalog requests plus one download to **one download**. Both versions restored the same page-two crop and name. A withdrawn revision cleared the prior canvas. Production 49045216702 verified signed-in Home → World library → test adventure → PDFs → Build, matching date and hash suffix, and navigation to page two. No upload or edit.
* TypeScript, 23 UI checks and six backend cases passed. Reviewed `BuildSurfacePage.test.tsx` 7–11 and 246–282, `BuildPdfCaptureReview.test.tsx` 1–12 and 90–222, `tests/test_build_pdf_source_routes.py` 11–130 and 281–289 and `tests/test_hosted_native_graph_access.py` 272–275, 449–451 and 2354–2375.

## What prevents PDF deletion

**Review Event can retain evidence before Publish Event.** The UI sends the region to prepare. The server registers it in the Graph before returning the signed proposal. Editing or abandoning that proposal does not undo registration. Removing an entity or assertion also preserves independently owned evidence. Keep the blocker and explain it in the deletion preview. Investigate read-only preparation with the provider owners before changing the signed confirmation boundary.

[Disposable PostgreSQL 16 evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/6866#issuecomment-7662810639) used the #6868 candidate and Core migration 0027. Admit the same one-page PDF twice under distinct IDs. Preview the first, register one region through Buddy, then admit its embedded text. Check both previews after each operation. No final Event publication was needed.

| First admission | Graph evidence | Dependent revisions | Publication dependencies | Dependent citations |
| --- | ---: | ---: | ---: | ---: |
| Before registration | 0 | 0 | 0 | 0 |
| Registered region | 1 | 1 | 1 | 0 |
| Added reviewed text | 1 | 2 | 2 | 1 |

The second admission remained eligible. This isolates native checks with synthetic zero host counts. It does not establish production storage independence or authorize a purge.

* At 8f53e086f36c reviewed `apps/live-control-ui/src/buildSurface/PdfAdventureEventReview.tsx` 13–end and the following files under `apps/live_control_server/services` — `pdf_adventure_event_review.py` 90–176, `native_pdf_evidence.py` 1–186 and `native_threat_creation.py` 167–220. Keep independent checks before writing, the exact parent and the original confirmation packet on uncertain retry.
* Under `src/application_state/agent_conversation`, `build_saved_statblock.py` 11–50 and `library.py` 296–315 carry pinned evidence IDs and selected support. `native_plan_assertions.py` 248–291 and `plan_authoring.py` 971–1014 show why a saved Adventure link can depend on a turn and citation offset. Trace retained turns, historical pins and late writes before activation. A raw text search for the PDF ID cannot prove the absence of references.
* Core candidate `application/vnext/deletion.py` 66–end keeps evidence when deleting an entity or assertion. `infrastructure/postgres/_pdf_deletion.py` 44–118 counts native dependencies including derived text origins. Recheck these boundaries against approved pins and preserve [the open release gates](https://github.com/Drakosfire/DungeonOverMind/issues/119).

## 9a9fd07ccae0

Inventory against 767fe504f92 now covers 9,931 paths, 2,733,114 lines in files
without NUL, 116 binary candidates and 13 removed paths. Unreviewed ranges
remain open, including the authoring changes in #6882.

[Extraction history #6883](https://github.com/Drakosfire/DungeonMindBuddy/pull/6883)
replaces repeated neighborhood queries with one scoped snapshot. The live
schema check shares the connection. The validator skips already checked suffixes.
Reviewed `src/application_state/ingest/repository.py` 294–315,
`src/application_state/ingest/service.py` 431–493,
`src/graph_memory/ingestion/extraction_run.py` 214–289 and
`tests/application_state/test_ingest_run_postgres.py` 1148–1209.

Median local service milliseconds across nine reads of the final run, including
connection and schema checks. SQL counts cover only statements against
`ingest.run`. The scale check added 10,000 disconnected runs and ran ANALYZE.

| Runs | Statements before → after | Time before → after | After with extra records |
| ---: | ---: | ---: | ---: |
| 1 | 2 → 1 | 7.6 → 4.1 | 4.5 |
| 10 | 16 → 1 | 9.5 → 4.2 | 3.7 |
| 50 | 76 → 1 | 15.3 → 5.3 | 4.7 |

Twelve focused checks passed, including an incoming-only link, an outgoing-only
link, a cycle, a foreign malformed peer and transactional supersession. These
figures exclude browser and network latency.

### World deletion ownership and extraction history

At 54342274df89, read the migrated disposable APP schema at 20261212_0244.
Count base tables outside system schemas. Start with tables containing
`world_id` or `managed_world_id`. Add referencing tables one hop at a time
until no more qualify. Of 105 tables, 57 have a direct column, 30 more reach
one via a foreign key and three more take two hops. This measures reachability.
It cannot authorize deletion. A reference can mean shared use.

The remaining 15 need explicit handling before a World preview is complete.

| Tables | Required ownership check |
| --- | --- |
| `ingest.run`, `ingest.component_payload` | Match the source artifact, domain, campaign and session to the World. Block unresolved or contradictory source associations. |
| `media.asset`, `media.map_original`, `media.storage`, `media.visual_reading` | Check every consumer before releasing a stored asset. User ownership alone cannot select a World. |
| `application_state.index_graph_{sessions,bindings,operations,reservations}` | Resolve guest session authority separately. |
| `agent.conversation_erasure_file`, `content.first_save_allocation` | Preserve pending physical cleanup and prevent reuse of allocated document IDs. |
| `workspace.hosted_world_creation_attempt`, `workspace.hosted_world_creation_policy`, `application_state.schema_migrations` | Keep creator policy, attempt history and schema state outside content removal. |

Reviewed ranges in `src/application_state/migrations/versions/` at that base
explain why even directly keyed records need separate decisions.

* `20261008_0019_agent_command_resolution.py` 31–58 makes terminal resolutions immutable and protects occupied receipts. Count protected proof separately.
* `20261126_0198_conversation_retained_identity.py` 23–53 retains identity independently from conversation content.
* `20261202_0225_recovery_episode_reader.py` 40–70 requires the root turn gone and a trashed conversation or qualifying expired guest. Exercise ordinary conversation erasure in order before removing its World.
* `20260902_0005_ingest_run.py` 37–86 defines deferred links and unique indexes. Use the exact source predicate in `src/application_state/ingest/repository.py` 24–33 when reading history.

[Owner response on PDF Event preparation](https://github.com/Drakosfire/DungeonOverMind/issues/119#issuecomment-7662873848)
confirms that binding a retained region can be read-only. First publication
still needs the atomic path under discussion in Core #343 and WorldKeeper #24.
Check the Graph before prepare, after abandonment and after failed confirmation.
Preserve historical evidence and existing deletion holds.

## 891798ad9be8

Inventory against 767fe504f92 has 9,931 paths, 2,733,377 nonbinary lines,
116 binary candidates and 13 removed paths. #6885 belongs to authoring and
remains outside these reviewed ranges.

### Saved images

A staged image in Build requests metadata and then original bytes. Each
request used to try the owner's admitted Worlds in sorted order. For an
asset in the last of 50 Worlds that meant 100 ownership probes across
the pair. [#6887](https://github.com/Drakosfire/DungeonMindBuddy/pull/6887)
reduces those to two. No permission result is cached across requests.

Median milliseconds over seven local resolver calls with disposable PostgreSQL,
fixed candidate membership and a stubbed final authorization check. The asset
was in the last sorted World. The single-World case showed no speedup.

| Candidate Worlds | Before | After |
| ---: | ---: | ---: |
| 1 | 3.94 | 4.33 |
| 10 | 36.42 | 4.14 |
| 50 | 169.94 | 3.83 |

After authorization, [#6886](https://github.com/Drakosfire/DungeonMindBuddy/pull/6886)
reads original metadata and verified bytes together. Three media statements
on two connections became one statement on one connection. Median of 13
local storage reads fell from 7.37 to 3.36 ms for a 3,172-byte PNG and from
9.10 to 5.59 ms for a 788,082-byte PNG. Neither benchmark times the browser.

Reviewed ranges at this revision, with server paths under `apps/live_control_server/`.

* `apps/live-control-ui/src/media/useSavedMediaImage.ts` 1–50 verifies generation, identity and headers. Ready images without a requested digest can use the CDN.
* `services/hosted_native_graph_access.py` 152–170 and 1155–1212 builds the admitted owner set and checks the matched World again. `routes/media_images.py` 454–506 keeps metadata byte-free and the original private.
* `src/application_state/media.py` 84–122 and 194–216 checks the owner in SQL, then length and digest outside the transaction. Keep storage membership in the lookup. Tests in `tests/test_hosted_artwork_nonblocking.py` 1–end and `tests/integration/test_media_catalog_postgres.py` 136–165 cover event loop responsiveness, denial, revocation, one lookup, and corrupted bytes.
* `src/application_state/migrations/versions/20261016_0027_media_catalog.py` 14–42 defines asset and storage identities. Hosted ownership uses the exact `hosted_world:<world_id>` key. Local principal ownership alone cannot identify a World.
* `services/media_storage.py` 39–end binds a public CDN object to the asset UUID and verifies provenance. For deletion, reconcile uploading and unknown outcomes before releasing the local identity. Retain the receipt until external cleanup can be verified. The default Save path re-enters with a new HTTP client after already reading the original. Remove the repeated read without moving upload authorization or losing receipt recovery.
* `services/guest_release_preparation.py` 151–179 sanitizes originals into distinct release asset IDs. Trace guest release retention separately. Removing the original row cannot prove removal of these copies or of the CDN object.

## f18a5944734d

Inventory against 767fe504f92 has 9,931 paths, 2,733,636 nonbinary lines,
116 binary candidates and 13 removed paths. Changes from #6889 are outside
this review.

### Image Save

[#6890](https://github.com/Drakosfire/DungeonMindBuddy/pull/6890) removes
the recursive default-client call identified above. The staged original is
read and verified once. PostgreSQL returns the stored receipt directly from
the fenced update. The existing transaction still commits before the caller
receives the result. A ready asset returns without opening an HTTP client.

On disposable PostgreSQL, nine saves per revision with a 788,087-byte PNG
and simulated provider responses took a median 30.35 → 17.51 ms. Statements
touching media fell from nine to six. Original byte reads fell from two to
one. Remote latency is excluded. Nineteen storage and catalog checks passed.
The isolated Image Studio browser used a synthetic session, the real media
router and a simulated CDN. Details → Save image issued GET, POST, GET.
The library still showed Saved after reload and the row was ready.

Reviewed `apps/live_control_server/services/media_storage.py` 75–end,
`apps/live_control_server/routes/media_images.py` 506–end,
`src/application_state/media.py` 249–262 and 316–340, and
`tests/integration/test_media_storage_postgres.py` 1–116 and 177–222.
Keep fresh access checks around provider calls, exact receipt matching,
and reconciliation after a lost acknowledgement.

### Revoked guest copies still occupy storage

Replayed `tests/test_guest_release_storage.py` 62–104 on an isolated APP
database. After revoke, the public manifest and asset reads and the owner
restore all failed as intended. Joining the release to its pointer by World
and to its asset and publication receipt by release ID returned one revoked
release with all nine synthetic bytes, one receipt and a version-two pointer
whose release ID was null. The published listing was empty.

World preview must start from all release rows for the exact World. Count
assets by release ID and check pointers and receipts by World even when
no current release is selected. The manifest and copies are content.
A receipt still contains owner, native World and revision identities.
Account for each explicitly before removing the World. Never infer physical
cleanup from revocation or an empty public list.

Reviewed `src/application_state/guest_release.py` 438–454 and 479–end
for revocation and public read guards. In
`src/application_state/migrations/versions/20261120_0171_guest_releases.py`
72–102 and 146–169, restrictive references prevent a simple World cascade.
The public read guard and byte digest check remain necessary.

### Guest copy guard

At 562b550e60c6 reviewed `src/application_state/world_catalog/purge.py`
1–end. The existing guard refused guest releases and receipts but missed
a remaining pointer with no release. The managed World lock already
serializes ordinary pointer writers. See `src/application_state/guest_release.py`
30–43 and 374–436 for the lock and publication transaction.

The accompanying change keeps the existing single conflict query and
returns protected counts internally for an exclusively owned World.
All release states count. Revoked releases are a subset. Asset counts
are per release copy. A cleared pointer still counts. Foreign native
references or other grants take precedence and return no counts.
No image bytes, manifests or receipt contents enter this result.
The counts explain a refusal and never authorize a write.

Disposable PostgreSQL checks in `tests/test_guest_release_storage.py`
532–end cover a published copy, a second candidate, two copied assets,
one receipt and a pointer. Revocation changed only the revoked subset.
A detached pointer blocked separately. Foreign release and receipt
aliases each blocked independently. The guarded inventory has no live
route yet. Production deletion remains off.

### Guest preparation during recovery

At fb16fb702e86, a disposable journal claim under the exclusive catalog
guard could commit, then a previously prepared guest candidate could stage.
The next call to the guard raised a guest release conflict. This reproduced
a blocked local cleanup prerequisite without calling the native provider.

Reviewed `src/application_state/guest_release.py` 254–347 and
`apps/live_control_server/routes/guest_releases.py` 70–98. The owner check
must precede the journal read. The candidate insert now takes a fresh
read-committed snapshot under the World lock. It checks the managed World
and trimmed native space before any copy is written, adding no SQL round
trip. A pending operation blocks even after its receipt is recorded.
Completed World deletion keeps the identity retired. A cleaned PDF claim
allows new guest preparation. Keep publication recovery and revocation
available. If verified cancellation is introduced, update this predicate
alongside the other writers.

The accompanying PostgreSQL tests exercise a waiting writer, separate World
and space matches, no candidate after refusal, repeat catalog acquisition,
receipt before cleanup, and both terminal outcomes. The inverse order is
covered by the retained-copy guard in #6893. No native operation or public
release is needed for these tests.

## c23b3ddc2183

Inventory against 767fe504f92 covers 9,931 paths, 2,733,954 nonbinary
lines, 116 binary candidates and 13 removed paths. Authoring ranges
remain separate.

### Catalog changes during recovery

On disposable PostgreSQL, a confirmed pending claim followed by an
ownership transfer, a grant or a second inactive binding to the native
space prevented the original owner from reacquiring the cleanup guard.
Each case reproduced separately at this revision.

Reviewed `src/application_state/world_catalog/service.py` 120–131,
283–410, `hosted_creation.py` 128–164 in the same directory and
`src/application_state/index_graph/managed_world.py` 48–82. All paths
write through the catalog. For full writes, the existing binding delete
takes the table lock that conflicts with the alias scan. A fresh journal
check after that lock sees even a claim committed while the writer waited.
A refusal rolls back the metadata and binding together. Pending operations
reserve World and space. Cleaned World identities remain retired.

Grant-only edits use the locked revision and preserve the binding.
Changing grantor or expanding permissions checks the journal. Reducing
permissions or removing a grant stays available. Verified in the accompanying
`tests/application_state/test_world_catalog_postgres.py` 607–end, including
a writer observed waiting in pg_locks, rollback, release after PDF cleanup,
retirement and an unrelated revocation under a shared binding-table lock.
A future verified cancellation must also update this writer predicate.

Nine local cycles of removing and restoring two grants on a bound World
reduced median service times from 8.57 to 5.42 ms for removal and 8.57 to
6.05 ms for restoration. Cursor executions fell from 10 to 8 and 12 to 11
respectively. Both paths eliminated two binding writes. These measurements
exclude network and browser time.

### Hosted creation and receipt lookup at 698f439294d6

Inventory refreshed for 9,931 paths. Reviewed
`src/application_state/world_catalog/hosted_creation.py` lines 121–165
(create, replay, admission and receipt writes) and
`tests/application_state/test_hosted_world_creation_postgres.py` lines 73–154
(receipts, quotas, ownership and name conflicts). Keep the exclusive lock,
rate charge, allocation checks and Python whitespace and Unicode case folding.
Read only the owner's names on creation. Validate only the owned receipt
target on retry. Unrelated corrupt records no longer block this operation.
Leave policy and migration coverage separate.

With 250 foreign Worlds and nine create/retry pairs for distinct owners,
the last pair hydrated 258/259 existing records before and 0/1 after.
Local median service latency fell from 17.85/16.39 to 12.95/12.65 ms.
These are disposable PostgreSQL measurements. 23 product checks and one
timing probe passed. Both historical downgrade tests also failed using
main's tests and migrations at the unconditional 0244 downgrade refusal,
before reaching the 0169 target. Preserve that protection and isolate
historical migration tests in a separate test change.

### Admission migration tests at b9fd239ed7f7

Reviewed lines 45–62 of test_hosted_world_creation_postgres.py and
database_fixture.py lines 93–107. Both historical downgrade cases started
from head and failed before exercising admission. Reuse the serial empty
database phase to run against 0170 and its predecessor. Restore the prepared
database on exit. No production migration changed. All 25 focused hosted
creation PostgreSQL and HTTP checks passed, including both downgrade cases.

### Local World creation at e3a9f9424455

Inventory refreshed for 9,931 paths. Reviewed world_catalog/service.py
84–108, 299–324 and 335–369, routes/world_containers.py 60–90 and
test_world_catalog_postgres.py 269–342. Production routes to hosted creation.
Local creation keeps the exclusive lock, compares same-owner names with
Python case folding, and includes the base slug across owners. Only a unique
match loads a record with grants and binding. Unrelated corrupt grants no
longer block creation. Revision-one inserts reject generated ID collisions.

With 250 unowned Worlds and nine create/replay pairs, median local service
time fell from 12.16/10.80 to 8.16/7.54 ms. Last-pair existing records
constructed fell from 258/259 to 0/1. Name matching still scans local names.
18 focused database checks, one timing probe and five HTTP checks passed.
In disposable local Buddy, Home created Glass Orchard and reopened it with
uppercase and extra whitespace, leaving one switcher entry. Glass-Orchard
showed the conflict and kept that entry. POST results were 200, 200, 409.

### Registry filesystem remnants at be7e423f243a

Reviewed world_container_registry.py 1–13, 130–170 and 203–214,
test_world_access_control.py root fixture and call sites 22–325, and
test_world_graph_binding.py 156–181. The name-only first match had no
tracked callers and ignored ownership. Remove it and the unused filesystem
argument on the catalog permission wrapper. Keep explicit World IDs,
resource matching and denial mapping. Hosted authorization has a separate
signature and policy. 31 focused registry, grant and binding checks passed.
No user-visible latency claim for removing unused code.

### Signed-in World list at c288a73ca3ca

Inventory refreshed for 9,931 paths. Reviewed hosted_auth.py 672–690,
hosted_native_graph_access.py 139–164 and 1440–1490, routes/world_containers.py
30–46, test_hosted_native_graph_access.py 1546–1566 and 7920–7954.
The middleware serialized a full catalog that the synchronous route ignored.
Keep verified principal and exact request checks before dispatch. Pass only
a listing marker. Resolve the owner's current allowlist, admissions, records
and creation flag in the route. Preserve no-store and fail-closed behavior.
The projection still validates stored bindings and grants.

Eleven mounted HTTP reads with 75 admitted Worlds in disposable PostgreSQL
fell from 27.92 to 14.33 ms median, 16 to 8 cursor executions and two to one
catalog reads. No browser or network latency included. 28 focused checks
and the timing probe passed, including transfer before route read, malformed
requests, invalid admission markers, sanitized output and catalog failure.

### Hosted admission snapshot at 779eb6375479

Refreshed inventory for 9,931 paths. Reviewed hosted_creation.py 30–70,
hosted_auth.py 435–469, hosted_native_graph_access.py 152–171, 1188–1199
and 1466–1490 and test_hosted_world_creation_postgres.py 212–266.
The picker queried the same singleton on two connections. Read the creation
flag and currently owned, unrevoked dynamic IDs together in a single SQL
statement. Keep the capability and static-only authorization shortcuts.
On dynamic failure show only static candidates with creation unavailable,
or return 503 when no static fallback exists. Keep the final owner check
and the separate, locked policy check on creation. No cross-request cache.

Eleven local HTTP reads of 75 admitted Worlds dropped from 14.72 to 10.24 ms
median and eight to six cursor executions. This measures the mounted server
and disposable PostgreSQL. 36 focused hosted creation, admission and artwork
checks and the timing probe passed. Coverage includes disabled policy,
revocation, ownership transfer, fallback and dynamic-only failure.

### Open a signed-in World at f0eb3897a1a1

Inventory refreshed for 9,931 paths. Reviewed hosted_native_graph_access.py
179–193, 535–556, 1380–1387 and 1403–1443, hosted_auth.py 718–747,
world_catalog/service.py 243–256 and test_hosted_native_graph_access.py
2254–2299. Keep authoritative admission, fresh ownership at response and
a separate check before background source preparation. Share the existing
conversation owner query for admission and warmup. Move admission off the
event loop. Only the synchronous response needs the full record.

Eleven mounted requests for a dynamically admitted World among 75, excluding
background preparation, went from 13 to 9 cursor executions, two to one
full reads. Median 20.51 versus 20.39 ms is inconclusive for latency.
13 focused tests passed including transfers on both sides of the route read,
thread placement, selectors and conversation checks. Dynamic authorization
still enumerates all admitted IDs even for one requested World.

### Scoped dynamic authorization at 8e75f8b21aa4

Inventory refreshed for 9,931 paths. Reviewed hosted_auth.py 435–469,
hosted_creation.py 30–55 and test_hosted_world_creation_postgres.py
212–254. Preserve the static shortcut, current ownership, policy and revocation
checks. Bind only unresolved IDs to the dynamic admission query. An empty
set returns no grants. Collection and artwork enumeration omit the scope.

The mounted single-World probe among 75 admitted Worlds returned 75 IDs at
each of three foreground checks before and one per check after. Eleven local
requests excluding background work measured 19.06 versus 19.24 ms median,
nine statements each. No measurable latency win. 41 focused checks and
the probe passed, including mixed grants, partial denial and owner transfer.

### PDF ownership and upload at f7687ad13a1c

Inventory refreshed for 9,931 paths. Reviewed hosted_native_graph_access.py
562–585 and 1372–1379, routes/agent.py 2774–2851 and 3256–3273, and
test_hosted_native_graph_access.py 2396–2472. Keep ownership checks before
streaming, before retention and at read boundaries. Use the owner projection
for PDF gates. Keep full validation at verified World resolution. Move
admission, upload checks, binding resolution and hashing off the event loop.
Reuse the principal returned by the access check for publication.

Eleven mounted list requests against disposable PostgreSQL with 75 admitted
Worlds, stubbed data root, binding and empty native repository went from 24
to 12 cursor executions and four to one full metadata reads. Median 32.79
to 30.98 ms excludes native and network costs. 37 focused checks passed,
including transfer during upload, list and document reads, worker placement,
review, publication and exact saved portrait reads.

### PDF source binding checks at 5ed2032513f7

Refreshed 9,931 paths. Reviewed routes/agent.py 2774–2802, 2858–2921,
3541–3555 and services/managed_world_graph_projection.py 85–177.
The source resolver validates the exact World ID, root and active or
provisioning binding. Remove the extra full World load before listing and
reading. Compare the complete binding again after native reads and after
rendering on open. Preserve owner rechecks. A changed binding version
on the same native space now suppresses the list, document and crop.
The validation test stubbed a wrapper no longer used by open. Exercise
the shared reader boundary instead.

63 focused cases and one mounted timing probe passed. Eleven local list
requests with 75 admissions, real catalog and binding reads and a stubbed
empty native repository went from 13 to 9 cursor executions and one to
zero full World reads. Median 33.62 to 33.38 ms is inconclusive. This
probe includes binding reads omitted in the previous upload benchmark.

Review follow-up at cd60cbfcb910 reproduced two stale 200 responses when
ownership changed during binding revalidation. Check ownership last on list
and open. Both new tests now return 403. Final run passed 65 checks plus
the probe, nine statements and 36.45 ms median. No latency improvement
established. Separate checks do not lock the World through HTTP delivery.

### Saved PDF review consistency at 8fd4d0cb5e9

Reviewed apps/live_control_server/routes/agent.py 2774–2785, 2871–2934, 3015–3019, 3076–3090 and 3200–3212 plus tests/test_build_pdf_source_routes.py 238–305 and tests/test_build_pdf_statblock_extraction.py 176–279. Opening a review across two binding versions returned 200 in the regression fixture. Require one binding across open, replay, validation and save. Retain per-crop access and native reads for withdrawal and integrity. Two crops now take three binding reads instead of four (N+1 instead of 2N). 65 focused tests passed. Added and reran the early switch case verifying 409 before the second native read. Fresh extraction across OCR and provider calls remains separate.

### Fresh PDF extraction at 942ed2314e4

Reviewed apps/live_control_server/routes/agent.py 3071–3169, services/build_pdf_ocr.py 68–86 under that server, tests/test_build_pdf_statblock_extraction.py 169–399 and tests/test_build_pdf_source_routes.py 236–325. OCR can be remote. Preserve one binding through fresh extraction, rechecking after rendering before OCR, before generation and before writing. Four injected interruptions failed before the change. The fix avoids a stale OCR call, a generation call after revocation or rebinding, and a stale draft write. Stable requests add two binding reads and access checks before OCR and generation. No elapsed-time improvement claimed. 69 focused tests passed and the added between-crop drift integration case passed on rerun with one native read. Providers were stubbed.

Independent review also identified the incomplete model response path. Check access before returning missing details. All 70 focused tests passed including rebinding on incomplete output.

### PDF draft picker at 1980dddb7d8

Reviewed src/application_state/pdf_statblock_review.py 1–119, apps/live_control_server/routes/agent.py 3182–3227, tests/application_state/test_pdf_statblock_review.py 1–117, tests/test_build_pdf_source_routes.py 402–445 and the 20261111_0155 table definition. Preserve full region data on reads, writes and deletion checks. Project only distinct JSON revision and digest pairs for picker membership, keeping conflicting digests separate. 47 focused tests passed including World isolation, draft fidelity and rejection of a mixed digest.

Disposable local PostgreSQL, 50 named drafts, one revision per draft, 16 executions per query, median SQL plus psycopg fetch/decode on one connection. For 1 / 8 / 64 crops per draft the region field totaled 13,250 / 106,000 / 850,750 bytes before and 6,050 each after. Medians in ms were 0.19 / 0.57 / 3.65 before and 0.26 / 0.38 / 1.74 after. Accept the small single-crop overhead to bound repeated data transfer. These are query measurements only.

### Direct PDF shortcut lookup at 0e8a44a668b

Under apps/live-control-ui/src reviewed api/retainedPdfRegions.ts 1–149, workspaceLifecycle/worldLibrary.ts 1–56, workspaceLifecycle/WorldLibrary.tsx 1–65, buildSurface/BuildSurfacePage.tsx 46–124, BuildPdfPreview.tsx 474–535, BuildPdfCaptureReview.test.tsx 194–222, BuildDocumentSelector.tsx 74–110 and 444–479. The library already pages PDFs on demand. Build Recent can still scan all remote pages. Direct PDF reopening now enumerates local keys and reads only values whose JSON key starts with the exact requested revision. Return the earliest-page map directly. Preserve complete catalogs, local capture lists and server digest checks. In the direct-open fixture with 100 similarly prefixed siblings and two matching crops, explicit shortcut reads dropped from 102 to 2. 80 focused frontend tests and tsc -b passed. No elapsed-time claim.

### Build Recent PDF pagination at dcf606897ee

Under apps/live-control-ui/src reviewed api/retainedPdfRegions.ts 131–146, buildSurface/BuildDocumentSelector.tsx 76–106, 122–145, 202–260, 395–419 and 425–479 plus BuildDocumentSelector.test.tsx 160–188, 234–255 and 336–371. Recent previously fetched every PDF page. Retain the current World’s loaded revisions, cursor and loop detection in the existing picker state. Stop at the last required match. Search and the full category resume from the cursor. In a three-page fixture Recent now reads two pages instead of three and expansion needs one remaining request. A missing revision correctly exhausts the catalog. World changes restart at the first page even with a shared revision ID. 83 focused tests and tsc -b passed, then all three cases passed again with stronger World assertions.

Review follow-up: a failed continuation now allows a fresh authorized read when returning to Recent or reopening. The 503 regression brings the focused total to 84 passing cases. TypeScript build passed.

### Statblock file metadata at 5cf29b8b17e

Reviewed apps/live_control_server/services/threat_draft_store.py 65–216 and 538–594, routes/threat_drafts.py 95–121 and services/hosted_native_graph_access.py 802–819 under the same server, apps/live-control-ui/src/api/liveApi.ts 3286–3298 and tests/test_threat_draft_store.py 1634–1656. Use one non-following metadata check for regular draft files under the lock. Retain UUID canonicalization, link resolution and containment before checking link targets, embedded identity, archive filtering, validation and error handling. The new counter test first failed with six draft checks for three files. 60 focused tests passed after the change.

Disposable store with 101 matching and 50 other World drafts, two listing calls at offsets 0 and 100 with limit 100. The profile counted 608 then 306 stat calls. Nine-run local median for both pages went from 7.00 to 6.67 ms. No hosted timing inference. Each request still reads all active drafts. A summary index would need a way to preserve corruption detection and recovery across all writers.

### One statblock picker scan at aef11d60a97

Reviewed apps/live-control-ui/src/api/liveApi.ts 3278–3298, planSurface/components/SavedSceneStatblockPicker.tsx 1–40, workspaceLifecycle/worldLibrary.ts 28–35, buildSurface/BuildDocumentSelector.tsx 105–106 and 122–134, apps/live_control_server/routes/threat_drafts.py 95–121, services/threat_draft_store.py 545–602 and services/hosted_native_graph_access.py 802–819 and 1337–1347. Build, Adventure and the library collect all pages. Use one World-only picker request, project five fields and recheck hosted ownership after the scan. Preserve the existing bounded list for paginated callers. Sort the detached summaries outside the exclusive lock. A 101-match fixture with one foreign draft returned the same ordered selection in one scan (102 file reads compared to 204). Cost still scales with all active drafts, and one response now holds all compact matching rows. PDF acceptance separately reads only the first default page and needs review.

62 focused backend cases passed with local operator mode and disposable APP storage. The existing limit test initially hit hosted_auth_unavailable without local operator mode. Rechecked hosted access separately including revocation during the read. 84 focused frontend cases and tsc -b passed.

### PDF creature selection at d92123c3c2c

Reviewed BuildPdfStatblockReview.tsx 48–95, 136–300, 506–518 and 739–774, its tests 73–188 and 220–232, liveApi.ts 3286, server models/threat_draft.py 308–315 and 370–373 and routes/agent.py 3387–3439 and 3483–3524. Use the compact World list for manual acceptance so draft 51 is selectable. Clear missing or newly saved selections on conflict. Publish now skips the hidden manual list request on conflict and prompts for a deliberate retry with the current version. Focused UI checks passed (41), including versions 1 then 2 and zero manual reads on Publish retry.

Correction for Adventure coverage. planSurface/config/planSurfaceConfig.ts 1–26 and PlanSurfacePage.tsx 1045–1046, 1110–1118, 1167–1174 and 3088–3091 gate the inline picker. Its production toolbar remains paused by #6683. Test overrides establish component behavior only.

### Build picker request lifetime at 9fe16ee803d

Reviewed BuildDocumentSelector.tsx 85–138, 248–311 and 441–476, BuildDocumentSelector.test.tsx 41–103 and 260–327, buildNativeDocuments.ts 1–23 and liveApi.ts 4409–4411 and 4661–4665. Pass the picker cancellation signal to the publication lookup. Drop failed reads once unused so reopening retries them. Keep direct deletion stable during verification and retain successful lists. The cache fixture previously returned draft data for native documents and silently cached a failure. Use a valid empty native catalogue instead.

The regression failed on the missing abort signal before the change. Afterward, leaving the category aborted the first publication read, a 503 stayed visible without retrying in place, and returning recovered with one further read and no repeat PDF review fetch. This proves client cancellation only. 223 focused checks and tsc -b passed.

### Build publication payload at 74cdf507119

Reviewed apps/live_control_server/routes/world_mechanics_associations.py 1–59, services/hosted_native_graph_access.py 803–821 and 1339–1349, src/application_state/world_mechanics/service.py 59–69, UI api/worldMechanicsTypes.ts 1–43 and liveApi.ts 4409–4412, BuildDocumentSelector.tsx 105–107, 127–136, 220–226, 253–257 and 441–451. Keep latest-per-node selection and proof validation in storage. Build needs only World-scoped draft IDs and distinct revision IDs in first-seen order. Use view=picker on the existing authenticated GET, reject ambiguous selectors and recheck ownership after reading. Full records remain necessary for other callers.

The single publication in test_http_exact_proof_append_replay_and_reopen measured 1,529 bytes for the full JSON and 55 for the picker before compression. This saves transfer and parsing. SQL still loads full records and the picker adds a final ownership check. No wall-clock speedup claimed. 20 focused backend and 223 UI tests passed, plus tsc -b. The first database fixture had an expired ownership receipt. Used the current owned disposable workstream.

Review added liveApi.ts 1252–1257 and liveApi.nativeGraphExplorerAuth.test.ts 496–509. Hosted admission initially rejected the picker before fetch. Verified the exact GET with session cookies, no bearer and no caching. Extra selectors fail before fetch.

### World library confirmation at e469cdadd18

Reviewed UI workspaceLifecycle/worldLibrary.ts in full, WorldLibrary.tsx 1–38 and 100–end, WorldLibrary.test.tsx 1–39, 71–180 and 202–239, workspaceInventoryChange.ts in full and BuildDocumentSelector.tsx 411–414. The tree offers permanent removal for Pages, Adventures, sessions and saved statblocks. Existing Trash recovery and Build Page trashing remain separate. PDFs have links only and the World itself has no purge control. Native release gates remain open.

Use one local check at preview and confirmation for pending imports, Adventure edits and route changes. In three simulated history changes the old code sent a second request to commit after the selected item became active. Each now stops at one preview and clears confirmation. This guard covers this tab only. Server ownership, dependencies, versions and uncertain outcomes remain authoritative. 20 focused library cases and tsc -b passed.

### Library position after deletion at 3404978a653

Reviewed UI workspaceLifecycle/WorldLibrary.tsx 53–120 and 190–end, WorldLibrary.test.tsx 34–54, 71–150, api/liveApi.ts 4656–4662 and 4677–4693. Server workspace_lifecycle.py 128–166, workspace_documents.py 138–179 and 257–286, workspace_document_registry.py 403–448 and 700–731, src/application_state/content/pages.py 577–583 and repository.py 140–146. Page and Adventure cursors compare timestamp and ID values without looking up a deleted row.

The transient World key remounted the selected branch and later the previously changed branch. Remove the confirmed entry from the owning folder, preserve continuation and focus the neighboring link or folder. On uncertainty, discard the affected list on return to the tree. Preserve exact statblock retry. Two failing regressions now pass. Two Worlds with consecutive removals retain both lists with only their two initial reads. The boundary case continues with one additional read and no prefix replay. 23 library tests and tsc -b passed.

### Adventure session response at f0ccc46376c3

Refreshed inventory against 767fe504f92. 9,934 paths, 2,737,035 text lines, 116 binary candidates and 13 baseline removals. The 50 changed paths since 899b87d5c68 still need reconciliation.

Reviewed PlanSurfacePage.tsx 2448–2497, PlaySurfacePage.tsx 458–503, server routes/play_runs.py 193–255 and 344–440, services/play_run_registry.py 254–349 and 865–893, tests/application_state/test_play_runtime_world_runs_postgres.py 129–155, tests/test_world_play_runs_v2.py 741–759 and tests/test_hosted_native_graph_access.py 3552–3567. Preserve filtered latest lookup, explicit run opening, access guards and validated revision pins. Return six typed World session responses like the existing opening route. Remove the intermediate JSON-mode dictionaries that FastAPI would parse back into models.

Compared TypeAdapter validation and JSON output on identical validated lists of active runs with distinct UUIDs and default progress. Five batches of 100 iterations, median milliseconds per call before and after for 1, 30 and 100 runs were 0.0113 to 0.0026, 0.2806 to 0.0549 and 0.9261 to 0.1845. Equal output bytes in each pair. This excludes acquisition, HTTP and UI. 16 focused tests passed including hosted owner isolation, progress, rebase and exact list JSON.

### World library session history at 4f44157921d

Reviewed workspaceLifecycle/worldLibrary.ts 1–20, WorldLibrary.test.tsx 67–73 and 114–155, api/liveApi.ts 1784–1802, 3726–3759 and 4269–4286, api/types.ts 2993–3016, chrome/CompactAppNavigation.tsx 17–40 and 174–184. Server routes/play_runs.py 193–211, services/play_run_registry.py 155–169, services/hosted_native_graph_access.py 683–688 and 709–729, services/guest_build_access.py 279–281 and 312–323, application_state/play/repository.py 95–134 and service.py 489–526.

Request only the six fields needed for display, navigation, deletion and recovery. The existing active-only query owns Trash filtering. Keep full source checks, manifest validation, progress parsing and the original response for Adventure callers. Verify access again after the library scan. Reject mixed selectors and foreign session identities.

FastAPI TestClient with 100 synthetic validated records for one title (The Crossing), distinct UUIDs and default progress gave 60,232 bytes full vs 20,601 library before compression. With a 1,024 character ASCII note under scene:test in each record the same comparison was 164,132 vs 20,601. Ordered IDs matched. Database cost unchanged. Verified 17 focused backend tests including hosted and guest isolation, Trash and missing manifest, 261 frontend tests and tsc -b.

### Adventure session admission at ae9caf70efd

Under apps/live-control-ui/src, reviewed planSurface/PlanSurfacePage.tsx 2384–2489, 2499–2531 and 3014–3029, playSurface/StartRunPanel.tsx 132–190 and 375–489, and playSurface/startRunAttempt.ts 306–end. Keep the latest session recheck under the creation lock to catch another tab starting a session. Keep fresh source verification to detect changes after confirmation.

Reviewed playSurface/runbook/nativeRunbookProjection.ts 765–801, 862–876 and 912–977, playSurface/playRunEffectiveContent.ts and tiptap/markdown/markdownToTiptap.ts. Reuse one import for diagnostics and indexing in creation, both runbook versions and session edits. No cross-revision caching. The playRunEffectiveContent regression failed before and passed after, reducing four body analyses to two across origin and edited text. Lossy alignment still blocks admission. 125 focused tests and TypeScript passed. No end-to-end timing claim.

### Unchanged session text at 30fd042672d

In apps/live-control-ui/src/playSurface reviewed PlaySurfacePage.tsx 836–869 and 1197–1219, runbook/nativeRunbookProjection.ts 837–876 and playRunEffectiveContent.ts in full. The initial read admits the saved source. Later saves can start from an edited edition. After validating identity, origin and exact hash, reuse the displayed document and beats for identical text while adopting fresh edition metadata. Reverting edits still rebuilds from source. Two identity tests failed before and passed after. Unmodified sessions now use one projection instead of two. 126 focused tests and TypeScript passed.

### Adventure progress updates at e0c11c4cc5e

Under apps/live-control-ui/src/playSurface reviewed PlaySurfacePage.tsx 1236–1256 and 1386–1408, runbook/nativeRunbookProjection.ts 695–753 and 877–910, and runbook/v2RuntimeProjection.ts 146–173. Keep binding and scene membership checks before accepting progress. Note saves, rolls and navigation with unchanged choices now reuse the entire beat list. Changed selections update beat and scene relevance without slicing the document or rebuilding choices and options. Three regressions failed before and passed after. Verified selection removal, activation precedence, edited content and note recovery among 216 focused tests. TypeScript passed. No elapsed time claim.

### PDF creature review at b38ef8bb9f7

Reviewed apps/live_control_server/services/native_pdf_evidence.py and build_pdf_region_render.py in full, native_threat_creation.py 151–219 and tests/test_native_threat_creation.py 226–356 and 392–465. Reuse the extraction reader within one creature review. Continue authorizing and reopening each crop before reader reuse. Empty selections need no tools. Keep separate receipts for distinct regions and preserve source withdrawal checks. Event first publication remains separate under DungeonOverMind #119.

Two crops in two reviews yielded four reader constructions before and two after, with four opens. Eleven focused checks passed, including both signed review HTTP paths with loopback available. PostgreSQL readback was not rerun. Local text extraction on pages 1–10 of a synthetic blank 800-page PDF (400 by 600 points, full page, three runs with pdftotext) fell from a median 210 ms to 71 ms. This excludes authorization, source loading, persistence and rendering.

### Build PDF repeat capture at 8b90ef473e5

Under apps/live-control-ui/src/buildSurface reviewed BuildPdfPreview.tsx 116–467 and BuildPdfCaptureReview.test.tsx 87–158. Drawing already requests only the selected page. Keep its natural viewport and lazily share the PDF.js text request until navigation. Recalculate bounds per crop, discard cancelled work and clear rejected reads for retry. Gate restored selections on render completion. No text work on open. Two captures went from two text reads to one. 23 focused tests and TypeScript passed, including page change, retry and World isolation.

In the local PdfPages browser fixture with real PDF.js, dragging over two separate lines on page one returned First north then First south. Next page cleared the crop and the top selection returned Second north. The toolbar kept Capture and Next page accessible.

### Build entry without PDF tools at 56d5c7bee62

Under apps/live-control-ui/src reviewed buildSurface/BuildSurfacePage.tsx 1–146, BuildDocumentCreateControl.tsx 120–130, 295–300 and 563–end, BuildPdfPreview.tsx 487–end, BuildPdfStatblockReview.tsx 1–25 and ui/deferredComponent.tsx in full. Load PDF preview on Import, drop or retained PDF entry, and statblock review on its own route. Preserve parent close controls during loading and failure so the import dialog can be dismissed. Keep retry local to the tool.

Vite production builds with manifests, unique static JavaScript imports from index.html and BuildSurfacePage compressed individually at gzip level 6, fell from 573,508 to 554,035 bytes. The Build route chunk alone fell from 69.71 to 53.62 kB gzip. First PDF access pays a separate module request. Local browser with a synthetic operator session showed Page text before any PDF request, then a loading status and PDF picker on Import. Server logs confirmed only preview JS and CSS fetched on demand. Closing returned focus to Import and kept the editor open. 76 focused tests and TypeScript passed.

### Integrated verification and PDF statblock edits at ccdb6a7ce991

Deployment 49141598685 attempt three succeeded after two connection timeouts. Signed-in Home → World library → test World → Sessions opened the GM Table Guide, Town scene, Guz beat and scene notes (#6949, #6951). Progress writes remain locally tested. The retained PDF a92a7d6f opened directly in Build. Two page-one captures rendered. Next cleared selection and page two produced a fresh preview with 309 characters. Import showed the PDF picker and closing returned focus to Import with page two intact (#6954, #6956). No shared fixture edits. Creature evidence publication (#6952) is deployed but has only local test evidence.

Reviewed apps/live-control-ui/src/buildSurface/BuildPdfStatblockReview.tsx 25–107, 165–171, 205–212, 284–378, 427–465, 492–522 and 743–768, statblocks/editor/statblockEditorState.ts 58–80 and 131–146, selectedWorld/worldChangeGuard.ts in full. The immutable editor snapshot determines whether saved mechanics can be published or left. Share one comparison per editor state. Opening Developer tools previously invoked the review fingerprint five times and now invokes it zero times. A name edit triggers one review comparison. Editor-internal validation remains separate. 40 focused tests and TypeScript passed. Local synthetic browser review showed Publish disabled and one blocker on edit, then enabled after reverting. No publication.

### Mechanics picker transaction at 1e3073b49e4b

Reviewed apps/live-control-ui/src/buildSurface/BuildDocumentSelector.tsx 92–160, 209–228, 260–284 and 441–490, api/liveApi.ts 4431–4437 and 4691–4696, apps/live_control_server/routes/agent.py 3182–3227 and routes/world_mechanics_associations.py 1–77. Empty draft lists exclude published reviews and unavailable sources. Preserve the separate publication and exact source checks. Never infer deletion eligibility from a picker.

Under src/application_state reviewed world_mechanics/service.py, unit_of_work.py and engine.py in full and cli.py 48–82 and both schema assertions. Remove the separate connection helper and use the existing checked transaction for list, replay, acknowledgement and append. Retain typed proof validation, ordered locks and final authorization. tests/test_world_mechanics_associations.py 90–115, 234–246 and new connection test. On disposable PostgreSQL the list went from two connections to one, still with two selects. A simulated schema mismatch ran just the schema select and rolled back. All 20 association tests passed.

### Build picker work at 247fd966ae06

Under apps/live-control-ui/src/buildSurface reviewed BuildDocumentSelector.tsx 1–284, 286–430 and 433–end, BuildSurfaceContext.tsx 133–137 and 177–193, BuildDocumentSelector.test.tsx 1–104 and 171–211 plus BuildDocumentSelector.worldLabel.test.tsx in full. Skip page grouping and row rendering while closed. Attach the current record to its row instead of building another map. Reuse catalog rows and the ID lookup until their inputs change. Keep the search input mounted for immediate focus. Direct deletion still needs a fresh statblock and publication read even when the picker is closed.

Closed fixture page title reads fell from two to zero. Typing sewer into a loaded catalog previously rebuilt one published revision URL five times and now rebuilds it zero times. Filtering still scans the loaded entries. 61 focused tests and TypeScript passed. In a local 500-page browser fixture, Search received focus, Lantern 499 matched a single row with the correct campaign label, selection returned doc-499 and focus returned to Switch.

### Build text document reads at d8fd6614a07a

Reviewed apps/live-control-ui/src/buildSurface/{BuildNativeDocument.tsx,buildNativeDocuments.ts,buildNativeDocuments.test.ts} in full, BuildSurfacePage.tsx 116, api/nativeSourceInspection.ts 1–17 and api/liveApi.ts 4606–4610. Keep the World and revision key, cancellation and exact body proof. The fresh catalog supplies the current binding, evidence and digest. A future single-read path would need equivalent server-side selection.

Reviewed apps/live_control_server/models/native_source_inspection.py 1–15, services/native_source_inspection.py 1–107 and tests/test_native_source_inspection.py 24–65, 440–462 and the new HTTP case. Build consumes no section offsets. Skip their construction and serialization on request. Retain Graph defaults, source admission and final identity checks. The synthetic 100-heading HTTP response fell from 19,057 to 2,837 bytes before compression with identical remaining JSON. 38 HTTP and eight frontend checks and TypeScript passed.

Also traced apps/live-control-ui/src/workspaceLifecycle/worldLibrary.ts in full and WorldLibrary.tsx 65–75 and 169–174. Retain per-folder cancellation and the separate draft list. A published revision alone cannot identify the draft version used for deletion.

### Page label lookup at 63d8f12c6d0b

Reviewed apps/live_control_server/services/native_source_display.py in full, src/application_state/content/pages.py 75–79, 550–635 and 698–711, unit_of_work.py in full, cli.py 101–125, tests/test_native_source_display.py in full and tests/application_state/test_authored_pages_postgres.py 526–554 and new inventory case. Preserve exact string matches, revision qualification, owner, metadata and profile validation. Deduplicate registry UUIDs and restrict the inventory query to those keys. Empty sets cannot expand to a World scan. The selected fixture now returns one of two local Page states, excluding a requested foreign ID. Schema validation shares the read transaction instead of opening a second connection.

Three PostgreSQL inventory and 63 source checks passed. Four navigation failures reproduced with the original two runtime modules loaded from this revision. Follow up separately on PlanSourceExecutionPolicyV1.action in native_retrieval.readonly_batch_enabled and fixtures missing fence, events and source_scope_text. The historical SQL classifier in evals/negative_retrieval/sql_source_classification.py 1–52 only recognizes specific older revisions. Its counts do not prove current performance.

### Source-only Plan read completion at de6efc35b124

Reviewed src/application_state/agent_conversation/native_retrieval.py 87–116, native_batch_completion.py 145–188 and 280–303, native_corpus.py 554–562, types.py 3348–3365, apps/live_control_server/services/plan_source_turn.py 250–322, agent_turn_service.py 2556–2579, corpus_source_navigation.py 277–296 and 593–630. The source-only Plan execution lacks a surface action. Reject the surface-only shortcut before accessing the policy. Keep the ordinary review path and World settlement requirement. Current Plan requests with a native query already take the surface path.

Reviewed tests/test_native_source_navigation_labels.py 31–49, 120–145 and 177–245. Forward the projection fence and exercise the current scope and event inputs in cutoff fixtures. All four baseline failures from #6962 resolved. 17 checks passed with disposable PostgreSQL including selected writer input and both World discussion source cases. No live claim for the older policy.

### Campaign tags on Page entry at 20777a114715

Reviewed apps/live_control_server/routes/workspace_documents.py 132–180, services/workspace_document_registry.py 403–470 and 1341–1362, src/application_state/content/pages.py 620–643, apps/live-control-ui/src/api/liveApi.ts 3595–3621, buildSurface/useBuildWorkspaceDocumentController.ts 355–357 and 721–727, buildBareEntryCampaign.ts 69–100. Build needs all matching tags for New Source. Reuse exact record campaign IDs on a complete first page, including zero rows. For overflow retain the full filtered tag query and check the schema on that connection. Both paths now use Python string ordering so database collation cannot reorder choices across the threshold. Title searches and continuations omit tags.

Reviewed tests/application_state/test_authored_pages_postgres.py 556–603 and tests/test_hosted_native_graph_access.py 2360–2404. The complete fixture previously called the tag service and now makes zero calls. This removes two connection opens for tags on complete first pages and one on overflow, excluding unrelated access checks. Ten focused checks passed including ownership changes during both reads, empty results, exact limit, duplicate tags and an off-page campaign.

### Adventure passage selection at e25575539d08

Under apps/live-control-ui/src/planSurface reviewed components/{PlanSavedSourcePicker.tsx,PlanSavedSourcePicker.test.tsx,savedSourceSections.ts} in full, components/sourceCitationReads.ts 50–62, PlanSurfacePage.tsx 2542–2548, 2834–2838 and 3045–3057, PlanSurfacePage.test.tsx 5237–5269. The only production call renders inline with a scene-specific key. Retire the standalone popover and its test-only path. Prepare sections and labels once when a selection resolves while mounted. Outstanding requests may still finish. Keep the fresh committed read, content hash and section lookup for attachment and reopening.

Selecting a document then switching to Consequences fell from two Markdown parses to one. Two picker checks, selected scene attachment and asynchronous reopen, and TypeScript passed. A local synthetic browser fixture distinguished Actions after Gate from Actions after Tower, showed Climb for the latter and reported attachment. The fixture used a simulated callback. The scene test checks the actual reference ID.

### Page dispatch and snapshot reads at b5774678a05e

Reviewed src/application_state/content/pages.py 54–109, 237–255, 540–619 and 645–end, repository.py 26–28 and 49–59, apps/live_control_server/services/workspace_document_registry.py 259–318, 898–930 and 1365–1396, routes/workspace_documents.py 594–614 and services/tiptap_markdown_write.py 840–848 and 869–877. Use the inventory join and validator for exact Page identification. Preserve the separate locking path, owner checks, missing metadata error, committed working-copy counter and draft body isolation. Editor and committed fields can duplicate text. The shared HTTP contract also serves editing, import and recovery. A compact passage projection remains open.

Reviewed tests/application_state/test_authored_pages_postgres.py 330–357 and 1251–1289 plus new dispatch case. Counted actual PostgreSQL Page and metadata statements, excluding body, schema and presentation queries. Editor and committed dispatch went from two to one each. The preliminary Page lookup used before prepare and commit went from three to one and now checks schema on the working connection. Twelve checks passed including rollback, stale confirmation, Plan fallback, layout profile and inventory.

### Workspace read authorization at e0601828519c

Reviewed apps/live_control_server/routes/workspace_documents.py 565–615, services/hosted_native_graph_access.py 634–657, 774–804, 1172–1179 and 1341–1351, services/hosted_auth.py 733–753, services/guest_build_access.py 223–236 and 354–378. Keep initial authorization and repeat the World check on the returned record before serialization. This costs a fresh ownership or guest session lookup. The middleware sets cache policy after dispatch but does not itself repeat ownership. Retain scoped Plan and Runbook routes.

Reviewed tests/test_hosted_native_graph_access.py 2845–2910 and new transfer cases, tests/test_guest_build_access.py 1646–1680. In disposable PostgreSQL tests metadata, editor and committed reads all returned 200 after a simulated transfer before this change and 403 after. Eight focused checks passed, then the guest reopen test also passed with reset moved inside the committed read. No private text was returned after reset. Pending separate work on duplicate Markdown transport.

### Adventure saved text transport at 233bdb457d20

Reviewed apps/live_control_server/routes/workspace_documents.py 606–624 and services/guest_build_access.py 365–378, apps/live-control-ui/src/api/liveApi.ts 3974–3979, planSurface/components/savedSourceSections.ts 38–49 and picker tests, PlanSurfacePage.test.tsx 5237–5269. Keep the existing checked committed read and project record, saved text and digest for Adventure. Preserve editor and recovery payloads for other consumers. Pass typed snapshots directly to FastAPI. This trims serialization and response size but still reads presentation and the draft counter server-side.

Reviewed tests/test_hosted_native_graph_access.py 2845–2871 and new passage test, tests/test_guest_build_access.py 1646–1691. HTTP response for 1,000 synthetic headings with a different draft fell from 54,983 to 27,704 bytes uncompressed. Exact record, text and hash matched. Ten focused backend checks passed including owner transfer, cross-session denial, duplicate selector rejection, Plan routing and reset. Three focused frontend tests and TypeScript passed.

### Saved Page and draft revision separation at 1f3b33398195

Reviewed src/application_state/content/pages.py 54–73, 81–104, 654–675 and 713–727, repository.py 221–235 and 350–360, service.py 959–971, page_presentation.py 244–300, build_proposal/image_move_review.py 77–99 and 178–195, agent_conversation/service.py 4435–4441, 5795–5811 and 5950–5963. Also checked apps/live_control_server/services/tiptap_markdown_write.py 897–929 and tests/application_state/test_authored_pages_postgres.py 1277–1316.

Separate verified saved content from the write basis. Keep layout and revision integrity checks. Workspace committed reads and image decisions no longer request the unused draft counter. The regression fixture saw one counter query before and zero after. Keep the counter for committed_page in the same repeatable read as the saved content and check the schema on that connection. Six focused PostgreSQL checks and ten image move cases passed, including stale write rejection and saved passage isolation. Guest release selection and automatic ingestion still use the broader committed_page interface and need separate assessment.

### Automatic reader snapshot at b5978708ef6

Reviewed apps/live_control_server/services/automatic_markdown_reader.py 1–38 and 50–219, routes/build_extraction.py 129–146, automatic_recap_reader.py 48–88 and automatic_markdown_publication.py 311–312. Checked src/application_state/ingest/document_work.py 1–55 and 80–146, content/pages.py 654–695 and tests/test_build_worldbuilding_launch.py 102–228 and 313–357.

Read the current job and active saved Page together at status entry and after worker claim. Release the snapshot before recovery. Keep the later revision check and publication fences. The status fixture measured three connections before and two after excluding recovery. Thirteen focused checks passed including a save during recovery, foreign World exclusion, stale worker rejection and recap replay.

### Owner guest-release selection at 8405d0ef7d4b

Reviewed apps/live_control_server/services/guest_release_selection.py 1–178, guest_release_evidence.py 1–67, guest_release_sources.py 1–69, guest_release_preparation.py 102–133 and routes/guest_releases.py 111–137. Checked tests/test_guest_release_integration.py 30–111, test_guest_release_evidence.py 1–54 and test_guest_release_routes.py 188–224.

Owner discovery used the staging path per displayed line. Keep owner generation checks around discovery, exact origin, current saved Page and native bytes checks per evidence span, and independent fresh checks at preparation. Slice only verified character ranges and reject unsafe excerpts. The first 100 of 205 recap lines used 103 application unit-of-work connections before and three after, excluding route guards. One native open per span per request in the pagination fixture. 31 focused checks passed. Catalog and evidence still read the Page separately and request draft counters. Assess those separately.

### Shared workspace startup at 1ef6a7cf4d83

Reviewed apps/live-control-ui/src/App.tsx 1–117, main.tsx 1–18, auth/HostedAuthGate.tsx 20–151, ui/deferredComponent.tsx 1–73, BuddyApp.tsx 1–68, 107–192 and 232–264, appEntryShared.tsx 1–44, nativeGraphDemo/buddyIndexGraphApi.ts 1–45, index.html 1–28. Checked App.guestHome.test.tsx 1–61, App.guestEntry.test.tsx 1–64, App.guestBuild.test.tsx 1–36 and new App.sessionStartup.test.tsx. Checked publish-buddy-image.yml 179–199.

Production-like Vite manifest showed the disabled owner drawer JS removed but CSS retained. Separate public page chunks were emitted but not on the initial load path. Defer CSS and optional chunk cleanup. Prioritize overlapping the shared app import with the hosted session on routes already admitting signed-out users. Avoid public visits and configured demo homes. Keep session and World checks before mount. Held-session Graph test saw zero module loads before and one after, with only the session fetch and no World requests even after 503. Entry JS grew 58 bytes uncompressed. No elapsed time claim. TypeScript and production build passed. 117 tests passed. The same 13 tests failed on unchanged main in App.guestEntry (8) and App.guestBuild (5). Follow up on missing blankPage mock, legacy Run navigation, Graph controls and Build action expectations separately.

### Graph inspection on demand at 045f7d9b33fe

Reviewed apps/live-control-ui/src/App.guestEntry.test.tsx 128–184, 1190–1309 and 1432–1501, nativeGraphDemo/managedNativeGraphApi.ts 105–155 and 567–620, NativeGraphDemo.tsx 493–526, 752–801, 1689–1724, 1983–2000 and 2087–2204, GraphChronology.tsx 1–58, NativeGraphDemo.test.tsx 99–126, 576–595 and 894–963, localWorld/worldGraphCanvas/WorldGraphCanvas.tsx 479–528 and 1446–1479, graphLens/NodeDossier.tsx 69–129.

Managed graphs up to 50 nodes already show isolated objects. Exercise selection directly and retain playground reveal coverage. The hosted fixture found a chronology POST before selection. Now zero inspection requests on entry, one pinned entity read on selection and one additional source read on demand. Share one successful chronology result across sidebar, timeline and layouts for the exact graph and reader. Cancel when demand disappears. 16 distinct focused tests passed including five previously failing entry cases, late responses, layout cancellation, failure and retry. TypeScript passed.

### Entry verification at 56437489e089

Reviewed apps/live-control-ui/src/App.guestEntry.test.tsx 50–74, 1060–1096 and 1343–1385, App.guestBuild.test.tsx 1–70 and 108–181, App.guestPlay.test.tsx 19–36, buildSurface/BuildSurfaceShell.tsx 247–255 and 289–349, BuildSurfacePage.test.tsx 445–472, chrome/WorkspacePrimaryNavigation.tsx 125–148 and playSurface/PlaySurfacePage.tsx 565–570. Use the real blank document export in the editor double. Verify Save becomes usable after input and the mill is opt-in. Exercise the Adventure Run URL and its World-scoped return link rather than seeking a retired header link. Keep expiry, wrong-World, first-create and bootstrap assertions.

All 130 tests in the same seven files used at #6972 passed including the five Graph repairs in #6973 and eight draft and navigation cases here. One local-operator navigation case still emits React act environment warnings. No runtime change.

### Graph snapshot retention at 7a92a0167c56

Reviewed apps/live-control-ui/src/nativeGraphDemo/managedNativeGraphApi.ts 1–65, 174–241, 265–340, 350–431 and 540–567, nativeGraphDemoApi.ts 1–59, 160–214 and 275–295, managedNativeGraphApi.test.ts 1–135 and new snapshot cases, App.guestEntry.test.tsx 1509–1542 and apps/live_control_server/routes/native_graph_explorer.py 114–170.

Drop the retained JSON string per registered snapshot. Keep session consumption, World binding, pin, schema and object membership checks. Reuse the exact frozen snapshot after a conditional response, including when an equivalent full reply supplied the validator. Keep complete comparison of independent replies at one pin because capabilities and limitations can differ. That fallback now serializes both objects temporarily. Cold load, unchanged refresh, revalidated client reopen and changed revision produced four full Graph serializations before and zero after. A synthetic chain with 5,000 people and 4,999 edges produced 1,188,273 JSON characters for nodes and edges alone. This is a size illustration, not a browser heap measurement. Forty focused tests and TypeScript passed.

### Skip premature Graph reads at 733d92ce32fb

Reviewed apps/live-control-ui/src/LocalWorkspace.tsx 1–58, appEntryShared.tsx 19–99, nativeGraphDemo/graphStartupTiming.ts 1–15, selectedWorld/SelectedWorldContext.tsx 81–151 and 314–365, BuddyApp.tsx 107–154, api/liveApi.ts 3620–3638 and api/types.ts 2795–2806. Checked App.guestEntry.test.tsx 184–221 and 1145–1189 plus new status cases, appEntryShared.initialGraph.test.tsx 1–60 and OpeningManagedWorldGraph.test.tsx 1–39. Traced apps/live_control_server/services/managed_world_graph_projection.py 104–141 and routes/world_containers.py 91–116.

Preserve active and unspecified Graph warming and Combat/Statblock deferral. The surface overhaul roadmap 259–273 measured a substantial Run to Graph benefit. Skip speculative reads for explicit provisioning, inactive and unbound status. The server rejects those bindings. Explicit entry still reads current state and provisioning still requests activation first. The Build fixture saw one premature request before and zero after, then one read once activated. The active case retained one request across both surfaces. Restored the initialization tests by partially mocking liveApi. Fourteen focused tests and TypeScript passed.

### Graph Find and Connect at 1807bc2f2e3

Reviewed apps/live-control-ui/src/nativeGraphDemo/NativeGraphDemo.tsx 1–38, 220–276, 377–462, 499–500, 543–545, 622–675, 1426–1506, 1618–1638, 1824–1827, 1868–1884 and 2182–2214, nativeGraphPresentation.ts 1–41, graphNodeExplorerModel.ts 1–13 and NativeGraphDemo.test.tsx 187–204, 227–276 and 761–784.

Reuse full canvas labels for both controls, including hidden objects. Keep native search fields and exact matches first. Delay indexing until a query exists and share one option list while Connect is shown. Keep compact explorer labels separate. On initial load through page two of Find, 1,404 objects required 4,512 presentation calls before and 1,404 after. Eight focused tests including standalone drafts and both selectors passed, plus TypeScript. This measures repeated work, not elapsed time.

### Graph object labels at 72f6b994e2f

Reviewed apps/live-control-ui/src/nativeGraphDemo/NativeGraphDemo.tsx 1668–1729 and 1986–2028, GraphNodeExplorer.tsx 1–83, graphNodeExplorerModel.ts 1–13, graphLens/nativeObjectProjection.ts 1–18 and label uses in graphLens/nodeExplorerModel.ts 71–102 and NodeDossier.tsx 12–107. Checked NativeGraphDemo.test.tsx 228–263 and 563–582. Traced neighborhood projection in localWorld/worldGraphCanvas/graphProjection.ts 338–400 and WorldGraphCanvas.tsx 492–522. Separate follow-up for repeated edge scans during focus.

Compact names require distinct alias scoring. Resolve only requested IDs against the existing node index and retain results for that index. Preserve missing references and membership checks. Through page two of Find on 1,404 nodes, compact label calculations fell from 1,404 to zero. Opening object 1000 twice scored it once. Thirty-six focused tests and TypeScript passed.

### Graph focus at b671414279a

Reviewed apps/live-control-ui/src/nativeGraphDemo/NativeGraphDemo.tsx 647–677, 1435–1458, 1701–1718, 1734–1739, 2028–2030 and 2202–2227, GraphChronology.tsx 36–78 and 243, NativeGraphDemo.test.tsx 39–53, 159–166, 230–265, 527–538, 900–981 and 1001–1030. Managed details consume admitted records, so skip filtering the entire snapshot for the guest/playground list. In the 1,404-object fixture one extra filter over 559 edges fell to zero. Keep both directions for guest details. Reuse canvas classifications and focused Event IDs for the timeline, retaining a separate scan when another selection needs highlighting. Verified incoming and outgoing Events, moving selection, expansion, and committed Event reveal with the current managed Save action. Seventeen focused tests and TypeScript passed.

### Native details and chronology at c0d964eee53

Traced apps/live-control-ui/src/nativeGraphDemo/managedNativeGraphApi.ts 571–601, GraphChronology.tsx 1–175 and 181–252, graphChronologyModel.ts 1–65. Repeated browser order analysis remains open. Reviewed apps/live_control_server/routes/native_graph_inspection.py 69–82, services/native_graph_inspection.py 41–105, 154–180, 270–359 and 637–662, integrations/dungeonmind/native_registry_source.py 30–67 and 255–298. Checked tests/test_native_graph_inspection.py 22–85, 113–127, 545–572, 1930–1966 and 2095–2156 plus tests/test_hosted_native_graph_access.py 2104–2150.

Reuse the existing two-slot parsed revision pool for entity and chronology inspections. Core compares the complete revision envelope, digest and payload. Keep ordinary repository and source reads, fresh admission and hosted response authorization. Four successive reads including withdrawal at the same pin went from four parses to one while retaining four revision reads and four source checks. The final request withheld the object. 36 focused tests passed including hosted owner and revocation cases. No cross-worker or concurrent cold-read speedup assumed.

### Browser chronology at 7d6a0ecb2c6

Reviewed apps/live-control-ui/src/nativeGraphDemo/GraphChronology.tsx 1–322 and GraphChronology.test.tsx 50–141 plus the new selection case. Split chronology ordering, cycle detection and session grouping from rendered highlights. Keep catalogue, campaign, related IDs, labels and display mode as inputs. Derive campaign mappings and event membership in one pass, and share serialized ordering scope across both directions. Selection-only rerender inspected the fixture ordering assertion once before and zero times after. Changing focus updated membership without another read. Eighteen focused tests and TypeScript passed, including contradictory order, ambiguous campaigns, fallback and sidebar layout changes.

### Chronology response conversion at ea73322dd3d

Reviewed apps/live_control_server/services/native_graph_inspection.py 181–182 and 305–325, integrations/dungeonmind/native_registry_source.py 308–328 and services/native_graph_explorer.py 316–366 and 390–462. Checked tests/test_native_graph_inspection.py 22–127 plus new admitted ordering fixture, tests/test_hosted_native_graph_access.py 2110–2164 and apps/live-control-ui/src/nativeGraphDemo/graphChronologyModel.ts 48–83. Core list_entities_with_assertions returns admitted immutable records and requires a temporal scope even for unknown time. Read classification directly and convert each returned Event assertion once. Two Events, one location and a precedence link required six conversions before and three after. The same three Event rows survived, including order with unknown time. 37 focused tests passed. Keep the partial projection warning for ambiguous labels and unrepresented claims.

### Graph projection grouping at 1aacd4c4a7c

Reviewed apps/live_control_server/services/native_graph_explorer.py 302–543 and tests/test_native_graph_explorer.py 1110–1172 plus the agreeing-assertions case. Group references to admitted rows per subject. Keep distinct raw names and terms, count all agreeing assertion IDs, and retain only the final casefolded name and ID sort. Represented IDs are a subset of admitted IDs, so subtract cardinalities without creating a difference set.

Synthetic projection from _presentation_records plus 3,004 NPCs, one name and outgoing edge each, repeated names every third and aliases every seventh. On 10,451 assertions, exact output matched. Peak traced Python allocation fell from 8,661,886 to 6,476,298 bytes. Median of 20 alternating runs per version after garbage collection was 12.93 vs 12.47 ms. Separate runs gave 9.74 vs 9.90 ms, so only the memory reduction is conclusive. Thirteen focused tests passed including byte ceiling, compact projection, withdrawal and binding checks.

### Deployment connection failures at a45eafee243

Reviewed .github/workflows/deploy-buddy.yml 39–120 and deploy-buddy-app-fence.yml 104–132, tests/test_app_fence_release.py 390–422 and 506–534, and Docs/Runbooks/RUNBOOK-buddy-production-deployment.md 1–20. Five of 15 image deployments through 49165072047 retried after an initial connection timeout (also 49164126359, 49161067204, 49152085760 and 49151119091). Allow two OpenSSH connection attempts in a single invocation. Keep host pinning, request validation, receipts and post-activation checks unchanged.

Five focused workflow tests passed. In an isolated loopback test with a bound port, one attempt stopped on refusal. Two attempts reached a listener started after the first refusal. Closing an accepted connection after the client identification line caused no reconnect, including when the listener accepted on the first try. No remote command ran. Production timeout frequency after rollout remains to be measured.

### Shipped binary assets at 515d3f7ddb8

Inventory relative to 767fe504f92 has 9,939 paths, 2,739,657 text lines, 116 binary candidates, 642 changed or added paths and 13 removals. All 116 binary blobs have distinct IDs. Of these, 56 belong to corpus and 39 to Docs. In apps/live-control-ui, 12 are visual fixtures named by tests/ui-visual.pw.ts 1–29, 112–116, 145, 173 and 202–206 and playwright.ui.config.ts 1–30. Snapshot references alone do not prove visual freshness. Those 107 binaries still require individual verification.

The nine remaining binaries under src match the production build byte for byte. Keep the mill (730a0942684, home/README.md 1–19, home/BuddyHome.tsx 63–66 and shared starter illustration), inn (f0c2e2168ff, home/SignedInHome.tsx 29–48, welcome and workspace) and launcher (e19d71512b7, agentInteraction/AgentInteractionChrome.tsx 7 and launcher delivery handoff 1–19). Inn creation provenance beyond its introduction is open. Retain all four Bookinsanity styles in statblocks/render/statblockCampaignTheme.css 1–35. Git blobs match the theme README 27–36. IBM Plex Sans and Mono match their declared families and Wayfinder and Dossier uses in ui/tokens.css 1–91 (#4241, #4245).

Consolidated the existing Bookinsanity and Plex notices under ui/fonts. Both originals are byte-preserved, separately emitted from JavaScript. The UTF-8 marker prevents a garbled copyright symbol under plain text without a charset. Checked home/BuddyHome.tsx 7–8 and 85, home/verifyHome.browser.mjs 1–76 and App.guestEntry.test.tsx 665–679. Three public Home tests, production build and real Chrome notice navigation at 1440, 768, 390 and 320 pixels passed. Production follow-up tracked in #4062.

### Documentation and visual fixtures at 77042831c8b

Decoded 50 of 51 complete image files with Pillow. Keep all 12 UI snapshots for the comparison cases above (including six object WebPs from eb159a275f5). Decoding proves readability only. In Docs, retain the seven outline references from 2c54d979777 and 7a87dc0cee5 (DESIGN-outline-first-plan.md 11–57) and eight Play witnesses from ff9e615f41b after a73e3d15291 consolidation (REPORT-play-surface-bf3b-decision-cockpit-recut-2026-08-31.md 44–end).

Keep the 23 historical dogfood images in Docs/Plans/evidence for the states captured in the corresponding handoffs. Conversation dock has five (6aa5d19c3fd, 23 and 46–55), graph pill contrast seven (8c863ff869c and f0c93b2e4f0, 7–15), Plan dock three (daa92ae2eaa and da5ae642927, local README), recap schema four (4bffbc15816, 9–21) and Scene lens four (8698917c577, 9–21).

The cockpit target from f90924d1ae4 contains 15,008 of 159,280 declared bytes. Preserve the partial blob for recovery. DESIGN-play-surface-gm-cockpit-target.md 1–25 now points readers to historical evidence pending an intact original. Reviewed scripts/check_design_agent_bundle.py 1–end for inventory, byte equality and relative manifest links. Refreshed seven stale copies plus the corrected design. The exported process file mirrors root policy. No policy change. All 22 mappings pass. Corpus binaries remain open.

### Repository corpus at 256ca902e80

Keep the 48 unprocessed PNGs from ff9dcefe756 as source material. Pillow decoded each. Keep eight original PDFs under eldyrwild-markdown for comparison with extracts (26a4689674a, f6a02a78fc6 and import history). pdfinfo read six level-five sheets totaling 32 pages and two single-page NPC files. This checks metadata only. Content and extraction fidelity remain open.

.dockerignore 18–19 excludes repository campaign data. The four routes in apps/live_control_server/routes/live.py 375–422 still serve evals/c2_live_prep/mireward-prep/assets/prep.js 328–333, 454–462, 1427, 1597, 1760 and 1879. No current World entry consumer found. Keep those handlers pending evaluation review.

Reviewed scripts/build_corpus_index.py 1–197 and 327–end and tests/test_build_corpus_index.py 1–end. Bound directory listing by displayed depth while retaining deep counts and merge duplicated Longmont scans into one function. Local CPython 3.13, 31 single builds per version, median 9.68 to 6.68 ms with os.scandir audit events falling from 806 to 709 per build. Fixed-clock JSON and Markdown byte comparisons, --check and three focused tests passed. Offline tooling only.

### World library opening at 5f41a435a0c

Reviewed workspaceLifecycle/WorldLibrary.tsx 66–121 and 167–181, worldLibrary.ts 1–end, WorkspaceTrashControl.tsx 40–62, api/liveApi.ts 3637–3639. Keep folders on demand. The initial request lists Worlds. Server routes/world_containers.py 30–45, services/hosted_native_graph_access.py 157–176 and 1469–1485 and world_container_registry.py 48–92 retain current ownership checks and a public projection.

In src/application_state/world_catalog/service.py 95–165, 354, 387, 412 and 440 and types.py 132–165, validate raw database mappings once then require current storage metadata. Preserve revalidation of mutable write inputs. Pass the typed public list directly to FastAPI. No database query changes. For 200 synthetic unbound owned Worlds with in-memory cursor rows, median per call across 21 batches of ten covering row decoding through response validation and JSON encoding fell from 1.34 to 0.69 ms. SHA-256 of the output matched. Network and SQL excluded.

Six focused checks passed covering PostgreSQL adoption and replay, corrupt grants, rejected writes, sanitized owner HTTP lists, same-name isolation and ownership transfer before the route read. Hosted library verification follows release of the intervening authoring changes.

### Combat batch recheck at 8d3fe3f3c43

Reviewed apps/live_control_server/services/threat_draft_store.py 103–226, 358–425 and 545–617, combat_encounters.py 134–171, combat_mechanics.py 94–109, models/threat_draft.py 62–69 and 426–441. Keep cross-World integrity checks in picker scans. Combat Save can reuse one committed ID inventory inside its final exclusive lock. Still check each normalized identity before reading, preserve caller keys, and retain the lock through APP save. No inventory survives a lock boundary.

Tests in tests/test_threat_draft_store.py 1699–end first counted three index loads for three entries including a repeat. Now one, with an uncommitted second file rejected before yielding. All 60 store tests and both distinct-asset and changed-draft checks in tests/test_combat_direct_mechanics.py passed. In a disposable store of 150 World drafts, 15 batches of five calls, local median locked recheck for eight distinct IDs fell from 1.334 to 0.345 ms. One ID measured 0.177 and 0.172 ms. Provider, database and browser time excluded. Hosted check awaits the authoring release.

### Saved statblock lookup at c131f5b811f

Reviewed apps/live_control_server/services/plan_jev_driver.py 64–88, 683 and 731, threat_draft_store.py 426–437, 631–659 and 1044–1083, statblock_saved_revision.py 15–41 and 90–165, statblock_acceptance_reconciliation.py 196–216 and 364–386. The saved inventory now detaches ID and acceptance reference in one validated World scan. Retain only those fields per match until enumeration ends. Check proof outside the draft lock to respect journal-first ordering. Direct opens still require fresh committed metadata and exact provider identity. Keep all indexed drafts in scope as before.

Reviewed tests/test_statblock_saved_revisions.py 443–508 and new inventory regression. The disposable saved draft was read twice before and once after for enumeration. Saves one index load, draft read and lock acquisition per match. Seven focused tests passed including missing proof, unrelated draft label, different World, ambiguity and exact locator mismatch. Hosted lookup remains pending release.

### Saved revision history at cfba547baa1

Reviewed apps/live-control-ui/src/buildSurface/BuildPdfStatblockReview.tsx 69–95, apps/live_control_server/routes/statblock_candidates.py 186–217, services/statblock_saved_revision.py 107–121 and src/application_state/mechanics_revisions/service.py 1–53 and 127–139. The picker follows every non-null offset. Read one extra metadata row to distinguish a full final page from a page with successors. Read pending state and the ordered page in one read-only repeatable snapshot, with the schema check on its connection (unit_of_work.py 1–end and cli.py 65–82, 101–119). Preserve the separate purge and authorization checks on each side of the route.

Tests in tests/test_statblock_saved_revisions.py 69–102 and 613–end and tests/application_state/test_mechanics_revisions_postgres.py 24–42 and 396–end. Two saves with page size one previously advertised a third page. Now two requests suffice. Direct history service connection observations fell from four to one per call, excluding route guards. A second transaction resolving a pending save between reads left the page internally consistent and a fresh query saw the resolution. Six focused PostgreSQL and HTTP tests passed. Production check awaits the authoring release.

### Revision transaction setup at 1a1bb777ad1

In src/application_state/mechanics_revisions reviewed service.py 1–31, 53–66, 92–96 and 124–168, purge.py 1–101 and 154–end and pdf_portraits.py 1–end. Replace 14 standalone schema connections with checked_unit_of_work (application_state/unit_of_work.py 1–end, engine.py 20–end). History still establishes its explicit isolation level before checking the live schema. Keep separate pre/post deletion checks, receipt identity, authorization and write lock ordering.

Reviewed tests/application_state/test_mechanics_revisions_postgres.py 155–169, 270–317 and 377–end. Direct receipt read, claim and portrait read measured six connections then three. An incompatible head refused settlement and left the prepared operation unchanged. Two lock tests used an incidental import through purge and now use the transaction module directly. 21 passed, including concurrent admission, rollback and waiting for a purge claim. The disposable cluster lacks dmb_app_runtime so its privilege check skipped. No grant or activation changes. Signed-in production checks await authoring release.

### Page transaction setup at be36de7e088

Reviewed src/application_state/content/pages.py 78–146, 221–259, 291–308, 324–344, 435–452, 522–541, 575–601, 679–685 and 727–735. Use one read-only repeatable snapshot helper for eight Page reads and private guest excerpt selection (apps/live_control_server/services/guest_release_sources.py 29–57). Set isolation before checking the schema. Use checked_unit_of_work for allocation, draft, commit, metadata and content/import_pages.py 87–113. Keep the World lookup and write authorization. Build's confirmed edit enters pages.commit_page through services/tiptap_markdown_write.py 1049–1078.

Tests in tests/application_state/test_authored_pages_postgres.py 38–74, 1085–1119, 1414–end and tests/test_guest_release_sources.py 1–end. Direct draft, snapshot, commit and exact revision reads opened eight connections before and four after. This is a storage sequence, not a measured browser path. 22 focused checks passed including stale confirmation, concurrent edits, rollback, import replay, guest selection and HTTP Page layout save and reopen. Hosted follow-up awaits authoring release.

### Adventure content transaction setup at 45a4556a77a

Reviewed apps/live_control_server/services/tiptap_markdown_write.py 603, 657, 708–718 and 782, workspace_document_registry.py 1083–1088, src/application_state/content/service.py 13–14, 35, 122–124, 220–225, 274–276, 289–291, 317–321, 385–387, 513–539, 691–740, 771–773, 816–818 and 861–932. Seven operations needed an extra connection for the schema check. Four already used their own but duplicated transaction setup. Use checked_unit_of_work across Plan and Runbook operations and preserve caller-owned commits, row locks and exact pin checks.

Reviewed tests/application_state/test_plan_work_object_postgres.py 128–201 and 930–end. A direct World Plan create, autosave, commit and exact current revision read used eight connections before and four after. 21 focused Plan and Runbook checks passed, plus three World run cases for exact reopen after edits, clean start and refusal to rebase. Production verification follows the authoring release.

### Adventure document controls on c6ab1f9b9ee

[Deployment 49170468092 checks](https://github.com/Drakosfire/DungeonMindBuddy/pull/7003#issuecomment-7681387750) covered signed-in library navigation to saved Page text, a Session scene and Adventure Prep. Hosted statblock folders were empty. Populated history and save paths were checked locally. The hosted font asset was checked directly and the guest link locally.

Prep still called its document, title and save action Plan. Reviewed the changed lines under apps/live-control-ui/src in planSurface/PlanSurfacePage.tsx 2867, 3082, 3130, 3160, 3305, components/PlanDocumentNavbarControls.tsx 19–22, PlanSurfaceContext.tsx 55–81, PlanEditReview.tsx 76–96, agentEdit/PlanPageProposal.tsx 198, shared/SurfaceWorldPicker.tsx 25–31, documentReference/DocumentReferenceEditor.tsx 105–120 and buildSurface/BuildCopyForPlan.tsx 25–30. Use Adventure for those controls and their instructions. Preserve stored titles, draft identity, routing and Agent task plans. Follow up on default titles, source editing and card actions separately.

Reviewed matching test label changes only, plus guest editor input and document selection readiness. 74 focused checks passed across eight files and four selected PlanSurfacePage checks passed. Four existing card checks failed on both main and this change (two destination previews, source editing and option authoring). No speed claim for this naming change.

### Adventure scene test corrections on b30698f356a

Reviewed apps/live-control-ui/src/shared/Contents.tsx 157–166, planSurface/PlanSurfacePage.tsx 868–869, 1078–1098 and 1122–1134, and planSurface/WorldPlanCardProjection.integration.test.tsx 256–270 and 588–634. A single path supports both preview and insertion. Option destinations remain editable in the focused scene. The whole-document source control is disabled there, so a separate document without scenes verifies entering and exiting source without writing. This records current behavior. Whether structured Adventures need a whole-document repair path remains open. All 30 focused card checks passed after correcting the four outdated expectations.

### Adventure title and verified recovery on 9834fc3d306

[Signed-in Build transfer](https://github.com/Drakosfire/DungeonMindBuddy/pull/7006#issuecomment-7681649584) reached the right World but showed Plan as a fresh title. In apps/live-control-ui/src/planSurface/PlanSurfacePage.tsx reviewed 375–387, 474–500, 608–629, 680, 788, 996–1001, 1518–1549, 1581–1607, 1636–1690, 1692–1800, 1900–1943, 2006, 2045, 2075, 2176–2199 and 2340–2350. Keep actual local titles, first-save tokens and receipt verification. Leave new titles empty. Resolve a missing name to Untitled Adventure consistently for saves and application checks. A proven commit must use its verified title. Avoid persisting an intermediate title before that acknowledgment and reuse the synchronous draft read.

Reviewed components/PlanDocumentNavbarControls.tsx 19–23 and agentInteraction/workingTarget.ts 127–170. Show a placeholder and protect all nonblank names. PlanSurfacePage.test.tsx added title protection and verified recovery cases, adjusted fresh title checks only, and App.guestPlan.test.tsx 59–74 verifies first-save naming. The recovery fixture measured two document-slot writes before and one after. Eighteen focused surface checks and two shared authoring checks passed. TypeScript build passed.

### Adventure save preparation on 2d20063a261

[Title and recovery](https://github.com/Drakosfire/DungeonMindBuddy/pull/7008#issuecomment-7681815789) and [placeholder contrast](https://github.com/Drakosfire/DungeonMindBuddy/pull/7010#issuecomment-7681907506) verified signed in. Reviewed apps/live-control-ui/src/planSurface/planSurface.css 83–100. Keep the input foreground at 75% opacity for the hint across all three presets.

Reviewed PlanSurfacePage.tsx 393–408, 474–548, 1640–1659, 1689–1700, 1757–1890 and 1917–1946. Keep binding readback and rereads after asynchronous responses. The current draft already passed World, scope and document checks in this synchronous step. Use it to record preparation. Share the pending write fields across preparation and commit. PlanSurfacePage.test.tsx 4128–4219 and 4378–4528 exercise recovery and switching. An ordinary save went from two document-slot reads and parses before the prepare request to one. Tested a new title arriving during preparation as well as during commit, including reload. 26 focused cases and TypeScript passed. No network latency claim.

### Adventure title typing on bfde176ebea

[Signed-in save and reload](https://github.com/Drakosfire/DungeonMindBuddy/pull/7011#issuecomment-7682041463) retained the same test Adventure, changed title, original body and updated timestamp. Reviewed apps/live-control-ui/src/planSurface/PlanSurfacePage.tsx 181–195, 723–752, 813–825, 874–890, 1566–1576, 2289–2301 and 2874–2885. Keep import and serialization checks, target admission, per-edit recovery and independent save validation. For title changes remember the last successful immutable document within the current target and import. A different live Markdown value bypasses reuse. No editor JSON retained.

Reviewed WorldPlanToolbar.integration.test.tsx 141–end. Five successive title changes called semanticMarkdownSerializationDiagnostics five times before and once after. One getJSON call after. Replacing the document with identical text forced a new check. Simulated rejection kept the prior title in the field and storage. Save rechecked. 32 focused checks and TypeScript passed. Counts measure avoided document work, not end-to-end latency.

### Adventure opening and scene edits on 129176d9e14

[Hosted title typing](https://github.com/Drakosfire/DungeonMindBuddy/pull/7012#issuecomment-7682166231) confirmed focus, autosave and reload. Reviewed apps/live-control-ui/src/planSurface/PlanSurfacePage.tsx 727–752, 854–873, 2352–2356, 2639–2688, 2836–2846, 3221–3225 and 3343–3403. Keep live editor checks and verified saved authority separate. Reuse the pure layout eligibility result for unchanged eligible Markdown. Retain independent block validation in tiptap/pageComposer/presentation.ts 86–129.

Reviewed planSurface/components/WorldPlanCardProjection.tsx 113–171 and 237–281. The exact marker prefix is necessary for any source target. Skip line scanning when absent and skip importing that saved source for scene targets. Keep editor/source mismatch detection and duplicate key rejection. Index saved keys when their projection changes and reuse current keys for both editing and intersection. In WorldPlanCardProjection.integration.test.tsx 490–525 the two-block Harbor opening dropped from six full imports to two (editor and layout). A scene edit dropped from three target key traversals to one. The first scene in an unmarked saved Adventure becomes an Ask target only after commit. 47 model and mounted checks, nine layout, navigation and fidelity checks and TypeScript passed. Build layout eligibility remains separate.

### Build layout eligibility on 24c2c6fc73f

[Hosted Adventure checks](https://github.com/Drakosfire/DungeonMindBuddy/pull/7014#issuecomment-7682312552) verified autosave, restored layout availability and Next scene. Reviewed apps/live-control-ui/src/workspaceDocument/useWorkspaceDocumentAuthoring.ts 211–220, 464–472, 724–747, 1050–1098, documentReference/DocumentReferenceEditor.tsx 105–113, markdownCanvas/MarkdownCanvas.tsx 127 and buildSurface/reference/BuildReferenceCapability.tsx 121. Layout eligibility depends on source bytes and feature availability. Skip reconstruction without tools and reuse the result until either input changes. Keep independent save diagnostics. In useWorkspaceDocumentAuthoring.presentation.test.tsx 18–59, opening and rerendering twice took three eligibility checks before and one after. The edited source triggers another check. Disabled tools trigger zero. All 28 focused presentation cases and TypeScript passed.

### Protected draft recovery ownership on 7da62477b7f

[Hosted Build layout verification](https://github.com/Drakosfire/DungeonMindBuddy/pull/7015#issuecomment-7682403507) preserved Page text, save timestamp and toolbar availability. Reviewed apps/live-control-ui/src/workspaceDocument/useWorkspaceDocumentAuthoring.ts 116–121, 474–522, 577–672 and 1115, markdownCanvas/MarkdownCanvasSession.tsx 342 and markdownCanvasTypes.ts 139. The old direct source reimport callback reached no product control. Retire it and its session exports. Keep reviewed recovery with exact draft checks, protected copies and explicit confirmation. In useWorkspaceDocumentAuthoring.markdownFidelity.test.tsx 436–571 the parser upgrade case now exercises that path through subsequent save. Updated Docs/Plans/HANDOFF-BUILD-unify-markdown-structural-analysis.md 91 and 632–633. 33 focused checks and TypeScript passed. No storage migration.

### Protected Markdown parsing on 51cb7b25b00

Reviewed apps/live-control-ui/src/buildSurface/buildMarkdownCanvasAdapter.tsx 96–128, workspaceDocument/useWorkspaceDocumentAuthoring.ts 521–616 and tiptap/markdown/markdownToTiptap.ts 30–49. Retain independent review and confirmation reads, live document and storage checks, serializer checks, normalized document comparison and verified checkpoints. Reuse the protected import only within one operation and only for identical input. Distinct saved Markdown remains checked.

In workspaceDocument/useWorkspaceDocumentAuthoring.markdownFidelity.test.tsx 736–781, 961–1058 and new cases, identical saved and protected text with different live wording went from three protected body analyses at review to one, then from four to one for current-page confirmation or two to one for preserved-source confirmation. Counts exclude subsequent renders and layout hydration. 36 focused Markdown checks, 28 presentation checks and TypeScript passed.

### Saved source diagnostics on 62950886e48

Reviewed apps/live-control-ui/src/workspaceDocument/useWorkspaceDocumentAuthoring.ts 245–246, 385–408, 672–696 and 1007–1020 against tiptap/markdown/markdownToTiptap.ts 32–49. Editing and saving now share the existing single-entry result keyed by the exact saved Markdown. A changed source or a cold save still runs admission. Protected local exports can differ and keep their own render-time check pending separate measurement. Recovery decisions remain independent.

In workspaceDocument/useWorkspaceDocumentAuthoring.markdownFidelity.test.tsx 1104–end the first edit and save previously analyzed the old saved body twice. The changed test measures once per revision across two consecutive saves with the mounted editor, selection and undo preserved. This counts body analyses only. The fidelity and presentation suites passed 64 cases. Hosted recovery for #7017 restored both original sentences after reload. Investigate the discrepancy between visible recovery actions and missing names in the browser accessibility snapshot before changing labels.

### Build draft dialog cancellation on 2e5ef812fc1

Reviewed apps/live-control-ui/src/buildSurface/BuildSurfaceContext.tsx 228–247, buildMarkdownCanvasAdapter.tsx 20–158 and buildMarkdownCanvasAdapter.test.tsx 7–164. Signed-in Build exposed one visible button per exact role name for Review, Restore and Discard with sequential keyboard focus. The abbreviated accessibility snapshot omitted their names. Retain native button text. Escape from Review lost focus and the next Tab reached Discard. Close the native modal before unmount and return focus to the initiating button on cancellation only. Preserve busy guards and document identity checks. Four focus assertions failed before and passed after. Verify native behavior separately because the unit environment simulates dialogs.

### Plain document copies on 158db6161f8

Reviewed apps/live-control-ui/src/tiptap/pageComposer/presentation.ts 40–73 and 187–226, workspaceDocument/useWorkspaceDocumentAuthoring.ts 399–416 and 697–738, buildSurface/buildComposeBridge.ts 494. Scan root types and image positions before any recursive copy. Reject wrappers even after a candidate. For standalone images retain cleaned attributes, block admission, exact surrounding bytes and reopen comparison. On save reuse the locally validated flattened document for serialization. The editor snapshot remains independent from prior edit events.

presentation.test.ts 15–40 and the mounted two-save case in useWorkspaceDocumentAuthoring.markdownFidelity.test.tsx 1104–end failed before and passed after. The image check read 100 nested text getters before and zero after. Direct authoring hook flatten calls fell from three to two per edit and save, excluding internal presentation calls. Local vite-node comparison of the image check alone on 2,000 text paragraphs with null pageBlockId, alternating old and new for 20 warmups then 100 samples each, gave medians of 0.327 and 0.006 ms. This excludes editor, storage and network costs. Repeated work on pages with existing managed images remains open.

### Editing beside a saved managed image on 80e651dae0b

Reviewed apps/live-control-ui/src/tiptap/pageComposer/presentation.ts 188–233, workspaceDocument/useWorkspaceDocumentAuthoring.ts 246–252, 402–415, 689–726 and presentation.test.ts 24–55. Keep one integer beside the existing per-editor diagnostics for the exact saved Markdown. Reject impossible insertions by root count before scanning or flattening. Without wrappers flattening preserves root count, and wrappers already reject insertion. A possible insertion always reparses and verifies the original source and reopened result. The standalone compose bridge keeps its one-shot path.

Three edits with one existing managed image previously parsed the saved source three times in the insertion check and now parse once. Verified changed source with the previous cache and insertion of a second image. Local vite-node comparison with 500 repeated paragraphs and a final standalone image, changing first paragraph text each iteration and alternating order, 10 warmups then 50 samples per version, measured median 6.016 ms before and 0.00138 ms after for the warm helper alone. Cold checks and edits adding a block still parse. No whole-editor timing inferred.

### Layout Escape checks on 55f67368e7f

Reviewed apps/live-control-ui/src/tiptap/pageComposer/PageRow.tsx around 551 and PageRow.test.tsx 298–350 against PlanSurfacePage.test.tsx 5775–5785. Two Escape checks failed on unchanged runtime because jsdom rejects :modal. Verify each actual target is outside any native dialog before mapping the unsupported selector locally for one event. Keep selection, focus, dismissal and uncommitted height assertions. All 33 PageRow checks passed. This does not test a native modal.

### Unchanged artwork during typing on afaa20b0fcf

Reviewed apps/live-control-ui/src/tiptap/MarkdownEditorCore.tsx 98–159, tiptap/extensions/MediaImageNode.tsx 12–49 and 76–98, media/useSavedMediaImage.ts 1–end, tiptap/pageComposer/PageRow.tsx 300–380 and buildSurface/buildComposeBridge.ts 205–219. The first text transaction stamped every plain paragraph. Replacing the parent of an untouched image destroyed its view. Undo repeated that lifecycle. Defer stamping only for non-paste inline text replacements inside a text block on plain documents without identities or empty paragraphs. Retain structural edits, paste, duplicate repair, reviewed insertion and history rules. Keep authenticated reads, generation checks, revocation and pending request sharing unchanged.

Mounted editor in media/useSavedMediaImage.test.tsx (new final case) with three keystrokes and undo measured six authenticated calls before and two after. Retains the original image element and revokes its URL once at unmount. PageRow.test.tsx around 141 verifies that emptying a paragraph still assigns spacer identities. The broader experimental skip failed the clean-arrival paste case and was rejected. 272 focused checks passed with React act warnings. Structural changes may still remount views.

### Inventory refresh and release UI inputs on 30d4a222685

Recursive Git blob comparison against 767fe504f92 found 9,941 paths, 2,740,702 lines counting the final unterminated line in each NUL-free blob and 116 binary candidates. 9,246 paths retained the same blob, 609 changed, 86 were added and 15 removed. These are inventory counts. Carry a prior range only after matching the blob or rechecking the range. Added and changed files require reconciliation, and unchanged files without evidence remain open.

Reviewed .dockerignore 1–40, Dockerfile.production 6–25 and 78–85, Dockerfile.app-recovery 9–11, apps/live-control-ui/tsconfig.app.json in full and .github/workflows/publish-buddy-image.yml 181–200. The UI stage copies the entire src directory before production compilation. Exclude the two UI test suffixes and src/test already excluded from the app TypeScript project. Keep all tests in Git and normal CI. Storybook uses its own checkout and the production build excludes stories. Test-only changes to these paths no longer change the copied inputs. Other excluded harnesses and demo entries remain separate candidates.

Compared two scratch Docker builds using the production UI source COPY and original versus updated ignore file on a Git archive. The local legacy builder copied 1,604 files (18,780,050 bytes) before and 982 (9,508,067 bytes) after. Verified the exact path difference. Extracted each source tree at the same path, forced TypeScript rebuilds and ran Vite with Node 22.23.0, installed workspace dependencies and five hosted guest features enabled. All 204 emitted files matched byte for byte. This measures build inputs only. The final runtime image copies compiled assets. No runtime size or latency gain claimed.

### Conversation history delivery on 0281c440be3

Reviewed apps/live-control-ui/src/agentInteraction/WorldAgentConversation.tsx 180–245, ConversationLibrary.tsx 1–51 and 220–316, planSurface/components/WorldPlanAgentConversation.tsx 43–52, 157–162, 8512–8523, 8624–8630 and 9236–9266 and ui/deferredComponent.tsx in full. Keep activation for recovery, active proposals and Run. Separate archive code and styles from the active conversation. Both history triggers preload on pointer entry or focus. Only mounting starts archive reads. A native dialog in the document body keeps loading, retry and dismissal reachable outside collapsed menus. Closing cancels the mount even if the import completes later.

Vite production builds with the same five guest features enabled reduced the WorldPlanAgentConversation JS chunk from 626,736 to 607,314 bytes and CSS from 50,402 to 41,448. Opening history now needs a separate 22,108-byte JS and 9,154-byte CSS pair on first use. Chunk sizes exclude other imports and do not measure latency. 53 loader and library cases and six selected integration cases passed. WorldPlanAgentConversation.worldHistory.test.tsx 6480–6503 originally failed on baseline by requesting the retired Move to Trash action. Exercise Archive with the same active-pointer transition, newer draft and references assertions. See ui/deferredComponent.test.tsx for cancellation and retry.

Review follow-up covers agentInteraction/mountConversationDialog.ts in full and ConversationLibrary.test.tsx 307–321. Both dialog stages close before removal to return native focus. Verify close while connected, pending read cancellation and real keyboard behavior. The library group timed out during concurrent builds and passed separately.

### Conversation search at e9b48efe926

Reviewed agentInteraction/ConversationLibrary.tsx 47–121, 213–221 and 317–end and ConversationLibrary.test.tsx 1–30, 146–176 plus the new search regression. Keep fresh metadata checks on explicit selection and immutable turn updates for pagination. Opening search and entering three successive queries ran retry grouping four times on an unchanged saved transcript. Isolating transcript rendering by World, conversation, turn array and detail mode reduced this to zero in the mounted test. Blank queries skip title scans. One selection count still guards hidden selections. List row rendering and database costs remain open. This measures work avoided, not elapsed browser time.

### Archive focus at 20fca6cf340

Reviewed planSurface/components/WorldPlanAgentConversation.tsx 2919, 8042–8067, 8154–8159, 8761–8775 and agentInteraction/WorldAgentConversation.planPlay.integration.test.tsx 2192–2204. Signed-in Build on deployment 49419590758 restored focus from toolbar history but left focus on the document body after opening through the collapsed options menu and closing. Focus the persistent toolbar shortcut before opening so native dialog restoration has a visible target. The test simulates a keyboard-focused menu command. Native focus still requires browser verification. Reconcile the 201 changed paths from ff55301339d separately.

### Retained PDF raster at 740e4fd30ed

Reviewed markdownReader/SavedPdfCitation.tsx and planSurface/components/SavedStatblockPdfEvidence.tsx in full, SourceCitationEvidence.tsx 1–130, api/liveApi.ts 1058 and 4474–4477, server routes/agent.py 2010–2027 and 3156–3179, services/native_statement_clause_reads.py 234–275, native_pdf_evidence.py 46–48, build_pdf_region_render.py 1–58 and tests/test_build_pdf_statblock_extraction.py 496–565. Keep principal and exact revision checks, in-flight sharing, per-region authorization and one request-local page. Skip intermediary PNG compression. Poppler P6 at 750 × 1000 takes 2,250,016 bytes even for blank pages (previously 3,667 blank and 2,043,518 noisy). The existing 1000-pixel scale limits ordinary RGB pages to roughly 3 MB of payload per cached page. Process memory includes pipe copies and decoded buffers.

Alternating old and new render_region locally, one warm-up then five calls each, median milliseconds for full page and normalized crop (0.11, 0.21, 0.69, 0.84). Blank 600 × 800 PDF 32.5 → 18.0 and 30.6 → 13.8. Pillow PDF of 750 × 1000 repeated text on white 271.1 → 77.0 and 242.4 → 47.9. Same over seeded RGB noise 130.5 → 75.1 and 98.7 → 43.7. All six outputs byte-identical across runs. Excludes transfer, OCR, storage and UI. Added a two-color vector crop check for P6 transport and PNG output. Eleven focused tests passed.

### Hosted PDF capture tools at 08f5cd1ef45

Deployment 49424120961 exposed a dead end in Build. After a retained page-two crop, PDF.js returned the correct heading but manual OCR failed before network dispatch. Reviewed buildSurface/BuildPdfPreview.tsx 40–89 and 368–425, BuildPdfCaptureReview.test.tsx 1–176, api/liveApi.ts 488–504, 765–782, 939–948 and 1427–1446, liveApi.nativeGraphExplorerAuth.test.ts 830–853, server routes/agent.py 2920–2923 and 3013–3043. Both standalone OCR and capture review use local-only routes. Mount their controls only with the existing loopback check. Keep hosted extraction from regions, retention and text tools independent. The repeat-capture regression failed in hosted mode before the change and passes in both modes afterward.

### Captured PDF text at 3694458a480

Reviewed buildSurface/BuildPdfPreview.css in full, BuildPdfPreview.tsx 288–345 and 361–420 and BuildPdfCaptureReview.test.tsx 89–180. In signed-in Build the warning ran directly into the label and wrapped around a narrow inline textarea. Use a named full-width field with a separate accessible description. Keep the toolbar height cap and vertical resizing. Both local and hosted fixtures recover text after a failed layer read and verify name and description independently. Fifteen focused capture tests passed.

### Retained crop actions at 918573d08ae

Reviewed buildSurface/BuildSurfacePage.tsx 105–134, BuildDocumentCreateControl.tsx 577–598, BuildPdfPreview.tsx 128–230, 387–396 and 488–584, BuildPdfCaptureReview.test.tsx 89–184 and server routes/agent.py 2920–2923 and 3617–3625. Reopen retained region validated an already open crop then invoked a callback which ignored the result when shortcuts were disabled. Remove that action and its one validation POST from this path. Keep first admission and keep validation before saving a shortcut where enabled, independently of OCR availability. Retain focus while busy, reject duplicate clicks and scope feedback to the initiating capture. Sixteen capture and two focused transport tests passed. No change to server access or retention.

### Workflow parsing at 6cd77b6d1b1

Reviewed .github/workflows/agent-legacy-import.yml 1–64, rules-only-runtime.yml 1–69, hosted-validation.yml 1–74, world-ownership-core.yml 1–59 and 114–126, scripts/ci_contract.py 144–159, scripts/ci_app_database.py 132–163 and tests/test_ci_local_frontend.py 409–427. Four failure suites without jobs on main push 6cd77b6d1b1. The [Actions context table](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts#context-availability) permits runner in step env but excludes it from job env. Scope the workstream root to the contract invocation which claims the disposable database. Preserve the job seed, permissions, path filters, command selection and manual-only long workflows. Four regression failures before, four passes after plus two trigger and command guards. Remaining commands and database teardown still need separate review.

### Rules-only test setup at 385ae83ada4

Reviewed tests/test_rules_only_parent.py 162–164, 236–238, 268–270 and 301–end, tests/conftest.py 22–38, tests/application_state/isolate_dsn.py 1–end and database_fixture.py 109–end, scripts/ci_app_database.py 160–220 and apps/live_control_server/services/rules_only_runtime.py 43–95. Keep assignment locking, migration, restoration, identity and teardown checks. All four integration functions explicitly request the database. The later budget probes build their own in-memory delegate. Drop the redundant module marker inherited by those probes. Pytest setup plans had the same 66 IDs before and after, with 66 then 34 disposable database fixture requests. Confirmed every integration case retains its fixture. All 32 budget cases passed locally in 2.45 seconds with the ordinary DSN isolation guard. Hosted baseline 49429198777 took 126.88 seconds for all 66.

### World inference for saved links at 87c08497856

Reviewed selectedWorld/SelectedWorldContext.tsx 51–288, SelectedWorldContext.test.tsx 69–116, 140–158 and 421–end, App.tsx 94–122, auth/HostedAuthGate.tsx 125–139, api/liveApi.ts 1330–1336 and 3574–3591, planSurface/PlanSurfacePage.tsx 635–681 and 1267–1302, server routes/world_containers.py 27–53 and services/hosted_native_graph_access.py 179–193, 1376–1385, 1403–1441 and 1469–1483. Preserve explicit parallel reads and admitted Adventure snapshots. Use signed-in exact lookup after a saved object supplies its World. Keep legacy routing and catalog fallback when no exact binding exists. Denial and mismatches cannot fall back to catalog access. The exact route also warms authorized sources in the background.

Five new inferred lookup cases failed before, 50 focused UI checks passed after. Selection alone still makes one World request. Synthetic compact JSON for 100 public records with 32-digit World IDs, names Fixture 0–99 and no optional bindings measured 21,044 bytes for the list and 207 for record zero. No end-to-end latency claim. Build destination choices and Adventure inventory are separate reads.

### Build destination refresh at 86896c53825

Reviewed buildSurface/useBuildWorkspaceDocumentController.ts 122–169, 327–371, 510–550, 723–805, 841–866, 882–932 and 973–1005, BuildDocumentCreateControl.tsx 329–364 and useBuildWorkspaceDocumentController.test.ts 365–396, 695–777 and 1585–1772. Keep destination discovery on mount and refresh after creating or reconciling a new World, including when the subsequent Page write fails. Existing campaign and World selections resolve locally. Skip the unrelated World list request before creating a Page or importing Markdown there. Keep Page inventory refresh and all scope and recovery checks.

Controller request counts including initial discovery went from two to one in three cases (Page create, Markdown import and alternate existing World import). New World create and import both retained two reads. All 64 controller cases and TypeScript passed. Counts exclude any later navigation remount or independent shell reads.

### Home after library Page deletion (base 02913edf724)

Reviewed home/homeContinuation.ts 1–55 and tests 1–44, SignedInHome.tsx 13–29, workspaceLifecycle/WorldLibrary.tsx 203–241 and test 216–235. Build and Home remember separate destinations. After #7132 live cleanup, Home retained a deleted Page across reload. Clear only the matching account, World and Build document after successful deletion and reuse inventory notification for mounted Home. No extra network read. Regression failed before fix, then 30 focused checks passed including PDF and Adventure isolation. Verify signed-in deletion and reload at release. Other object types remain open.

### Rendered Home deletion regression (base 0c332a4eab4)

Reviewed workspaceLifecycle/WorldLibrary.test.tsx 1–32 and 217–251 against home/SignedInHome.tsx 13–52. Replace storage-only evidence with the rendered Continue href through preview, cancel, successful confirmation and a fresh Home mount. Temporarily removing Home's inventory subscription failed the mounted assertion with documentId=a still present. Restoring it passed all 23 library tests. This isolates the account and chrome wrapper and does not replace hosted deletion verification.

### Continue after deleting library objects (base 06ca6e0a1ee)

Reviewed home/homeContinuation.ts 1–79 and tests 1–67, workspaceLifecycle/worldLibrary.ts 9–53, WorldLibrary.tsx 25–56 and 201–240, WorldLibrary.test.tsx 78–189, statblocks/savedStatblockLocation.ts 1–26 and chrome/appNavigation.ts 25–31. The three successful deletions left the saved Home link pointing at a removed object. Reuse the session's parent identity, discard stale card and revision references, keep unrelated Build content and preserve other sessions. No new request or listener. Prep can retain an unrelated run, so follow the mode decision in chrome/appNavigation.ts 78–85. Only resume active sources per playable_admission.py 220–234. Three red regression cases, then 44 focused checks passed plus TypeScript. Hosted destructive checks pending. This covers confirmed deletions in this browser only.

### Campaign session list (base fce57655319)

Reviewed PlaySurfacePage.tsx 460–484, routes/play_runs.py 83–96 and 193–237, services/play_run_registry.py 826–845 and 865–893, application_state/play/service.py 59–67, 119–133, 187–236 and 464–523, play/repository.py 95–136 and 156–174. Campaign listings still loaded one sealed manifest per run. Validate all campaign owners before using the existing World batch reader, then pair by run ID in listing order and verify each manifest and progress. No change to single reads or World listing.

Disposable PostgreSQL test_play_runtime_postgres.py 123–155 observed two manifest SELECTs before and one after on the same two-run case. Empty lists issue none. No wall-time or hosted speedup claimed. 18 focused cases passed including test_live_play_runs.py with local operator admission, ownership and missing/corrupt data. Shared snapshot reader supports World runbooks (workspace_document_registry.py 898–971). Test the unchanged World binding after campaign rejection. Hosted campaign list is denied (test_hosted_auth.py 1155–1161), so production cannot exercise this path. Separate unresolved test_hosted_launch_denies_deferred_product_apis expects route policy denial and saw context required, both 403. Investigate independently.

### Hosted denial expectations (base a22b56c0135)

Resolved the deferred route test mismatch above. Reviewed tests/test_hosted_auth.py 34–54, 152–162 and 1134–1162, main.py 540–544, hosted_native_graph_access.py 196–207 and hosted_auth.py 700–716. Explorer prepare, confirm and operation reads have registered World resolvers and reject empty context. Legacy query and campaign listing lack hosted resolvers. Assert each specific denial and keep the OpenAPI check. Removed redundant environment setup. Three focused tests passed across five 403 responses. No product access change.

### Inventory refresh and session progress (dde2b2d4794)

Compared recursive path and blob identity to 767fe504f92. Of 9,972 paths, 9,137 are identical, 714 changed and 121 new. Another 19 were removed. Counted 116 NUL-containing blobs and 2,746,264 lines in the remaining files including final unterminated lines. This is inventory only. Unreviewed and changed ranges remain open.

Reviewed apps/live_control_server/services/play_run_registry.py 130–185, 398–429, 610–644, 652–682 and 743–771, src/application_state/play/service.py 187–230 and tests/test_play_run_progress.py 192–216. Both callers check already parsed progress. Avoid recreating it, sorting resolved beats and copying maps to check emptiness. Keep normalization for admission and require absent optional identifiers, rejecting even empty strings as evidence of an empty session.

Median microseconds per call over five batches of 2,000 using timeit on empty_play_run_progress with 0, 10 or 1,000 distinct beat IDs and matching note entries were 1.592 to 0.118, 2.091 to 0.043 and 69.525 to 0.043. Excludes storage, networking and rendering. The new field matrix failed before the change. Nine focused cases passed with disposable PostgreSQL including native readiness, corrupt progress, historical V1, V2 replay and hosted owner checks. Separate remaining candidate at play_run_reference_manifest.py 872–878 parses the sealed manifest again after admission.

### Single-pass Adventure opening (base 40e07c21917)

Reviewed PlaySurfacePage.tsx 729–803 and 1105–1156, routes/play_runs.py 446–462, services/play_run_reference_manifest.py 415–444 and 863–897, play_run_registry.py 328–355 and 851–867, application_state/play/service.py 119–133, 164–246 and 431–472, and tests/test_world_play_runs_v2.py 718–837. The exact run, sealed manifest and persisted progress are admitted in one transaction. Retain the original parsed values for the response inside this request, including empty progress. Other reads still validate fresh storage. Never substitute normalized progress for saved progress.

Instrumented HTTP opening against disposable PostgreSQL. Run reads, manifest payload parses and explicit progress model validations changed from 1/2/2 to 1/1/1. The route retained the saved run JSON. Corrupt progress and an unknown manifest each returned 500 and restored progress reopened correctly. Eleven focused tests passed including discarded sources, rebase, agent pin continuity, hosted ownership, historical sessions and campaign corruption. No end-to-end timing claim.

### Adventure edition reads against 108fa1e4a46

Reviewed play/edition_service.py 61–167 and 310–315, play_run_edition_structure.py 1–124, content/playable_admission.py 148–168 and 194–234, play/service.py 96–112, agent_play_surface_context.py 561–646, 681–716 and 735–790, test_play_run_edition_structure.py and test_play_run_editions_postgres.py 745–800. Reuse two immutable structure digests per verified content hash in the existing bounded cache. Recheck membership against the current manifest and every historical proof against the origin. Keep byte checks and permissions fresh. Separate follow-up for repeated agent manifest parsing and legacy context helpers.

Disposable PostgreSQL read_content, 36,701 bytes, median of nine cold/warm pairs clearing the cache before each pair. Zero edits cold 8.99 → 8.33 ms and warm 8.57 → 5.55 ms. Three edits cold 16.74 → 16.65 ms and warm 8.98 → 5.91 ms. Service only. 25 structure tests and 26 focused integration cases passed including changed membership, different origin, eviction and corruption.

### Adventure agent snapshot against 112bbf6f108

Reviewed play/service.py 178–187 and 201–243, play/edition_service.py 96–167 and 229–255, play_run_edition_structure.py 33–124, play_run_registry.py 485–537, agent_play_surface_context.py 708–796 and 908–916, test_agent_turn_route.py 285–296 and test_agent_play_surface_context.py 830–909. Use the parsed v2 model from the same locked snapshot for current and historical session turns. Origin membership covers beats, scenes, choices, options and edges. Every edition must match that proof. Keep identity checks, authored slice extraction and the separate historical origin path.

Before, the aggregate and agent each parsed the same manifest and the agent repeated the structure scan. The instrumented saved turn now reads and parses one manifest, locks one pin and performs zero additional sealed-structure comparisons. 31 focused tests passed including stale state, corruption and HTTP replay. No inference latency claim.

### Retire unused Adventure receipt creation against 4804160f908

Reviewed agent_play_surface_context.py 70–76, 559–705, 841–893 and 1040–1155, agent_turn_service.py 6158–6193, agent_conversation/types.py 387–405 and 590–618 and test_agent_play_surface_context.py 577–626 and 702–828. Repository search found only tests requesting new V1 receipts. Remove that producer and the committed object it alone retained. Preserve decoding and reconstruction of historical pins. Exercise the real V2 session path for new turns and build an independent old receipt from persisted fixture identities for replay.

16 focused cases passed. Three initially expected an obsolete filesystem argument, corrected to the keyword-only World lookup. Both Plan and Runbook fixtures cover metadata and body changes, progress advancement, foreign Worlds and corrupt revision pins. No shipped call site changed or runtime speedup claimed.

### Adventure progress writes and rebase against 34eec221401

Reviewed src/application_state/play/service.py 150–310, 575–644 and 721–822, services/play_run_registry.py 923–957, play_run_reference_manifest.py 415–479, tests/test_play_session_forks.py 1–51 and tests/test_world_play_runs_v2.py 760–816 and 1055–1124. Retain the validated source model from the locked transaction. Validate the target document once for run identity, grammar comparison and admission of existing progress. Preserve incoming progress checks and source corruption rejection, even on replay.

FastAPI PUT with disposable PostgreSQL measured manifest payload parses of 2 → 1 for a progress save and 4 → 2 for a rebase. Both assertions failed on the base at those original counts. 24 focused cases plus eight rebase transaction cases passed including stale revisions, fork transitions, racing edits, corrupt progress and manifests, rollback, both grammar mismatch directions and exact replay. No wall-clock claim.

### Fresh Adventure session creation against cc38512b4f6

Reviewed play/repository.py 1–73 and 138–154, play/session_encounters.py 48–70 and 97–198, play/service.py 96–113 and 133–149, content/playable_admission.py 78–136 and 148–168, tests/application_state/test_run_scene_encounters_postgres.py 22–109. PostgreSQL INSERT RETURNING supplies each stored row. Validate both returned rows together against the source pin and receipt before commit. Replay, inspection and cancellation still reload persisted data.

Measured get_run/get_manifest calls on disposable PostgreSQL creation with a scene template. Base 3/2, now 1/0. Each call issued one SELECT. Retain the preflight collision check. 24 focused tests passed including fresh World HTTP creation, campaign creation, rollback, concurrent capture, cancellation, scene order and replay after a source change. No browser timing claim. Repeated source scans remain a separate investigation.

### Adventure preparation preview against c76cc2416dd

Reviewed play/session_encounters.py 417–474, play_run_edition_structure.py 1–98, plan_playable_body_target.py 121–136, 200–240 and 329–340 and test_run_scene_encounters_postgres.py 336–404. Share the validated Markdown traversal within the preview. Keep the independent grammar scan, compare label IDs to membership, display in source order and save in canonical order. No parsed tokens retained across requests. Creation still independently verifies its locked source.

The regression test counted two MarkdownIt parses before and one after. 36 focused cases passed. Six before/after structure signatures matched including BOM, CRLF, frontmatter and edges. Disposable PostgreSQL service medians 43.10 → 25.21 ms for ten alternating pairs on V2_SOURCE_MARKDOWN extended by 1,000 short paragraphs with emphasis (37,399 bytes). All returned previews matched. Excludes network and rendering.

### Adventure creation membership against 13fe83a562f

Reviewed play/session_encounters.py 102–181, services/play_run_edition_structure.py 36–122, play_run_reference_manifest.py 445–479, 605–617, 638–690 and 692–828, play_run_registry.py 435–484 and tests/application_state/test_run_scene_encounters_postgres.py 38–57 and 378–401. Creation validates the locked Markdown independently of preview. Seal that typed membership directly and derive the selected scene parent from it. For sources without scenes take the first spine or first admitted Beat before canonical sorting. Remove the separate fence walker and avoid building edition signature JSON for creation.

Disposable PostgreSQL creation counted calls to the v2 marker parser. The five-marker scene fixture changed 10 → 5. A three-Beat fixture with optional first and two spine Beats changed 9 → 3. Both failed at the original counts before implementation. The first authored spine opens while the later spine sorts first in the persisted manifest. 51 focused session, opening and structure tests plus eight v2 manifest cases passed including fenced examples, invalid grammar, replay and corruption. No end-to-end timing claim.

### Historical passage matching at 2e695afee1a

Inventory against 767fe504f92 counted 9,973 blobs (9,127 unchanged, 724 modified, 122 added, 19 removed), 2,747,465 lines in 9,857 text candidates and 116 binary candidates. Remaining ranges still require review.

Reviewed src/application_state/agent_conversation/context_trace_store.py 686–772, context_trace.py 60–84, 320–337 and 478–522, tests/application_state/test_agent_conversation_historical_trace_postgres.py 120–155 and 169–298. Keep group authorization and per-material route checks. Index exact passage identities inside each group and reject ambiguous matches. Ten references went from ten observation scans to one. No SQL or model input changes. 33 focused cases passed including compaction and retry.

Separate Build recovery fixture follow-up for authoring owners: tests/test_build_authored_references.py 189–213 reaches tests/test_agent_build_governed_graph.py 269–278 without a native principal. All 13 process-loss cases fail GM authorization at agent_turn_service.py 8444–8447 on unchanged base too, before historical validation. Retain access checks. Also inspected service lines 3017–3036.

### Trace append projection at ca4b84ad602

Reviewed src/application_state/agent_conversation/context_trace_store.py 152–241 and 450–504, context_trace.py 439–465 and tests/application_state/test_agent_conversation_context_trace_postgres.py 206–242. Opening prompts, source passages and regular appends replace observations immediately after dumping the old trace. Omit those discarded dictionaries. Keep full validation, replay checks, failure transitions and persisted JSON. Retain observations when closing or marking incomplete.

Local Python model rebuild only, best of three runs of 50 calls, microseconds per call. Dump in Python mode and validate with the same ordered list of retrieved decisions, before and after excluding observations from the dump. Equal models at 0 (7.5 vs 7.7), 128 (242 vs 190) and 512 (952 vs 739) decisions. No claim about network or provider latency.

### Closing Agent traces at 49feab8d296

Reviewed src/application_state/agent_conversation/context_trace_store.py 245–324, repository.py 89–106, 391–420, 2326–2363, 2378–2386, 2406–2446, 2568–2590, 2598–2627 and 2992–3056, service.py 2170–2181, and migrations/versions/20261122_0186_active_plan_events.py 52–94. Terminal transitions exclude, retire or settle checkpoints before trace closure. Reuse the returned execution, including SQL NULL. Keep reconstruction when reclaiming an expired running attempt before a terminal write.

Reviewed tests/application_state/test_agent_conversation_context_trace_postgres.py 48–72 and 245–278 and test_native_play_graph_postgres.py 327–397. Completed, failed and interrupted cases each went from one extra reconstruction SELECT to zero. The trace lock and save remain. Added missing graph and source evidence checks. 50 focused PostgreSQL cases passed including checkpoint interruption.

### Conversation export at a880db9b3b0

Reviewed apps/live-control-ui/src/agentInteraction/ConversationExport.tsx 1–end, conversationExport.ts 1–20 and 72–145, conversationExport.test.ts 1–55 and 92–105, shared/downloadBlob.ts 1–end, api/conversationLibraryApi.ts 71–130 and conversationLibraryApi.test.ts 1–11 and 194–217. Verified apps/live_control_server/routes/conversation_library.py 183–231, src/application_state/agent_conversation/library.py 548–578 and service.py 145–149 and 1806–1820. Keep ownership, cancellation, retry lineage and both metadata fences. Request the existing 100-turn maximum only for full and digest export pages. History stays at 50. Older selector fallback remains isolated pending retirement.

For 100 turns, transcript requests drop from four to two, and for 103 from six to four. Both still read metadata twice. A single turn has no reduction. The earlier browser download timeout remains unattributed. 61 frontend tests, both TypeScript checks and tests/test_conversation_library_routes.py 332–355 passed. The FastAPI test passed outside the sandbox after the sandboxed invocation stalled.

### Transcript membership at 484c9dad6ce

Reviewed src/application_state/agent_conversation/service.py 1782–1837, repository.py 1152–1162, 1212–1233, 1479–1497 and 1539–1579, library.py 37–86 and 530–578, retry.py 382–416 and migrations/versions/20261001_0010_agent_conversation.py 86–111. A page containing turns already proves membership through both SQL predicates and the composite foreign key. Keep the existence check for empty pages. Keep pending delivery and retry lineage in their snapshot. This removes one parent SELECT per populated page in each export pass and opening history.

Reviewed tests/application_state/test_conversation_library.py 22–58, 201–214 and 550–601. The new test measured two parent reads across two populated calls before and zero after. Seven focused PostgreSQL tests passed. A separate graph round trip passed its read checks then failed at tests/application_state/test_agent_conversation_postgres.py 1256 on base and branch. Lines 1248–1283 assume downgrade through a forward-only first-save migration and a stale 0052 head. Separate historical migration testing from current read coverage without removing the 0244 safeguard.

### Graph receipt migration coverage at a99680b87a8

Reviewed tests/application_state/test_agent_conversation_postgres.py 708–713, 1012–1029, 1096–1126 and 1205–1314, database_fixture.py 79–109 and 122–143, src/application_state/cli.py 29–44 and 81–84 and migrations/versions/20261004_0016_agent_turn_graph_context_receipt.py 126–147. The test stopped at the intentional 0244 downgrade refusal before reaching its target. Keep that safeguard. Use the installed single head and the existing empty phase of the serial disposable fixture. Seed synthetic conversation, turn and reference rows into 0018. Upgrade from 0017 with V1 execution and from 0016 without execution. Verify stored fingerprints, receipt, completion, execution, service replay and malformed receipt rejection. Confirm 0016 refuses to drop populated context. All three focused cases passed in 10.31 seconds. No production changes. Other historical downgrade assumptions in this module remain open.

### Command ledger migration coverage at 4806fd34f49

Reviewed tests/application_state/test_agent_conversation_postgres.py 4055–4108, src/application_state/migrations/versions/20261008_0019_agent_command_resolution.py 1–end, 20261001_0010_agent_conversation.py 49–82 and 20261126_0198_conversation_retained_identity.py 1–50. Retain immutable outcomes and occupied receipt protection. All four tests previously stopped at the unrelated 0244 first-save safeguard. Exercise the actual 0019 downgrade on the serial disposable fixture. Require the ledger-specific database error, unchanged revision and exact current-service readback after forward migration for confirmed, retired and blocked outcomes. Check rollback of failed resolution separately from empty table removal and recreation. Four focused cases passed in 14.77 seconds after checking PostgreSQL SQLSTATE and primary message directly. No runtime or migration change.

### Trace and accounting guards at 3a794a44a08

Reviewed tests/application_state/test_agent_conversation_postgres.py 447–468, 506–538, 1249–1276, 3390–3407, 3614–3634 and 4246–4316, test_combat_mechanics_adoption_postgres.py 18–30, src/application_state/engine.py 12–20, migrations/versions/20261013_0022_turn_context_trace.py 1–end and 20261016_0025_nullable_execution_counts.py upgrade and downgrade. Four cases previously failed at the unrelated first-save safeguard. Exercise the owning refusal directly on a disposable connection without commit, then reload the interrupted trace and all three uncapped execution versions. Retain malformed-policy rejection, event counts and token accounting. Test finite preservation once instead of three times, sharing the synthetic turn fixture with receipt migration tests. Verify an actual 0025 to 0024 downgrade and upgrade to head. All 12 focused PostgreSQL cases passed together in 32.89 seconds. No production code or migrations changed.

### Header Trash dependency at 14369fbb552

Reviewed apps/live-control-ui/src/chrome/CompactAppNavigation.tsx 1–48, 99 and 167–195, workspaceLifecycle/campaignTrashScope.ts and its test in full, WorkspaceTrashControl.tsx 1–113 and test 5 and 97–end, workspaceTrashApi.ts in full and test 25–end, api/liveApi.ts 83 and 4008–4038, api/types.ts 2825–2837, WorldLibrary.tsx 1–38 and 121, and planSurface/PlanSurfacePage.tsx 3036–3042. The last production publisher disappeared in #6734. Remove the unused subscription, campaign adapter and orphaned frontend calls. Keep server recovery, World ownership and revision checks. Replace the obsolete campaign confirmation case with same-object World switching. Remove the deleted scope test from ci/test-classification.json.

Local Vite production manifests, union of index.html and BuddyApp static imports plus CSS, 9 files per build. 645,793 to 636,074 bytes, 177,417 to 174,873 summed independent Python gzip bytes. No Trash inventory code on startup. No latency claim. 72 focused cases, both TypeScript checks and inventory passed. Compiled loopback preview with synthetic signed-in session and Willow World showed a single header row, readable empty World Trash and two-stage Escape returning a visible focus ring to the Library folder.

### Guest review dependency at e29be0bc2ec

Reviewed apps/live-control-ui/src/BuddyApp.tsx 30 and 184–189, guestRelease/GuestReleaseDrawer.tsx 1–9 and GuestReleaseReview.tsx 1–45 for startup. Keep explicit Load prepared copies. Gate the dynamic drawer import at build time so its CSS stays out of disabled builds. Enabled builds fetch the drawer on authenticated managed Graph entry.

Same static manifest measurement as above, nine assets. 636,074 to 634,143 bytes and 174,873 to 174,448 gzip. No drawer selectors in disabled assets. Enabled local preview with synthetic authenticated Willow showed the collapsed control, click expanded it and Enter collapsed it with no guest release request. Graph backend unavailable in fixture, no publication or graph data tested.

### Managed graph inspection index at 1434dfe1960

Reviewed apps/live-control-ui/src/LocalWorkspace.tsx 18–47, appEntryShared.tsx 23–99, nativeGraphDemo/NativeGraphDemo.tsx 1024–1083, managedNativeGraphApi.ts 278–340, 397–429, 540–552 and 590–599, managedNativeGraphApi.test.ts 64–94 and 373–414. Keep shared warm reads, explicit fresh reads after activation, validator, immutable snapshot and per-client pin checks. Chronology needs the pin alone. Allocate the per-snapshot node membership set on first node inspection.

New regression failed before and passed after. Before inspection or after a pre-aborted call, one ID map pass became zero. Two missing-node inspections shared one pass and sent no requests. Isolated Node 24.22.3 median 0.336 ms for mapping 10,000 frozen synthetic nodes and building the set (101 iterations after 10 warmups). This work moves to first inspection and disappears for uninspected snapshots. No browser latency claim.

### Chronology path preparation at f02cd1b60cc

Reviewed apps/live-control-ui/src/nativeGraphDemo/graphChronologyLayout.ts and graphChronologyLayout.test.ts in full, NativeGraphDemo.tsx 1674–1703 and 2155–2173, GraphChronology.tsx 6–28 and graphChronologyModel.ts 40–80. Keep ordered markers for labels, emit each campaign path during memoized layout, retain only the first linked anchor used for positioning.

Node 24 comparison of 40 campaigns with 50 sequential sessions each in Spiral. Per-render campaign filter comparisons fell from 80,000 to zero. The 40 ordered paths serialized identically (SHA-256 94cdcaf87b4237cd6b8506982e0ec609e02ba64afca65f0dc8dd5e243f77e959). Four focused geometry, sidebar and layout tests passed including multi-anchor and multi-campaign cases. Compiled browser preview with synthetic Willow showed Session 1–3 in order in both modes and a horizontal three-point line changing to a three-point spiral with one chronology request.

### Eventless Graph layouts at 25b4d77b1ed

Reviewed apps/live-control-ui/src/nativeGraphDemo/NativeGraphDemo.tsx 246–267, 1426–1453, 1673–1681 and 2149–2161, NativeGraphDemo.test.tsx 913–941, GraphChronology.tsx 6–70 and 118–130, nativeGraphPresentation.ts 1–end, graphChronologyModel.ts 40–44 and apps/live_control_server/services/native_graph_inspection.py 272–320. The canvas and chronology model use the same display kind. Without Event nodes in the loaded snapshot the catalogue cannot change placement. Skip the pinned request for layout alone, retaining server completeness in the sidebar and all admission and revision checks for actual reads.

Mounted regression failed before and passed after. Line then Spiral made one chronology request before and zero after. Compiled local browser showed all four objects through both modes, then Partial chronology on opening the sidebar. Five focused tests include classified Events, cancellation, retries, sidebar sharing and geometry. No end-to-end timing inferred from browser tool duration.

### Empty World chronology at dbc7c87a173

Reviewed apps/live-control-ui/src/nativeGraphDemo/GraphChronology.tsx 81–93 and 179–192, NativeGraphDemo.tsx 2013–2029 and NativeGraphDemo.test.tsx 913–928 and 1007–1021. Production showed an empty Connected Events region after loading. The shared strip previously explained only a selected object's empty result. Scope the World message to the loaded graph and keep the partial indicator.

Regression failed before and passed after. Five focused tests included populated and partial chronologies and selection changes without a second read. Compiled synthetic preview showed legible light text against the dark sidebar with Partial chronology on a separate line in both empty states.

### Graph display classification at 8f2d99ef712

Reviewed apps/live-control-ui/src/nativeGraphDemo/nativeGraphPresentation.ts in full, graphChronologyModel.ts 27–41, GraphChronology.tsx 65–79, nativeGraphDemoApi.test.ts 258–303 and GraphNodeExplorer.tsx 19–46. Keep sorted distinct raw names and classifications for display. Chronology only needs the kind, including in loading and failure fallback. Compare terms to the first until a different value appears, preserving duplicate, missing, mixed, unknown and legacy semantics.

Mounted regression failed with three recorded-name reads before and passed with zero after. Node 24.22.3 synthetic filter over 10,000 objects with two names each and every fifth node an Event returned 2,000 matches both ways. Median of 51 passes after ten warmups fell from 2.246 to 0.175 ms for filtering alone. 36 focused tests and both TypeScript checks passed.

### Local PDF OCR discovery at b020b96fc0c

Inventory refresh against 767fe504f92 using recursive Git blob IDs. 9,973 paths, 2,749,121 LF lines including unterminated final lines outside 116 NUL-bearing blobs. 9,114 unchanged, 735 changed, 124 added and 21 removed. Relative to 2e695afee1a5, 80 files changed (+2,075/-419). Inventory does not certify review. Reconcile changed authoring files separately.

Reviewed run 1–51, scripts/local_pdf_ocr_env.sh and tests/test_local_pdf_ocr_launcher.py in full, apps/live_control_server/services/build_pdf_ocr.py 68–110. The API requires both remote settings if either exists, including empty values. Skip discovery in that case without touching operator overrides. Keep strict local cache revision and explicit override behavior. Replace per-ancestor dirname calls with Bash path trimming. A counting wrapper on this checkout recorded three calls before and zero after, with the same successful discovery. Consolidated duplicate fixtures and isolated tests from inherited OCR settings. Three remote cases failed before. Eleven passed after, including root termination. No OCR execution, hosted change or model call.

### PDF dice table preview at c84613a6df7

Reviewed apps/live-control-ui/src/buildSurface/parsePdfDiceTable.ts and PdfTableCandidate.tsx in full, parsePdfDiceTable.test.ts 1–34 and test cases for repetition and crossing boundaries, PdfTableCandidate.test.tsx in full and BuildPdfPreview.tsx 304–346 and 406–424. Capture supplies stable, replaced run arrays. Reuse the parsed result while runs and clipping are unchanged. Compute median, header and column boundaries once. Only parser-owned arrays are sorted in place. Preserve ambiguous text, clipping refusal and exact page metadata.

Mounted open, collapse and equivalent locator rerender went from four parses to one. Replacing runs updates the title and clipping suppresses the preview. Node synthetic 100-row table, alternating 101 timed batches of ten after 20 warmups, median per parse 0.117 to 0.099 ms. Discarded a slower Array.from variant. 32 focused tests passed. Synthetic browser fixture reopened all three D6 rows and displayed page and region. Narrow caption wrapped heavily in the isolated fixture, outside this parser change.

### Statblock field preview at e2757315828

Reviewed apps/live-control-ui/src/buildSurface/PdfStatblockCandidate.tsx and its test in full and BuildPdfPreview.tsx 40–89 and 411–415. PDF text can offer an incomplete preview. Manual OCR requires recognizable structure before showing the button. Keep those distinct entry rules but share one field parser. For a complete native capture, mounting and opening previously normalized once on mount and four times on open. Now normalize once per text and defer field extraction until opening. OCR reuses its preflight fields on open. Counts from call paths, no latency claim.

Repeated decoding removed an escaped uncertainty marker from a score row. New regression failed before and passed after. Allow one residual blank line for formatted OCR cells, reject a distant numeric row. 47 focused tests passed including mixed creatures, split digits, HTML, rules and capture review. Synthetic browser preview rendered page 3, armor 14, HP 59 and all six expected scores.

### Repeated PDF crop geometry at 6dfd486d223

Reviewed apps/live-control-ui/src/buildSurface/BuildPdfPreview.tsx 116–126, 186–231 and 264–350, completePdfTextLines.ts and its test in full, BuildPdfCaptureReview.test.tsx 89–213. Partial-line warnings concern any touched line, independently of which fields parse. Preserve strict overlap, inclusive containment, advance, original transformed midpoint and clipping checks. Cache projected text instead of raw PDF.js results only for the displayed page. Keep on-demand reads, retry after failure, page retirement and stale selection cancellation.

Moving a crop off a heading previously increased the conversion spy count from five to ten. It now stays at five and the second capture correctly shows no selected text. All three mounted variants failed before and passed after. 45 focused tests passed across capture, World switches, clipping and candidates.

### PDF crop classification at 344ac2197e1

Reviewed BuildPdfPreview.tsx 328–358 and completePdfTextLines.ts and its test in full. Each crop built a page-sized classification array, filtered and remapped it, mapped transcription, collected whole lines and scanned for clipping. One traversal now produces all four results without the intermediate page arrays. Keep midpoint transcription separate from line completeness because a clipped digit can change a score. The production page 5 left creature warning persisted across margin changes despite correct fields. Exact triggering run unknown, so preserve overlap semantics.

Compared all four outputs against the previous implementation on 10,000 seeded generated cases (seed 125, 0–49 runs, whitespace, edge contact and unterminated lines). All matched. 45 focused tests and both TypeScript checks passed. Traversal reduction only, no latency estimate.

### PDF Event review before first publication at befae1d6dc7

Reviewed apps/live_control_server/routes/pdf_adventure_events.py 1–73,
services/pdf_adventure_event_review.py 1–203 under the same server root and
tests/test_pdf_adventure_event_review.py 1–288. Keep the server binding,
fresh authorization before writes, parent verification and recovery of an
already committed child after interrupted catalog activation. The principal,
prepared operations, source and receipt checks serve different purposes.
The second token decode for a fresh commit checks expiry after receipt lookup.
Revisit repeated verification when the atomic contract settles.

**First-use v2 review fails before WorldKeeper preparation.** The unchanged
test module on disposable PostgreSQL 16 with vector, pinned Core 74ec488
migrations and WorldKeeper 1eeb283 gave four passes and one failure.
The provisioning case expected 200 at prepare and got 409 with
“PDF evidence registration requires a native Graph parent”.
Core native_pdf_access.py 103–116 requires and emits v1 at both the pin and
063b7a7. The two intent-only tests reuse existing evidence, so passing both
cannot prove first-use registration works.

For reproduction, start with the provider-free route fixture. Immediately
before the successful prepare at line 135 record the native head, presence of
the exact bound region reference on that head, and assertion count. Discard
the first packet and prepare again with a fresh operation ID. Sample after
the revoked confirmation, successful commit and replay. For the active v2
control run publish_audience_graph_migration on the initialized empty v1
parent before saving the active binding. Compare only within each fixture.

| Fixture | Before review | After first review | Subsequent observations |
| --- | --- | --- | --- |
| Active v1 | No region evidence, zero assertions | New head, evidence present, zero assertions | Second review and refused confirmation retained that head and evidence. Commit added three assertions on another head. Replay reused it. |
| Active migrated v2 | No region evidence, zero assertions | 409, same head, no evidence or assertions | No packet |
| Provisioning v2 after upload | No region evidence, zero assertions | 409, same head, no evidence or assertions | No packet |

The v2 controls asserted the refusal to isolate its cause. They do not
replace the failing success expectation. Both schemas need read-only review,
one atomic child on explicit first publication, unchanged schema and exact
replay. Verify concurrent withdrawal, sibling deletion eligibility and
interrupted activation separately. Do not force v1 or extend the standalone
prepare write. [Sent evidence to the owners](https://github.com/Drakosfire/DungeonOverMind/issues/119#issuecomment-7725896459).
No hosted mutation or release change.

### PDF statblock source navigation at 6e30573ed21

Reviewed apps/live-control-ui/src/buildSurface/BuildPdfStatblockReview.tsx
25–47, 301–358 and 531–563, BuildPdfPreview.tsx 162–175 and 214–326,
BuildPdfStatblockReview.test.tsx 65–86 and BuildPdfCaptureReview.test.tsx
310–end. The World and review already scope the editor. Within it the file
is scoped by revision and digest. Keep that boundary for the PDF.js task.
The picker previously remounted the viewer per jump, rereading the same
File, recreating the document and resetting zoom. A fresh choice now restores
the page and rectangle even after manual navigation. Same-page jumps also
reuse the canvas. A failed document can retry on selection. Clear a failed
source request when switching back to an already loaded file.

Two regressions reproduced the remount and stale highlight independently.
Initial display and two selections now use one file read and one document
load instead of three. 40 focused tests passed including different revisions
with identical hashes, failed reads and returning to the cached PDF.
No additional file cache or change to authorization. No latency estimate.

Independent review found that preserving zoom could leave the new highlight
offscreen. After render, reveal it inside the source pane only. In a local
browser fixture with the real workspace, PDF.js and two blank pages at
200%, the opposite-column highlight spanned x 162–422 and y 109–346 inside
465 × 455. The second-page highlight also fit. Editor scroll stayed at
720.2 CSS pixels throughout. Added a regression for both scroll axes.

### PDF extraction failure feedback at 617544cc9a7

Signed-in Build on 49481163421 accepted two page-five regions, then showed
generic failure text without a review draft. The precise cause was not
visible. Reviewed apps/live_control_server/routes/agent.py 3116–3227,
services/build_pdf_ocr.py 68–110 under the same root,
apps/live-control-ui/src/buildSurface/StartPdfStatblockReview.tsx 20–87,
its test 54–85 and tests/test_build_pdf_statblock_extraction.py 382–445.
The test double supplied a structured code the real OCR boundary never
returned on a worker failure. A valid in-memory PNG with missing worker
configuration reproduced the string detail before the change. Translate
only the OCR call's 503 to the existing client code. Preserve invalid PNG
422, authorization and generation failures. No worker requests in tests.
34 extraction tests, 15 UI cases and both TypeScript checks passed.
This does not change service availability or establish the hosted cause.

### Explicit PDF region selection at 422a3d3cb9a

Reviewed apps/live-control-ui/src/api/retainedPdfRegions.ts 35–130,
buildSurface/BuildSurfacePage.tsx 66–69 and 122, BuildPdfPreview.tsx
169–186, 396–410, 453–478 and 523–616, BuildPdfCaptureReview.test.tsx
242–308 and StartPdfStatblockReview.tsx 56–83 and 93–129. Hosted verification
on 49482698930 required manually removing page one after adding a page-five
crop. A catalog placeholder had doubled as an extraction selection. Keep
the receipt for reuse and restore coordinates only from a matching shortcut
or explicit region. Preserve whole-document extraction as an explicit action.

The regression rendered the unwanted selected-regions heading before the
fix. Afterward one document open and one later crop request supplied just
that crop with the original digest, without uploading again. For a single
later crop this avoids sending two regions instead of one and removes the
manual removal step. 56 viewer and extraction tests, 11 selected catalog
tests and both TypeScript checks passed. No OCR throughput claim.

Independent review identified a second synthetic selection. Whole-document
extraction persisted its first page locally even if extraction failed. A
two-page regression observed one shortcut write before and zero after,
with both full pages still submitted. Keep existing stored entries since an
explicit full-page selection is indistinguishable from the old shortcut.
57 viewer and extraction cases passed after this change.

### Removing an active PDF region at cd642186f56

Reviewed apps/live-control-ui/src/buildSurface/BuildPdfPreview.tsx 18–29,
232–282, 400–478 and 481–518, BuildPdfCaptureReview.test.tsx 129–211 and
310–332, and StartPdfStatblockReview.tsx 93–128. On deployment 49484749894
removing the sole page-five entry left the capture active. Extraction would
append it again. Clear a matching active selection when removing its row,
keeping other selections on that page and saved shortcuts intact. Share the
captured locator across previews and reduce two list scans per render to
one for the button label and disabled state.

Three retention configurations reproduced the stale Extract statblock action.
After the change all 57 focused cases passed, including removing the other
crop first and clearing a restored selection before capture. Both TypeScript
checks passed. No change to whole-file extraction or service availability.

### Distinguishing PDF regions at eeef2f754bf

Reviewed apps/live-control-ui/src/buildSurface/StartPdfStatblockReview.tsx
1–19 and 90–end, its test 1–40, BuildPdfCaptureReview.test.tsx 205–220,
335–345 and 428–440 and BuildPdfPreview.css in full. On 49486763941
both adjacent crops read Page 5 with identical Remove buttons. Their list
pushed the canvas from y 229 to 317. Use the existing toolbar, number
regions in extraction order and show normalized bounds without producing
thumbnails. Keep the page number and describe the location on each action.
The shared minus button removes only that selection. Focus follows the next
row, previous row or extraction options.

Local browser fixture with four regions showed one row at 900 CSS pixels
and clean wrapping at 350. Fixed pale button contrast on the dark toolbar.
Keyboard traversal exposed the action label with a gold focus outline and
four removals returned focus to Extraction options. 57 focused cases passed.

### Statblock inventory projection at 6699233e9c2

Reviewed apps/live-control-ui/src/workspaceLifecycle/WorldLibrary.tsx 57–113 and worldLibrary.ts 28–35, api/liveApi.ts 3240–3247, apps/live_control_server/routes/threat_drafts.py 99–132, services/threat_draft_store.py 559–629 and models/threat_draft.py 388–424. Keep one locked integrity scan and both ownership checks. Sort detached rows. Construct public summary models only for the requested page. The picker skips those models entirely and retains the five fields used by Build, Adventure and Library.

Reviewed tests/test_threat_draft_routes.py 350–382 and added mixed-scope construction counts to tests/test_threat_draft_store.py. 63 checks passed including hosted revocation. With 150 matching disposable World drafts, local median over 13 batches of five calls fell from 3.21 to 2.97 ms for the picker and 3.12 to 2.99 ms for ten rows. Separate single-call tracemalloc peaks fell from 269150 to 111671 bytes and 267439 to 119100 bytes respectively. Full file reads remain linear. No network or browser timing included.

### Adventure rebase round trips at f37fc23215f

Reviewed apps/live-control-ui/src/playSurface/PlaySurfacePage.tsx 449–508 and 997–1036, workspaceLifecycle/worldLibrary.ts 12–20, routes/play_runs.py 205–238 and services/play_run_registry.py 833–863 under apps/live_control_server. Session lists already batch source and manifest checks. Preserve the title presence signal used by Home after deletion.

Reviewed src/application_state/play/service.py 482–521 and 685–811, repository.py 140–204, tests/application_state/test_play_runtime_world_runs_postgres.py 206–251, test_play_runtime_rebase_transaction.py 47–125 and test_run_scene_encounters_postgres.py 253–265. Rebase already locks the Run and verifies the old manifest before replacing it. Combine the two encounter exclusions and update the existing manifest with RETURNING. Never reconstruct a missing row on rebase.

Disposable PostgreSQL cursor trace for a successful World rebase counted four SELECTs touching encounter guards or manifests before and two after. Other reads excluded. 59 focused tests passed, then all nine rebase transaction tests passed with the new missing-row rollback case. No hosted latency claim.

Independent review added separate proof for a materialized encounter without its preparation receipt in test_run_scene_encounters_postgres.py. Both isolated guard cases passed. The encounter-only check compares Run and manifest before and after rejection.

### Adventure party controls at 4fce44b7abe

Inventory refresh against 767fe504f92 found 9973 blobs, 2750139 text lines, 116 binary candidates, 745 changed, 124 added and 21 removed. Counts are inventory only.

Under apps/live-control-ui/src reviewed playSurface/currentMoment/PlayCurrentMomentCockpit.tsx 229–289, 602–625, 1248–1264 and 1337–1354, its test 457–479, worldContext/worldContextReferences.ts 1–end, PartyLocations.tsx and PartyLocations.test.tsx 1–end and worldContextPanel.css 66–87. Keep group and character summaries, current location, native named details and keyboard behavior. Mount the movement controls on row expansion. Closing an individual row removes its controls. The outer disclosure retains the chosen row on reopening.

40 people, 40 locations and one group mounted 1761 options on entry before, zero after, 43 for one expanded person and zero on row collapse. Real Vite fixture at 300px panel width showed readable summaries, distinct focus outline and contained selects. Enter opened the roster and Scout, keyboard selected Dock, opening Crew closed Scout while retaining Dock in its summary and only three group location options remained. Updated the cockpit test to open the actual row before checking refresh. 85 focused cases and both TypeScript checks passed.

### Party groups dialog at 7d192cce7f9

Production Home → World library → Adventure audit 6566 → Sessions → Session membership 7159 → Party showed only the dialog title. Reviewed playSurface/playSurface.css 605–631 and currentMoment/PlayCurrentMomentCockpit.tsx 889–910 and 1143–1181, plus its test 896–933. In 1449d609b28 deleting the Toolbox selector also deleted the declaration for both preceding Party selectors. Restore their grid and hide only the empty list.

With the real Party rules the existing two-group reopen test failed on the missing Group name field before the fix. The test loads that CSS section because Vitest stubs stylesheet imports and jsdom misparses unrelated :has() rules with colon-bearing scene IDs. Both TypeScript checks and all 85 cockpit and location tests passed.

### Shared Adventure Contents at bc04326954b

Under apps/live-control-ui/src reviewed shared/Contents.tsx 1–end and test 1–end, markdownReader/ReadOnlyBodyContent.tsx 200–208, planSurface/components/PlanCardDeck.tsx 1–end and test 1–46, playSurface/currentMoment/PlayCockpitPanels.tsx 12–164. Keep reader validation, preview fallback and saved media semantics. Closed Contents keeps the disclosure target but releases the scene list, remembers list scroll and skips Run path projection. Memoize individual previews by displayed inputs so selecting another scene does not serialize unchanged rich text. Reopening pays for a fresh list with current content.

A 40-scene Vitest fixture counted 40 reader checks while closed before and zero after. Opening invokes 40, changing selection invokes zero more, replacing one body invokes one. Rerender while closed then reopen verified latest text, retained scroll and no hidden rows. 99 focused cases and both TypeScript checks passed. No timing claim. Further cleanup identified in playSurface.css 560–562 and 1348–1387 and PlayCurrentMomentCockpit.tsx 529–530 and 957–984 for obsolete compact toolbar controls.

### Adventure toolbar focus at 17118917e95

Reviewed playSurface/currentMoment/PlayCurrentMomentCockpit.tsx 524–535, 565–595, 938–1007, 1078–1101, 1130–1142 and 1190–1214, PlayCockpitPanels.tsx 90–130, playSurface.css 560–585, 713–756 and 1346–1431. The More control owns Run record. Return focus there after its own close button disappears. Remove two unattached compact refs, their queued focus calls, an unreachable Escape branch and 70 CSS lines for retired buttons and invisible collapsed toggles. Keep the current Contents button and compact overlay dismissal.

The focus assertion failed before in PlayCurrentMomentCockpit.test.tsx 604–618. Now 99 focused tests and both TypeScript checks pass. Follow up separately on apps/live-control-ui/tests/ui-visual.pw.ts around 51–82, 217–256 and 296 onward. It expects retired compact toggles and a Play panels navigation region. Verify the rendered stories and replace obsolete expectations with current user actions.

### Adventure layout checks at adc3bee2d61

Reviewed apps/live-control-ui/tests/ui-visual.pw.ts 290–end and src/playSurface/currentMoment/PlayCurrentMomentCockpit.stories.tsx 20–105 and 125–222 under that app. Both checks stopped at sign-in. Supply synthetic operator and pinned Run content responses, share one committed revision and match its Markdown digest. Ladle owns the mode query, so keep /play in preview. Check the loaded scene, actual Contents and More controls, panel geometry, inert scene, keyboard dismissal and focus return. Fixed Tab counts no longer reach Contents reliably.

Both Chromium cases passed twice and both TypeScript checks passed. Test-only change. Review earlier screenshot cases separately before changing any baselines.

### Adventure note input at 2172ab29e1c

Reviewed apps/live-control-ui/src/playSurface/currentMoment/PlayCurrentMomentCockpit.tsx 244–290, 1247–1263 and 1336–1347, worldContext/worldContextReferences.ts 14–84 and playSurface/PlaySurfacePage.test.tsx 1141–1169. Keep explicit context removal and blank fallback text to avoid duplicating panel entries. Reuse the prose projection for the same scene object. Replacing a scene, even under the same ID, invalidates it.

The first unsaved note edit in the page fixture called sceneProse twice before and zero times after. The old assertion checked only Hall while editing Gate. Both focused files passed (161 cases including inspection, note recovery and pinned changes), as did both TypeScript checks. This measures work avoided, not elapsed time.

### Adventure inspection and Party lookups at d44a57fd2dd

Reviewed apps/live-control-ui/src/playSurface/currentMoment/PlayCockpitPanels.tsx 12–22, 86 and 138 and PlayCurrentMomentCockpit.tsx 601–617, 888–902, 974–1016 and 1136–1175. Return the inspected scene and parent together, reuse until the beats or requested ID change, and defer group destinations until the menu opens. Keep current membership validation and lookup on explicit selection. No additional deck index.

An unchanged render with two saved groups and Courtyard inspected made four find calls and one some call on the beat's scenes before, one find after. PlayCurrentMomentCockpit.test.tsx checks the closed menu, both destinations after opening and changed prose under the same ID. 162 focused tests and both TypeScript checks passed. This counts searches only.

### Run record saved choices at f304e0aa4bb

Reviewed apps/live-control-ui/src/playSurface/currentMoment/PlayCockpitPanels.tsx 90–end and decisionInteractionModel.ts 40–47. Keep valid selection checks, deck order, note trimming, first-match scene identity, beat fallback and inspection actions. Resolve selected targets while scanning notes once. A closed record or one without scene-linked choices allocates no lookup map.

PlayCurrentMomentCockpit.test.tsx measured 900 scene ID reads before and 40 after for 40 rooms with one recorded choice each plus a missing target. Verified the last room opens and the missing target has no action. Both focused files (163 cases) and both TypeScript checks passed. Counts exclude browser rendering costs.

### Adventure decision branches at 676860faff5

Reviewed apps/live-control-ui/src/playSurface/currentMoment/decisionInteractionModel.ts 1–109, decisionInteractionModel.test.ts 180–233 and 269–end, PlayCurrentMomentCockpit.tsx 311–340, 410–416 and 1054–1063. Keep choice membership checks, selection no-ops, authored order, final relevance, fallback labels, deduplicated follow actions and read-only inspection. Replace separate title, target ID and activation scans with one edge pass per selected choice and a deck walk that stops when all targets resolve. Reuse while deck, choice and selection are unchanged.

For three edges PlayCurrentMomentCockpit.test.tsx measured option ID reads of 12 on mount and 12 while opening and editing a note before, 3 and 0 after. The new draft exposed storage leaking into the later note gate case. Reset test storage before every case in that file. All 176 focused cases and both TypeScript checks passed. No wall-clock estimate.

### World library search and confirmation at d43ebccac7c

Reviewed apps/live-control-ui/src/workspaceLifecycle/WorldLibrary.tsx 58–125, 129–150, 166–195 and 252–282, WorldLibrary.test.tsx 38–54 and 339–378. Keep folder-local loading, abort, pagination and neighbor focus. Normalize the World query once and bypass filtering for empty search. Reuse matching branches and their open files while searching. Reuse the hidden tree during confirmation. Folder state updates, changed current World and new records still render. No request cache or deletion authority changes.

With 40 Pages loaded, a matching search read file names 80 times before and zero after. Preview and cancel read the other 39 names 234 times before and zero after. The folder was fetched once. Counts measure render work, not latency. 61 library, Trash and navigation cases plus both TypeScript checks passed.

### Shared response ownership at cf6a9498d64

Traced workspaceLifecycle/worldLibrary.ts 12–56, api/retainedPdfRegions.ts 84–99 and api/liveApi.ts 3240–3246, 3552–3572, 3612–3630 and 4212–4224. Preserve folder cancellation and scoped identity checks. Reviewed api/inFlightReads.ts 1–end and liveApi.ts 1654–1666, 1700–1744 and 1776–1891. Settlement removes the pending entry before subscriber delivery. Give the final active reader the original body and earlier readers separate clones. Keep caller cancellation, access checks through decoding, write invalidation and distinct rejection-body checks. No response caching.

In liveApi.readEfficiency.test.tsx one reader took one clone before and zero after. Three concurrent readers took three before and two after. One fetch, all bodies independently readable in reverse order. Clone failure rejects only that subscriber. Seven cases reused a consumed response across distinct fetches. Updated those fixtures in readEfficiency, nativeGraphExplorerAuth, projectionAcquisition and rulesLookup to provide fresh bodies per fetch. 380 focused tests plus 20 filtered liveApi contract tests and both TypeScript checks passed. No network timing claim.

### Library pagination at 6de6521a8b2

Reviewed apps/live-control-ui/src/workspaceLifecycle/WorldLibrary.tsx 58–124 and WorldLibrary.test.tsx 56–81, 312–333 and 366–390. Reuse unchanged file rows when appending a page or deleting a neighbor. Reuse the row list across loading and retry state changes. Keep the folder in charge of cursor, cancellation and focus. A late response after switching from Pages to Statblocks was aborted and ignored.

With 40 existing Pages, Load more failing once then Retry appending one Page read existing names 400 times before and zero after. A temporary React Profiler around WorldLibrary summed actualDuration from Load more through the final row appearing, using plain names without getter spies. Median of 21 serial Vitest/jsdom cases per revision was 2.75 ms before and 0.48 ms after. This excludes network latency and browser paint. All 62 library, navigation and Trash cases and both TypeScript checks passed.

### PDF review dependency inventory at 96b87642c13

Inventory against 767fe504f92 has 9,973 paths, 2,750,771 text lines, 116 binary candidates, 758 changed, 124 added and 21 removed. The six provider and recovery drafts remain separate from this count. DungeonOverMind #119 still holds the native reader release.

Rechecked src/application_state/pdf_statblock_review.py 32–119, apps/live_control_server/services/pdf_purge_inventory.py 1–end and tests/application_state/test_pdf_statblock_review.py 29–end. The deletion inventory needs ordered review and revision pairs. It previously decoded every crop to check exact revision membership. Project distinct JSONB revision IDs per draft under the same lock. Reject missing, malformed, non-string and empty references even in unrelated drafts. Keep full payloads for editing, digest checks at the native owner and independent downstream inventories. No public route, activation, migration or change to claim authority.

On the disposable PostgreSQL App fixture, 50 reviews with one repeated revision per review, alternating old and new locked inventory on one connection, one warmup each then 21 measured calls each. At 1, 8 and 64 crops per review the median milliseconds were 0.260, 0.963 and 6.779 before and 0.265, 0.341 and 1.061 after. All ordered pairs matched. Accept the small single-crop cost to avoid repeated decoding. Sixteen focused repository cases plus the temporary comparison passed, including overlapping review saves, exact targets, owner and storage checks and malformed mixed regions. No hosted data used.

### Shared PDF inventory lock at 82f2dd4047d

Reviewed apps/live_control_server/services/pdf_purge_inventory.py 1–end and statblock_acceptance_reconciliation.py 222–277, src/application_state/pdf_statblock_review.py 32–103, mechanics_revisions/service.py 67–85 and combat_encounters/repository.py 51–118. All four readers previously requested the same exclusive transaction lock. Acquire once after ownership and storage checks. Pass the connection, World and revision together in a frozen scope. Keep the fresh read-committed snapshot after locking, independent writer checks, per-draft file locks, integrity validation and historical scans. Never reuse this scope across transactions.

In tests/application_state/test_world_catalog_postgres.py 580–628 the joined guard called the real review lock four times before and once after, removing three SQL statements. A separate save still conflicts inside the guard and succeeds afterward. 24 focused cases passed on the disposable App fixture, including interrupted acceptance, malformed history, concurrent saves, session copies and exact revision matching. The six held deletion PRs use the unchanged outer interface or no inventory. No route or activation change.

### Initial stylesheet at e462959922c

Traced apps/live-control-ui/index.html 1–28 and src/main.tsx 1–16 to the blocking stylesheet. Reviewed src/styles.css 823–1619 for ingestion and corpus selector reachability. Removed 94 unused rules for retired ingestion steps, reconciliation, previews, proof and corpus status. Kept live pane, evidence, roster and shared toast styles. Checked tracked TS/TSX including constructed class names and searched removed names across non-Markdown files. The Mireward demo uses separate recap-prefixed classes and prep.css.

Local Vite production index CSS 54,834 → 47,175 bytes, Python gzip 10,892 → 9,576 bytes. No elapsed-time claim. IngestionModule, savedRuns, IngestionUsage and PartyRegistryModule passed 45 focused cases with React act warnings.

### Recap and party styles at 581bdf4335c

Reviewed apps/live-control-ui/src/styles.css 823–1006, 1569–1582 and 2069–2149 against modules/IngestionModule.tsx 1413 and 1510–1511, modules/PartyRegistryModule.tsx 397–419 and ingestSurface/MemoryIngestPage.tsx 311–344. Elderwyld recap and party panels own their deferred styles. Retained the replace-row margin in the base sheet because the equal-specificity local nav margin must still win. Dropped obsolete toast variants and the absent warning button. The wizard chip is outside this move.

Vite production manifest comparison with #7225 shows index CSS 47,175 → 43,328 bytes (Python gzip 9,576 → 8,903). Recap CSS grows from 563 to 1,985 bytes and Party gains a 2,235-byte stylesheet on demand. No elapsed-time claim. 68 focused MemoryIngestPage, IngestionModule, savedRuns, IngestionUsage and PartyRegistryModule cases passed.

### Elderwyld Ingest startup at eed14d1defe

Reviewed apps/live-control-ui/src/BuddyApp.tsx 207–340, ingestSurface/MemoryIngestPage.tsx 1–25, 85–205 and 311–345, planSurface/graphReviewWorkbench/graphReviewRunSelection.ts 1–52 and ui/deferredComponent.tsx 1–82. Live Elderwyld selection showed World workspace then recap ingestion. The editor request previously waited for the workspace, Ingest page and controller. Start it alongside the workspace for admitted recap entries. Keep all data reads and exact-run validation in their original owners. Share identity names across review detection and controller remounting.

A test holds LocalWorkspace unresolved and observes the editor import. Other Worlds, mismatched campaigns and every exact-run parameter are excluded. 64 focused tests passed. Vite static JavaScript union for index and BuddyApp remains six files, 551,006 → 551,751 bytes. Sharing only identity detection avoids moving the full review parser to startup. No wall-clock estimate.

### Graph Review styles and inventory refresh at 3c68f4c99f2

Git tree versus 767fe504f92 contains 9,978 paths (9,087 unchanged blobs at their paths, 762 changed, 129 added), 21 baseline paths removed, 116 binary candidates and 2,750,406 lines in files without NUL. This measures inventory only.

Checked graph-prefixed selectors in apps/live-control-ui/src/planSurface/planSurface.css 2714–6264 against tracked sources and dynamic class construction. Inspected graphReviewWorkbench/GraphMergeReconciliationMaterializationPanel.tsx 1–34, GraphReviewAuthoringRail.tsx 233–236 and GraphReviewWorkbenchHeader.tsx 113. Retain the retirement notice, workflow tabs, session label and live branches of mixed rules. Removed selectors requiring 71 absent classes. PostCSS comparison of selector, enclosing condition and declarations preserved all 1,011 remaining selector occurrences in order out of 1,124.

Vite shared Adventure and Ingest CSS 108,643 → 99,511 bytes, Python gzip 17,611 → 16,231. 89 focused cases passed across chrome, reader, authoring rail, retirement, workbench, header and published recap. No latency estimate.

### Adventure paper identity at 6cd429b0a84

Reviewed apps/live-control-ui/src/styles.css 108–205 and 225–233, shared/surfaceCardLayout.css 1–40, planSurface/components/PlanSurfaceCanvasFrame.tsx 1–57, PlanSurfacePage.tsx 3337–3343 and ui/GraphReferenceContrast.stories.tsx 24–38. The live card uses paper but its label retained dark-frame ink. Update the paper fixture to use the same card, retire overridden frame and inner sheet decorations and inherit the card ink on both saved and unsaved labels. Keep focus, minimum height and Markdown palette. Slate stays separate.

Relative luminance contrast against #f7ebd7 rises from 1.30:1 (#c7d2e2) to 11.55:1 (#332d25). Nine focused shared layout, toolbar and chrome cases passed. The DOM test checks the inheritance rule in isolation. Real cascade and color require browser verification.

### Workspace editor snapshot at fa4ce7a9109

Traced apps/live-control-ui/src/planSurface/PlanSurfacePage.tsx 1411–1466, 2268–2279 and api/liveApi.ts 3646–3651 through apps/live_control_server/routes/workspace_documents.py 614–632 and services/workspace_document_registry.py 898–974. Keep outgoing draft protection, selection epoch, exact World checks and route authorization. Remove the second transaction and object lookup after a Page miss. Reviewed src/application_state/content/pages.py 79–85, 575–610, 635–657, 842–855, repository.py 16–29 and 49–58, service.py 287–334. Dispatch the joined row under one checked read-only repeatable snapshot. Committed Page reads still exclude playable documents. Keep body, SHA, working-copy and layout validation shared with direct content reads.

Disposable PostgreSQL regression in tests/application_state/test_authored_pages_postgres.py measured two work-object selects before and one after for Adventure. Plan, Runbook and Page each now use one object lookup. Seventeen focused cases passed including missing metadata, invalid and missing IDs, composed Plan cold load, divergent drafts, replay, rollback and hosted authorization. No end-to-end latency estimate.

### Scoped Runbook reads at 053652dcb83

Reviewed apps/live-control-ui/src/playSurface/blankRunbook.ts 246–257, 277–307 and 314–333, StartRunPanel.tsx 530–570, apps/live_control_server/routes/workspace_documents.py 382–405, services/hosted_native_graph_access.py 1314–1326 and services/workspace_document_registry.py 832–879. The scoped record helper used the generic body read before checking ownership, then the snapshot route read it again. Retain the managed World and hosted guards. Check the typed WorkObject and exact World before loading Markdown in a single read-only Content snapshot. Keep body validation for record content status. Separate committed-revision lookups at routes/workspace_documents.py 514 and 549 still need review.

Disposable PostgreSQL HTTP regression observed a body read on the rejected foreign World request before this change. Now zero for wrong World, wrong kind and same-name campaign on both routes, one per accepted request. Ten focused cases passed including CRUD, revision pins, split roots and hosted guards. The snapshot endpoint supports uncertain-create recovery. Do not manufacture production write failures for this check.

### Committed revision draft checks at 3cfec32f61b

Reviewed src/application_state/content/service.py 750–950, repository.py 221–252 and 350–377, apps/live_control_server/services/workspace_document_registry.py 954–1049. Current, exact and locked World Plan revision checks need only the stored working-copy digest comparison. Return a PostgreSQL boolean instead of materializing the working copy. Reuse the validated revision when the requested pin equals the current revision ID. Distinct historical pins still require current owner and SHA validation. The separate route-level Runbook guard and registry metadata lookup remain outside this change.

Disposable PostgreSQL regression in tests/application_state/test_runbook_work_object_postgres.py caught draft Markdown projected before. After, clean, 60,000-character dirty and absent drafts transfer no working-copy text. Exact current revision reads use one revision query instead of two. Distinct historical pins use two. Thirteen focused cases passed including divergent draft admission, World Plan pins and retained sessions. No wall-clock estimate.

### Adventure layout admission at 2a4446378b2

Reviewed apps/live-control-ui/src/planSurface/PlanSurfacePage.tsx 258–269, 719–754, 1202–1263, 1323–1325 and layout replacement calls at 1540, 1717, 1825, 1989, 2135 and 3418, plus src/tiptap/pageComposer/presentation.ts 138–180 under the same UI root. Retain separate fingerprint and block validation for server and local inputs. Keep the resulting editor document together with its layout and exact source until replacement. Editing and restoring a raw layout discard that result. Markdown diagnostics remain independent.

PlanSurfacePage.test.tsx 2498–2583 caught three hydrations for two recovery inputs before the change. Afterward each input hydrates once, including a single saved layout without recovery. Twelve focused cases covering reopen, rejection of a malformed falsy layout and receipts and 73 presentation tests passed. Counts measure hydration calls only.

### World Runbook committed reads at 37081cb21de

Reviewed apps/live_control_server/routes/workspace_documents.py 497–562, services/workspace_document_registry.py 49–83, 832–871 and 924–1049 under the same server root, src/application_state/content/pages.py 858–872 and service.py 750–837 and 932–944. Both HTTP routes now use one repeatable-read Content snapshot for World and kind checks, current revision integrity, divergent draft verification and optional historical lookup. Preserve managed root availability, managed World identity and hosted authorization before and after reads. Keep generic revision reads separate because they also accept Plans and Campaigns.

The new tests/test_world_play_runs_v2.py 256–305 regression measured three Content connections on a current read before and one after. Current and matching pins each read one revision, historical pins two. A mismatched World or Plan reads no body, and corrupt divergent draft bytes fail closed. Twelve focused PostgreSQL and hosted cases passed. This measures Content connections per HTTP request. It excludes World catalog reads and the separate requests the client can issue for current and pinned revisions.

### World session source routing at 99d2136a18d

Reviewed src/application_state/content/playable_admission.py 142–235, src/application_state/play/service.py 38–45 and 435–449, apps/live_control_server/services/play_run_reference_manifest.py 886–899, apps/live-control-ui/src/api/liveApi.ts 4285–4301 and playSurface/PlaySurfacePage.tsx 134–165 and 725–781 under the same UI root. Carry the already validated WorkObject kind on the opening response. Select the matching pinned reader directly. A missing Plan is no longer a reason to try a Runbook. Keep revision SHA checks and current authority reads for rebase.

Local browser from Home via World library and Sessions, with a disposable PostgreSQL World and native Runbook. On reload the original sequence was a generic Plan 404 then scoped exact and current 200. Afterward only the scoped pair remained for revision reads. Both rendered The Gate and More Play controls showed saved Runbook version 1. Local operator authentication used the test profile and a loopback proxy. This exercises #7238 locally, not a production Runbook. Two development opening calls appeared in both traces. The local production build issued one opening request, one exact and one current Runbook request, all 200, and rendered The Gate. Three HTTP PostgreSQL cases and 84 Play, guest and transport cases passed, including a Plan 404 without a Runbook fallback.

### Opaque workspace records at 1c6ac36111d

Reviewed apps/live_control_server/services/hosted_native_graph_access.py 759–804, guest_build_access.py 241–253 and 284–322, workspace_document_registry.py 905–950 and 1356–1377, src/application_state/content/pages.py 578–614 and 845–858 and tests/application_state/test_authored_pages_postgres.py 330–412 and 825–838. Access checks for saved Plans resolved the ID first as a Page and then again as a playable object. Share the editor lookup inside one checked snapshot. A Page record still needs metadata only. Retain the playable draft, current SHA and layout checks. Opening's immutable pin alone does not establish them. Combining HTTP responses would require preserving those checks and the separate guest document policy.

PostgreSQL regression measured two object SELECTs for a Plan record before and one after. Plan draft, committed Runbook and Page each use one object lookup per record or editor read. Page record reads fetch neither working copy nor revision. Seven focused cases passed including missing metadata, divergent composed draft, hosted ownership and guest session isolation. This counts record lookups, not total session requests.

### Statblock Workbench restore at 8e49f29d59b

Reviewed apps/live-control-ui/src/surface/modules/StatblockWorkbenchModule.tsx 762–794, 1977–2029, 2093–2201, 2224–2231, 2282–2448 and 3468–3498, statblockDraftScope.ts 1–42, StatblockWorkbenchModule.test.tsx 152–185 and 271–339 and src/statblocks/revision/StatblockRevisePanels.tsx 1–45 under the UI root. Apply the verified initial draft directly for saved World mechanics and when there is no candidate to reconcile. Keep the fresh membership read after candidate loading, and refresh on explicit request or a write. The old failure test depended on an automatic second read. Exercise an explicit refresh failure and retry instead.

Both mounted regressions counted two getThreatDraft calls before and one after. All 154 module tests passed. Local production build with seeded scoped recovery hint, disposable World and saved mechanics locator showed Open statblock and Refresh proposal history in Build → Statblocks. Restore plus explicit refresh issued two successful draft GETs total and no candidate read. This verifies restoration, not retrieval of an external saved mechanics resource.

### Exact statblock integrity at bc7cf9d5f9e

Reviewed apps/live-control-ui/src/statblocks/StatblockPage.tsx 20–65, InlineSavedStatblock.tsx 1–end, WorldMechanicsAssociationPanel.tsx 29–80 and 169, api/liveApi.ts 4393–4402 under src, apps/live_control_server/routes/statblock_candidates.py 232–267 and services/statblock_saved_revision.py 19–40 and 90–136. Keep the exact read, saved proof, optional portrait and user-triggered association reads. The client and service each verify returned mechanics, including when a different provider implements the client.

In apps/live_control_server/integrations/dungeonmind_statblocks/client.py 80–104 and 211–230 and definition_digest.py 138–end, hash the locally computed canonical text after comparing it with the response. Preserve both digest and receipt comparisons. tests/test_dungeonmind_statblocks_client.py 571–653 counts two canonicalizations before and one after. Median of seven local batches of 500 integrity checks on the resealed exact-revision-response.json fixture fell from 127 to 68 microseconds per check. This excludes network and rendering. All 72 client and digest tests passed.

### Locked draft scans at 31027d14895

Reviewed apps/live_control_server/services/threat_draft_store.py 105–225, 360–496 and 583–629, statblock_candidate_generation.py 1267–1309, models/threat_draft.py 62–69 and 426–441. Like the library picker, resolve the store once per locked scan for candidate source recovery, batch checks and exclusive statblock ownership. Reuse the validated index for the target and competing claims. Retain per-file link containment, embedded identity validation, nonfatal missing candidate metadata and fail-closed ownership checks. No reuse across locks.

Tests in tests/test_threat_draft_store.py 85–130, 862–889, 1637–end and tests/test_hosted_native_graph_access.py 5019–5049. Simulate ownership transfer at the file read because the path no longer crosses the single-record wrapper. Three draft paths previously resolved the directory three times, now once. Purge owner verification loads one index instead of two. Median of nine batches of five local calls over 150 disposable drafts fell from 4.15 to 2.90 ms for a missing candidate and 4.38 to 3.20 ms for a batch read. Both remain linear. 67 focused checks passed including provider denial, interrupted cleanup, revision admission and PostgreSQL receipts.

### Adventure progress admission at 29a7761c48e

Reviewed apps/live-control-ui/src/planSurface/PlanSurfacePage.tsx 2496–2547, playSurface/StartRunPanel.tsx 144–192 and PlaySurfacePage.tsx 461–520. Keep the final latest-session recheck under the intent lock. Traced apps/live_control_server/routes/play_runs.py 195–236, services/play_run_registry.py 155–178, 254–355, 402–433, 619–778 and 833–865, src/application_state/play/service.py 191–295, 484–522 and 560–616. Reads still reject unordered or duplicate saved beats. For both grammars reuse the parsed progress model during read-only admission when beats are strictly increasing, otherwise replace just the beat list on a shallow copy. Validate before checking emptiness so malformed empty collections cannot silently clear progress. Keep source and manifest checks.

tests/test_play_session_forks.py 1–51 and added cases, tests/test_play_run_progress.py 192–218 and 540–574, tests/test_world_play_runs_v2.py 903–925 and 1231–1273. Identity assertion failed on base. 45 focused tests passed including disposable PostgreSQL conflict, replay, rebase, history and hosted access. Median microseconds for _admit_progress_payload over seven batches of 200 V2 calls with 0, 10 and 1000 ordered resolved beats and matching notes fell from 4.61/6.57/240.45 to 2.93/4.50/145.71. Excludes database, network and rendering. World list still constructs response progress from raw records after checking them.

### Session library response at b6b3d451819

Reviewed apps/live_control_server/routes/play_runs.py 195–236, services/play_run_registry.py 30–38, 254–355 and 826–856, src/application_state/play/repository.py 95–137, play/service.py 70–97 and 484–522 and content/playable_admission.py 172–276. Project six fields from verified World aggregates for Library. Skip full response records, progress reconstruction and title map. Keep source, owner, manifest, progress and positive revision checks and post-read authorization. Adventure still receives full records.

Reviewed tests/test_world_play_runs_v2.py 903–925 and 1231–end and tests/test_hosted_native_graph_access.py 3638–3665. Two-session HTTP fixture built two full records on base and zero after. 21 focused cases passed including revoked access, invalid revision and missing manifest. Rechecked with a ghost scene. In-process response construction for 100 synthetic aggregates with 100 note entries each, median of seven batches of 20 calls, fell from 1.089 to 0.184 ms. Peak traced bytes in a separate call fell from 775468 to 125956. Excludes aggregate reads, transport encoding and rendering.

### Production UI inputs at ed78ceef696

Compared to 767fe504f92, 9,978 tracked paths include 9,078 unchanged, 771 changed and 129 added. Another 21 disappeared. Counted 2,751,318 lines outside 116 NUL-containing files. All 116 have distinct blob IDs unchanged from baseline. Inventory does not establish line review.

Reviewed .dockerignore 1–45, Dockerfile.production 16–34 and 87–96, Dockerfile.app-recovery 1–end, apps/live-control-ui/tsconfig.app.json and tsconfig.node.json in full and tests/ui-visual.pw.ts 1–31, 112–116, 145, 173, 204–205. Keep seven Ladle stories, five browser harness entry pairs and one stylesheet, Home witness, overview benchmark, native demo entry and review test harness in Git and verification. Exclude them from the production UI COPY. No runtime consumer needs them. No other Dockerfile copies these sources.

Compared Docker 29.7.2 legacy scratch builds with the production src COPY against db44aaa226b and the updated ignore file. The intervening #7251 touches only docs and evals. Exact 22-file difference, 987 files and 9,484,584 bytes to 965 and 9,374,929. At the same scratch path with installed dependencies, Node 22.23.0, five hosted guest flags enabled, forced tsc and Vite emitted 210 identical files by recursive diff. No runtime speed or image-size gain claimed. PDF and WorldPlanAgentConversation remain over 500 kB minified.

Binary audit by Git tree at this revision, whole-file references and build inclusion only

* All nine binaries in apps/live-control-ui/src matched emitted assets by SHA-256. Home artwork is used by BuddyHome and SignedInHome (home/README.md 8–17 and #6363). The mill also illustrates starter content. Retain the launcher derivative (e19d71512b7, original retired by #2696). All four Bookinsanity blobs match statblock-theme/README.md 33–36. IBM Plex files came from #4241 and #4245. Both families have CSS references and notices in ui/fonts/FONT-LICENSE.txt. The inn's original creation source beyond #6363 remains unverified.
* Retain the twelve ui-visual-snapshots as named regression inputs. Six object WebPs and six cockpit or scene PNGs have explicit test destinations. This does not verify their current visual fidelity.
* Docs contains eight design references, eight BF3B cockpit witnesses and 23 dogfood captures. Twenty JPEGs have directory-level evidence references in the conversation dock, graph pill contrast, recap schema and scene lens handoffs. Preserve historical evidence. The 48 corpus PNGs entered with ff9dcefe756. The eight PDF sources trace to 26a4689674a and f6a02a78fc6 with corresponding character extracts, including the separate original Lysandra Markdown. Preserve corpus originals. Individual campaign provenance and content review remain open. No Docs, corpus or visual baseline blob matched an emitted file.

### Publication validation on entry at 7fafb088148

Traced apps/live-control-ui/src/main.tsx 1–16, App.tsx 1–42, auth/HostedAuthGate.tsx 1 and selectedWorld/SelectedWorldContext.tsx 4 to eager api/liveApi.ts. Reviewed label membership and status gating at 1981–2194, 2262–2272, 2283–2293, 2310–2320, 2331–2341 and 2381–2423. Keep typed integrity responses and required-record checks. Remove four duplicate label inventories and 66 per-label Sets. Own keys of the exhaustive status tables now define membership. Compared old and new mappings by source extraction, identical across 15 operation, 19 identity, 15 proposal and 17 commit entries. Reviewed api/liveApi.test.ts 976–1022 and added inherited property cases. All 146 module tests and tsc -b passed.

Vite production build with five hosted guest flags on Node 22.23, counting BuddyApp and recursive static imports once each. Six JS chunks both times, 554236 to 551143 bytes, 158250 to 157943 with independent Node gzip. No timing claim. Conversation stream decoding remains eager. Separating it needs a decision about shared error handling and transport ownership.

### Historical publication client at 45ed4465fc1

Reviewed module ownership in apps/live-control-ui/src/api/liveApi.ts 140–151, 1981–2344 and 3307–3449 and statblocks/publication/ThreatPublicationPanel.tsx 10–28, 67, 110. Move validators and endpoints unchanged into api/threatPublicationApi.ts. The panel owns the four historical reads. Keep authenticated transport, epoch checks, JSON errors and typed response dispatch shared. Eight retired writes have test consumers including negative dispatch spies. Revisit deletion alongside those contracts. Source comparison confirmed identical moved ranges.

Reviewed test wiring in api/liveApi.test.ts 65–83, 508–518, statblocks/publication/ThreatPublicationPanel.test.tsx 19, 364–366, 390–394 and surface/modules/StatblockWorkbenchModule.test.tsx 11, 614, 5211–5214, 5270, 5287, 5308. All 341 focused tests and tsc -b passed. Same Vite measurement as #7254 (intervening #7253 unchanged UI). Six static BuddyApp chunks, 551143 to 542408 bytes and 157943 to 156329 gzip. Only StatblockWorkbenchModule contains the extracted module. No additional dynamic import or measured latency claim.

### Retired classic publication writes at 3188d302bcc

Reviewed apps/live-control-ui/src/api/threatPublicationApi.ts 1–14 and 330–end and types.ts 5507–5529, 5582–5586, 5618–5631, 5691–5698, 5783–5791. Eight POST wrappers and seven request types have no production consumer. Remove them. Retain all four historical GETs and their response contracts. Backend routes and transport credential policy are outside this client cleanup.

Reviewed liveApi.test.ts 64–85, 509–519, 780–796, 867–920, operation assertions through 1173 and 1247–1329, statblocks/publication/ThreatPublicationPanel.test.tsx 19 and 363–398, surface/modules/StatblockWorkbenchModule.test.tsx 120–124, 610–624 and 5211–5332. Exercise operation reads and candidate ownership directly. Keep the destination and credential tests on authenticated transport. Mocked readers now require zero network requests in the affected history tests. 341 focused cases and tsc -b passed. React act warning in double-click revise test remains. Five hosted guest flags, Vite production builds matched recursively across 210 files. Bundler already omitted retired writes. No shipped behavior or speed change.

### Read-only publication session at 0a0d5465f10

Reviewed apps/live-control-ui/src/statblocks/publication/threatPublicationSession.ts 1–189, threatPublicationSession.test.ts 1–214, ThreatPublicationPanel.tsx 62–149 and 167–200, ThreatPublicationPanel.test.tsx 19, 363–419, 484–503 and 547–559. Removed unused storage reader, writer, clear, match helper and warning state. A single parser now checks exact IDs, draft, integer version, stage and linked predecessors. Keep the original storage key, historical version, projection of known fields and byte checks after asynchronous reads. The panel distinguishes absent, inaccessible and corrupt storage. Direct storage spies retain write protection after removing helper spies.

216 focused parser, panel and mounted workbench cases passed, including delayed replies and changed pointers. tsc -b passed. Existing workbench React act warning remains. Same five-flag production build as #7258, deferred StatblockWorkbenchModule 98018 to 97350 bytes. No entry timing claim.

### Conversation delivery on entry at 05da9206057

Reviewed apps/live-control-ui/src/api/liveApi.ts 1–7, 25–27, 1890 signature, 2475–2572 and buildConstructionStream.ts 26–35, 101–137, 208–217. Move the five send and continuation entry points and shared turn implementation together to worldTurnApi.ts. Keep outcome lookup, credential handling and LiveApiError conversion shared. No import on send. Reviewed import and dispatch sites in agentInteraction/turnDelivery.ts 2,39, worldQuestionDelivery.ts 2–4,141–162 and planSurface/components/WorldPlanAgentConversation.tsx 86,4693,5354–5360. Spies in PlanSurfacePage and WorldPlanAgentConversation.worldHistory follow the send module (mechanical wiring only). Guest and destination tests import it after resetting modules.

Same five guest flags, Node 22 Vite build, recursive JS static imports counted once per entry and gzip per chunk. BuddyApp six chunks 542408 to 533088 bytes, gzip 156321 to 153584. WorldPlanAgentConversation 53 chunks 2135489 to 2135268, gzip 630311 to 630328. Both stream decoder and sender are in the existing conversation chunk. No latency claim.

tsc -b and 424 focused transport, stream, recovery, auth and guest tests passed, including terminal error identity and single dispatch. Separate mounted comparisons against archived base using the same dependencies: BuildCompose 2 failures vs 3 on base (uncertain earlier turn via click and Enter), PlanSurfacePage, WorldPlanAgentConversation.worldHistory and WorldAgentConversation.planPlay.integration together 86 failures vs 88 on base. Every candidate failure name also failed on base. No passing claim for mounted suites. Investigate pending-turn gating, history hydration and recovery fixtures separately.

### Empty conversation list refresh at 46cbdee826e

Reviewed apps/live-control-ui/src/agentInteraction/ConversationLibrary.tsx 25–116, 140–151, 163–228, 244–257 and 298–338. A successful empty replacement left the old transcript and actions mounted, and an older read could repopulate the reader. Use one reader reset for an empty replacement, World or filter change and removal of the selected row. Abort outstanding reads and invalidate their callbacks. Keep pagination, failures, batch receipts and retry state separate. No changes to the immediate chat deletion contract from #6357.

ConversationLibrary.test.tsx 8–52, 186–219 and added cases. Two regressions failed on base including the still-live request signal. 31 cases and tsc -b passed after the fix. Failed refresh and empty continuation preserve the reader. Empty retry needs no second transcript request.

### Build recovery test timing at 373fecb5d68

Reviewed apps/live-control-ui/src/buildSurface/BuildCompose.integration.test.tsx 1–15, 38–48, 54–65, 125–137, 175–206 and 209–235. Traced planSurface/components/WorldPlanAgentConversation.tsx 392–443, 479–499, 5188–5230 and 7263–7290, agentInteraction/pendingTurnSlot.ts 1–52 and 64–87, test/setup.ts 1–7 and combat/testLocks.ts in full. Both click and Enter tests previously sampled the busy state after automatic retention could finish. Queue behind the World lock, verify neither submission route dispatches, release and verify Send recovers with byte-identical retained and original records. Keep the storage and lock implementation unchanged. Wait for Save in the current review region because the region can mount first.

On base both pending cases failed. First revision passed both and exposed the separate missing Save timing issue. All 11 BuildCompose tests passed twice after adjusting that helper. tsc -b passed. No shipping change. Remaining history failures from #7261 require separate investigation.

### Rejected Build replies at 42ff8325d16

Reviewed agentInteraction/WorldAgentConversation.planPlay.integration.test.tsx 1897–1968 and 2030–2063 against planSurface/components/WorldPlanAgentConversation.tsx 5194–5220, 5355–5368, 5510–5575 and 8522–8559. Reproduced the chat mismatch alone. By assertion time the request was already in Kept for later. Build renders a generic confirmation failure while pending and clears it after retention. The previous tests expected internal diagnostic text.

Queue the retention lock inside the mocked dispatch, check the visible warning and original request, then release and verify exact bytes under the retained key, absence of the active key and one send. All 15 focused pending and fresh cases passed including nine rejected responses. No runtime change. Other history failures remain open.

### Closed history at a290b93d263

Reviewed agentInteraction/WorldAgentConversation.tsx 165–216, worldConversationActivation.ts in full, WorldAgentConversation.planPlay.integration.test.tsx 247–255, 266–290 and 2417–2475, and planSurface/components/WorldPlanAgentConversation.tsx 3907–3979, 3984–4033, 4050–4151 and 4241–4249. The original tests expected eager Build history despite #6467 and primed only a Plan marker before activation. Four of seven cases failed. Use the shared close button, measure active-message reads directly and simulate a same-surface pending marker after activation with a correlated terminal response. Assert the verified ID while closed. Separate loading tests cover cold recovery markers.

Mounted checks show zero history reads before demand, one on open, none on close, and a fresh read on reopening Prep or Run. Build reuses its page history. With identical client and saved turn IDs after close, Prep and Run read once and Build reads twice. A distinct saved ID with the same correlation key results in one Build read and the correct verified turn. Investigate the extra refresh on clearing the marker separately. This measures shared markers, not durable request cleanup or production latency. Eight cases passed twice, 28 activation and loading tests passed, and tsc -b passed.

### Build startup recovery at d787b69ffe5

Reviewed planSurface/components/WorldPlanAgentConversation.tsx 481–496, 2351–2376, 3824–3901, 3907–3971, 4089–4106 and 4241–4249, api/conversationLibraryApi.ts 196–208 and agentInteraction/WorldAgentConversation.planPlay.integration.test.tsx 1154–1179. The API sends an active-message GET per call. Starting that read before local request discovery caused an immediate replacement when recovery published. Wait for the existing Build recovery state or an already identified request, including while rejection cleanup awaits a lock. Storage errors also finish discovery. Ordinary Build waits for the local state update before reading once. No added timer or storage scan.

With different durable and client IDs, the saved Build request measured three active-message calls before and two after through composer readiness. Preserve the post-settlement refresh. Malformed bytes survive and history loads once. TypeScript and 25 focused checks passed including old World cleanup and durable binding. This measures calls, not elapsed speed or server completions. Comparison also exposed three existing preview failures at the immediate second text assertion before disconnect or switch and an intermittent World-only remount storage assertion on base. Track separately.

### Reopening Build on a draft at c95476c2160

Signed-in World library → Open in Build restored a page with a document ID and disabled Save. The toolbar indicated a device draft and Buddy had no saved source. This explains why the committed-source check in #7267 missed the loading state on reopen. Reviewed buildSurface/BuildSurfaceShell.tsx 53–55, 343–345, 361–379 and 689–691, agentInteraction/WorldAgentConversation.tsx 141–149 and 224–245, planSurface/components/WorldPlanAgentConversation.tsx 2870–2882, 2931–2964, 3910–3946, 4228–4252 and 5949–5999, and agentInteraction/WorldAgentConversation.planPlay.integration.test.tsx 124–157, 2466–2484 and 4742–4818.

Use the existing same-World message page to keep history active on close. No new cache. First use still waits for demand and an unfinished first read is canceled on close. As for committed Build pages, reopening alone no longer checks for unrelated changes from another tab. Manual refresh, recovery and explicit conversation changes remain available. World sends still carry the expected conversation and pointer revision.

Real Build page with mocked transport measured two active-message calls across open and reopen before, one after for a draft and one throughout for a committed page. The draft survives with Send immediately enabled. Failed refresh retries on reopen. 31 focused checks and tsc -b passed.

### Streamed Build preview retirement at bfce2720771

Reviewed planSurface/components/replyProsePaintBuffer.ts and its test in full, WorldPlanAgentConversation.tsx 3219–3236, 3250–3288, 5310–5328, 5349–5361, 5545–5567 and 7457–7462, agentInteraction/browserReplyTiming.ts 315–326 and WorldAgentConversation.planPlay.integration.test.tsx 157–168 and 2521–2560. Keep immediate first text and frame batching. Three tests previously failed on the second delta before exercising the interruption. Await its paint, queue more text before the interruption and drive a further frame with late input. Check that switching Worlds, switching conversations and returning, or losing transport leaves no preview.

A disconnect with a known conversation starts recovery. Assert no premature failure timing, then supply a correlated saved failure, verify its render mark, no saved success mark, cleared recovery status and one dispatch. 15 focused integration cases, three paint buffer cases and tsc -b passed. No runtime change.

### World question storage scans at 4a6de2c60f0

Reviewed agentInteraction/worldQuestionDelivery.ts 87–235 and 267–289, worldQuestionDelivery.test.ts 1–39 and 503–end, useConversationRecovery.ts 19–149 and 164–211 and planSurface/components/WorldPlanAgentConversation.tsx 3348–3365 and 8638–8651. In a partial history, checking each unlocked older question rebuilt the key list and revisited earlier entries. Enumerate names once during probing and read each candidate when reached. Retain the exact-byte comparison under each question lock and the independent fresh scan before recovery or under the World lock before sending. A newcomer or replacement may conservatively block this attempt.

The 16 older questions plus 48 unrelated keys fixture counted 1,152 Storage.key calls before and at most 128 after. This measures local enumeration, not end-to-end latency. The final scan rejects both insertion and replacement between probes. 33 delivery tests, seven mounted checks and tsc -b passed. The previously intermittent remount check passed alone and in this group. Its pending-copy timing remains open.

### Settling a saved World answer under contention at d5b2b488e26

Reviewed agentInteraction/useConversationRecovery.ts 19–149 and 171–211, worldQuestionDelivery.ts 126–138 and 277–293, conversationRequestStorage.ts in full, conversationAvailability.ts 34–53, turnDelivery.ts 8–24 and WorldAgentConversation.planPlay.integration.test.tsx 4524–4579. The earlier intermittent test sampled storage before asynchronous removal could finish. A controlled World lock exposed an additional real race. With a matching saved answer and a delayed running status, the checking effect queued a removal. Waiting started a second one. After release, the obsolete effect removed the copy and the current one found nothing, leaving the composer blocked until a later check.

Keep one settlement across those phases. Recheck the observed key and effect lifetime inside the lock before exact-byte removal. Preserve pending state for replaced or moved evidence. Unmounted observers cannot remove the copy. The deterministic test went from two queued removals to one. The mounted Prep remount now checks draft retention and Send before and after lock release with one original submission. 37 delivery cases and seven mounted cases passed, including a separate remount rerun. TypeScript build passed.

### Inventory and recovery timing at a64c576825f

Compared git ls-tree -rz paths and blob IDs with 767fe504f92. Of 9,987 paths, 9,070 match at the same path, 779 changed and 138 are new. 21 baseline paths disappeared. git cat-file --batch gives 116 binary candidates and 2,752,488 text lines by the rule above. git diff --no-renames reports the same 938 affected paths. Since 3c68f4c99f2, 86 blobs changed and nine arrived with no removals. Reconcile the 95 paths against subsequent range notes before carrying credit. The additions comprise seven Jev/Pi design, roadmap and report files including two CSVs, plus api/threatPublicationApi.ts and api/worldTurnApi.ts. Check the report sources and regeneration path separately from the runtime import boundaries.

Reviewed under apps/live-control-ui/src at this revision.

* agentInteraction/recoverySchedule.ts 1–59 and useConversationRecovery.ts 128–152. Retain the single outstanding read, hidden/offline pause, resume events and teardown. Start at 750 ms and cap at 15 s. Twelve attempts bound an uninterrupted period without revision progress. A newer revision renews the budget without resetting delay. Focus or reconnect restarts the budget. worldQuestionDelivery.test.ts 213–243 verifies one initial plus twelve reconnect reads, no repost, and history refresh only for distinct saved work.
* main.tsx 1–16, agentInteraction/recoveryStartupTiming.ts 1–30, auth/HostedAuthGate.tsx 59–90, agentInteraction/browserReplyTiming.ts 235–259 and planSurface/components/BrowserReplyDiagnostics.test.tsx 1–45. Keep four first-occurrence marks across render, session and controller startup. Recovery freezes its timeline at the first active-message request. The two pane states verify later load events stay excluded.
* ui/surfaceResourceTiming.ts 1–70. Keep resource enumeration behind the opt-in surfaceTiming=1 dynamic import and Alt+Shift+Y. The route and World establish the observation window. Only same-origin resources contribute and API labels omit object IDs and queries. This samples the browser buffer, which may omit older entries. No live timing claim.

48 focused delivery and browser diagnostics tests passed. No runtime edits.

### Fragmented conversation replies at 0f2ab1e9404

Reviewed apps/live-control-ui/src/api/worldTurnApi.ts in full, buildConstructionStream.ts 100–116 and 178–end, buildConstructionStream.test.ts 1–48 and 121–138, agentInteraction/turnDelivery.ts 1–78, apps/live_control_server/routes/agent.py 2590–2624 and 2657–2672 and services/build_construction_stream.py 340–368. Build, Adventure and World questions share the event decoder. Keep detached continuation and the fresh outcome read. Changing the no-op observers to JSON would change worker lifetime and stream negotiation. Leave publisher validation on its separate statblock path.

Previously each read normalized line endings and searched the unfinished frame from its beginning. Scan new text once for LF and strip a preceding CR only after assembling the line. Keep data lines until a blank separator, including across mixed endings. Preserve strict decoding, session checks, terminal identity and reader cleanup.

Local Node, esbuild bundle of the reader, synthetic single result with ASCII text over a pull-based Response, CRLF framing. Median of nine reads after four warmups in ms, including JSON parsing. 4 KiB text at 4 KiB chunks 0.046 to 0.022, 256 KiB at 16 KiB 0.664 to 0.257, 256 KiB at 512 bytes 9.965 to 0.687, 1 MiB at 4 KiB 19.089 to 1.026. Stress sizes do not establish typical hosted response sizes or time to answer. 242 stream, hosted auth and World conversation API cases and tsc -b passed.

### Bounded Library session reads at 230ee3d870d

Reviewed apps/live-control-ui/src/workspaceLifecycle/worldLibrary.ts 1–21 and 36–55, WorldLibrary.tsx 75–110, api/liveApi.ts 3574–3593, apps/live_control_server/routes/play_runs.py 194–219, services/hosted_native_graph_access.py 683–691 and 711–732, guest_build_access.py 312–323, play_run_registry.py 30–35, 321–331 and 838–882, src/application_state/play/service.py 193–238 and 472–511, repository.py 97–137. Previously the folder hydrated every active run before displaying any. Bound SQL results to 40 plus one lookahead before pin, manifest and progress verification. Scope every page to the admitted World and preserve the second owner check. The last displayed creation timestamp retains PostgreSQL precision. Ascending UUID breaks ties and the boundary row can disappear. Latest lookup and ordinary Adventure lists remain separate. This bounds hydration per click, not the database scan or total cost of opening every page.

Reviewed tests/test_world_play_runs_v2.py 1232–1280 and new paging case, test_hosted_native_graph_access.py 3628–3652, test_guest_build_access.py 1544–1562, WorldLibrary.test.tsx 124–131 and 174–181, liveApi.nativeGraphExplorerAuth.test.ts 1905–1922. 18 disposable PostgreSQL and hosted/guest cases, 219 frontend cases, tsc -b and Vite build passed. Existing Pydantic and chunk warnings remain. In 100 synthetic historical sessions with distinct runbooks, same registry and JSON envelope with page size 100 vs 40, seven timed calls after two warmups, median 8.96 vs 6.98 ms and 23528 vs 9427 ASCII bytes. Local service and serialization only.

Local Home → World library → Sessions with fixture auth and World listing, production frontend build, actual session handler and disposable PostgreSQL. Load more grew the list from 40 to 80 to 82 unique links and disappeared. Drawer retained its heading and readable light text on dark rows. Synthetic copies with identical titles created within a second share visible labels despite distinct links. Session naming remains separate.

### Guest Adventure example eligibility at 54c2e0e0b65

Reviewed apps/live-control-ui/src/playSurface/PlaySurfacePage.tsx 387–437, 461–510, 541–597 and 1321–1331, api/liveApi.ts 3604–3625, apps/live_control_server/routes/play_runs.py 195–228, services/play_run_registry.py 843–889, guest_build_access.py 312–325, hosted_native_graph_access.py 683–693 and src/application_state/play/service.py 472–514 and repository.py 97–144. An unlinked guest chooser used the full active session list solely to test emptiness. Use World-scoped SQL EXISTS with a positive active lifecycle check and exclude campaign rows. A presence flag suppresses the example and confers no permission to open a session. Keep full verification on open and separate requested Plan, recovery, Library and signed-in paths. Reject incomplete responses and preserve cancellation. The remaining example Plan lookup still scans the guest Plan inventory.

Checked PlaySurfacePage.test.tsx 438–472, App.guestPlay.test.tsx 15–109, App.guestBuild.test.tsx 125–151, added liveApi.nativeGraphExplorerAuth coverage, tests/test_world_play_runs_v2.py final paging case, test_guest_build_access.py 1544–1563 and test_hosted_native_graph_access.py 3629–3658. Fixed the initial test counter to exclude earlier page reads. No manifest reads for presence. 18 database and access cases, 285 frontend cases, tsc -b and production build passed. Local browser /play using fixture sign-in, guest bootstrap and empty active pointer with actual session handler and disposable PostgreSQL returned Open a Plan without offering the example. One presence GET and no full inventory.

Same 100 historical sessions with distinct sources, seven measured registry and serialization calls after two warmups per view. Full list 70178 ASCII bytes and median 9.79 ms. Presence 47 bytes and 4.00 ms. Excludes transport and browser time.

### Prep selector during edits at 04339536f07

Reviewed apps/live-control-ui/src/planSurface/components/PlanSurfaceContext.tsx and its test in full, PlanSurfacePage.tsx 660–694, 766–771, 2124–2140, 2280–2293 and 2904–2922, surfaceInteraction/contextHost/SurfaceContextPrimitives.tsx 75–84 and WorldPlanCardProjection.integration.test.tsx 435–452. The parent supplies fresh callbacks and toolbar content during editing. Reuse the controlled select separately. Read current selection guards from the committed render, retain the selected title during inventory loss and refresh on records, selection, loading or disabled changes. Remove the unused World name prop from this contribution. Keep World name at the conversation dock.

100 saved rows, last selected, toolbar and draft title changed together. The regression read 100 option titles on base and zero after. Test replacement handlers, missing record fallback and renamed inventory. Three context tests, four focused mounted cases including failed inventory retry and focus, and tsc -b passed. Measures option construction rather than keystroke latency. Full inventory acquisition stays open. Guest Run example lookup is distinct from Prep switching. The available title search is substring-based and paginated. One partial page cannot prove exact-title uniqueness.

### Guest example selection at 67599b6d2fe

Reviewed apps/live-control-ui/src/playSurface/PlaySurfacePage.tsx 401–439 and 461–510, api/liveApi.ts 2967–2995 and 3604–3614, apps/live_control_server/routes/play_runs.py 195–229, services/play_run_registry.py 330–343 and 850–877, guest_build_access.py 211–220 and 312–325, hosted_native_graph_access.py 683–693 and 1343–1354, workspace_document_registry.py 49–69 and 701–745. Compared src/application_state/content/repository.py 106–151 with play/repository.py 97–107, play/service.py 472–477 and index_graph/guest_documents.py 49–80. Substring title search cannot prove uniqueness on one page. Replace the internal presence view and full inventory read with one guest-bound lookup. Same SQL snapshot checks active sessions and at most two exact committed candidates using the seed title. Return only the unique ID and object revision, then check the independently loaded revision and divergent draft as before. This preserves title eligibility, not proof of seed provenance. A signed-in owner cannot call the guest view.

Reviewed changed guest fixtures, playSurface/PlaySurfacePage.test.tsx 438–485, api/liveApi.nativeGraphExplorerAuth.test.ts 1929–end, tests/test_guest_build_access.py 1515–1563 and new exact-match case, test_hosted_native_graph_access.py 3629–3644 and test_world_play_runs_v2.py 1285–end. 19 PostgreSQL and access cases, 286 frontend cases, tsc -b and Vite production build passed. Existing Pydantic and build chunk warnings. Local /play with fixture bootstrap and preview, disposable PostgreSQL, real guest selection and committed revision handlers showed the exact title beside a near match in storage and enabled Start session. After active-pointer lookup the eligible path went from three serial reads to two. No full Plan inventory GET, no session creation and no hosted latency claim.

### Prep saved Adventure options · base 2a931eb7555

Reviewed workspace_documents.py 231–294, workspace_document_registry.py 130–147, 188–194 and 701–744, liveApi.ts 2967–2976, types.ts 2761–2766, PlanSurfacePage.tsx 660–694 and the PlanSurfaceContext.tsx records prop and option rendering. The unpaged GET serves only Prep. Title and ID support switching, revision preserves edits racing the list, and World identity rejects stale responses. Keep full records for paginated Library search, lifecycle and snapshots. Recheck hosted ownership after projection as on the paged read.

500 synthetic records with seeded random UUIDs (Python Random(187), World first), Ferry crossing 0–499, fixed UTC timestamps, null paths and default revision. Pydantic compact JSON fell from 206030 to 48455 bytes, gzip level 6 from 14588 to 13398. No latency claim. SQL and full registry construction remain, and hosted ownership revalidation adds a read. 13 focused contract, hosted reopen, ownership transfer and guest isolation tests passed, plus four mounted editor checks and TypeScript build.

### Prep option query · base 3ea1518be2e

Reviewed content/repository.py 16–28 and 106–155, content/service.py 255–275, workspace_document_registry.py 701–744 and 840–897, routes/workspace_documents.py 231–266. Prep now selects just textual UUID, title and object revision, skipping timestamp formatting and two full record models per Adventure. Keep paged and lifecycle callers on full records. Reuse the managed World identity check across reads. The route retains the managed root availability check and both access checks.

Disposable PostgreSQL with 10 drafts then 490 more, random UUIDs and tied timestamps per batch. Alternate old registry plus projection and new registry, serialize to JSON, assert identical bytes on each run. Median of 15 after two warmups per path with explicit tuple rows was 7.80 to 7.61 ms at 10 and 11.01 to 8.18 ms at 500. Earlier default cursor trial was 7.31 to 6.96 and 10.66 to 7.98 ms. Small list differences are within noise. Excludes HTTP, hosted authorization and rendering. 15 focused checks passed including parity with full inventory, discarded and foreign exclusions, Runbook scope, tied draft ordering, guest isolation and ownership transfer.

### Application-state package entry points at d02509160b1

Recursive tree and blob refresh against 767fe504f92 gives 9,993 paths (9,062 identical, 787 changed, 144 added, 21 removed), 2,754,325 lines and 116 NUL-bearing blobs. Since a64c576825f, 55 paths changed and six were added. Treat these as open outside explicit subsequent reviews. Inventory is separate from line review.

Reviewed src/application_state child package __init__.py files in full at this base. Remove unused eager exports from content 1–61, play 1–35, ingest 1–25, source 1–13 and index_graph 1–5. Tracked imports use submodules directly, including Play's dynamic negative checks for retired importers. This drops internal package-level aliases. Retain package markers and domain descriptions for build_proposal, combat_encounters, mechanics_revisions, statement_proposals, world_catalog and world_mechanics (line 1 each). Agent conversation 1–5, native_graph_explorer 1–15, plan_action_dialogue 1–5 and play_scene_edit 1–6 have package-level callers. Individual exports there still warrant usage review.

Median of seven fresh interpreter imports in milliseconds, timing the import itself. Content types 169 to 89, Play types 171.5 to 43.2, Source types 153.7 to 43.4, Ingest repository 180.7 to 82.3. All four ceased importing Alembic. Index Graph sessions dropped only the store module, 127.8 to 124.9 is inconclusive. These timings do not establish HTTP or whole-server speedups.

Seven focused checks passed for cold dependencies, World revisions, Play manifest and legacy boundary, ingest lookup, immutable source and guest binding. Additional Plan create/commit/reload failed before document creation because the default client lacked local mode and loopback identity. A scratch copy with the standard local loopback fixture passed. Address fixture separately.

### Plan HTTP verification at 92c23e401c1

Reviewed tests/application_state/test_plan_work_object_postgres.py 65–126 and 555–585 against workspace_document_registry.py 404–455 and 534–597. Both users of this fixture now use an explicit local loopback client. The original 503 without auth mode could masquerade as a database failure. Prove a registered World Page is visible before disconnecting the disposable database. Verify mixed, Plan, Runbook, all Page and scoped Page requests fail closed without a leaked ID. Pages are PostgreSQL owned. The old file fallback expectation is obsolete. Both focused tests passed. The separate legacy latency comparator at 702–790 still refers to a file-backed Page and needs reconciliation.

### Durable document timing at 60d9f088119

Reviewed tests/application_state/test_plan_work_object_postgres.py 3 and 710–799, test_runbook_work_object_postgres.py 385–495, play_run_registry.py 958–978 and application_state/play/service.py 324–359. The old Plan comparator failed with a missing World owner and called a PostgreSQL Page a file baseline. Runbook created a new session while reporting replay. No tracked selectors depend on these test names. Consolidate the duplicate timing helpers and single-use Page fixtures. Retain Plan and Runbook campaign coverage, registered World Page, current and exact revision reads, and independently time first admission and replay. Check saved body, digest and run binding instead of tautological clock signs.

Three focused disposable PostgreSQL checks passed including both HTTP round trips. One diagnostic sample in ms for prepare/commit/snapshot was Page 7.6/15.0/3.7, Plan 11.4/12.4/3.7 and Runbook 11.1/11.6/3.6. Runbook current and exact reads took 6.7 each, creation 4.9, replay 3.5. Excludes request construction, HTTP and UI. No performance threshold or production latency conclusion. The matching fixture edit in wider CI draft #2288 is superseded only for the retired Plan comparator.

### Play storage dependency tests at 3a4cb23f154

Reviewed tests/application_state/test_play_runtime_demolition.py 444–561. The two definitions at 504 and 533 replaced identical tests at 444 and 473 during import. Keep one pair and the broader live_store substring guard. Commit 15610bea78b moved the shared file intact to src/live_store.py, packaged in pyproject.toml line 70 and still used by other services. Keep checking that shared file and registry_file_lock.py exist while Play excludes their file-backed operations. Before, one test failed on the old path. Both pass after. AST scan of tracked Python paths containing test found no remaining duplicate test_ function names within the same module or top-level class. This scan excludes dynamic registration. The older fixed schema expectation and predecessor exercise in this file remain separate review work.

### Forward Play recovery at 1d524a9bf54

Reviewed tests/application_state/test_play_runtime_demolition.py 1–443, completing the file with the preceding review of 444–561. Keep the hand-built contradictory legacy files for outage refusal, hostile sentinel, progress, rebase and active pointer checks. Local HTTP restart now uses two loopback clients. Check the installed single head and retain the historical 0006 milestone in its ancestry. Revision 0244 refuses downgrade to avoid resurrecting deleted documents.

The former test attempted a downgrade from current head to 0004, created a full Git worktree and expected 0006 after upgrading. Instead use the serial empty_app_state fixture, export only historical source, server and test dependencies from 993f837b, and let that predecessor create and import its own committed Runbook, manifest and active pointer. Assert 0004, remove the temporary archive, code and legacy Play data before migrating the same database forward. Verify exact document, revision, digest, progress, timestamp and manifest binding after upgrade, then replay. Requires that pinned Git object locally. All seven focused tests passed using disposable PostgreSQL. No production migration or importer changes.

### World session ownership migration at c4ea1810786

Reviewed tests/application_state/test_play_runtime_world_runs_migration.py 1–108 and src/application_state/migrations/versions/20260930_0009_world_play_run_v2.py 1–64. Keep the single-owner constraint, World listing index and downgrade guard. Replace setup from current head with an empty serial fixture upgraded to 0008. Only exercise rollback at 0009. Verify the exact constraint rejects missing, blank and mixed owners, refusal preserves the World row and revision, and removing the disposable World row permits historical reversal. Recreate both ownership forms with equal names and verify both IDs and distinct scopes after the production upgrade path reaches current head. One focused PostgreSQL test passed. No shipped code changes.

### Adventure response digest at ee188c5620f

Reviewed apps/live-control-ui/src/api/playRunContentApi.ts 1–35, playSurface/PlaySurfacePage.tsx 719–858 and 1197, playSurface/playRunEffectiveContent.ts 1–end and playRunContentTypes.ts 1–22. The API verifies exact UTF-8 Markdown before returning the response. Projection admission receives that same object and previously encoded and hashed it again. Keep validation of shape, World, Run, origin, edition and pinned text on their existing boundaries. Reuse only a verified text and digest pair keyed weakly by that response. New objects and changed pairs require another digest. Reject changes to either field during the asynchronous hash.

A Web Crypto spy measured two digests before and one after transport validation plus admission on a multilingual edition. Fresh copies hash independently. Changed World, origin, text, digest and in-flight edits are covered. 19 admission and journal tests and seven mounted Play cases passed, plus TypeScript. This removes one full encoding and digest per unchanged response. No HTTP requests removed or wall-clock claim.

### Saved session command digests at ab3bd0e29b8

Reviewed src/application_state/play/edition_service.py 1–219 and 243–end, edition_types.py 1–end and edition_repository.py 1–50. Retain serialized Run-first reads, every previous hash link, origin membership, exact request proof, receipt replay and the separate checks on new commands. The history loop rebuilt the invariant EditionOrigin per revision and encoded a full intermediate JSON string for each digest. Reuse the validated origin within the lock and serialize sorted v1 fields and the sole nested origin directly to compact UTF-8 bytes. New nested objects would need canonical sorting. The regression compares the old encoder with both optional run revision forms, controls, escapes and Unicode. A separate local comparison of JSON string encoding for all Unicode scalar values matched.

Median microseconds per request across seven batches of 100, old to new, 400 ASCII bytes 4.8 to 3.3, 65000 ASCII 88.1 to 39.7, 66000 multilingual 88.4 to 40.0. Disposable PostgreSQL warm read_content median of 15 after 20 edits ending at 66468 bytes fell from 9.37 to 8.90 ms, with overlapping ranges (8.73–10.38 and 8.38–9.46). No end-to-end latency claim. All 18 focused digest, replay, corruption, concurrency, snapshot and history tests passed. Full history still crosses the database boundary. The obsolete 0034 downgrade setup at test_play_run_editions_postgres.py 557–567 remains separate.

### Session edit recovery at ba812427e03

Reviewed tests/application_state/test_play_run_editions_postgres.py 51–103 and 557–567, plus migration 20261018_0035 in full. Keep deferred head and predecessor keys, per-run command uniqueness and locked refusal to drop history. Replace the impossible downgrade from current head with an empty disposable database upgraded to 0034. Project a real current test fixture onto historical columns, restore its cyclic revision pointer last, check that 0035 preserves existing records without eagerly copying a session, then restore an edit. Assert downgrade refusal at 0035 and compare document, Run, manifest, effective edition and exact replay receipt after upgrading forward. This exercises historical schemas with synthetic data, not an archived production database. Three focused PostgreSQL cases passed.

### Adventure session history memory (base d9af4dcba97)

Reviewed src/application_state/play/edition_repository.py 45–53, edition_service.py 99–376 and session_review.py 39–86 in the resulting tree. Stream ordered revisions under the run lock. Retain only the requested content and matching replay row. Every revision still contributes to integrity verification, so bytes transferred and hashing remain linear. Keep the session review caller unchanged.

Disposable PostgreSQL, 40 edits ending at 66,548 UTF-8 bytes. Median of 15 warm content reads 13.13 → 11.87 ms. One additional equal-result read peaked at 9,701,372 → 610,102 bytes in tracemalloc. This excludes native allocations and browser costs. The edition and session review modules passed 44 tests, including test_play_run_editions_postgres.py 339–359 and 530–554 for later corruption blocking pinned and historical reads, command lookup and replay.

### Adventure chooser review status at f246ef1f416

Reviewed apps/live-control-ui/src/playSurface/PlaySurfacePage.tsx 400–578, review/SessionReviewPanel.tsx 55–68, api/liveApi.ts 3619–3636 and api/types.ts 2997–3002. Only the recommended link used the extra review GET. Remove that effect and the unused secondary link branch. Keep full review loading when entering playback, including draft recovery and source checks.

Reviewed apps/live_control_server/routes/play_runs.py 196–232 and 692–711, services/play_run_registry.py 344–351 and 847–905, src/application_state/play/service.py 480–525, types.py 43–51, repository.py 117–166 and 188–214, session_review.py 31–46. Only explicit Plan-filtered chooser candidates get one batched latest-status query after World and source checks, with hosted access checked again before return. No reviews fetched for library or unfiltered lists. Status is a navigation hint only.

Disposable PostgreSQL median over 11 reads with 262,140 bytes of reflections. The removed ended-review GET would serialize 263,839 bytes (5.33 ms local read plus JSON). The single-ID status SQL alone took 0.14 ms. No end-to-end latency claim. The list adds one ID for the ended case. Verified ended and reopened, latest filtering, foreign World and revoked access in tests/test_world_play_runs_v2.py 827–837 and 1232–1308 and tests/test_hosted_native_graph_access.py 3650–3678. Four focused backend tests, one API test, TypeScript and 81 PlaySurfacePage cases passed including guided recovery and request elimination at 273–296 and 523–540.

Review follow-up at d73230693f2. Direct Play (PlanSurfacePage.tsx 2515) and session reuse (StartRunPanel.tsx 170) skip the query. The chooser opts in through liveApi.ts 3619–3638. Checked exact request keys in hosted_native_graph_access.py 683–693 and guest_build_access.py 315–329, tests/test_guest_build_access.py 1565–1573 and api/liveApi.test.ts 2786–2799.

### Direct Adventure resume at 2ac66e98c46

Reviewed apps/live-control-ui/src/planSurface/PlanSurfacePage.tsx 2508–2529 and 3074–3079, playSurface/StartRunPanel.tsx 163–181 and 450–459, playSurface/adventureRun.ts in full and api/liveApi.ts 3046–3079 and 3619–3646. The two direct callers needed only an ID. Retain the last lookup under the intent lock to catch a concurrently created session. Preserve selection guards. Keep full records for the chooser. Validate scope and distinguish explicit absence from malformed responses before creation.

Reviewed apps/live_control_server/routes/play_runs.py 196–235, services/play_run_registry.py 264–317, 332–350 and 854–915, hosted_native_graph_access.py 683–696, guest_build_access.py 315–332, src/application_state/play/repository.py 117–166 and service.py 85–95, 193–236 and 480–525. Reuse deterministic latest-only selection and full aggregate verification. Recheck hosted access after reading. No new database query. Return World, Plan and nullable session ID without reserializing progress.

Disposable PostgreSQL, alternating views on the same saved session with one warm-up each and 15 measured reads including JSON. Empty notes 792 → 143 bytes, 32 KiB note 33,575 → 143 bytes before compression. Median local times 4.33 → 4.26 and 4.38 → 4.39 ms. No meaningful server latency change. The gain is less data to transmit and parse.

Reviewed changed assertions in tests/test_world_play_runs_v2.py 1273–1320, test_hosted_native_graph_access.py 3654–3675, test_guest_build_access.py 1566–1578, liveApi.test.ts 2787–2802, PlanSurfacePage.test.tsx 987 and 5234–5250, StartRunPanel.test.tsx 626–669. Checked active ties, trash, damaged revisions and manifest, guest and owner access, revocation, malformed replies and reuse. Four backend and 44 focused frontend cases plus TypeScript passed.

### Hosted frontend file delivery at 69e2938cba61

Recounted the Git tree against #6563 (767fe504f92). 9,995 tracked paths, 2,756,073 text lines and 116 NUL-containing files. 9,051 unchanged blobs at the same path, 798 changed, 146 new and 21 removed paths. These counts confer no review credit.

Reviewed Dockerfile.production 66–102, deploy/production/compose.production.yaml 47–62, nginx-buddy.conf 1–end, scripts/probe_buddy_health.py and apps/live_control_server/hosted_worker.py in full, main.py 700–710 and 867–end, tests/test_hosted_auth.py 900–913 and 1243–1283. Keep distinct liveness and hosted readiness checks, startup collection and shutdown drain. Keep proxy compression on assets. Resolve the packaged distribution root once per app. Use regular file metadata for the current response only, including HTML fallback. FileResponse skips the worker stat and regular-file check when supplied metadata, so explicitly check the mode first. Require a regular index file, rejecting linked indexes even on fallback. Resolve requested asset paths before checking containment. Production packages the dist directory in the image.

In-process hosted ASGI transport, 120 sequential GETs per path, median microseconds before and after. Fingerprinted 32 KiB JavaScript 459 → 418, Adventure HTML 436 → 381, root HTML 433 → 355. Observed four AnyIO worker submissions per response drop to three (open, read, close). Excludes network, compression and rendering. Eight focused checks passed covering worker lifecycle, readiness and file delivery including fresh metadata, HEAD, range, missing build, cache and containment.

### Graph projection byte limit at 78ea686de980

Reconciled the three changed paths since 69e2938cba61 with #7310. Same 9,995 paths and 116 binary candidates, 2,756,115 text lines. Reviewed apps/live_control_server/routes/native_graph_explorer.py 78–172, services/native_graph_explorer.py 232–269, 313–544 and 600–635, src/application_state/native_graph_explorer/store.py 26–33 and apps/live-control-ui/src/nativeGraphDemo/managedNativeGraphApi.ts 58–62, 288–340, 397–427 and 540–551. Keep permission and binding checks, verified unchanged responses and full-graph accounting before compaction. The projection contains strings, booleans, integer counts and containers. Key order cannot change its encoded size. Use Pydantic Core UTF-8 bytes for this check only. Retain canonical ordering for stored receipts and keep the validator over the delivered representation.

Reviewed tests/test_native_graph_explorer.py 1152–1234 and 1334–1381. Fourteen focused cases passed including Unicode and control characters at the exact limit, one byte over, compact rejection, exact expansion, source withdrawal and proof reuse. Repeated the 3,006-object, 10,451-assertion fixture from the earlier projection audit. Compared the base function with this version in one process, 20 alternating samples each after collection. Equal graph, 11.61 → 9.78 ms median, one traced run each 6,476,298 → 5,189,005 bytes peak. Applies to full projections, excluding database, response delivery, browser work and unchanged proof hits.

### Graph Find rendering at 23988cfc130c

Inventory now 9,995 paths, 2,756,579 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/nativeGraphDemo/NativeGraphDemo.tsx 363–466, 493–501, 543–545, 626–639, 1483–1510 and 1624–1670 plus NativeGraphDemo.test.tsx 229–265 and 662–695. Keep the lazy name index, exact-first ranking, paging, managed mentions and camera selection. Move query and page into the existing context that survives popover dismissal. Reset by snapshot identity, including same-revision replacements.

Temporary canvas render counter and synchronous fireEvent timing on 11 successive prefixes of Object 1000 in the 1,404-object fixture, one run per version. Canvas renders 11 → 0, median event 1.88 → 1.38 ms. Excludes browser paint and network. TypeScript and 69 focused tests passed including reopening on page two. Reproduced stale partial-read expectation on unchanged base. Managed small graphs show disconnected objects and save directly. Exercise both modes and check separate preparation in playground.

### Graph focus index reuse at ea76ce86787b

9,995 paths, 2,756,701 text lines and 116 binary candidates after #7315 and #7314. Reviewed apps/live-control-ui/src/nativeGraphDemo/NativeGraphDemo.tsx 245–290, 706–739 and 1480–1518, localWorld/worldGraphCanvas/WorldGraphCanvas.tsx 469–518 and graphProjection.ts 94–125. Keep the selection history and camera request distinct from neighborhood depth. Preserve timeline filtering and event removal, which change membership. When overview removes no relationships, retain the snapshot so the canvas can reuse its object, adjacency, incident count and outgoing offset indexes. This does not skip projection or server detail reads.

NativeGraphDemo.test.tsx 229–272 and 971–997. The 1,404-object search, focus, expand, overview and refocus test counted four index builds before and one after. Verified a custom precedes link stays out of overview and returns on expansion. All 69 component cases and TypeScript passed. No wall-clock claim.

### Send diagnostics evidence at c2ce771b9485

Inventory 9,995 paths, 2,756,719 text lines, 116 binary candidates and 21 removed paths against 767fe504f92. The following seven JSON files under Docs/Reports/evidence total 46,886 lines and 1,360,497 bytes. Keep as historical evidence for [the Send report](REPORT-send-to-saved-reply-observability.md) lines 961–1104. They cover different polling schedules, builds and competition boundaries. The root .dockerignore line 25 excludes Docs from production builds.

| File | Range | Matched pairs / total | Evidence retained |
| --- | --- | --- | --- |
| ordinary-polling-trace-cost-a645275b78f.json | 1–8931 | 4/10 | Earlier natural request mix |
| one-history-poll-trace-cost-51751128dbe.json | 1–4056 | 3/5 | One eligible history tick plus component replay |
| ordinary-polling-trace-cost-580b0fd7573.json | 1–8204 | 1/10 | Later natural mix on the controlled run's image |
| controlled-polling-trace-cost-580b0fd7573.json | 1–3481 | 5/5 | Held activity timers on that image |
| matched-trace-cost-a3190e11b7d.json | 1–6443 | 12/12 | Matched writer admission release |
| contended-trace-cost-74592964f94.json | 1–7284 | 12/12 | Competing read |
| terminal-contended-trace-cost-74592964f94.json | 1–8487 | 12/12 | Competition at finalization |

Parsed each artifact, resolved the filename revision to its stored serving commit and checked report references, receipt hash format and distinct retained input hashes. Joined all 132 arms by case, pair and diagnostics flag. Every pair had equal product digests and both arms reopened. Recomputed all five Send deltas per pair within 0.001 ms of recorded values. Terminal finalization medians from arm durations were +8.437 ms anchored and +23.059 ms source. Match counts use recorded flags. Private inputs, host receipts and confidence intervals were not independently reconstructed. Five matched pairs out of twenty under ordinary polling cannot isolate current end-to-end latency.

Follow-up from apps/live-control-ui/src/planSurface/components/BuddyTurnInspection.tsx 1–98 and BuddyActivity.tsx 76. Keep demand, abort, read-wave, ownership and terminal checks. Measure the repeated JSON and UTF-8 work during active observation separately from closed snapshot retention.

### Activity trace retention at 4ff028b6ddd6

Inventory 9,995 paths, 2,756,737 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/planSurface/components/BuddyTurnInspection.tsx 1–144 and BuddyTurnInspection.test.tsx 1–36, 79–99 and 159–179. Share observation by turn, preserve prompt binding checks, refresh on lifecycle change and retire reads on owner change. The byte budget only decides closed retention. Defer encoding until the last consumer leaves a complete terminal observation and reuse that decision. If sizing fails, discard the cache entry.

The running-to-terminal test counted three serializations of the later attempt while visible before and zero after. Closing twice with a reopen sizes that response once. Verified UTF-8 eviction with 90,000 three-byte characters. All 19 inspection cases and TypeScript passed. Poll schedule and request volume are unchanged.

### Live activity labels at 2c1187d1198a

9,997 paths, 2,757,161 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/planSurface/components/BuddyActivity.tsx 1–114, BuddyActivity.test.tsx 1–94 and nativeRetrievalActivity.ts 1–32. Preserve first arrival per identified response and the distinction between late usage, new calls and later checkpoints. Current native source and Graph reads have priority. Terminal and failed labels need no observation pass. For the remaining running cases, reverse the private deduplicated array once instead of copying and reversing three times. Only look for a writer after a response receipt and for retrieval focus when it can change the result.

Two focused regressions measured filtering calls before and after. An unchanged trace across two renders went from two to one. A current Graph read went from one to zero. All 63 activity and inspection cases plus TypeScript passed. Freshly decoded poll responses still get evaluated. This changes neither provider latency nor polling intervals.

### Conversation history row labels at 2ad3da907406

10,044 paths, 2,761,724 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/agentInteraction/ConversationLibrary.tsx 1–42, 170–207, 211–232, 244–253, 288–326 and 334–370 plus ConversationLibrary.test.tsx 154–184 and 413–429. Keep checkbox state, visibility guards, busy state, pressed state and selection handlers in the owner. Reuse only the title, status, turn count and date while a mounted row has the same summary. Rename and refresh replace summaries. No persistent cache across Worlds.

Opening search and applying three successive filters in the two-row fixture repeated date formatting five times before and zero after. All 40 library and trace integration cases and TypeScript passed. Rechecked #6357 and #7279. Both permanent delete controls dispatch immediately. The result list displays titles, which cannot establish unique conversation IDs. Keep inventory by ID before any cleanup and stop before either button for browser action-time approval.

### Held PDF deletion integration at 78d3e75bacd2

10,044 paths, 2,761,781 text lines and 116 binary candidates. The [combined replay](https://github.com/Drakosfire/DungeonMindBuddy/pull/6868#issuecomment-7749854555) records exact candidate heads and merge order. No candidate is part of this baseline. Rechecked apps/live_control_server/services/pdf_purge_inventory.py 1–54 and src/application_state/pdf_statblock_review.py 70–106. All four readers share the same locked scope after integration. An exact revision remains mandatory because an absent revision can mean the entire World.

Reviewed combined apps/live_control_server/integrations/dungeonmind/pdf_purge_execution.py 1–82 and purge_recovery.py 1–66, 95–140 plus tests/application_state/test_pdf_purge_preview.py 1–94, 154–235 and test_purge_recovery.py 148–203. Keep the guard through native confirmation. Preserve independent receipt verification and local dependency checks before releasing the broader write restriction. A missing acknowledgement cannot establish that a native commit failed.

All six branches combined cleanly and the offline lock check passed. Sixteen focused PostgreSQL cases passed. Two extra cases joined real native dispatch to local cleanup under normal return and simulated interruption after commit before acknowledgement. Both confirmed once across repeated cleanup. An identical sibling remained available and writable. The deleted revision stayed protected. These fixtures supply zero external dependency counts. Production restore, runtime privileges, publication and storage checks, pre-commit cancellation proof and World deletion remain open under [the coordinated hold](https://github.com/Drakosfire/DungeonOverMind/issues/119).

### PDF mechanics inventory at e2717a4497e2

10,044 paths, 2,761,789 text lines and 116 binary candidates. Reviewed src/application_state/mechanics_revisions/service.py 1–27 and 67–105, pdf_statblock_review.py 1–144, combat_encounters/repository.py 83–118 and apps/live_control_server/services/statblock_acceptance_reconciliation.py 102–194 and 223–277. Keep full payload validation for prior and unresolved operations, per-draft file locking, historical template checks and the exact World binding. The operation scan needs only one forward pass. Stream the same ordered query and close on early validation failure, following the encounter reader.

On an empty World after lock acquisition in a fresh read-only connection, libpq trace counted four ReadyForQuery responses for declare, portal description, fetch and close before and one for the streamed query after. No elapsed-time claim. Three focused PostgreSQL cases passed including tests/application_state/test_mechanics_revisions_postgres.py 321–377 with rollback and same-connection retry added, and test_world_catalog_postgres.py 580–634. Replayed all 18 disposable cases from the preceding combined stack with this reader. No production route calls this inventory. Release hold unchanged.

### Campaign sheet loading at 6da9b37cf341

10,044 paths, 2,761,798 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/BuddyApp.tsx 1–75, home/SignedInHome.tsx 1–end, statblocks/render/StatblockRenderer.tsx 1–24 and 542–563 and the selector scope and asset references of statblockCampaignTheme.css 1–290. Only the renderer emits the campaign class. Keep the four font faces, paper and dossier overrides with it, ahead of StatblockRenderer.css. Keep the separate Home font notice. No new request on the renderer path.

Local Vite builds with hosted guest Graph, Build, Plan, Play and Media enabled. Nine static files reachable from index.html and BuddyApp including CSS. Total 605,382 → 597,630 bytes, summed independent gzip 168,835 → 167,156. BuddyApp CSS 13,983 → 6,231. The 7,752-byte prefix of the new renderer CSS matched the removed theme and its suffix matched the previous renderer CSS byte for byte. These are stylesheet bytes, not four avoided font downloads. TypeScript, 18 renderer and 91 entry and continuation cases passed.

### Graph clients on workspace entry at 3519c0fef5ad

10,046 paths, 2,762,172 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/appEntryShared.tsx 1–end, LocalWorkspace.tsx 1–end, BuddyApp.tsx 1–42, 83–108, 139–198 and 239–337. Only LocalWorkspace mounts the warm provider. Keep the shared context and entry URL timing policy in the shell. Move the provider unchanged into the workspace import graph. Only mount the playground transport and guest reset state for local playground or enabled signed-out Graph. Keep managed initialization separate. The playground directly imports its renderer to avoid serial component loading.

Vite static import and CSS unions with hosted guest Graph, Build, Plan, Play and Media enabled. The managed-only experiment added a Home request. Moving both clients kept Home at nine files, 597,630 → 573,171 bytes and 167,156 → 159,931 summed independent gzip bytes. Including LocalWorkspace, 19 → 21 files, 194,055 → 193,610 gzip bytes. Including BuildSurfacePage, 95 → 97 files and 605,038 → 604,707 gzip bytes. Managed Graph 40 → 42 files and 299,260 → 298,868 gzip bytes. Playground 32 → 35 files and 279,517 → 276,678 gzip bytes. Extra shared chunks may cost requests on direct entry. No elapsed-time claim. TypeScript and 130 focused entry, blank surface, warm read, initialization and transport cases passed.

### Isolated entry and conversation lifetime at 5d216e7ec108

10,048 paths, 2,762,198 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/appEntryShared.tsx and LocalWorkspace.tsx in full, BuddyApp.tsx 140–182 and 233–315, guestRelease/GuestProductGraph.tsx 1–34, chrome/AppChrome.tsx 1–115 and localWorld/localWorldSurface/LocalWorldSurface.tsx 184–210 and 350–371. Home, World selection and guest Graph need shell context and peek support. Leave conversation storage, publication and drafts with the workspace. Removing the provider alone broke three local Graph cases. The older browser World panel publishes context, so mount its own provider on expansion with the existing deferred module.

Hosted guest Graph, Build, Plan, Play and Media Vite static entry unions with CSS and summed independent gzip. Home nine files, 573,171 → 497,990 bytes, gzip 159,931 → 140,474. Playground 35 → 36 files and 276,678 → 257,667 gzip bytes. Build 97 → 99 files and 604,707 → 605,496 gzip bytes. Managed Graph 42 → 44 files and 298,868 → 299,596 gzip bytes. More shared requests on direct workspace entry. No measured latency claim.

App.test.tsx 352–364 and 507–643. Two failures reproduced on unchanged main. Wait for the inspector before checking the session request. Expect cancellable Plan reads and verify opening chat avoids an extra committed revision read, consistent with WorldPlanAgentConversation.worldHistory.test.tsx 2397–2409. TypeScript and 176 focused cases passed including browser Worlds, entry, inspector and workspace remount.

### Document conversation launcher at b49b56d8048e

10,061 paths, 2,762,999 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/agentInteraction/{AgentInteractionChrome.tsx,AskPluginSlot.tsx,surfaceContextDisplay.ts,usePublishAgentSurfaceContext.ts} in full, agentSurfaceContextRequest.ts 1–24, buildSurface/BuildSurfaceShell.tsx 445–555, planSurface/components/PlanConversationDockAdapter.tsx in full, WorldPlanAgentConversation.tsx 2937–2990 there and ui/ConversationDock.tsx 133–144 and 321–333.

Production c4f3858848c showed Build idle after entering an empty Adventure and after closing its chat. Build clears the accepted record on departure. Empty Adventure has no saved namespace to replace the display context. Request identity comes from a separate publication. Keep request and storage scope unchanged. Replace the two independently updated layout and host states with one registration tied to the mounted element and surface. The document launcher names Build or Adventure without inferred thread or readiness details. Only the matching registration can release the portal. Other chrome retains its existing title. TypeScript and 133 focused cases passed including late release with stale Build context, keyboard focus, draft retention and entry.

### Session expiry during World selection at c53fbd4a0e57

10,061 paths, 2,763,029 text lines and 116 binary candidates. Reviewed apps/live_control_server/services/hosted_auth.py 654–662 and apps/live-control-ui/src/api/liveApi.ts 1493–1528, 1685–1740 and 1883–1958, auth/HostedAuthGate.tsx 47–101 and selectedWorld/WorldSelector.tsx 1–149, 176–197 and 201–260. Production returned a code-only 401 during Load World. Retrying the list repeated the rejection until sign-in. Explain this exact rejection while retaining its status and code. Offer sign-in with the current return path inside the existing Home and World welcome error region. Avoid automatic navigation, session changes and request replay. Keep workspace retry controls in place around unsaved work.

TypeScript and 127 focused cases passed. Disposable production build with an accepted session followed by a rejected catalog read. Load World rendered a readable expiry message on a dark panel and an underlined sign-in link returning to Home. Tab reached the link with a visible outline. No real session invalidated.

### Retired Index composer at de2750bdbf33

10,061 paths, 2,763,369 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/agentInteraction/IndexAgentConversation.tsx 1–224, its CSS 1–70 and test 1–236. Commit ae8e8943fb2 removed the last application mount. Only the component harness instantiated it. Remove its eight cases, obsolete mock, test inventory entry and unused header selector. App.guestEntry.test.tsx 76–79, 254–271 and 686–703 now check real launcher absence on signed-in Home and the local playground before and after browser World expansion. Preserve historical handoffs.

Reviewed api/liveApi.ts 2465–2473, api/types.ts 687–725 and Index call sites in api/liveApi.test.ts 131–204, 455–539, 695 and 3145. The wrapper had no remaining application caller. Keep transport tests on apiFetch, including loopback restrictions, rejection, recovery and refusal to replay uncorrelated requests. Retain the server contract and the bounded summary for previously saved transcripts. No history migration or deletion.

149 focused cases passed, both TypeScript projects passed, inventory and frontend discovery matched 601 Vitest files and one visual file. Vite production assets with hosted guest Graph, Build, Plan, Play and Media, against the identical UI tree at 573520c97dc. 151 JS files fell from 4,919,812 to 4,919,697 bytes. 52 CSS files fell from 535,522 to 535,445 bytes. The composer was already unreachable. No latency claim. A local signed-out fixture returning 401 for all API reads rendered Home and Graph recovery without chat. Loaded playground and browser World expansion were exercised in component tests.

### Workspace endpoint loading at 2451a4fca866

10,058 paths, 2,762,807 text lines and 116 binary candidates. Inspected the module boundary across apps/live-control-ui/src/api/liveApi.ts 1–4049. This comparison covers movement and dependencies, not a line-by-line audit of every endpoint. Reviewed 139–174, 471–500, 1967–2012, 2217–2235, 2430–2474, 2904–2958, 2965–2990, 3004–3010, 3268–3275, 3289–3294, 3335–3351, 3387–3405, 3435–3441, 3523–3530, 3758–3762 and 3774–3776 for the split. Keep the projection revision listener at startup with the shared session and dispatch code. Entry reads include deep links, World selection, document references and graph browsing. Keep application imports on liveApi so test doubles and product consumers use one API.

TypeScript compiler comparison found 214 matching exports. Of 271 top-level statements excluding imports and re-exports, 269 matched by name and text after removing the export modifier. postWorldGraphSourceAnchorRead uses the existing loopback predicate. commitTiptapMarkdownWrite uses the existing generation accessor and drops an equality check on an immutable module constant. Both TypeScript projects and 420 focused cases passed, including account replacement, read reuse, Page recovery, hosted admission, World navigation, source anchors and API doubles.

Production Vite JS and CSS static import unions with guest Graph, Build, Plan, Play and Media enabled. Home 498,293 → 450,962 bytes, summed independent gzip 140,575 → 130,256 at nine files. Including Build 99 → 100 files and 605,596 → 606,786 gzip bytes. Managed Graph 44 → 45 and 299,677 → 300,625. Playground 36 → 37 and 257,777 → 258,699. Direct workspace entry trades one more shared file for less work before choosing a World. No browser latency measurement.

### Document reader retention at 49632704063

10,062 tracked paths, 2,763,293 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/documentReference/documentInspectionCache.ts 1–65, resolveDocumentReference.ts 1–end, DocumentReferenceProvider.tsx 21–95, 125–174, 206–232, 267–326 and documentReference.test.ts 80–122. Each settled reopen still requests authorized content and verifies the digest. Returning the old object after verification retained up to 1,000,000 Markdown characters in recent reads and a potentially larger inspection in passage telemetry. Both now retain zero body characters by construction. Keep up to 16 keyed timestamps, separate in-flight sharing and a numeric read identity for passage metrics. Reopen classification now includes large documents regardless of the former character budget. No claim about total heap, latency or request savings.

54 reference cases and both TypeScript projects passed. Verify repeated open and close against a disposable signed-in Page at release.

### Title search results at b554135500c9

10,065 tracked paths, 2,763,669 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/documentReference/DocumentTitleSearch.tsx 1–end, DocumentTitleSearch.test.tsx 1–end, DocumentReferenceProvider.tsx 315–345, resolveDocumentReference.ts 40–47 and api/entryApi.ts 25–44 and 75–95. Traced the two 24-result requests through apps/live_control_server/services/workspace_document_registry.py 404–453 and 735–757 to src/application_state/content/pages.py 578–597 and 620–661 and repository.py 137–172. Keep the server-side World, revision and cursor filters. The Page inventory joins metadata and writer profile. The cost of these fields for title search remains open.

For 48 distinct documents, duplicate detection previously visited 2,304 rows. Index the exact surface, title and update time once per row and look up each label once. Preserve the combined sort, highlight distinct IDs across pagination, and call the Plan surface Adventure in results and saved revision labels. Reuse unchanged result elements across timing and visibility updates. In the two-result hide and return test, date formatting calls fell from four to zero. 55 focused tests and both TypeScript projects passed. No change to the 150 ms debounce or network requests. No elapsed-time claim.

Review follow-up covered DocumentReferenceProvider.tsx 350–357, documentReference.test.ts 59–65 and worldContext/WorldContextPanel.test.tsx 211–243. Match the edit action to the Adventure label for current documents and retain the distinct pinned-version action. All 58 focused tests including the saved editor and both TypeScript projects passed.

### Page listings at efaf287330a6

10,065 paths, 2,763,721 text lines and 116 binary candidates. Reviewed src/application_state/content/pages.py 42–115, 226–242, 368–400, 578–660, 845–868, content/types.py 25–77 and content/repository.py 124–175. Followed reads through apps/live_control_server/routes/workspace_documents.py 141–184, services/hosted_native_graph_access.py 1346–1379, services/native_source_display.py 1–67 and services/workspace_document_registry.py 1369–1390. Tests in tests/application_state/test_authored_pages_postgres.py 347–383, 596–625, 997–1035, 1367–1405 and 1462–1482. The two production inventory consumers use page identity and metadata. Give them a typed summary without the layout writer profile. Preserve full state on exact dispatch, editor, commit and protected benchmark snapshots. Missing metadata still fails closed. Keep separate hosted access rechecks.

Disposable PostgreSQL with the two-Page regression recorded five content queries before and one after for list_pages, used by tests and benchmarks. Production page_inventory already used one query. Compared old and new SQL for 100 active results in a single synthetic 240-Page World, matching all returned fields except the omitted profile. EXPLAIN ANALYZE with BUFFERS and TIMING OFF, alternating old then new, one warmup pair and 20 measured pairs. With an empty profile table both medians were seven shared buffer hits and execution was 0.117 vs 0.106 ms. With synthetic profile rows on all 240 Pages, ten vs seven hits and 0.121 vs 0.0915 ms. These are local SQL timings only. 26 focused checks passed including layout protection, metadata integrity, lifecycle, source labels, title search, cursor ties and World isolation. No schema or HTTP changes.

### Document search entry at 8e0d11956a1f

10,065 tracked paths, 2,763,775 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/documentReference/DocumentReferenceProvider.tsx 28–32, 169–238 and 303–345, DocumentTitleSearch.tsx 55–end and DocumentTitleSearch.test.tsx 1–end. During hosted checks for #7347 in Build and #7343 in Graph, the selected World was ready but opening title search focused Close. The child tried to focus before showModal. Focus the title after opening or World selection, reserving Back for the exact result. This removes one Tab or click before typing. Scope input and results to a mounted search per World. This avoids sending keystrokes through the whole provider and retires the serialized result key. Clear matches when the trimmed query changes or retries, abort obsolete requests during layout cleanup, and preserve pagination while inspecting a result.

Two regressions failed before the change. Simulating native focus selected Close and clearing then retyping the same title immediately exposed a prior result before fresh reads. Both passed after, along with close and reopen, World selection, duplicate titles, focus restoration and editor checks. 59 focused cases and both TypeScript projects passed. No change to network cadence.

### Title dispatch at a71987969c64

10,067 tracked paths, 2,764,328 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/documentReference/DocumentTitleSearch.tsx 55–end, its test 1–end and DocumentReferenceProvider.tsx 195–218 and 344–351. The active search owns one timer and at most one live controller across both inventories and pagination. Start title searches immediately on Enter during the pending interval, paste, multi-character changes and Retry. Preserve the 150 ms wait for ordinary typing. Ignore composing Enter. Keep the same registered World and fresh hosted checks. No cross-query reuse.

Production 86b9f79548f signed-in Build, new tab, test World, same saved Page via six successive field replacements. Rendered data-document-search-ms first 1037.5, then 451.0, 426.7, 418.0, 452.0, 518.6 (median 451.0). Network and cache uncontrolled. Before, pressing Enter at 149 ms yielded zero requests. After, the same test started one pair immediately and repeated Enter did not duplicate it. A loopback Build browser fixture with synthetic inventories showed 154.2 ms for initial paste before the length fallback. Afterward four bulk edits took 7.9, 9.0, 11.6 and 12.5 ms, with one single-character edit at 153.3 ms. Untagged replacements changing length by at most one may still debounce. 60 focused tests and both TypeScript projects passed.

### Inventory search attribution at 0b6983d722b

10,067 paths, 2,764,395 text lines and 116 binary candidates. Reviewed apps/live_control_server/main.py 625–680, tests/test_hosted_auth.py 34–56, UI src/api/entryApi.ts 19–45 and 75–95, liveTransport.ts 1758–1771, liveApi.test.ts 3225–3257, documentReference/DocumentTitleSearch.tsx 17–32 and 88–135 and cancellation coverage in its test. Retain independent authorization and partial failure for both reads. Reuse existing clocks and response observation without extra requests.

Six production replacements after #7350 took 1195.5 ms first and 1649.2 ms median thereafter versus 1037.5 and 451.0 earlier. Conditions varied across deployments. Record numeric durations only to distinguish dispatch, hosted response start, each parallel read and the remaining wait. 207 UI/API and 16 hosted timing checks passed, plus both TypeScript projects.

### Document inventory ownership at 9340bef7c30a

10,067 paths, 2,764,540 text lines and 116 binary candidates. Reviewed apps/live_control_server/services/hosted_native_graph_access.py 179–195, 552–560, 1244–1257 and 1346–1379, hosted_auth.py 435–469 and 724–754, guest_build_access.py 333–349, routes/workspace_documents.py 142–183 and 260–292, src/application_state/world_catalog/service.py 122–154 and 247–261. Tests in test_hosted_native_graph_access.py 2364–2409, 6376–6409 and 8193–8232, test_guest_build_access.py 1681–1772 and test_world_catalog_postgres.py 95–115.

Signed-in [production samples](https://github.com/Drakosfire/DungeonMindBuddy/pull/7352) across two Worlds took 284–415 ms, including 233–362 ms through hosted response start on the critical read. Each pair previously authorized with six full World loads including grants and native bindings. Use six fresh single-statement owner and schema reads. Keep dynamic admission, selector rules, before and after checks, guest session checks and no-store. Neither inventory needs unrelated binding or grant metadata. No change to general Adventure context. A baseline test expected two calls after making three. Corrected it to include title search and verified transfer still denies release. 14 focused cases passed with disposable PostgreSQL and synthetic hosted catalog fixtures.

### Dynamic owner lookup at 110081004b6f

10,067 paths, 2,764,767 text lines and 116 binary candidates. Reviewed src/application_state/world_catalog/hosted_creation.py 1–60, service.py 247–260, apps/live_control_server/services/hosted_auth.py 435–469, hosted_native_graph_access.py 152–178, 531–583 and inventory callers, tests/application_state/test_hosted_world_creation_postgres.py 212–end, test_saved_turn_recovery.py 221–271. The dynamic grant query already joins the current owner and requires creator, policy and revocation checks. Include the schema stamp in that snapshot. Return only dynamically verified IDs from authorization. Static grants still require an owner read. Never carry a result across separate checks.

Disposable PostgreSQL observed two connections for one dynamic owner check before, one connection and one SELECT without explicit commit afterward. Six such checks per signed-in dynamic World title search avoid six connections. Additional middleware access checks and content reads remain. The Adventure registry also loads the full World via _managed_document_world for identity validation. Review that separately. 26 focused cases passed including mixed grants, schema mismatch, transfer, revocation, inventories, PDF and saved turn checks.

### Adventure inventory World identity at b7c42fafa885

10,070 paths, 2,765,123 text lines and 116 binary candidates. Reviewed apps/live_control_server/services/workspace_document_registry.py 712–760 and 855–914, workspace_lifecycle.py 64–87, src/application_state/content/service.py 255–279 and repository.py 107–173, tests/test_world_owned_plan_contract.py 109–165 and 312–end, tests/test_hosted_native_graph_access.py 3408–3429 and 3532–3556. Validate the exact managed World on the checked content connection for World Plan options and lists. Keep 422 for invalid IDs, 404 for absent Worlds and empty results for registered Worlds. The two hosted fixtures now persist the same World for the SQL check as for their mock authorization. Leave Runbook revision and snapshot reads separate.

Disposable PostgreSQL with five drafts, 11 repetitions after one warmup per view, asserting identical responses within each run. Registry list, picker and saved-title search each dropped from two connections, six SELECTs and two commits to one connection, three SELECTs and one commit. Median milliseconds 7.28 → 3.69, 7.08 → 3.67 and 7.28 → 3.73. Search intentionally omitted drafts. 22 focused checks passed including guest saved matches, ownership transfers, missing and empty Worlds, reopening and Trash.

### Early toolbar search at 242037271d3e

10,070 paths, 2,765,166 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/BuddyApp.tsx 208–310, LocalWorkspace.tsx 23–60, buildSurface/reference/buildBuildSurfaceInteractionPublication.ts 28–80, agentInteraction/usePublishSurfaceInteraction.ts 1–end, documentReference/DocumentReferenceSurfaceHost.tsx and its test 1–end, DocumentReferenceProvider.tsx 20–36, 126–195 and 309–353. Observed two lost Open document clicks during Build entry on live b7c42fafa88 and 242037271d3. The toolbar arrives before the editor publishes a source and again before it accepts the canvas.

Keep the World search open during publication changes within its original account, surface and World. Retire on pending admission or scope change. Document inspection, editing and cache identity remain source-bound. Four cases lost the search input on first publication before the fix. Afterward the original field, text and focus survive both stages, then clear at each boundary. 84 focused cases and both TypeScript projects passed.

### World Trash Page scope at b903a9c44a4f

10,070 tracked paths, 2,765,217 text lines and 116 binary candidates. Reviewed apps/live_control_server/services/workspace_lifecycle.py 26–116, workspace_document_registry.py 404–452, src/application_state/content/pages.py 631–678, play/lifecycle.py 42–68, UI workspaceLifecycle/WorkspaceTrashControl.tsx 38–76 and tests/test_workspace_lifecycle_api.py 1–141 and new scope regression. Adventure and session lists were scoped. The Page list previously materialized every discarded Page before filtering. Pass the verified World into the existing SQL filter and keep the result check.

Two disposable Worlds with one discarded Page each. Before, the correct single item reached the browser contract but both Pages were decoded. After, the registry receives only the selected Page in either direction. The existing restore test failed on a retired file path. Read back the actual saved revision with its original digest and check the separate media sentinel while trashed and restored. Ten focused checks passed. No production mutations required.

### Related Page inventory at 1bf3b5092876

10,070 paths, 2,765,370 text lines and 116 binary candidates. Reviewed apps/live_control_server/models/agent_turn.py 84–97, services/build_related_pages.py 1–82, build_jev_harness.py 148–154, native_retrieval_runtime.py 63–106, plan_source_turn.py 211–221, workspace_document_registry.py 404–452, src/application_state/content/pages.py 631–678 and tests/test_build_related_pages.py 499–607.

Build and Adventure can request the saved Page catalog immediately or after a source decision. Both use the same World owner. Restrict the SQL inventory before decoding and sorting, retaining the response guard, deterministic document order and exact revision checks. The inventory spy received no World before the change. Afterward all eight focused cases passed, including an intentionally mixed response and seven materialization refusals. No change to action selection, model inputs or retrieval policy.

### Connected Page lookup at 2b55c817214e

10,070 paths, 2,765,383 text lines and 116 binary candidates. Reviewed apps/live_control_server/services/connected_page_authoring.py 88–131 and 301–428, workspace_document_registry.py 920–934, routes/workspace_documents.py 913–950, src/application_state/content/connected_pages.py in full, pages.py 863–878, migrations/versions/20261031_0101_authored_pages.py 19–35, shared/ConnectedPageReviewControl.tsx 73–88 and tests/test_connected_page_authoring.py 100–132, 193–225 and 393–405.

Four catalog scans served two exact questions. Use the existing unique operation key on the locked journal connection for creation and missing journal checks, including discarded Pages. A collision anywhere blocks creation. Read and confirm reveal a retained Page only in its own World. Resolve a reservation by Page ID, allowing absence before creation. No migration.

Both retained Page cases failed before when inventory enumeration was prohibited. Both pass now with foreign 404, local 409 on read, confirm and retry, and no publication. Eleven further cases cover interruption before creation, response loss, discard, concurrency, changed intent and hosted ownership. Kept recovery faults on disposable PostgreSQL.

### Campaign document target ownership at 148e3a92c1b9

10,070 paths, 2,765,689 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/workspaceDocument/workspaceDocumentCreation.ts 81–118, apps/live_control_server/routes/workspace_documents.py 187–224, services/workspace_document_registry.py 523–700, src/application_state/content/service.py 76–152 and 255–294, content/repository.py 132–181, unit_of_work.py 25–29, tests/test_workspace_document_registry.py 581–645 and the added regression.

Campaign creation previously read all Plans and all Runbooks in two checked transactions. One query now returns at most one owner ID, retaining Plan precedence and descending recency and ID within kind. Discarded records count across campaigns. World documents stay separate. No index or uniqueness change, and concurrent creation still uses a separate insert transaction. World Adventure creation bypasses this path.

The cross-kind case failed on the first inventory call before. Five disposable PostgreSQL cases passed afterward, including a World Plan sharing a path with a campaign Runbook and a different campaign's Plan correctly conflicting with that Runbook.

### Pinned session evidence at 6fc68e17fb61

10,070 paths, 2,765,727 text lines and 116 binary candidates. Reviewed apps/live_control_server/services/session_evidence.py 1–103, models/session_evidence.py 1–end, src/application_state/play/session_evidence.py 1–end, migration 0039 lines 10–15 and tests/application_state/test_session_evidence_consumers.py 19–69 and new batch regression, tests/test_recap_session_supplement_database.py 24–32 and 164–186.

Adventure recovery and recap reuse need the exact selected review revisions, including subsequently trashed sessions. The three-session fixture counted three checked transactions before and one after. Pair each ID with its requested revision in SQL and reconstruct packets in requested order before validating hashes. Empty selections still skip storage. Retain the current active-only recent list separately. Sixteen focused cases passed including World isolation, request order, missing or invalid revisions, changed digest, duplicate selection, retry after Trash, API scope and unavailable storage. No inference or prompt policy change.

### Optional session list at f043b6fb5d9b

10,070 paths, 2,765,820 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/playSurface/review/SessionEvidencePicker.tsx and sessionEvidenceApi.ts in full, SessionEvidencePicker.test.tsx 1–84 and new scope case, buildSurface/BuildRecapConfiguration.tsx and test in full, BuildIngestToolbar.tsx 30–34 and 126–139, modules/IngestionModule.tsx 303–304, 568 and 1583, ui/deferredComponent.tsx 29–end.

Restore the exact saved selections immediately so closed sections still contribute their references. Load the ended-session index on first expansion for this World and recap target. Keep the result on reopen. The caller already remounts for each Ingest campaign/session change. A keyed picker also isolates Build target changes. Stale loads cannot reattach cleared selections. Two cases observed one closed-section index call before and zero after, then one on expansion. Reset the module cache for the failed lazy-load retry test, previously masked by another test loading the module first. Twelve focused cases and both TypeScript projects passed.

### Recent session selection at ba2cfea61303

10,070 paths, 2,766,010 text lines and 116 binary candidates. Reviewed src/application_state/play/session_evidence.py 74–end, session_review.py 33–103, migration 0039 in full, tests/application_state/test_session_evidence_consumers.py 1–27, 70–130, 239–274 and the new recent-selection case.

Keep one selection rule for Adventure context and the Build recap list. Select the latest revision before excluding reopened sessions, then limit by checkpoint time with a stable run ID tie-breaker. Retain separate projections so the picker receives no note bodies. Release the checked transaction before constructing and hashing packets.

Disposable PostgreSQL EXPLAIN ANALYZE with buffers, limit 3, 15 unreviewed runs plus 1 or 16 reviewed runs. A lateral lookup per active run cut shared hits from 162 to 68 at 40 revisions each but raised them from 2 to 17 with one review and 6 to 126 with 16 single revisions. Grouping keys then joining payloads cost 229 hits at 40 revisions each. Retain DISTINCT ON. Both readers matched the original results across 1, 16, 640 and 3,840 total revisions. No latency claim.

Nine focused consumer cases passed. The separate completion persistence cases 1 and 3 failed identically with original and changed storage and tests. Follow up on the obsolete downgrade expectation now blocked by the Graph opening guard and the missing producing input for version 3 session citations. Preserve both guards.

### Session citation persistence at eb6b6c11c974

10,070 paths, 2,766,043 text lines and 116 binary candidates. Reviewed tests/application_state/test_session_evidence_consumers.py 239–276 and updated case, test_agent_conversation_postgres.py 1049–1064, migration 0040 downgrade, src/application_state/agent_conversation/native_answer_output.py 120–153 and 180–214, apps/live_control_server/services/agent_turn_service.py 781–795, 3188–3206 and 5421–5444, tests/test_native_answer_output.py 141–160.

Resolved both baseline failures from the recent selection audit. The shared rollback-only helper isolates migration 0040's refusal to lose session evidence without walking back unrelated newer migrations. Supply the version 3 fixture with the producing attempt, envelope, context receipt, Graph revision and frozen title. A fresh service must recover the source title and exact run/revision URL. All 12 consumer tests passed on disposable PostgreSQL. No runtime or migration changes.

### World catalog snapshot at 66bf7f5d0c82

10,070 paths, 2,766,061 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/chrome/CompactAppNavigation.tsx 15–38 and 175, workspaceLifecycle/WorldLibrary.tsx 136–189 and 269–end, api/entryApi.ts 71–73, liveTransport.ts 1552–1617 and 1703–1755, inFlightReads.ts 1–90. The drawer already offers Retry for a failed list and does not retain failed reads. The cause of the transient production error remains unconfirmed.

Reviewed apps/live_control_server/routes/world_containers.py 28–44, services/hosted_native_graph_access.py 157–176 and 1453–1495, src/application_state/world_catalog/hosted_creation.py 31–59, service.py 111–237, 278–310 and 372–407, types.py 117–165, tests/application_state/test_world_catalog_postgres.py 27–94, 231–237 and new scope test, test_hosted_world_creation_http.py 108–end, tests/test_hosted_native_graph_access.py 1551–1577. Keep separate admission, fallback, schema, owner and public projection checks. Join the World, optional binding and ordered grants in one metadata statement. One binding per World and the grant ordinal constraint keep grouping deterministic.

The catalog regression counted four SELECTs before and two after including schema. Disposable PostgreSQL, 200 synthetic provisioning Worlds, 21 alternating timed reads per variant after two warmups, same connection, including row decoding and validation. Median milliseconds before → after for 1 exact, 25 owned and 200 owned reads were 0.097 → 0.060, 0.352 → 0.240 and 1.820 → 1.442 without grants. With two grants each, 0.085 → 0.047, 0.465 → 0.354 and 3.145 → 2.587. Records and revisions matched. Rejected a slower JSON subquery. The join repeats metadata per grant so heavily shared Worlds may cost more. No browser latency claim. 24 focused checks passed including ownership transfer, corrupt metadata, policy fallback, adoption, serialized updates and pending purge fences.

### Build destination discovery at 17c234f2c159

10,070 paths, 2,766,091 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/BuddyApp.tsx 190–206 and 285–309, buildSurface/BuildSurfacePage.tsx 25–104, BuildSurfaceContext.tsx 39–92, 175–209 and 292–339, useBuildWorkspaceDocumentController.ts 124–170, 245–370, 510–549, 721–805, 885–895 and 1108–1177, BuildDocumentCreateControl.tsx 49–99, 105–246, 294–365 and 543–end, controller tests 94–149, 234–275, 1900–1939 and both new cases, control tests 1–50 and new opening case. The popover mounts children only when open (surfaceInteraction/contextHost/SurfaceContextPrimitives.tsx 192–218).

Revise the mount-time decision at 86896c53825. A verified managed World already supplies the current destination. Load other Worlds when opening Import or choosing where to save a draft. Keep unassigned discovery, guest isolation, refresh after World creation and server-side checks. Abort superseded requests and retry an initial failure on reopen. The controller's managed Page entry went from one list call to zero. A separate router lookup still admits the World. 81 focused cases and both TypeScript projects passed.

Disposable browser with a four-second catalog delay showed the selected World immediately. Another World appeared without changing the selection. Picking it, closing and reopening retained the choice and returned focus to Import, with one catalog request after the Page opened. No write. Follow up on identical campaign and World labels, preserving genuinely distinct destination mappings.

### Selected World import destination at eae770c9df57

10,070 paths, 2,766,188 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/worldGraph/worldGraphSurfaceContext.ts 1–46, buildSurface/buildBareEntryCampaign.ts 1–99, useBuildWorkspaceDocumentController.ts 87–93, 145–170 and 740–783, BuildDocumentCreateControl.tsx 19–39, 94–103 and 294–307, controller tests 467–487 and 1944–1989 plus new cases.

A World-level Page can repeat its World ID as its campaign tag. Remove the campaign choice only when both IDs resolve to the selected World. Retain campaigns that map to a different World even when the campaign ID matches the selected World ID. Campaign choices are already unique upstream. Before, two identical labels led to the same write target but only the World choice enabled PDF import. The regression returned four destinations instead of three. After, 93 focused tests and TypeScript passed. In the disposable browser the dark dialog showed one readable selected World with the correct World value, both distinct campaign options, a second World and New world. Closing returned focus to Import.

### Graph query ownership at 3683f34985be

10,086 paths, 2,771,839 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/api/liveTransport.ts 235–254, 1195–1299 and 1639–1755, api/inFlightReads.ts, api/liveApi.ts 1841–1890, graphLens/NativeGraphInspection.tsx 16–103, nativeGraphDemo/managedNativeGraphApi.ts 267–432 and 521–631, and apps/live_control_server/routes/native_graph_inspection.py 34–126.

Move pending object reads from a World-only picker map to the existing access-scoped transport. Classify inspection and mention queries as passive even when they cannot share. Keep the visualizer topology, searchable catalog, pinned details and optional media separate. The visualizer checks topology membership and the inspector checks the published pin. No settled data is retained. Before, four detail requests dispatched four times. Now two identical requests plus a different revision and a richer selection dispatch three times. Matching searches share one request and leave unrelated reads intact. Covered cancellation, writes, account changes, scope and view separation in 336 focused tests. TypeScript passed.

### Graph object search at b51ab289381a

10,086 paths, 2,771,888 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/nativeGraphDemo/NativeGraphDemo.tsx 400–451, graphLens/NativeGraphInspection.tsx 48–105, worldGraph/graphObjectSearch.ts and its tests. Search one immutable snapshot at a time. The shared matcher normalizes names only on first use, retains that work through clearing and reopening, and groups matches in display order. Sort picker labels once per catalog. Keep visualizer type and ID matching, picker ID selection and inspector alias priority. Each query still scans the loaded index for substrings. No cross-revision result reuse.

102 focused tests and TypeScript passed, including search and focus across 1,404 objects, exact aliases beyond the visible limit and revision changes. The index test projects five objects five times total across typing, clearing and retyping. No wall-clock speedup inferred.

### Shared Graph overview at ff50738c52ca

10,088 paths, 2,771,829 text lines and 116 binary candidates. Reviewed apps/live_control_server/services/native_graph_inspection.py 41–178 and 636–657, native_graph_explorer.py 495–519 and 626, integrations/dungeonmind/native_registry_source.py 255–306 and tests/test_native_graph_explorer.py 1491–1585. Object and named-class lists need the same admitted facts as the visualizer. Use Core's verified overview for all three. Preserve the full lookup indexes for selected details and the full catalog. Do not share admission decisions or source visibility.

The new regression caught a separate head fetch before the change. All three queries now use one parsed overview with three fresh combined reads when supported. 11 focused tests passed including World and campaign comparisons against the full catalog, unavailable revisions and source withdrawal at an unchanged revision.

Independent review caught a changed missing-head error. On failure alone, distinguish an absent head from an unreadable revision. Both inspection and explorer files passed (187 tests) after building the local Pi worker required by the existing simulated conversation-write recovery test.

### Selected Graph detail work at 66502c7256a4

10,088 paths, 2,771,904 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/graphLens/nativeObjectEvidence.ts 1–35, nativeObjectProjection.ts 1–18, NativeGraphObjectDetails.tsx 1–38, NodeDossier.tsx 1–125, NativeGraphObjectPreview.tsx 22–72, nodeExplorerModel.ts 77–124, nativeGraphDemo/GraphNodeExplorer.tsx 14–82, managedNativeGraphApi.ts 590–625 and apps/live_control_server/services/native_graph_inspection.py 329–372.

Build the supporting ID set once per loaded detail and access mode. Keep per-statement deduplication, exact source loaders and revision checks. For 12 assertions, the same evidence row was visited 12 times by the inspector and 15 by the dossier. Both now visit it once, and restricted views skip it. Keep the inspector stable during list filtering and only build grouped relationships when requested by the visualizer. Independent review caught that an open or pending overview excerpt survived the switch to a restricted view. Include excerpt availability in citation identity. Both transition tests failed before and pass after. 129 focused tests and TypeScript passed. Group accumulation in nodeExplorerModel still copies growing arrays and warrants a separate pass.

### Graph relationship grouping at bc4d37b3ba69

10,088 paths, 2,771,998 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/graphLens/nodeExplorerModel.ts 1–124 and nativeGraphDemo/graphNodeExplorerModel.test.ts 1–112. Append rows directly and keep the first unmatched inverse for each neighbor, normalized family relation and metadata key. Preserve nonempty evidence, direction, sort order and distinct neighbor counts. In a 1,000-row group the old spreads copied 499,500 earlier entries. Direct appends eliminate those explicit copies. Sorting remains. Unknown predicates that coincide with inherited JavaScript properties now keep their recorded label instead of displaying undefined. Checked repeated inverse pairs, direction reversal and the 1,000-row case. 131 focused tests and TypeScript passed.

### Graph citation disclosure at f27d85cdd0dd

10,088 paths, 2,772,046 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/planSurface/components/SourceCitation.tsx 1–47, SourceCitation.css 1–24, SourceCitationEvidence.tsx 14–148, WorldPlanAgentAnswer.tsx 1–24, graphLens/NativeGraphInspection.css 80–116 and LoadedWorldGraphExplorer.css 1–27. The shared citation had one hidden portal per marker, including collapsed connections, and its tooltip overlapped an open passage. Render only an active tooltip, inside the nearest open dialog when applicable, and retire it on activation. Use darker numbers on the fixed light Graph card.

The 24-marker case now has zero idle tooltip elements and one while focused. Three regression cases failed before. 122 focused Graph and answer tests and TypeScript passed, including disclosure, positioning, keyboard dismissal and cancellation of delayed intent. Passage authorization and retention are unchanged.

### Single-object Build page lookup at 47b7284bb947

10,088 paths, 2,772,100 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/graphLens/MatchingBuildPageLink.tsx and matchingBuildPages.ts, NativeGraphObjectPreview.tsx 54–69, worldContext/WorldContextPanel.tsx 29–48, api/entryApi.ts 37–58, apps/live_control_server/routes/workspace_documents.py 141–188, services/workspace_document_registry.py 409–460 and 1358–1376, src/application_state/content/pages.py 631–678.

Filter the active World inventory on the server for a single selected Graph label. Use a case-stable fragment because browser and database case conversions can disagree. Fall back to all pages if none is available. Still require one committed exact title across all candidate pages. Keep one complete inventory for multiple scene references. A duplicate on page two previously triggered a third request. Now it terminates on page two. Clear previous results so revisiting a failed lookup cannot revive a stale link. 49 focused UI tests, TypeScript, the PostgreSQL title-filter test and two hosted owner checks passed. The substring filter reduces returned rows and skips campaign tag enumeration. It does not eliminate the database scan.

### Graph atlas return to Build at c0572486a7c8

10,088 paths, 2,772,183 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/graphLens/LoadedWorldGraphExplorer.tsx 22–75, NativeGraphInspection.tsx 19 and 106–116, NativeGraphObjectDetails.tsx 10–24, NativeGraphInspection.css 80–112, MatchingBuildPageLink.tsx 21–31 and the new NativeGraphInspection.test.tsx regression.

Following a matching page already open behind the atlas left the modal expanded in production and in the regression test. Pass the atlas close handler through the shared object view to the existing primary-click handler. Preserve the same document and campaign URL. Use the existing dark citation ink for the link on parchment and add an underline and keyboard outline. 62 focused tests and TypeScript passed.

### Shared Graph detail verification at be5296ca4855

10,088 paths, 2,772,221 text lines and 116 binary candidates. Reviewed apps/live_control_server/services/native_graph_inspection.py 42–96, 279–292, 583–607 and 698–705, routes/native_graph_inspection.py 69–82, models/native_graph_inspection.py 67–86 and integrations/dungeonmind/native_registry_source.py 31–67, 255–291. Checked tests/test_native_graph_inspection.py 1946–1973 and 2117–2236 and tests/test_hosted_native_graph_access.py 1970–1994, 2076–2101 and 2228–2256.

The visualizer and explorer share entity inspection. Route entity and chronology reads through the same bounded exact revision verification and parsing used by neighborhood reads. Check the binding before selecting a slot. Resolve unpinned document links against the current head. Standalone source reads remain separate. Each read still checks current revision bytes, visibility and admission.

Disposable PostgreSQL HTTP fixture with one pinned campaign revision, entity → chronology → same entity. Counted Core revision reconstructions fell from three to one. The repeated entity response matched and withdrawing the source returned 409. The regression counts four fresh revision and source reads across that sequence including withdrawal. 161 focused checks passed including mid-read owner and binding changes. No claim about production latency or reuse after eviction.

### Linked statblocks at 8f3242538835

10,088 paths, 2,772,397 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/graphLens/NativeObjectStatblock.tsx 1–39, api/entryApi.ts 165–173, apps/live_control_server/routes/world_mechanics_associations.py 20–69, services/hosted_native_graph_access.py 815–833 and src/application_state/world_mechanics/service.py 51–63.

Graph details previously loaded one current association per linked node in the World. Pass the selected ID into the existing SQL filter before decoding, so at most one record returns. Keep the binding and campaign checks in the component. Inventory and picker calls still need multiple nodes. Verify ownership again after reading. 33 UI tests, TypeScript and four focused backend checks passed including exact saved revision, missing node, ambiguous selectors and ownership transfer. Agent publication at routes/agent.py 3413–3417 also filters a full inventory and needs separate write-path verification.

At 7f9128b1c026, live inspection exposed a missing hosted client permission. Reviewed apps/live-control-ui/src/api/liveTransport.ts 1097–1103 and liveApi.nativeGraphExplorerAuth.test.ts 497–521. The new regression reproduced the denial before allowing the exact bodyless node GET. Twelve focused transport tests and TypeScript passed.

### Graph statblock request lifetime at 15b7df592f42

10,088 paths, 2,772,742 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/graphLens/NodeDossier.tsx 11–15 and 103, NativeGraphObjectPreview.tsx 24–66, NativeObjectStatblock.tsx 10–29, NativeGraphInspection.tsx 23–48 and 99–110, api/entryApi.ts 171–175 and liveTransport.ts 1721–1762.

Remove compact previews’ eager exception. A closed disclosure now costs zero statblock reads instead of one, opening costs one. Keep the visible atlas result immediate. Release the reader on unmount, binding change or collapse. Hosted transport tests confirm the final subscriber cancels the fetch. A server query already running can still complete. 65 focused checks and TypeScript passed.

### Full Graph canvas geometry at a14278dca7ac

10,088 paths, 2,772,772 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/localWorld/worldGraphCanvas/WorldGraphCanvas.tsx 472–528, graphProjection.ts 68–313, WorldGraphCanvas.test.tsx 1557–1587, nativeGraphDemo/NativeGraphDemo.tsx 246–287 and 1465–1515.

Skip the layout signature on initial full view and compare existing geometry inputs on refresh. Only compare sorted neighbor lists where order differs. Preserve World identity, edge multiplicity, distinct incident counts and pins. Rewiring with identical degrees invalidates positions. Names, ordering and edge direction do not control packing.

Synthetic Node comparison of two equivalent indexes with 3,024 objects and 5,446 edges, no pins, four warmups then 31 samples. Old signature 655,988 characters and median 2.48 ms versus 0.44 ms for direct equality. Excludes layout solve, rendering and network. Compact overview already bypasses this check. Sixteen focused tests and TypeScript passed.

### Sparse Graph fit at 6aa155af45ab

10,088 paths, 2,772,818 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/localWorld/worldGraphCanvas/graphProjection.ts 204–267 and 311–359, WorldGraphCanvas.tsx 705–745 and graphProjection.test.ts 529–562.

Automatic placement started the connected graph at x=640 and unconnected rows at x=40. Center the row grid beneath connected bubble bounds, clamp to existing margins and retain explicit pins. Skip this scan if there are no unconnected objects. No change to all-isolated placement, connected packing or saved layouts. The two-pair regression previously missed the connected midpoint by 597.42 units. Twenty-seven focused tests and TypeScript passed. Baseline signed-in Fit graph showed 49 nodes at median 32.24 CSS pixels diameter in an 824.61 CSS pixel wide SVG.

### Small Graph label placement at 5b633ff7cd7a

10,090 paths, 2,773,098 text lines and 116 binary candidates. Reviewed apps/live-control-ui/src/localWorld/worldGraphCanvas/GraphCircleGlyph.tsx 1–23, WorldGraphCanvas.tsx 66–116 and 1351–1361 and worldGraphCanvas.css 141–171.

The full graph used a 17-unit name baseline below center even on 18-unit circles. Move labels toward the center and bound long labels on small circles with SVG textLength. Preserve existing character limits, full accessible names and native titles. A disposable 825px canvas with 49 objects and seven relationships showed the two lines separated at 65% fit and 100% zoom. Text remains small at fit zoom. Twenty-five focused checks and TypeScript passed including a wide five-letter name.

### Sparse Graph fit at fc819b0a281f

10,091 paths, 2,773,136 text lines and 116 binary candidates. Reviewed worldGraphCanvas/graphProjection.ts 349–375 and graphProjection.test.ts 549–565. Use wider rows below connected components while preserving isolated-only layout and saved positions. With 36 isolated objects below a connected pair, the last row moved from 310 to 182 units below the pair without changing the pair or sacrificing minimum separation. 29 focused checks and TypeScript passed.

### Graph fit threshold at dd5458cc9537

Reviewed worldGraphCanvas/WorldGraphCanvas.tsx 736–751 and 1625 and WorldGraphCanvas.test.tsx 1683–1698. Live #7440 widened the band but reduced median diameter from 32.24 to 29.70 CSS px. When only the geometry fits above the relationship threshold, keep names just below that threshold. Focused layouts render relationships at every zoom and need detail bounds. Regression initially fit at 85.25% and now approaches 90% with manual zoom revealing relationships. 18 focused checks and TypeScript passed. Excluded the unrelated palette test after jsdom rejected the existing dialog:modal selector at line 941.

### Graph keyboard target at e6df631570d1

10,092 paths, 2,773,264 text lines, 116 binary candidates. Reviewed AppChromeWorldGraphStatus.tsx 20–30 and its tests 61–90, NativeGraphDemo.tsx 735–748, 1723 and 2146 and its test 475–515, WorldGraphCanvas.tsx 1533–1623. Header focus landed on the section, bypassing SVG keyboard handling. Move the existing ID to the interactive SVG, retaining node lookup and selection return. Two focused checks and TypeScript passed.

### Relationship captions at 3fe22b03e7b3

10,092 paths, 2,773,388 text lines and 116 binary candidates. Reviewed worldGraphCanvas/edgeCaption.ts 1–65, edgeCaption.test.ts 1–34 and WorldGraphCanvas.tsx 1363–1404 plus WorldGraphCanvas.test.tsx 846–895. A fully blocked arrow previously needed five path parses and 160 length samples. Measure once (32 samples), retain original placements in order and try the opposite midpoint before suppressing the label. Retain collision checks and accessible records. 18 focused tests and TypeScript passed.

### Shared Graph entity inspection at 4da1265612a7

10,092 paths, 2,773,406 text lines and 116 binary candidates. Traced NativeGraphInspection.tsx 29–49, NativeGraphObjectPreview.tsx 21–28, managedNativeGraphApi.ts 590–625 and readCurrentNativeObjectReference.ts 1–24 through routes/native_graph_inspection.py 69–82 to services/native_graph_inspection.py 284–375. Validate the returned World, revision, requested entity and actual record before fetching associated content. Keep distinct optional visualizer context and exact revision checks. Reviewed test_native_graph_inspection.py 217–305 and test_hosted_native_graph_access.py 1945–1990, 2076–2104 and 3174–3230. Four simulated mismatches previously reached document lookup. All now return 409 before that work. Nine focused checks passed including incoming-only, historical, current-link, PDF and depiction cases.

### Space for connected Graph labels at dc7b0350055c

10,092 paths, 2,773,790 text lines and 116 binary candidates. Reviewed worldGraphCanvas/graphProjection.ts 165–377, graphProjection.test.ts 294–310 and 428–454, WorldGraphCanvas.tsx 332–370 and 645–710 and WorldGraphCanvas.test.tsx 1521–1599. Reserve extra space between adjacent unpinned bubbles, tapering to the prior four-unit gap at 32 connected objects. Preserve pins and ignore isolates in that count. Replace a maximum coordinate check relative to the arbitrary origin with occupied bounds and measured fit. On identical four-node and eight-node fixtures with All relationships, visible captions went from 0 to 3 at full fit and 2 to 20 after one zoom step respectively. Dense fixture fit changed from 90% to 89.4%. 37 focused checks including a pinned neighbor of the root and TypeScript passed.

### Incremental Graph object search at 7227ea1f93bf

10,092 paths, 2,773,848 text lines and 116 binary candidates. Reviewed worldGraph/graphObjectSearch.ts 1–49 and graphObjectSearch.test.ts 1–44 with NativeGraphDemo.tsx 405–430 and NativeGraphInspection.tsx 49–108. Retain one set of matching index entries in catalog order within each immutable snapshot. Only narrow when the new normalized query contains the previous term. Re-rank aliases on every change. A counter on text.includes for Object 0 through Object 1403 and queries 1, 14, 140, 1403 measured 1,404 checks per query before and 1,404 / 675 / 38 / 6 after, with identical counts of 675 / 38 / 6 / 1 results. This trades one array of matching references for fewer comparisons. 15 focused checks and TypeScript passed.

### Explorer source search at 2b6ec7f29a1d

10,092 paths, 2,773,988 text lines and 116 binary candidates. Reviewed graphLens/NativeSourceInspection.tsx 1–75 and NativeSourceInspection.test.tsx 1–57. Share the incremental matcher without object ranking. Keep campaign and session choices independent of query text. Filtering previously rebuilt normalized source text for every eligible row on each render. The regression verifies zero hidden-label reads across campaign changes, one catalog request and zero body requests. 20 focused checks and TypeScript passed.

### Source browser labels at 805403794c56

10,092 paths, 2,774,024 text lines and 116 binary candidates. Traced services/native_source_display.py 5–70, native_source_inspection.py 58–70 and native_graph_explorer.py 793–807 and 1517–1528 through graphLens/NativeSourceInspection.tsx 9–99 and its tests 35–66. Registered Page and recap titles are optional. Display a catalog number and origin type for untitled rows and preserve search for unnamed sources. Never infer a title from body text or carry a temporary number into an authored reference. Twelve focused checks and TypeScript passed including exact selection after filtering.

### Graph source passage display · 1889d383e720
Inventory 10,092 paths, 2,774,218 text lines, 116 binary candidates. Reviewed live-control-ui/src/api/nativeSourceInspection.ts:18–37 (native line and code-point validation), graphLens/NativeSourceInspection.tsx:5,30–70,101–111 (selection and rendering), graphLens/NativeSourceInspection.test.tsx:118–205 (boundary cases). Stream lines and retain only validated section string boundaries. Memoize selected text. Preserve separate UTF-8 recap offsets and fresh access checks. Bundled validators on 10,000 repetitions of an emoji line with CRLF accepted 80,000 code points, 90,000 UTF-16 units. Instrumented string Array.from calls fell from 10,001 to zero, plus one full-body conversion removed from the component. 27 focused tests including truncated coverage rejection and UI typecheck passed. No latency claim.

### Graph Find mention requests · 46637c8abfac
10,092 paths, 2,774,232 text lines, 116 binary candidates. Traced nativeGraphDemo/NativeGraphDemo.tsx:406–445 and GraphUnresolvedMentions.tsx:1–45 via managedNativeGraphApi.ts:523–539 to live_control_server/models/native_graph_explorer.py:33–35, routes/native_graph_explorer.py:35–48 and src/application_state/ingest/document_publication.py:63–86. Retain separate owner-only current document lookup because graph objects cannot supply deferred mentions. Count the first 120 code points, avoiding one rejected request per settled single astral character and preserving a final surrogate pair. Clear stale links between terms. NativeGraphDemo.test.tsx:62–105 covers link targets, cancellation, retyping and Unicode. Two focused tests and typecheck passed.

### Shared Graph admission listing · 4686f3d8c1f6
10,094 paths, 2,774,435 text lines and 116 binary candidates. Traced LocalWorkspace.tsx 24–45 and managedNativeGraphApi.ts 396–430 through routes/native_graph_explorer.py 78–170, services/native_graph_explorer.py 315–438 and 491–537, services/native_graph_inspection.py 41–194 and integrations/dungeonmind/native_registry_source.py 192–241 and 257–304. A canvas with omitted facts cannot stand in for a catalogue. Share one worker-local Core listing and assertions for non-guest overview reads after principal, exact request, binding, revision, content, descriptor and fresh provenance checks. Never cache the reader. Preserve final binding checks, guest isolation and full-detail paths. A different worker or intervening user can cause a miss.
Reviewed tests/test_native_graph_explorer.py 199–205, 1295–1337, 1383–1581 and tests/test_native_graph_inspection.py object index, named class and withdrawal cases. Regression measured canvas → objects → named classes at three listings before, one after, three fresh head reads both ways. Reset synthetic fixture slots between runs for cold checks. 17 focused checks passed, including changed principal, campaign, withdrawn sources, unavailable revision, conditional return and byte-identical warm graph. No production latency claim.

### Shared entity encoding · 366afae442aa
10,095 paths, 2,774,812 text lines, 116 binary candidates. Reviewed services/native_graph_inspection.py 310–404, integrations/dungeonmind/native_registry_source.py 340–365 and tests/test_native_graph_inspection.py 187–211, 265–376. Keep exact entity reads and current-head checks for optional context. Use the native record encoder already used by assertion projection, retaining evidence-group removal and nested mappings. 11 focused cases passed. Compared JSONResponse bytes from old and new conversions on incoming-only, two-claim and nested three-claim synthetic entities. Identical bytes. Best of three sets of 100 local conversions in microseconds per object fell from 54.5 to 9.1, 74.5 to 12.2 and 116.0 to 36.9 respectively. This excludes storage and network.

### Graph selection context · 978d9159979c
10,095 paths, 2,774,825 text lines and 116 binary candidates. Reviewed managedNativeGraphApi.ts 590–625, services/native_graph_inspection.py 360–404, services/tagged_document_context.py 1–90, application_state/graph_depictions.py 17–85, map_publication.py 143–158 and unit_of_work.py 1–27. Visualizer asks for both tagged Pages and depictions. Pass one App transaction through these optional reads after admission and current-head verification. Combined connection count falls from two or three to one. Skip the third query without visible regions, retaining the empty map. Validate Markdown after releasing the connection. No new query for plain, historical or guest reads.
Reviewed test_native_graph_inspection.py 221–287 and test_hosted_native_graph_access.py 3185–3236. 20 focused tests passed with synthetic storage, including one transaction for combined reads, code-span exclusion, visible region filtering, owner guards and no optional reads for a historical pin. No SQL predicates changed.

### Shared pending Graph source requests · caf3e622738a
10,095 paths, 2,775,280 text lines and 116 binary candidates. Reviewed api/liveTransport.ts 1199–1234 and 1644–1772, api/inFlightReads.ts 1–53, liveApi.ts 1901–1906 and 1929–1963, buildSurface/buildNativeDocuments.ts 1–41, routes/native_source_inspection.py 1–70 and liveApi.nativeGraphExplorerAuth.test.ts 2007–2057 plus new source cases. Treat four read-only source routes as passive. Share only identical pending requests within existing access, header and mutation boundaries. Keep no-store and independent refreshes. Mixed synthetic Graph and Build requests fell from eight dispatches to five. Each published recap pair fell from two to one. 22 targeted checks and typecheck passed.
CI follow-up at 19dcb370e484 reviewed rules-only-runtime.yml 36–68. Replace external service pull with a runner-local PostgreSQL 16 cluster. Job 49897261262 passed 66 checks and lint and stopped the cluster. Revalidated #7460 after CI change and after authoring merge, same patch ID and 20 focused cases passing.

### Graph chronology · 7a643807739f
10,095 paths, 2,775,328 text lines, 116 binary candidates. Reviewed NativeGraphDemo.tsx 1670–1708, managedNativeGraphApi.ts 570–589, native_graph_inspection.py 167–219 and 338–390, test_native_graph_inspection.py 2010–2035 and 2226–2295, test_hosted_native_graph_access.py 2121–2167. Use the verified overview for chronology. Core supplies validated assertion records there without entity-detail indexes. Keep detail parsing separate, so a cold chronology after detail alone can require an overview parse. The canvas already primes it. The object index followed by pinned chronology required two entity listings before and one after. Source withdrawal at the same revision forces a fresh listing and removes the events. Ten focused checks passed, including World and campaign scopes and hosted access.
