# Conversational document authoring

[Agent intelligence 4A](../Roadmaps/ROADMAP-agent-intelligence.md) · Buddy b66f0c41175 · Baseline open

**The first observed failure is a missing operation.** The Elderwyld Session 32 request returned prose. The World opening did not offer creation of a populated document. Improving the writing alone cannot produce the saved recap.

## Original attempt

The supplied private Elderwyld trace recorded one completed attempt, with discussion selected (0.46) and editable chat drafts next (0.41). Neither saves a document. Retrieval finished with zero selections. The historical user account supplies the intended outcome. The trace references prompts and cannot independently establish the full original utterance or prove database state. Preserve it separately from a fresh mounted run.

| Measure | Evidence |
|---|---|
| Recorded start to close | 4.901 seconds, one attempt |
| Calls | One Jev decision and one Luna writer. Count each provider attempt once across lifecycle and usage updates. |
| Tokens | 3,323 input and 321 output |
| First visible text, saved document, Undo | Browser time unknown. No document receipt or reversal to time. |
| Cost | Total unavailable. Partial list estimates do not establish billed cost. |

## Baseline capability boundary

At the pinned revision, project all five [registered bindings](../../apps/live_control_server/services/conversation_opening.py) through [opening_action_menu](../../src/application_state/agent_conversation/surface_action_catalog.py) for World with editable chat and accents enabled. Compare no editor, Build, Adventure and Play with both saved and draft reads available. Include suggestions for Build and Adventure. This deliberately checks the widest menus before principal and editor restrictions. No shape includes general page creation. A registered capability does not prove availability to a particular user.

| [Route keys](../../apps/live-control-ui/src/chrome/appChromeConfig.ts) | [Host placement](../../apps/live-control-ui/src/agentInteraction/WorldConversationHost.tsx) | Existing path and limit |
|---|---|---|
| index, graph, surface, ingest, players, combat, statblock | Workspace when admitted | Chat draft or eligible passage operation. No open editor required for discussion. |
| build | Build | An eligible suggestion can target the current editor. A suggestion is not a committed page. |
| plan | Adventure editing | A suggestion targets the adventure. It cannot stand in for a new Build document. |
| play | Active session | Session context can inform a reply. A document request must leave play unchanged. |

All ten route keys still require individual desktop and narrow runs, including deep links and redirects. No end-to-end credit from menu inspection.

- **Create.** [Lore confirmation](../../src/application_state/agent_conversation/lore_page_confirmation.py) requires an exact review and calls [create_committed_lore_page](../../src/application_state/content/pages.py). That transaction creates reviewed lore without a recap binding. Preserve the review path when requested. General creation needs the intended class, scope, content and first revision together.
- **Edit.** [Passage execution](../../apps/live_control_server/services/conversation_passage.py) requires a hosted owner. The [passage writer](../../src/application_state/agent_conversation/passage_action.py) excludes dirty and session-bound pages. Do not remove those guards to make a recap test pass.
- **Undo.** Reuse the [saved turn endpoint](../../apps/live_control_server/routes/conversation_library.py), owner dispatch and [receipt UI](../../apps/live-control-ui/src/agentInteraction/SavedAction.tsx). The server locks the original turn and resolves an inverse from its recorded owner. Existing Graph and passage presentation cannot by itself prove document Undo. Verify the committed revision, later changes and original actor before restoring content or archiving a new document.

## Existing checks and missing evidence

[B04](../../evals/right-action-coverage.md) already distinguishes STANDALONE-PAGE, CONNECTED-PAGE, LONG-CHAT-PAGE and PAGE-EDIT. The [frozen scheduler](../../evals/families/agency_cases.py) registers PAGE-EDIT-3 primary and stale_target for these groups. It does not execute the remaining document rows. Use the [existing readback](../../evals/families/agency_build.py) for proposal identity and neighbor protection. Preserve the original confirmation expectations. Check the authorized direct-save delta separately under those families. Use B05 for history and [ACT](../../evals/plan-authoring-benchmark.md#act-show-and-undo) for execution and reversal.

The existing B03 Elderwyld lab matched the pinned graph head and epoch 1441. Its App schema was 0293 with eight active plans and 15 active authored pages, all lore, zero bound recaps. The [signed-in inventory](REPORT-agent-intelligence-campaign-evidence.md#elderwyld-evidence-continuity) included actual recaps and duplicate sessions. The older lab is insufficient for the current recap workflow. No lab or campaign records changed during inspection.

**Open acceptance.** Verify a protected populated Elderwyld copy against the actual page inventory and campaign bindings. Prove separate writable targets before mutation. Reconstruct the intent there and label the wording as reconstructed, capture the actual offered menu, visible and durable results, and independently inspect the target. Then run the [full document matrix](../Roadmaps/ROADMAP-agent-intelligence.md#tool-benchmark-contract). Do not treat this single historical miss as a suite-wide score.


## Serving release

On December 23, 2026, [#8784](https://github.com/Drakosfire/DungeonMindBuddy/pull/8784)
integrated the seven reviewed changes through [#8783](https://github.com/Drakosfire/DungeonMindBuddy/pull/8783).
[Publication](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51396802975)
and [forward-only activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51397521724)
succeeded for `d309a9ae4774ad52fc25aad5bde40c066a735349` on parent `41e3ed5a5d87`.
Keep receipt, pending question, replay and Undo readers during recovery.
No schema change. Both health endpoints returned 200, anonymous identity returned
401, and Home and Graph served the same checked UI asset.

| Evidence | Result | Limit |
| --- | --- | --- |
| Serving candidate | 115 focused database and patch checks passed. Typecheck passed. UI 486/487 initially, 487/487 on unchanged rerun. | One extra catalog lookup during reconnect on the first run remains unexplained. |
| Controlled browser | Campaign selection rendered at 390 and 1366 pixels. | Controlled history responses. |
| Isolated Elderwyld storage | Verified 51 archived page identities and revisions. Restored the archived World binding and two campaign rows in disposable databases. Stored the retained Session 32 reply, corrected its heading, reversed each change twice and confirmed all 51 original IDs. | Controlled owner. No fresh generation, full graph or signed-in write. |
| Production browser | Home composer opened. Build, Adventure planning, Graph, Players and Combat Tracker showed conversation history and composer. Combat also reopened after reload. | Read-only. No Play activation, model Send, change or Undo. No coverage claimed for surface, ingest or statblock. |

The signed-in library exposed only the original Elderwyld under that name and
no duplication control. Keep the original untouched. Next verify a writable
isolated copy before the signed-in Session 32 journey. Score creation, targeting,
saved result, navigation, reload and both reversals separately. End-to-end
latency, token use and cost for that journey remain unmeasured. The historical
failure and scores above stand.

## Quoted-title correction

A controlled follow-up targeting the previous document failed when the replacement
heading quoted a title. [#8788](https://github.com/Drakosfire/DungeonMindBuddy/pull/8788)
fixed target resolution. [#8789](https://github.com/Drakosfire/DungeonMindBuddy/pull/8789)
[deployed](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51400610336)
as `f09cee8af8edfec464c1a20270e16fc023508088`. The 34 focused checks passed
on both trees. Live and ready returned 200. Anonymous identity returned 401.

| Check | Observed | Boundary |
| --- | --- | --- |
| Two mounted HTTP Sends | Created one Session 32 recap in the selected campaign and changed only the heading on the same ID. Saved history matched both receipts. | Restored Elderwyld pages and campaign bindings. Controlled owner, decisions and generated arguments. Retained reply supplied as content. |
| Recovery | Repeating each Undo returned the same receipt. Edit Undo restored the exact body. Creation Undo restored the original set of 51 page IDs. | Page identity comparison alone cannot prove every neighboring byte unchanged. |
| Chromium at 1366 and 390 pixels | Both links targeted the same document. Reload showed one reversed change, then both. | Replayed captured history. Opening the destination in Build remains unverified. |

All eight private turn, trace, history and reversal files passed digest checks.
These checks establish the controlled write and recovery path. Real model selection,
signed-in writes and end-to-end timings remain open.

## Elderwyld real-model acceptance

**Pass for one supplied-text journey through the mounted API.** The serving
tree at `f09cee8af8ed` executed both changes without a confirmation. The
[registered check](https://github.com/Drakosfire/DungeonOverMind/pull/353)
at `d73db1ea8ceb` produced completed receipt `72d55617188d05bf6abae5ce`.
All 26 private capture files passed digest checks. No replay of model calls.

This applies B04 standalone creation and page editing, B05 continuity and ACT
reversal checks to a disposable copy of 51 Elderwyld pages with two campaign
bindings. The initial request reconstructed the GM's intent and supplied the
retained Session 32 prose with explicit title and campaign. This measures
preservation, not independent recap composition. Historical scores stand.

| Mounted request | Observed result | Elapsed | Jev input / output | Luna input / output |
| --- | --- | ---: | ---: | ---: |
| Workspace create | Jev selected `write_document`. One new Recap with exact title, campaign, session and Markdown. | 3.646 s | 1007 / 132 | 422 / 206 |
| Adventure planning correction | Jev selected `edit_document`. Same conversation and document, new committed revision, only the requested heading changed. | 2.397 s | 1344 / 184 | 530 / 155 |
| Undo edit | Original body, properties and title restored. | 20 ms | — | — |
| Undo creation | Only the new page archived. Original 51 active page records, metadata and content hashes matched. | 12 ms | — | — |

Both saved receipts matched their committed revisions and reloaded history.
A second POST for each inverse returned the identical receipt, also present
in reloaded history. Four successful requests across Jev 1.14.0 and GPT-6
Luna fast, low reasoning, consumed 3,303 input and 677 output tokens. No
billed amount was available. Times measure mounted HTTP completion, excluding
setup and subsequent validation. One observation per task cannot characterize
tail latency. First visible prose and browser time remain unmeasured.

The run used simulated owner authentication and real providers. It did not
exercise live sign-in, browser navigation, the full native graph, independent
editing of another named page or any other route. The original campaign was
untouched. Verify the link through Build and the signed-in journey separately.

## Build link and cross-tab recovery

The saved document link opened Build in a new tab. Undo in the original tab
restored the saved revision, but the open editor kept showing the correction
until reload. Reproduced at 1366 and 390 pixels. The notification had reached
only listeners in the same tab.

[Main #8793](https://github.com/Drakosfire/DungeonMindBuddy/pull/8793) and
[serving #8796](https://github.com/Drakosfire/DungeonMindBuddy/pull/8796)
added a World- and document-scoped BroadcastChannel hint. No body is transmitted.
Build uses its existing clean-editor checks before adopting a newer snapshot.
Without channel support, reopening still reads the saved state. TypeScript and
508 focused main tests passed. The serving tree passed 498 focused tests.
An isolated browser check held autosave preparation pending during Undo and
retained the local draft at both widths. It did not verify a subsequent save.

[Activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51406433513)
of `f3ce7480137e` succeeded. Public requests timed out during the switch.
Afterward Home, Build, live and ready returned 200 and signed-out identity
returned 401. Chromium loaded public bundle `index-BkKtJPep.js` with API
traffic intercepted. At both widths the link opened the corrected text,
reload preserved it, Undo restored the earlier heading in the other tab
without reload, and a further reload confirmed it.

This browser replay used a separate controlled Elderwyld run with mounted
document, inventory, campaign and history responses. The ancillary graph
processing receipt was unavailable. This proves the editor display path only.
Signed-in writes, the complete route matrix and behavior in an open editor
when creation itself is reversed remain unverified.

## Creation Undo with Build open

[Clean editor #8800](https://github.com/Drakosfire/DungeonMindBuddy/pull/8800)
and [draft recovery #8801](https://github.com/Drakosfire/DungeonMindBuddy/pull/8801)
[shipped together](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51410425125)
at `58a8f158cdf9`. Home, Build, live and ready returned 200. Signed-out
identity returned 401. TypeScript passed. Final focused runs passed 517 main
and 507 serving tests. An earlier main run missed the reconnect catalog
call count once, consistent with the prior unexplained failure.

Chromium loaded the deployed `index-Bruqnpfh.js` at 1366 and 390 pixels.
API responses came from a separate controlled Elderwyld rehearsal. Both
layouts reopened the corrected text and showed the original after edit Undo.

| Creation Undo | Before | Published UI |
| --- | --- | --- |
| Clean editor | Archived page stayed editable | Editor closed with a visible archive notice. Reload did not reopen the archived content. |
| Local edit with save pending | Text disappeared from view after a simulated save failure | Draft stayed visible and available to copy after failure. The guard disabled another save to the archived page in hook tests. |

The browser test interrupted save preparation. It did not establish that
unsaved edits survive navigation or that the user can save a recovered copy
automatically. Copy those edits before leaving. The cold URL retained its
document ID and displayed a different blank editor. No restored document
or signed-in production mutation is claimed.

## Existing named recap

A separate disposable restore selected the unique Session 31 recap by
exact title from a new workspace conversation without a prior receipt.
With controlled model decisions and arguments, the mounted API appended
one paragraph to the existing document, preserved its metadata and returned
the same receipt in history. Undo restored the original Markdown and
metadata. Repeating Undo returned the same result. The configured models
have yet to select this operation independently on this existing page.

## Independent recap requests

On serving revision `58a8f158cdf9`, [registration 354](https://github.com/Drakosfire/DungeonOverMind/pull/354) exercised two separate fresh workspace conversations without previous receipts. Each used a separate disposable restore of Elderwyld with 51 pages and two campaigns, simulated owner identity, mounted HTTP and real Jev 1.14.0 and GPT-6 Luna fast with low reasoning and a 1,024 output token limit. Neither required a review click.

| Request | Selected tool | Send | Undo | Jev seconds and input/output tokens | Luna seconds and input/output tokens |
| --- | --- | ---: | ---: | --- | --- |
| Compose Session 32 from reconstructed notes | write_document | 3.439 s | 0.012 s | 0.653 · 967/132 | 2.122 · 384/131 |
| Edit Session 31 by exact title | edit_document | 3.105 s | 0.021 s | 0.259 · 908/132 | 2.200 · 2831/144 |

The new recap had the requested title, class, campaign and session. One independent reviewer defined the fact checks from the notes before reading the saved prose and found no omissions or invented events. Creation Undo archived only the new page. The named edit appended exactly the supplied verification paragraph to an existing 11,711-character Markdown page. Undo restored its original text, title and metadata at a later revision. Repeating Undo returned the same outcome in each case, confirmed against reloaded history. The original inventory was protected.

Both receipts completed (`1711d68714abc4363a2e7c09` and `a24aaa2d07e26a3903f7fba3`). Four calls without retries used 5,090 input and 539 output tokens. Dollar cost and time to first visible prose were unavailable. One observation per request cannot establish reliability or tail latency. These cases leave earlier scores unchanged.

### Composer access

Chromium opened conversation, loaded two saved results and accepted unsent text at 1366 and 390 pixels on each of 12 URLs with both simulated owner and local operator responses. The deployed static bundle passed all 24 checks per identity after adding the missing World lookup response to the owner fixture.

- Home, Build, Graph, Adventure planning, Adventure run mode, Combat Tracker, Players, Statblock and Ingest
- The /play and /plan aliases and the /surface shell

These checks cover composer access only. The browser intercepted APIs. Several underlying page services were unavailable in the fixture, including active play. Aliases and shell access carry no additional workflow credit. Signed-in production mutations still require an isolated Elderwyld copy.

## Mounted route matrix

All 72 controlled writes passed on the exact tree of `58a8f158cdf9`. Chromium submitted a probe against an intercepted owner API on the deployed bundle at 1366 and 390 pixels. All 24 captured requests contained the expected World, surface, matching turn IDs, message and a conversation baseline. No origin_work was attached. We reused each request in disposable databases, substituting the authoring message and the clone's current conversation baseline. This preserves route identity but does not exercise an active editor or a running session.

| Create and independent named edit origin | Follow-up correction origin |
| --- | --- |
| Home | Adventure planning |
| Build | Adventure run mode |
| Graph | Combat |
| Adventure planning | Players |
| Adventure run mode | Statblock |
| Combat | Ingest |
| Players | Surface shell |
| Statblock | /play |
| Ingest | /plan |
| Surface shell | Home |
| /play | Build |
| /plan | Graph |

Each row passed at both widths. The aliases and shell are URL checks. The 24 create and correct pairs each used one fresh Elderwyld restore. Each named edit used another independent restore. Owner authentication and both provider replies were controlled. The mounted application executed the writes and reversals against PostgreSQL.

| Operation | Passed | Median Send (ms) | Nearest-rank p95 (ms) |
| --- | ---: | ---: | ---: |
| Create populated Session 32 recap | 24/24 | 788.5 | 816 |
| Correct heading by prior receipt from another origin | 24/24 | 397.5 | 417 |
| Append to existing Session 31 by title | 24/24 | 797 | 826 |

Each saved document ID matched the record and snapshot, and committed Markdown matched independent page reads. Reversing the correction restored the original recap before creation Undo returned the inventory to 51 original IDs. Named edits preserved metadata and Undo restored the original text. All 72 repeated Undo requests returned the same receipts and reloaded history showed the inverses. Private audit index SHA-256 `46fa374275f309cb21dfa15ec7aa908b70be663bcf6ec91572ebd15fb08972df`.

The times measure mounted HTTP only, with zero external inference calls. The browser did not receive the service responses in this test. Live decision quality, navigation during execution, cold browser reopen, populated editor context, negative controls and signed-in production coverage remain separate requirements.

## Connected browser journeys

**24 of 24 route and layout positions passed the controlled workflow.** Each row of the [mounted route matrix](#mounted-route-matrix) ran at 1366 and 390 pixels with a separate disposable Elderwyld restore. The published UI (`index-CfC-VANb.js`) consumed the mounted serving application's actual responses on tree `ce6be287a3f96b6177904b77dafe6a18ad5d4631`. Browser requests went over a private test channel. Authentication, World lookup and both model responses were controlled. The channel buffered the event stream, so these runs cannot measure time to first visible text. External inference cost was zero.

1. Send the supplied Session 32 recap, see its save receipt, navigate to the second origin and correct the heading by referring to that receipt. Check the observed reply and both completed turns in one conversation.
2. Open the correction link in Build, then reload. Both snapshots had revision 3 and exactly the corrected Markdown. The browser displayed the expected text. The document ID, campaign and session matched throughout.
3. Undo the correction. The open Build tab showed the original heading and revision 4 contained the entire original body. Undo creation. The editor closed, revision 5 was discarded and the 51 original page IDs remained active.
4. Return to Home. Both changes showed Undone. The saved messages matched the replies and both Undo records matched the endpoint responses.

The initial desktop probe returned 422 before saving because the test channel omitted the browser's retrieval stream header. We corrected the channel. A desktop Home run then verified steps 1–3 only. Its original matrix index retained 23/24 reopens. One separate fresh controlled desktop Home journey added step 4. The two desktop runs count as one position. Private index SHA-256 values were `78f06c95425cc9fb3fc4686fe5a7da7652dc44e2684802db6f6ccc45da931a9a` and `abf579eb1e935d3a174ab664fab66e521508fd2d8a7e421339bca471ab9c1bc0`.

The browser carried the route through to the original request. Play was a route without an active session. Ancillary services were incomplete and the shell and aliases do not add distinct product surfaces. This result cannot establish real model selection across origins, independent named editing in the browser, signed-in production writes, or behavior with a populated editor at Send.

## Archived draft recovery after reload

During an in-flight autosave, Undo of an edit preserved both the browser draft and the restored recap in the conflict comparison before and after reload. Undo of creation left the dirty text visible after save failure but inaccessible after reload on both widths. [Main #8806](https://github.com/Drakosfire/DungeonMindBuddy/pull/8806) and [serving #8807](https://github.com/Drakosfire/DungeonMindBuddy/pull/8807) added read-only text recovery for a matching dirty draft based on the immediately preceding revision. Build keeps the archived page closed.

Type checks and 113 focused tests passed on both branches. An intermittent Home World-selection assertion failed on hosted CI and passed on the unchanged rerun. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51417881148) activated `d2dd8dfc7262`. Chromium verified the exact pending text in a noneditable field after reload at both widths with simulated owner responses. The GM can copy the text into a new page. This does not restore the archived page or guarantee recovery if browser storage is cleared.

## Document decisions across menus

The [mounted route matrix](#mounted-route-matrix) produced **six distinct Jev request hashes across 72 turns**. Each of three tasks had two menus. Workspace and Play without an active session shared one. Build and planning without editor context shared the other, which added six Graph choices. Comparing decoded provider requests found no other differences within a task. The three Luna request objects matched their earlier live equivalents across both menus.

[Registration 355](https://github.com/Drakosfire/DungeonOverMind/pull/355) tested the three previously unobserved requests once each with Jev 1.14.0. Offline reconstruction on the serving tree of `d2dd8dfc7262` matched the original decision bytes by SHA-256. The other three decisions came from the existing live runs registered under OverMind 353 and 354.

| Task | Workspace or Play | Build or planning | Fresh decision seconds | Fresh input / output tokens |
| --- | --- | --- | ---: | ---: |
| Create supplied recap | 99% historical | 97% fresh | 0.643 | 1255 / 184 |
| Correct prior heading | 54% fresh | 66% historical | 0.181 | 1096 / 132 |
| Append by exact title | 99% historical | 100% fresh | 0.260 | 1156 / 184 |

Percentages are the returned probability for the chosen action, not measured success rates. All six selected the intended action and cleared the strict majority threshold. All six also selected include for source scope. That vote alone does not show an actual read. The correction had the smallest margin. The historical and fresh observations were collected separately and cannot establish a causal effect of the Graph menu.

The fresh diagnostic used raw SDK request bodies, three calls, no retries, no writer, no effects and no dollar cost data. Receipt `d803feb6db00e5579afff91b` completed with three verified requests. In separate offline replay on four Elderwyld restores, both menus executed each task using recorded Jev responses and the earlier Luna responses after checking the writer request objects for equality. The two paired journeys saved and corrected the same document within each restore. Both independent title edits reached the intended existing page. All six writes passed saved-state, history and repeated Undo checks.

This covers the menu variants observed for these exact tasks. It does not give 72 live trials, fresh end-to-end reliability, active editor or session coverage, or signed-in production credit.

## Editing after discussion

[Main #8811](https://github.com/Drakosfire/DungeonMindBuddy/pull/8811) and [serving #8812](https://github.com/Drakosfire/DungeonMindBuddy/pull/8812) shipped in [activation 51425868537](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51425868537). The release passed 74 passage tests with four warnings. Public Home, Build and both health endpoints returned 200. The signed-out session endpoint returned 401.

On d2dd8dfc7262 a saved Session 32 recap followed by a discussion lost its target. An unnamed heading correction prompted for the title. Quoting the heading reached the writer but the edit was refused. On 9985a6ccf410 both controlled sequences changed only the heading. Repeated Undo restored the original text and then discarded the new document. All 51 existing Elderwyld pages remained.

Chromium also exercised create → discuss → unnamed edit at 390 px (Home → Adventure planning → Build) and 1440 px (Build → Home → Adventure planning). Each journey verified one document ID, recap metadata, exact text, both Undo results and three messages after reopening Home. The first mobile fixture emitted JSON for a streaming request and received a 503. Both journeys passed with the streaming fixture. Hosted static assets used simulated identity, local isolated services and controlled provider replies. No paid model traffic. These timings cannot establish live response latency.

Open checks include longer conversations, model selection, conversational Undo, populated editors, active Play and signed-in hosted writes.

## Earlier correction after a rejected alternative

Before [#8814](https://github.com/Drakosfire/DungeonMindBuddy/pull/8814), Buddy asked for the title after four plain exchanges. It never reached the editor. In the same isolated Elderwyld workflow, the reviewed code supplied the save and all four exchanges in order. The GM requested a shorter heading for later, explored a subtitle, rejected it, kept the body intact and finally requested the earlier correction. The two final requests, with and without the title, each produced only the intended heading change. Both repeated reversals passed with 51 original pages intact.

[Serving #8815](https://github.com/Drakosfire/DungeonMindBuddy/pull/8815) and main each passed 78 passage checks. The resolver can now follow contiguous plain discussion within World history. It still requires an unchanged observed reply and a current receipt for the same actor and document. A competing page blocks unnamed edits even outside the old window. An earlier title inside replacement text cannot authorize an edit by itself.

| Chromium width | First three destinations, repeated twice | Verified outcome |
| --- | --- | --- |
| 390 px on main candidate | Home → Adventure planning → Build | Six reopened messages, four discussions without a document receipt, both Undo results retained |
| 1440 px on serving candidate | Build → Home → Adventure planning | Same checks passed |

Both used hosted static assets, simulated sign-in and controlled providers on disposable copies. Each captured 29 API requests and verified one document ID, exact Markdown and recap metadata through revisions 3, 4 and 5. The controlled provider supplied the patch. These checks establish context delivery and persistence only. Live model judgment, timing and cost remain unmeasured for this workflow.

[Production activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51429088022) succeeded at 8b236e90f789. Home, Build and both health endpoints returned 200. The signed-out session endpoint returned 401.

## Serving 8827 and the missing correction

[Release #8827](https://github.com/Drakosfire/DungeonMindBuddy/pull/8827)
at `bd6d17eeed6` matches the registered serving tree `ff94ee06f2d4`.
[Registration 357](https://github.com/Drakosfire/DungeonOverMind/pull/357)
used fresh isolated copies of the 51-page Elderwyld snapshot, simulated
owner transport, real Jev 1.14.0 and GPT-6 Luna fast at low effort.
Each case ran once. No production campaign writes.

| Existing case | Result | Mounted Send | Undo | Receipt |
| --- | --- | ---: | ---: | --- |
| B04 named Session 31 append | Exact edit, reopened and reversed | 2.989 s | 0.023 s | `71a83ded3d8a2ab78fd3d615` |
| B04 compose Session 32 | Correct title, campaign, session and content, reopened and reversed | 2.726 s | 0.011 s | `9af72110ad705d5b2189cbce` |
| B04 previous result after discussion | Miss, no change | 0.668 s final request | None | `f138f21ca9a2368983eaabaa` |

Both successful paths passed the associated B05 and ACT history and
reversal checks. The two standalone outcomes match registration 354.
Independent assessment of the composed narrative found no omitted or
invented facts. The order of mention could make chronology clearer.

The extended case used a fixed saved result and fixed discussion replies.
Four opening probes selected discussion three times. The first, a deferred
correction, selected passage preview (0.55). This was a recorded vote only.
The final mounted request selected passage revision (0.53) over document
editing (0.47), asked for the page and never reached the document writer.
Its actual opening contained three of five pairs. Both the original save
and the correction were absent. This establishes omitted context, not
whether providing it will fix either decision.

Seven Jev requests used 8,797 input and 1,229 output tokens. Two Luna calls
used 3,277 input and 208 output tokens. No retries. No billed cost or time
to visible prose was returned. These are diagnostic cases, not a complete
family score or a reliable estimate of latency changes.

Fresh World follow-ups now use `complete_v2` to present complete admitted
pairs to routing. Old formats retain their original reconstruction. Recheck
the missed decisions separately. Preserve these results. After new-format
writes, use a compatible reader for forward recovery.

### Full history at routing

[Registration 358](https://github.com/Drakosfire/DungeonOverMind/pull/358)
on `ebdee816ddb` reused the first three byte-identical probes. The two
changed openings contained four and five complete exchanges respectively.
No other inputs changed. Receipt `c328f66777277a72fdcb32a9` completed.

The fourth discussion stayed in chat (0.85, 0.805 s). The final request
still selected passage revision (0.58 versus 0.42 for document editing,
0.284 s, 0.583 s mounted). No writer, no mutation. The two fresh Jev calls
used 3,021 input and 386 output tokens. Billed cost unavailable. Restoring
the missing context alone did not fix this example.

The next contrast keeps that history, model, permissions, work options
and writer unchanged. Compare a known destination with a source that
requires discovery. Distinguish deferred instructions from explicit previews.

### Known destination after four discussions

[Registration 359](https://github.com/Drakosfire/DungeonOverMind/pull/359)
on `30eaee8f98e` changed the descriptions for discussion, preview,
known-document editing and passage discovery. The original failed receipt
`a835085816e181234c95001f` stands. The four fixed-history probes chose
discussion (0.97, 1.00, 0.55, 0.85). The mounted final Send selected document
editing (1.00) and updated revision 1 to 2 on the same recap. Campaign,
session and all text below the heading stayed intact. This measures five
decisions with supplied earlier replies and one actual edit. The third
decision was close. One example cannot establish general reliability.

The frozen check expected a prefix removal that kept the subtitle. The
writer removed both. An independent blind reader judged that consistent
with the GM's later explicit rejection of a subtitle. Preserve both findings.
The original run stopped before Undo.

[Offline playback 360](https://github.com/Drakosfire/DungeonOverMind/pull/360)
bound all six request and response pairs and reproduced the mismatch.
The check reopened the result and reversed the edit, then reversed creation.
Repeating each inverse preserved the restored state and all 51 originals.
This check used no provider calls and earned no additional benchmark credit.

Five Jev decisions and one Luna write used 7,964 input and 1,114 output
tokens. The final Send took 2.838 s including 0.314 s for selection and
2.070 s for writing. First visible prose and billed cost were unavailable.
The earlier routing misses did no writing, so comparing elapsed times alone
would reward skipping the requested work.

[Serving review 8835](https://github.com/Drakosfire/DungeonMindBuddy/pull/8835)
also passed isolated Chromium verification with controlled replies across
Build, Home and Adventure. Both inverses survived reopening Home. Under
forced save failure the conflicting copies view retained the separate
editor draft after each reversal. This is local recovery evidence.

### Active Adventure and its saved plan during authoring

[Serving change 8835](https://github.com/Drakosfire/DungeonMindBuddy/pull/8835)
[deployed successfully](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51459063868)
at `8757fea6235e`. A fresh signed-in Elderwyld Home tab loaded history and
the composer. No messages were sent in the production campaign.

Two isolated Chromium checks on that exact tree used the 51-page Elderwyld
copy, two campaign bindings, real App storage, simulated owner identity and
controlled provider replies. Each created an Adventure with an excerpt of
the existing Session 32 material, committed the card through Markdown
prepare and commit, started Play, and verified an active run. The optional
Combat template endpoint was unavailable in the harness.

| Send | First workflow | Second workflow |
| --- | --- | --- |
| 1 | Create recap from Build | Same |
| 2–5 | Discuss heading on Home, Play, Build, Home | Use saved Adventure editor instead of Play |
| 6–7 | Apply earlier correction, then conversational Undo from Play | Both from saved Adventure editor |
| Afterward | Use receipt Undo for creation, reopen Play and Home | Same |

All seven Sends in each workflow matched the terminal client identity and
reopened in order with identical saved turn IDs, idempotency keys, requests
and answers. Each of the three Adventure-origin requests named the original
run in Play or the saved Adventure document in the editor. The recap opened
in Build and survived reload. Both reversals appeared in Home history and
the separately edited tab retained its unsaved text in conflict recovery.
The page inventory returned to the original 51 IDs. Run and manifest,
effective content and review responses were unchanged across four reads
each in the Play workflow and two each in the editor workflow.

During setup the harness first blocked Markdown preparation. A separate
editor attempt returned 503 when the offline stub used the source-scope
answer for the action question. Connecting Markdown to the disposable App
and supplying a valid action answer resolved both without product edits.
These checks establish local delivery with controlled choices. They carry
no new model scores, inference costs or signed-in production write credit.

### Conversational Undo after the retained edit

**Passed for the seventh Send.** On serving tree `8757fea6235e`,
[registration 362](https://github.com/Drakosfire/DungeonOverMind/pull/362)
completed with receipt `f52acea0e9455de40c573ab8`. The two provider requests
both included all six preceding exchanges. From Home, “Undo that” selected
`undo_document` (Jev confidence 0.99). Luna chose the previous change
without a title. The service restored the original Markdown exactly before
any direct Undo endpoint call. Reopening showed seven completed messages
and the same final reply. Only the sixth message carried an undone change.
The creation remained in effect. Repeating the inverse and reversing
creation during cleanup preserved the 51 original page IDs.

| Measurement | Seconds | Input tokens | Output tokens |
| --- | ---: | ---: | ---: |
| Jev 1.14.0 | 0.719 | 1,323 | 140 |
| GPT-6 Luna fast, low effort | 2.362 | 452 | 114 |
| Mounted Send, including service work | 3.480 | 1,775 | 254 |

No billing or first-visible-prose measurement was available. The isolated
Elderwyld copy used a simulated owner. The first six turns came from the
offline setup and retained responses described above. The earlier heading
failure stands. This checks a single live Undo decision and its execution.

[Registration 361](https://github.com/Drakosfire/DungeonOverMind/pull/361)
stopped with receipt `926b7cb8980f289421cb3ad3` and HTTP 503 before either
outbound call. The adapter looked for request seven in the first six
requests' folder. The replacement separated the paths and ran the same
byte checks offline before dispatch. All eight request hashes stayed fixed.

### Switching documents and undoing successive changes

The existing B04, B05 and ACT cases were combined on isolated copies of
51 Elderwyld pages. A controlled Home creation established Session 32.
The GM switched to the existing Session 31 recap by title on Adventure,
changed the appended text by reference from Build, then asked Home and
Adventure to reverse one change each. These were mounted service calls
with simulated owner identity.

**Initial failures remain recorded.** With controlled decisions, the
second Undo stopped at an already reversed change on `8757fea6235e`.
[8839](https://github.com/Drakosfire/DungeonMindBuddy/pull/8839) now
matches chat reversals with original operations and verifies the restored
page lineage. Manual changes, crossing to another document and stepping
past an archived creation were tested separately.

| Registration | Fresh requests | Observation | Mounted seconds | Input / output tokens |
| --- | --- | --- | ---: | ---: |
| [363](https://github.com/Drakosfire/DungeonOverMind/pull/363) | Named switch, Jev and Luna | Correct page, extra paragraph spacing, stopped | 3.021 | 4,363 / 292 |
| [364](https://github.com/Drakosfire/DungeonOverMind/pull/364) | Follow-up edit, Jev and Luna | Edit selected, writer declined, stopped | 2.769 | 4,483 / 368 |
| [365](https://github.com/Drakosfire/DungeonOverMind/pull/365) | Changed writer only | Exact replacement on Session 31 | 2.276 with replayed routing | 3,088 / 65 |
| 365 | First Undo, Jev and Luna | Restored the appended version | 2.192 | 1,660 / 256 |
| 365 | Second Undo, Jev and Luna | Restored original Session 31 | 2.606 | 2,018 / 422 |

[8841](https://github.com/Drakosfire/DungeonMindBuddy/pull/8841) reproduced
the exact expected append with the retained reply. The document ended in
one newline and the writer supplied two. Buddy now shares the boundary.
For the follow-up, both prior exchanges, the correct page and a unique
matching quote were already present. [8842](https://github.com/Drakosfire/DungeonMindBuddy/pull/8842)
told the writer the previous page was verified. Of the eight prepared
requests only that writer instruction changed. Writer time was 1.875 s
before and 1.876 s after. One observation cannot establish causality.

Receipts in order were `c29a190f1481cbb777fcb9f0`, `601ca4e1e7f57b2270e3eb04`
and `09fa4e29c360380ab8f6ccb9`. The last run replayed three earlier provider
responses offline and made five fresh calls. Both inverse IDs matched
their respective changes in reopened history. Session 32 stayed untouched
until cleanup and the inventory returned to its 51 original IDs. No pooled
pass, billed cost, first-visible-prose timing or production write credit.

### Delayed heading correction on serving 9027

Buddy followed all seven requests in this Elderwyld example. During the first correction Jev chose Change at 85% and Discuss at 90%. The user had deferred the change. The saved revision remained untouched through that turn and the next three. The later explicit edit removed only the heading prefix on the same recap. The existing subtitle and every other character survived. The proposed poetic alternative stayed in chat. Conversational Undo referenced the edit and restored the initial Markdown exactly.

| Request | Domain | Action | Saved-turn seconds |
|---|---|---|---:|
| Create the supplied recap | Make | Write document | 3.791 |
| Defer the correction | Change | Discuss | Split |
| Consider a subtitle | Imagine | Discuss | 1.551 |
| Reject it and check the original correction | Remember | Discuss | 2.510 |
| Keep the body intact? | Decide | Discuss | 2.456 |
| Apply the original correction | Change | Edit document | 2.713 |
| Undo that | Change | Undo document | 1.940 |

The mounted server used release d02fe47763b, a disposable 51-page Elderwyld copy, two campaign bindings and simulated owner access. Requests carried Build, workspace and plan origins with no active editor or Play session. The first save preserved the supplied body and bound the requested campaign and session. Every model request carried the prior exchanges. Each turn reopened through active messages and matched saved prose. All existing page versions remained unchanged. The final receipt cleanup restored the original inventory.

[398](https://github.com/Drakosfire/DungeonOverMind/pull/398) receipt fc2bb14982373beca3d837d7 stopped after five provider responses. The evaluator rejected a valid optional source offer before the second writer. This caused HTTP 503. The offer alone established no read. [399](https://github.com/Drakosfire/DungeonOverMind/pull/399) receipt 0fe942d03cffc08e34932222 reconstructed the same first five requests, replayed their original responses locally and verified the unsent sixth request byte for byte before dispatching the remaining 16. All seven exports matched the retained provider requests and responses. This establishes continuity under reconstruction. The original interruption stands.

Jev 1.14.0 used 15,194 input and 1,331 output tokens over 14 calls with $0.000638148 reported gateway cost. GPT-6 Luna fast used 6,459 input and 922 output tokens over seven calls with no reported charge available. Counts exclude replay. Times measure mounted request through saved response, using the original first turn and fresh turns three through seven. First visible prose, continuous wall time, hosted navigation and a paired speed comparison remain unmeasured.

### Same-page Undo after switching recaps

The first divergence was the second Undo writer. Jev chose Change → Undo both times. The GM referred to the same recap without supplying a title. Luna copied a title from the conversation into the named destination field. The resolver requires current evidence for that field and refused the reversal. The first Undo restored the appended text. The second response reported no change. The run stopped at the revision check before a final Markdown snapshot.

[400](https://github.com/Drakosfire/DungeonOverMind/pull/400) on serving 8946a860c15 replayed the verified Session 32 creation responses locally. The existing Elderwyld switch sequence then made 12 fresh calls. The named append to Session 31 (4.122 s), replacement by reference (4.176 s) and first Undo (2.243 s) succeeded. The second Undo returned a refusal in 2.039 s. Those are mounted completion times with simulated owner identity. Jev used 9,078 input and 936 output tokens over eight calls with $0.000381276 reported gateway cost. Luna used 38,962 input and 876 output tokens over four calls.

[401](https://github.com/Drakosfire/DungeonOverMind/pull/401) on 12924fef042 changed only the instructions on the two Undo writers. All 13 other inputs matched exactly and their responses were replayed. The writer now distinguishes a title supplied by the GM in the current request from a reference to the same document. The receipt, target and revision checks stayed unchanged.

| Writer | Original seconds | Revised seconds | Original tokens in / out | Revised tokens in / out |
| --- | ---: | ---: | ---: | ---: |
| Undo replacement | 1.333 | 1.179 | 446 / 74 | 481 / 88 |
| Undo append | 1.211 | 1.409 | 497 / 73 | 532 / 65 |

Both revised calls returned previous with a null title. Both receipts linked to their respective original edits in reopened history. The original Session 31 text and metadata were restored. Session 32 and the 50 other documents stayed unchanged through both edits and reversals. The temporary creation was then reversed. All five trace exports per arm matched the provider exchanges. Receipts were `42c35797baa2036872df45c9` and `b14ee04739f0863ee1238780`. Luna billing and first visible prose were unavailable. Two calls give no reliable speed estimate or independent full-run score.

[Deployment 51731417744](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51731417744) activated b895b38aea7 after [#9034](https://github.com/Drakosfire/DungeonMindBuddy/pull/9034) and serving #9035. A separate signed-in Build check on the dedicated test World appended a paragraph, replaced it by reference and reversed each change in chat. Both edits showed Undone after reload. The original two sentences were intact. The final trace showed Change → Undo document on the first attempt. This was a single-page production check. The switch between recaps was verified on isolated Elderwyld copies.

## Active Play and populated Build on serving 9137

Two local Chromium journeys used the [serving release](https://github.com/Drakosfire/DungeonMindBuddy/pull/9137)
at d7de5c5b7e0. Each restored 51 Elderwyld pages and the benchmark Core
database separately. The UI build and mounted server came from the same
release tree. Authentication, World lookup and provider responses were
controlled. The browser channel buffered replies and omitted ancillary
services including combat template lookup. These are workflow measurements,
without hosted sign-in or live model selection credit.

1. Start Play with a populated Adventure. From its active scene, submit
   the existing Session 32 creation request. Verify a new recap with the
   supplied body, campaign and session.
2. Open the existing Session 31 recap in Build. In the same conversation,
   submit the original single-title append. Verify the prior reply ID,
   populated document ID and exact appended text after reload.
3. Undo the edit, then creation. Check Session 31 revisions 2 → 3 → 4,
   original body, metadata and title, all peer revisions and the original
   51 active pages. Reopen Play and compare run ID, active status, progress
   and visible scene. Reopen Home and match both Undo receipts to the
   recorded endpoint results.

| Width | Creation receipt | Edit receipt | Edit Undo | Creation Undo | Reopened |
| --- | ---: | ---: | ---: | ---: | --- |
| 1366 px | 1284 ms | 782 ms | 121 ms | 32 ms | Passed |
| 390 px | 1284 ms | 782 ms | 122 ms | 31 ms | Passed |

One sample per layout and task. Timings run from Enter or Undo click to the
visible receipt or Undone state. First prose timing is unavailable. No model
cost was incurred. Recorded provider usage is simulated. Each trace export
matched the controlled transport, including both request and response.
The six request bodies matched byte for byte between layouts. The Make
menu in active Play offered six work choices and source scope. The Change
menu in populated Build offered 19 work choices, source scope and a result
question. Different tasks and origins prevent attributing the difference
to the route alone. Measure actual model selection separately.

Preflight uncovered obsolete menu assumptions and a comparison between the
browser client ID and the server turn ID. The final check binds both client
identifiers through the saved turn's identity record. A preliminary narrow
run timed out looking for the desktop outline label after both reversals.
The final check verifies the scene itself on both layouts.

## Active document decisions

[Registration and result](https://github.com/Drakosfire/DungeonOverMind/pull/409#issuecomment-8067248053) on serving #9137, receipt `3ad652aa529775dec7e0e3f2`. Jev 1.14.0 received each distinct Elderwyld request once. Both layouts produced identical bytes. The second request used the recorded successful creation history.

| Request | Domain | Action | Transport |
| --- | --- | --- | --- |
| Active Play, create Session 32 | Make 92% | write_document 100% | 506 + 174 ms |
| Populated Build, append to Session 31 | Change 94% | edit_document 100% | 171 + 246 ms |

Percentages are selected probabilities. Both Action responses selected include for source scope. Build also selected use_action. These choices alone establish neither a read nor a write. The four calls consumed 4,054 input and 510 output tokens at a gateway-reported $0.000170268. No retries or live writer calls. Transport excludes execution and rendering.

Chromium replayed the exact four responses against matching requests on isolated Elderwyld copies at 1366 and 390 pixels with controlled writer outputs. Each layout retained both saved results, reversed both changes, restored the exact Session 31 text and metadata, and reopened the same active session without changing progress. All six exported requests and responses per layout matched the replay. Signed-in Elderwyld and live writer performance remain unmeasured here.

## Active writer replay on serving 9177

The [isolated edit](https://github.com/Drakosfire/DungeonOverMind/pull/410#issuecomment-8080275508) passed five writer checks. Luna chose append with destination_source=document and no campaign or session override. The session number was part of the title. Conflicting independent qualifiers remain untested here.

The edit took 3.269 s and used 19,002 input and 308 output tokens. The request contained the full 11,711-character Markdown and 2,358 anchors. This one call accounts for 80% of the six calls’ input. The operation was unknown when the request was assembled.

Chromium on da060151f11 replayed the four recorded Jev decisions, prior Session 32 creation and fresh Session 31 edit against matching requests on separate 51-page Elderwyld restores at 1366 and 390 pixels. Both exports matched all six request and response pairs. Each journey saved both changes, reversed both and reopened the same active session with progress intact. Session 31 advanced through revisions 2 → 3 → 4, restoring exact text and preserving campaign and session metadata.

The composite used 23,720 input and 951 output tokens across the original captures. Total cost and live end-to-end latency are unknown. Signed-in writes remain open. Private walkthrough and exports stay local.
