# The Buddy conversation experience

Build, Plan, and Play give the GM one conversation in the context of their World. A GM preparing a scene can ask where a detail came from, watch Buddy follow the relevant sources, read the answer, and open its evidence without losing their place in the scene. During play, the first useful sentence may be all the GM has time to read.

This companion to the [surface interaction architecture](ARCHITECTURE-surface-interaction-layer.md) defines the reading and interaction experience. The delivery table records the implementation at `dc65f813fbc`. The turn lifecycle and acceptance scenarios below describe the design target, including gaps in the current implementation. The [surface contributor map](../Guides/GUIDE-surface-contributor-map.md) identifies the owners of the surrounding workspaces.

The [conversation goals](GOALS-conversation-experience.md) define the intended experience. The [retired roadmap](../Roadmaps/ROADMAP-conversation-experience.md) records delivery evidence. Graph crawl design and implementation belong to a separate owner. Its behavior below provides integration context.

The [unified World conversation interface specification](DESIGN-unified-world-conversation.md) defines the replacement controller, saved-turn contract and single-cutover implementation sequence.

## Conversation first in the dock

Follow [G0](GOALS-conversation-experience.md) even during startup, navigation and recovery. The submitted row appears immediately and follow-up input remains available. Show progress and a bounded, accessible outcome on that row. A stale card, missing editor or unavailable citation affects only the requested operation. Offer useful help within available evidence. Do not require a mode change, unlock, refresh or retry to keep talking.

If delivery fails, distinguish text held locally, an uncertain dispatch and a verified failure. Preserve the message, support cancellation of pending delivery and disclose any reload limitation. Never present local status as Buddy prose. Keep unavailable recovery records isolated from new messages and library actions.

When Buddy confirms a Send was refused or retires an unsent queue, it holds that text in the same account, World, and browser tab. The holder survives reload and stays collapsed beside the transcript. **Use as draft** opens the text for editing while preserving a newer composer draft. Only an explicit Send submits it. Accepted and uncertain turns keep their existing exact-receipt recovery.

## Where the conversation belongs

[The shared World dock](DESIGN-unified-world-conversation.md#conversation-on-every-page) belongs on every signed-in Buddy page. The composer has one primary Send action. The surface may supply an active work object and authorized context. A question yields an answer. When a request leads to a proposed document change, the GM can inspect the target and review the change before applying it. A conversational preview has no authority to apply an edit. A placement change between side, bottom, and floating docks changes where the GM reads the exchange. The World and conversation identify the exchange. The originating work records where the GM asked. The destination can be a different document.

**Target experience under [Pi delivery](../Roadmaps/ROADMAP-conversation-experience.md#pi-and-cross-document-editing).** A GM can ask for an edit directly or accept one specific outstanding offer with “Do it.” If the revision and authorized source are clear, Buddy saves it without a second review, identifies the changed page and links to the passage. A request to preview stays a preview. If a real choice remains, name the competing sources or interpretations and ask one question in the transcript. Accept a selection, free text, a correction or a question in return. Keep the current page, unsent work, scroll position and active session in place. Opening the saved result is optional.

| Entry point | Work in view | Delivery today |
|---|---|---|
| Build | A source, authored page, or draft | Eligible signed-in discussion requests can show both retrieval and incremental answer text. Construction events can separately update a proposed object. |
| Adventure document | The session preparation document and relevant selection | A streamed Ask can show retrieval. Answer prose arrives with the completed result or saved history. |
| Adventure during play | The active session and its admitted context | A streamed question can show retrieval. The completed answer becomes readable through the terminal or history path. |
| Home and Graph playground | World selection or graph exploration | Current gap. Neither mounts the World composer yet. The complete-response Index endpoint remains available to authorized API callers. |
| Hosted guest | No AI access | AI conversation is unavailable in guest sessions. |

See the [world conversation host](../../apps/live-control-ui/src/agentInteraction/WorldAgentConversation.tsx), [placement preference](../../apps/live-control-ui/src/ui/conversationPlacement.ts), and [World turn transport](../../apps/live-control-ui/src/api/liveApi.ts).

The World dock puts **New conversation**, **Saved conversations**, and **Delete active conversation permanently** in the header. The trash icon immediately deletes the conversation currently shown after the server validates the World pointer. The dock keeps any unsent draft and stays open for the next message. A reply in progress disables deletion until it settles.

In Conversation history, select a conversation and choose **Delete permanently** from its actions. For multiple conversations, select them and choose **Delete selected permanently**. Each action immediately submits deletion of the selected conversations and their chat-owned content. After a network interruption or HTTP 502/504, the library retries deletion once in the same World with the original command and pointer. Only a validated receipt counts as success. If the result remains unconfirmed, use **Retry unconfirmed action**. Saved World work remains available. The existing Trash filter lets readers restore or delete conversations already there.

Before the shared dock cutover, the Adventure document and Build own their [document dock](../../apps/live-control-ui/src/planSurface/components/PlanConversationDockAdapter.tsx). The app supplies its launcher. The dock keeps drafts mounted and handles resizing, placement, and focus. During play, Adventure uses the app host for its companion dock. Both contexts belong to the same Adventure surface.

In Float, drag **Move** to reposition the conversation within the workspace. With **Move** focused, use the arrow keys to move it or Home to return it to the lower-right corner. On narrow workspaces, the full-width float moves vertically.

## From Send to the next turn

| Moment | What the GM should experience |
|---|---|
| Send | The submitted message appears once, in its originating conversation. A concise status acknowledges work while the answer space is empty. |
| Gather context | Show the graph crawl when Buddy actually searches. The GM can collapse the trail, inspect a visited node, or keep reading earlier turns. A turn with no graph activity proceeds directly to its next real state. |
| Begin answering | As soon as ordered, displayable prose is available, put it in the assistant message where the completed answer will remain. Let the GM read it even if the animation has queued steps. For terminal-only answers, keep a truthful working status until useful content arrives. |
| Settle | Reconcile the provisional answer with the validated result for this turn. Present the final formatting, citations, and applicable review actions there. Keep retrieval details accessible. Preserve the reader’s line and any open inspection through the handoff. |
| Continue | A reader following the exchange can see the answer begin. A reader reviewing earlier material gets a jump-to-reply affordance. Opening evidence, reviewing a proposal, or moving the dock preserves the conversation and its place in the workspace. |
| Interrupt or reopen | If delivery stops, say what is known and check saved history for the original turn. Remove stale provisional output when changing World or conversation. Offer retry only when the saved state permits it. Reload and ordinary navigation must never silently resend the question. |

Keyboard and assistive-technology users need the same milestones. Announce meaningful phase changes and completion once. Keep the final answer navigable as ordinary text. Under reduced motion, show the retrieval status and inspection controls without requiring animated playback to understand the answer.

## How a turn reaches the screen

1. The surface registers its context with the World conversation host. The shared controller captures the request identity and origin, presents the submitted message, and coordinates pending recovery. The dock provides presentation. [Host](../../apps/live-control-ui/src/agentInteraction/WorldAgentConversation.tsx) · [Controller](../../apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx)
2. The client selects JSON or server-sent events. Retrieval frames describe observed work. Construction events describe an object being built. Ordered reply fragments carry provisional prose. The reader checks event identity and sequence. A malformed optional preview can stop while the terminal result remains usable. [Transport](../../apps/live-control-ui/src/api/liveApi.ts) · [Stream reader](../../apps/live-control-ui/src/api/buildConstructionStream.ts)
3. The server route enables reply events for eligible discussion requests. Only explicitly final assistant items can supply live text deltas. If no prose has appeared, the shared writer can project the normalized answer after successful reply capture and excerpt resolution, before the saved transaction completes. Both paths remain provisional until settlement. The writer further restricts them to supported discussion tasks with ordered answer segments. Some structured answers can reorder content during settlement. Extending previews to another surface requires an ordered projection for its response type. [Route](../../apps/live_control_server/routes/agent.py) · [Writer](../../apps/live_control_server/services/plan_jev_writer.py) · [Event producer](../../apps/live_control_server/services/build_construction_stream.py)
4. The controller validates the terminal response and reconciles saved history using the originating turn identity. History can arrive before the terminal callback. A transport interruption can also leave a completed turn on the server. Both arrival orders must converge on one reply. Details and evidence belong to the verified turn. [Controller](../../apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx) · [Durable conversation service](../../src/application_state/agent_conversation/service.py)

## The graph-to-answer handoff

The shared World dock gives the pending message a short working status.
Its retrieval trail uses validated live events from the same Send. A Graph
hop plays as soon as it arrives, and saved-source operations show what Buddy
searched or read. A turn with no retrieval has only the working status.
The first readable answer appears immediately and the trail folds underneath
it unless the reader is inspecting it. With reduced motion, the trail shows
the events received so far without waiting for playback.

The previous surface-specific dock advanced one visible beat every 500 ms and paused while a node was inspected. Its parent gates live presentation on pending state. Build renders provisional prose in a separate element, hidden from assistive technology. Saved history renders the completed message, and follow-latest can then align that message with the top of the transcript. These independent updates can remove a tall graph, replace readable text, and move the viewport during a single handoff. [Graph playback](../../apps/live-control-ui/src/planSurface/components/BuddyLiveRetrieval.tsx) · [Transcript controller](../../apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx) · [Reply positioning](../../apps/live-control-ui/src/planSurface/components/conversationReplyPosition.ts)

The desired handoff keeps one assistant message anchored to its turn. The first useful text takes precedence over queued graph beats. The trail can settle into a disclosure without displacing the sentence being read. If the GM has opened a node, let them finish inspecting it and return focus to a reachable control. A slow writer should leave an intelligible status after retrieval finishes. A fast writer should never wait for a cosmetic timer.

## Acceptance at the screen

- Send a source-backed question from Build, Plan, and Play. Record send, first visible retrieval, first readable answer text **inside the dock viewport**, terminal receipt, and saved reply. Identify whether that first text was provisional or final. For an eligible streamed answer, verify that successive readable updates appeared before completion.
- Complete a turn while graph beats remain queued, after the last beat, with the trail collapsed, and while inspecting a node. Check focus, answer position, access to the trail, and the absence of duplicate user or assistant messages.
- Follow the latest exchange, then repeat while scrolled back. Exercise a narrow side dock, bottom dock, and floating dock with a long answer. Check the first sentence stays readable and earlier history stays put until the reader chooses to jump.
- Deliver history before the terminal and reverse the order. Disconnect after the first fragment, reload, and switch conversations during delivery. Verify one saved answer or an accurate recovery state, with no stale text in the destination and no automatic resend.
- Exercise terminal-only Index questions through the API, an object-producing Build turn, keyboard inspection, and reduced motion. Check that status, evidence, and review controls correspond to the actual work performed.

Existing [stream-reader tests](../../apps/live-control-ui/src/api/buildConstructionStream.test.ts), [graph playback tests](../../apps/live-control-ui/src/planSurface/components/BuddyLiveRetrieval.test.tsx), and [shared host integration tests](../../apps/live-control-ui/src/agentInteraction/WorldAgentConversation.planPlay.integration.test.tsx) cover parts of this sequence. The [browser timing recorder](../../apps/live-control-ui/src/agentInteraction/browserReplyTiming.ts) and [production retrieval evidence](../Reports/evidence/retrieval-live-published-terms-4ac985e2d8.json) help locate delays. A render mark alone cannot establish that text was visible in the reader’s viewport. Use a real send and observe the handoff for that claim.

### Private GM choices

Use the existing Saved conversations dialog across surfaces. Open to conversations by default. A text button in its header switches to GM choices in the same World. Keep the return action in that position with focus on the switch. Use one scrolling column even on narrow screens. Do not add a composer control or start another chat. Opening an origin uses the existing conversation reader, leaving the active thread, workspace and composer intact. Escape or close returns to the workspace. Guest sessions have no choice editor.

Show preparation separately from play. Identify the originating messages and when a choice was recorded, show exclusions and open questions, and let the GM correct, replace or undo a choice. State before Forget that this closes reuse and keeps source chat history. Never retry an uncertain change automatically.
