# Surface overhaul

Archived 2026-12-14. This record preserves the completed delivery and its evidence. See the [roadmap index](../README.md) for current work.

**Status: Roadmap delivered.** Build resume, shared
loading, Run admission, Graph startup and narrow navigation shipped. The
targeted Prep, Combat, Home, Ingest, Statblock and Live Control changes
also shipped. Saved and unsaved Prep browser history were verified after
their fixes. Treat cold Graph latency and warming trade-offs, physical
touch coverage and remaining standalone request attribution as follow-ups
to select on their own evidence. [Production evidence](#production-startup-evidence) · [Prep history](#production-unsaved-prep-browser-history) · [Latest warming decision](#production-prep-to-graph-warming)

Keep one lightweight navigation shell and load each surface with the verified data it needs for its first useful action. Preserve ordinary history, World isolation, draft recovery, Run’s reading layout, Build’s desktop reader, and Combat’s populated phone cards.

## Delivery order

1. **Build resume.** Eliminate the second admission and editor mount when opening the remembered page. Keep the reader frame visible and reserve starter content for a new page. Baseline for Home → Build is 2.89–3.03 s. Check exact links, Back, World switches and draft recovery.
2. **Shared loading.** Start route code alongside workspace code and retain loaded component types across visits. Keep heavy tools route-specific. Verify warm entry, retry, and initial Home JavaScript.
3. **Run admission.** Trace each read through validation and first card paint. Overlap independent manifest and revision reads after verifying the run. Direct entry took 3.96–5.19 s, with 2.49–3.31 s in admission. Preserve revision integrity and Prep-to-Run continuity.
4. **Graph cold entry.** Measure projection delivery separately from first draw and measure the cost of warming Graph from another surface. The direct overview took 3.14 s and the warm path 0.73–0.86 s. Use the result to choose between projection, scheduling and renderer changes.
5. **Narrow layouts.** Agree on shared navigation placement and defaults, then streamline Build and Prep toolbars and prioritize Graph’s canvas. Verify keyboard order and primary actions at actual wrap points.
6. **Targeted changes.** Let Prep inventory load independently of a known card. Measure Combat chooser growth before minimizing its payload. Move Ingest’s recap and Home’s Continue action higher on phones. Give Statblock and Live Control useful hosted recovery states.

The Build change and roadmap are independently reviewable. Run and Graph investigation can proceed independently of shared loading. Land shared navigation before surface-specific responsive follow-ups.

## Goal acceptance audit

The shipped workflows were exercised through normal signed-in production navigation. Controlled tests add coverage for failures and account boundaries that ordinary production navigation cannot reliably reproduce. Timings use the first observed readable or usable state. Request traces separate work known to block that state from background transfers where attribution is available. Snapshot sampling can miss short transitions.

| Goal requirement | Evidence on main | Disposition |
| --- | --- | --- |
| Build resume and shared startup | [Build entry and history](#current-build-entry-and-history-verification) records exact and same-World opens at both widths, one page transfer, draft recovery, and World switch/Back. [Startup evidence](#production-startup-evidence) records removal of both module-loading messages. [Build and Prep conversation](#production-closed-build-and-prep-conversation-startup) records demand loading. | [Build transition sampling](#production-visible-build-transitions) shows one loading message at a stable position on the verified desktop and phone paths. Accept the one-read saved-page path and stable sampled status. The closed-dock proposal path has focused fixture coverage and a shipped page-scoped read. Reopen on evidence of a repeated saved-page read, a visible repeat, or excess proposal transfer. |
| Run admission and Prep continuity | [Run request counts](#current-run-resume-request-counts) records direct and pointer entry, parallel reads and World switch/Back. [Active-pointer Resume](#production-active-pointer-resume) records Prep-to-Run continuity. [Prep history](#production-unsaved-prep-browser-history) covers saved and local-draft navigation. | Accept the shipped admission and retry. Normal signed-in entry passed at both widths. The controlled browser check interrupted the read and verified keyboard recovery at both widths with zero Run writes. A live missing-link check showed a readable alert and Back restored Prep. Another induced failure in production is optional. |
| Graph delivery and warming | [Graph startup](#production-graph-startup-evidence) splits transfer, validation and draw. [Prep warming](#production-prep-to-graph-warming) records the navigation benefit and idle cost. Combat and Statblock defer their projection. [Connection reuse](#production-graph-head-and-revision-connection-reuse) records why the verified revision read remains intact. | [Matched Home → Graph returns](#current-graph-and-statblock-returns) identify a new projection read on both widths. [Conditional reuse on production returns](#production-conditional-graph-return) saves the projection body while retaining fresh admission. [Graph transition sampling](#production-visible-graph-transitions) confirms the ready Graph stayed visible on observed returns. Keep the measured warming policy and conditional return. Revisit cold latency and warming if usage or new traces change the trade-off. |
| Narrow task layouts | [Phone navigation](#production-phone-navigation-default), [Build toolbar](#production-build-toolbar-density), [Prep toolbar](#production-prep-toolbar-density), [Graph canvas](#production-phone-graph-and-saved-statblock-evidence), and [Home and Ingest](#production-prep-home-and-ingest-evidence) document the changes and their actual controls. [Combat](#production-combat-picker) verifies the populated phone card. | Accept the rendered layout and keyboard checks at both widths. Physical touch is an optional device check. |
| Surface-specific readiness | [Prep snapshot](#production-exact-prep-snapshot-reuse) verifies one saved snapshot and [Prep navigation](#current-prep-return-and-world-switch) covers its warm costs. [Combat](#production-combat-picker) measures picker scaling through 100 populated encounters. [Statblock](#production-saved-statblock-request-attribution) traces the exact read and explains retaining the renderer. [Live Control](#current-home-ingest-and-live-control-returns) verifies recovery and World navigation. | [Exact Ingest review](#production-exact-ingest-review) and [World-scoped Home continuation](#production-home-continuation-follows-the-selected-world) verify the changed paths at both widths. Retain the Statblock renderer on the measured saved-path evidence. |
| Cross-cutting isolation and visual transitions | [Build draft and account evidence](#current-build-entry-and-history-verification) verifies live draft recovery and local account boundaries. Surface sections record World and Back checks and the initial Build transition evidence. | Accept the live World and history checks with focused account-scoped recovery coverage. A second signed-in production account and frame-by-frame traces are optional follow-ups. Reopen if a report shows stale cross-account data or a repeated visible replacement. |

## Evidence

For Graph startup, open the initial Buddy URL with `graphTiming=warm` or
`graphTiming=deferred` and keep the tab visible while timing. The deferred
comparison postpones the background projection until the Graph surface
requests it. Both modes log relative milliseconds for authenticated request start,
response headers, body decoding, snapshot validation and the first overview
frame opportunity. Compare signed-in Build and Run readiness under both
modes, then enter Graph in the same World. Use a fresh document for each
variant. Ordinary navigation now starts the projection when Graph opens. The explicit warm mode retains the earlier startup policy for comparison.

Record click to readable content, click to first usable action, blocking request count and bytes, and visible content replacements. Compare fresh entry, warm same-World navigation, and a World switch. Standalone request timings include browser navigation overhead. Use paired request and render traces to attribute remaining time.

### Production startup evidence

- [Build resume fix](https://github.com/Drakosfire/DungeonMindBuddy/pull/6372). Five signed-in returns to Tower Salvage Exchange showed one saved editor appearance, no starter editor, and no repeated verification. Time to readable content was 1.32–1.87 s with a 1.78 s median. The original two runs took 2.89–3.03 s.
- [Shared startup](https://github.com/Drakosfire/DungeonMindBuddy/pull/6383) and [production deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48677667182). Three measured warm Build returns before deployment took 1.30–2.28 s and showed both module-loading messages. Five after deployment took 1.61–2.27 s with a 2.07 s median. None showed either module-loading message. The sample establishes fewer visible transitions. Elapsed times overlapped.
- Fresh signed-in Home showed the Buddy app script in the browser asset inventory. Workspace and Build scripts appeared after opening Build. A warm 390 px return showed one editor for the saved page. Asset inventory establishes presence, while import overlap, request bytes, and first usable action timings still need a paired trace. Prep and Run retain their own mode-specific import boundaries.

### Current Build entry and history verification

A signed-in check on the [Statblock deferral release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48819058275) used Tower Salvage Exchange. Readiness required the saved heading and the keyboard-accessible document selector. Each cell is one cached observation. Resource bytes exclude the HTML document.

| Entry | Desktop ms / entries / bytes | 390 px ms / entries / bytes |
| --- | ---: | ---: |
| Exact saved URL | 852 / 97 / 25,367 | 1,835 / 97 / 25,367 |
| Home → Build in the same World | 325 / 2 / 23,576 | 430 / 3 / 23,576 |
| Back after switching Worlds | 1,044 / 6 / 39,885 | 840 / 6 / 39,885 |

Every recorded entry in the table transferred the 23,576 B saved-page payload once. The same-World return transferred no module bytes. On the first in-app transition, the workspace and Build script starts were 2 ms apart and Build transferred 79,111 B of JavaScript. That first transition was inspected after settling and has no comparable readiness timestamp. The earlier 2.89–3.03 s baseline and 1.78 s median remain the paired evidence for the original resume fix. These current observations use different cache and timing conditions and do not count editor mounts.

At both widths, keyboard selection of Buddy Cloud Pilot displayed its own page without Tower Salvage Exchange. Browser Back restored the exact Elderwyld page. The 390 px view showed no horizontal overflow. Four focused editor, autosave and recovery checks passed, including stable live editing and undo, suppression of autosave for protected recovery, and cancellation without overwriting either version. Production saved pages were opened read-only for this check.

A separate signed-in Build recovery check used a new unsaved page in Buddy Cloud Pilot. Its test title and body returned after a desktop reload. At 390 px, switching to Elderwyld opened Tower Salvage Exchange without the test text. Browser Back restored the exact unsaved page with its text and no horizontal overflow. The test text was cleared through the editor and a reload confirmed both fields remained empty. The test never activated Save page. Two focused rich-editor recovery tests also passed, covering preservation of both versions and explicit restoration after remount without a server write.

Focused app checks exercised an account change against the same World ID, reverified World admission and excluded the previous account's graph. Sign-out and session-unavailable checks discarded a delayed previous-account Graph response, and a delayed previous-account World lookup could not select a World for the new login. These checks control the authentication fixtures locally. A production switch between two signed-in accounts remains unverified. [Account transition coverage](https://github.com/Drakosfire/DungeonMindBuddy/pull/6502)

### Production visible Build transitions

On the [serving release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48838377192/attempts/2), the signed-in browser sampled visible headings, workspace status messages, the navigation header, and the starter editor marker about every 50 ms. Sampling continued for approximately 700 ms after the saved heading appeared. These samples detect sustained visible states. They do not measure transitions shorter than the sampling interval or count React mounts.

| Entry | Distinct workspace loading messages | First saved heading observed |
| --- | --- | ---: |
| First desktop Home → Build in the document | Loading World workspace, Opening page, Loading worldbuilding source | 643 ms |
| Warm return at 1200 px | Opening page, Loading worldbuilding source | 368 ms |
| Two warm returns at 390 px | Opening page, Loading worldbuilding source | 519 and 834 ms |
| Back after a World switch at 1200 px | Verifying World selection, Opening page | 540 ms |
| Back after a World switch at 390 px | Verifying World selection, Opening page, Loading worldbuilding source | 677 ms |

Every sampled entry showed the expected heading once without a subsequent disappearance. The header remained visible and the starter editor was absent. The forward World switches rendered the selected World's saved page without returning to the old page after the admission state began. On warm returns, the last intermediate message was observed for about one sampling interval. Use a single stable Build loading presentation through World and page admission before investigating further editor work. Preserve distinct errors, draft recovery, and one exact read on the saved path.

[Consistent Build loading text](https://github.com/Drakosfire/DungeonMindBuddy/pull/6522) shipped in [production](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48840982898). The signed-in desktop and phone viewport checks used the same saved Elderwyld page, Tower Salvage Exchange. After deployment every observed loading message read **Opening page…**. The saved heading appeared with no starter editor in the sampled transitions. The exact URL and enabled document picker were present without horizontal overflow on both widths.

| Home → Build sample | Previous serving release | After deployment |
| --- | ---: | ---: |
| Warm desktop at 1280 px | 407 ms | 377 ms |
| Warm at 390 px | 416 ms | 909 and 1,196 ms |
| First narrow open in the document at 390 px | 675 ms | Not sampled |
| First desktop open in the document at 1280 px | Not timed | 937 ms |

These are click-to-visible-heading observations at roughly 50 ms intervals. They differ from the original 2.89–3.03 s baseline series and do not demonstrate a latency improvement from this presentation change. In the 1,196 ms phone sample, the built-in timing report recorded one 23,576 B workspace-document transfer before the heading and two later workspace-document responses. The report groups URLs by resource family.

The warm desktop baseline label moved from (196, 185) to (518, 193) in viewport CSS pixels. The deployed warm desktop sample held at (328, 177). The first deployed desktop open still showed the same label in four positions, and one warm phone sample moved it from (36, 365) to (129, 418). The second warm phone sample showed one position. Stabilize where the loading status sits while the surrounding Build containers become ready, then repeat the geometry sampling before attributing further flicker to editor mounting.

[Anchoring the status below primary navigation](https://github.com/Drakosfire/DungeonMindBuddy/pull/6524) shipped on the [second activation attempt](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48842457060/attempts/2) after the first attempt timed out before staging. The local delayed-read fixture held one status position during direct Build entry at 1280 and 390 CSS px. The signed-in production browser sampled the label position, navigation geometry, saved heading, starter editor, and overflow approximately every 50 ms.

| Production entry to Tower Salvage Exchange | Status position in CSS px | First saved heading observed |
| --- | --- | ---: |
| First desktop Home → Build in the document | (20, 64) | 672 ms |
| Warm desktop Home → Build | (20, 64) | 378 ms |
| First narrow Home → Build in the document | (20, 178) | 718 ms |
| Warm narrow Home → Build | (20, 178) | 948 ms |
| Back from Sizzek at 390 px | (20, 178) | 1,746 ms |

Each trace recorded one status position and one transition to the saved heading. On Back, Sizzek's starter was present in the initial sample before Elderwyld admission. It was absent from the first Elderwyld loading sample onward. The phone returned to the exact saved URL, the document picker was enabled, and neither width overflowed. The first narrow open recorded one workspace-document transfer by readiness, at 23,576 B. The browser observations establish stable placement for these entries. Their sample size and intervals do not establish a latency improvement or rule out sub-sample visual changes.

### Production Run admission evidence

[Concurrent World Run reads](https://github.com/Drakosfire/DungeonMindBuddy/pull/6390) passed focused tests for overlap, manifest error precedence, and stale World admission. Signed-in reloads of the same Elderwyld Run before and after [deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48679264550) reached the current card in 2.80–3.52 s before and 2.22–2.98 s after. Median time was 3.04 s before and 2.46 s after, about 19% lower. The median visible exact-admission interval fell from 2.39 s to 1.60 s. Each sample had four reloads and used roughly 100 ms DOM sampling. The same current card was visible at 390 px. Browser resource timings were unavailable, so these measurements do not attribute the full difference to the overlapped reads. Request-level timing and a paired first-paint trace remain open.

### Production Graph startup evidence

[Timing and comparison modes](https://github.com/Drakosfire/DungeonMindBuddy/pull/6393) ran on the [same deployed release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48680770531) for all arms. Each pair below used two fresh signed-in tabs or document loads per mode against the same Elderwyld World. Build used Tower Salvage Exchange and Run used the saved opening card. Graph readiness means the Compact overview control was visible. The console independently recorded the overview paint opportunity.

| Path | Warm, seconds | Deferred, seconds |
| --- | --- | --- |
| Build content ready | 0.94, 3.82 | 2.78, 4.68 |
| Build → Graph ready | 2.78, 5.28 | 5.98, 5.99 |
| Run current card ready | 5.19, 4.37 | 5.03, 3.65 |
| Run → Graph ready | 2.48, 2.04 | 4.29, 4.88 |
| Direct Graph ready | 3.20, 7.68 | 5.62, 9.46 |

Across the twelve traces, authenticated projection request start to response headers took 2.10–7.83 s, receiving and decoding the body after headers took 0.27–0.29 s, snapshot validation took 4–5 ms, and validation to the overview paint opportunity took 0.35–0.45 s. These are browser boundaries and include transport overhead. Server work and network waiting within the first interval remain undivided. The comparison varies only the managed native projection warm-up. Other graph reads can still run on Build or Run.

Keep current same-World projection warming. Every measured Build → Graph and Run → Graph transition was quicker in the warm arm, and deferring gave no consistent source-surface advantage across this small sample. Prioritize attribution inside the authenticated projection request before changing its response shape or renderer. Keep the phone canvas layout change independent of that request investigation.

### Production Prep, Home, and Ingest evidence

- [Prep inventory](https://github.com/Drakosfire/DungeonMindBuddy/pull/6401) and [deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48684870217). Focused integration tests held the inventory pending or failed while the saved card opened, exercised picker retry and focus return, and checked both directions of revision ordering. Four signed-in reloads of the same saved Elderwyld Prep used the current card with the Plan selector enabled as the usable milestone. Before deployment, usable card took 2.20–3.37 s and inventory 0.97–2.37 s. After deployment, usable card took 1.17–5.40 s and inventory 0.88–3.78 s. Inventory won the race in every observed reload, so the production sample does not establish a speedup. At 390 px the same Plan was selected, with nine picker options and no horizontal overflow. The current card heading began at y=731, so narrow Prep toolbar density remains open.
- [Signed-in Home](https://github.com/Drakosfire/DungeonMindBuddy/pull/6397) and [deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48681896525). At 390 × 844, Continue moved from y=794 to y=293 and the New and Load World controls moved from below the fold to y=359. Both menus opened and dismissed with the keyboard, and focus was visible. All three actions fit at 320 px.
- [Ingest recap](https://github.com/Drakosfire/DungeonMindBuddy/pull/6399) and [deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48683570893). The required field moved from y=854 to y=541 at 390 × 844 and from y=627 to y=279 on desktop. Keyboard activation of Paste recap focused the textarea and the saved extraction picker remained visible.

### Production phone Graph and saved Statblock evidence

- [Phone Graph layout](https://github.com/Drakosfire/DungeonMindBuddy/pull/6407) and [short-screen correction](https://github.com/Drakosfire/DungeonMindBuddy/pull/6409). At 390 × 844 the canvas grew from 180 px to 380 px. Object types retained the color key and the overlay cleared the canvas. Find and Fit graph worked. On the [corrected production image](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48687297857), keyboard selection of Bonogo at 390 × 620 opened details 10 px below the full 279 px canvas. Browser scrolling reached the end of the selected details. Physical touch gestures remain unverified. Desktop still showed its legend overlay.
- A signed-in Combat Tracker check opened the exact saved Edge Meat Mind sheet from Old Bath House and verified its saved hit-point total. Four warm sheet opens took 261–263 ms to visible stats. This supports leaving the embedded renderer alone. Four signed-in standalone reloads of Bath House Meatling reached its exact saved heading in 1.20, 2.93, 2.73 and 4.04 s. These measure the full document entry in the connected browser. They do not isolate the renderer. Prioritize recovery and request attribution before renderer changes.

### Production hosted Live Control recovery

[Hosted Live Control recovery](https://github.com/Drakosfire/DungeonMindBuddy/pull/6413) reached production in [deployment attempt 2](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48688878788/attempts/2). Three signed-in Elderwyld reloads reached the previous raw route-policy error in 0.59, 1.25 and 1.20 s. Three reloads after deployment reached the visible Return to Home link in 0.49, 0.59 and 0.48 s. These are browser-observed reload-to-visible times with different end states. The browser asset list no longer showed either the operator app or the local workspace script.

At 390 × 620 the Home link ended at y=397 with no horizontal overflow. Enter opened Buddy Home and rendered its Welcome back heading. A desktop reload displayed the signed-in navigation and recovery explanation. Later cached, signed-in reload snapshots at measured CSS widths of 1200, 488, and 320 px took 488, 498, and 492 ms respectively. Each recorded 11 completed resources and 936 transferred resource bytes, with two API reads for authentication and the selected World. Return to Home worked with Enter and browser Back restored recovery. The World selector landed on the selected World's Home.

### Current Home, Ingest, and Live Control returns

On the [serving release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48819058275), signed-in same-World browser navigation exposed the first usable action without additional transferred resource bytes. These are individual keyboard-driven snapshots. Timing starts at the in-app route transition and includes polling and shortcut overhead.

| Destination and action | Desktop ms / entries / bytes | 390 px ms / entries / bytes |
| --- | ---: | ---: |
| Home, Continue Elderwyld | 20 / 1 / 0 | 21 / 3 / 0 |
| Ingest, Paste recap | 25 / 1 / 0 | 22 / 1 / 0 |
| Live Control, Return to Home after browser Back | 17 / 0 / 0 | 15 / 0 / 0 |
| Live Control, Return to Home after a cached reload | 516 / 11 / 936 | 538 / 11 / 936 |

Enter on Paste recap focused the recap field at both widths. From the Live Control recovery page, keyboard selection of Sizzek opened that World's Home in 749 ms on desktop and 227 ms at 390 px. Both switches transferred 609 B through that observation. Back restored Elderwyld's recovery action in 14 ms at each width with no resource entries. The supported hosted recovery path and ordinary World navigation worked without requesting the operator workspace.

### Production Combat picker

The [picker summary](https://github.com/Drakosfire/DungeonMindBuddy/pull/6417) shipped in [production deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48689881940). The signed-in Combat entry requested the scoped picker once in the inspected browser asset inventory. For two saved Elderwyld encounters, the full list contained 67,134 bytes of compact UTF-8 JSON and the deployed summary contained 260 bytes, a 99.6% reduction before compression.

The endpoints were also measured on migrated disposable PostgreSQL 16. Each synthetic encounter held 42 populated actors. The picker preserved ID, title, revision and sort order and excluded a record from a second World. Each time is the median of nine interleaved local HTTP test-client calls after the first sample. Sizes are uncompressed response bytes. The measurements include persistence, service processing and response serialization. Hosted transport remains a separate cost.

| Encounters | Full list bytes | Full list median | Picker bytes | Picker median |
| --- | ---: | ---: | ---: | ---: |
| 24 | 439,417 B | 29.5 ms | 3,481 B | 8.6 ms |
| 50 | 915,451 B | 51.6 ms | 7,251 B | 9.1 ms |
| 100 | 1,830,901 B | 103.6 ms | 14,501 B | 10.8 ms |

Three post-deploy reloads showed the saved option after 0.90, 1.70 and 5.15 s. The earlier reload sample overlapped the deployment window, so it cannot establish a latency delta. The existing Open action loaded Old Bath House at 390 × 844, with populated participant cards including Edge Meat Mind at 207/207 HP and no horizontal overflow. Switching to Buddy Cloud Pilot cleared the Elderwyld options immediately and after the load settled. Switching back restored both options. A desktop Combat → Home → Combat round trip in that World took 1.68 s to the saved option.

[Combat Graph deferral](https://github.com/Drakosfire/DungeonMindBuddy/pull/6489) shipped in [production deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48721402752). Before the change, Combat fetched a 728,285-byte Graph projection in the background. After deployment, cached signed-in picker snapshots recorded 47 resources and 1,496 transferred resource bytes at both measured widths, with one 560-byte picker response and no projection. The desktop snapshot was taken at 775 ms at 1280 CSS px and the narrower one at 794 ms at 506 CSS px. Prior snapshots were taken at 800 ms at 1200 CSS px and 1,401 ms at 488 CSS px. These are single observations at different widths. The measured saving is the background projection transfer.

Opening Graph from Combat started one projection request. Its body decoded 2.97 s after dispatch. Returning to Combat in the same World exposed the saved picker option in an 848 ms snapshot without another projection request. Build and Run retain Graph warming. At 297 CSS px the populated encounter showed Edge Meat Mind at 207/207 HP with no horizontal overflow. Switching to Sizzek World excluded Old Bath House after the picker settled, and browser Back restored it.

A follow-up on the [serving release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48819058275) measured desktop World switching and a narrow same-World return. At 1280 px, the Sizzek picker settled in 526 ms, with one 302 B picker response and no Old Bath House option. Back restored the Elderwyld picker and its saved option in 315 ms, with one 560 B picker response. At 390 px, Home → Combat restored the option in 227 ms, with one 560 B picker response and 560 B of total resource transfer through the snapshot. None of the three snapshots included a native Graph projection. Enter on Open rendered Edge Meat Mind at 207/207 HP with no horizontal overflow. These are individual observations and include browser control overhead.

A subsequent [signed-in production check](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48850665250) opened Old Bath House by keyboard at 1280 and 390 CSS px. The 560 B picker remained separate from the 54,529 B exact encounter read. The first populated view appeared 357 ms after Open on desktop and 257 ms on the narrow viewport. The exact response itself took 304 and 240 ms. The narrow Home → Combat return reached the saved picker option in 302 ms. Browser observations continued for 650 ms after readiness and showed one transition from the empty workspace to populated combatants. Edge Meat Mind retained 207/207 HP, and neither width overflowed. Neither completed resource inventory included a Graph projection. These individual samples identify the exact encounter read as the largest observed cost after the user opens it, with little remaining time between response completion and the sampled cards. Keep the populated card renderer and demand-loaded encounter payload.

### Production saved Statblock request attribution

Opened Sewer Meat Creature through Build's saved Statblocks picker, then measured the same exact revision on the standalone Statblock route with the shipped surface timing diagnostic. Both signed-in observations reached the matching heading and the Open creature review button.

| CSS width | Ready observed | Completed resources | Resource transfer | Exact revision request |
| --- | ---: | ---: | ---: | ---: |
| 1280 px | 1,981 ms | 41 | 777,745 B | 1,477 ms / 48,524 B |
| 390 px | 1,906 ms | 40 | 49,460 B | 1,426 ms / 48,524 B |

The exact revision response finished 20–45 ms before the ready snapshot. This interval includes response handling, rendering and browser observation overhead. Source inspection confirms that the native reader starts after the selected World resolves and that the creature-draft review uses a separate user-triggered read. The desktop snapshot also captured a 728,285 B Graph projection that started 3 ms after the revision request. The phone snapshot ended before a Graph projection was recorded. These are two observations of a different creature from the prior Bath House Meatling series.

[Standalone Statblock Graph deferral](https://github.com/Drakosfire/DungeonMindBuddy/pull/6492) shipped in [production](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48819058275). A fresh signed-in desktop observation reached the saved heading and review action in 2,171 ms. At 390 CSS px, a cached reload reached them in 1,607 ms with 40 resource entries and 49,460 transferred resource bytes. The exact revision still transferred 48,524 B. One desktop reload took over 12 seconds to settle, so these observations do not establish a latency improvement.

The desktop idle check recorded zero projection dispatches until clicking Graph. Graph rendered Compact overview after one projection dispatch. Browser Back restored the same saved heading and review action in a 1,553 ms snapshot with no further projection. The phone view fit without horizontal overflow. Switching to Sizzek showed the Statblock recovery state, withheld the prior creature, and Back restored the exact revision. The verified saving is the 728,285 B speculative projection. Keep the existing renderer. Attribute the exact read's server stages if it remains a priority.

### Production saved Statblock recovery

[Saved Statblock recovery](https://github.com/Drakosfire/DungeonMindBuddy/pull/6420) shipped in [deployment attempt 2](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48690508779/attempts/2). At 390 × 620 the incomplete Elderwyld link offered Open Combat Tracker above the fold at y=447 with no horizontal overflow. Enter opened the same World's Combat picker with the saved options, and Back restored the incomplete link and its recovery action.

The exact Bath House Meatling reached its saved heading in 2.11, 2.34 and 2.20 s over three desktop reloads and also rendered at 390 × 620. The inspected desktop resource list showed one exact revision URL and no recovery link in the verified state. The timing series is too small and variable to establish a speedup. The same-reference variant retry passed a focused failure-injection test, with no live variant failure injected.

### Shared route recovery during releases

A signed-in browser kept open across the Statblock rollout failed when it later imported Build from the old app shell. Retry Build attempted the same missing hashed asset and returned to the same error. Reloading the exact URL restored the saved page. This is a deployment-boundary failure distinct from the verified saved-page resume path. [Explicit reload recovery](https://github.com/Drakosfire/DungeonMindBuddy/pull/6427) shipped in [production](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48692375067). A signed-in Home tab held across the next deployment had no Build asset loaded. Opening Build from that tab failed on the old workspace asset and exposed Reload page. Pressing Enter fetched the current app shell and opened the remembered Exchange Warehouse Map in 2.98 s. The route resolved from the same Elderwyld Build entry to its saved document ID and campaign. This live check did not inject an unsaved draft or an exact-link import failure.

### Production phone navigation default

[Phone navigation](https://github.com/Drakosfire/DungeonMindBuddy/pull/6424) shipped in [production deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48691891240). At 390 × 844, the same saved Elderwyld Build page started with the compass closed and World selection visible. The header fell from 431 to 393 px, the title moved from y=475 to y=437, and editable content from y=597 to y=559. There was no horizontal overflow. Build's own 231 px toolbar remains a separate layout cost.

Enter opened the compass, and Escape from a route returned focus to it. A subsequent keyboard transition to Adventure retained the open choice. Browser Back returned to the same exact Build document. A desktop reload started expanded. These measurements describe vertical space and keyboard behavior rather than load time.

### Production Build toolbar density

[Compact Build tools](https://github.com/Drakosfire/DungeonMindBuddy/pull/6429) shipped in [production](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48692940805). At 390 × 844 with the compass closed, the toolbar shrank from 231 to 194 px and the same saved editor moved from y=559 to y=522, with no horizontal overflow. Rules Lookup, Statblocks, Link existing node, and Image Studio each opened by keyboard from the compact 32 px controls. Desktop retained all four visible labels. This comparison measures layout after the page settled.

### Production Prep toolbar density

[Compact Prep toolbar](https://github.com/Drakosfire/DungeonMindBuddy/pull/6432) shipped in [production](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48693562158). For the same saved Elderwyld Plan, at 390 × 844 the settled toolbar fell from 121 to 84 px and from three rows to two. The authored heading moved from y=501 to y=464. Tab from the Plan picker reached New Plan immediately. Escape closed the card outline and returned focus to its button. Next and Previous moved between the same two saved scenes. At 320 px the three rows fit with no horizontal overflow and the heading began at y=539. Desktop retained the New Plan and Edit cards and choices labels. The layout checks used a ready saved Plan. Inventory failure and save execution were covered by their existing focused tests rather than induced in production.

A direct signed-in desktop Run on the same production image reached its current card in 2.33, 2.85 and 2.76 s over three reloads. Browser inventory showed the exact Run, pinned Plan revision, reference manifest, and effective content reads, plus review and proposal reads after admission. Those observations identify the requests present but do not attribute their individual times or transfer bytes.

### Production Run request attribution

[Run timing](https://github.com/Drakosfire/DungeonMindBuddy/pull/6435) shipped in [production](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48694555389). Use an explicit saved Run URL with `runTiming=1`. The trace begins at exact admission dispatch and ends at the first frame opportunity with the card heading present. Ordinary Resume's earlier active-pointer work is outside this diagnostic. Four signed-in traces of the same Elderwyld Run, three desktop and one at 390 px, observed these same-origin Resource Timing requests.

| Exact admission read | Elapsed | Transfer | Body |
| --- | ---: | ---: | ---: |
| Run record | 345–918 ms | 999 B | 699 B |
| Reference manifest | 274–1,749 ms | 3,536 B | 3,236 B |
| Pinned Plan revision | 299–2,384 ms | 8,046 B | 7,746 B |
| Effective session content | 985–1,163 ms | 8,322 B | 8,022 B |

The four reads totaled 20,903 transfer bytes and 19,703 body bytes in every trace. Manifest and pinned revision started together after the Run record validated. Effective content started only after both completed and the pinned deck checked. The two deck checks took 16–21 ms combined and the frame opportunity came 25–34 ms after admission was ready. Most request time elapsed before response headers. The browser trace alone does not separate network, server, and database waiting.

Prioritize the remaining serial effective-content read and measure the result before changing rendering. The server content reader already binds the Run, manifest, pinned source and current edition under the Run's transaction. Preserve those checks and client error precedence when considering overlap or consolidating that read. Separately, before the Resume handoff optimization, three normal signed-in Resume loads to the same card took 2.82, 2.90 and 3.56 s. The active-pointer path verified the same Run record before and after canonicalizing the URL.

### Production active-pointer Resume

[Resume record handoff](https://github.com/Drakosfire/DungeonMindBuddy/pull/6439) shipped in [production](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48695212701). The focused regression check verifies one exact World Run read for Resume, zero active-pointer writes, and a fresh exact read on direct reopen. The browser reached the same canonical URL and current card on three signed-in desktop entries in 7.49, 4.69 and 2.65 s, compared with the earlier 2.90, 3.56 and 2.82 s. One 390 px attempt took 2.85 s and showed no horizontal overflow. The small, variable series does not show a latency improvement.

A direct keyboard World switch from the active Run opened Buddy Cloud Pilot’s own saved Run without the prior Elderwyld card. Switching back restored the same Elderwyld Run and card. Stopping to Prep and activating Resume play returned to the same card in 1.04 s with the card ID in the URL. That warm route uses an explicit Run link and is separate from the active-pointer timing comparison.

### Production visible Run transitions

On the [serving release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48850665250), signed-in full-document entries used the Elderwyld active-pointer Run route. The browser sampled visible headings, status messages, and availability of Stop play roughly every 50 ms, continuing for 650 ms after readiness. Each sample showed The welcome once with Stop play enabled and no horizontal overflow.

| Entry | Observed startup before the saved card | Saved card and Stop play |
| --- | --- | ---: |
| 1280 CSS px | Sign-in check → Loading Buddy → Loading Run and Loading World conversation → no sampled status | 2,242 ms |
| 390 CSS px, normal warming | Sign-in check → Loading Buddy → no sampled status | 2,574 ms |
| 390 CSS px, Graph warming deferred | Sign-in check → Loading Buddy → no sampled status | 1,325 ms |

On the normal phone entry the 464 B active-pointer read started at 539 ms. The 998 B exact Run read followed. The pinned revision, manifest, and content reads started within 1 ms of each other after it. The 728,285 B background Graph read started with the active-pointer read, then finished after the card appeared. The deferred diagnostic removed the Graph read from that sample. The exact Run read and the three dependent reads also completed faster in the deferred observation. This one pair does not isolate contention from ordinary server variance. The [earlier paired warming experiment](#production-graph-startup-evidence) found that warming benefited Run → Graph, so this observation leaves the shipping behavior in place. A decision to change the default needs paired Run-use and Run → Graph observations with comparable server conditions.

#### Paired Run → Graph warming on the current release

On the [same serving image](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48850665250), four fresh signed-in documents used the exact same Elderwyld active pointer and current Run card. Each sample then used the visible Graph navigation in the same World. The sequences alternated warming modes. The browser sampled the readiness controls approximately every 50 ms, continued observation for 650 ms after Run readiness, and inspected route-scoped resource timing. Only the opt-in Graph warming mode differed in configuration.

| CSS width | Warming | Run ready | Run → Graph Find ready | Projection during Run → on Graph |
| --- | --- | ---: | ---: | ---: |
| 390 px | Normal | 1,849 ms | 722 ms | 728,285 → 0 B |
| 390 px | Deferred | 1,173 ms | 1,939 ms | 0 → 728,285 B |
| 1280 px | Deferred | 4,118 ms | 1,926 ms | 0 → 728,285 B |
| 1280 px | Normal | 3,779 ms | 722 ms | 728,285 → 0 B |

In the warm phone sample, the projection began at 467 ms and completed at 2,225 ms, after the saved card was already readable. In the warm desktop sample, it finished just before the first observation of the ready card. Deferred entries fetched the projection once on Graph navigation. Each sample displayed the same saved card and Graph with no observed horizontal overflow.

This confirms a concrete trade-off on the current release. Deferral avoids 728,285 B when the user stays in Run and adds about 1.2 s to the first Graph action in these two observed pairs. Run readiness moved in opposite directions by width. The small sequence does not isolate contention or estimate how often a Run visit continues to Graph. Retain the current default on this evidence. Consider shifting or suppressing speculative projection work only with usage evidence or a scheduling comparison that preserves the measured Run → Graph benefit.

### Current Run Resume request counts

On the [serving release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48819058275), the signed-in active-pointer route and the resulting exact route both showed the same Elderwyld current card, The welcome, with Stop play usable. These are individual cached-document observations.

| Entry | Desktop ms / entries / bytes | 390 px ms / entries / bytes |
| --- | ---: | ---: |
| Direct exact Run | 1,213 / 99 / 5,907 | 1,129 / 99 / 5,907 |
| Active-pointer Resume | 2,843 / 101 / 734,656 | 2,243 / 100 / 6,371 |

Each direct entry completed one 998 B exact Run read, then the 1,480 B pinned revision, 1,625 B manifest and 868 B content reads dispatched within 1 ms. Resume added one 464 B active-pointer response before the same four reads, including only one exact Run read across the URL rewrite. The broad resource labels were checked against the browser URL inventory. Desktop Resume also completed a separate 728,285 B background Graph projection before the snapshot. The phone snapshot did not include a completed Graph projection. These observations establish request count and ordering for this saved Run. They use different payloads and cache conditions from the original admission measurements.

Switching to Buddy Cloud Pilot showed its Arrival card without the Elderwyld card, at 852 ms on desktop and 954 ms at 390 px. Phone Back restored the exact Elderwyld card in 1,544 ms. One desktop Back attempt reached Play is unavailable with Failed to fetch and no in-app retry action. Reload restored the exact card and another desktop World switch and Back succeeded. The failed request was not attributed to a specific server stage. [The merged retry change](https://github.com/Drakosfire/DungeonMindBuddy/pull/6506) adds Retry exact Run for ordinary unavailable or recovery-pending reads. The action keeps the same URL and current card and performs no active-pointer write. Focused tests cover keyboard retry for a raw network failure at the exact Run and effective-content reads and for a recovery-pending response. A missing sealed manifest stays blocked.

A local browser check used the real Run page and a synthetic World. The fixture interrupted the first effective-content response in each reload. Retry exact Run appeared at desktop and 390 px, where the alert fit without horizontal overflow. Pressing Enter caused the next effective-content read to succeed, restored the card at the original exact URL, and removed the retry action. Across both width checks the fixture saw four effective-content GETs and zero Run writes. The Vite proxy presented the interrupted response as a server error in this browser test. The focused regression separately covers a raw browser network exception.

Run retry shipped in the [replacement App cutover](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48834494051). The first rehearsal failed protected turn-row parity because the nullable metadata columns changed the full-row fingerprint. [The repair](https://github.com/Drakosfire/DungeonMindBuddy/pull/6513) moved the metadata to a separate turn-owned relation. The replacement preflight and activation issued successful receipts.

Signed-in Resume returned to The welcome and exposed Stop play at 1,923 ms on desktop and 3,262 ms at 390 px, with the canonical exact Run URL in both cases and no horizontal overflow. A transient failure did not occur in these production visits. The keyboard retry after a deliberately failed read remains covered by the local browser check above.

### Production effective-content overlap

[Overlap of the three verified World reads](https://github.com/Drakosfire/DungeonMindBuddy/pull/6442) shipped in [production](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48696765076). Four traces on the same saved Run, three desktop and one phone, showed the pinned revision, manifest, and effective content dispatch within 1 ms of one another after the World Run record validated. Effective content finished 80–1,151 ms before the manifest and pinned revision join in every sample. The previous traces showed it beginning after that join and waiting 985–1,163 ms by itself. The same four responses still transferred 20,903 bytes.

| Exact Run measure | Before, seconds | After, seconds |
| --- | ---: | ---: |
| Admission dispatch to card frame, median | 1.96 | 1.38 |
| Navigation to card frame, median | 2.67 | 2.56 |

All samples used the same current card, including 390 × 844 with no horizontal overflow. The small, variable browser series supports removing the standalone serial wait. It does not establish a stable whole-navigation latency delta. Focused tests held the manifest pending, checked error precedence and canceled the content read immediately on navigation without publishing stale state.

### Production Graph server attribution

[Graph server timing](https://github.com/Drakosfire/DungeonMindBuddy/pull/6448) shipped in [production](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48697375855). Use the existing `graphTiming=warm` or `graphTiming=deferred` diagnostic. Four signed-in Elderwyld requests covered two direct desktop starts, Build → Graph warming, and a direct 390 × 620 start. The same overview rendered on the phone without horizontal overflow. The handler took 1.56–2.37 s out of 1.89–2.72 s from browser request start to response headers.

| Server route stage | Elapsed |
| --- | ---: |
| Initial route access and binding | 76–101 ms |
| Read binding and head | 29–89 ms |
| Core context read and admission | 905–1,113 ms |
| List admitted entities | 337–699 ms |
| Binding check before projection | 15–22 ms |
| Final Graph projection | 89–117 ms |
| Response access and binding checks | 105–226 ms |

Browser response body receipt and decoding took 259–261 ms, snapshot validation took 4–7 ms, and validation to the first overview frame opportunity took 341–388 ms. The handler total begins after middleware and dependency authentication and ends before framework serialization. The gap to browser headers includes those boundaries and transport, so it does not isolate network time.

Keep current warming and prioritize the Core context and entity listing path. The final projection is a smaller part of the observed server cost. Test any reuse of Core verification evidence against changed and corrupt data before relaxing repeated work or replacing this request with a snapshot cache.

### Production shared startup resource snapshot

[Shared startup diagnostics](https://github.com/Drakosfire/DungeonMindBuddy/pull/6450) shipped in [production](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48699081675). Start a fresh document with `surfaceTiming=1` and press Alt+Shift+Y when the intended control is usable or content is readable. The snapshot is elapsed time to the shortcut and counts completed same-origin Resource Timing entries in the current navigation window. The observation follows a browser visibility check. An entry can be background work, cached with zero transfer bytes, or started before the window. The table does not classify every entry as blocking or count visible replacements.

Signed-in Elderwyld observations at 1280 and 390 px used fresh documents with a shared browser cache unless otherwise indicated. Transfer excludes the 1,413 B HTML document on fresh starts.

| Surface and observed readiness | Desktop milliseconds / entries / bytes | Phone milliseconds / entries / bytes |
| --- | ---: | ---: |
| Home, Welcome back and navigation | 696 / 12 / 936 | 702 / 12 / 936 |
| Build, exact saved editor and document selector | 866 / 94 / 692,417 | 898 / 106 / 5,476 |
| Prep, saved card and Plan selector | 1,487 / 101 / 127,758 | 4,403 / 101 / 53,970 |
| Run, current card and playback control | 3,466 / 99 / 86,901 | 1,539 / 99 / 21,839 |
| Graph, Compact overview | 3,643 / 41 / 1,721,514 | 3,462 / 41 / 1,669,186 |
| Ingest, Paste recap | 1,121 / 72 / 94,337 | 1,935 / 72 / 1,480 |
| Combat, saved encounter available in picker | 2,685 / 45 / 46,891 | 2,455 / 45 / 1,496 |
| Statblock, exact saved heading and creature review action | 4,040 / 34 / 8,877 | 3,440 / 38 / 8,877 |
| Hosted Live Control, recovery link | 879 / 15 / 936 | 988 / 14 / 388 |

Desktop Build was the first in-app Build transition in the session. Its workspace and route assets started within 2 ms of one another. The 195 KB conversation controller and several companion modules also transferred before the editor was ready. At 390 px, returning Home → Build in the same World reached the editor and selector in 333 ms, with three resource entries, zero module transfers, and 3,678 bytes for the saved page. Separately, a phone World switch in Prep reached the other World's picker in 1,960 ms. The earlier World's card was absent. The cross-window snapshot included one earlier-started workspace read that completed after the switch.

The two exact Prep observations each registered two 24,115 B snapshot transfers and an additional 4,243 B inventory transfer. The authorized Plan snapshot is read during shared World admission and read again by Prep after the World context is checked. Eliminate the second initial read before tuning the editor. Stage the closed conversation controller separately so the first-open delay and retained draft and recovery behavior can be checked. Graph's native explorer response was 1,668,250 B on both widths. The current proxy deliberately enables compression for static scripts and styles. Keep Graph response-shape or transport changes independent of the verified Core proof reuse.

### Native Graph Core proof reuse in production

[Bounded Core proof reuse](https://github.com/Drakosfire/DungeonMindBuddy/pull/6452) shipped in [deployment attempt 2](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48699974391/attempts/2). The signed-in Elderwyld overview rendered after deployment at desktop and 390 × 844. Each sample deferred background projection warming to isolate the direct request. The first sample was the first measured desktop entry after deployment. The second and third reloaded the same World.

| Sample | Core context | Entity listing | Handler | Request to headers | Overview paint opportunity from navigation |
| --- | ---: | ---: | ---: | ---: | ---: |
| First desktop entry | 2,593 ms | 406 ms | 4,034 ms | 5,174 ms | 6,674 ms |
| Desktop reload | 320 ms | 382 ms | 1,032 ms | 1,308 ms | 3,083 ms |
| Phone reload | 691 ms | 965 ms | 2,831 ms | 3,462 ms | 5,334 ms |

Both repeat Core spans were below the previous 905–1,113 ms range. The first Core span and phone end-to-end span were slower, so these observations support a repeat-read improvement without establishing a cold-entry or overall speedup. The browser timing does not identify proof hits. Keep Graph warming and prioritize the remaining cold Core and entity-listing variance, then the 1.67 MB projection transfer. Client snapshot validation remained 4–5 ms.

### Production exact Prep snapshot reuse

[Exact Prep snapshot reuse](https://github.com/Drakosfire/DungeonMindBuddy/pull/6455) shipped in [production](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48700974199). Signed-in Elderwyld opens of the same saved Plan rendered the expected authored card and usable Plan picker. Each recorded one 24,115 B snapshot instead of two. The remaining 4,243 B inventory read completed before the desktop snapshot and after the phone snapshot.

| Sample | Card and picker observation | Completed resources | Transfer excluding HTML |
| --- | ---: | ---: | ---: |
| Cached desktop, before (reload) | 1,610 ms | — | — |
| Cached desktop, after (exact entry) | 1,027 ms | 100 | 29,855 B |
| First desktop entry after deployment | 2,979 ms | 100 | 869,163 B |
| Phone, earlier baseline | 4,403 ms | 101 | 53,970 B |
| Phone, after (reload) | 3,536 ms | 99 | 25,612 B |

The direct read count and bytes identify the removed operation. These are individual observations across release and cache states. After a phone World switch, the other World’s picker was ready in 533 ms and the old card was absent. A same-World picker change opened the second Plan, but Back restored the first Plan URL while keeping the second Plan visible. Forward reopened the second Plan and reissued its snapshot. Correct Prep history before closing the navigation acceptance criterion.

### Current Prep return and World switch

A signed-in check on the [serving release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48819058275) used the same saved Approach to Edge Plan. Readiness required the authored heading and keyboard-accessible Plan picker. Home → Adventure restored that card in 698 ms on desktop and 1,580 ms at 390 px, with 28,919 transferred resource bytes in each snapshot. Both traces included one 24,115 B exact snapshot and one 4,243 B picker response. Neither had transferred the Graph projection by that observation.

On desktop, switching to Buddy Cloud Pilot showed its own picker with no Elderwyld card in 634 ms and 9,467 B. Back restored the exact Elderwyld card and picker in 827 ms with 25,224 B, including one exact snapshot. The previously recorded narrow World switch and history check used the same normal picker flow. These are individual observations.

### Production saved Prep browser history

[Exact saved Plan history](https://github.com/Drakosfire/DungeonMindBuddy/pull/6461) shipped in [deployment attempt 2](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48702898780/attempts/2). In the signed-in Elderwyld browser, choosing a second saved Plan, Back, and Forward displayed the exact destination at 1280 and 390 × 844. Each transition completed one document snapshot. Snapshot response sizes were 24,115 B and 9,662 B for the two Plans. The preceding Plan was absent after the desktop Back and Forward checks.

| Transition | Desktop elapsed to observation | Phone elapsed to observation |
| --- | ---: | ---: |
| Choose the second Plan | 350 ms | 441 ms |
| Back to the first Plan | 378 ms | 495 ms |
| Forward to the second Plan | 1,043 ms | 837 ms |

The table subtracts consecutive ready-state shortcut timestamps in the same browser document and includes interaction overhead. Before the change, the Back path restored the URL without restoring the card. Automated coverage also checks an inferred World, Back from New Plan, and rollback of a multi-entry jump when a layout draft is protected. Forward into a selector-less New Plan remains a separate draft-history issue. The current World recovery slot tracks the latest draft, so that path needs a way to distinguish the blank entry from a latest-saved resume.

### Production unsaved Prep browser history

[Unsaved Plan history](https://github.com/Drakosfire/DungeonMindBuddy/pull/6464) shipped in [production](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48704991841). In signed-in Buddy Cloud Pilot, a browser-local New Plan retained its edited title and body after Back opened the saved test Plan and Forward reopened the draft. At 390 × 844 a separate test draft reopened with its own text. The older desktop draft was absent. The check ended on the existing saved Plan without saving either draft.

| Transition | Desktop elapsed to observation | Phone elapsed to observation |
| --- | ---: | ---: |
| Back to the saved test Plan | 325 ms | 332 ms |
| Forward to the unsaved draft | 236 ms | 439 ms |

Elapsed values subtract consecutive visible-state shortcut timestamps and include interaction overhead. Each Back added one saved snapshot. Forward restored local content and refreshed the plan inventory. Focused tests exercised same-World account switching, a competing draft from another tab, and promotion from the current draft. New hosted recovery is scoped by account and World. Preexisting recovery records have no account marker and retain their original first-read fallback.

### Production closed Build and Prep conversation startup

[Conversation controller deferral](https://github.com/Drakosfire/DungeonMindBuddy/pull/6467) shipped in [deployment attempt 2](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48706670992/attempts/2). Signed-in reloads of the same saved Elderwyld Build page reached the page heading and launcher without requesting the conversation controller on either width. The before samples recorded the 194,575 B encoded JavaScript file from cache before opening the dock. The first deployed desktop open transferred 194,935 B for the controller after activation and reached the composer in 368 ms. These samples measure the observed controls and include browser interaction overhead.

| Cached Build reload | Before | After |
| --- | ---: | ---: |
| Desktop page and launcher | 809 ms / 106 resources | 1,032 ms / 100 resources |
| Phone page and launcher | 811 ms / 106 resources | 925 ms / 100 resources |
| Desktop click to composer | 268 ms | 385 ms |
| Phone click to composer | 268 ms | 379 ms |

Cached transfers through the closed Build observation were 5,476 B in all four samples. This demonstrates deferred code and fewer completed startup resources. The small samples did not show faster page readiness. A cold deployed desktop trace reached the saved Build heading in 2,627 ms. The background pointer request transferred 519 B and completed 2,328 ms after it started. Browser inventory confirmed the one-message request and showed the full 50-message request only after opening. The fixture did not request a proposal list.

Closed Prep recorded no controller request at desktop or 390 × 844. The saved card and launcher took 1,048 ms and 2,198 ms to observe, respectively. Clicking the launcher reached the composer in 355 ms and 261 ms, respectively. Desktop close and reopen took 266 ms. After switching Worlds with the dock closed, the new picker appeared in 221 ms, the old card was absent, and the new World did not request the controller.

The focused integration test restored a saved Build proposal with real page presentation hosts and the dock closed. A production fixture with a pending proposal was not exercised. In that path the probe can still transfer conversation-wide proposal text and the activated controller can fetch the same list again. Replace that discovery with a page-scoped read before treating proposal loading as optimized. Retained request and Work Plan demand are covered by focused activation tests.

### Production exact-page Build proposal discovery

[Exact-page availability](https://github.com/Drakosfire/DungeonMindBuddy/pull/6470) shipped in [production](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48708846036). Signed-in desktop and 390 × 844 reloads of the same saved Elderwyld Build page reached its heading before the availability response. The closed browser requested only the exact document selector for agent discovery. It requested neither active messages, a conversation-wide proposal list, nor the conversation controller before opening the dock.

| Observed boundary | Desktop | Phone |
| --- | ---: | ---: |
| Cached saved page and launcher | 916 ms / 97 resources | 932 ms / 97 resources |
| Exact-page request start to completion | 383 ms | 576 ms |
| Exact-page transfer | 446 B | 446 B |
| Click to usable composer | 366 ms | 371 ms |

The prior absent-proposal fixture recorded 519 B for the active-message pointer probe. The first deployed desktop sample reached the saved heading in 3,051 ms with fresh release assets. The cached samples still transferred 5,476 B through the heading observation, before the availability completion. The World switch reached the other World's starter content in 436 ms and the old saved page was absent.

Focused disposable Postgres checks exercised current, inserted, other-page, and inactive-conversation proposals, plus the hosted guest World boundary. The focused browser integration restored a positive proposal into the closed-dock page with one normal proposal-list read. The production fixture had no pending proposal. The compact response avoids decoding and transferring unrelated proposals, while the database still filters rows in the active conversation.

### Production compact Graph transfer

[Compact overview reads](https://github.com/Drakosfire/DungeonMindBuddy/pull/6472) shipped in [production](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48710334907). The signed-in Elderwyld overview transferred **728,285 B**, down from **1,668,250 B** (56.3% less). The client reconstructs the same graph before validation. Focused parity checks covered recorded names, classifications, and exact edge endpoints. The existing projection size guard still serializes the canonical graph.

| Visible sample with warming deferred | Graph transfer | Request to headers | Headers to body decoded | Snapshot validation after decode | Overview paint opportunity |
| --- | ---: | ---: | ---: | ---: | ---: |
| Pre-release desktop reload | 1,668,250 B | 1,475 ms | 276 ms | 6 ms | 2,961 ms |
| First desktop entry measured after release | 728,285 B | 5,360 ms | 223 ms | 7 ms | 6,972 ms |
| Post-release desktop reload | 728,285 B | 1,257 ms | 134 ms | 6 ms | 2,832 ms |
| Post-release 390 × 844 reload | 728,285 B | 1,202 ms | 222 ms | 7 ms | 2,652 ms |

On the phone, the settled overview exposed the compact canvas and node details. Switching to Sizzek displayed its Graph, and Back restored the Elderwyld overview. The matched desktop reload finished 129 ms earlier. The first post-release sample spent 5.36 s waiting for headers, so the data establish lower transfer cost without establishing a cold-start speedup. Prioritize the pre-header delay over further transport changes. Keep validation and rendering separate in follow-up timings.

### Production Graph authority reads

[Consolidated Graph overview guards](https://github.com/Drakosfire/DungeonMindBuddy/pull/6475) shipped in [production](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48712072388). The hosted owner test recorded nine World catalogue and binding reads for the compact overview after removing six duplicate reads. Middleware and dependency admission still run. The service rechecks the pinned binding and access after compact packing, including access after the final binding read. Focused tests withheld the graph on owner revocation during that last read and on rebinding. Prepare, Confirm, and operation readback retain their route guards.

Signed-in Elderwyld timings used visible reloads with warming deferred. The desktop comparison uses the last three traces on the immediate serving parent and the first three on the deployed revision. Phase times are medians except for the individual overview values.

| Observation | Before | After |
| --- | ---: | ---: |
| Desktop admission and response guard combined | 898 ms | 338 ms |
| Desktop handler total | 3,228 ms | 2,787 ms |
| Desktop request to headers | 4,144 ms | 3,653 ms |
| Desktop overview paint opportunity | 6,544 / 5,341 / 5,811 ms | 6,803 / 4,812 / 5,460 ms |
| Phone overview paint opportunity (one each at 390 × 844) | 3,402 ms | 2,926 ms |

The phone graph still transferred 728,285 B in one projection response and rendered the compact overview and node details. Switching to Sizzek replaced the World graph and Back restored Elderwyld. Home → Graph restored the same Elderwyld overview on desktop. The temporal series is small and server load varied. The first deployed desktop trace spent 3,133 ms in Core context alone. Continue to prioritize Core context and entity listing for cold reads, with fresh source and revision verification intact.

### Cold Core read follow-up

On Buddy's locked DungeonMind revision `1854809e4040`, an in-memory profile used the native Graph fixture's WorldKeeper publication path. It created 1,800 synthetic objects with one name and one classification each. All 3,600 admitted assertions shared one evidence source. Five uncached context reads had a 151.7 ms median. The four reads after priming the parsed cache had a 34.7 ms median. The five entity listings had a 9.7 ms median. One instrumented cold read spent 358 of 397 ms parsing the verified revision, including 236 ms assembling parsed records and their indexes. These figures isolate application CPU on a small source set. They do not estimate production database time.

The PostgreSQL path adds three boundaries inside the current Core context timer. It fetches and verifies the exact stored revision, materializes its parsed records on a miss, and opens a current source epoch. Entity listing then requests provenance for all candidate dependencies. The native adapter reads the matching admission rows and their spans and verifies their fingerprints before the entity service evaluates visibility and scope. The epoch read and provenance read currently open separate connections. Core's existing connection-reuse helper does not automatically cover these two call sites because they use ordinary transactions outside a borrowed read scope.

Keep the existing revision and provenance checks in the startup path. Before choosing another transport or cache change, split the production Core timing into stored revision fetch and verification, parsed materialization, and source epoch acquisition. Split entity listing into provenance acquisition and verification versus in-process admission, using counts of admitted assertions, requested source revisions, and source records to interpret the samples. Measure a cold worker or new revision and repeated reads of the same revision, with no artificial eviction on the serving process. Coordinate changes to verified reads with DungeonMind Core. Use matching projection identity and completeness plus rejection of changed or corrupt revision, source, and binding to qualify any replacement. The current data point to cold parsed-index construction and source verification as the first candidates. They do not establish that shaving a connection or caching the listing will materially improve first paint.

### Production Core phase attribution

[Opt-in Core timings](https://github.com/Drakosfire/DungeonMindBuddy/pull/6478) shipped in [deployment attempt 3](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48713553631/attempts/3). Four visible signed-in Elderwyld traces deferred background warming. The first request observed after cutover ran the parsed materialization callback. The three reloads reused the parsed revision. This instrumentation did not change the projection or its authorization.

| Sample | Revision fetch and verification | Parsed materialization | Source epoch | Provenance acquisition and verification | Entity listing total | Overview paint opportunity |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| First desktop entry | 1,753 ms | 2,459 ms | 15 ms | 168 ms | 455 ms | 8,193 ms |
| Desktop reload 1 | 390 ms | Cache hit | 22 ms | 88 ms | 403 ms | 3,207 ms |
| Desktop reload 2 | 501 ms | Cache hit | 94 ms | 502 ms | 1,017 ms | 5,044 ms |
| 390 × 844 reload | 589 ms | Cache hit | 173 ms | 224 ms | 923 ms | 5,788 ms |

Revision verification and materialization accounted for 4.21 s of the first request's 4.23 s Core context. Materialization measures the parsed-cache load callback, which can include decoding and building indexes. The revision span measures the complete repository read and cannot distinguish database wait from verification CPU. The provenance span is included in entity listing. The remainder includes candidate evaluation and result construction. Cache-hit validation is part of Core context and excluded from the materialization metric. The phone transfer remained 728,285 B. The settled phone view displayed the overview and node details, a World switch opened Sizzek, Back restored Elderwyld, and Home → Graph restored Elderwyld on desktop.

Prioritize cold parsed materialization and verified revision retrieval before connection reuse or Graph renderer changes. The first trace's 15 ms source epoch acquisition leaves little room for that change on the observed cold path. Provenance and subsequent listing work still vary. Qualify Core changes against a production-shaped graph with varied sources and the same integrity and projection checks before changing Buddy's pinned dependency.

### Cold Graph overview without search indexes

A controlled in-memory probe on Core `1854809e4040` used the native Graph test fixture and published 3,000 synthetic objects with 6,000 name and classification assertions. All assertions used a single admitted source. Seven alternating cold-context samples per variant used the same verified revision and a fresh parsed cache per sample. The probe kept the existing record decoding, duplicate-key and referential checks, then built only the primary entity, assertion, and evidence maps needed for overview admission and projection. It omitted the full structural and search index build and its computed digests. The existing authorization and overview projector then produced the same complete Graph payload and entity-listing digest on every sample.

| In-memory context path | Median | Range |
| --- | ---: | ---: |
| Full parsed revision | 471.2 ms | 269.8–501.4 ms |
| Overview facts with structural checks | 217.2 ms | 179.0–419.7 ms |

A separate seven-per-arm experiment deferring immutable map hashes moved the median from 473.5 to 454.6 ms, with overlapping ranges and equal listing digests. Prioritize the overview-specific read over a global map-hashing change. This is an in-process prototype using a fixture that fell back to the canonical decoder. It does not exercise PostgreSQL revision verification, many-source provenance, relationship or alias-heavy revisions, or changes to binding and ownership while a response is in flight. No runtime path changed.

The next Core slice should expose a read-only, exact-revision overview input that reuses the existing verified revision decoder and structural checks. Keep it separate from the full parsed cache so existing Graph inspection, search, authoring, and citation readers still receive their indexes and digests. Before adopting it in Buddy, check exact projection parity for both native schemas with aliases and relationships, diverse admitted source records, withdrawn or invisible evidence, and corrupt rows or changed bindings. Then compare the PostgreSQL path and signed-in first paint against the existing trace. [Core's prebuilt index draft](https://github.com/Drakosfire/DungeonMind/pull/278) remains relevant background and has a different scope.

### Production facts-only Graph overview

[Core's verified overview reader](https://github.com/Drakosfire/DungeonMind/pull/334) and [Buddy adoption](https://github.com/Drakosfire/DungeonMindBuddy/pull/6481) shipped in [production](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48716611552). Overview startup now builds the complete listing from verified immutable facts. It skips structural and search index construction for this read. The request still verifies the exact revision, reads current source authority, evaluates admission, and checks World access and binding before disclosing the result. Search and detail workflows retain their existing indexed readers where required.

The signed-in Elderwyld projection contained 3,012 objects. All timings deferred background warming. The cold comparison is one observed parsed-cache miss per release, timed after activation. Browser timings are from navigation to the first overview paint opportunity.

| Sample | Revision fetch and verification | Parsed materialization | Entity listing | Overview paint opportunity |
| --- | ---: | ---: | ---: | ---: |
| Prior release, first cold desktop read | 1,753 ms | 2,459 ms | 455 ms | 8,193 ms |
| Facts-only release, first cold desktop read | 1,279 ms | 880 ms | 468 ms | 5,505 ms |
| Facts-only release, desktop reload | 586 ms | Cache hit | 745 ms | 5,543 ms |
| Facts-only release, 390 × 844 reload | 351 ms | Cache hit | 401 ms | 2,631 ms |

Two immediate pre-release desktop reloads of the indexed version reached overview paint in 3,050 and 4,584 ms. The single post-release desktop reload was slower than both. The cold trace showed 64% less materialization time, while differences in server load and revision-read time prevent attributing the entire paint difference to this change. The phone projection still transferred 728,285 B. At 390 × 844, Find located Bonogo and Enter opened his node details. Switching to Sizzek replaced the World graph, Back restored Elderwyld, and Home → Graph returned to the same World on desktop.

The implemented paths also matched exactly on a local synthetic fixture with 3,000 objects, 6,000 assertions and two evidence spans from one source. Seven alternating cold samples per arm measured context, entity listing, and projection together at 547 ms median indexed and 448 ms facts-only. Core's disposable PostgreSQL tests reopened source authority on an overview cache hit and denied a changed primary fingerprint. Both schema forms and admission denials passed focused parity checks. The next cold-start bottleneck in the deployed sample was the 1.28 s verified revision fetch; keep that verification intact while testing any further reduction.

### Current Home and Ingest startup costs

On the facts-only Graph release, signed-in Elderwyld reloads used a primed browser asset cache. Each surface was checked at 1280 px and 390 × 844. The shortcut was invoked immediately after the named control was visible. The observation includes browser automation time. Transfer excludes the 1,413 B HTML document.

| Surface and ready control | Desktop | Phone | Completed entries | Resource transfer |
| --- | ---: | ---: | ---: | ---: |
| Home, Continue Elderwyld | 503 ms | 600 ms | 12 | 936 B |
| Ingest, recap textbox | 1,121 ms | 1,029 ms | 72 | 1,480 B |

Home completed the signed-in session and exact World lookup before Continue was visible. All other sampled resources were served from the browser cache. Ingest completed those two reads plus one 544 B Plan view request. That request took 596 ms on desktop and 477 ms on phone and finished shortly before the textbox became visible. Keyboard activation of Paste recap focused the field on the phone. Switching to Sizzek displayed its World-specific Open Build entry, and Back restored Elderwyld's recap field.

The measured Plan view read gates the ordinary Ingest entry even though the route already uses the verified World to choose between the established Elderwyld recap workflow and the other-World Build entry. It supplies campaign/session details for agent context and exact-review routes. Prioritize isolating that request from ordinary entry, preserving exact extraction-run verification and avoiding any invented campaign context for other Worlds. The timings above measure the current path; they do not estimate the result of that change.

### Production Graph head and revision connection reuse

[Core's combined read](https://github.com/Drakosfire/DungeonMind/pull/335) and [Buddy adoption](https://github.com/Drakosfire/DungeonMindBuddy/pull/6483) shipped in [deployment attempt 2](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48719172330/attempts/2). The current overview opens one PostgreSQL connection for the head and its exact revision. It retains the exact primary-row verification and a fresh source view. The disposable PostgreSQL test observed one connection for head and revision acquisition, and exercised historical pins, withdrawal after a cache hit, and primary row corruption.

| Signed-in Elderwyld sample with warming deferred | Old head and revision phases combined | New binding and combined revision phases | Old overview paint opportunity | New overview paint opportunity |
| --- | ---: | ---: | ---: | ---: |
| First observed desktop entry after release | 1,423 ms | 1,706 ms | 5,505 ms | 6,359 ms |
| Desktop reload | 713 ms | 641 ms | 5,543 ms | 5,519 ms |
| 390 × 844 reload | 386 ms | 877 ms | 2,631 ms | 5,881 ms |

The totals combine corresponding phases because the new diagnostic reports binding separately and counts head selection in the Core revision read. One connection setup was removed. These samples do not establish a production latency improvement. The phone rendered the overview, switching to Sizzek displayed its Graph, Back restored Elderwyld, and Home → Graph returned to the same World. A disposable loopback PostgreSQL probe on a 3.2 MB synthetic revision measured 8.6 ms for fetching text, 15.9 ms for decoding, 7.3 ms for the existing depth walk, and 15.3 ms for computing the canonical payload digest. These are phase medians from the synthetic probe and cannot apportion production wait. A server-side raw-text digest took about 8.1 ms on that fixture, close to fetching the full text locally. Keep the existing full-row proof until a production-shaped measurement demonstrates a benefit worth changing that mechanism.

### Production Prep to Graph warming

Used the two shipped Graph timing modes on the same exact, signed-in Elderwyld Plan. Each sample used a fresh document in a browser with assets cached. Prep readiness means the authored Plan heading was visible and the Plan document picker accepted the timing shortcut. Graph readiness means Compact overview was visible after activating Graph. The phone measurement includes opening the collapsed navigation. There were two observations per arm at each reported width.

| Viewport and startup mode | Prep ready (ms) | Graph navigation (ms) |
| --- | ---: | ---: |
| 1280 px, warm | 2,769 / 2,428 | 2,256 / 2,241 |
| 1280 px, deferred | 1,084 / 3,190 | 2,037 / 3,989 |
| 390 px, warm | 1,025 / 2,847 | 1,538 / 2,321 |
| 390 px, deferred | 2,475 / 2,739 | 4,364 / 4,176 |

Desktop readiness snapshots showed 25,612–29,855 transferred resource bytes in both arms. At 390 px all four snapshots showed 29,855 bytes and 89 completed resource entries, including the exact Plan and picker reads. All measured desktop warm opens dispatched the native projection before Graph navigation. Deferred desktop opens dispatched it on navigation. A separate signed-in 390 px warm open had 29,855 B and 89 entries at Prep readiness, rising to 758,140 B and 90 entries after idle. The extra 728,285 B was the projection, which started before readiness and finished afterward.

Keep Prep warming under the current policy. It helped both observed phone transitions into Graph, with no consistent advantage for deferring it at Prep readiness. Desktop results varied. The cost of the background transfer remains material for a visit that stays in Prep. Revisit if usage or a controlled constrained-network comparison shows that cost outweighs the Graph navigation benefit.

### Current Graph and Statblock returns

On the [serving release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48819058275), keyboard navigation from the exact saved Sewer Meat Creature to Graph started one projection request. Browser Back at 390 px restored the exact heading and Open creature review in 2,851 ms with one 48,524 B revision transfer and no new projection dispatch. There were two completed resource entries through the ready observation.

In the same World and browser, Graph → Home → Graph reached Compact overview in 1,851 ms at 390 px and 1,846 ms at 1280 px. Each observation had two completed resource entries, and each Graph return started and transferred one new 728,285 B projection. Both samples used already-loaded browser modules and measured one return per width. Source inspection shows why the projection is requested again: Home renders outside LocalWorkspace, which owns the account- and World-keyed WarmWorldGraphProvider. Leaving that workspace drops the in-memory projection client.

Keep the fresh admission across Home. The compact explorer endpoint regression shows why a revision-keyed cache would be incorrect. Two identical authorized reads returned identical bytes. After source withdrawal, the next authorized read withheld the seeded name while keeping the same graph revision and graph digest. The compact payload changed even though both potential cache keys stayed fixed.

Conditional transport uses a validator over the freshly admitted compact response, after the existing World access and binding checks. Focused response tests received a zero-body match when the bytes were identical, a full replacement after source withdrawal, and a denial after access changed. The application check exercised a same-World Home return and a fresh projection after an account change. The matching response omits the projection body while retaining the fresh source read. That approach still pays for server projection construction. Measure validation overhead and actual transferred bytes before considering an earlier proof, which would also have to bind current source admission, World, account access, and representation. Keep any retained response in memory under the verified account and World, and keep Graph code out of Home's initial bundle.

### Production conditional Graph return

The [replacement App cutover](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48834494051) activated the release containing conditional Graph reuse. A signed-in fresh Elderwyld Graph read still transferred 728,285 B, including a 727,985 B response body. After Graph → Home → Graph, the same World reached Compact overview with one fresh request, zero projection body bytes, and 300 B transferred for its confirmation.

| CSS width | Earlier return | Deployed return | Projection transfer before → after |
| --- | ---: | ---: | ---: |
| Desktop, 1200 px deployed | 1,846 ms at 1280 px | 3,738 ms | 728,285 → 300 B |
| 390 px | 1,851 ms | 4,197 ms | 728,285 → 300 B |

The transfer saving was 727,985 B (99.96%). Each row is a single observation across release and server conditions. The fresh admission still took 3,210 ms for the desktop confirmation and 3,672 ms for the 390 px confirmation, and these samples establish no latency speedup. Switching to Sizzek showed its own small Graph. Back to Elderwyld fetched the full projection once, and the subsequent same-World phone return again transferred only the confirmation.

### Production conditional Graph return stage timings

A later signed-in trace on the same serving release used the same Elderwyld Graph. The fresh projection transferred 728,285 B and took 216 ms from response headers to decoded body. The three Home → Graph returns each transferred 300 B with an empty body. Use the request-relative timestamps below, since the initial page was inspected after its overview had already appeared.

| Observation | Request to headers | Server route | Core context + entity listing | Projection | Browser validation after decode | Validation to frame |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fresh desktop | 1,282 ms | 1,119 ms | 775 ms | 119 ms | 8 ms | 378 ms |
| 1200 px return | 1,525 ms | 1,034 ms | 786 ms | 85 ms | 5 ms | 365 ms |
| 488 px return | 3,274 ms | 2,595 ms | 1,813 ms | 298 ms | 6 ms | 402 ms |
| 390 px return | 1,289 ms | 1,102 ms | 852 ms | 89 ms | 5 ms | 418 ms |

Ready snapshots on the three returns were 2,028, 3,802 and 1,825 ms respectively. The browser trace does not isolate server serialization and hashing from other time outside the measured route. Core context and entity listing were the largest observed server costs. Preserve fresh source admission and compare its work before investing in more response encoding or renderer changes. The phone and desktop results varied across runs, so the transfer savings remain the repeatable outcome.

### Graph admission connection-cost probe

The pinned Core path opens a connection for the verified head and revision together, then opens the source epoch and batch provenance on separate connections. The existing Core transport supports reusing a read-only connection while preserving separate transactions. Its ordinary transaction method, which these reads use, opens a new connection.

A disposable loopback PostgreSQL 19 probe compared three separate read-only transactions on three connections with three separate read-only transactions on one connection. Each transaction read the same one-row fixture. Across 41 alternating samples per arm after warm-up, the median was 4.98 ms for three connections and 1.76 ms for one. The 90th percentiles were 5.42 and 2.13 ms. Backend identities verified the connection counts. On the reused connection, the next transaction observed an epoch update committed by a separate writer.

This isolates connection setup on loopback. It excludes the production network, exact graph revision verification, and provenance evaluation or fingerprint checks. Keep the three fresh reads for now. Attribute connection acquisition and query or row verification separately on a production-shaped path before changing the Core read scope. A connection-only change would need to preserve historical pins, live withdrawal, and corrupt-row rejection. The probe's isolated database was stopped after the comparison. The opt-in Graph server trace includes `core_db_connect`, the sum of connection acquisition time within the existing Core phases. It is already included in those phase durations. The metric covers only the Core read repository, and leaves SQL execution, row verification and transaction work in the enclosing spans.

### Production Graph connection acquisition

[The opt-in connection metric](https://github.com/Drakosfire/DungeonMindBuddy/pull/6519) shipped in [deployment attempt 2](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48838377192/attempts/2). The signed-in Elderwyld overview worked on fresh entry and Home → Graph at both widths. Returns still transferred 300 B with zero projection body bytes.

| Observed entry | Core connections | Verified revision | Core context | Entity listing | Server route |
| --- | ---: | ---: | ---: | ---: | ---: |
| Fresh at 1200 px | 430 ms | 1,463 ms | 3,505 ms | 524 ms | 4,640 ms |
| Return at 1200 px | 140 ms | 944 ms | 1,039 ms | 531 ms | 2,194 ms |
| Return at 390 px | 467 ms | 1,253 ms | 1,333 ms | 1,376 ms | 4,753 ms |

Connection acquisition is included in the enclosing spans. It was about 6–10% of the server route on these observations. One connection would still need to open, so removing the two additional opens could save less than that sum. The first read also spent 1,971 ms materializing the overview facts. Warm readiness snapshots were 3,648 and 5,897 ms. These are individual measurements, with no runtime optimization between arms. Prioritize separating verified revision SQL and payload handling from candidate evaluation and provenance, before changing the transaction model or the overview renderer.

### Production ordinary Ingest startup

[Removal of the ordinary Plan view read](https://github.com/Drakosfire/DungeonMindBuddy/pull/6485) shipped in the same [production release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48719172330/attempts/2). Signed-in cached reloads through the visible Elderwyld recap field observed 528 ms on desktop and 495 and 671 ms at 390 × 844. The previous observations were 1,121 ms and 1,029 ms respectively. Each new trace completed two API reads and 936 B of resource transfer through the shortcut, down from three reads and 1,480 B. The 544 B Plan view response was absent. Keyboard activation of Paste recap focused the field.

Switching to Sizzek exposed its World-specific Build link while withholding Elderwyld's recap field. Back and a Home → Ingest return restored the Elderwyld field. The signed-in picker had no suitable saved run for a live exact-review open. Focused tests covered exact admission, invalid and foreign links, mismatched Plan World, stale results during navigation, and retry. The production timing sample is small and uses the warmed browser asset cache.


### Production visible Graph transitions

On the [serving release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48845281982), a signed-in browser sampled headings, visible loading status, the Find action, and horizontal overflow roughly every 50 ms. Sampling continued for 650 ms after Find became available. Each return used the same Elderwyld World and kept the browser open between Graph and Home.

| Home → Graph entry | First visible Graph loading status | Find enabled | Projection transfer on return |
| --- | ---: | ---: | ---: |
| First desktop entry at 1280 px | 355 ms | 2,244 ms | Not measured for this entry |
| Desktop return at 1280 px | 53 ms | 2,771 ms | 300 B |
| Narrow return at 390 px | 56 ms | 4,485 ms | 300 B |

The first desktop sample briefly had neither a matching heading nor a visible status. Both returns moved from Home to one Graph loading message and then to the ready Graph. No sampled ready view disappeared or overflowed. The conditional responses took 2,393 and 4,077 ms, respectively, leaving about 375 and 405 ms between response completion and observed Find readiness. That interval includes client work and observation overhead. The single samples support keeping the small confirmation and prioritizing admission time over renderer changes. At 390 px, Enter opened Find, focus landed in the search field, and Enter on Bonogo opened his node details. This observation used keyboard input in a narrow browser viewport.

### Production exact Ingest review

On the [serving release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48842457060/attempts/2), a disposable World named `[TEST] Surface Ingest Exact Review` supplied a saved Build source and a reviewable Worldbuilding extraction. The Build extraction panel opened the run and showed eight proposed changes. The test used the displayed run and exact World identifiers to open Ingest's exact-review URL. It stopped before accepting any changes into the World Graph. The World and source are retained as a labeled fixture for repeatable checks.

| Signed-in reload | First visible assertion control | Assertions | Horizontal overflow |
| --- | ---: | ---: | --- |
| Desktop at 1280 CSS px | 2,009 ms | 8 | None |
| Narrow at 390 CSS px | 1,704 ms | 8 | None |

The desktop resource report through that observation grouped six API responses totaling 13,313 B. It recorded World lookup completing at 380 ms, an overlapping Graph Preview and native Graph pair at 913–980 ms, then a Plan view response from 981 to 1,194 ms and the 8,654 B extraction promotion response from 1,196 to 1,944 ms. The report groups requests by API family. These measurements apply to exact saved review. The ordinary recap entry no longer waits on Plan view.

At 390 px, Enter on Bellweather Observatory moved the evidence heading to that assertion. Switching to Sizzek removed the old assertions and exposed the destination's Open Build link. Back restored all eight assertions. This is one reload per width and one World switch and Back sequence. The most expensive measured stage on the desktop sample was the extraction promotion read. The exact admission still waits for the Plan view before that request starts.


#### Run-only exact Ingest links

A separate signed-in desktop entry used the same saved run with only its extraction run ID in the URL. The browser resolved the World and rendered all eight assertions without horizontal overflow. The resource trace recorded two 2,559 B Graph Preview responses. The first ran from 187 to 477 ms before World lookup. The second ran from 995 to 1,382 ms after World admission. Plan view then took 201 ms and the 8,654 B promotion review took 628 ms. These times are request milestones relative to document navigation from one sample. The Graph Preview label groups endpoints.

Source inspection confirms that selected-World resolution first reads the extraction record to derive the World. Exact Ingest read it again after World admission. The canonical URL guard also parsed the browser’s absolute address as a route path, which prevented recognized run-only links from being rewritten. Normalize the guard input and carry the exact record through that admission handoff. Scope reuse to the canonicalized run and verified World, and require fresh reads after retry or account and access changes. Preserve the existing order for invalid artifact and foreign run claims, which are rejected before reading Plan context. The explicit-World route has a single initial run read and does not benefit from this handoff.

[The one-read handoff](https://github.com/Drakosfire/DungeonMindBuddy/pull/6528) shipped in [production](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48845281982). The signed-in run-only link gained the verified World in place, and all eight assertions appeared at 1280 and 390 CSS px without horizontal overflow. Each trace recorded one 2,559 B extraction record response before World lookup. Neither trace included the second 2,559 B response. Plan view began alongside the native Graph read, and promotion review remained the last required measured response.

| Run-only trace | Second run read before deployment | Run record transfer before → after | Promotion review completion before → after |
| --- | ---: | ---: | ---: |
| Desktop at 1280 CSS px | 387 ms | 5,118 → 2,559 B | 2,216 → 2,205 ms |
| Narrow at 390 CSS px | 1,041 ms | 5,118 → 2,559 B | 4,106 → 1,887 ms |

These are individual measurements on a variable hosted path. A separate deployed 390 px open reached the first assertion in 2,023 ms, versus 4,150 ms in the pre-release phone reload. The repeated result is removal of one request and 2,559 B. Enter selected the observatory evidence. Switching to Sizzek withheld the fixture's assertions, and Back restored all eight. Focused checks confirm that retry and access changes read fresh and that the canonical location and verified record arrive together.

### Production Graph timing across World sizes

An opt-in desktop trace on the [same serving release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48845281982) compared Elderwyld (3,012 loaded objects) with Sizzek (16). The same signed-in tab opened Elderwyld, returned from Home, switched to Sizzek, and returned from its Home. Each row is a single measured request. Values are milliseconds.

| Entry | Headers | Route total | Core context | Verified revision | Entity listing | Projection | Validation to frame |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Elderwyld fresh | 1,333 | 1,153 | 380 | 350 | 473 | 131 | 375 |
| Elderwyld return | 1,348 | 1,173 | 384 | 358 | 508 | 104 | 370 |
| Sizzek after World switch | 1,553 | 1,029 | 178 | 89 | 135 | 1 | 12 |
| Sizzek return | 1,273 | 407 | 57 | 25 | 43 | 1 | 7 |

The verified revision time is included in Core context. Both measured returns decoded their confirmation within 1 ms of receiving headers. Elderwyld Find became usable at 1,740 ms and Sizzek Find at 1,322 ms. These observations identify which stages grew in this comparison. World size, connection conditions, and server load varied together, so the table cannot establish a scaling curve.

The served conditional route builds the full projection and checks its byte size before encoding and hashing the wire representation for comparison. Its reported route total ends before the final encoding and hash. The pinned Core repository also fetches the full current revision payload and envelope as text on proof-cache hits, then compares all source fields. Preserve this proof and live provenance verification. Prioritize separating SQL execution and full-row transfer from proof comparison on the verified revision path, then measure the final encoding and hash independently before selecting a conditional shortcut. The small World exposes substantial latency outside those stages as well.

### Production conditional Graph encoding cost

[Opt-in conditional encoding timing](https://github.com/Drakosfire/DungeonMindBuddy/pull/6532) shipped in [production](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48847472763). The signed-in Elderwyld Graph opened normally and both same-World returns still transferred 300 B. Find remained available without horizontal overflow. Each row is one observed request in the same browser. All values are milliseconds.

| Entry | Conditional encoding and hash | Route total | Core context | Entity listing | Response guard | Find enabled |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fresh desktop at 1280 px | 18 | 2,620 | 1,986 | 353 | 80 | 3,692 |
| Desktop return at 1280 px | 28 | 2,979 | 747 | 1,279 | 416 | 3,695 |
| Narrow return at 390 px | 47 | 4,335 | 1,053 | 1,638 | 916 | 6,151 |

The final wire encoding and hash accounted for roughly 1% of the measured return route. The final guard interval groups compact conversion, binding revalidation, and fresh access checks. The projection's existing size check is in the earlier projection interval. Prioritize verified revision, entity listing, and separation of guard costs before reducing encoding work. Preserve the fresh authority checks and keep the 300 B response on matched returns. The new metric is diagnostic and the earlier route totals excluded this final interval.

### Production final Graph access check

[One redundant hosted access read](https://github.com/Drakosfire/DungeonMindBuddy/pull/6535) was removed from the Graph read route. It still checks the current binding and then rechecks authorization before releasing the response. The focused hosted owner fixture went from nine catalog reads to eight and denied results when ownership changed during the final lookup, including a failed binding lookup. Write routes retain their existing checks.

The [App cutover](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48849111445) was verified first. The Graph candidate was rebuilt with that serving parent and [deployed](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48850665250). The signed-in browser sampled one same-World return per width on the App cutover image and then on the Graph image.

| Elderwyld return | Final response guard before → after | Find enabled before → after | Deployed transfer |
| --- | ---: | ---: | ---: |
| Desktop at 1280 CSS px | 556 → 381 ms | 5,013 → 3,282 ms | 300 B |
| Narrow at 390 CSS px | 537 → 208 ms | 4,936 → 4,423 ms | 300 B |

Both deployed returns rendered without horizontal overflow. The phone World switch showed Sizzek's 16 objects and Back restored Elderwyld's 3,012. The guard interval includes conversion and surviving checks. Server and network conditions varied, so the single before-and-after samples do not isolate a stable latency improvement. The deterministic result is one fewer catalog read in the focused hosted fixture. Focused account-isolation tests also passed for validator retirement, same-World response isolation, and late old-owner World lists. Those tests used simulated account changes.

### Production visible Prep transitions

On the [serving release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48850665250), a signed-in browser observed Approach to Edge — Session Prep and the Journey north card. It sampled visible status, the card heading, and the enabled Plan selector about every 50 ms. Sampling continued for 650 ms after both milestones.

| Entry | First readable card heading | Plan selector enabled and saved status visible | Card heading while loading → settled |
| --- | ---: | ---: | ---: |
| Warm desktop Home → Adventure at 1280 px | 86 ms | 671 ms | y=444 → 310 px |
| Warm narrow Home → Adventure at 390 px | 78 ms | 724 ms | y=698 → 503 px |
| Fresh exact Prep document at 390 px | 819 ms | 1,077 ms | y=660 → 464 px |

The same card heading remained observable through readiness. The loading layout also showed Checking save status, Loading World Plan, and a campaign heading that disappeared at readiness. These samples verify readable content before the picker is usable. The saved status signals the settled reader, so the first appearance alone does not establish that the displayed content was the verified saved snapshot. No sampled layout overflowed horizontally.

On both warm entries, the Plan inventory transferred 4,243 B and the Plan view transferred 561 B. They dispatched together. The 24,115 B document response began as the Plan view finished and completed before saved readiness. The narrow snapshot also recorded a background 300 B Graph confirmation. The remaining visible issue is a roughly 195 px vertical movement on the phone as the workspace settles. Prioritize keeping the card's placement steady across admission while preserving the independent picker and exact snapshot checks.

[The admitted reader change](https://github.com/Drakosfire/DungeonMindBuddy/pull/6543) shipped in [production](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48853451667). The outgoing editor stays mounted and hidden while admission is pending or fails. The loading status and retry remain visible outside it. Focused checks cover draft retention, a rejected exact snapshot, retry, and the new editor becoming visible after admission.

| Signed-in sample | First saved card and usable picker | First observed card position |
| --- | ---: | ---: |
| First desktop Home → Prep in the document | 2,250 ms | y=310 px |
| Warm desktop Home → Prep | 801 ms | y=310 px |
| Warm narrow Home → Prep at 390 px | 655 ms | y=503 px |
| Fresh exact narrow Prep at 390 px | 1,597 ms | y=464 px |
| Back from Sizzek at 390 px | 928 ms | y=464 px |

The saved card appeared only in its settled layout in every sampled entry. The earlier raw editor's roughly 195 px movement was absent from the narrow samples. No sampled layout overflowed. Switching to Sizzek withheld the Elderwyld card, and Back restored it. Both warm samples retained the 4,243 B inventory, 561 B Plan view, and 24,115 B exact document response. The picker request remains independent. Browser timings are individual observations and the change deliberately removes the earlier provisional view, so compare saved readiness rather than time to the previous unverified heading.

### Production Prep context and snapshot overlap

[Parallel initial Prep reads](https://github.com/Drakosfire/DungeonMindBuddy/pull/6546) shipped in [production](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48855057206). On the prior serving image, both warm returns to the remembered Elderwyld Plan started the exact document read 1 ms after Plan view completed. On the deployed image, inventory, context, and one exact snapshot dispatched within 1 ms of each other after entering Prep. The card appeared only after exact admission, in the settled layout, with the picker enabled. No sampled layout overflowed horizontally.

| Remembered Plan return | Plan view → snapshot dispatch before → after | Saved card and picker before → after | Combined inventory, context, and snapshot transfer |
| --- | ---: | ---: | ---: |
| Desktop at 1280 CSS px | 1,103 → 0 ms | 1,968 → 704 ms | 28,919 B |
| Narrow at 390 CSS px | 1,229 → 0 ms | 1,816 → 700 ms | 28,919 B |

The dispatch gap is measured from the start of Plan view. The two pairs show that the serial wait was removed. Server conditions varied, so the samples do not establish a stable improvement to whole navigation. A fresh 390 px exact link still completed one 24,115 B snapshot during World selection and reached the settled card and picker in 1,123 ms. Focused tests exercised concurrent dispatch, held World verification, context-error precedence, and the existing exact-link history path.

### Production standalone Statblock review boundary

A signed-in check opened Sewer Meat Creature from Build's saved Statblocks picker and used its same pinned World, draft, and revision on the standalone reader. The 1280 px and 390 px full-document opens showed a single Opening saved statblock status before the saved heading, stats, and enabled Open creature review control. Neither sample overflowed horizontally or fetched a native Graph projection.

| Viewport | Saved stats and enabled review control | Exact revision read | World lookup |
| --- | ---: | ---: | ---: |
| 1280 CSS px | 1,463 ms | 915 ms / 48,524 B | 149 ms / 548 B |
| 390 CSS px | 1,263 ms | 767 ms / 48,524 B | 112 ms / 548 B |

The exact response finished about 48–50 ms before the ready observation. These two samples continue to support keeping the current renderer. The separate review action has a production failure. At 390 px, Enter on Open creature review attempted the draft read and showed `hosted_world_route_policy_unverified`. The saved stats stayed visible, including 37 hit points. The same action remained available for retry.

The reader has already admitted an exact saved mechanics packet. Its review button then calls the generic `GET /api/live/threat-drafts/{draft_id}`, which lacks a hosted World resolver. The existing native-creature routes use a separate hosted authorization path. Prioritize a World- and exact-revision-scoped review read with server-side owner and draft verification, plus foreign World and stale-revision denial coverage. Keep the reader available if that optional request fails.

[Saved creature review from the exact revision](https://github.com/Drakosfire/DungeonMindBuddy/pull/6550) shipped in [production](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48857249969). The existing authorized revision response now carries the creature draft version used by native preparation. Enter on Open creature review exposed Review creature creation in 13 ms on desktop and 12 ms at 390 CSS px. Both timelines completed one 48,558 B exact mechanics response, up 34 B from the earlier packet, and no second draft request. Neither viewport overflowed or showed the former policy alert. The exact saved heading and its review control appeared at 1,318 ms in the sampled phone entry.

The signed-in check stopped at the review panel. Native prepare still rejects a foreign World or stale draft version before source admission, as confirmed by the focused authority fixture. If the draft changed while the reader was open, reopen the exact revision to refresh the draft version before preparing the review. The local database-backed revision replay case requires an assigned App fixture and did not run here.

### Production Live Control recovery preserves World

[The recovery link correction](https://github.com/Drakosfire/DungeonMindBuddy/pull/6552) shipped in [production](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48858538889). Before the change, Enter on Return to Home from Elderwyld discarded the World query. The deployed route preserves the verified World in its recovery URL.

| Signed-in full-document entry | Recovery link before → after | Keyboard recovery to Home after |
| --- | ---: | ---: |
| Desktop at 1280 CSS px | 474 → 474 ms | 28 ms |
| Narrow at 390 CSS px | 523 → 534 ms | 14 ms |

Both widths showed the hosted recovery page once after sign-in and Buddy loading. The link used the Elderwyld URL and Enter landed on Home with Continue Elderwyld available. The phone's Back action restored the same scoped recovery link. An unscoped entry still offered general Home. Neither width overflowed. The diagnostic logged one 548 B World lookup on each scoped entry and no operator or Graph API read. These are individual browser observations, including control overhead. The change preserves navigation context without adding a request to the recovery route.

### Production Home continuation follows the selected World

[PR #6555](https://github.com/Drakosfire/DungeonMindBuddy/pull/6555) shipped in [deployment 48860078080](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48860078080). Home uses the verified selected World on scoped entry and retains the account's saved continuation on unscoped entry. The fix adds no request. Before the change, switching the Home selector to Sizzek World could leave the Elderwyld continuation visible.

On signed-in production at 1280 and 390 CSS px, selecting Sizzek yielded a Continue link scoped to Sizzek with no Elderwyld action in the settled view. Browser Back restored the exact Elderwyld saved-page link. Enter on that link opened the saved Build document and its content rendered. The sampled fresh entries showed the sign-in check and Buddy loader before the settled Home frame, with no horizontal overflow at either width.

Single browser samples from navigation to visible Continue were 471 ms at 1280 px and 472 ms at 390 px, versus 518 ms and 521 ms before the release. The same-World Build-to-Home return at 390 px was 54 ms versus 56 ms. These samples check for a large regression. They do not establish a speedup or a network-byte delta. Continue stayed at y=416 on desktop and y=255 on fresh narrow entry. Verification used a resized signed-in browser and one account.

## Follow-up roadmap for same-World Graph return latency

**Outcome.** Make an unchanged Home → Graph return usable without repeating expensive work over the World's entities. Keep the full overview correct on fresh entry and after changes. Use navigation to enabled Find as the user-facing measure. Elderwyld's matched return already transfers 300 B. Entity listing took 1.28–1.64 s in the [encoding traces](#production-conditional-graph-encoding-cost), while [other traces](#production-graph-connection-acquisition) sometimes put verified revision work first. Those observations establish a target for investigation, not a promised latency saving.

Deliver serially. Buddy owns the projection, access checks, browser reuse and live verification. If a new storage guarantee is necessary, agree its semantics with the Core owner through DungeonOverMind before depending on it.

1. **Establish what makes the overview current.** Trace one retained validator from the browser through the Graph route, pinned read, entity listing and final binding check. Inventory every input that can change visible output or eligibility, including account and role, World and binding generation, verified revision and integrity, source epoch, live provenance and withdrawal, presentation profile, and representation version. For each, identify the authoritative read, writer or invalidator, and races between comparison and response. Check historical pins and multiple workers. Record which inputs already have a cheap, trustworthy freshness signal. Reuse existing trace spans. Add a focused probe only if it would decide between two designs, for example to split full-row transfer from proof comparison. Capture a baseline on the serving revision before implementation.
2. **Select the smallest correct design.** Prototype against a disposable copy or representative fixture. On an initial full read, associate the exact wire validator with the verified inputs that produced it. On return, test whether fresh proof plus current authorization can recognize that representation before listing. Prefer existing bounded, scope-aware storage if suitable. A cold worker, restart, eviction, mismatch or version change should take the ordinary full-read path. A denied or unverifiable read must preserve the existing error behavior. Compare the prototype with the existing full projection as the oracle, including revision change, same-revision provenance withdrawal, binding replacement, account switch and changes during a read. Select this path only if it skips the scan and costs less than listing. If proof requires enumerating entities, profile the listing once at representative size, distinguishing candidate enumeration, assertion filtering and provenance work. Optimize the dominant operation at its owner, preserving the same oracle. Record the choice and evidence before implementing either path.
3. **Ship one independently revertible optimization.** The implementation PR depends on the design decision. Keep the response contract and normal browser entry points. For an early match, assert zero listing calls and zero projection builds. On a miss, assert one full calculation and that its body and validator match the reference path. Test unchanged, changed, revoked, corrupt and concurrently rebound inputs, including reuse after restart or deployment. For a listing optimization, assert equivalent output and a reduced measured operation count instead. Keep regression tests beside the owning code. Use independent exact-head review and the ordinary deployment path.
4. **Verify savings and close.** Use the same signed-in account, Elderwyld overview, Home → Graph action and cached-asset conditions before and after. Start with five matched returns at desktop and five at narrow width per release. Record median and range for Find readiness, server route, verified revision, entity listing and transfer. Capture cold entry and a World switch/Back as controls. Use an owned mutable fixture for changed-revision validation. Proposed release target for the early-match design is zero listing/build calls, a 300 B matched confirmation under the existing measurement setup, and at least 20% lower median time to Find at both widths. For the fallback, keep the same usability target and report the reduced listing cost. If variance obscures the result, repeat paired observations before claiming improvement. If server work falls but Find still misses the target, follow the largest remaining measured interval. Leave the result open until explained.

**Lasting regression coverage.** Gate deterministic call counts, stale-result rejection and full-response equivalence in focused tests. Keep wall-clock measurements in the release evidence with the release IDs, World size and viewport. Reuse the opt-in server spans for future regressions. Broaden work to connection setup, encoding or drawing only if a new trace puts it on the critical path as the dominant remaining cost.

### Production unchanged return before entity listing

[PR #6561](https://github.com/Drakosfire/DungeonMindBuddy/pull/6561) shipped in [activation attempt 2](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48866126811/attempts/2). The first SSH connection timed out before staging. The serving receipt matched the reviewed merge. An unchanged compact return rechecks the verified revision, projection inputs and live provenance for the original source IDs, then checks the binding and current access. A cold worker or missing proof runs the full listing. Nine focused checks included changed output after source withdrawal at the same revision, reuse of the replacement response, malformed provenance and owner revocation during the final binding lookup.

Signed-in Elderwyld Home → Graph measurements used the same browser workflow on both releases. The clock started before opening navigation if necessary and stopped when Find for 3,012 objects was visible and enabled. Each row contains five returns. Phone measurements used a resized browser viewport.

| CSS width | Baseline median (range), ms | Deployed median (range), ms | Median change |
| --- | ---: | ---: | ---: |
| 1280 | 5,150 (1,983–5,264) | 3,813 (1,674–4,092) | 26% faster |
| 390 | 5,584 (2,052–6,027) | 5,985 (4,913–6,974) | 7% slower |
| 390, repeat after World switch and Back | same baseline | 3,336 (1,252–6,319) | 40% faster |

All fifteen measured deployed returns took the verified reuse path and skipped entity listing and projection. Fresh entry performed both. A separate deployed resource trace confirmed a 300 B response with zero body bytes. The World switch showed Sizzek's 16 objects and Back restored Elderwyld's 3,012. The changed-source oracle used a disposable fixture.

Desktop met the proposed 20% target. The two narrow series straddled the threshold. In the first phone series the median Core context rose from 903 to 1,622 ms and median live provenance from 313 to 891 ms. Median server route rose from 3,902 to 4,096 ms despite removal of the listing. On the repeat the median server route was 2,246 ms. The deterministic gain is removal of the scan on every verified return. The samples do not establish a repeatable 20% phone speedup. Fresh revision verification is the largest remaining median Core context component on both deployed phone series. A further investigation should separate its storage read, row verification and connection wait before choosing a change.
