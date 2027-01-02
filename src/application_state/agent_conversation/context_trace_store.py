"""APP-owned per-attempt trace storage and claim fencing."""

from __future__ import annotations

from datetime import datetime
import json
from uuid import UUID

from psycopg.types.json import Jsonb

from application_state.agent_conversation.context_trace import (
    ContextTraceObservation,
    CONTEXT_TRACE_TERMINAL_RESERVE_BYTES,
    MAX_CONTEXT_TRACE_BYTES,
    MAX_SOURCE_PASSAGE_CHARS_PER_TURN,
    TraceContextSnapshot,
    TraceExchange,
    TraceHistoricalSourceReferenceV1,
    TraceGraphTool,
    TraceAuthoredGraphReferenceV1,
    TraceSourcePassage,
    TracePromptReference,
    TraceProviderCall,
    TraceContextDecision,
    TurnContextTraceV1,
)
from application_state.cli import assert_connection_at_head
from application_state.config import load_runtime_dsn
from application_state.errors import (
    ApplicationStateConflictError,
    ApplicationStateNotFoundError,
    ApplicationStateValidationError,
)
from application_state.storage_observation import storage_phase
from application_state.unit_of_work import unit_of_work
from .native_replay import native_assertion_steps, native_discovery_replay, native_graph_read_progress, native_source_read_progress
from .trace_decision_projection import trace_decision_actions
from .neighborhood_replay import effective_retrieval_selections
from .neighborhood_replay import replay_exclusion_steps, replay_retrieval_intent


def read_selection_response_trace(conn, turn, response_item_id):
    """Read the current trace binding and the protected response used for selection."""
    # Keep duplicates and malformed entries the selection verifier would reject.
    row = conn.execute(
        """SELECT jsonb_build_object(
            'world_id', payload->'world_id',
            'conversation_id', payload->'conversation_id',
            'turn_id', payload->'turn_id',
            'attempt', payload->'attempt',
            'capture_status', payload->'capture_status',
            'observations', jsonb_build_array(jsonb_build_object(
                'kind', 'context_snapshot', 'stage', 'after', 'materials', (
                    SELECT coalesce(jsonb_agg(material), '[]'::jsonb)
                    FROM jsonb_array_elements(payload->'observations') AS snapshots(snapshot)
                    CROSS JOIN LATERAL jsonb_array_elements(CASE
                        WHEN jsonb_typeof(snapshot) <> 'object' THEN jsonb_build_array(snapshot)
                        WHEN snapshot->'kind' = '"context_snapshot"'::jsonb
                         AND snapshot->'stage' = '"after"'::jsonb THEN CASE
                            WHEN jsonb_typeof(snapshot->'materials') = 'array' THEN snapshot->'materials'
                            WHEN NOT (snapshot ? 'materials') THEN '[]'::jsonb
                            ELSE '[null]'::jsonb
                         END
                        ELSE '[]'::jsonb
                    END) AS materials(material)
                    WHERE jsonb_typeof(material) <> 'object'
                       OR material->'item_id' = to_jsonb(%s::text)
                )
            ))
        ) FROM agent.turn_context_trace WHERE turn_id=%s AND attempt=%s""",
        (response_item_id, turn.turn_id, turn.attempt),
    ).fetchone()
    return row[0] if row else None


def _load_trace(payload: object) -> TurnContextTraceV1:
    try:
        return TurnContextTraceV1.model_validate(payload)
    except Exception as exc:
        raise ApplicationStateValidationError("stored context trace is invalid") from exc


def _trace_row(conn, turn_id: UUID, attempt: int):
    return conn.execute(
        "SELECT trace_id, payload FROM agent.turn_context_trace "
        "WHERE turn_id=%s AND attempt=%s FOR UPDATE",
        (turn_id, attempt),
    ).fetchone()


def read_unique_prompt_reference(
    conn, turn_id: UUID, provider_attempt_id: UUID,
) -> TracePromptReference:
    """Prove a unique capture, including an opening retained from another attempt."""
    # Return structurally invalid items as well so the reference check still fails closed.
    rows = conn.execute(
        """
        SELECT observation
        FROM agent.turn_context_trace
        CROSS JOIN LATERAL jsonb_array_elements(payload->'observations') AS item(observation)
        WHERE turn_id = %s AND (
            jsonb_typeof(observation) <> 'object'
            OR (observation->>'kind' = 'prompt_reference' AND observation->>'provider_attempt_id' = %s)
        )
        LIMIT 2
        """,
        (turn_id, str(provider_attempt_id)),
    ).fetchall()
    if len(rows) != 1:
        raise ApplicationStateValidationError('Pending dispatch requires its unique captured prompt')
    try:
        return TracePromptReference.model_validate_json(json.dumps(rows[0][0]))
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        raise ApplicationStateValidationError(str(exc)) from exc


def _save_trace(conn, trace: TurnContextTraceV1) -> None:
    with storage_phase("context_trace_payload_projection"):
        payload = Jsonb(trace.model_dump(mode="json", by_alias=True))
    reserve = 0 if trace.closed_at is not None else (
        CONTEXT_TRACE_TERMINAL_RESERVE_BYTES if trace.capture_status == "recording"
        else CONTEXT_TRACE_TERMINAL_RESERVE_BYTES // 2
    )
    actual_bytes = conn.execute(
        """
        WITH candidate AS MATERIALIZED (
            SELECT %s::jsonb AS payload
        ), measured AS MATERIALIZED (
            SELECT payload, octet_length(payload::text) AS actual_bytes
            FROM candidate
        ), saved AS (
            UPDATE agent.turn_context_trace AS trace SET payload = measured.payload
            FROM measured
            WHERE trace.turn_id = %s AND trace.attempt = %s AND trace.trace_id = %s
              AND measured.actual_bytes <= %s
        )
        SELECT actual_bytes FROM measured
        """,
        (payload, trace.turn_id, trace.attempt, trace.trace_id,
         MAX_CONTEXT_TRACE_BYTES - reserve),
    ).fetchone()[0]
    if actual_bytes > MAX_CONTEXT_TRACE_BYTES - reserve:
        raise ApplicationStateValidationError("trace exceeds the explicit 1 MiB per-attempt ceiling")


def _matches_prompt_authorization(prompt, authorized):
    return (type(prompt) is TracePromptReference and type(authorized) is TraceProviderCall
            and authorized.outcome == "authorized" and authorized.sequence == prompt.sequence + 1
            and (authorized.provider_attempt_id, authorized.provider, authorized.model)
            == (prompt.provider_attempt_id, prompt.provider, prompt.model))


def append_opening_prompt_locked(conn, turn, trace_id, prompt, authorized):
    row = _trace_row(conn, turn.turn_id, turn.attempt)
    if row is None:
        raise ApplicationStateNotFoundError("context trace was not started")
    trace = _load_trace(row[1])
    if (trace.trace_id != trace_id or trace.world_id != turn.world_id
            or trace.conversation_id != turn.conversation_id or trace.turn_id != turn.turn_id
            or trace.attempt != turn.attempt or trace.closed_at is not None
            or prompt.sequence != len(trace.observations)
            or authorized.sequence != prompt.sequence + 1):
        raise ApplicationStateConflictError("opening prompt trace is stale")
    if (not _matches_prompt_authorization(prompt, authorized)
            or any(isinstance(item, TracePromptReference) and item.provider_attempt_id == prompt.provider_attempt_id
                   for item in trace.observations)):
        raise ApplicationStateValidationError("invalid opening prompt observations")
    validate_prompt_authorization(prompt, turn.graph_context_execution.model_dump(mode="json", by_alias=True),
                                  trace.execution_start_sequence)
    updated = TurnContextTraceV1.model_validate({
        **trace.model_dump(mode="python", exclude={"observations"}),
        "observations": [*trace.observations, prompt, authorized],
    })
    _save_trace(conn, updated)
    return updated


def append_source_passages_locked(
    conn,
    *,
    world_id: str,
    turn_id: UUID,
    attempt: int,
    event_id: UUID,
    passages: list[TraceSourcePassage],
) -> TurnContextTraceV1 | None:
    """Append source bytes in the same transaction as their ledger receipt."""
    row = _trace_row(conn, turn_id, attempt)
    if row is None:
        return None
    trace = _load_trace(row[1])
    if trace.world_id != world_id:
        raise ApplicationStateValidationError("source passage trace belongs to a different World")
    if trace.closed_at is not None:
        raise ApplicationStateConflictError("context trace is already closed")
    candidates = [item for item in passages if item.source_read_event_id == event_id]
    if len(candidates) != len(passages):
        raise ApplicationStateValidationError("source passage refers to a different ledger event")
    existing = [
        item for item in trace.observations
        if isinstance(item, TraceSourcePassage) and item.source_read_event_id == event_id
    ]
    if existing:
        retry = [
            item.model_copy(update={"sequence": saved.sequence})
            for item, saved in zip(candidates, existing, strict=True)
        ]
        if existing == retry:
            return trace
        raise ApplicationStateConflictError("source-read passage observation changed")
    if len(candidates) != len({item.source_read_id for item in candidates}):
        raise ApplicationStateValidationError("source-read passage IDs must be unique")

    def prior_chars(attempt_trace: TurnContextTraceV1) -> int:
        return sum(
            item.returned_chars for item in attempt_trace.observations
            if isinstance(item, TraceSourcePassage) and item.source_read_event_id != event_id
        )

    observed_chars = prior_chars(trace) + sum(item.returned_chars for item in candidates)
    for (payload,) in conn.execute(
        "SELECT payload FROM agent.turn_context_trace WHERE turn_id=%s AND attempt<>%s",
        (turn_id, attempt),
    ):
        observed_chars += prior_chars(_load_trace(payload))
    if observed_chars > MAX_SOURCE_PASSAGE_CHARS_PER_TURN:
        raise ApplicationStateValidationError("captured source passages exceed the 96,000 character turn ceiling")
    sequence = len(trace.observations)
    # The source read has already been validated by the authoritative graph
    # execution model. These observations only preserve the returned bytes.
    additions = [
        item.model_copy(update={"sequence": sequence + index})
        for index, item in enumerate(candidates)
    ]
    try:
        updated = TurnContextTraceV1.model_validate({
            **trace.model_dump(mode="python", exclude={"observations"}),
            "observations": [*trace.observations, *additions],
        })
    except ValueError as exc:
        raise ApplicationStateValidationError(str(exc)) from exc
    _save_trace(conn, updated)
    return updated


def close_context_trace_locked(
    conn,
    *,
    world_id: str,
    turn_id: UUID,
    attempt: int,
    status: str,
    closed_at: datetime,
    terminal_row: dict | None = None,
) -> None:
    row = _trace_row(conn, turn_id, attempt)
    if row is None:
        return
    trace = _load_trace(row[1])
    if trace.world_id != world_id:
        raise ApplicationStateValidationError("context trace World differs from its turn")
    if trace.closed_at is not None:
        if trace.closed_at == closed_at and trace.terminal_status == status:
            return
        raise ApplicationStateConflictError("context trace is already closed")
    if terminal_row is not None:
        # Terminal writes exclude or settle checkpoints before closing the trace.
        execution = terminal_row["graph_context_execution"]
    else:
        # Reclaim closes the old attempt while its checkpoint may still be active.
        execution_row = conn.execute(
            "SELECT agent.reconstruct_plan_execution(turn_id, revision, attempt, graph_context_execution) "
            "FROM agent.turn WHERE world_id=%s AND turn_id=%s",
            (world_id, turn_id),
        ).fetchone()
        execution = execution_row[0] if execution_row is not None else None
    observations = [
        item for item in trace.observations if isinstance(item, TraceSourcePassage)
    ]
    observed = {
        (str(item.source_read_event_id), item.source_read_id)
        for item in observations
    }
    missing_passage = False
    trace_graph_event_ids = {
        str(item.execution_event_id)
        for item in trace.observations if isinstance(item, TraceGraphTool)
    }
    missing_graph_projection = False
    if isinstance(execution, dict):
        for event in execution.get("events", []):
            if (
                event.get("kind") in {"validated_graph_operation", "validated_graph_operation_v3"}
                and int(event.get("sequence", -1)) >= trace.execution_start_sequence
                and str(event.get("event_id")) not in trace_graph_event_ids
            ):
                missing_graph_projection = True
            if (
                event.get("kind") not in {"validated_source_read_v2", "source_passage_reused_v1"}
                or int(event.get("sequence", -1)) < trace.execution_start_sequence
            ):
                continue
            for receipt in event.get("receipts", []):
                if receipt.get("content_sha256") is not None and (
                    event.get("event_id"), receipt.get("source_read_id")
                ) not in observed:
                    missing_passage = True
                    break
            if missing_passage:
                break
    capture_status = trace.capture_status
    capture_failure_code = trace.capture_failure_code
    if (missing_passage or missing_graph_projection) and capture_status == "recording":
        capture_status = "incomplete"
        capture_failure_code = (
            "source_passage_snapshot_missing" if missing_passage
            else "graph_result_projection_missing"
        )
    try:
        closed = TurnContextTraceV1.model_validate({
            **trace.model_dump(mode="python"),
            "closed_at": closed_at,
            "terminal_status": status,
            "capture_status": "complete" if capture_status == "recording" else capture_status,
            "capture_failure_code": capture_failure_code,
        })
    except ValueError as exc:
        raise ApplicationStateValidationError(str(exc)) from exc
    _save_trace(conn, closed)


def begin_context_trace_locked(
    conn, *, world_id: str, conversation_id: UUID, turn_id: UUID,
    expected_revision: int, attempt: int, trace_id: UUID, started_at: datetime,
) -> TurnContextTraceV1:
    """Start capture inside the caller's transaction under the existing claim fence."""
    turn = conn.execute(
        "SELECT conversation_id, status, revision, attempt, claim_expires_at, "
        "clock_timestamp() AS now FROM agent.turn "
        "WHERE world_id=%s AND turn_id=%s FOR UPDATE",
        (world_id, turn_id),
    ).fetchone()
    if turn is None or turn[0] != conversation_id:
        raise ApplicationStateNotFoundError("trace turn is unavailable in this World conversation")
    if (
        turn[1] != "running" or turn[2] != expected_revision
        or turn[3] != attempt or turn[4] is None or turn[4] <= turn[5]
    ):
        raise ApplicationStateConflictError("trace start is fenced by the current turn claim")
    existing = _trace_row(conn, turn_id, attempt)
    if existing is not None:
        trace = _load_trace(existing[1])
        if trace.trace_id != trace_id or trace.started_at != started_at:
            raise ApplicationStateConflictError("context trace attempt identity changed")
        return trace
    execution = conn.execute(
        "SELECT agent.reconstruct_plan_execution(turn_id, revision, attempt, graph_context_execution) "
        "FROM agent.turn WHERE world_id=%s AND turn_id=%s",
        (world_id, turn_id),
    ).fetchone()[0]
    trace = TurnContextTraceV1(
        trace_id=trace_id, world_id=world_id, conversation_id=conversation_id,
        turn_id=turn_id, attempt=attempt, started_at=started_at,
        execution_start_sequence=(
            len(execution.get("events", [])) if isinstance(execution, dict) else 0
        ),
        observations=[],
    )
    conn.execute(
        "INSERT INTO agent.turn_context_trace(turn_id,attempt,trace_id,payload) "
        "VALUES (%s,%s,%s,%s)",
        (turn_id, attempt, trace_id, Jsonb(trace.model_dump(mode="json", by_alias=True))),
    )
    return trace


class TurnContextTraceStore:
    def __init__(self, *, transaction=None):
        self._transaction = transaction

    def _unit_of_work(self, dsn):
        return self._transaction(dsn) if self._transaction is not None else unit_of_work(dsn)

    def append(
        self, *, world_id: str, conversation_id: UUID, turn_id: UUID,
        expected_revision: int, attempt: int, trace_id: UUID,
        observation: ContextTraceObservation,
        following_decisions: tuple[TraceContextDecision, ...] = (),
        following_authorization: TraceProviderCall | None = None,
    ) -> TurnContextTraceV1:
        additions = (observation, *following_decisions)
        if following_decisions and any(type(item) is not TraceContextDecision for item in additions):
            raise ApplicationStateValidationError("Trace progress batching requires observational decisions")
        if following_authorization is not None:
            if following_decisions or not _matches_prompt_authorization(observation, following_authorization):
                raise ApplicationStateValidationError("Trace prompt batching requires its matching authorization")
            additions = (observation, following_authorization)
        prompt_attempt = (str(observation.provider_attempt_id)
                          if type(observation) is TracePromptReference else None)
        with self._unit_of_work(load_runtime_dsn()) as conn:
            with storage_phase("context_trace_append_schema_readiness"):
                assert_connection_at_head(conn)
            turn = conn.execute(
                "SELECT conversation_id, status, revision, attempt, claim_expires_at, "
                "clock_timestamp() AS now, sequence FROM agent.turn "
                "WHERE world_id=%s AND turn_id=%s FOR UPDATE",
                (world_id, turn_id),
            ).fetchone()
            if turn is None or turn[0] != conversation_id:
                raise ApplicationStateNotFoundError("trace turn is unavailable in this World conversation")
            if (
                turn[1] != "running" or turn[2] != expected_revision
                or turn[3] != attempt or turn[4] is None or turn[4] <= turn[5]
            ):
                raise ApplicationStateConflictError("trace append is fenced by a stale or expired claim")
            row = _trace_row(conn, turn_id, attempt)
            if row is None:
                raise ApplicationStateNotFoundError("context trace was not started")
            with storage_phase("context_trace_append_decode"):
                trace = _load_trace(row[1])
            if trace.trace_id != trace_id or trace.world_id != world_id or trace.conversation_id != conversation_id or trace.turn_id != turn_id or trace.attempt != attempt:
                raise ApplicationStateConflictError("context trace identity changed")
            if trace.closed_at is not None:
                raise ApplicationStateConflictError("context trace is already closed")
            execution = None
            # An earlier turn's source reference is proved by its own trace.
            # A new snapshot can use the current execution to prove retry input.
            needs_retry_proof = (
                isinstance(observation, TraceContextSnapshot)
                and observation.sequence == len(trace.observations)
                and any(_same_turn_input_reference(trace, observation, ref)
                        for material in observation.materials for ref in material.historical_source_reads)
            )
            if needs_retry_proof or isinstance(observation, (
                TracePromptReference, TraceGraphTool, TraceAuthoredGraphReferenceV1,
            )):
                # After waiting for the claim lock, take a fresh statement snapshot
                # so the row and any ordered events are from the same revision.
                execution = conn.execute(
                    "SELECT agent.reconstruct_plan_execution("
                    "turn_id, revision, attempt, graph_context_execution, %s) "
                    "|| jsonb_build_object('schema', graph_context_execution->>'schema') "
                    "|| CASE WHEN %s::text IS NULL THEN '{}'::jsonb ELSE jsonb_build_object("
                    "'policy', jsonb_build_object('build_request_opening', "
                    "graph_context_execution#>'{policy,build_request_opening}')) END "
                    "FROM agent.turn WHERE world_id=%s AND turn_id=%s",
                    (prompt_attempt, prompt_attempt, world_id, turn_id),
                ).fetchone()[0]
            if isinstance(observation, TraceAuthoredGraphReferenceV1):
                validate_authored_reference_observation(observation, execution, trace)
            if observation.sequence < len(trace.observations):
                recorded = trace.observations[observation.sequence:observation.sequence + len(additions)]
                if tuple(recorded) == additions:
                    return trace
                raise ApplicationStateConflictError("trace observation differs from the recorded event")
            if observation.sequence != len(trace.observations):
                raise ApplicationStateConflictError("trace observation sequence is stale")
            if isinstance(observation, TraceSourcePassage):
                raise ApplicationStateValidationError(
                    "source passage observations must be committed with their validated source-read event"
                )
            if isinstance(observation, TracePromptReference):
                validate_prompt_authorization(observation, execution, trace.execution_start_sequence)
                if any(isinstance(item, TracePromptReference) and item.provider_attempt_id == observation.provider_attempt_id
                       for item in trace.observations):
                    raise ApplicationStateValidationError("provider request already has a prompt reference")
            if isinstance(observation, TraceGraphTool):
                _validate_graph_tool_observation(observation, execution)
            if isinstance(observation, TraceContextSnapshot):
                if not _historical_sources_available(conn, trace, observation, turn[6], execution):
                    incomplete = TurnContextTraceV1.model_validate({
                        **trace.model_dump(mode="python"),
                        "capture_status": "incomplete",
                        "capture_failure_code": trace.capture_failure_code or "historical_source_unavailable",
                    })
                    _save_trace(conn, incomplete)
                    return incomplete
            try:
                with storage_phase("context_trace_append_validation"):
                    updated = TurnContextTraceV1.model_validate({
                        **trace.model_dump(mode="python", exclude={"observations"}),
                        "observations": [*trace.observations, *additions],
                    })
                _save_trace(conn, updated)
            except (ValueError, ApplicationStateValidationError) as exc:
                if len(additions) > 1:
                    # The collector can preserve an admissible prefix using the
                    # single-observation path without first consuming the reserve.
                    raise ApplicationStateValidationError(str(exc)) from exc
                if "1 MiB per-attempt ceiling" in str(exc):
                    incomplete = TurnContextTraceV1.model_validate({
                        **trace.model_dump(mode="python"),
                        "capture_status": "incomplete",
                        "capture_failure_code": trace.capture_failure_code or "trace_size_limit",
                    })
                    _save_trace(conn, incomplete)
                    return incomplete
                raise ApplicationStateValidationError(str(exc)) from exc
            return updated

    def mark_incomplete(
        self, *, world_id: str, conversation_id: UUID, turn_id: UUID,
        expected_revision: int, attempt: int, trace_id: UUID, failure_code: str,
    ) -> TurnContextTraceV1:
        from application_state.agent_conversation.service import _ready_dsn

        with self._unit_of_work(_ready_dsn()) as conn:
            turn = conn.execute(
                "SELECT conversation_id, status, revision, attempt, claim_expires_at, "
                "clock_timestamp() AS now FROM agent.turn "
                "WHERE world_id=%s AND turn_id=%s FOR UPDATE",
                (world_id, turn_id),
            ).fetchone()
            if turn is None or turn[0] != conversation_id:
                raise ApplicationStateNotFoundError("trace turn is unavailable in this World conversation")
            if (
                turn[1] != "running" or turn[2] != expected_revision
                or turn[3] != attempt or turn[4] is None or turn[4] <= turn[5]
            ):
                raise ApplicationStateConflictError("trace failure marker is fenced by a stale claim")
            row = _trace_row(conn, turn_id, attempt)
            if row is None:
                raise ApplicationStateNotFoundError("context trace was not started")
            trace = _load_trace(row[1])
            if trace.trace_id != trace_id:
                raise ApplicationStateConflictError("context trace identity changed")
            if trace.capture_status == "incomplete":
                if trace.capture_failure_code == failure_code:
                    return trace
                raise ApplicationStateConflictError("context trace already has a different capture failure")
            incomplete = TurnContextTraceV1.model_validate({
                **trace.model_dump(mode="python"),
                "capture_status": "incomplete", "capture_failure_code": failure_code,
            })
            _save_trace(conn, incomplete)
            return incomplete

    def read_historical_passage(self, reference: TraceHistoricalSourceReferenceV1) -> TraceSourcePassage:
        """Read one bounded exact capture, never all attempts or current Graph evidence."""
        from application_state.agent_conversation.service import _ready_dsn

        with self._unit_of_work(_ready_dsn()) as conn:
            row = conn.execute(
                "SELECT CASE WHEN octet_length(capture.payload::text) <= %s "
                "THEN capture.payload ELSE NULL END "
                "FROM agent.turn source JOIN agent.turn_context_trace capture "
                "ON capture.turn_id=source.turn_id "
                "WHERE source.world_id=%s AND source.conversation_id=%s AND source.turn_id=%s "
                "AND capture.attempt=%s AND capture.trace_id=%s",
                (MAX_CONTEXT_TRACE_BYTES, reference.world_id, reference.conversation_id,
                 reference.turn_id, reference.attempt, reference.trace_id),
            ).fetchone()
        if row is None:
            raise ApplicationStateNotFoundError("historical passage is unavailable")
        if row[0] is None:
            raise ApplicationStateValidationError("historical trace exceeds its capture bound")
        trace = _load_trace(row[0])
        if (trace.world_id != reference.world_id or trace.conversation_id != reference.conversation_id
                or trace.turn_id != reference.turn_id or trace.trace_id != reference.trace_id
                or trace.attempt != reference.attempt):
            raise ApplicationStateValidationError("historical trace binding is invalid")
        matches = [item for item in trace.observations if isinstance(item, TraceSourcePassage)
                   and item.world_id == reference.world_id
                   and item.source_read_event_id == reference.source_read_event_id
                   and item.source_read_id == reference.source_read_id
                   and item.content_sha256 == reference.content_sha256]
        if len(matches) != 1:
            raise ApplicationStateNotFoundError("historical passage is unavailable")
        # _load_trace validates the actual UTF8 digest and exact character count.
        return matches[0]

    def list_attempts(
        self, *, world_id: str, turn_id: UUID, include_exchange: bool = False, trace_owner=None,
    ) -> list[TurnContextTraceV1]:
        from application_state.agent_conversation.service import _ready_dsn

        with storage_phase("context_trace_schema_readiness"):
            dsn = _ready_dsn()
        with self._unit_of_work(dsn) as conn:
            with storage_phase("context_trace_execution_read"):
                turn = conn.execute(
                    "SELECT agent.reconstruct_plan_execution(turn_id, revision, attempt, graph_context_execution), "
                    "conversation_id, graph_context_receipt, attempt, status, user_text, assistant_text, "
                    "(SELECT opening FROM agent.capability_claim g WHERE g.turn_id=agent.turn.turn_id) "
                    "FROM agent.turn WHERE world_id=%s AND turn_id=%s",
                    (world_id, turn_id),
                ).fetchone()
            if turn is None:
                raise ApplicationStateNotFoundError("trace turn is unavailable in this World")
            with storage_phase("context_trace_attempts_read"):
                rows = conn.execute(
                    "SELECT payload, attempt FROM agent.turn_context_trace "
                    "WHERE turn_id=%s ORDER BY attempt",
                    (turn_id,),
                ).fetchall()
            active, conversation, active_receipt, attempt, status, user, assistant, opening = turn
            recalls = {}
            if trace_owner is not None:
                from .creative_recall import check_trace_access

                recalls = check_trace_access(
                    conn, world_id, turn_id, conversation,
                    (active, opening["execution"] if opening else None), trace_owner,
                )
            # Read the same verified journal as history. Never persist a receipt in the
            # captured payload or attach a later successful save to an earlier attempt.
            document = None
            if include_exchange and rows and status == "completed":
                from .document_journal import read_receipts

                document = read_receipts(conn, world_id, conversation, {turn_id: assistant}).get(turn_id)
        with storage_phase("context_trace_decode"):
            traces = [_load_trace(row[0]) for row in rows]
        with storage_phase("context_trace_replay_projection"):
            for index, (trace, row) in enumerate(zip(traces, rows, strict=True)):
                # A receipt-only recovery owns a new attempt, never the original prompt.
                transferred = opening is not None and opening["attempt"] == trace.attempt
                execution = opening["execution"] if transferred else active
                receipt = opening["receipt"] if transferred else active_receipt
                if trace.attempt != row[1]:
                    raise ApplicationStateValidationError("stored trace attempt differs from its row")
                if trace.world_id != world_id or trace.turn_id != turn_id or trace.conversation_id != conversation:
                    raise ApplicationStateValidationError("stored trace binding differs from its turn")
                for observation in trace.observations:
                    if isinstance(observation, TraceAuthoredGraphReferenceV1):
                        validate_authored_reference_observation(observation, execution, trace)
                    if isinstance(observation, TracePromptReference):
                        validate_prompt_authorization(observation, execution, trace.execution_start_sequence)
                next_start = traces[index + 1].execution_start_sequence if not transferred and index + 1 < len(traces) else None
                native_steps = native_assertion_steps(
                    execution, receipt, start=trace.execution_start_sequence, stop=next_start,
                )
                exclusion_steps = replay_exclusion_steps(
                    execution, start=trace.execution_start_sequence, stop=next_start,
                )
                source_progress = native_source_read_progress(
                    execution, start=trace.execution_start_sequence, stop=next_start,
                )
                graph_order = None
                if native_steps or exclusion_steps or source_progress:
                    sequences = {event["event_id"]: event["sequence"] for event in execution.get("events", [])}
                    graph_order = {
                        event.sequence: sequences[str(event.execution_event_id)]
                        for event in trace.observations if isinstance(event, TraceGraphTool)
                        and str(event.execution_event_id) in sequences
                    }
                # An earlier interrupted attempt must not inherit a later retry's reply.
                answered = trace.attempt == attempt and status == trace.terminal_status == "completed"
                traces[index] = trace.model_copy(update={
                    "exchange": TraceExchange(
                        user_text=user, assistant_text=assistant if answered else None,
                        saved_document=document if answered else None,
                        creative_recalls=tuple(
                            recalls[item.provider_attempt_id] for item in trace.observations
                            if isinstance(item, TracePromptReference) and item.provider_attempt_id in recalls
                        ),
                    )
                    if include_exchange else None,
                    "writer_evidence_sequences": _writer_evidence_sequences(trace, execution, next_start),
                    "decision_actions": trace_decision_actions(execution, start=trace.execution_start_sequence, stop=next_start) or None,
                    "effective_retrieval_selections": effective_retrieval_selections(execution, start=trace.execution_start_sequence, stop=next_start) or None,
                    "native_assertion_steps": native_steps or None,
                    "native_graph_read_progress": native_graph_read_progress(
                        execution, start=trace.execution_start_sequence, stop=next_start,
                    ) or None,
                    "native_source_read_progress": source_progress or None,
                    "native_discovery_replay": native_discovery_replay(receipt, execution, stop=next_start) if trace.attempt == 1 else None,
                    "retrieval_intent": replay_retrieval_intent(execution, start=trace.execution_start_sequence, stop=next_start),
                    "retrieval_exclusion_steps": exclusion_steps or None,
                    "graph_replay_order": graph_order,
                })
        return traces


def _writer_evidence_sequences(
    trace: TurnContextTraceV1, execution: object, next_start: int | None,
) -> list[int] | None:
    """Project recorded writer input onto this completed attempt's lookup steps."""
    if trace.terminal_status != "completed" or not isinstance(execution, dict):
        return None
    events = [
        event for event in execution.get("events", [])
        if event["sequence"] >= trace.execution_start_sequence
        and (next_start is None or event["sequence"] < next_start)
    ]
    completions = [event for event in events if event["kind"] == "completion_binding"]
    if len(completions) != 1:
        return None
    completion = completions[0]
    writers = [
        event for event in events
        if event["kind"] in {
            "plan_jev_writer_authorized_v1", "plan_jev_writer_authorized_v2",
            "plan_native_writer_authorized_v1", "plan_native_writer_authorized_v2",
            "native_writer_authorized_v1", "native_build_writer_authorized_v2",
        }
        and event["provider_attempt_id"] == completion["provider_attempt_id"]
        and event["sequence"] < completion["sequence"]
    ]
    if len(writers) != 1:
        return None
    writer = writers[0]
    graph_ids = set(writer["included_graph_event_ids"])
    source_ids = set(writer.get("included_source_read_event_ids", []))
    source_ids.update(writer.get("included_source_reuse_event_ids", []))
    return [
        item.sequence for item in trace.observations
        if (isinstance(item, TraceGraphTool) and str(item.execution_event_id) in graph_ids)
        or (isinstance(item, TraceSourcePassage) and str(item.source_read_event_id) in source_ids)
    ]


def _same_turn_input_reference(
    trace: TurnContextTraceV1, snapshot: TraceContextSnapshot, ref: TraceHistoricalSourceReferenceV1,
) -> bool:
    if ((ref.world_id, ref.conversation_id, ref.turn_id) != (trace.world_id, trace.conversation_id, trace.turn_id)
            or ref.attempt >= trace.attempt):
        return False
    return snapshot.snapshot_kind == "provider_input" or (
        snapshot.snapshot_kind == "validated_answer" and any(
            ref == prior_ref
            for prior in trace.observations
            if isinstance(prior, TraceContextSnapshot)
            and prior.stage == "before" and prior.snapshot_kind == "provider_input"
            for material in prior.materials for prior_ref in material.historical_source_reads
        )
    )


def _historical_sources_available(conn, trace: TurnContextTraceV1,
                                  snapshot: TraceContextSnapshot, current_sequence: int, execution=None) -> bool:
    """Validate observational references without creating Graph/read authority."""
    # Group only within this append. Same-turn permission is passage-specific,
    # so two references to the same attempt may require different SQL predicates.
    groups: dict[tuple[UUID, int, UUID, bool], list[tuple[int, TraceHistoricalSourceReferenceV1]]] = {}
    unmatched_routes = set()
    for index, material in enumerate(snapshot.materials):
        if material.historical_source_reads and material.route is not None:
            unmatched_routes.add(index)
        for ref in material.historical_source_reads:
            if ref.world_id != trace.world_id or ref.conversation_id != trace.conversation_id:
                return False
            same_turn = False
            if isinstance(execution, dict) and _same_turn_input_reference(trace, snapshot, ref):
                from .authored_graph_references import POLICY
                policy=execution.get('policy',{})
                events=execution.get('events',[])
                writer=policy.get('provider_roles',{}).get('writer',{})
                current_providers={e.get('provider_attempt_id'):e for e in events
                    if e.get('kind')=='provider_attempt_authorized_v3' and e.get('sequence',-1)>=trace.execution_start_sequence
                    and all(e.get(k)==writer.get(k) for k in ('provider','model','api_mode'))}
                same_turn=(policy.get('authored_graph_reference_policy')==POLICY
                    and any(e.get('kind')=='build_authored_provider_inclusion_v1'
                        and str(ref.source_read_event_id) in e.get('source_read_event_ids',[])
                        and e.get('provider_attempt_id') in current_providers
                        and e.get('envelope_sha256')==current_providers[e['provider_attempt_id']].get('envelope_sha256')
                        for e in events))
            key = (ref.turn_id, ref.attempt, ref.trace_id, same_turn)
            groups.setdefault(key, []).append((index, ref))

    for (turn_id, attempt, trace_id, same_turn), references in groups.items():
        row = conn.execute(
            "SELECT historical.payload FROM agent.turn source "
            "JOIN agent.turn_context_trace historical ON historical.turn_id=source.turn_id "
            "WHERE source.world_id=%s AND source.conversation_id=%s "
            "AND source.turn_id=%s AND (source.sequence < %s OR "
            "(source.turn_id=%s AND historical.attempt < %s AND %s)) "
            "AND historical.attempt=%s AND historical.trace_id=%s",
            (trace.world_id, trace.conversation_id, turn_id, current_sequence,
             trace.turn_id,trace.attempt,same_turn,attempt,trace_id),
        ).fetchone()
        if row is None:
            return False
        try:
            source_trace = _load_trace(row[0])
        except ApplicationStateValidationError:
            return False
        if (source_trace.world_id != trace.world_id or source_trace.conversation_id != trace.conversation_id
                or source_trace.turn_id != turn_id or source_trace.attempt != attempt
                or source_trace.trace_id != trace_id):
            return False
        # A repeated exact identity is ambiguous, even if both rows agree.
        passages: dict[tuple[UUID, str, str], TraceSourcePassage | None] = {}
        for item in source_trace.observations:
            if isinstance(item, TraceSourcePassage):
                identity = (item.source_read_event_id, item.source_read_id, item.content_sha256)
                passages[identity] = None if identity in passages else item
        for index, ref in references:
            passage = passages.get((ref.source_read_event_id, ref.source_read_id, ref.content_sha256))
            if passage is None:
                return False
            route = snapshot.materials[index].route
            if index in unmatched_routes and all(
                getattr(route, key) in (None, getattr(passage, key))
                for key in ("world_id", "graph_revision", "anchor_id", "evidence_ref_id",
                            "source_artifact_id", "source_revision_id", "content_sha256")
            ):
                unmatched_routes.remove(index)
    return not unmatched_routes


def _validate_graph_tool_observation(observation: TraceGraphTool, execution: object) -> None:
    """Tie the bounded summary to the authoritative graph execution ledger."""
    events = execution.get("events", []) if isinstance(execution, dict) else []
    matching = [
        event for event in events
        if isinstance(event, dict)
        and event.get("kind") in {"validated_graph_operation", "validated_graph_operation_v3"}
        and event.get("event_id") == str(observation.execution_event_id)
    ]
    if len(matching) != 1:
        raise ApplicationStateValidationError(
            "graph trace observation must reference one recorded validated operation"
        )
    event = matching[0]
    if event.get("operation") != "expand_graph_retrieval":
        raise ApplicationStateValidationError("graph trace tool does not match its execution event")
    if (
        event.get("request_arguments_sha256") != observation.request_arguments_sha256
        or event.get("result_packet_sha256") != observation.result_packet_sha256
    ):
        raise ApplicationStateValidationError(
            "graph trace request or result digest differs from its execution receipt"
        )
    result = observation.result
    if (
        event.get("graph_revision") != result.graph_revision
        or event.get("coverage_status") != result.coverage_status
        or event.get("truncated") is True and result.coverage_status != "incomplete"
    ):
        raise ApplicationStateValidationError(
            "graph trace result scope or coverage differs from its execution receipt"
        )
    neighborhood = event.get("neighborhood_replay")
    if result.neighborhood_replay is not None:
        retained_ids = set(result.discovery_relationship_ids)
        if neighborhood is None or result.neighborhood_replay.model_dump(mode="json") != {
            **neighborhood,
            "hops": [hop for hop in neighborhood["hops"] if hop["relationship_id"] in retained_ids],
        }:
            raise ApplicationStateValidationError("trace neighborhood provenance differs from the execution receipt")
    elif neighborhood is not None:
        raise ApplicationStateValidationError("trace is missing recorded neighborhood provenance")
    if not set(result.discovery_relationship_ids).issubset(event.get("discovery_relationship_ids", [])):
        raise ApplicationStateValidationError("trace discovery edges differ from the execution receipt")
    for field, event_field in (
        ("claim_ids", "assertion_ids"),
        ("relationship_ids", "relationship_ids"),
        ("evidence_ref_ids", "evidence_ref_ids"),
    ):
        recorded = event.get(event_field, [])
        projected = getattr(result, field)
        if (
            result.total_counts.model_dump()[
                "claims" if field == "claim_ids" else
                "relationships" if field == "relationship_ids" else "evidence_refs"
            ] != len(recorded)
            or not set(projected).issubset(set(recorded))
        ):
            raise ApplicationStateValidationError(
                "graph trace result IDs differ from the authoritative execution receipt"
            )


def validate_prompt_authorization(observation: TracePromptReference, execution: object, start_sequence: int) -> None:
    events = execution.get("events", []) if isinstance(execution, dict) else []
    kinds = {"provider_attempt_authorized", "provider_attempt_authorized_v2", "provider_attempt_authorized_v3", "provider_attempt_authorized_v4", "provider_attempt_authorized_v5", "plan_jev_provider_authorized_v1", "plan_requested_work_authorized_v1", "plan_requested_work_authorized_v2", "plan_jev_writer_authorized_v1", "plan_jev_writer_authorized_v2", "plan_native_writer_authorized_v1", "plan_native_writer_authorized_v2", "native_writer_authorized_v1", "native_build_writer_authorized_v2", "native_retrieval_authorized_v1", "native_plan_opening_authorized_v1",
            "native_plan_author_scope_authorized_v1", "build_source_scope_authorized_v1", "native_plan_graph_need_authorized_v1"}
    if isinstance(execution, dict) and (
        execution.get('schema') == 'dmb_build_pending_execution_v1'
        or (execution.get('schema') == 'dmb_surface_native_execution_v1'
            and isinstance(execution.get('policy'), dict)
            and execution['policy'].get('build_request_opening') is True)
    ):
        kinds.update({'build_app_page_selection_authorized_v1', 'build_app_coverage_authorized_v1'})
    matches = [event for event in events if isinstance(event, dict)
        and event.get('kind') in kinds
        and event.get("provider_attempt_id") == str(observation.provider_attempt_id)
        and event.get("sequence", -1) >= start_sequence]
    if len(matches) != 1 or any(matches[0].get(key) != expected for key, expected in {
        "provider": observation.provider, "model": observation.model,
        "api_mode": observation.api_mode, "serializer_version": observation.serializer_version,
        "envelope_sha256": observation.payload_sha256,
    }.items()):
        raise ApplicationStateValidationError("prompt reference differs from this attempt's durable provider authorization")
    pin = matches[0].get("creative_direction")
    if pin != (dict(document_id=str(observation.direction_document_id),
                    revision_id=str(observation.direction_revision_id))
               if observation.direction_document_id or observation.direction_revision_id else None):
        raise ApplicationStateValidationError("Creative Direction differs from the authorized revision")


def validate_authored_reference_observation(observation: TraceAuthoredGraphReferenceV1, execution: object, trace: TurnContextTraceV1) -> None:
    """An observation must name the complete immutable event in this exact turn."""
    event = observation.execution_event.model_dump(mode='json', by_alias=True)
    events = execution.get('events', []) if isinstance(execution, dict) else []
    matching = [item for item in events if isinstance(item, dict) and item.get('event_id') == event['event_id']]
    if len(matching) != 1 or json.dumps(matching[0], sort_keys=True, separators=(',', ':'), allow_nan=False) != json.dumps(event, sort_keys=True, separators=(',', ':'), allow_nan=False):
        raise ApplicationStateValidationError('authored reference observation differs from its exact turn ledger event')
    from .types import BuildAuthoredReferencesCapturedV1
    captured = observation.execution_event
    if isinstance(captured, BuildAuthoredReferencesCapturedV1) and (
        captured.turn_id != trace.turn_id or captured.conversation_id != trace.conversation_id
        or any(ref.managed_world_id != trace.world_id for ref in captured.references.references)
    ):
        raise ApplicationStateValidationError('authored reference capture belongs to another trace owner')
    if not isinstance(captured, BuildAuthoredReferencesCapturedV1) and captured.sequence < trace.execution_start_sequence:
        raise ApplicationStateValidationError('authored reference observation predates this physical attempt')
    if any(isinstance(old, TraceAuthoredGraphReferenceV1)
        and old.execution_event.event_id == captured.event_id and old.sequence != observation.sequence
        for old in trace.observations):
        raise ApplicationStateValidationError('authored reference event already has an observation in this attempt')
