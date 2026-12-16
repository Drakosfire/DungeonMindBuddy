"""Execute an explicit, bounded Graph command from the current user message."""

from dataclasses import dataclass
from uuid import NAMESPACE_URL, uuid5

from application_state.agent_conversation.connect_objective import Continuation, Transition, actor_key
from application_state.agent_conversation.types import ConversationGraphWriteReceipt
from apps.live_control_server.models.native_graph_explorer import (
    NativeGraphExplorerOperationRequest,
)

from . import native_graph_explorer as explorer, pi_graph_connect

command_for_turn = pi_graph_connect.discover


def has_write_authority(request, principal):
    scope = request.owner_scope
    return (
        getattr(principal, "role", None) == "gm"
        and getattr(principal, "auth_method", None) == "hosted_owner"
        and scope is not None and scope.kind == "world"
        and getattr(request.graph_request, "world_id", None) in (None, scope.world_id)
    )


def question_only_retry(request):
    return request.retry_of is not None and request.retry_of.question_only


def can_connect(request, principal):
    return (
        has_write_authority(request, principal)
        and not question_only_retry(request)
        and request.surface.surface_id in {"plan", "build", "index"}
        and not request.plan_requested_operation and not request.clarification_choice
        and not request.reviewed_step and not request.native_statement_selection
    )


async def resolve_question(adapter, calls, transport):
    """The admitted World question is the sole continuation authority."""
    from application_state.errors import ApplicationStateConflictError

    request = adapter.request
    admission = request._admission
    fence = adapter.fence
    turn = fence.turn
    if (turn.world_id != admission.world_id or turn.conversation_id != admission.conversation.conversation_id
            or actor_key(adapter.native_principal.subject) != admission.actor):
        raise ApplicationStateConflictError("The claimed turn does not own this question")
    pending, instruction = adapter.service.pending_connect(turn, admission.actor)
    if pending is None or pending.question_turn != admission.question_turn:
        raise ApplicationStateConflictError("The pending question changed before classification")
    answer = request.conversation_baseline.connect_answer
    if answer:
        if answer.question_turn != pending.question_turn:
            raise ApplicationStateConflictError("That Graph question has changed")
        if answer.action == "select":
            return pending.selection(question_turn=answer.question_turn, key=str(answer.key), turn_id=turn.turn_id)
        if answer.action in {"cancel", "reject", "search"}:
            return Continuation(question_turn=pending.question_turn, turn_id=turn.turn_id, change=answer.action)
    if turn.user_text == instruction:
        return Continuation(question_turn=pending.question_turn, turn_id=turn.turn_id, change="unresolved")
    action = pi_graph_connect.GraphAction(
        {}, None, _identity(turn.world_id, str(turn.turn_id), step=pi_graph_connect.ConnectOperation.step),
        adapter.native_principal, fence.renewer.renew_now, fence.trace, calls, transport,
        adapter.context_capture.observe if adapter.context_capture else None, question_turn=pending.question_turn)
    return await pi_graph_connect.classify_continuation(action, pending, turn.turn_id, turn.user_text)


def connect_from_opening(adapter, observed, dialogue, calls, transport):
    from .agent_turn_service import AgentTurnServiceError, _require_fresh_execution_append

    if not can_connect(adapter.request, adapter.native_principal):
        raise AgentTurnServiceError("Connect requires the signed-in World owner.",
                                    code="conversation_graph_write_denied", status_code=403)
    fence = adapter.fence
    decision = observed if isinstance(observed, Continuation) else None
    transfer = fence.commit("claim_opening_connect", observation_id=None if decision else observed.event_id,
                            continuation=decision,
                            actor=actor_key(adapter.native_principal.subject),
                            admission=adapter.request._admission)
    turn = _require_fresh_execution_append(transfer[:2])
    try:
        if turn.status == "completed":
            fence.stop()
            adapter.turn = turn
            return turn
        baseline = adapter.request.conversation_baseline
        answer = baseline and baseline.connect_answer
        command = pi_graph_connect.ConnectRequest(
            turn.user_text, tuple(dialogue), turn.turn_id, *transfer[2], decision,
            choice_key=str(answer.key) if answer and answer.action == "select" else None,
        )
        adapter.turn = complete_claim(
            fence, command, principal=adapter.native_principal, calls=calls,
            transport=transport, capture=adapter.context_capture,
        )
        return adapter.turn
    finally:
        adapter.fence = None


def complete_claim(fence, command, *, principal, calls, transport, capture=None, verified_reply=None):
    """One fenced execution, receipt and failure path, including resumed writes."""
    from application_state.agent_conversation.types import TurnFailure, TurnResult
    from .agent_context_trace_collector import ContextTraceCollector
    from .agent_turn_service import AgentTurnServiceError, ApplicationStateError

    current = fence.turn
    root = str(current.provenance.graph_write_root_turn_id or current.turn_id)
    try:
        try:
            capture = capture or ContextTraceCollector(fence)
            context = dict(renew=fence.renewer.renew_now, trace=fence.trace, calls=calls,
                           transport=transport, observe=capture.observe)
            if verified_reply is not None:
                identity = _identity(current.world_id, root, step=command.step)
                pi_graph_connect.record_action(capture.observe, identity, "recovered", verified_reply, tool=command.tool)
                if getattr(command, "link", None):
                    context["verified"] = verified_reply
                    verified_reply = None
            reply = verified_reply if verified_reply is not None else execute(
                command, principal=principal, world_id=current.world_id, turn_id=root, **context,
            )
        finally:
            current, error = fence.stop()
            if error is not None:
                raise ApplicationStateError("Graph turn claim expired") from error
    except GraphWriteUnverified as exc:
        fence.service.fail_turn(TurnFailure(
            world_id=current.world_id, conversation_id=current.conversation_id,
            turn_id=current.turn_id, expected_revision=current.revision,
            failure_code="conversation_graph_write_unverified",
        ))
        raise AgentTurnServiceError(
            str(exc), code="conversation_graph_write_unverified",
            status_code=503, provider_dispatched=bool(calls),
        ) from exc
    clarification = isinstance(reply, pi_graph_connect.Clarification)
    result = TurnResult(
        world_id=current.world_id, conversation_id=current.conversation_id,
        turn_id=current.turn_id, expected_revision=current.revision,
        assistant_text=reply.text if clarification or isinstance(reply, CommittedGraphWrite) else reply,
        graph_write_receipt=reply.receipt if isinstance(reply, CommittedGraphWrite) else None,
    )
    if isinstance(command, pi_graph_connect.ConnectOperation):
        if isinstance(reply, HiddenCommit):
            return fence.service.complete_unlinked_connect(result, outcome="committed")
        if isinstance(reply, pi_graph_connect.RejectedWrite):
            return fence.service.complete_unlinked_connect(result, outcome="rejected")
    if isinstance(command, pi_graph_connect.ConnectRequest) and (clarification or command.pending):
        outcome = ("question" if reply.pending else "cancelled") if clarification else (
            "committed" if result.graph_write_receipt else "rejected"
        )
        return fence.service.complete_connect_turn(result, Transition(
            actor_key=actor_key(principal.subject),
            previous_question=command.pending.question_turn if command.pending else None,
            outcome=outcome, pending=reply.pending if clarification else None,
        ))
    return fence.service.complete_turn(result)


class HiddenCommit(str):
    """The owner verified publication but cannot expose the original edge."""


class GraphReceiptUnavailable(RuntimeError):
    """The owner could not finish verification. Keep the same operation for another read."""


class GraphWriteUnverified(RuntimeError):
    """The durable outcome must be checked with the same turn identity."""


@dataclass(frozen=True)
class CommittedGraphWrite:
    text: str
    receipt: ConversationGraphWriteReceipt


def execute(command, *, principal, world_id: str, turn_id: str, **context) -> str | CommittedGraphWrite:
    identity = _identity(world_id, turn_id, step=command.step)
    try:
        return pi_graph_connect.execute(command, identity, principal, **context)
    except explorer.NativeGraphExplorerError as exc:
        pi_graph_connect.record_action(context.get("observe"), identity,
                                       "rejected" if exc.status < 500 else "unknown", tool=command.tool)
        if exc.status < 500:
            return f"The Graph change was rejected. {exc}"
        raise GraphWriteUnverified("I couldn't verify the Graph change. The original operation is saved for verification.") from exc


def _identity(world_id, turn_id, *, step=None):
    if step:
        turn_id = f"{turn_id}:{step}"
    operation_id = str(uuid5(NAMESPACE_URL, f"buddy:conversation-graph:{world_id}:{turn_id}"))
    return NativeGraphExplorerOperationRequest(managed_world_id=world_id, operation_id=operation_id)


def recover_committed(command, *, principal, world_id, turn_id):
    """Only the original Graph owner can attest this commit. Never prepare or confirm here."""
    try:
        identity = _identity(world_id, turn_id, step=command.step)
        recovering = isinstance(command, pi_graph_connect.ConnectRecovery)
        checks = {"resume": True, "expected_kind": command.kind} if recovering else {}
        result = explorer.operation(identity, principal, receipt_only=True, **checks)
        if recovering and (result["status"] in {"prepared", "rejected"} or result.get("recovery_action") in {
                "retry_prepare", "retry_confirm"}):
            # Only the newly fenced owner may resume this journal entry.
            return None
    except explorer.NativeGraphExplorerError as exc:
        if exc.status >= 500 or exc.status in (408, 429):
            raise GraphReceiptUnavailable("Graph receipt lookup unavailable") from exc
        raise GraphWriteUnverified("No confirmed Graph receipt") from exc
    if result["status"] != "committed":
        raise GraphWriteUnverified("No confirmed Graph receipt")
    return committed_reply(result, command.tool)


def committed_reply(result, tool):
    if tool == "graph_add":
        node_id = result.get("created_node_id")
        node = next((n for n in result["graph"]["graph"]["nodes"] if n["id"] == node_id), None) if node_id else None
        if not node:
            return "The object was committed. It isn't visible in the current Graph view."
        return CommittedGraphWrite(f'Saved in Graph — {node["name"]}.',
            ConversationGraphWriteReceipt(node_id=node_id, assertion_id=None))
    assertion = result.get("assertion_id")
    atomic = tool == "graph_create_and_connect"
    if atomic and not (assertion and result.get("created_node_id")):
        return "The object and connection were committed. Both records aren't visible together in Graph."
    if assertion:
        graph = result["graph"]["graph"]
        edge = next(e for e in graph["edges"] if e["id"] == assertion)
        names = {node["id"]: node["name"] for node in graph["nodes"]}
        source, target = edge["source_id"], edge["target_id"]
        node_id = result["created_node_id"] if atomic else source
        if node_id not in (source, target):
            raise GraphWriteUnverified("The saved object doesn't match the connection.")
        label = "Saved in one Graph commit" if atomic else "Saved in Graph"
        return CommittedGraphWrite(
            f'{label} — {names[source]} → {edge["predicate"]} → {names[target]}.',
            ConversationGraphWriteReceipt(node_id=node_id, assertion_id=assertion))
    return HiddenCommit("The connection was committed. It isn't visible in the current Graph view.")
