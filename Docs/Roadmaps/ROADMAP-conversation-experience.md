# Conversation experience roadmap

**Next milestone.** Stream readable prose in an ordinary signed-in Plan Ask and keep the reader’s place as the saved reply arrives. Build established the shared transcript behavior. Play follows Plan through the same delivery boundary.

The product goals define what counts as success. The experience and architecture guide maps the turn lifecycle and delivery owners. The existing hosted reply issue tracks the streaming work. Graph crawl design and implementation remain with their separate owner. The Plan and Play slices can proceed independently of crawl changes. [Product goals](../Design/GOALS-conversation-experience.md) · [Experience and architecture](../Design/DESIGN-conversation-experience.md) · [Hosted reply issue](https://github.com/Drakosfire/DungeonMindBuddy/issues/3838)

## Shipped and verified

| Work | Evidence and remaining limits |
|---|---|
| **Build prose streaming** | An ordinary signed-in saved-page question showed successive readable updates in Side, Bottom, and Float. The same assistant message settled in place in each dock. In a separate follow-up, the earlier exchange held its position. A streamed pilot reply’s saved citation opened its supporting passage. Focused tests covered both history and terminal arrival orders, disconnect after partial prose, and recovery without an automatic resend. [Build acceptance evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5913) · [Interrupted delivery recovery](https://github.com/Drakosfire/DungeonMindBuddy/pull/5910) |
| **Direct conversation deletion** | One confirmation is available in Recent, Archived, and Trash. Deleting the active conversation clears its pointer. Focused database and route checks proved rollback with an in-flight reply and replay after deferred cleanup. Signed-in production verified the confirmation opened from Recent. The irreversible smoke test on the named empty fixture was left awaiting approval. [Direct deletion and verification](https://github.com/Drakosfire/DungeonMindBuddy/pull/5917) |
| **Build retry feedback** | After saved history verifies neither action is available, Buddy replaces both retry buttons with one status. The current-page Retry stays available when only the original context is unavailable. Focused tests covered rejection from either button. Production Build loaded, while the screenshot’s exact failed turn was not replayed. [Retry repair and verification](https://github.com/Drakosfire/DungeonMindBuddy/pull/5918) |
| **Movable Float** | The conversation header has a visible Move handle with pointer drag, arrow keys, and Home to reset. Signed-in Build verified two-axis drag, keyboard movement, and vertical movement in a narrow dock. [Float acceptance evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5919) |

The three Build dock runs showed a first readable sentence in **8.2–10.6 seconds** and a saved answer in **10.5–13.0 seconds**. These are observations from three runs of the same ordinary saved-page question, one per dock. Some graph-backed pilot turns showed an invalid Graph-context receipt and shifted during reconciliation. Some older conversations also failed before writing because the current reader rejected stored turn data. Keep both cases visible when qualifying recovery on subsequent surfaces. [Browser measurements and caveats](https://github.com/Drakosfire/DungeonMindBuddy/pull/5913) · [Older Build turn compatibility](https://github.com/Drakosfire/DungeonMindBuddy/issues/4001)

## Delivery sequence

Each row is an independently reviewable outcome. Land Plan before Play because both use the shared route and conversation controller. Use Index and hosted guest as complete-only controls. Expanding streaming to those routes remains a separate product decision.

| Slice | Scope and dependency | Exit evidence |
|---|---|---|
| **1. Stream ordinary Plan discussion** | Capture a signed-in Plan baseline, then connect the existing transport, writer eligibility, and transcript for ordered prose. Plan can receive progress today. Its client lacks a prose observer and the server currently enables reply events only for Build. Keep complete-only delivery for response types whose final assembly can reorder segments. | A hosted source-backed Plan Ask shows successive readable updates in the same message before completion. Record first readable prose, terminal receipt, and saved answer separately. Open the final citation, verify reading position, and confirm a proposed edit still requires review. |
| **2. Stream ordinary Play discussion** | After Plan’s shared delivery changes land, capture a signed-in Play baseline and adopt the same contract for eligible run-scoped replies. | Send from an admitted run, read the first useful sentence before completion, and open its final citation. Change surfaces mid-turn and verify the answer settles in its originating conversation and run context. |
| **3. Verify continuity and recovery across routes** | Cover scope and recovery in each adopting PR. After Plan and Play ship, close remaining reproducible cross-surface gaps. Include guest and Index controls, keyboard focus, and assistive-technology announcements. | Check both history and terminal arrival orders, disconnect after partial text, reload before terminal, reopen an older exchange, and send a follow-up. Verify one saved outcome or an accurate recovery state, no silent resend, and no stale preview in another conversation. Retest the graph-backed receipt case when the owning receipt behavior is corrected. |

## Performance work that can run in parallel

For comparable source-backed questions, separate send-to-writer readiness, readiness-to-first-readable-prose, and terminal-to-saved presentation. Correlate browser and server measurements to the same turn. Route pre-writer delays to the owning backend workstream. If prose arrives promptly but stays outside the viewport, investigate transcript placement. If most of the delay is after terminal receipt, inspect history refresh and reconciliation. Re-run the matched question and reopen its citation after a change.

Keep the release revision, focused checks, and observed browser outcome on each implementing PR. Maintain separate evidence for Build, Plan, and Play.
