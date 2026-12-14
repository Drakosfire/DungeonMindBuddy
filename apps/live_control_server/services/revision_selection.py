"""One additional Pi decision only for an accepted offer with unresolved search hits."""
from hashlib import sha256
import json
from time import perf_counter
from uuid import UUID, uuid4

from application_state.agent_conversation import revision_selection as selection, types as t
from application_state.agent_conversation.build_decision_context import uses_role_accounting
from application_state.agent_conversation.jev_retrieval_contract import MODEL, PROVIDER


def complete_replay(adapter):
    from .agent_turn_service import _require_fresh_execution_append
    access = getattr(adapter, "revision_access", None) or adapter.pending_build_access or adapter.build_intent_access
    adapter.turn = _require_fresh_execution_append(adapter.fence.commit(
        "complete_revision_replay", authorize_current_access=access))
    return adapter.turn


def pending(adapter):
    execution = getattr(getattr(adapter, "turn", None), "graph_context_execution", None)
    events = getattr(execution, "events", ())
    if any(type(e) in (selection.RevisionBallot, selection.RevisionInvalidated) for e in events):
        return None
    return selection.accepted(events)


async def compare(adapter, opening, *, transport, api_key):
    from generationengine.decision_dispatch import DecisionContextMode
    from .agent_turn_service import _json_node_count
    from .build_jev_dispatch import PreparedDecisionCapacity, prepared_view
    from .native_statement_clause_reads import revision_readers
    from .plan_jev_dispatch import decision_client

    access = getattr(adapter, "revision_access", None) or adapter.pending_build_access or adapter.build_intent_access
    readers = revision_readers(adapter.native_principal)

    def commit(**fields):
        turn, fresh, request = adapter.fence.commit("revision_comparison", authorize_current_access=access,
                                                    readers=readers, **fields)
        if fresh is not True:
            raise ValueError("Revision comparison lost its running claim")
        adapter.turn = turn
        return request

    request = commit()
    if isinstance(request, str):
        return
    execution = adapter.turn.graph_context_execution
    build = uses_role_accounting(execution.policy)
    capacity = authorized = call = None

    async def select_context(prepared):
        nonlocal capacity
        if not build:
            return DecisionContextMode.DEFAULT
        capacity = PreparedDecisionCapacity.measure(prepared, adapter._build_jev_accounting, host_phase="navigate")
        return capacity.request.context_mode

    async def authorize(prepared):
        nonlocal authorized
        if authorized is not None:
            return False
        context = None
        if build:
            view = prepared_view(prepared, request.state, accounting=adapter._build_jev_accounting,
                                 host_phase="navigate", measured=capacity)
            context = dict(context_mode=view["contextMode"], context_phase=view["contextPhase"],
                           max_question_input_tokens=view["maxQuestionInputTokens"],
                           dispatch_identity_sha256=view["dispatchIdentitySha256"])
            estimate = view["requestInputTokens"]
        else:
            estimate = len(prepared.body) + 64 * (1 + _json_node_count(json.loads(prepared.body)))
            limit = adapter.budget["contextLimitTokens"]
            if limit is not None and estimate + adapter.budget["outputReserveTokens"] > limit:
                raise ValueError("Revision request exceeds controller context")
        event = selection.RevisionBallot(event_id=uuid4(), sequence=len(execution.events),
            named_document_id=selection.ballot_document(opening, request),
            provider_attempt_id=UUID(prepared.attempt_id), decision_request_id=opening.event_id,
            parent_request_sha256=t.canonical_sha256(opening), envelope_sha256=prepared.body_sha256,
            serializer_version="typesafe-sdk-json-v1", provider=PROVIDER, model=MODEL,
            api_mode=view["apiMode"] if build else "decision", tool_schema_sha256=sha256(b"[]").hexdigest(),
            input_accounting_kind="estimated_token_count" if build else "conservative_upper_bound",
            input_estimator=execution.policy.controller_continuation_accounting.policy if build else adapter.budget["estimator"],
            input_tokens=estimate, output_token_reserve=0 if build else adapter.budget["outputReserveTokens"],
            included_assertion_ids=[], included_relationship_ids=[], included_evidence_ref_ids=[],
            included_graph_event_ids=[], included_source_read_event_ids=[], build_context=context)
        commit(event=event, prepared=prepared)
        authorized = prepared
        return True

    async def record(event):
        nonlocal call
        if authorized is None or event.request != authorized:
            return False
        attempt = UUID(authorized.attempt_id)
        transition = "sdk_entered" if event.outcome == "sending" else event.outcome
        commit(prepared=authorized, event=t.ProviderOutcomeEventV1(kind="provider_outcome", event_id=uuid4(),
            sequence=len(adapter.turn.graph_context_execution.events), provider_attempt_id=attempt,
            outcome=transition, status_code=event.http_status))
        if transition == "sdk_entered":
            key = f"generationengine:{attempt}"
            adapter.context_capture.bind_provider_request(key, attempt)
            call = dict(provider=PROVIDER, requested_model=MODEL, runtime_api_request_id=key,
                        status="error", usage=dict(status="unavailable"))
        return True

    client = decision_client(authorize=authorize, record=record, transport=transport, api_key=api_key,
                             select_context=select_context, trace=adapter.trace)
    started = perf_counter()
    try:
        result = await client.decide(request)
        raw = result.model_dump_json()
        observation = result.observation
        counts = dict(input_tokens=observation.input_tokens, output_tokens=observation.output_tokens)
        usage = dict(status="reported" if any(n is not None for n in counts.values()) else "unavailable", **counts)
        if all(n is not None for n in counts.values()):
            usage["total_tokens"] = sum(counts.values())
        call.update(status="ok", response_model=observation.response_model, usage=usage)
        adapter.context_capture.observe({"kind": "context_snapshot", "stage": "after", "materials": [{
            "item_id": f"unvalidated-revision-result:{authorized.attempt_id}",
            "state": "model_context", "role": "assistant", "text": raw}]})
        commit(response=raw)
    finally:
        try:
            if call is not None:
                call["duration_ms"] = (perf_counter() - started) * 1000
                adapter.revision_calls = [call]
                adapter.context_capture.provider_usage([call])
        finally:
            await client.aclose()


def guest_principal(principal):
    from .hosted_native_graph_access import HostedGuestGraphPrincipal
    return isinstance(principal, HostedGuestGraphPrincipal) or getattr(principal, "auth_method", None) == "hosted_guest"


def run_revision_author(principal):
    return getattr(principal, "role", None) == "gm" and not guest_principal(principal)


def run_revision_objective(adapter):
    """A guest may discuss the Run. Only a GM with current document access can continue an edit."""
    principal = adapter.native_principal
    if (not run_revision_author(principal)
            or not callable(getattr(adapter, "revision_access", None)) or adapter.request.authored_references):
        return None
    return getattr(adapter, "revision_objective", None)


def revision_authority(adapter):
    from .native_statement_clause_reads import revision_readers
    from .tiptap_markdown_write import commit_verified_paragraph

    principal = adapter.native_principal
    if guest_principal(principal):
        from .agent_turn_service import AgentTurnServiceError
        raise AgentTurnServiceError("Guest Buddy cannot revise saved documents from chat.",
                                    code="guest_turn_capability_unavailable", status_code=403)
    readers = revision_readers(principal)
    access = (getattr(adapter, "revision_access", None) or adapter.pending_build_access
              or getattr(adapter, "build_intent_access", None))

    def can_write(conn, turn, saved, size):
        return saved.page.world_id == turn.world_id and readers.may_search_pages(turn.world_id)

    return dict(authorize_current_access=access, readers=readers, authorize_write=can_write,
                write_paragraph=commit_verified_paragraph)
