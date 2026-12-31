"""Offer a new objective only after resolving the admitted World question."""

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

from application_state.agent_conversation.conversation_objective import actor_key
from application_state.agent_conversation.surface_action_catalog import Capability


@dataclass(frozen=True)
class Binding:
    capability: Capability
    eligible: Callable
    resolve: Callable | None
    execute: Callable
    recover: Callable
    undo: Callable | None
    can_start: Callable | None = None

    def allows(self, request, principal, *, start=None):
        """Only new operations require a start check. Every path needs eligibility."""
        baseline = getattr(request, "conversation_baseline", None)
        if (getattr(baseline, "retry_discussion", None)
                or getattr(getattr(request, "working_text", None), "chat_about_selection", None)
                or request.surface.surface_id not in self.capability.surfaces):
            return False
        try:
            return (self.eligible(request, principal)
                    and (start is None or self.can_start is None or self.can_start(start)))
        except Exception as exc:
            # Eligibility may inspect private state. Never include the exception message.
            logging.getLogger(__name__).warning("World action check failed for %s (%s)",
                                                self.capability.key, type(exc).__name__)
            return False


@dataclass(frozen=True)
class Resolution:
    """An owner's receipt after the transaction closes. No arguments can be replayed from it."""
    turn: object
    outcome: str


class ReceiptUnavailable(RuntimeError):
    """The owner cannot currently read its journal."""


class EffectUnverified(RuntimeError):
    """Inspection cannot establish the outcome of this operation."""


@dataclass(frozen=True)
class Recovery:
    tool: str
    root: UUID
    inspect: Callable
    resume: Callable


def _registered_owner(owner, principal):
    from application_state.errors import ApplicationStateConflictError

    binding = next((b for b in bindings() if owner and b.capability.key == owner.capability), None)
    if (not binding or owner.grant != "instruction" or not principal
            or owner.actor != actor_key(principal.subject)):
        raise ApplicationStateConflictError("This operation is unavailable under the current authority")
    return binding


def undo_action(world, conversation, turn, principal, *, required_capability=None):
    """The URL identifies a saved turn. The client never supplies inverse arguments."""
    from uuid import uuid5
    from application_state.agent_conversation.conversation_objective import effect_owner
    from application_state.errors import ApplicationStateConflictError, ApplicationStateError
    from application_state.unit_of_work import checked_unit_of_work

    with checked_unit_of_work() as conn:
        if not conn.execute(
            """SELECT 1 FROM agent.turn t JOIN agent.conversation c USING (conversation_id, world_id)
               WHERE t.world_id=%s AND t.conversation_id=%s AND t.turn_id=%s
                 AND t.status='completed' AND c.status <> 'trashed'
               FOR UPDATE OF t FOR SHARE OF c""", (world, conversation, turn),
        ).fetchone():
            raise ApplicationStateConflictError("The original saved turn is unavailable")
        owner = effect_owner(conn, world, turn)
        binding = _registered_owner(owner, principal)
        if required_capability is not None and binding.capability.key != required_capability:
            raise ApplicationStateError("This inverse requires the World owner.", status_code=403)
        if binding.undo is None:
            raise ApplicationStateConflictError("This operation has no inverse")
        key = uuid5(owner.root, f"undo:{owner.capability}")
        receipt = binding.undo(conn, world, turn, owner.root, principal, key)
        if receipt.operation_id != key:
            raise ApplicationStateConflictError("The owner returned a different inverse")
        return receipt


def recovery(owner, request, principal):
    """Resolve only the recorded registration. A withdrawn owner cannot fall through to discovery."""
    from application_state.errors import ApplicationStateConflictError

    binding = _registered_owner(owner, principal)
    if not binding.allows(request, principal):
        raise ApplicationStateConflictError("This operation cannot resume under the current authority")
    step = binding.recover(owner.root)
    if step.root != owner.root or step.tool != owner.capability:
        raise ApplicationStateConflictError("The owner returned a different operation")
    return step


def bindings():
    from .conversation_graph_write import CONNECT_BINDING, CREATION_BINDINGS
    from .conversation_roster_action import PREPARE_BINDING

    from .conversation_passage import PASSAGE_BINDING
    from .conversation_document import DOCUMENT_BINDING
    from .conversation_document_edit import EDIT_BINDING
    from .conversation_document_undo import UNDO_BINDING
    from .conversation_loose_ends import OPPORTUNITIES_BINDING

    return (CONNECT_BINDING, PREPARE_BINDING, PASSAGE_BINDING, *CREATION_BINDINGS, OPPORTUNITIES_BINDING,
            DOCUMENT_BINDING, EDIT_BINDING, UNDO_BINDING)


def available(adapter):
    if getattr(adapter.request, "_admission", None) is None:
        return ()
    principal = getattr(adapter, "native_principal", None)
    return tuple(binding.capability.key for binding in bindings()
                 if binding.allows(adapter.request, principal, start=adapter))


def pending_offer(adapter, candidates, examined_candidates):
    """World and Run can transfer only before source acquisition."""
    from application_state.agent_conversation.native_context import NativePlayWorldPendingV1

    if type(adapter.native_query) is not NativePlayWorldPendingV1 or candidates or examined_candidates:
        return ()
    return available(adapter)


def registered_actions(adapter, menu):
    """Issue an exact label and owner pair for each admitted operation."""
    from application_state.agent_conversation.surface_action_catalog import CAPABILITIES
    actions = []
    pending = getattr(getattr(adapter.request, "_admission", None), "question_capability", None)
    for capability in CAPABILITIES.values():
        for label in (capability.key, capability.preview_key if capability.proposal_type else None):
            if label and label in menu:
                actions.append(dict(work=label, owner=capability.key))
        if pending == capability.key:
            actions.append(dict(work=None, owner=capability.key))
    return actions


def selected(event, *, work=...):
    """A recorded choice remains an action even if its runtime binding disappears."""
    from application_state.agent_conversation.surface_action_catalog import CAPABILITIES, opening_choice

    choice = opening_choice(event)
    owner = next((c for c in CAPABILITIES.values() if type(event) is c.reply_type
                  or choice == c.key or (c.proposal_type and choice == c.preview_key)), None)
    if owner and work is not ... and (choice != work or (work is None) != (type(event) is owner.reply_type)):
        return None
    return owner


def dispatch(adapter, event, dialogue, calls, transport, *, receipt=False, run_action=None):
    capability = selected(event)
    admission = getattr(adapter.request, "_admission", None)
    if capability is not None and admission is not None:
        binding = next((b for b in bindings() if b.capability is capability), None)
        principal = adapter.native_principal
        continuation = event if type(event) is capability.reply_type else None
        if binding and binding.allows(adapter.request, principal, start=None if continuation else adapter):
            return _claim_and_dispatch(binding, adapter, event, dialogue, calls, transport, receipt, run_action)
        authorize = getattr(adapter, "authorize_conversation", None)
        if callable(authorize) and getattr(principal, "role", None) == "gm":
            turn = _decline_unavailable(adapter, capability, event, continuation, authorize, calls)
            return Resolution(turn, "declined") if receipt else turn

    from .agent_turn_service import AgentTurnServiceError
    raise AgentTurnServiceError("This operation is unavailable.",
                                code="conversation_action_denied", status_code=403)


def _decline_unavailable(adapter, capability, event, continuation, authorize, calls):
    from fastapi import HTTPException
    from .agent_turn_service import AgentTurnServiceError, _require_fresh_execution_append

    admission = adapter.request._admission
    try:
        if authorize(admission.world_id) is not None:
            raise HTTPException(status_code=403)
    except HTTPException as exc:
        raise AgentTurnServiceError("Conversation access is unavailable.",
            code="conversation_access_unavailable", status_code=exc.status_code, provider_dispatched=bool(calls)) from exc

    # Record the decision and its rejection together. No owner gets a live claim.
    transfer = adapter.fence.commit("claim_capability", capability_key=capability.key,
        observation_id=None if continuation else event.event_id, continuation=continuation,
        actor=actor_key(adapter.native_principal.subject), admission=admission, unavailable=True)
    adapter.turn = _require_fresh_execution_append(transfer[:2])
    adapter.fence.stop()
    adapter.fence = None
    return adapter.turn


def _claim_and_dispatch(binding, adapter, event, dialogue, calls, transport, receipt, run_action):
    from .agent_turn_service import _require_fresh_execution_append

    fence = adapter.fence
    decision = event if type(event) is binding.capability.reply_type else None
    transfer = fence.commit("claim_capability", capability_key=binding.capability.key,
                            observation_id=None if decision else event.event_id,
                            continuation=decision, actor=actor_key(adapter.native_principal.subject),
                            admission=adapter.request._admission)
    turn = _require_fresh_execution_append(transfer[:2])
    try:
        if turn.status == "completed":
            fence.stop()
            result = Resolution(turn, "declined")
        else:
            options = dict(run_action=run_action) if run_action else {}
            result = binding.execute(adapter, turn, decision, transfer[2], dialogue, calls, transport, **options)
        adapter.turn = result.turn if isinstance(result, Resolution) else result
        return result if receipt else adapter.turn
    finally:
        adapter.fence = None


async def resolve_question(adapter, calls, transport):
    from application_state.errors import ApplicationStateConflictError

    request = adapter.request
    admission = request._admission
    fence = adapter.fence
    turn = fence.turn
    if (turn.world_id != admission.world_id or turn.conversation_id != admission.conversation.conversation_id
            or actor_key(adapter.native_principal.subject) != admission.actor):
        raise ApplicationStateConflictError("The claimed turn does not own this question")
    answer = request.conversation_baseline.question_answer
    owner = next((b for b in bindings() if b.capability.key == admission.question_capability), None)
    if owner is None or not owner.allows(request, adapter.native_principal):
        if answer is None:
            return None
        raise ApplicationStateConflictError("The owner of this question is unavailable")
    pending, instruction = adapter.service.pending_objective(turn, admission.actor)
    if pending is None or pending.question_turn != admission.question_turn:
        raise ApplicationStateConflictError("The pending question changed before classification")
    if not owner.capability.owns(pending):
        raise ApplicationStateConflictError("Wrong question owner")
    reply = owner.capability.reply_type
    if answer:
        if answer.question_turn != pending.question_turn:
            raise ApplicationStateConflictError("The question has changed")
        if answer.action == "select":
            return pending.selection(question_turn=answer.question_turn, key=str(answer.key), turn_id=turn.turn_id)
        if answer.action in {"cancel", "reject", "search", "apply"}:
            return reply(question_turn=pending.question_turn, turn_id=turn.turn_id, change=answer.action)
    # An unbound follow-up belongs to the latest exchange. A retained preview
    # stays clickable, but cannot take an acceptance away from a newer offer.
    if type(pending) is owner.capability.proposal_type and admission.observed_reply_id != pending.question_turn:
        return None
    if turn.user_text == instruction:
        return reply(question_turn=pending.question_turn, turn_id=turn.turn_id, change="unresolved")
    return await owner.resolve(adapter, calls, transport, pending, instruction)



@dataclass
class Opening:
    adapter: object
    calls: list
    claim: object = None

    def pending(self):
        request = self.adapter.request
        admission = getattr(request, "_admission", None)
        if admission is None or admission.question_turn is None or request.retry_of:
            return False
        # An explicit control must go through resolve_question even if its owner
        # disappeared after admission. It must never become a new instruction.
        if getattr(getattr(request, "conversation_baseline", None), "question_answer", None):
            return True
        return any(b.capability.key == admission.question_capability and b.allows(
            request, self.adapter.native_principal) for b in bindings())


class PendingOpening:
    """Pause the real SDK envelope before authorization, only when a claim needs it.

    No provider attempt is authorized for preparation. A new request releases
    the original envelope. A continuation discards it before any dispatch.
    """

    def __init__(self, opening, transport, authorize, record):
        self.opening = opening
        self.transport = transport
        self.authorize = authorize
        self.record = record
        self.waiting = None
        self.prepared = None
        self.consumed = False

    async def authorize_wire(self, prepared):
        if self.waiting is not None:
            self.prepared = prepared
            self.ready.set_result(prepared)
            await self.waiting
            self.prepared = None
        return await self.authorize(prepared)

    async def record_wire(self, event):
        if event.request is self.prepared and event.outcome == "known_not_sent":
            return True
        return await self.record(event)

    async def decide(self, request):
        if self.consumed:
            return await self.client.decide(request)
        self.consumed = True
        opening = self.opening
        if opening.adapter.fence is not None:
            answer = await resolve_question(opening.adapter, opening.calls, self.transport)
            if answer is not None:
                return answer
            return await self.client.decide(request)

        loop = asyncio.get_running_loop()
        self.ready = loop.create_future()
        self.waiting = loop.create_future()
        task = asyncio.create_task(self.client.decide(request))
        try:
            done, _ = await asyncio.wait((task, self.ready), return_when=asyncio.FIRST_COMPLETED)
            if task in done:
                return await task
            opening.claim(self.ready.result())
            answer = await resolve_question(opening.adapter, opening.calls, self.transport)
            if answer is not None:
                return answer
            self.waiting.set_result(None)
            return await task
        finally:
            if not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    if not task.cancelled():
                        raise
            self.waiting = None
            self.prepared = None

    async def aclose(self):
        await self.client.aclose()
