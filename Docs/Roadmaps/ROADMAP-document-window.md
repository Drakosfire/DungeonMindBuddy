# Open, read and edit a World document from any surface

**Status: Core workflow shipped. Final rehearsal remains open.** Production
verified direct links, cross-surface title search, media inspection, Build
and Plan editing, and stale-save recovery. One paired signed-in desktop
sample met both timing targets. Remaining acceptance includes the complete
uncoached desktop and narrow rehearsal, matched timing evidence and disposition
of superseded reader entry points. [Production rehearsal evidence](#production-rehearsal-evidence) · [Final acceptance](#6-rehearse-the-whole-workflow-and-consolidate-entry-points)

**Delivery objective.** While running Exchange, the GM can open the saved safe directions, read them aloud, correct a line, and return to the same card. They can also find an unattached map by name, inspect a detail, and resume play. Both tasks happen in the current tab. The same document opens the same way wherever the GM encounters it.

This is the execution plan for priority 2 in the [onboarding roadmap](ROADMAP-first-world-onboarding.md#current-delivery-priorities). The milestones below retain the original delivery and acceptance criteria.

## Starting point and first decisions

The [reference parser](../../apps/live-control-ui/src/documentReference/documentReference.ts) already carries World, document, optional revision or digest, and heading. The [surface host](../../apps/live-control-ui/src/documentReference/DocumentReferenceSurfaceHost.tsx) currently enables Build, Plan and Play and depends on a publication from the originating surface. The [reader](../../apps/live-control-ui/src/documentReference/DocumentReferenceProvider.tsx) displays saved content read-only. Start by tracing a real Exchange link through those components. Preserve the existing resolver’s ownership and revision checks. The [Build document controller](../../apps/live-control-ui/src/buildSurface/useBuildWorkspaceDocumentController.ts) is the starting point for tracing the editor’s load, save and recovery behavior.

Before implementing a shared control, settle placement and focus behavior with the GM under the [Buddy design patterns](../Guides/GUIDE-buddy-design-patterns.md#shared-control-placement). Use two desktop frames and one narrow frame showing the same scene: reading a passage, editing it, and returning. Proposed defaults:

- A document title or citation opens directly. A graph node keeps its node action and exposes a clearly named document link when it has a saved source. Spell out whether the link opens the node, the document, or a cited revision.
- A single **Open document** action in the shared workspace toolbar opens title search. Give it an accessible label and a discoverable keyboard shortcut. Check the shortcut against editing, browser and existing Buddy bindings. On Home or a surface with no selected World, use the existing permitted World selection before searching.
- Start closed. On desktop, use one wide dialog with a scrollable document body. On narrow screens, use the full viewport, with Close reachable and the last line accessible above the keyboard. Keep the originating workspace mounted. The window has a title, revision or save status when relevant, and controls for the current task.
- Back retraces navigation inside the window. Close dismisses the entire window. Escape closes the innermost active interaction first. Restore keyboard focus to the invoking link or toolbar button. If that element disappeared, focus the nearest surviving workspace heading or card.

## Production rehearsal evidence

- Signed-in Adventure opened the committed Tower Salvage Exchange page from the
  Session 31 test copy and returned focus to its scene reference with Escape.
- Signed-in Home selected Elderwyld, opened the saved Session 31 Plan by title
  and restored its exact search result on Back.
- Adventure found the unattached `[TEST] Exchange Warehouse Map` Build page
  by title. At 390 px the 768 × 768 saved map loaded, zoomed and panned about
  80 px with an arrow key. Back restored its inspection button. Escape returned
  to the same scene.
- An edit to that disposable Build page committed from Adventure at registry
  revision 3 and was visible when reopened independently in Build.
- The disposable Session 31 Plan saved from the Adventure window at content
  revision 23. A fresh preparation tab independently opened the new text.
  Closing the window returned to the same live scene.
- A second tab saved the mapped Build page while Adventure held a local
  draft. The modal rejected its stale save. The recovery comparison showed
  the saved change at revision 5 and the browser draft based on revision 4.
  Keep draft and return preserved the browser copy.
- The mapped page opened the exact saved Meat Mind statblock inline. Closing
  restored the live scene. The standalone statblock view also opened and
  closed the mapped page without changing its pinned revision.
- Signed-in title-search round trips passed from Home, Build, Adventure
  preparation and live play, Graph, Ingest, Combat and the full statblock
  view. A signed-in Build check confirmed the separately labeled Switch Build
  document and Open document controls on the combined release.
- On deployed revision `13495303b172cb117da7568b6179919eabe36ef1`,
  three fresh signed-in desktop tabs opened the illustrated 517-character
  fixture, then immediately reopened it in the same tab. Passage times in
  milliseconds were 811.5, 885.7 and 1,157.8 on first open (median 885.7),
  and 169.9, 162.6 and 177.0 on reopen (median 169.9). One first open exceeded
  one second. Prior browser HTTP cache was not cleared or measured. Search
  took 1,073.7, 1,280.8 and 1,171.7 ms on the first query, and 361.8, 410.0
  and 366.2 ms on immediate repeat.
- On preload revision `974a92f886ad884e4b19e8fa3e1edf016cd7a3ea`,
  the same three paired desktop samples isolated the delay to the authorized
  read. First opens took 1,120.2, 970.2 and 1,344.1 ms, of which 1,115.0,
  964.9 and 1,338.9 ms elapsed before read completion.
- On revision `4d3bba22052d85d4225a14df3bee5747f884ddf8` after the
  snapshot read stopped opening a second database connection, the same
  517-character illustrated page took 188.1, 214.3 and 178.4 ms in fresh
  signed-in tabs (median 188.1), and 141.6, 163.0 and 164.4 ms on immediate
  reopen (median 163.0). Search ranged from 388.6 to 426.6 ms initially and
  339.3 to 387.8 ms on repeat. The desktop viewport was 1,265 px wide.
  Network conditions were unthrottled, and the browser HTTP cache was not
  cleared or measured. These are app-cache first opens and warm reopens.
- At 390 px, an anonymous Build guest saved a page in its disposable World,
  found it by title, read it with the guest's existing read-only document
  access, and restored focus to Open document with Escape.
- A focused component test rejected saved-page readback after a confirmed
  write and exposed recovery in the same window. The test also keeps the
  draft intact while Save is pending, restores the passage and focus after
  an image error, and retires the inspected image when World access changes.
- Three fresh anonymous Chromium contexts with HTTP caching disabled
  opened the 934-character guest Build fixture in 317.0, 299.2 and 264.3 ms
  (median 299.2). Escape restored focus in each.
- The GM confirmed the deployed workflow was working after opening the
  Session 31 rehearsal. A separate signed-in check on
  `cc600ccc966fa6c084473915f5bc791653795a61` opened the 8,132-character
  Exchange page and observed 228.0 ms to readable content, including
  209.1 ms for the saved-page read. Escape returned focus to the exact
  reference on the same scene. The browser did not expose whether the
  reader bundle came from its HTTP cache.
- On revision `3df7de7cd8c5e2111a2b855c3e3dcc3557fd9a1f`, a disposable
  guest browser used a synthetic map response to delay image metadata,
  fail image delivery and then restore the image on retry. The Inventory
  heading held its vertical position through all four states at 390 px
  (509.5 px) and at 1,280 px (754.375 px). The inspect control stayed in
  place, and Escape returned focus to Open document at both widths.
- On revision `dacf7d39ae7ebd99e7b74e4072aecc54c452e343`, a fresh
  signed-in Adventure tab opened the same 517-character illustrated
  Warehouse Map in 162.7 ms at 1,265 px, including a 157.3 ms uncached
  document read. The exact lazy reader chunk recorded 1,230 transfer bytes
  and 930 encoded body bytes for a request that began during the open,
  establishing a full network transfer. This observation covers the reader
  chunk and the document read. It does not establish cache state for shared
  app dependencies. The immediate warm reopen took 183.2 ms and issued no
  new reader chunk request. One paired sample on the production release
  met both latency targets with no network throttle.

## Delivery order and acceptance

Use one independently reviewable PR per outcome below. Land on main in sequence. Media and editing can proceed independently after the shared reader and navigation contract land. Keep tests with the behavior they prove. Assign the shell and routing work to the shared workspace owner, content rendering to the document and media owners, and writes to the existing editor owners.

### 1. Establish a baseline and ship one direct read

Use the Session 31 test Plan and run. Record actions and elapsed time from the Exchange card to readable safe directions and back, then repeat using the existing second-Build-window workflow. Identify the actual source document and expected passage before timing. Record browser, viewport, serving revision and cache state.

Make the Exchange document link open the saved page directly inside Adventure. Reuse the existing document resolver and body renderer. Keep a single window host and a single document scroll container. Resolve by World and document ID without loading the World catalog for an exact link. A passage link scrolls to its target and briefly highlights it. If the heading moved, open the identified document and report the missing passage. If a pinned revision is unavailable, identify that revision and offer any current version as an explicit choice.

**Exit check.** One activation reveals the actual directions. One Close restores the same card, scroll position, focused link and pending scene edit. The party stays on its current scene. Exercise keyboard-only navigation, a missing document, a stale response after closing, and a denied World.

### 2. Open any accessible World document from each surface

Move the entry point to the shared shell using verified World and account context. Decouple opening a document from the presence of a Build or Adventure publication while preserving invalidation on navigation, sign-out and World changes. Inventory the actual shipped routes at implementation time. Cover Home, Build, Adventure in preparation and live play, Graph, Ingest, Combat and the full statblock view. Exercise guest and local surfaces under their existing access rules.

Use the approved toolbar action to find saved documents by title. Return enough context to tell duplicate names apart. Support keyboard selection, empty results, slow replies and retry. Scope search on the server to the accessible World. Selecting a result replaces search in the same window. Following a document link pushes a window-history entry containing its exact target and reading position. Back restores the previous passage or search query and result focus. Closing from any depth returns directly to the origin.

**Exit check.** From each surface, find an unattached page, open it and close it. Check that a pending Build edit, Adventure card, Graph selection, Ingest review and Combat turn each survive their round trip. Verify an account or World switch clears open content and search results, including late arrivals.

### 3. Make the passage readable within the latency budget

Measure from click or keyboard activation to the moment the **requested text is visible at its final reading position**. Measure search latency separately. A painted dialog frame establishes responsiveness but does not finish either measurement.
Read `data-passage-ms`, `data-passage-read` and `data-passage-chars` from the
rendered document pane after the target text is visible. Compare
`data-passage-read-ms` with the total to separate the authorized read and digest
verification from the remaining body render and positioning time. Read
`data-document-search-ms` from the first complete visible matches. Subtract
`data-search-delay-ms` and the larger of `data-search-build-ms` and
`data-search-plan-ms` to estimate time after both reads until the frame callback.
Each parallel read includes JSON decoding and filtering. Compare with its
optional `data-search-build-server-ms` or `data-search-plan-server-ms` for
hosted Buddy time through response headers. The difference includes transport
and browser work. Measure before pagination. Use a fresh tab with no
reader activation for an uncached sample and reopen the same source immediately
in that tab for the reuse sample. Record bundle and response cache conditions
separately from the observation labels.
For the lazy reader chunk, compare `data-reader-transfer-bytes` with
`data-reader-encoded-bytes`. A full transfer includes the encoded body and
HTTP overhead. An absent sample means there was no observed request for the
chunk during the current opening.

Show the frame immediately. Fetch the body independently of large media and editor code. Reuse already-loaded content under the authenticated account, World, document and revision. Distinguish pinned reads from latest reads. Revalidate latest reads, invalidate after save, and bound retained content. Deduplicate concurrent reads and ignore stale completions if the reader closes or the target changes. Reserve image dimensions so media loading cannot move the passage.

**Initial desktop targets.** Under 200 ms warm and under 1 second cold on a representative illustrated document. Define warm as reopening a previously loaded revision in the same browser session. Define cold as opening with the reader bundle and document cache cold. Record network conditions, document size, sample count, median and slowest observed time for both. Reuse these measurements after media and editing land. If a target is missed, isolate network, parsing, rendering or anchor positioning before choosing an optimization.

### 4. Read maps, images and statblocks in context

Use saved document order, existing media references and the existing statblock renderer. Load media as it becomes relevant. Open a map at a useful initial scale, support pan, zoom and reset, and provide keyboard-operable controls. Keep media inspection in the same window history. Reuse supported statblock interactions and preserve the originating combat state. Give unavailable media an inline recovery action while leaving the surrounding passage readable.

**Exit check.** Find the unattached map by title, zoom to a recognizable detail, return to the same paragraph, inspect a saved statblock and close to the original scene. Repeat at narrow width. Include a large image, a missing asset and a long statblock. Confirm that delayed media does not displace the selected line.

### 5. Edit the saved document and recover interrupted work

Expose **Edit** for writable current documents. Identify the World and document being changed. Reuse each supported document type’s canonical editor, validation and save boundary. Start with a saved Build page, then qualify writable Plan documents before declaring editing complete. Load editor code on demand, preserve the current passage and place the caret near the text being read. Keep the host surface’s unsaved work independent.

A historical citation continues to identify the cited version. Offer **Edit current version** only after the current document and permission resolve. Shared readers and guests retain their existing permissions. Save against the revision opened for editing. On a concurrent edit, keep the GM’s text recoverable, identify the conflict and offer the existing recovery path. Clean or saved documents close immediately. For pending or failed writes, show status and retain a recoverable draft or keep the editor open until the user resolves it. Apply the same rule to Back, nested document links, Escape and navigation away.

**Exit check.** Correct one line of the Exchange source from Adventure. Reopen it independently in Build and verify the correction. Confirm the run’s scene, notes and pending edits survived. Exercise slow save, failed save, concurrent edit from another tab, permission loss, and reopening after interruption. Check a pinned citation still opens its original evidence.

### 6. Rehearse the whole workflow and consolidate entry points

Have a GM perform the two opening tasks without coaching on a signed-in production build. Repeat the baseline with the same document, map and cache conditions. Capture actions, time to readable content, time to return, and any point at which the GM reaches for a second window. Ask which page they believe they edited and where the party is now. Verify both answers against saved state.

**Release acceptance.** Both tasks succeed on desktop and narrow layouts. Linked documents take one activation to open and one to close. Unattached documents are discoverable by title. Save and recovery checks pass, the original workspace survives, and the measured timings meet the agreed targets or the GM explicitly accepts a documented exception. Consolidate superseded reader entry points after their supported actions have replacements. Update the onboarding walkthrough with the actual controls, production revision and outstanding friction.
