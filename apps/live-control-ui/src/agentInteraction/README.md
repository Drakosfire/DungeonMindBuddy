# Shared conversation contributor guide

This directory owns the shared conversation UI across Buddy surfaces, including
Send, delivery and recovery. Surface modules publish context. Buddy admits turns
and stores outcomes under the [World conversation contract](../../../../Docs/Design/DESIGN-unified-world-conversation.md#g0-admission-boundaries).
The [World runtime contract](../../../../Docs/Design/DESIGN-pi-execution-ownership.md#world-runtime-contract)
defines the execution boundary.

Start at [WorldConversationHost](WorldConversationHost.tsx) and
[WorldConversationSession](WorldConversationSession.tsx). Follow
[World turn transport](../api/worldTurnApi.ts) to the [Agent route](../../../live_control_server/routes/agent.py)
and [turn service](../../../live_control_server/services/agent_turn_service.py).
For an interrupted reply, follow the [saved-turn contract](../../../../Docs/Design/DESIGN-unified-world-conversation.md#turn-contract)
and [recovery lifecycle rules](../../../../Docs/Design/DESIGN-unified-world-conversation.md#lifecycle-and-race-rules).
[recoveringConversation](recoveringConversation.ts) calls
[conversationDelivery](conversationDelivery.ts) to read through
[`getWorldTurnOutcome`](../api/liveApi.ts) and the
[`GET /turn-outcome` handler](../../../live_control_server/routes/conversation_library.py#L143).
The [conversation library](../../../../src/application_state/agent_conversation/library.py)
reads the original saved outcome.

## Focused checks

### Frontend-only dropped-stream recovery

The [shell test](WorldConversationShell.test.tsx) uses a mocked API to read the
original saved outcome, show the reply once, and accept the next question.
Frontend dependencies are sufficient. Run `npm ci` in `apps/live-control-ui`
if they need installation. Run the focused check from the repository root.

```sh
cd apps/live-control-ui
npm test -- src/agentInteraction/WorldConversationShell.test.tsx \
  -t 'recovers one dropped stream'
```

For Send during an object or source outage, use the same file with
`-t 'through object and source outages'`.

### Server-side saved-turn recovery

The [recovery test](../../../../tests/test_saved_turn_recovery.py)
`test_lost_first_acknowledgement_recovers_exact_saved_turn_after_pointer_switch`
checks readback after a pointer switch with an
[owned PostgreSQL fixture](../../../../Docs/Guides/GUIDE-development-verification.md#focused-postgresql-checks).
