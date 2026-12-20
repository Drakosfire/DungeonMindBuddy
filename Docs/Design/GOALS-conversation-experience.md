# Goals for the Buddy conversation

A GM should be able to send a question, read the first useful sentence as soon as Buddy can safely show it, and act on the saved answer without losing their place. During Play, that sentence can be enough to keep a session moving. During Plan and Build, the GM also needs to check a citation or review a suggested edit against the work that prompted it.

The [experience guide](DESIGN-conversation-experience.md) maps the current implementation. These goals remain the product criteria after [roadmap retirement](../Roadmaps/ROADMAP-conversation-experience.md). The conversation team owns the composer, transcript, prose delivery, reading position, and reconciliation with saved history. The graph crawl has a separate owner. The transcript must work whether activity is present, absent, or still running.

| Goal | What success looks like at the screen |
|---|---|
| **G0. Conversation first** | Every signed-in Buddy page offers the same conversation, including [Home with no document](DESIGN-unified-world-conversation.md#conversation-on-every-page). Every nonempty message appears immediately, once. Keep receiving messages even while an operation is unavailable or another reply is pending. Buddy gathers context and handles recovery. Never require workspace changes, storage repair or thread cleanup to ask. Judge success by useful creative support, accurate continuity and respect for the requested destination. An outage notice cannot count as an answer. See the [acceptance standard](../Roadmaps/ROADMAP-conversation-first.md#definition-of-done). |
| **G1. Send with confidence** | The GM can tell which World and work item the question concerns. One Send produces one visible user message. Acknowledgment appears while work is pending. Reopening the dock or moving between surfaces does not silently dispatch it again. |
| **G2. Read while Buddy answers** | An eligible, sufficiently long discussion reply shows meaningful prose inside the visible transcript before completion. A later update extends that same message. A complete-only reply gives an accurate pending status and becomes readable when ready. |
| **G3. Keep the reader’s place** | A reader following a long answer can keep reading the same sentence as formatting settles. A reader looking at an older exchange stays there until choosing to jump. Keyboard focus survives settlement. Screen readers receive a concise completion announcement and can navigate the answer without hearing every fragment. |
| **G4. Trust the saved result** | The final message, citations, and review actions refer to the verified turn and its originating work. A citation opens its support. Review-only proposals retain their review and apply action. A disconnect, retry, or reload leads to one saved outcome or a clear recovery state. |
| **G5. Continue the conversation** | After a follow-up, dock move, or return to a saved conversation, the GM can recover the relevant exchange. A new World or thread never inherits another turn’s provisional prose. Index remains intelligible with complete-only delivery. Guests have no AI access. |
| **G6. Edit the right source from anywhere** | From an unrelated page, a blank draft or Adventure, the GM can accept a specific revision in chat. Buddy identifies the editable source, saves the change once and links to the changed passage. The GM stays in place. A question about the change makes no edit. |

## Evidence that counts

For each changed surface, use an ordinary Send in the signed-in hosted product with owned test data. Record release, surface, turn type, dock placement, and whether the reader was following the latest turn. Capture the first readable words within the viewport, a later visible update when eligible, terminal arrival, and the saved message. Note whether the first words arrived provisionally or through history. A received event or an attached DOM node alone cannot establish G2. Use focused controlled tests for arrival-order races and interruptions that are difficult to induce reliably live.

Measure send-to-first-readable-text and send-to-saved-answer separately. Record missing observations and complete-only turns explicitly. Compare like requests and report sample count and spread before choosing a latency target. A faster first sentence only helps if the final answer, source support, and recovery behavior still satisfy G4.


## Cross-surface recovery goal checkpoint

Closed December 4, 2026. Keyboard focus, Play reload, same-Run follow-up, and
Play scrollback have hosted evidence. Focused checks cover both arrival
orders and the Index complete-only control. The operator waived hosted Play
transport-drop verification after visible prose and spoken screen-reader
verification for pending, interrupted, and saved states.
[Roadmap evidence](../Roadmaps/ROADMAP-conversation-experience.md#cross-surface-recovery-acceptance).
