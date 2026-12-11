# Surface overhaul

Keep one lightweight navigation shell and load each surface with the verified data it needs for its first useful action. Preserve ordinary history, World isolation, draft recovery, Run’s reading layout, Build’s desktop reader, and Combat’s populated phone cards.

## Delivery order

1. **Build resume.** Eliminate the second admission and editor mount when opening the remembered page. Keep the reader frame visible and reserve starter content for a new page. Baseline for Home → Build is 2.89–3.03 s. Check exact links, Back, World switches and draft recovery.
2. **Shared loading.** Start route code alongside workspace code and retain loaded component types across visits. Keep heavy tools route-specific. Verify warm entry, retry, and initial Home JavaScript.
3. **Run admission.** Trace each read through validation and first card paint. Overlap independent manifest and revision reads after verifying the run. Direct entry took 3.96–5.19 s, with 2.49–3.31 s in admission. Preserve revision integrity and Prep-to-Run continuity.
4. **Graph cold entry.** Measure projection delivery separately from first draw and measure the cost of warming Graph from another surface. The direct overview took 3.14 s and the warm path 0.73–0.86 s. Use the result to choose between projection, scheduling and renderer changes.
5. **Narrow layouts.** Agree on shared navigation placement and defaults, then streamline Build and Prep toolbars and prioritize Graph’s canvas. Verify keyboard order and primary actions at actual wrap points.
6. **Targeted changes.** Let Prep inventory load independently of a known card. Measure Combat chooser growth before minimizing its payload. Move Ingest’s recap and Home’s Continue action higher on phones. Give Statblock and Live Control useful hosted recovery states.

The Build change and roadmap are independently reviewable. Run and Graph investigation can proceed independently of shared loading. Land shared navigation before surface-specific responsive follow-ups.

## Evidence

For Graph startup, open the initial Buddy URL with `graphTiming=warm` or
`graphTiming=deferred` and keep the tab visible while timing. The deferred
comparison postpones the background projection until the Graph surface
requests it. Both modes log relative milliseconds for authenticated request start,
response headers, body decoding, snapshot validation and the first overview
frame opportunity. Compare signed-in Build and Run readiness under both
modes, then enter Graph in the same World. Use a fresh document for each
variant. Ordinary navigation uses the existing warming policy.

Record click to readable content, click to first usable action, blocking request count and bytes, and visible content replacements. Compare fresh entry, warm same-World navigation, and a World switch. Standalone request timings include browser navigation overhead. Use paired request and render traces to attribute remaining time.

### Production startup evidence

- [Build resume fix](https://github.com/Drakosfire/DungeonMindBuddy/pull/6372). Five signed-in returns to Tower Salvage Exchange showed one saved editor appearance, no starter editor, and no repeated verification. Time to readable content was 1.32–1.87 s with a 1.78 s median. The original two runs took 2.89–3.03 s.
- [Shared startup](https://github.com/Drakosfire/DungeonMindBuddy/pull/6383) and [production deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48677667182). Three measured warm Build returns before deployment took 1.30–2.28 s and showed both module-loading messages. Five after deployment took 1.61–2.27 s with a 2.07 s median. None showed either module-loading message. The sample establishes fewer visible transitions. Elapsed times overlapped.
- Fresh signed-in Home showed the Buddy app script in the browser asset inventory. Workspace and Build scripts appeared after opening Build. A warm 390 px return showed one editor for the saved page. Asset inventory establishes presence, while import overlap, request bytes, and first usable action timings still need a paired trace. Prep and Run retain their own mode-specific import boundaries.

### Production Run admission evidence

[Concurrent World Run reads](https://github.com/Drakosfire/DungeonMindBuddy/pull/6390) passed focused tests for overlap, manifest error precedence, and stale World admission. Signed-in reloads of the same Elderwyld Run before and after [deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48679264550) reached the current card in 2.80–3.52 s before and 2.22–2.98 s after. Median time was 3.04 s before and 2.46 s after, about 19% lower. The median visible exact-admission interval fell from 2.39 s to 1.60 s. Each sample had four reloads and used roughly 100 ms DOM sampling. The same current card was visible at 390 px. Browser resource timings were unavailable, so these measurements do not attribute the full difference to the overlapped reads. Request-level timing and a paired first-paint trace remain open.
