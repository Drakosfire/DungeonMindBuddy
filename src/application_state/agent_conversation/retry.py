"""Explicit retry admission and read-only lineage; never resets a provider claim."""

import json
from typing import Literal
from uuid import UUID, NAMESPACE_URL, uuid4, uuid5
from pydantic import Field
from application_state.errors import (
    ApplicationStateConflictError,
    ApplicationStateNotFoundError,
    ApplicationStateValidationError,
)
from application_state.unit_of_work import unit_of_work
from . import repository as repo
from .types import (
    StrictModel,
    Turn,
    BuildGraphIntentV1,
    BuildGraphContextReceiptV1,
    ProviderAttemptAuthorizedEventV1,
    ProviderOutcomeEventV1,
)


from .authored_graph_references import AuthoredReferenceInput


class RetryUnavailableError(ApplicationStateConflictError):
    """A new retry was refused before acceptance or provider authorization."""


class AuthoringRetryRequiredError(RetryUnavailableError):
    """Retained no-write replay is unavailable; capture fresh authoring authority."""


class RetryContext(StrictModel):
    world_id: str
    conversation_id: UUID
    turn_id: UUID
    revision: int = Field(strict=True, ge=1)
    root_id: UUID
    predecessor_id: UUID | None
    successor_id: UUID | None
    ordinal: int = Field(strict=True, ge=0)
    eligible: bool
    author_interaction: Literal["select_passage"] | None = None
    reference_image_id: UUID | None = None
    reason: Literal[
        "ready",
        "not_terminal",
        "unknown_outcome",
        "existing_result",
        "reviewed_step",
        "retried",
        "inactive",
        "unverified",
        "send_again",
    ]


class RetryContextV2(RetryContext):
    schema_: Literal['dmb_turn_retry_context_row_v2'] = Field(default='dmb_turn_retry_context_row_v2', alias='schema')
    authored_references: AuthoredReferenceInput


def _incoming_edge(conn, turn):
    return conn.execute(
        "SELECT root_id,predecessor_id,ordinal FROM agent.turn_retry WHERE successor_id=%s AND world_id=%s AND conversation_id=%s",
        (turn.turn_id, turn.world_id, turn.conversation_id),
    ).fetchone()


def _edges(conn, turn):
    incoming = _incoming_edge(conn, turn)
    outgoing = conn.execute(
        "SELECT successor_id FROM agent.turn_retry WHERE predecessor_id=%s AND world_id=%s AND conversation_id=%s",
        (turn.turn_id, turn.world_id, turn.conversation_id),
    ).fetchone()
    return incoming, outgoing


def _require_no_newer_conversation_turn(conn, turn):
    """Caller holds the conversation lock through automatic admission."""
    if conn.execute(
        "SELECT 1 FROM agent.turn WHERE world_id=%s AND conversation_id=%s AND sequence>%s LIMIT 1",
        (turn.world_id,turn.conversation_id,turn.sequence),
    ).fetchone():
        raise RetryUnavailableError("Newer conversation work exists; automatic recovery was not sent")


def read_automatic_retry_accounting(conn, *, world_id, conversation_id, turn_id):
    """Resolve a scoped turn's root and observe its consumed automatic edge.

    This snapshot is accounting only: it does not lock the root, prove that an
    effect is absent, or authorize a successor. A future producer must perform
    admission and consume the allowance in its own guarded transaction.
    """
    from application_state.errors import ApplicationStateIntegrityError

    row = conn.execute(
        """
        SELECT COALESCE(incoming.root_id, turn_row.turn_id),
            EXISTS (
                SELECT 1 FROM agent.turn_retry root_incoming
                WHERE root_incoming.world_id = turn_row.world_id
                  AND root_incoming.conversation_id = turn_row.conversation_id
                  AND root_incoming.successor_id = COALESCE(incoming.root_id, turn_row.turn_id)
            ),
            EXISTS (
                SELECT 1 FROM agent.turn_retry automatic
                WHERE automatic.world_id = turn_row.world_id
                  AND automatic.conversation_id = turn_row.conversation_id
                  AND automatic.root_id = COALESCE(incoming.root_id, turn_row.turn_id)
                  AND automatic.recovery_kind = 'automatic_v1'
            )
        FROM agent.turn turn_row
        JOIN agent.turn_reference primary_work
          ON primary_work.turn_id = turn_row.turn_id
         AND primary_work.reference_role = 'primary'
         AND primary_work.resolution = 'resolved' AND primary_work.kind = 'build'
        LEFT JOIN agent.turn_retry incoming
          ON incoming.world_id = turn_row.world_id
         AND incoming.conversation_id = turn_row.conversation_id
         AND incoming.successor_id = turn_row.turn_id
        JOIN agent.turn root_turn
          ON root_turn.turn_id = COALESCE(incoming.root_id, turn_row.turn_id)
         AND root_turn.world_id = turn_row.world_id
         AND root_turn.conversation_id = turn_row.conversation_id
         AND root_turn.surface_resolution = 'resolved' AND root_turn.surface_id = 'build'
        JOIN agent.turn_reference root_work
          ON root_work.turn_id = root_turn.turn_id
         AND root_work.reference_role = 'primary'
         AND root_work.resolution = 'resolved' AND root_work.kind = 'build'
        WHERE turn_row.world_id = %s AND turn_row.conversation_id = %s
          AND turn_row.turn_id = %s AND turn_row.surface_resolution = 'resolved'
          AND turn_row.surface_id = 'build'
        """,
        (world_id, conversation_id, turn_id),
    ).fetchone()
    if row is None:
        raise ApplicationStateNotFoundError("Retry turn unavailable in this conversation")
    root_id, root_has_predecessor, consumed = row
    if root_has_predecessor:
        raise ApplicationStateIntegrityError("Retry lineage root has a predecessor")
    return root_id, consumed


def _native_action(execution):
    from .build_draft_context import native_build_action
    return native_build_action(execution) if execution is not None else None


def _references(execution):
    from .authored_graph_references import capture,policy_enabled,native_references
    if _native_action(execution) is not None:
        return native_references(execution)
    return capture(execution).references if execution is not None and policy_enabled(execution.policy) else None


def _placement_refusal_attempts(events, opening, decision, controller_identity, allowed):
    """Recognize the exact decision-only paths to a missing destination."""
    from .native_execution import BuildSourceScopeAuthorizedV1
    from .types import BuildOpeningIntentSelectedV1

    prefix = events[:-1]
    if all(type(event) in allowed for event in prefix):
        return (opening.provider_attempt_id,) if decision.controller_attempt_id == opening.provider_attempt_id else ()

    split_allowed = (*allowed, BuildOpeningIntentSelectedV1, BuildSourceScopeAuthorizedV1)
    if any(type(event) not in split_allowed for event in prefix):
        return ()
    intents = [event for event in prefix if type(event) is BuildOpeningIntentSelectedV1]
    scopes = [event for event in prefix if type(event) is BuildSourceScopeAuthorizedV1]
    if len(intents) != 1 or len(scopes) != 1:
        return ()
    intent, scope = intents[0], scopes[0]
    if (not opening.sequence < intent.sequence < scope.sequence < decision.sequence
            or intent.controller_attempt_id != opening.provider_attempt_id
            or intent.controller_envelope_sha256 != opening.envelope_sha256
            or intent.requested_work != decision.requested_work
            or scope.opening_intent_event_id != intent.event_id
            or scope.provider_attempt_id == opening.provider_attempt_id
            or (scope.provider, scope.model, scope.api_mode) != controller_identity
            or decision.controller_attempt_id != scope.provider_attempt_id
            or decision.controller_envelope_sha256 != scope.envelope_sha256):
        return ()
    return opening.provider_attempt_id, scope.provider_attempt_id


def _settled_observed_build_proposal(conn, turn, *, lock=False):
    """Prove a later observed Build writer ended with one unapplied proposal.

    The unlocked result is advisory. Admission must retain the locked owner
    transaction and independently validate the fresh page capability and access.
    This predicate does not authorize an automatic attempt.
    """
    from hashlib import sha256
    from uuid import NAMESPACE_URL, uuid5
    from .build_draft_context import context_record, validate_record
    from .build_intentional_response import selected_action
    from .native_context import SurfaceNativeContextReceiptV1
    from .native_execution import NativeBuildWriterAuthorizedV2
    from application_state.build_proposal.types import BuildProposalRecord

    execution = turn.graph_context_execution
    native = _native_action(execution) if execution is not None else None
    if (type(turn.graph_context_receipt) is not SurfaceNativeContextReceiptV1
            or execution is None or native is None or native.write_capability is None
            or native.intent.build_reference_image_id is not None
            or execution.context_receipt_sha256 != turn.graph_context_receipt.context_receipt_sha256):
        return False
    try:
        validate_record(context_record(execution).record, turn)
        choice = selected_action(execution)
        if choice.operation != "propose_build_insertion":
            return False
        writers = [event for event in execution.events if type(event) is NativeBuildWriterAuthorizedV2]
        if len(writers) != 1:
            return False
        writer = writers[0]
        outcomes = [event for event in execution.events
                    if isinstance(event, ProviderOutcomeEventV1)
                    and event.provider_attempt_id == writer.provider_attempt_id
                    and event.outcome == "response_received"]
        if len(outcomes) != 1:
            return False
        rows = conn.execute(
            "SELECT action_id, idempotency_key, payload FROM agent.build_proposal WHERE world_id=%s AND conversation_id=%s "
            "AND payload->'reservation'->'origin'->>'durable_turn_id'=%s"
            + (" FOR UPDATE" if lock else ""),
            (turn.world_id, turn.conversation_id, str(turn.turn_id)),
        ).fetchall()
        if len(rows) != 1 or rows[0][2].get("schema_version") != "dmb_build_document_proposal_v1":
            return False
        row_action_id, row_key, payload = rows[0]
        record = BuildProposalRecord.model_validate_json(json.dumps(payload))
        origin, reservation, authorization = record.reservation.origin, record.reservation, record.authorization
        if (record.action_id != row_action_id or record.action_id != row_key
                or record.action_id != reservation.idempotency_key
                or record.state != "failed" or record.proposal is not None or record.inserted_in_draft
                or not record.raw_response or authorization is None or origin is None
                or (reservation.basis.world_id, reservation.conversation_id) != (turn.world_id, turn.conversation_id)
                or origin.durable_turn_id != turn.turn_id or origin.turn_attempt != turn.attempt
                or turn.idempotency_key != uuid5(NAMESPACE_URL, f"dmb-agent-turn:{turn.world_id}:{origin.client_turn_id}")
                or (origin.broker_operation_id, origin.arguments_sha256) != (choice.broker_operation_id, choice.arguments_sha256)
                or reservation.instruction != turn.user_text
                or reservation.model_dump(mode="json", exclude={"instruction", "origin"})
                    != native.write_capability.model_dump(mode="json", exclude={"instruction", "origin", "draft_markdown", "boundary_editor_json"})
                or (authorization.provider_attempt_id, authorization.payload_sha256,
                    authorization.provider, authorization.model, authorization.api_mode)
                    != (writer.provider_attempt_id, writer.envelope_sha256,
                        writer.provider, writer.model, writer.api_mode)
                or sha256(record.raw_response.encode()).hexdigest() != outcomes[0].response_sha256):
            return False
        return conn.execute(
            "SELECT 1 FROM agent.build_proposal_review WHERE world_id=%s AND action_id=%s"
            + (" FOR UPDATE" if lock else ""),
            (turn.world_id, record.action_id),
        ).fetchone() is None
    except (ValueError, TypeError, AttributeError, KeyError):
        return False


def _settled(conn, turn, *, lock=False):
    if turn.status not in {"failed", "interrupted"} or turn.completion is not None:
        return "not_terminal"
    from .native_context import SurfaceNativeContextReceiptV1
    from .native_execution import uses_build_source_observation

    execution = turn.graph_context_execution
    native = _native_action(execution)
    observed_build = uses_build_source_observation(execution)
    shared = (not observed_build and type(turn.graph_context_receipt) is SurfaceNativeContextReceiptV1
        and native is not None)
    pending = (observed_build and native is not None and turn.graph_context_receipt is not None
        and execution.context_receipt_sha256 == turn.graph_context_receipt.context_receipt_sha256)
    placement_attempts = ()
    if pending:
        # Only the initial decision, before any selected work or side effect, is
        # covered here. Later pending executions must remain independently proven.
        from .types import BuildDraftContextCapturedV1, BuildRequestedWorkResolutionV1, ProviderAttemptAuthorizedEventV5
        from .build_draft_context import context_record, validate_record
        allowed = (BuildDraftContextCapturedV1, ProviderAttemptAuthorizedEventV5, ProviderOutcomeEventV1)
        authorizations = [event for event in execution.events if type(event) is ProviderAttemptAuthorizedEventV5]
        controller_identity = execution.policy.provider_roles.controller.identity()
        initial_controller = bool(authorizations) and all(
            event.context_phase == 'select'
            and (event.provider, event.model, event.api_mode) == controller_identity
            for event in authorizations)
        pending = initial_controller and all(type(event) in allowed for event in execution.events)
        decision = execution.events[-1] if execution.events else None
        if (initial_controller and len(authorizations) == 1
                and type(decision) is BuildRequestedWorkResolutionV1
                and decision.requested_work == "write_current_page"
                and decision.operation == "answer_from_sources"
                and decision.resolution.get("barrier") == "current_page_target_absent"
                and native.write_capability is None
                and native.intent.build_reference_image_id is None
                and _references(execution) is None):
            placement_attempts = _placement_refusal_attempts(
                execution.events, authorizations[0], decision, controller_identity, allowed,
            )
        if pending or placement_attempts:
            try:
                validate_record(context_record(execution).record, turn)
            except (ValueError, AttributeError):
                pending = False
                placement_attempts = ()
    send_again = bool(placement_attempts)
    observed_failed_proposal = (observed_build and not pending and not send_again
        and _settled_observed_build_proposal(conn, turn, lock=lock))
    if (not isinstance(turn.graph_context_receipt,BuildGraphContextReceiptV1) and not shared and not pending and not send_again
            and not observed_failed_proposal or turn.graph_context_execution is None):
        return 'unverified'
    if conn.execute(
        "SELECT 1 FROM agent.turn_reviewed_action WHERE turn_id=%s", (turn.turn_id,)
    ).fetchone():
        return "reviewed_step"
    events = turn.graph_context_execution.events
    outcomes = {
        e.provider_attempt_id: e.outcome
        for e in events
        if isinstance(e, ProviderOutcomeEventV1)
    }
    if any(
        outcomes.get(e.provider_attempt_id)
        not in {"response_received", "known_not_sent"}
        for e in events
        if isinstance(e, ProviderAttemptAuthorizedEventV1)
    ):
        return "unknown_outcome"
    if any(outcomes.get(attempt) != "response_received" for attempt in placement_attempts):
        return "unverified"
    from .rules_authority_events import (
        RulesExecutionV1,
        RulesProviderAuthorizedV1,
        RulesProviderOutcomeV1,
    )

    for payload, binding in conn.execute(
        "SELECT payload,accepted_binding FROM agent.turn_rules_execution WHERE turn_id=%s"
        + (" FOR UPDATE" if lock else ""),
        (turn.turn_id,),
    ).fetchall():
        rules = RulesExecutionV1.model_validate_json(json.dumps(payload))
        if (rules.scope.world_id, rules.scope.conversation_id, rules.scope.turn_id) != (
            turn.world_id,
            turn.conversation_id,
            turn.turn_id,
        ):
            return "unverified"
        if binding is not None or rules.state not in {"failed", "unused"}:
            return "existing_result"
        final = {
            e.provider_attempt_id: e.status
            for e in rules.events
            if isinstance(e, RulesProviderOutcomeV1)
        }
        if any(
            final.get(e.provider_attempt_id) not in {"answered", "tool_calls"}
            for e in rules.events
            if isinstance(e, RulesProviderAuthorizedV1)
        ):
            return "unknown_outcome"
    records = conn.execute(
        "SELECT payload FROM agent.build_proposal WHERE world_id=%s AND conversation_id=%s AND payload->'reservation'->'origin'->>'durable_turn_id'=%s"
        + (" FOR UPDATE" if lock else ""),
        (turn.world_id, turn.conversation_id, str(turn.turn_id)),
    ).fetchall()
    if send_again and records:
        return "existing_result"
    from application_state.build_proposal.types import BuildProposalRecord

    operations = [
        getattr(event, "operation", None)
        for event in events
        if event.kind
        in {"build_jev_action_selected_v1", "build_requested_work_resolved_v1"}
    ]
    role = getattr(
        getattr(turn.graph_context_execution.policy, "provider_roles", None),
        "writer",
        None,
    )
    writer_sent = role is not None and any(
        isinstance(event, ProviderAttemptAuthorizedEventV1)
        and (event.provider, event.model, event.api_mode)
        == (role.provider, role.model, role.api_mode)
        and outcomes.get(event.provider_attempt_id) == "response_received"
        for event in events
    )
    if (
        writer_sent
        and any(
            operation in {"propose_build_insertion", "prepare_build_image"}
            for operation in operations
        )
        and not records
    ):
        # A missing origin join is not proof that an old authoring operation had no effect.
        return "unverified"
    for (payload,) in records:
        if payload.get("schema_version") != "dmb_build_document_proposal_v1":
            return "existing_result"
        record = BuildProposalRecord.model_validate(payload)
        if (
            record.state != "failed"
            or record.proposal is not None
            or record.inserted_in_draft
        ):
            return "existing_result"
    return "send_again" if send_again else "ready"


def author_interaction(surface_id, work_kind, status, failure_code):
    """Project a saved host decision, never provider text or an edit grant."""
    if (surface_id, work_kind, status, failure_code) == (
        "build", "build", "interrupted", "build_compose_target_unavailable"
    ):
        return "select_passage"
    return None


def _supports_context(meta):
    return meta.provenance.surface_id == "build" and meta.provenance.primary_work.kind == "build"


def library_contexts(conn, world, conversation, turns):
    metadata = [getattr(turn, "envelope", turn) for turn in turns]
    ids = [meta.turn_id for meta in metadata if _supports_context(meta)]
    edges = {}
    if ids:
        edges = {
            turn_id: (
                (root, predecessor, ordinal) if root is not None else None,
                (successor,) if successor is not None else None,
            )
            for turn_id, root, predecessor, ordinal, successor in conn.execute(
                """
                SELECT page.id, i.root_id, i.predecessor_id, i.ordinal, o.successor_id
                FROM unnest(%s::uuid[]) AS page(id)
                LEFT JOIN agent.turn_retry i
                  ON i.successor_id = page.id AND i.world_id = %s AND i.conversation_id = %s
                LEFT JOIN agent.turn_retry o
                  ON o.predecessor_id = page.id AND o.world_id = %s AND o.conversation_id = %s
                """,
                (ids, world, conversation, world, conversation),
            ).fetchall()
        }
    return [
        _context(conn, turn, meta, *edges[meta.turn_id], active=False)
        if meta.turn_id in edges else None
        for turn, meta in zip(turns, metadata, strict=True)
    ]


def context(conn, turn, *, active):
    meta = getattr(turn, "envelope", turn)
    if not _supports_context(meta):
        return None
    return _context(conn, turn, meta, *_edges(conn, meta), active=active)


def _context(conn, turn, meta, incoming, outgoing, *, active):
    reason = (
        "inactive"
        if not active
        else "retried"
        if outgoing
        else _settled(conn, turn)
        if isinstance(turn, Turn)
        else "not_terminal"
    )
    interaction = author_interaction(
        meta.provenance.surface_id, meta.provenance.primary_work.kind,
        meta.status, getattr(turn, "failure_code", None),
    )
    execution = getattr(turn, "graph_context_execution", None)
    native = _native_action(execution)
    image_id = native.intent.build_reference_image_id if native is not None else None
    value = RetryContext(
        world_id=meta.world_id,
        conversation_id=meta.conversation_id,
        turn_id=meta.turn_id,
        revision=meta.revision,
        root_id=incoming[0] if incoming else meta.turn_id,
        predecessor_id=incoming[1] if incoming else None,
        successor_id=outgoing[0] if outgoing else None,
        ordinal=incoming[2] if incoming else 0,
        eligible=reason == "ready",
        reason=reason,
        author_interaction=interaction,
        reference_image_id=image_id,
    )
    exclude = {field for field in ("author_interaction", "reference_image_id") if getattr(value, field) is None}
    references=(_references(execution) if execution is not None and (_native_action(execution) is not None
        or any(e.kind=='build_authored_references_captured_v1' for e in execution.events)) else None)
    if references is not None:
        # Input retention is neither a successful source read nor a retry grant.
        return RetryContextV2(**value.model_dump(), authored_references=references).model_dump(
            mode='json', by_alias=True, exclude=exclude)
    return value.model_dump(mode='json', exclude=exclude)


def validate_reference_retry(parent, intent):
    """A deliberate retry retains author identity and origin, never newer inputs."""
    original=_references(parent.graph_context_execution)
    if getattr(intent, 'authored_references', None) != original:
        raise RetryUnavailableError('Retry requires the original Graph references and selection snapshots')


def retained_discussion_capture(turn):
    """Reuse a verified non-writing request, never its old write capability.

    The admitted operation owns this distinction. Review labels may describe
    creation while still only preparing a review through answer_from_sources.
    The successor admission separately requires a fresh no-write intent.
    """
    from .types import BuildRequestedWorkResolutionV1
    from .build_draft_context import context_record, validate_record

    execution = turn.graph_context_execution
    decisions = [e for e in execution.events if isinstance(e, BuildRequestedWorkResolutionV1)] if execution else []
    if len(decisions) != 1 or decisions[0].operation != "answer_from_sources":
        raise AuthoringRetryRequiredError("This request needs its authoring target; it cannot be retried as a discussion")
    try:
        captured = context_record(execution).record
        validate_record(captured, turn)
    except (ValueError, AttributeError) as exc:
        raise RetryUnavailableError("The original working draft could not be verified") from exc
    return captured


def retained_discussion_work_state(conn, turn, captured):
    """Recover a closed enum by its original intent fingerprint, never draft heuristics.

    Ordinary turns retain the intent hash, not its body. All other candidate
    fields come from already validated owning records. An unmatched shape refuses.
    """
    from .types import BuildGraphIntentV2, submitted_turn_intent_fingerprint_v2
    from .authored_graph_references import capture, policy_enabled
    from .build_draft_context import context_record, validate_record
    execution = turn.graph_context_execution
    native=_native_action(execution)
    if native is not None:
        validate_record(captured,turn)
        return native.intent.client_work_state
    snapshot = captured.snapshot
    references = capture(execution).references if policy_enabled(execution.policy) else None
    incoming = conn.execute(
        "SELECT predecessor_id,predecessor_revision FROM agent.turn_retry WHERE successor_id=%s AND world_id=%s AND conversation_id=%s",
        (turn.turn_id, turn.world_id, turn.conversation_id),
    ).fetchone()
    retry_candidates = [None]
    if incoming:
        retry_candidates = [{"turn_id": str(incoming[0]), "revision": incoming[1]}]
        predecessor = repo.get_turn(conn, turn.world_id, incoming[0])
        if not isinstance(predecessor, Turn) or predecessor.conversation_id != turn.conversation_id:
            raise RetryUnavailableError("The original retry lineage could not be verified")
        try:
            previous = context_record(predecessor.graph_context_execution).record
            validate_record(previous, predecessor)
        except (ValueError, AttributeError) as exc:
            raise RetryUnavailableError("The original retry capture could not be verified") from exc
        retry_candidates.append({**retry_candidates[0], "retained_snapshot_sha256": previous.snapshot.snapshot_sha256})
    matches = []
    for state in ("saved_clean", "saved_dirty"):
        for retry_of in retry_candidates:
            candidate = (BuildGraphIntentV2 if references is not None else BuildGraphIntentV1)(
                world_id=turn.world_id, client_thread_id="excluded_from_fingerprint", message=turn.user_text,
                surface_id="build", surface_instance_id=turn.provenance.surface_instance_id,
                client_work_state=state,
                primary_work={"kind":"build", "object_id":snapshot.document_id,
                    "expected_revision":snapshot.registry_revision, "expected_content_sha256":snapshot.content_sha256},
                graph_request={"mode":"world", "world_id":turn.world_id, "campaign_id":None,
                    "revision_pin":None, "focus":{"kind":"none", "session_id":None, "campaign_id":None}},
                graph_selection=None, retry_of=retry_of,
                build_draft_context_sha256=execution.policy.working_draft_context_sha256,
                build_write_capability_sha256=getattr(execution.policy,"action_capability_sha256",None),
                **({"authored_references":references} if references is not None else {}),
            )
            if submitted_turn_intent_fingerprint_v2(candidate) == turn.submitted_intent_fingerprint_v2:
                matches.append(state)
    if len(matches) != 1:
        raise RetryUnavailableError("The original request state could not be verified; nothing was sent")
    return matches[0]


def read_discussion_retry_input(world, conversation, turn_id, revision):
    """Read original context only; admission and execution still happen in normal POST."""
    from .service import _ready_dsn

    with unit_of_work(_ready_dsn()) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        pointer = repo.get_world_state(conn, world)
        owner = repo.get_conversation(conn, world, conversation)
        turn = repo.get_turn(conn, world, turn_id)
        if owner is None or not isinstance(turn, Turn) or turn.conversation_id != conversation:
            raise ApplicationStateNotFoundError("The failed request is unavailable in this conversation")
        if pointer is None or pointer.active_conversation_id != conversation or owner.status != "active":
            raise RetryUnavailableError("The original conversation is no longer active")
        retry_context = context(conn, turn, active=True)
        if turn.revision != revision or retry_context is None or retry_context["reason"] != "ready":
            raise RetryUnavailableError("The failed request changed or still needs outcome recovery")
        record = retained_discussion_capture(turn)
        references=_references(turn.graph_context_execution)
        return {
            "schema": "dmb_build_retained_discussion_retry_input_v1",
            "world_id": world, "conversation_id": str(conversation),
            "turn_id": str(turn_id), "revision": revision,
            "pointer_revision": pointer.revision,
            "surface_instance_id": turn.provenance.surface_instance_id,
            "message": turn.user_text,
            "client_work_state": retained_discussion_work_state(conn, turn, record),
            "snapshot": record.snapshot.model_dump(mode="json", by_alias=True),
            "snapshot_sha256": record.snapshot.snapshot_sha256,
            "authored_references": references.model_dump(mode="json", by_alias=True) if references is not None else None,
        }


def validate_predecessor(conn, submission, capability=None):
    intent = submission.submitted_intent_v2
    reference = intent.retry_of if isinstance(intent, BuildGraphIntentV1) else None
    grant = conn.execute(
        "SELECT predecessor_id, conversation_id, predecessor_revision, expires_at > now(), consumed_turn_id "
        "FROM agent.automatic_retry_grant WHERE world_id=%s AND idempotency_key=%s FOR UPDATE",
        (submission.world_id, submission.idempotency_key),
    ).fetchone()
    if grant is not None and (
        reference is None or grant[0] != reference.turn_id
        or grant[1] != submission.conversation_id or grant[2] != reference.revision
        or not grant[3] or grant[4] is not None
    ):
        raise RetryUnavailableError("Automatic recovery grant is expired or does not match this request")
    if reference is None:
        return None
    parent = repo.lock_turn(conn, submission.world_id, reference.turn_id)
    if (
        not isinstance(parent, Turn)
        or parent.conversation_id != submission.conversation_id
    ):
        raise RetryUnavailableError(
            "Retry predecessor is unavailable in this conversation"
        )
    if parent.revision != reference.revision:
        raise RetryUnavailableError(
            "The failed attempt changed. Refresh its history before retrying."
        )
    old, new = parent.provenance, submission.provenance
    if (
        old.surface_id != "build"
        or new.surface_id != "build"
        or old.primary_work.kind != "build"
        or new.primary_work.kind != "build"
        or (not reference.question_only and old.primary_work.object_id != new.primary_work.object_id)
        or parent.user_text != submission.user_text
    ):
        raise RetryUnavailableError("Retry requires the same question and Build page")
    from .native_execution import uses_build_source_observation
    observed_authoring = (parent.graph_context_execution is not None
        and uses_build_source_observation(parent.graph_context_execution)
        and _settled_observed_build_proposal(conn, parent, lock=True))
    if grant is not None:
        _require_no_newer_conversation_turn(conn,parent)
        if (not observed_authoring or reference.question_only
                or reference.retained_snapshot_sha256 is not None
                or _native_action(parent.graph_context_execution).intent.build_reference_image_id is not None
                or author_interaction(old.surface_id, old.primary_work.kind, parent.status, parent.failure_code) == "select_passage"):
            raise RetryUnavailableError("Automatic recovery requires a verified ordinary authoring failure")
        _, consumed = read_automatic_retry_accounting(
            conn, world_id=parent.world_id, conversation_id=parent.conversation_id, turn_id=parent.turn_id
        )
        if consumed:
            raise RetryUnavailableError("Automatic recovery was already attempted for this request")
    if observed_authoring:
        from .build_draft_context import digest
        from application_state.build_proposal.types import BuildWriteCapability
        if (reference.question_only or not isinstance(capability, BuildWriteCapability)
                or capability.conversation_id != parent.conversation_id
                or capability.basis.world_id != parent.world_id
                or capability.basis.document_id != old.primary_work.object_id
                or capability.idempotency_key == _native_action(parent.graph_context_execution).write_capability.idempotency_key
                or intent.build_write_capability_sha256 != digest(capability.model_dump(mode="json"))):
            raise AuthoringRetryRequiredError(
                "Capture the current page before retrying this authoring request."
            )
    if reference.question_only:
        if (
            reference.retained_snapshot_sha256 is not None
            or capability is not None
            or intent.build_write_capability_sha256 is not None
            or intent.build_reference_image_id is not None
            or intent.build_image_move_capture_sha256 is not None
            or getattr(intent, "authored_references", None) is not None
            or intent.reviewed_step is not None
        ):
            raise RetryUnavailableError("A question retry cannot carry authoring authority")
        incoming, outgoing = _edges(conn, parent)
        reason = "retried" if outgoing else _settled(conn, parent, lock=True)
        if reason not in {"ready", "send_again"}:
            raise RetryUnavailableError(f"Retry unavailable: {reason}. Refresh history before retrying.")
        return parent, incoming
    validate_reference_retry(parent, intent)
    native = _native_action(parent.graph_context_execution)
    original_image = native.intent.build_reference_image_id if native is not None else None
    if intent.build_reference_image_id != original_image:
        raise RetryUnavailableError("Select the passage and use Revise with image above to send an image-grounded revision.")
    if author_interaction(old.surface_id, old.primary_work.kind, parent.status, parent.failure_code) == "select_passage":
        from .build_draft_context import digest
        from application_state.build_proposal.types import BuildWriteCapability

        if (
            not isinstance(capability, BuildWriteCapability)
            or capability.basis.selection is None
            or not capability.basis.selection.text.strip()
            or capability.page_body_offer is not None
            or capability.page_end_offer is not None
            or reference.retained_snapshot_sha256 is not None
            or intent.build_write_capability_sha256 != digest(capability.model_dump(mode="json"))
        ):
            raise RetryUnavailableError("Select a passage on the original page before continuing this saved request.")
    if reference.retained_snapshot_sha256 is not None:
        from .build_draft_context import digest
        record = retained_discussion_capture(parent)
        pointer = repo.get_world_state(conn, submission.world_id)
        if (
            intent.build_write_capability_sha256 is not None
            or intent.client_work_state != retained_discussion_work_state(conn, parent, record)
            or reference.retained_snapshot_sha256 != record.snapshot.snapshot_sha256
            or pointer is None or pointer.active_conversation_id != parent.conversation_id
            or intent.build_draft_context_sha256 != digest({
                "snapshot": record.snapshot.model_dump(mode="json", by_alias=True),
                "conversation_id": str(parent.conversation_id),
                "expected_pointer_revision": pointer.revision,
            })
        ):
            raise RetryUnavailableError("The retained discussion draft or conversation pointer changed; nothing was sent")
    previous_capability = getattr(
        getattr(parent.graph_context_execution, "policy", None),
        "action_capability_sha256",
        None,
    )
    if native is not None:
        previous_capability=native.intent.build_write_capability_sha256
    if (
        intent.build_write_capability_sha256 is not None
        and intent.build_write_capability_sha256 == previous_capability
    ):
        raise RetryUnavailableError("Capture a fresh page placement before retrying")
    incoming, outgoing = _edges(conn, parent)
    reason = "retried" if outgoing else _settled(conn, parent, lock=True)
    if reason != "ready":
        raise RetryUnavailableError(
            "Retry unavailable: "
            + reason
            + ". Refresh history and recover the existing result first."
        )
    if grant is not None:
        return parent, incoming, "automatic_v1"
    return parent, incoming


def retain_edge(conn, admitted, parent):
    if parent is None:
        return
    predecessor, incoming = parent[:2]
    recovery_kind = parent[2] if len(parent) == 3 else "manual"
    conn.execute(
        "INSERT INTO agent.turn_retry(predecessor_id,successor_id,root_id,world_id,conversation_id,predecessor_revision,ordinal,recovery_kind) VALUES(%s,%s,%s,%s,%s,%s,%s,%s)",
        (
            predecessor.turn_id,
            admitted.turn_id,
            incoming[0] if incoming else predecessor.turn_id,
            admitted.world_id,
            admitted.conversation_id,
            predecessor.revision,
            (incoming[2] if incoming else 0) + 1,
            recovery_kind,
        ),
    )
    if recovery_kind == "automatic_v1":
        updated = conn.execute(
            "UPDATE agent.automatic_retry_grant SET consumed_turn_id=%s "
            "WHERE world_id=%s AND predecessor_id=%s AND idempotency_key=%s "
            "AND consumed_turn_id IS NULL AND expires_at > now()",
            (admitted.turn_id, admitted.world_id, predecessor.turn_id, admitted.idempotency_key),
        )
        if updated.rowcount != 1:
            raise RetryUnavailableError("Automatic recovery grant could not be consumed")


def issue_automatic_retry_grant(world, conversation, turn_id, revision, *, authorize=None):
    """Offer one host-selected successor identity after a proven no-effect failure."""
    from application_state.cli import assert_connection_at_head
    from .service import _lock_pointer, _ready_dsn
    from .native_execution import uses_build_source_observation

    with unit_of_work(_ready_dsn()) as conn:
        assert_connection_at_head(conn)
        pointer = _lock_pointer(conn, world)
        owner = repo.lock_conversation(conn, world, conversation)
        if pointer.active_conversation_id != conversation or owner is None or owner.status != "active":
            raise RetryUnavailableError("The original conversation is no longer active")
        parent = repo.lock_turn(conn, world, turn_id)
        if (not isinstance(parent, Turn) or parent.conversation_id != conversation
                or parent.revision != revision):
            raise RetryUnavailableError("The failed attempt changed or is unavailable")
        native = _native_action(parent.graph_context_execution)
        if (native is None or not uses_build_source_observation(parent.graph_context_execution)
                or native.intent.build_reference_image_id is not None
                or author_interaction(parent.provenance.surface_id, parent.provenance.primary_work.kind,
                    parent.status, parent.failure_code) == "select_passage"
                or not _settled_observed_build_proposal(conn, parent, lock=True)
                or _settled(conn, parent, lock=True) != "ready" or _edges(conn, parent)[1]):
            raise RetryUnavailableError("Automatic recovery requires a verified ordinary authoring failure")
        _require_no_newer_conversation_turn(conn,parent)
        _, consumed = read_automatic_retry_accounting(
            conn, world_id=world, conversation_id=conversation, turn_id=turn_id)
        if consumed:
            raise RetryUnavailableError("Automatic recovery was already attempted for this request")
        row = conn.execute("""SELECT client_turn_id, expires_at FROM agent.automatic_retry_grant
            WHERE predecessor_id=%s AND world_id=%s AND conversation_id=%s
              AND predecessor_revision=%s AND consumed_turn_id IS NULL AND expires_at > now()
            ORDER BY expires_at DESC LIMIT 1""", (turn_id, world, conversation, revision)).fetchone()
        if row is None:
            client_turn_id = uuid4()
            key = uuid5(NAMESPACE_URL, f"dmb-agent-turn:{world}:{client_turn_id}")
            row = conn.execute("""
                INSERT INTO agent.automatic_retry_grant
                    (predecessor_id, world_id, conversation_id, predecessor_revision,
                     client_turn_id, idempotency_key, expires_at)
                VALUES (%s,%s,%s,%s,%s,%s,now()+interval '10 minutes')
                RETURNING client_turn_id, expires_at
            """, (turn_id, world, conversation, revision, client_turn_id, key)).fetchone()
        if authorize is not None:
            authorize()
        return {"client_turn_id": str(row[0]), "expires_at": row[1].isoformat()}


def read_context(world, conversation, turn_ids):
    if not 1 <= len(turn_ids) <= 100 or len(set(turn_ids)) != len(turn_ids):
        raise ApplicationStateValidationError(
            "Select between one and 100 distinct turns"
        )
    from .service import _ready_dsn

    with unit_of_work(_ready_dsn()) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        owner = repo.get_conversation(conn, world, conversation)
        if owner is None:
            raise ApplicationStateNotFoundError(
                "Conversation unavailable in this World"
            )
        pointer = repo.get_world_state(conn, world)
        active = (
            owner.status == "active"
            and pointer is not None
            and pointer.active_conversation_id == conversation
        )
        rows = []
        for turn_id in turn_ids:
            turn = repo.get_turn(conn, world, turn_id)
            if (
                turn is None
                or getattr(turn, "envelope", turn).conversation_id != conversation
            ):
                raise ApplicationStateNotFoundError(
                    "Turn unavailable in this conversation"
                )
            rows.append(
                {"turn_id": str(turn_id), "context": context(conn, turn, active=active)}
            )
        return {
            "schema": "dmb_turn_retry_context_v1",
            "world_id": world,
            "conversation_id": str(conversation),
            "turns": rows,
        }


def require_leaf(conn, turn):
    if conn.execute(
        "SELECT 1 FROM agent.turn_retry WHERE predecessor_id=%s", (turn.turn_id,)
    ).fetchone():
        raise ApplicationStateConflictError(
            "This attempt has a saved successor. Inspect its latest attempt instead."
        )
