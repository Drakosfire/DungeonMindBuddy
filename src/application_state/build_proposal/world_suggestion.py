"""Store a reviewable copy of one verified World passage, without another writer."""
from contextlib import contextmanager
import logging

from psycopg import Error
from psycopg.types.json import Jsonb

from application_state.agent_conversation import types as t
from application_state.agent_conversation.native_completion import SurfaceNativeCompletionV1
from application_state.agent_conversation.native_execution import NativeWriterAuthorizedV1
from application_state.agent_conversation.plan_authoring import canonical
from application_state.errors import ApplicationStateConflictError
from .types import (
    BuildProposalRecord, BuildProseBoundaryProposalRecord, BuildProseBoundaryReservation,
    BuildProviderAuthorization, normalize_boundary_proposal_output, normalize_proposal_output,
)


def _writer(turn):
    execution = getattr(turn, "graph_context_execution", None)
    if (type(turn) is not t.Turn or turn.status != "completed" or type(turn.completion) is not SurfaceNativeCompletionV1
            or turn.completion.surface_id != "build" or execution is None):
        return None
    return next((event for event in execution.events if type(event) is NativeWriterAuthorizedV1
                 and event.build_suggestion is not None
                 and event.provider_attempt_id == turn.completion.producing_provider_attempt_id), None)


def _original(turn, writer):
    """Reconstruct the immutable proposal exclusively from the admitted turn."""
    binding = writer.build_suggestion
    placement = binding.placement
    placement.require_identity(turn_id=turn.turn_id, attempt=turn.attempt, conversation_id=turn.conversation_id,
                               idempotency_key=turn.idempotency_key)
    reservation = placement.reservation(turn.graph_context_execution)
    segments = [row for row in turn.completion.answer_segments if type(row) is t.PlanWorldGraphProposalSegmentV1]
    if len(segments) != 1 or segments[0].label != "invented_idea" or not segments[0].text.strip():
        raise ValueError("A Build suggestion requires one proposed passage")
    fields = dict(replacement_markdown=segments[0].text, summary="Suggested text from this conversation",
                  assumptions=[], destination="current_page")
    if type(reservation) is BuildProseBoundaryReservation:
        codec = BuildProseBoundaryProposalRecord
        proposal = normalize_boundary_proposal_output(canonical(dict(fields, target="prose_target")))
    else:
        codec = BuildProposalRecord
        target = ("page_end" if reservation.page_end_offer else
                  "page_body" if reservation.page_body_offer else "captured")
        proposal = normalize_proposal_output(canonical(dict(fields, target=target)),
            reservation.page_body_offer, reservation.page_end_offer, required_target=target)
    authorization = BuildProviderAuthorization(provider_attempt_id=writer.provider_attempt_id,
        provider=writer.provider, model=writer.model, api_mode=writer.api_mode,
        payload_sha256=writer.envelope_sha256, payload_utf8_bytes=binding.payload_utf8_bytes,
        serializer_version=writer.serializer_version)
    return codec(action_id=turn.idempotency_key, reservation=reservation, request_fingerprint=reservation.fingerprint,
        after_turn_sequence=turn.sequence, revision=1, state="proposed", created_at=turn.completed_at,
        updated_at=turn.completed_at, claim_expires_at=turn.completed_at, authorization=authorization, proposal=proposal)


@contextmanager
def optional_proposal(conn):
    """Restore the caller's timeout on success. A failed savepoint restores it on rollback."""
    from psycopg.rows import tuple_row

    with conn.transaction(), conn.cursor(row_factory=tuple_row) as cursor:
        previous = cursor.execute("SHOW lock_timeout").fetchone()[0]
        cursor.execute("SET LOCAL lock_timeout = '100ms'")
        yield
        cursor.execute("SELECT set_config('lock_timeout', %s, true)", (previous,))


def store(conn, turn):
    """An optional proposal can fail independently inside the answer transaction."""
    writer = _writer(turn)
    if writer is None:
        return
    try:
        record = _original(turn, writer)
        with optional_proposal(conn):
            conn.execute(
                """INSERT INTO agent.build_proposal(action_id,world_id,conversation_id,idempotency_key,revision,payload)
                   VALUES(%s,%s,%s,%s,1,%s)""",
                (record.action_id, turn.world_id, turn.conversation_id, turn.idempotency_key,
                 Jsonb(record.model_dump(mode="json"))),
            )
    except (ValueError, Error) as exc:
        # Never log the underlying exception. Validation and SQL errors may contain private draft text.
        logging.getLogger(__name__).warning("Build suggestion unavailable for turn %s (%s, %s)",
            turn.turn_id, type(exc).__name__, getattr(exc, "sqlstate", None))


def verify(turn, record):
    writer = _writer(turn)
    if writer is None:
        raise ApplicationStateConflictError("Build suggestion has no matching World writer")
    try:
        expected = _original(turn, writer)
    except ValueError as exc:
        raise ApplicationStateConflictError("Build suggestion cannot be reconstructed") from exc
    if record.inserted_in_draft:
        expected = expected.model_copy(update=dict(revision=2, inserted_in_draft=True, updated_at=record.updated_at))
    if record != expected:
        raise ApplicationStateConflictError("Build suggestion differs from its saved answer")
    return writer.build_suggestion.placement.editor


def verify_review_origin(conn, world_id, record):
    """An open review or a later command must still belong to its producing turn."""
    from application_state.agent_conversation.repository import get_turn_by_world_key

    # Use the table-constrained action identity, never a mutable JSON origin to
    # decide whether to verify. Standalone Compose has no matching World turn.
    found = get_turn_by_world_key(conn, world_id, record.action_id)
    if found is None:
        return
    turn = found[0]
    if isinstance(getattr(turn, "completion", None), t.BuildAuthoringCompletionV1):
        return  # The historical proposal owner verified the stored result on read.
    verify(turn, record)
