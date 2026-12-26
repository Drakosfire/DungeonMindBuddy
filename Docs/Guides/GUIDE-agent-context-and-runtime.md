# Working with Buddy Agent context and runtimes

This is a navigation guide for contributors. The linked decisions, policy and
code own their respective contracts. Check the serving revision for deployed behavior.

## Follow a turn

1. Start with Buddy's [Agent runtime port](../../apps/live_control_server/services/agent_runtime.py),
   which defines the invocation, capability policy, runtime descriptor and result.
2. For context and scope, read the [context compilation decision](../Design/DECISION-agent-context-compilation.md)
   and [assembler](../../apps/live_control_server/services/agent_context_assembler.py).
   The [turn service](../../apps/live_control_server/services/agent_turn_service.py)
   calls the assembler and selects an execution path.
3. Selection depends on the turn: an injected runtime or factory can take
   precedence; Build, Plan and Play have conditional Jev paths; Hermes is a
   fallback. Read the current selection code and its tests for the surface being
   changed instead of assuming one universal runtime.
4. [World architecture](../Design/ARCHITECTURE-campaign-supergraph.md) describes
   the ownership boundary: Buddy owns product interaction and context policy;
   DungeonMind owns durable World identity, evidence and governed publication;
   WorldKeeper coordinates supported World changes. The
   [source-to-World contract](../Design/DESIGN-source-to-world-authoring-interaction-contract.md)
   distinguishes the accepted design from bounded implemented paths.
5. Before changing model-visible data, follow the prompt-context boundary in
   [AGENTS.md](../../AGENTS.md#model-prompt-context-boundary). Audit the final
   serialized request and host-side checks at the affected boundary.

## Delivering a saved statement answer

The [delivery check](../../apps/live_control_server/services/native_statement_delivery.py)
checks the GM, World binding and every source sent to the writer, including
uncited sources. Check access before starting an interrupted attempt, at
dispatch and before returning a new or replayed answer. Current authority
can withhold saved content. It cannot replace a historical selection or
authorize a second provider attempt.

The Agent history route checks source metadata once per page. If access
cannot be verified, keep the saved turn and show its position without the
answer or nested receipt. Reopening a citation still requires the exact
passage. [HTTP tests](../../tests/test_agent_native_statement_answers.py)
cover withdrawal and recovery from an unavailable source check.

[Library routes](../../apps/live_control_server/routes/conversation_library.py)
check saved outcomes, retry pages and active or archived message pages
before showing an answer. Lightweight reads select only source identifiers,
hashes, origin and scope for this check. The [library projection](../../src/application_state/agent_conversation/statement_access.py)
keeps the answer hidden when no source authorizer is available. Never
grant access from a cached copy of a completed turn.

World and Build follow-ups check the sources of saved statement answers
after reading the conversation. Omit the entire exchange from model input
when access is unavailable. Keep the original turn and receipt for recovery.
Recheck admitted sources at the provider send gate. If access changed,
refuse the send and record that the request was never sent. Recheck on
the next request, including when the underlying turn was cached.

## Find the owning tests

- [Runtime contract tests](../../tests/test_agent_runtime.py) cover the port and
  descriptor behavior, including an injected non-Hermes runtime.
- [Context assembler tests](../../tests/test_agent_context_assembler.py) cover
  scope and assembly. The conversation-only case checks that no World scope or
  retrieval session is attached and that the trace summary omits input and
  history content.
- [Hermes adapter tests](../../tests/test_hermes_agent_runtime.py) and
  [Pydantic AI adapter tests](../../tests/test_pydantic_ai_agent_runtime.py)
  cover adapter-specific behavior.

Choose tests for the invariant and surface actually changed; a filename alone
is not evidence that a path is covered. The repository's
[review and verification standard](../../AGENTS.md#review-and-verification)
applies in addition to focused tests.
