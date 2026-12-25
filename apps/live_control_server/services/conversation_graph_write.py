"""Execute an explicit, bounded Graph command from the current user message."""

from dataclasses import dataclass, replace
from uuid import NAMESPACE_URL, uuid5

from fastapi import HTTPException

from application_state.agent_conversation.conversation_objective import Dispatch, Transition, actor_key
from application_state.agent_conversation.types import ConversationGraphWriteReceipt, VerifiedChange
from apps.live_control_server.models.native_graph_explorer import (
    NativeGraphExplorerOperationRequest,
)

from .conversation_opening import Binding, EffectUnverified, ReceiptUnavailable, Recovery, Resolution
from .pi_world_loop import AskUser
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
        and not request.plan_requested_operation and not request.clarification_choice
        and not request.reviewed_step and not request.native_statement_selection
    )


async def resolve_question(adapter, calls, transport, pending, instruction):
    """Interpret only a free answer with an open domain choice."""
    fence = adapter.fence
    turn = fence.turn
    action = pi_graph_connect.GraphAction(
        {}, None, _identity(turn.world_id, str(turn.turn_id), step=pi_graph_connect.ConnectOperation.step),
        adapter.native_principal, fence.renewer.renew_now, fence.trace, calls, transport,
        adapter.context_capture.observe if adapter.context_capture else None, question_turn=pending.question_turn)
    return await pi_graph_connect.classify_continuation(action, pending, turn.turn_id, turn.user_text)


def _start_connect(adapter, turn, decision, state, dialogue, calls, transport, *, run_action=None):
    baseline = adapter.request.conversation_baseline
    answer = baseline and baseline.question_answer
    command = pi_graph_connect.ConnectRequest(
        turn.user_text, tuple(dialogue), turn.turn_id, state[0], state[1], decision, preview=state[2],
        dispatch=Dispatch(capability=pi_graph_connect.CONNECT.key,
                          turn_id=turn.turn_id, attempt=turn.attempt),
        choice_key=str(answer.key) if answer and answer.action == "select" else None,
    )
    return complete_claim(
        adapter.fence, command, principal=adapter.native_principal, calls=calls,
        transport=transport, capture=adapter.context_capture, run_action=run_action,
    )


def journal_step(root, command):
    from functools import partial
    return Recovery(command.tool, root, partial(recover_committed, command, turn_id=str(root)),
                    partial(complete_claim, command=command))


def undo_connection(conn, world, turn, root, principal, key):
    from application_state.agent_conversation.types import InverseReceipt
    from application_state.errors import ApplicationStateConflictError, ApplicationStateUnavailableError
    from psycopg.types.json import Jsonb

    row = conn.execute(
        "SELECT receipt FROM agent.turn_graph_write WHERE turn_id=%s AND root_turn_id=%s FOR UPDATE",
        (turn, root),
    ).fetchone()
    if not row or not row[0]:
        raise ApplicationStateConflictError("No verified change is available")
    saved = ConversationGraphWriteReceipt.model_validate(row[0])
    if not saved.change:
        raise ApplicationStateConflictError("No verified change is available")
    if saved.change.undo:
        return saved.change.undo
    try:
        epoch = explorer.withdraw_connection(
            _identity(world, root, step=pi_graph_connect.ConnectOperation.step), principal,
            source_id=saved.node_id, assertion_id=saved.assertion_id)
    except explorer.NativeGraphExplorerError as exc:
        if exc.status >= 500:
            raise ApplicationStateUnavailableError("Check Undo again.") from exc
        raise ApplicationStateConflictError("Undo unavailable. Check the current record.") from exc
    inverse = InverseReceipt(operation_id=key, receipt=str(epoch))
    conn.execute(
        """UPDATE agent.turn_graph_write SET receipt=jsonb_set(receipt,'{change,undo}',%s)
           WHERE turn_id=%s AND root_turn_id=%s""",
        (Jsonb(inverse.model_dump(mode="json")), turn, root),
    )
    return inverse


CONNECT_BINDING = Binding(pi_graph_connect.CONNECT, can_connect, resolve_question, _start_connect,
                          lambda root: journal_step(root, pi_graph_connect.ConnectRecovery()), undo_connection)


def _creation_binding(spec, command_type, parse):
    def start(adapter, turn, decision, state, dialogue, calls, transport, *, run_action=None):
        # Bind only the selected operation. A failed extraction never authorizes
        # a different tool or a partial save of a compound instruction.
        command = parse(turn.user_text, tuple(dialogue))
        grant = Dispatch(capability=spec.key, turn_id=turn.turn_id, attempt=turn.attempt)
        return complete_claim(adapter.fence, replace(command, dispatch=grant), principal=adapter.native_principal,
                              calls=calls, transport=transport, capture=adapter.context_capture, run_action=run_action)

    def recover(root):
        return journal_step(root, pi_graph_connect.CreationRecovery(spec.key, command_type.kind, command_type.step))

    return Binding(spec, can_connect, None, start, recover, None,
                   can_start=lambda adapter: adapter.request.retry_of is None)


CREATION_BINDINGS = (
    _creation_binding(pi_graph_connect.ADD, pi_graph_connect.AddRequest, pi_graph_connect.selected_add),
    _creation_binding(pi_graph_connect.CREATE_CONNECTED, pi_graph_connect.ConnectedRequest,
                      pi_graph_connect.selected_connected),
)


def complete_claim(fence, command, *, principal, calls, transport, capture=None, verified_reply=None, run_action=None):
    """One fenced execution, receipt and failure path, including resumed writes."""
    from application_state.agent_conversation.types import TurnFailure, TurnResult
    from .agent_context_trace_collector import ContextTraceCollector
    from .agent_turn_service import AgentTurnServiceError, ApplicationStateError

    current = fence.turn
    root = str(current.effect_root)
    try:
        try:
            capture = capture or ContextTraceCollector(fence)
            context = dict(renew=fence.renewer.renew_now, trace=fence.trace, calls=calls,
                           transport=transport, observe=capture.observe)
            if run_action:
                context["run_action"] = run_action
            if verified_reply is not None:
                identity = _identity(current.world_id, root, step=command.step)
                pi_graph_connect.record_action(capture.observe, identity, "recovered", verified_reply, tool=command.tool)
                if getattr(command, "link", None) or getattr(verified_reply, "has_dependent_connection", False):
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
    clarification = isinstance(reply, AskUser)
    result = TurnResult(
        world_id=current.world_id, conversation_id=current.conversation_id,
        turn_id=current.turn_id, expected_revision=current.revision,
        assistant_text=reply.text if clarification or isinstance(reply, CommittedGraphWrite) else reply,
        graph_write_receipt=reply.receipt if isinstance(reply, CommittedGraphWrite) else None,
    )
    def resolved(completed):
        if not run_action:
            return completed
        if isinstance(reply, (HiddenCommit, CommittedGraphWrite)):
            return Resolution(completed, "committed")
        return Resolution(completed, "question" if clarification and reply.pending else "declined")

    if isinstance(command, pi_graph_connect.ConnectOperation):
        if isinstance(reply, HiddenCommit):
            return resolved(fence.service.complete_unlinked_connect(result, outcome="committed"))
        if isinstance(reply, pi_graph_connect.RejectedWrite):
            return resolved(fence.service.complete_unlinked_connect(result, outcome="rejected"))
    if isinstance(command, pi_graph_connect.ConnectRequest) and (clarification or command.answer_to):
        outcome = ("question" if reply.pending else "cancelled") if clarification else (
            "committed" if result.graph_write_receipt else "rejected"
        )
        return resolved(fence.service.complete_objective_turn(result, Transition(
            capability=command.tool, actor_key=actor_key(principal.subject),
            previous_question=command.answer_to,
            outcome=outcome, pending=reply.pending if clarification else None,
        )))
    return resolved(fence.service.complete_turn(result))


class HiddenCommit(str):
    """The owner verified publication but cannot expose the original edge."""


class GraphReceiptUnavailable(ReceiptUnavailable):
    """The owner could not finish verification. Keep the same operation for another read."""


class GraphWriteUnverified(EffectUnverified):
    """The durable outcome must be checked with the same turn identity."""


@dataclass(frozen=True)
class CommittedGraphWrite:
    text: str
    receipt: ConversationGraphWriteReceipt
    has_dependent_connection: bool = False


def execute(command, *, principal, world_id: str, turn_id: str, **context) -> str | CommittedGraphWrite:
    identity = _identity(world_id, turn_id, step=command.step)
    dispatch = getattr(command, "dispatch", None)
    if dispatch:
        if (dispatch.capability != command.tool or getattr(command, "turn_id", dispatch.turn_id) != dispatch.turn_id
                or str(dispatch.turn_id) != turn_id):
            raise ValueError("Graph authorization belongs to a different operation")
    try:
        return pi_graph_connect.execute(command, identity, principal, **context)
    except HTTPException as exc:
        # Hosted access is rechecked after dispatch. A denial cannot prove
        # rejection. Release the fenced claim through the normal failure path.
        pi_graph_connect.record_action(context.get("observe"), identity, "unknown", tool=command.tool)
        raise GraphWriteUnverified("I couldn't verify the Graph change. Keep the original operation ID.") from exc
    except explorer.NativeGraphExplorerError as exc:
        rejected = exc.status < 500 and not isinstance(exc, explorer.NativeGraphOutcomeUnverified)
        pi_graph_connect.record_action(context.get("observe"), identity,
                                       "rejected" if rejected else "unknown", tool=command.tool)
        if rejected:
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
        recovering = isinstance(command, (pi_graph_connect.ConnectRecovery, pi_graph_connect.CreationRecovery))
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
        creation = result.get("creation")
        if isinstance(creation, explorer.AdmittedGraphCreation):
            return CommittedGraphWrite(f"Saved in Graph — {creation.name}.",
                ConversationGraphWriteReceipt(node_id=creation.node_id, assertion_id=None))
        node_id = result.get("created_node_id")
        node = next((n for n in result["graph"]["graph"]["nodes"] if n["id"] == node_id), None) if node_id else None
        if not node:
            return HiddenCommit("The object was committed. It isn't visible in the current Graph view.")
        return CommittedGraphWrite(f'Saved in Graph — {node["name"]}.',
            ConversationGraphWriteReceipt(node_id=node_id, assertion_id=None))
    connection = result.get("connection")
    if tool == pi_graph_connect.CONNECT.key and isinstance(connection, explorer.AdmittedGraphConnection):
        fact = " → ".join((connection.source_name, connection.predicate, connection.target_name))
        return CommittedGraphWrite(
            f"Saved in Graph — {fact}.",
            ConversationGraphWriteReceipt(node_id=connection.source_id,
                assertion_id=connection.assertion_id, change=VerifiedChange(before=None, after=fact)))
    assertion = result.get("assertion_id")
    atomic = tool == "graph_create_and_connect"
    connected = result.get("connected_creation")
    if atomic and isinstance(connected, explorer.AdmittedGraphConnectedCreation):
        fact = " → ".join((connected.source_name, connected.predicate, connected.target_name))
        return CommittedGraphWrite(
            f"Saved in one Graph commit — {fact}.",
            ConversationGraphWriteReceipt(node_id=connected.node_id, assertion_id=connected.assertion_id),
            has_dependent_connection=result.get("has_dependent_connection") is True)
    if atomic and not (assertion and result.get("created_node_id")):
        return HiddenCommit("The object and connection were committed. Both records aren't visible together in Graph.")
    if assertion:
        graph = result["graph"]["graph"]
        edge = next(e for e in graph["edges"] if e["id"] == assertion)
        names = {node["id"]: node["name"] for node in graph["nodes"]}
        source, target = edge["source_id"], edge["target_id"]
        node_id = result["created_node_id"] if atomic else source
        if node_id not in (source, target):
            raise GraphWriteUnverified("The saved object doesn't match the connection.")
        label = "Saved in one Graph commit" if atomic else "Saved in Graph"
        fact = " → ".join((names[source], edge["predicate"], names[target]) if atomic
                           else result["connection_at_commit"])
        # Connect rejects an existing tuple before reservation. Only the owner
        # can return the new assertion after verifying the exact native child.
        change = VerifiedChange(before=None, after=fact) if tool == pi_graph_connect.CONNECT.key else None
        return CommittedGraphWrite(
            f'{label} — {fact}.',
            ConversationGraphWriteReceipt(node_id=node_id, assertion_id=assertion, change=change),
            has_dependent_connection=atomic and result.get("has_dependent_connection") is True)
    return HiddenCommit("The connection was committed. It isn't visible in the current Graph view.")
