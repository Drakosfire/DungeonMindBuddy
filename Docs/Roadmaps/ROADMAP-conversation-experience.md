# Conversation experience roadmap

[Automatic conversation recovery](ROADMAP-conversation-recovery.md) owns the follow-up for stale pending notices, execution ownership and composer availability after reconnect. The earlier evidence below covers its original scope.

**Closeout audit, 2026-12-11.** Cross-surface recovery is complete within its
accepted scope. Build and Plan streaming and Build’s one-click clarification have
signed-in witnesses. The remaining work is broader contextual-routing qualification
and the separate source-backed Play streaming witness. [Recovery acceptance](#cross-surface-recovery-acceptance) · [Play streaming acceptance](#play-milestone-acceptance) · [Hosted streaming #3838](https://github.com/Drakosfire/DungeonMindBuddy/issues/3838)

**Current milestone.** Make short follow-ups work in context. Buddy should answer from the exchange, carry a grounded request into research, or ask a focused question with choices the GM can select.

The product goals define what counts as success. The experience and architecture guide maps the turn lifecycle and delivery owners. The existing hosted reply issue tracks the streaming work. Graph crawl design and implementation remain with their separate owner. Play delivery can proceed independently of crawl changes. [Product goals](../Design/GOALS-conversation-experience.md) · [Experience and architecture](../Design/DESIGN-conversation-experience.md) · [Hosted reply issue](https://github.com/Drakosfire/DungeonMindBuddy/issues/3838)

## Stopping point — December 4, 2026

Cross-surface recovery is complete. The live Play transport-drop check and
spoken screen-reader verification were waived. The 54-case baseline, mixed
regression tuning, and paired qualification of the new opening route are recorded. The
signed-in Exchange citation and one-click choice continuation both passed.
The milestone stays open for broader routing and fresh benchmark qualification. [Recovery evidence](#cross-surface-recovery-acceptance) · [Paired qualification](../../evals/jev-clarify-hill-climb.md#paired-qualification-of-the-contextual-opening)

- **Recovery UI.** While uncertain recovery runs, Send and Trace remain accessible. When Buddy has a verified browser recovery copy and the reply outcome is uncertain, the notice now identifies the copy as kept on the device. [Composer and Trace](https://github.com/Drakosfire/DungeonMindBuddy/pull/5948) · [Recovery wording](https://github.com/Drakosfire/DungeonMindBuddy/pull/5966)
- **Reply presentation.** Saved cards fit their content. Send reveals the new turn, and later scrollback is respected. Preview updates combine text that arrives in the same paint interval. Signed-in Build verified an in-viewport preview growing in one card and settling to one saved reply. [Compact cards](https://github.com/Drakosfire/DungeonMindBuddy/pull/5949) · [Send position](https://github.com/Drakosfire/DungeonMindBuddy/pull/5955) · [Stream rendering](https://github.com/Drakosfire/DungeonMindBuddy/pull/5957)
- **Contextual research.** A fresh signed-in Elderwyld Build chat took the exact “Check again” follow-up from the draft-title exchange to played evidence. Buddy returned **Tower Salvage Exchange** and cited Session 30. Clicking the citation opened the recap’s warehouse passage inline. The earlier replay had searched the entire handoff and cited an Edge location page. [Corpus research regression](../../evals/plan-authoring-benchmark.md#build-corpus-research-1) · [Source lookup change](https://github.com/Drakosfire/DungeonMindBuddy/pull/5981) · [Verified release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47480289237)
- **Structured clarification.** Signed-in Build showed two distinct choices. Selecting one continued the same conversation with one saved follow-up and one reply after reload. A focused regression proves a saved question remains recoverable if the response is lost. The paired replay reached the structured-choice route in four of twelve cases that needed it. After the App completion repair deployed, “Go ahead” presented two read-only choices. Selecting the saved-draft option produced one continuation and one answer in the same conversation. Both remained after reload, and the selected choice was disabled. [Choice continuation](https://github.com/Drakosfire/DungeonMindBuddy/pull/5974) · [Saved clarification recovery](https://github.com/Drakosfire/DungeonMindBuddy/pull/5979) · [App completion repair](https://github.com/Drakosfire/DungeonMindBuddy/pull/5988)

## Shipped and verified

| Work | Evidence and remaining limits |
|---|---|
| **Build prose streaming** | An ordinary signed-in saved-page question showed successive readable updates in Side, Bottom, and Float. The same assistant message settled in place in each dock. In a separate follow-up, the earlier exchange held its position. A streamed pilot reply’s saved citation opened its supporting passage. Focused tests covered both history and terminal arrival orders, disconnect after partial prose, and recovery without an automatic resend. [Build acceptance evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5913) · [Interrupted delivery recovery](https://github.com/Drakosfire/DungeonMindBuddy/pull/5910) |
| **Plan prose streaming** | A signed-in Elderwyld Ask showed a complete sentence at **25.98 s** and visible growth in the same message at **26.07 s**. The terminal response arrived at **34.22 s** and one saved answer rendered at **35.48 s**. The first line stayed visible and returned to its original position on save after a brief shift. A separate Ask preserved the older turn’s position, and a saved citation opened the exact supporting recap passage. Focused checks covered both arrival orders, disconnect without resend, switching surfaces, Plan edit review, and complete-only delivery for rules assembly. [Plan delivery](https://github.com/Drakosfire/DungeonMindBuddy/pull/5922) · [Hosted acceptance](https://github.com/Drakosfire/DungeonMindBuddy/pull/5923) · [Production release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47393220103) |
| **Play prose streaming** | Shipped ordered, run-scoped Ask replies in the shared dock. [Play delivery](https://github.com/Drakosfire/DungeonMindBuddy/pull/5926) |
| **Direct conversation deletion** | One confirmation is available in Recent, Archived, and Trash. Deleting the active conversation clears its pointer. Focused database and route checks proved rollback with an in-flight reply and replay after deferred cleanup. Signed-in production verified the confirmation opened from Recent. The irreversible smoke test on the named empty fixture was left awaiting approval. [Direct deletion and verification](https://github.com/Drakosfire/DungeonMindBuddy/pull/5917) |
| **Build retry feedback** | After saved history verifies neither action is available, Buddy replaces both retry buttons with one status. The current-page Retry stays available when only the original context is unavailable. Focused tests covered rejection from either button. Production Build loaded, while the screenshot’s exact failed turn was not replayed. [Retry repair and verification](https://github.com/Drakosfire/DungeonMindBuddy/pull/5918) |
| **Movable Float** | The conversation header has a visible Move handle with pointer drag, arrow keys, and Home to reset. Signed-in Build verified two-axis drag, keyboard movement, and vertical movement in a narrow dock. [Float acceptance evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5919) |

The three Build dock runs showed a first readable sentence in **8.2–10.6 seconds** and a saved answer in **10.5–13.0 seconds**. These are observations from three runs of the same ordinary saved-page question, one per dock. Some graph-backed pilot turns showed an invalid Graph-context receipt and shifted during reconciliation. Some older conversations also failed before writing because the current reader rejected stored turn data. Keep both cases visible when qualifying recovery on subsequent surfaces. [Browser measurements and caveats](https://github.com/Drakosfire/DungeonMindBuddy/pull/5913) · [Older Build turn compatibility](https://github.com/Drakosfire/DungeonMindBuddy/issues/4001)

## Delivery sequence

Each row is an independently reviewable outcome. Build, Plan, and Play share the conversation controller. Use Index as the complete-only control. Guests have no AI access.

| Slice | Scope and dependency | Exit evidence |
|---|---|---|
| **1. Stream ordinary Plan discussion** | Shipped. Connected the shared transport and transcript to ordered Plan prose while keeping Plan edits in review. | Signed-in delivery, citation reopening, viewport behavior, and focused recovery checks are recorded above. |
| **2. Stream ordinary Play discussion** | Shipped. Reused the Build and Plan contract for ordered, run-scoped replies. Keep scene edit proposals in review and deliver structured replies that can reorder only after assembly. | A hosted source-backed Ask shows a readable sentence and a later update in the same message before terminal receipt. Record first readable prose, terminal receipt, and saved render separately. |
| **3. Verify continuity and recovery across routes** | Cover scope and recovery in each adopting PR. After Plan and Play ship, close remaining reproducible cross-surface gaps. Include the Index control, keyboard focus, and assistive-technology announcements. | Check both history and terminal arrival orders, disconnect after partial text, reload before terminal, reopen an older exchange, and send a follow-up. Verify one saved outcome or an accurate recovery state, no silent resend, and no stale preview in another conversation. Retest the graph-backed receipt case when the owning receipt behavior is corrected. |
| **4. Make short follow-ups work in context** | The signed-in source handoff opened the supporting passage. Next, admit reasoning for context-dependent turns that are currently sent to generic clarification or an unsupported draft route. Preserve explicit action, scope, and review decisions. | Signed-in Exchange recheck cites the Session 30 passage and opens it. A separate ambiguous exchange continues once from a visible choice. Fresh independent evaluation measures unnecessary questions, wrong actions, source-scope changes, and behavior after the user declines further work. |

## Cross-surface recovery acceptance

- Signed-in hosted Play recovered one saved answer after a reload during the reply. A follow-up stayed in the original run, and a separate hosted replay kept the older exchange in view through completion. Hosted keyboard checks moved focus into the dock and back to its launcher. [Reload recovery](https://github.com/Drakosfire/DungeonMindBuddy/pull/5934) · [Keyboard focus](https://github.com/Drakosfire/DungeonMindBuddy/pull/5935) · [Scrollback](https://github.com/Drakosfire/DungeonMindBuddy/pull/5936)
- Focused checks cover both terminal and history arrival orders, failure after partial prose, and recovery without resending. When checking pauses, the dock explains the state and offers a history-only check. Broader exact-retry and reference checks also reproduced failures on the pre-milestone baseline. [Interrupted replies](https://github.com/Drakosfire/DungeonMindBuddy/pull/5932) · [Paused recovery](https://github.com/Drakosfire/DungeonMindBuddy/pull/5937)
- A keyboard-only smoke test in the disposable signed-in Build World kept focus in the composer from pending through reply. One request and one answer remained after reloading and reopening the dock. The tested production revision was `6f78751ec109ebcb4c72cf8927bca5b7329e1f6a`. [Production activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47467687856)
- The operator waived two hosted checks when closing the goal. They were a transport drop after visible Play prose with saved-history recovery on the same page, and screen-reader playback for pending, interrupted, and saved states. Focused checks exercised the complete-only Index control.

## Play milestone acceptance

- Send an ordinary Ask from a signed-in hosted run with source evidence. Watch the first useful sentence and a later visible update in the same message. Verify it becomes one saved reply and open a citation to the supporting passage.
- Follow one streamed reply through settlement and verify the first line stays readable across the handoff. In a separate Ask, keep an older turn in view and verify its position holds.
- Switch surfaces during a reply. Confirm the saved answer stays tied to its originating conversation and run, with no stale preview elsewhere. Cover both terminal and history arrival orders and a disconnect after partial prose in focused checks. Expect one saved answer or an accurate recovery state without an automatic resend.
- Confirm scene edit proposals still require review and structured replies that can reorder show the complete answer after assembly.

## Performance work that can run in parallel

For comparable source-backed questions, separate send-to-writer readiness, readiness-to-first-readable-prose, and terminal-to-saved presentation. Correlate browser and server measurements to the same turn. Route pre-writer delays to the owning backend workstream. If prose arrives promptly but stays outside the viewport, investigate transcript placement. If most of the delay is after terminal receipt, inspect history refresh and reconciliation. Re-run the matched question and reopen its citation after a change.

Keep the release revision, focused checks, and observed browser outcome on each implementing PR. Maintain separate evidence for Build, Plan, and Play.
