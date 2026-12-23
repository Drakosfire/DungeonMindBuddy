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
For an interrupted reply, follow [recoveringConversation](recoveringConversation.ts)
to the [conversation library route](../../../live_control_server/routes/conversation_library.py)
and [saved outcome](../../../../src/application_state/agent_conversation/library.py).

## Focused checks

Run Vitest from `apps/live-control-ui` with the [frontend dependencies](../../README.md#commands).
Use the [owned PostgreSQL fixture](../../../../Docs/Guides/GUIDE-development-verification.md#focused-postgresql-checks)
for the backend case.

| Behavior | Prerequisite | File and selector |
| --- | --- | --- |
| Send through an object or source outage | Vitest | [Shell test](WorldConversationShell.test.tsx), `-t 'through object and source outages'` |
| Browser recovery after a dropped stream | Vitest | [Shell test](WorldConversationShell.test.tsx), `-t 'recovers one dropped stream'` |
| Read back the original saved turn | Owned PostgreSQL fixture | [Recovery test](../../../../tests/test_saved_turn_recovery.py), `test_lost_first_acknowledgement_recovers_exact_saved_turn_after_pointer_switch` |
