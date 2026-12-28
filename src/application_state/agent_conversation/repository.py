"""SQL repository for the typed Agent Conversation domain."""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import lru_cache
from hashlib import sha256
import json
from threading import Lock
from typing import Any
from uuid import UUID

import psycopg
from psycopg.rows import dict_row, tuple_row
from psycopg.types.json import Jsonb
from pydantic import ValidationError
from pydantic_core import to_json

from application_state.agent_conversation.types import (
    CompletedPlanAskPair,
    Conversation,
    ConversationCommandReceipt,
    CommandResolutionRecordV1,
    Draft,
    HistoricalReference,
    LegacyImportReceipt,
    PlanAskContextBasis,
    PlanAskHistoryAttributionV1,
    PlanEvidenceHistoryAttributionV1, PlanEvidenceHistoryAttributionV2, SurfaceEvidenceCompletionV2,
    PlanEvidenceHistoryAttributionV3, SurfaceEvidenceCompletionV3,
    PlanEvidenceHistoryAttributionV4, SurfaceEvidenceCompletionV4,
    PlanEvidenceHistoryAttributionV5, SurfaceEvidenceCompletionV5, PlanEvidenceHistoryAttributionV6, SurfaceEvidenceCompletionV6, PlanEvidenceHistoryAttributionV7, SurfaceEvidenceCompletionV7,
    SurfaceEvidenceCompletionV1,
    CompletionBindingEventV1,
    ConversationGraphWriteReceipt,
    GraphTurnCompletion,
    GraphTurnExecution,
    PlanWorldGraphExecution,
    PlayRulesIntentV1,
    Turn,
    TurnProvenance,
    WorldPointer,
    decode_plan_playable_target_reference,
    turn_idempotency_fingerprint,
    validate_completion_against_receipt,
    validate_execution_completion,
)
from application_state.agent_conversation.context_trace_store import close_context_trace_locked
from application_state.agent_conversation.types import (
    request_fingerprint as model_fingerprint,
)
from .rules_authority_reads import MixedCompletedTurnV1, MixedHistoryAttributionV1, TurnReadModel
from application_state.cli import assert_observed_schema_at_head
from application_state.errors import (
    ApplicationStateConflictError,
    ApplicationStateIntegrityError,
    ApplicationStateNotFoundError,
    ApplicationStateUnavailableError,
)
from application_state.storage_observation import storage_phase

_CONVERSATION_COLS = """
    conversation_id, world_id, status, revision, next_turn_sequence,
    created_at, updated_at, archived_at
"""
_WORLD_COLS = "world_id, active_conversation_id, pointer_revision AS revision"
_TURN_BASE_COLS = """
    turn_id, conversation_id, world_id, idempotency_key, sequence, revision,
    status, user_text, assistant_text, failure_code, surface_resolution,
    surface_id, surface_instance_id, submitted_intent_fingerprint_v1, attempt,
    submitted_intent_fingerprint_v2, graph_context_receipt, completion,
    graph_context_execution, play_context_receipt,
    claim_expires_at, accepted_at, completed_at, updated_at
"""
def _rules_summary_select(owner: str) -> str:
    # The correlated PK lookup shares the turn statement snapshot. SQL byte CASE
    # happens before any summary transfer; no ledger/source body is selected.
    return f"""(SELECT jsonb_build_object(
        'state', x.payload->>'state', 'revision', x.revision,
        'oversized', x.accepted_binding IS NOT NULL AND octet_length(x.accepted_binding::text)>40960,
        'binding', CASE WHEN octet_length(x.accepted_binding::text)<=40960 THEN x.accepted_binding ELSE NULL END,
        'seal', x.accepted_binding_sha256)
        FROM agent.turn_rules_execution x
        WHERE x.turn_id={owner}.turn_id AND x.product_attempt={owner}.attempt) AS rules_summary"""


def journal_root_select(owner: str) -> str:
    """Only a separately journaled write can cross turns. Local effects own their claim directly."""
    return f"(SELECT g.root_turn_id FROM agent.turn_graph_write g WHERE g.turn_id = {owner}.turn_id)"


def graph_write_select(owner: str) -> str:
    # One lookup per turn. A capability holds its own submitted input, never
    # that of the earlier turn it answers or the root of a journaled write.
    return f"""(SELECT jsonb_build_object('key', c.capability, 'inputs',
                   jsonb_path_query_array(c.opening, '$.execution.policy.action ? (
                       @.surface_id == "world" && @.intent.schema == "dmb_world_question_intent_v1"
                   ).intent.authored_references'))
                 FROM agent.capability_claim c
                 WHERE c.turn_id = {owner}.turn_id) AS capability_projection,
               {journal_root_select(owner)} AS graph_write_root_turn_id,
               (SELECT g.receipt FROM agent.turn_graph_write g
                 WHERE g.turn_id = {owner}.turn_id) AS graph_write_receipt"""


_TURN_COLS = (
    _TURN_BASE_COLS
    + ", answer_composition_kind, "
    + _rules_summary_select("agent.turn") + ", " + graph_write_select("agent.turn")
)
# A running execution may gain a checkpoint while a reader waits on its root lock.
_TURN_LOCK_COLS = _TURN_COLS.replace(
    "graph_context_execution, play_context_receipt",
    "CASE WHEN status = 'running' THEN NULL "
    "ELSE graph_context_execution END AS graph_context_execution, play_context_receipt",
)
# The inline base and ordered suffix must share the SELECT snapshot.
_TURN_READ_COLS = _TURN_COLS.replace(
    "graph_context_execution, play_context_receipt",
    "CASE WHEN status = 'running' THEN "
    "agent.reconstruct_plan_execution(turn_id, revision, attempt, graph_context_execution) "
    "ELSE graph_context_execution END AS graph_context_execution, play_context_receipt",
)
_TURN_COLS_T = (
    ", ".join(f"t.{column.strip()}" for column in _TURN_BASE_COLS.split(","))
    + ", t.answer_composition_kind, "
    + _rules_summary_select("t") + ", " + graph_write_select("t")
)
_TURN_READ_COLS_T = _TURN_COLS_T.replace(
    "t.graph_context_execution, t.play_context_receipt",
    "CASE WHEN t.status = 'running' THEN "
    "agent.reconstruct_plan_execution(t.turn_id, t.revision, t.attempt, t.graph_context_execution) "
    "ELSE t.graph_context_execution END AS graph_context_execution, t.play_context_receipt",
)
_DRAFT_COLS = """
    world_id, conversation_id, draft_id, revision, body, request_fingerprint,
    surface_resolution, surface_id, surface_instance_id,
    primary_resolution, primary_kind,
    primary_object_id, primary_revision, primary_content_sha256,
    primary_object_revision, primary_work_revision_id, primary_revision_n,
    selected_resolution, selected_kind, selected_object_id, selected_revision,
    selected_content_sha256, selected_object_revision, selected_work_revision_id,
    selected_revision_n, source_fingerprint, retired_at, created_at, updated_at
"""


def _reference_from_row(row: dict[str, Any]) -> HistoricalReference:
    return HistoricalReference(
        resolution=row["resolution"],
        kind=row["kind"],
        object_id=row["object_id"],
        revision=row["revision"],
        content_sha256=row["content_sha256"],
        object_revision=row["object_revision"],
        work_revision_id=row["work_revision_id"],
        revision_n=row["revision_n"],
    )


def _reference_values(reference: HistoricalReference) -> tuple[Any, ...]:
    return (
        reference.resolution,
        reference.kind,
        reference.object_id,
        reference.revision,
        reference.content_sha256,
        reference.object_revision,
        reference.work_revision_id,
        reference.revision_n,
    )


def _turn_references(
    conn: psycopg.Connection, turn_id: UUID
) -> tuple[HistoricalReference, list[HistoricalReference], HistoricalReference]:
    return _references_from_rows(_turn_reference_rows(conn, turn_id))


def _turn_reference_rows(conn, turn_id, *, lock=False):
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT reference_role, ordinal, resolution, kind, object_id, revision,
                   content_sha256, object_revision, work_revision_id, revision_n
            FROM agent.turn_reference
            WHERE turn_id = %s
            ORDER BY CASE reference_role WHEN 'primary' THEN 0 WHEN 'supporting' THEN 1 ELSE 2 END,
                     ordinal
            LIMIT 35
            """ + (" FOR SHARE" if lock else ""),
            (turn_id,),
        )
        rows = cur.fetchall()
    return rows


@storage_phase("locked_load")
def _lock_plan_session_image(conn, world_id, turn_id, *, execution_digest=True):
    """Read the locked storage image with a compact inline execution proof.

    This is a transaction-local guard input, not an admission receipt. Its caller
    must retain the root lock, validate the initial complete Turn and join fresh
    source/Rules owners before IO. SQL NULL and JSON null remain distinct.
    """
    json_columns = frozenset({"graph_context_receipt", "graph_context_execution",
                              "completion", "play_context_receipt", "graph_write_receipt"})
    columns = tuple(name.strip() for name in _TURN_BASE_COLS.split(","))
    selected = ", ".join(
        "pg_catalog.sha256(pg_catalog.jsonb_send(graph_context_execution)) AS graph_context_execution"
        if execution_digest and name == "graph_context_execution" else
        f"pg_catalog.jsonb_send({name}) AS {name}" if name in json_columns else name
        for name in (*columns, "answer_composition_kind", "request_fingerprint",
                     "idempotency_fingerprint", "submitted_intent_schema"))
    with conn.cursor(row_factory=dict_row, binary=True) as cur:
        cur.execute(f"SELECT {selected} FROM agent.turn "
                    "WHERE world_id=%s AND turn_id=%s FOR UPDATE", (world_id, turn_id))
        row = cur.fetchone()
        if row is None:
            return None
        references = _turn_reference_rows(conn, turn_id, lock=True)
        # Apply the existing provenance bound and structural refusal owner.
        _references_from_rows(references)
        # Keep Rules' existing SQL transfer caps before moving either JSON body.
        # Individual columns preserve SQL NULL, JSON null and scalar types.
        cur.execute("SELECT turn_id,product_attempt,revision, "
                    "CASE WHEN octet_length(payload::text)<=327680 "
                    "THEN pg_catalog.jsonb_send(payload) ELSE NULL END AS payload, "
                    "accepted_binding IS NOT NULL AND "
                    "octet_length(accepted_binding::text)>40960 AS binding_oversized, "
                    "CASE WHEN octet_length(accepted_binding::text)<=40960 "
                    "THEN pg_catalog.jsonb_send(accepted_binding) ELSE NULL END AS accepted_binding, "
                    "accepted_binding_sha256 FROM agent.turn_rules_execution "
                    "WHERE turn_id=%s AND product_attempt=%s FOR SHARE",
                    (turn_id, row["attempt"]))
        rules = cur.fetchone()
        if rules is not None and rules["payload"] is None:
            raise ApplicationStateIntegrityError("Rules ledger exceeds its SQL transfer cap")
        if rules is not None and rules["binding_oversized"]:
            raise ApplicationStateIntegrityError("Rules accepted binding exceeds its SQL transfer cap")

    def scalar(value):
        if isinstance(value, (bytes, bytearray, memoryview)):
            return bytes(value)
        if value is None or type(value) in (str, int, bool, UUID, datetime):
            return value
        raise ApplicationStateIntegrityError("Session storage image contains an unexpected scalar")

    return (tuple((name, scalar(value)) for name, value in row.items()),
            tuple(tuple((name, scalar(value)) for name, value in reference.items())
                  for reference in references),
            None if rules is None else tuple((name, scalar(value)) for name, value in rules.items()))


def _activate_plan_checkpoint(conn, turn):
    return _lock_plan_checkpoint(conn, turn.turn_id, turn.revision, turn.attempt,
        len(turn.graph_context_execution.events), start=True)[2]


def _insert_plan_checkpoint(conn, turn_id, revision, attempt, count):
    expected = (turn_id, revision, attempt, count, count)
    inserted = conn.execute(
        "INSERT INTO agent.plan_execution_checkpoint "
        "(turn_id, revision, attempt, base_count, event_count) VALUES (%s,%s,%s,%s,%s) "
        "RETURNING turn_id, revision, attempt, base_count, event_count",
        expected,
    ).fetchone()
    if inserted != expected:
        raise ApplicationStateIntegrityError("Plan checkpoint creation differs from its locked root")
    return inserted[1:]


def _lock_plan_checkpoint(conn, turn_id, revision, attempt, count, *, start=False):
    """Bind the marker to a root the caller already holds locked."""
    checkpoint = conn.execute(
        "SELECT revision, attempt, base_count, event_count "
        "FROM agent.plan_execution_checkpoint WHERE turn_id=%s FOR UPDATE",
        (turn_id,),
    ).fetchone()
    if checkpoint is None and start:
        return _insert_plan_checkpoint(conn, turn_id, revision, attempt, count)
    if checkpoint is None or checkpoint[:2] != (revision, attempt) or checkpoint[3] != count:
        raise ApplicationStateIntegrityError("Plan event append differs from its checkpoint")
    return checkpoint


def _read_locked_checkpoint_marker(conn, turn_id, *, check_extent):
    return conn.execute(
        """
        SELECT c.revision, c.attempt, c.base_count, c.event_count,
               c.xmin::text, c.ctid::text,
               NOT %s OR (
                   NOT EXISTS (SELECT 1 FROM agent.plan_execution_event e
                               WHERE e.turn_id=c.turn_id AND e.sequence<c.base_count)
                   AND NOT EXISTS (SELECT 1 FROM agent.plan_execution_event e
                                   WHERE e.turn_id=c.turn_id AND e.sequence>=c.event_count)
               )
        FROM agent.plan_execution_checkpoint c WHERE c.turn_id=%s FOR UPDATE OF c
        """,
        (check_extent, turn_id),
    ).fetchone()


def _verify_plan_checkpoint(conn, turn, base_count, *, marker_version=None, check_extent=False):
    check_extent = check_extent or marker_version is not None
    actual = _read_locked_checkpoint_marker(conn, turn.turn_id, check_extent=check_extent)
    expected = (turn.revision, turn.attempt, base_count, len(turn.graph_context_execution.events))
    if (actual is None or actual[:4] != expected
            or (marker_version is not None and actual[4:6] != marker_version)
            or (check_extent and actual[6] is not True)):
        raise ApplicationStateIntegrityError("Plan session differs from current event checkpoint")
    return actual[4:6]


@dataclass(frozen=True)
class RetrievalCheckpointImage:
    storage: tuple
    base_count: int
    marker_version: tuple[str, str] | None = None


def capture_retrieval_checkpoint(conn, turn):
    """Capture the checkpoint of a private Turn already loaded under the root lock."""
    marker = _read_locked_checkpoint_marker(conn, turn.turn_id, check_extent=True)
    if marker is None:
        return None
    revision, attempt, base_count, event_count, xmin, ctid, extent_ok = marker
    if ((revision, attempt, event_count) != (turn.revision, turn.attempt, len(turn.graph_context_execution.events))
            or extent_ok is not True):
        raise ApplicationStateIntegrityError('Loaded retrieval prefix differs from its locked checkpoint')
    storage = _lock_plan_session_image(conn, turn.world_id, turn.turn_id)
    if storage is None:
        raise ApplicationStateIntegrityError('Loaded retrieval prefix has no locked root')
    return RetrievalCheckpointImage(storage, base_count, (xmin, ctid))


def guard_retrieval_checkpoint(conn, turn, checkpoint):
    """Prove the saved root and append-only checkpoint still own the prefix."""
    current = _lock_plan_session_image(conn, turn.world_id, turn.turn_id)
    if current != checkpoint.storage:
        raise ApplicationStateIntegrityError("Retrieval prefix differs from current locked storage")
    _verify_plan_checkpoint(conn, turn, checkpoint.base_count, marker_version=checkpoint.marker_version)


def capture_retrieval_checkpoint_after_rules_open(conn, turn, checkpoint, opened):
    """Carry a guarded prefix across creation or reopening of its Rules row."""
    from .rules_authority_events import RulesExecutionV1

    after = capture_retrieval_checkpoint(conn, turn)
    prior = checkpoint.storage
    if (after is None or after.base_count != checkpoint.base_count
            or after.marker_version != checkpoint.marker_version or after.storage[:2] != prior[:2]):
        raise ApplicationStateIntegrityError('Rules open changed its guarded retrieval prefix')
    if prior[2] is not None:
        if after.storage[2] != prior[2]:
            raise ApplicationStateIntegrityError('Rules reopen changed its stored ledger')
        return after
    rules = dict(after.storage[2] or ())
    raw = rules.get('payload', b'')
    if (rules.get('revision') != opened.revision
            or rules.get('accepted_binding') is not None or rules.get('accepted_binding_sha256') is not None
            or raw[:1] != b'\x01'):
        raise ApplicationStateIntegrityError('Rules open did not acknowledge the admitted ledger')
    try:
        persisted = RulesExecutionV1.model_validate_json(raw[1:])
    except ValueError as exc:
        raise ApplicationStateIntegrityError('Rules open acknowledged an invalid ledger') from exc
    if persisted != opened.execution:
        raise ApplicationStateIntegrityError('Rules open acknowledged a different ledger')
    return after


def renew_retrieval_checkpoint(conn, turn, checkpoint, *, lease_seconds):
    """Advance the lease on an exact locked prefix without reconstructing it."""
    guard_retrieval_checkpoint(conn, turn, checkpoint)
    started = database_clock(conn)
    renewed = renew_turn_claim(conn, world_id=turn.world_id, turn_id=turn.turn_id,
        expected_revision=turn.revision, lease_seconds=lease_seconds, retained_turn=turn)
    if renewed is None:
        raise ApplicationStateConflictError('Retrieval claim expired or moved during renewal')
    image = _lock_plan_session_image(conn, turn.world_id, turn.turn_id)
    finished = database_clock(conn)
    before = checkpoint.storage
    duration = timedelta(seconds=lease_seconds)
    expected = dict(before[0]) | {'revision': turn.revision + 1,
        'updated_at': renewed.updated_at, 'claim_expires_at': renewed.claim_expires_at}
    if (image is None or dict(image[0]) != expected or image[1:] != before[1:]
            or not started <= renewed.updated_at <= finished
            or not started + duration <= renewed.claim_expires_at <= finished + duration):
        raise ApplicationStateIntegrityError('Retrieval renewal changed its locked storage image')
    marker = _verify_plan_checkpoint(conn, renewed, checkpoint.base_count, check_extent=True)
    return renewed, RetrievalCheckpointImage(image, checkpoint.base_count, marker)


def _read_plan_checkpoint(conn, turn_id, revision, attempt):
    return conn.execute(
        "SELECT agent.reconstruct_plan_execution(turn_id,%s,%s,graph_context_execution) "
        "FROM agent.turn WHERE turn_id=%s",
        (revision, attempt, turn_id),
    ).fetchone()[0]


def _retire_plan_checkpoint(conn, turn_id, revision, attempt):
    removed = conn.execute(
        "DELETE FROM agent.plan_execution_checkpoint WHERE turn_id=%s "
        "RETURNING revision, attempt", (turn_id,),
    ).fetchone()
    if removed is not None and removed != (revision, attempt):
        raise ApplicationStateIntegrityError("Plan settlement crossed its checkpoint claim")
    return removed is not None


def _settle_plan_checkpoint(conn, row, *, prior_revision, prior_attempt) -> bool:
    """Restore the canonical inline execution under the caller's root lock."""
    # Rows with no checkpoint need no reconstruction or rewrite.
    if conn.execute(
        "SELECT 1 FROM agent.plan_execution_checkpoint WHERE turn_id=%s",
        (row["turn_id"],),
    ).fetchone() is None:
        return False
    execution = _read_plan_checkpoint(conn, row["turn_id"], prior_revision, prior_attempt)
    world_id = row["world_id"]
    before = _lock_plan_session_image(conn, world_id, row["turn_id"], execution_digest=False)
    stored = conn.execute(
        "WITH expected AS (SELECT %s::jsonb AS execution) "
        "UPDATE agent.turn SET graph_context_execution=expected.execution FROM expected "
        "WHERE turn_id=%s AND revision=%s AND attempt=%s "
        "RETURNING pg_catalog.jsonb_send(agent.turn.graph_context_execution), "
        "pg_catalog.jsonb_send(expected.execution)",
        (Jsonb(execution), row["turn_id"], row["revision"], row["attempt"]),
    ).fetchone()
    if stored is None or stored[0] != stored[1]:
        raise ApplicationStateIntegrityError("Plan settlement changed its execution")
    after = _lock_plan_session_image(conn, world_id, row["turn_id"], execution_digest=False)
    expected_root = dict(before[0]) | {"graph_context_execution": bytes(stored[1])}
    if after is None or dict(after[0]) != expected_root or after[1:] != before[1:]:
        raise ApplicationStateIntegrityError("Plan settlement changed its locked storage image")
    if not _retire_plan_checkpoint(conn, row["turn_id"], prior_revision, prior_attempt):
        raise ApplicationStateIntegrityError("Plan settlement lost its checkpoint")
    row["graph_context_execution"] = execution
    return True


def finish_retrieval_checkpoint(conn, turn):
    """Finish the checkpoint for a verified, locked execution before completing it."""
    execution = turn.graph_context_execution.model_dump(mode="json", by_alias=True)
    row = {"turn_id": turn.turn_id, "world_id": turn.world_id,
           "revision": turn.revision, "attempt": turn.attempt,
           "graph_context_execution": execution}
    _settle_plan_checkpoint(conn, row, prior_revision=turn.revision, prior_attempt=turn.attempt)
    if row["graph_context_execution"] != execution:
        raise ApplicationStateIntegrityError("Retrieval checkpoint differs from its verified execution")


@storage_phase("write_readback")
def _append_plan_session_events(conn, *, world_id, turn_id, before, execution, prior_count, start_checkpoint=False):
    """Advance the existing claim and acknowledge only the newly admitted events."""
    prior = dict(before[0])
    if (prior["world_id"], prior["turn_id"], prior["status"]) != (world_id, turn_id, "running"):
        raise ApplicationStateIntegrityError("Plan event append requires its running locked root")
    if len(execution.events) <= prior_count:
        raise ApplicationStateIntegrityError("Plan event append requires a nonempty suffix")
    checkpoint = _lock_plan_checkpoint(conn, turn_id, prior["revision"], prior["attempt"], prior_count,
        start=start_checkpoint)
    root_ack = conn.execute(
        "UPDATE agent.turn SET revision = revision + 1, updated_at = clock_timestamp() "
        "WHERE world_id=%s AND turn_id=%s AND status='running' AND revision=%s "
        "AND attempt=%s AND claim_expires_at>clock_timestamp() RETURNING revision, updated_at, "
        "updated_at BETWEEN statement_timestamp() AND clock_timestamp()",
        (world_id, turn_id, prior["revision"], prior["attempt"]),
    ).fetchone()
    if root_ack is None:
        return None
    suffix = Jsonb([event.model_dump(mode="json", by_alias=True)
                    for event in execution.events[prior_count:]])
    suffix_ack = conn.execute(
        """
        WITH expected AS (
            SELECT (payload->>'sequence')::integer AS sequence, payload
            FROM jsonb_array_elements(%s::jsonb) AS item(payload)
        ), stored AS (
            INSERT INTO agent.plan_execution_event(turn_id, sequence, payload)
            SELECT %s, sequence, payload FROM expected RETURNING turn_id, sequence, payload
        )
        SELECT count(*), bool_and(stored.turn_id=%s
                   AND pg_catalog.jsonb_send(stored.payload)=pg_catalog.jsonb_send(expected.payload))
        FROM stored JOIN expected USING (sequence)
        """,
        (suffix, turn_id, turn_id),
    ).fetchone()
    if suffix_ack != (len(execution.events) - prior_count, True):
        raise ApplicationStateIntegrityError("Plan event suffix differs from its SQL acknowledgement")
    marker_ack = conn.execute(
        "UPDATE agent.plan_execution_checkpoint SET revision=%s,event_count=%s "
        "WHERE turn_id=%s AND revision=%s AND attempt=%s AND event_count=%s "
        "RETURNING turn_id, revision, attempt, base_count, event_count, xmin::text, ctid::text",
        (prior["revision"] + 1, len(execution.events), turn_id,
         prior["revision"], prior["attempt"], prior_count),
    ).fetchone()
    if marker_ack is None or marker_ack[:5] != (
        turn_id, prior["revision"] + 1, prior["attempt"], checkpoint[2], len(execution.events),
    ):
        raise ApplicationStateIntegrityError("Plan event checkpoint differs from its SQL acknowledgement")
    after = _lock_plan_session_image(conn, world_id, turn_id)
    if (after is None or after[1:] != before[1:] or root_ack[0] != prior["revision"] + 1
            or dict(after[0]) != prior | {"revision": root_ack[0], "updated_at": root_ack[1]}
            or root_ack[2] is not True):
        raise ApplicationStateIntegrityError("Plan event acknowledgement changed its locked storage image")
    return RetrievalCheckpointImage(after, marker_ack[3], marker_ack[5:])


def append_retrieval_checkpoint(conn, previous, execution, *, start_checkpoint=False):
    """Persist a validated retrieval continuation through the shared suffix store."""
    updated, _ = append_retrieval_checkpoint_with_image(
        conn, previous, execution, start_checkpoint=start_checkpoint,
    )
    return updated


def append_retrieval_checkpoint_with_image(conn, previous, execution, *,
                                           start_checkpoint=False, guarded_image=None):
    from .native_execution import NATIVE_WRITER_TYPES, _join_turn_fields, _join_turn_lifecycle

    prefix = previous.graph_context_execution
    prior_count = len(prefix.events)
    if (len(execution.events) <= prior_count
            or any(new is not old and new != old for new, old in zip(execution.events, prefix.events))
            or execution.model_copy(update={"events": prefix.events}) != prefix):
        raise ApplicationStateIntegrityError("Retrieval append changed its committed history")
    image = (guarded_image.storage if guarded_image is not None
             else _lock_plan_session_image(conn, previous.world_id, previous.turn_id))
    if image is None:
        return None, None
    root = dict(image[0])
    if (root["revision"], root["attempt"]) != (previous.revision, previous.attempt):
        return None, None
    if type(execution.events[-1]) in NATIVE_WRITER_TYPES:
        if start_checkpoint:
            _activate_plan_checkpoint(conn, previous)
        return _persist_plan_writer_frontier(
            conn, previous, execution, image, guarded_checkpoint=guarded_image,
        ), None
    after = _append_plan_session_events(conn, world_id=previous.world_id,
        turn_id=previous.turn_id, before=image, execution=execution, prior_count=prior_count,
        start_checkpoint=start_checkpoint)
    if after is None:
        return None, None
    root = dict(after.storage[0])
    updated = previous.model_copy(update={"revision": root["revision"],
        "updated_at": root["updated_at"], "graph_context_execution": execution})
    _join_turn_fields(updated.graph_context_receipt, execution, updated.completion, updated.assistant_text, provenance=updated.provenance)
    _join_turn_lifecycle(updated)
    return updated, after


def _jsonb_integer_prefix(value):
    """Order JSON like UTF-8 PostgreSQL jsonb_send for integer-only input."""
    if isinstance(value, dict):
        keys = [(key.encode(), key) for key in value]
        keys.sort(key=lambda item: (len(item[0]), item[0]))
        return {key: _jsonb_integer_prefix(value[key]) for _, key in keys}
    if isinstance(value, list):
        return [_jsonb_integer_prefix(item) for item in value]
    if type(value) not in (int, bool, str, type(None)):
        raise ValueError("Writer prefix needs PostgreSQL numeric normalization")
    return value


def _writer_prefix_digest(prefix):
    try:
        ordered = _jsonb_integer_prefix(prefix)
    except ValueError:
        return None
    return sha256(b"\x01" + json.dumps(ordered, ensure_ascii=False).encode()).digest()


@storage_phase("write_readback")
def _persist_plan_writer_frontier(conn, turn, execution, session_image, *, guarded_checkpoint=None):
    """Settle the ordered checkpoint with its newly admitted writer event."""
    prior_count = len(turn.graph_context_execution.events)
    if len(execution.events) != prior_count + 1:
        raise ApplicationStateIntegrityError("Plan writer settlement requires one admitted event")
    before = _lock_plan_session_image(conn, turn.world_id, turn.turn_id)
    if before is None or before[:2] != session_image[:2]:
        raise ApplicationStateIntegrityError("Plan writer admission changed its locked root or provenance")
    prior = dict(before[0])
    # An exact marker has already proven this private prefix under the root
    # lock. Committed suffix rows are append-only. Bind the writer append to
    # the same marker, and let PostgreSQL assemble the final inline execution.
    marker = guarded_checkpoint.marker_version if guarded_checkpoint is not None else None
    payload = digest = None
    prefix_filter = expected_filter = ""
    prefix_args = expected_args = ()
    if marker is not None:
        prefix_filter = (
            " AND EXISTS (SELECT 1 FROM agent.plan_execution_checkpoint c "
            "WHERE c.turn_id=agent.turn.turn_id AND c.revision=agent.turn.revision "
            "AND c.attempt=agent.turn.attempt AND c.base_count=%s AND c.event_count=%s "
            "AND c.xmin::text=%s AND c.ctid::text=%s)"
        )
        prefix_args = (guarded_checkpoint.base_count, prior_count, *marker)
        event = execution.events[-1].model_dump(mode="json", by_alias=True)
    else:
        payload = execution.model_dump(mode="json", by_alias=True)
        candidate = dict(payload, events=payload["events"][:-1])
        digest = _writer_prefix_digest(candidate)
        expected_filter = " WHERE pg_catalog.sha256(pg_catalog.jsonb_send(execution))=%s"
        expected_args = (digest,)
        event = payload["events"][-1]
    ack = None
    with conn.cursor(row_factory=dict_row, binary=True) as cursor:
        if marker is not None or digest is not None:
            cursor.execute(
                "WITH prefix AS MATERIALIZED ("
                "SELECT agent.reconstruct_plan_execution(turn_id, revision, attempt, "
                "graph_context_execution) AS execution FROM agent.turn "
                "WHERE world_id=%s AND turn_id=%s AND status='running' "
                "AND revision=%s AND attempt=%s" + prefix_filter + "), "
                "expected AS (SELECT jsonb_set(execution, '{events}', "
                "(execution->'events') || jsonb_build_array(%s::jsonb)) AS execution "
                "FROM prefix" + expected_filter + ") "
                "UPDATE agent.turn SET graph_context_execution=expected.execution, "
                "revision=revision+1, updated_at=clock_timestamp() FROM expected "
                "WHERE world_id=%s AND turn_id=%s AND status='running' "
                "AND revision=%s AND attempt=%s AND claim_expires_at>clock_timestamp() "
                "RETURNING revision, updated_at, "
                "updated_at BETWEEN statement_timestamp() AND clock_timestamp() AS clock_ok, "
                "pg_catalog.jsonb_send(graph_context_execution) = "
                "pg_catalog.jsonb_send(expected.execution) AS exact, "
                "pg_catalog.sha256(pg_catalog.jsonb_send(expected.execution)) AS expected",
                (turn.world_id, turn.turn_id, turn.revision, turn.attempt, *prefix_args,
                 Jsonb(event), *expected_args,
                 turn.world_id, turn.turn_id, turn.revision, turn.attempt),
            )
            ack = cursor.fetchone()
        if ack is None and marker is None:
            # PostgreSQL remains the exact comparison owner for unsupported
            # representations or a digest mismatch. The claim is still locked.
            cursor.execute(
                "WITH expected AS (SELECT %s::jsonb AS execution) "
                "UPDATE agent.turn SET graph_context_execution=expected.execution, "
                "revision=revision+1, updated_at=clock_timestamp() FROM expected "
                "WHERE world_id=%s AND turn_id=%s AND status='running' "
                "AND revision=%s AND attempt=%s AND claim_expires_at>clock_timestamp() "
                "AND pg_catalog.jsonb_send(agent.reconstruct_plan_execution("
                "turn_id, revision, attempt, graph_context_execution)) = "
                "pg_catalog.jsonb_send(jsonb_set(expected.execution, '{events}', "
                "(expected.execution->'events') - (-1))) "
                "RETURNING revision, updated_at, "
                "updated_at BETWEEN statement_timestamp() AND clock_timestamp() AS clock_ok, "
                "pg_catalog.jsonb_send(graph_context_execution) = "
                "pg_catalog.jsonb_send(expected.execution) AS exact, "
                "pg_catalog.sha256(pg_catalog.jsonb_send(expected.execution)) AS expected",
                (Jsonb(payload), turn.world_id,
                 turn.turn_id, turn.revision, turn.attempt),
            )
            ack = cursor.fetchone()
    if ack is None:
        return None
    if ack["revision"] != turn.revision + 1 or ack["exact"] is not True:
        raise ApplicationStateIntegrityError("Plan writer settlement differs from its SQL acknowledgement")
    if not _retire_plan_checkpoint(conn, turn.turn_id, turn.revision, turn.attempt):
        raise ApplicationStateIntegrityError("Plan writer settlement lost its checkpoint")
    after = _lock_plan_session_image(conn, turn.world_id, turn.turn_id)
    expected = prior | {"revision": ack["revision"], "updated_at": ack["updated_at"],
                        "graph_context_execution": bytes(ack["expected"])}
    if (after is None or dict(after[0]) != expected or after[1:] != before[1:]
            or ack["clock_ok"] is not True):
        raise ApplicationStateIntegrityError("Plan writer settlement changed its locked storage image")
    # The writer admission already ran the full prospective execution codec.
    # The final locked image proves all other Turn fields and provenance stayed
    # byte-identical, apart from the Postgres-acknowledged revision and clock.
    from .native_execution import _join_turn_fields, _join_turn_lifecycle

    settled = turn.model_copy(update={
        "revision": ack["revision"], "updated_at": ack["updated_at"],
        "graph_context_execution": execution,
    })
    _join_turn_fields(settled.graph_context_receipt, execution,
                      settled.completion, settled.assistant_text, provenance=settled.provenance)
    _join_turn_lifecycle(settled)
    return settled


def _references_from_rows(rows):
    # One primary + up to32 supporting + one selected. The SQL sentinel row
    # detects excess rather than silently truncating a corrupt provenance set.
    if len(rows)>34:
        raise ApplicationStateIntegrityError("turn provenance exceeds its transfer bound")
    primary = next((r for r in rows if r["reference_role"] == "primary"), None)
    selected = next((r for r in rows if r["reference_role"] == "selected"), None)
    if primary is None or selected is None:
        raise ApplicationStateIntegrityError(
            "turn is missing typed primary/selected provenance"
        )
    return (
        _reference_from_row(primary),
        [_reference_from_row(r) for r in rows if r["reference_role"] == "supporting"],
        _reference_from_row(selected),
    )


def load_action_receipts(conn, rows):
    """Project only committed local operations in this bounded history page."""
    from . import surface_action_catalog as catalog

    batches = {}
    for row in rows:
        claim = row.pop("capability_projection", None)
        if claim:
            row["capability_key"] = claim["key"]
            row["authored_reference_inputs"] = claim["inputs"]
        key = row.get("capability_key")
        if not key or row["status"] != "completed":
            continue
        registration = catalog.CAPABILITIES.get(key)
        if registration and registration.atomic:
            batches.setdefault((key, row["world_id"], row["conversation_id"]), {})[row["turn_id"]] = row
    for (key, world, conversation), candidates in batches.items():
        owner = catalog.CAPABILITIES[key].atomic
        with conn.cursor(row_factory=tuple_row) as cur:
            committed = cur.execute(
                """SELECT turn_id FROM agent.objective_transition
                   WHERE turn_id=ANY(%s) AND capability=%s AND outcome='committed'""",
                (list(candidates), key),
            ).fetchall()
        if not committed:
            continue
        answers = {ident: candidates[ident]["assistant_text"] for ident, in committed}
        for ident, receipt in owner.load(conn, world, conversation, answers).items():
            row = candidates[ident]
            if owner.history_field in row or any(row.get(field) is not None for field in (
                "graph_write_receipt", "revision_receipt", "revision_replay", "pending_question",
            )):
                raise ApplicationStateIntegrityError("Multiple results on one saved turn")
            row[owner.history_field] = receipt


def _turn_reference_page(conn: psycopg.Connection, rows: list[dict[str, Any]]):
    """Batch only IDs admitted by the bounded owning turn query, never caller IDs."""
    if not rows:
        return {}
    if len(rows) > 100:
        raise ApplicationStateIntegrityError(
            "turn reference page exceeds its read bound"
        )
    admitted = {row["turn_id"]: [] for row in rows}
    if len(admitted) != len(rows):
        raise ApplicationStateIntegrityError("turn page contains duplicate identities")
    load_action_receipts(conn, rows)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """SELECT admitted.turn_id,r.*
            FROM unnest(%s::uuid[]) AS admitted(turn_id)
            CROSS JOIN LATERAL (
                SELECT reference_role,ordinal,resolution,kind,object_id,revision,
                    content_sha256,object_revision,work_revision_id,revision_n
                FROM agent.turn_reference WHERE turn_id=admitted.turn_id
                ORDER BY CASE reference_role WHEN 'primary' THEN 0 WHEN 'supporting' THEN 1 ELSE 2 END,ordinal
                LIMIT 35
            ) r
            ORDER BY admitted.turn_id,CASE r.reference_role WHEN 'primary' THEN 0 WHEN 'supporting' THEN 1 ELSE 2 END,r.ordinal""",
            (list(admitted),),
        )
        for reference in cur.fetchall():
            admitted[reference["turn_id"]].append(reference)
    return {
        identity: _references_from_rows(references)
        for identity, references in admitted.items()
    }


def turn_provenance(row, references):
    primary, supporting, selected = references
    graph_write_root = row.get("graph_write_root_turn_id")
    return TurnProvenance(
        capability_reply=True if row.get("capability_key") and graph_write_root is None else None,
        direct_graph_write=True if graph_write_root is not None else None,
        graph_write_root_turn_id=graph_write_root,
        world_id=row["world_id"],
        surface_resolution=row["surface_resolution"],
        surface_id=row["surface_id"],
        surface_instance_id=row["surface_instance_id"],
        primary_work=primary,
        supporting_work=supporting,
        selected_object=selected,
    )


# One recent 50-turn opening plus some overlap. Only the pure decoder is
# memoized. Never expose its mutable result or bypass a fresh database read.
# Large native executions in the 50-turn Adventure sample reached 75,912 bytes.
_OPENING_MAX_BYTES = 80 * 1024


@lru_cache(maxsize=64)
def _validated_opening_turn(wire: bytes) -> Turn:
    return Turn.model_validate_json(wire)


def _turn_from_row(
    conn: psycopg.Connection, row: dict[str, Any], *, references=None, proposal_payloads=None,
    opening=False, project_only=False,
) -> TurnReadModel:
    from .rules_authority_reads import (
        CompletedTurnEnvelopeV1,
        MixedCompletedTurnV1,
    )
    if references is None:
        load_action_receipts(conn, [row])
    provenance = turn_provenance(
        row,
        references
        if references is not None
        else _turn_references(conn, row["turn_id"]),
    )
    fields = {
        key: row[key]
        for key in row
        if key
        not in {
            "surface_resolution",
            "surface_id",
            "surface_instance_id",
            "capability_key",
            "authored_reference_inputs",
            "graph_write_root_turn_id",
            "answer_composition_kind",
            "rules_summary",
        }
    } | {"provenance": provenance}
    # psycopg returns JSON arrays as Python lists. Decode the native JSON columns
    # in JSON mode so strict immutable tuple fields retain their wire semantics.
    from .types import (
        PlayWorldGraphContextReceiptV1,
        PlayWorldGraphExecutionV1,
        PlayWorldGraphCompletionV1,
    )
    import json
    from .native_statement_input import NativeStatementContextReceiptV1
    from .native_statement_answer import NativeStatementCompletionV1
    from .types import NativeStatementExecutionV1, PlanSourceContextReceiptV1, PlanSourceExecutionV1, PlanNativeContextReceiptV1, PlanNativeExecutionV1

    from .native_context import SurfaceNativeContextReceiptV1, BuildPendingContextReceiptV1
    from .native_execution import SurfaceNativeExecutionV1, BuildPendingExecutionV1
    from .native_completion import SurfaceNativeCompletionV1

    column_codecs = (
        ("graph_context_receipt", BuildPendingContextReceiptV1),
        ("graph_context_execution", BuildPendingExecutionV1),
        ("graph_context_receipt", SurfaceNativeContextReceiptV1),
        ("graph_context_execution", SurfaceNativeExecutionV1),
        ("completion", SurfaceNativeCompletionV1),
        ("graph_context_receipt", PlanNativeContextReceiptV1),
        ("graph_context_execution", PlanNativeExecutionV1),
        ("graph_context_receipt", PlanSourceContextReceiptV1),
        ("graph_context_execution", PlanSourceExecutionV1),
        ("graph_context_receipt", PlayWorldGraphContextReceiptV1),
        ("graph_context_execution", PlayWorldGraphExecutionV1),
        ("completion", PlayWorldGraphCompletionV1),
        ("graph_context_receipt", NativeStatementContextReceiptV1),
        ("graph_context_execution", NativeStatementExecutionV1),
        ("completion", NativeStatementCompletionV1),
    )
    shared_models = (SurfaceNativeContextReceiptV1, SurfaceNativeExecutionV1, SurfaceNativeCompletionV1,
                     BuildPendingContextReceiptV1, BuildPendingExecutionV1)
    integrity_models = (*shared_models, NativeStatementContextReceiptV1,
                        NativeStatementExecutionV1, NativeStatementCompletionV1)
    matched_codecs = {
        key: model for key, model in column_codecs
        if isinstance(fields.get(key), dict)
        and fields[key].get("schema") == model.model_fields["schema_"].default
    }
    shared_base = (row["answer_composition_kind"] == "base"
                   and any(model in shared_models for model in matched_codecs.values()))
    for key, model in matched_codecs.items():
        if shared_base:
            # One complete wire decoder owns shared-native database freshness.
            # Parsing each column here and then constructing a Python Turn would
            # reconstruct the same mutable components a second time.
            break
        value = fields.get(key)
        if isinstance(value, dict) and value.get("schema") == model.model_fields["schema_"].default:
            try:
                with storage_phase("turn_decode_validation"):
                    fields[key] = model.model_validate_json(json.dumps(value, ensure_ascii=False))
            except ValidationError as exc:
                if model in integrity_models:
                    raise ApplicationStateIntegrityError("Stored native context failed typed validation") from exc
                raise
    shared_turn = None
    root_error = None
    if shared_base:
        try:
            with storage_phase("turn_decode_validation"):
                wire = to_json(fields)
                # A failed attempt can stay in every opening window until retried.
                # Its exact wire includes status, attempt, revision and failure.
                if (opening and len(wire) <= _OPENING_MAX_BYTES
                        and matched_codecs.get("graph_context_execution") is SurfaceNativeExecutionV1
                        and ((row["status"] == "completed"
                              and matched_codecs.get("completion") is SurfaceNativeCompletionV1)
                             or (row["status"] in {"failed", "interrupted"} and row["completion"] is None))):
                    shared_turn = _validated_opening_turn(wire)
                    if not project_only:
                        shared_turn = shared_turn.model_copy(deep=True)
                else:
                    shared_turn = Turn.model_validate_json(wire)
        except ValidationError as exc:
            # Preserve component-codec error priority before summary/root checks,
            # without a second decode of either the components or the Turn.
            bad_columns = {error["loc"][0] for error in exc.errors(include_url=False)
                           if error["loc"]}
            for key, model in matched_codecs.items():
                if key in bad_columns:
                    if model in integrity_models:
                        raise ApplicationStateIntegrityError("Stored native context failed typed validation") from exc
                    raise
            root_error = exc
    marker = row["answer_composition_kind"]
    summary = row["rules_summary"]
    # Mixed Rules bodies must reach their existing owner before Turn text equality.
    if marker == "base":
        from .rules_authority_reads import validate_base_composition_summary

        validate_base_composition_summary(summary)
        if root_error is not None:
            if matched_codecs.get("graph_context_receipt") in integrity_models:
                raise ApplicationStateIntegrityError("Native completion differs from its captured producing output") from root_error
            raise root_error
        try:
            if shared_base:
                turn = shared_turn
            else:
                with storage_phase("turn_decode_validation"):
                    turn = Turn(**fields)
        except ValidationError as exc:
            if isinstance(fields.get("graph_context_receipt"), (NativeStatementContextReceiptV1, SurfaceNativeContextReceiptV1)):
                raise ApplicationStateIntegrityError("Native completion differs from its captured producing output") from exc
            raise
        from .build_authoring import validate_stored_proposal

        validate_stored_proposal(conn, turn, turn.completion, proposal_payloads=proposal_payloads)
        if row.get("authored_reference_inputs") and turn.graph_context_execution is None:
            from .authored_reference_preview import transferred_input
            turn._transferred_references = transferred_input(row["authored_reference_inputs"], turn.world_id)
        return turn
    if marker!='rules_mixed_v1':
        raise ApplicationStateIntegrityError('mixed turn has missing or invalid accepted Rules summary')
    try:
        from .rules_authority_reads import read_completed_binding_summary
        binding=read_completed_binding_summary(summary,world_id=fields['world_id'],
            conversation_id=fields['conversation_id'],turn_id=fields['turn_id'],
            attempt=fields['attempt'],revision=fields['revision'])
        body = fields["assistant_text"]
        envelope = CompletedTurnEnvelopeV1(
            **{key: fields[key] for key in CompletedTurnEnvelopeV1.model_fields}
        )
        if binding.base_disposition == "approved":
            base_text = "\n".join(
                body[item.text_start : item.text_end]
                for item in binding.segment_map
                if item.domain == "base"
            )
            base_turn = Turn(**(fields | {"assistant_text": base_text}))
            from .build_authoring import validate_stored_proposal

            validate_stored_proposal(conn, base_turn, base_turn.completion, proposal_payloads=proposal_payloads)
            projection = {"kind": "approved", "turn": base_turn}
        elif binding.base_disposition == "absent":
            if any(
                fields[key] is not None
                for key in (
                    "graph_context_receipt",
                    "graph_context_execution",
                    "completion",
                )
            ):
                raise ValueError("absent base carries Graph authority")
            projection = {"kind": "absent"}
        else:
            if fields["completion"] is not None:
                from .native_completion import require_object_only_completion
                require_object_only_completion(fields['completion'])
            projection = {
                "kind": "unclaimed",
                "graph_context_receipt": fields["graph_context_receipt"],
                "graph_context_execution": fields["graph_context_execution"],
                'completion':fields['completion'],
            }
        return MixedCompletedTurnV1(
            schema="dmb_mixed_completed_turn_v1",
            envelope=envelope,
            assistant_text=body,
            accepted_binding=binding,
            accepted_binding_sha256=summary["seal"],
            base_projection=projection,
        )
    except (ValueError, TypeError, KeyError, ValidationError) as exc:
        raise ApplicationStateIntegrityError(
            "stored mixed turn failed Rules/base integrity validation"
        ) from exc


def _draft_references(
    conn: psycopg.Connection, draft_id: UUID
) -> list[HistoricalReference]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT resolution, kind, object_id, revision, content_sha256,
                   object_revision, work_revision_id, revision_n
            FROM agent.draft_reference
            WHERE draft_id = %s
            ORDER BY ordinal
            """,
            (draft_id,),
        )
        rows = cur.fetchall()
    return [_reference_from_row(row) for row in rows]


def _draft_from_row(conn: psycopg.Connection, row: dict[str, Any]) -> Draft:
    provenance = TurnProvenance(
        world_id=row["world_id"],
        surface_resolution=row["surface_resolution"],
        surface_id=row["surface_id"],
        surface_instance_id=row["surface_instance_id"],
        primary_work=HistoricalReference(
            resolution=row["primary_resolution"],
            kind=row["primary_kind"],
            object_id=row["primary_object_id"],
            revision=row["primary_revision"],
            content_sha256=row["primary_content_sha256"],
            object_revision=row["primary_object_revision"],
            work_revision_id=row["primary_work_revision_id"],
            revision_n=row["primary_revision_n"],
        ),
        supporting_work=_draft_references(conn, row["draft_id"]),
        selected_object=HistoricalReference(
            resolution=row["selected_resolution"],
            kind=row["selected_kind"],
            object_id=row["selected_object_id"],
            revision=row["selected_revision"],
            content_sha256=row["selected_content_sha256"],
            object_revision=row["selected_object_revision"],
            work_revision_id=row["selected_work_revision_id"],
            revision_n=row["selected_revision_n"],
        ),
    )
    return Draft(
        world_id=row["world_id"],
        conversation_id=row["conversation_id"],
        draft_id=row["draft_id"],
        revision=row["revision"],
        body=row["body"],
        provenance=provenance,
        retired_at=row["retired_at"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def lock_world_state(
    conn: psycopg.Connection, world_id: str, *, initialize_at: datetime | None = None,
) -> WorldPointer:
    with conn.cursor(row_factory=dict_row) as cur:
        lock = f"SELECT {_WORLD_COLS} FROM agent.world_state WHERE world_id = %s FOR UPDATE"
        cur.execute(lock, (world_id,))
        row = cur.fetchone()
        if row is None and initialize_at is not None:
            # Another first command can win the insert. Lock its committed
            # pointer in a fresh statement before checking the revision.
            cur.execute(
                """
                INSERT INTO agent.world_state (world_id, active_conversation_id, pointer_revision, updated_at)
                VALUES (%s, NULL, 0, %s)
                ON CONFLICT (world_id) DO NOTHING
                """,
                (world_id, initialize_at),
            )
            cur.execute(lock, (world_id,))
            row = cur.fetchone()
    if row is None:
        raise ApplicationStateIntegrityError("World state lock row was not created")
    return WorldPointer.model_validate(row)


def get_world_state(conn: psycopg.Connection, world_id: str) -> WorldPointer | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"SELECT {_WORLD_COLS} FROM agent.world_state WHERE world_id = %s",
            (world_id,),
        )
        row = cur.fetchone()
    return None if row is None else WorldPointer.model_validate(row)


def update_world_state(
    conn: psycopg.Connection,
    *,
    world_id: str,
    active_conversation_id: UUID | None,
    pointer_revision: int,
    now: datetime,
) -> WorldPointer:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            UPDATE agent.world_state
            SET active_conversation_id = %s, pointer_revision = %s, updated_at = %s
            WHERE world_id = %s
            RETURNING {_WORLD_COLS}
            """,
            (active_conversation_id, pointer_revision, now, world_id),
        )
        row = cur.fetchone()
    if row is None:
        raise ApplicationStateIntegrityError("World state update did not persist")
    return WorldPointer.model_validate(row)


def get_command_receipt(
    conn: psycopg.Connection, world_id: str, command_id: UUID
) -> tuple[ConversationCommandReceipt, str] | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT world_id, command_id, command_kind, conversation_id,
                   result_active_conversation_id AS active_conversation_id,
                   result_pointer_revision AS pointer_revision, recorded_at,
                   request_fingerprint
            FROM agent.command_receipt
            WHERE world_id = %s AND command_id = %s
            """,
            (world_id, command_id),
        )
        row = cur.fetchone()
    if row is None:
        return None
    fingerprint = row.pop("request_fingerprint")
    return ConversationCommandReceipt.model_validate(row), fingerprint


def insert_command_receipt(
    conn: psycopg.Connection,
    *,
    world_id: str,
    command_id: UUID,
    command_kind: str,
    request_fingerprint: str,
    expected_pointer_revision: int,
    expected_active_conversation_id: UUID | None,
    conversation_id: UUID,
    result_active_conversation_id: UUID | None,
    result_pointer_revision: int,
    recorded_at: datetime,
) -> ConversationCommandReceipt:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            INSERT INTO agent.command_receipt (
                world_id, command_id, command_kind, request_fingerprint,
                expected_pointer_revision, expected_active_conversation_id,
                conversation_id, result_active_conversation_id,
                result_pointer_revision, recorded_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING world_id, command_id, command_kind, conversation_id,
                      result_active_conversation_id AS active_conversation_id,
                      result_pointer_revision AS pointer_revision, recorded_at
            """,
            (
                world_id,
                command_id,
                command_kind,
                request_fingerprint,
                expected_pointer_revision,
                expected_active_conversation_id,
                conversation_id,
                result_active_conversation_id,
                result_pointer_revision,
                recorded_at,
            ),
        )
        row = cur.fetchone()
    if row is None:
        raise ApplicationStateIntegrityError(
            "conversation command receipt did not persist"
        )
    return ConversationCommandReceipt.model_validate(row)


def insert_conversation(
    conn: psycopg.Connection,
    *,
    conversation_id: UUID,
    world_id: str,
    status: str,
    revision: int,
    next_turn_sequence: int,
    now: datetime,
    archived_at: datetime | None,
) -> Conversation:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            INSERT INTO agent.conversation (
                conversation_id, world_id, status, revision, next_turn_sequence,
                created_at, updated_at, archived_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING {_CONVERSATION_COLS}
            """,
            (
                conversation_id,
                world_id,
                status,
                revision,
                next_turn_sequence,
                now,
                now,
                archived_at,
            ),
        )
        row = cur.fetchone()
    if row is None:
        raise ApplicationStateIntegrityError("conversation insert did not persist")
    return Conversation.model_validate(row)


def lock_conversation(
    conn: psycopg.Connection, world_id: str, conversation_id: UUID
) -> Conversation | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            SELECT {_CONVERSATION_COLS} FROM agent.conversation
            WHERE world_id = %s AND conversation_id = %s FOR UPDATE
            """,
            (world_id, conversation_id),
        )
        row = cur.fetchone()
    return None if row is None else Conversation.model_validate(row)


def get_conversation(
    conn: psycopg.Connection, world_id: str, conversation_id: UUID
) -> Conversation | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"SELECT {_CONVERSATION_COLS} FROM agent.conversation WHERE world_id = %s AND conversation_id = %s",
            (world_id, conversation_id),
        )
        row = cur.fetchone()
    return None if row is None else Conversation.model_validate(row)


def list_conversations(
    conn: psycopg.Connection, world_id: str, *, status: str | None, limit: int
) -> list[Conversation]:
    params: list[Any] = [world_id]
    status_clause = ""
    if status is not None:
        status_clause = "AND status = %s"
        params.append(status)
    params.append(limit)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            SELECT {_CONVERSATION_COLS} FROM agent.conversation
            WHERE world_id = %s {status_clause}
            ORDER BY updated_at DESC, conversation_id
            LIMIT %s
            """,
            params,
        )
        rows = cur.fetchall()
    return [Conversation.model_validate(row) for row in rows]


# Only an unclaimed World discussion can time out before dispatch. Other
# owners (notably Graph writes) retain their own recovery protocols. Use
# the same predicate at observation, first claim and conversation removal.
WORLD_OPENING_SECONDS = 60


def _world_opening_expired():
    return f"""accepted_at + make_interval(secs => {WORLD_OPENING_SECONDS}) <= clock_timestamp()
                AND graph_context_execution #>> '{{policy,action,surface_id}}' = 'world'"""


def delivery_status_sql():
    """Effective delivery of t, independent of its durable retry/claim state."""
    return f"""CASE
        WHEN t.status='completed' THEN 'completed'
        WHEN t.status='running' AND t.claim_expires_at > clock_timestamp() THEN 'running'
        WHEN t.status='accepted' AND t.accepted_at + make_interval(secs => {WORLD_OPENING_SECONDS}) > clock_timestamp()
            THEN 'accepted'
        WHEN EXISTS (SELECT 1 FROM agent.turn_graph_write w WHERE w.turn_id=t.turn_id)
            THEN 'effect_uncertain'
        WHEN t.status='running' THEN 'expired'
        WHEN t.status='accepted' AND ({_world_opening_expired()}) THEN 'abandoned'
        ELSE t.status::text END"""


def history_delivery_overrides(conn, world_id, turns):
    """Resolve only pending envelopes. Never change the turn used for authorizing retries."""
    envelopes = (getattr(turn, "envelope", turn) for turn in turns)
    pending = {
        meta.turn_id: meta.revision for meta in envelopes
        if meta.status in ("accepted", "running")
        or (meta.status != "completed" and meta.provenance.direct_graph_write)
    }
    if not pending:
        return {}
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(f"""SELECT turn_id,revision,status,{delivery_status_sql()} AS delivery_status
                         FROM agent.turn t WHERE world_id=%s AND turn_id=ANY(%s)""",
                    (world_id, list(pending)))
        rows = cur.fetchall()
    overrides = confirm_history_delivery(world_id, rows)
    observed = {row["turn_id"]: row["revision"] for row in rows}
    for key, revision in pending.items():
        if observed.get(key) != revision:
            overrides[key] = "checking"
    return overrides


def confirm_history_delivery(world_id, rows):
    """Confirm apparent lease loss without blocking the page or granting retry.

    Only stale candidates need a second connection. A read-only snapshot cannot
    lock a worker. A locked or replaced revision must be observed again.
    """
    candidates = {r["turn_id"]: r["revision"] for r in rows
                  if r["delivery_status"] in ("expired", "abandoned", "effect_uncertain")}
    if not candidates:
        return {}
    from application_state.unit_of_work import checked_unit_of_work
    with checked_unit_of_work() as current:
        confirmed = dict(current.execute(f"""
            SELECT turn_id,revision FROM agent.turn t
            WHERE world_id=%s AND turn_id=ANY(%s)
              AND ({delivery_status_sql()}) IN ('abandoned','expired','effect_uncertain')
            FOR SHARE OF t SKIP LOCKED""", (world_id, list(candidates))).fetchall())
    return {key: "unconfirmed" if confirmed.get(key) == revision else "checking"
            for key, revision in candidates.items()}


def turn_delivery_status(conn, world_id: str, key: UUID):
    """Serialize with in-flight renewal/completion before reporting lease loss.

    No execution decoding, retry projection, pointer switch or claim acquisition.
    A locked worker can still commit, so a timeout is never evidence of loss.
    """
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            SELECT t.turn_id, t.conversation_id, t.revision, t.surface_id, t.surface_instance_id,
                   i.client_turn_id, g.root_turn_id IS NOT NULL AS graph_write,
                   {delivery_status_sql()} AS status
              FROM agent.turn t
              LEFT JOIN agent.turn_client_identity i ON i.turn_id=t.turn_id
              LEFT JOIN agent.turn_graph_write g ON g.turn_id=t.turn_id
             WHERE t.world_id=%s AND t.idempotency_key=%s
             FOR SHARE OF t NOWAIT
            """, (world_id, key),
        )
        return cur.fetchone()


def retire_abandoned_openings_for_erasure(conn, world_id: str, conversation_id: UUID):
    # The erasure trigger protects all accepted turns. Retire only openings
    # already fenced from their first claim, atomically with deletion.
    conn.execute(
        f"""UPDATE agent.turn SET status='interrupted', revision=revision+1,
                   failure_code='opening_abandoned', completed_at=clock_timestamp(), updated_at=clock_timestamp()
             WHERE world_id=%s AND conversation_id=%s AND status='accepted' AND attempt=0
               AND ({_world_opening_expired()})
               AND NOT EXISTS (SELECT 1 FROM agent.turn_graph_write g WHERE g.turn_id=agent.turn.turn_id)""",
        (world_id, conversation_id),
    )


def conversation_has_live_reply(
    conn: psycopg.Connection, *, world_id: str, conversation_id: UUID,
) -> bool:
    return conn.execute(
        f"""SELECT EXISTS(
            SELECT 1 FROM agent.turn t
            WHERE world_id=%s AND conversation_id=%s
              AND status IN ('accepted','running')
              AND ({delivery_status_sql()}) IN ('accepted','running','effect_uncertain')
        )""",
        (world_id, conversation_id),
    ).fetchone()[0]



def world_has_pending_build_insertion(conn: psycopg.Connection, *, world_id: str) -> bool:
    # Only a preparation still bound to the current pointer can be confirmed.
    # The caller holds the same World lock used by Prepare and Confirm.
    return conn.execute(
        """SELECT EXISTS (
            SELECT 1 FROM agent.world_state AS world
            JOIN agent.build_proposal AS proposal
              ON proposal.world_id=world.world_id
             AND proposal.conversation_id=world.active_conversation_id
            JOIN agent.build_proposal_review AS review
              ON review.world_id=proposal.world_id AND review.action_id=proposal.action_id
            WHERE world.world_id=%s AND review.payload->>'state'='applying'
              AND proposal.payload #>> '{reservation,expected_pointer_revision}'=world.pointer_revision::text
        )""",
        (world_id,),
    ).fetchone()[0]


def update_conversation_state(
    conn: psycopg.Connection,
    *,
    world_id: str,
    conversation_id: UUID,
    expected_revision: int,
    status: str,
    next_turn_sequence: int,
    now: datetime,
    archived_at: datetime | None,
) -> Conversation | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            UPDATE agent.conversation
            SET status = %s, revision = revision + 1, next_turn_sequence = %s,
                updated_at = %s, archived_at = %s
            WHERE world_id = %s AND conversation_id = %s AND revision = %s
            RETURNING {_CONVERSATION_COLS}
            """,
            (
                status,
                next_turn_sequence,
                now,
                archived_at,
                world_id,
                conversation_id,
                expected_revision,
            ),
        )
        row = cur.fetchone()
    return None if row is None else Conversation.model_validate(row)


def advance_conversation_for_turn(
    conn: psycopg.Connection,
    *,
    world_id: str,
    conversation_id: UUID,
    expected_revision: int,
    now: datetime,
) -> tuple[int, int] | None:
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE agent.conversation
            SET revision = revision + 1, next_turn_sequence = next_turn_sequence + 1,
                updated_at = %s
            WHERE world_id = %s AND conversation_id = %s
              AND status = 'active' AND revision = %s
            RETURNING revision, next_turn_sequence - 1
            """,
            (now, world_id, conversation_id, expected_revision),
        )
        row = cur.fetchone()
    return None if row is None else (int(row[0]), int(row[1]))


def get_active_conversation_snapshot(
    conn: psycopg.Connection, world_id: str, *, check_schema: bool = False
) -> tuple[WorldPointer | None, Conversation | None]:
    columns = ", ".join(f"c.{column.strip()}" for column in _CONVERSATION_COLS.split(","))
    source = "agent.world_state AS w"
    selector = "WHERE w.world_id = %s"
    if check_schema:
        columns = f"""
            w.world_id AS pointer_world_id,
            ARRAY(SELECT version_num FROM application_state.schema_migrations LIMIT 2) AS schema_revisions,
            {columns}
        """
        source = """(VALUES (%s::text)) AS requested(world_id)
            LEFT JOIN agent.world_state AS w ON w.world_id = requested.world_id"""
        selector = ""
    try:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                f"""
                SELECT w.active_conversation_id, w.pointer_revision, {columns}
                FROM {source}
                LEFT JOIN agent.conversation AS c
                  ON c.conversation_id = w.active_conversation_id AND c.world_id = w.world_id
                {selector}
                """,
                (world_id,),
            )
            row = cur.fetchone()
    except psycopg.Error as exc:
        if not check_schema:
            raise
        if isinstance(exc, (psycopg.errors.UndefinedTable, psycopg.errors.UndefinedColumn)):
            assert_observed_schema_at_head([])
        raise ApplicationStateUnavailableError("Active conversation storage is unavailable.") from exc
    if check_schema:
        # The anchored query reads the stamp even when there is no pointer.
        with storage_phase("history_schema_readiness"):
            assert_observed_schema_at_head(row.pop("schema_revisions"))
        if row.pop("pointer_world_id") is None:
            return None, None
    if row is None:
        return None, None
    pointer = WorldPointer(
        world_id=world_id,
        active_conversation_id=row.pop("active_conversation_id"),
        revision=row.pop("pointer_revision"),
    )
    owner = Conversation.model_validate(row) if row["conversation_id"] is not None else None
    return pointer, owner


def get_turn_by_world_key(
    conn: psycopg.Connection, world_id: str, idempotency_key: UUID
) -> tuple[TurnReadModel, str, str, str | None, str | None] | None:
    """Find the durable turn receipt in a World, regardless of its conversation."""

    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            SELECT {_TURN_READ_COLS}, request_fingerprint, idempotency_fingerprint
            FROM agent.turn WHERE world_id = %s AND idempotency_key = %s
            """,
            (world_id, idempotency_key),
        )
        row = cur.fetchone()
    if row is None:
        return None
    request_hash = row.pop("request_fingerprint")
    idempotency_hash = row.pop("idempotency_fingerprint")
    return (
        _turn_from_row(conn, row),
        request_hash,
        idempotency_hash,
        row["submitted_intent_fingerprint_v1"],
        row["submitted_intent_fingerprint_v2"],
    )


def get_turn_conversation_baseline_hash(conn: psycopg.Connection, turn_id: UUID) -> str | None:
    row = conn.execute(
        "SELECT conversation_baseline_sha256 FROM agent.turn_client_identity WHERE turn_id = %s",
        (turn_id,),
    ).fetchone()
    return row[0] if row is not None else None


def get_turn(conn: psycopg.Connection, world_id: str, turn_id: UUID) -> TurnReadModel | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"SELECT {_TURN_READ_COLS} FROM agent.turn WHERE world_id = %s AND turn_id = %s",
            (world_id, turn_id),
        )
        row = cur.fetchone()
    return None if row is None else _turn_from_row(conn, row)


def lock_turn(conn: psycopg.Connection, world_id: str, turn_id: UUID) -> TurnReadModel | None:
    with storage_phase("locked_load"), conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"SELECT {_TURN_LOCK_COLS} FROM agent.turn WHERE world_id = %s AND turn_id = %s FOR UPDATE",
            (world_id, turn_id),
        )
        row = cur.fetchone()
        if row is not None and row["status"] == "running":
            # A lock waiter can receive an updated root while still holding its
            # original statement snapshot. Read the suffix after taking the lock.
            cur.execute(
                "SELECT agent.reconstruct_plan_execution(turn_id, revision, attempt, "
                f"graph_context_execution) AS graph_context_execution, {graph_write_select('agent.turn')} FROM agent.turn "
                "WHERE world_id=%s AND turn_id=%s",
                (world_id, turn_id),
            )
            row.update(cur.fetchone())
        if row is not None and row["status"] == "completed" and row["graph_write_root_turn_id"] is not None:
            # A completion that held this lock may have saved its receipt
            # after the lock waiter's original statement snapshot.
            cur.execute("SELECT receipt FROM agent.turn_graph_write WHERE turn_id = %s", (turn_id,))
            row["graph_write_receipt"] = cur.fetchone()["receipt"]
    return None if row is None else _turn_from_row(conn, row)


def list_turn_page(
    conn: psycopg.Connection,
    world_id: str,
    conversation_id: UUID,
    *,
    limit: int,
    before_sequence: int | None,
    lookahead: bool,
    opening: bool = False,
) -> tuple[list[TurnReadModel], bool]:
    rows, references, proposals, more = _turn_page_inputs(
        conn, world_id, conversation_id, limit=limit,
        before_sequence=before_sequence, lookahead=lookahead, opening=opening,
    )
    return [
        _turn_from_row(conn, row, references=references[row["turn_id"]], proposal_payloads=proposals,
                       opening=opening)
        for row in rows
    ], more


def opening_pairs(conn, world_id, conversation_id, *, before_sequence, access):
    """Project inside the repository. No mutable cached turn may escape."""
    from copy import deepcopy
    from .dialogue_projection import opening_pairs as project_pairs
    from .native_plan_opening import prior_graph_save
    from .offer_lineage import WORLD_HISTORY_LIMIT

    # Keep reference joins bounded per batch, without clipping the conversation.
    # Fetch every earlier page here, so no supplemental offer rows are needed.
    batches = []
    while True:
        rows, references, proposals, more = _turn_page_inputs(
            conn, world_id, conversation_id, limit=WORLD_HISTORY_LIMIT,
            before_sequence=before_sequence, lookahead=True, opening=False,
        )
        if not rows:
            break
        batches.append([_turn_from_row(conn, row, references=references[row["turn_id"]],
                        proposal_payloads=proposals, opening=True, project_only=True)
                        for row in rows])
        if not more:
            break
        before_sequence = rows[0]["sequence"]
    if not batches and get_conversation(conn, world_id, conversation_id) is None:
        raise ApplicationStateNotFoundError("conversation not found in verified World")
    turns = [turn for batch in reversed(batches) for turn in batch]
    dialogue, objective = project_pairs(turns, world_id=world_id, conversation_id=conversation_id,
                                        complete_history=True, access=access)
    # Pairs contain fresh dictionaries. An objective can reference
    # retained execution evidence, so detach it before giving it to the caller.
    return dialogue, deepcopy(objective), prior_graph_save(turns)


def _offer_quote(row):
    if row["status"] != "completed" or not isinstance(row["completion"], dict):
        return None
    return next((item["basis_quote"] for item in row["completion"].get("answer_segments") or ()
                 if isinstance(item, dict) and item.get("kind") == "revision_offer"), None)


def _include_offer_accounts(conn, world_id, conversation_id, page):
    """Reopen only clipped, cited answers for offers in this descending opening page."""
    oldest = page[-1]["sequence"]
    # Every row before the page predates every offer in it. Reopen only
    # exact matching cited replies, regardless of the pagination boundary.
    quotes = sorted({quote for row in page if (quote := _offer_quote(row))})
    if not quotes:
        return page
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""SELECT {_TURN_READ_COLS} FROM agent.turn
                WHERE world_id=%s AND conversation_id=%s AND status='completed'
                  AND sequence < %s
                  AND EXISTS (
                    SELECT 1 FROM unnest(%s::text[]) AS q(quote)
                    WHERE strpos(assistant_text, q.quote) > 0
                  )
                  AND (completion @? '$.saved_source_citations[0]'
                       OR completion @? '$.answer_segments[*] ? (@.kind == "related_page_claim")'
                       OR completion @? '$.native_body_citations[0]'
                       OR completion @? '$.native_assertion_citations[0]'
                       OR completion @? '$.native_clause_citations[0]')
                ORDER BY sequence DESC""",
            (world_id, conversation_id, oldest, quotes),
        )
        return [*page, *cur.fetchall()]


def _turn_page_inputs(conn, world_id, conversation_id, *, limit, before_sequence, lookahead, opening=False):
    clauses = ["world_id = %s", "conversation_id = %s"]
    params: list[Any] = [world_id, conversation_id]
    if before_sequence is not None:
        clauses.append("sequence < %s")
        params.append(before_sequence)
    params.append(limit + int(lookahead))
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            SELECT {_TURN_READ_COLS} FROM agent.turn
            WHERE {" AND ".join(clauses)} ORDER BY sequence DESC LIMIT %s
            """,
            params,
        )
        rows = cur.fetchall()
    page = rows[:limit]
    if opening and page and page[-1]["sequence"] > 1:
        page = _include_offer_accounts(conn, world_id, conversation_id, page)
    references = _turn_reference_page(conn, page)
    action_ids = set()
    for row in page:
        completion = row["completion"]
        if not isinstance(completion, dict) or completion.get("schema") not in {
            "dmb_build_authoring_completion_v1", "dmb_build_image_preparation_completion_v1",
        }:
            continue
        try:
            action_ids.add(UUID(completion["action_id"]))
        except (KeyError, ValueError, TypeError, AttributeError):
            # The turn codec owns malformed completion errors.
            continue
    proposal_payloads = {}
    if action_ids:
        proposal_payloads = dict(conn.execute(
            "SELECT action_id, payload FROM agent.build_proposal "
            "WHERE world_id=%s AND action_id=ANY(%s)",
            (world_id, list(action_ids)),
        ).fetchall())
    return tuple(reversed(page)), references, proposal_payloads, len(rows) > limit


_BUILD_DIALOGUE_CACHE_LIMIT = 128
_BUILD_DIALOGUE_VALUE_BYTES = 65_536
_build_dialogue_cache: OrderedDict[bytes, bytes] = OrderedDict()
_build_dialogue_lock = Lock()


def _build_dialogue_item(turn, *, access=None):
    from .dialogue_projection import completed_pair
    from .native_statement_input import digest

    result = completed_pair(turn)
    if result is None:
        return None
    if access is not None:
        access.collect(turn)
    envelope = turn.envelope if isinstance(turn, MixedCompletedTurnV1) else turn
    result.update(turn_id=str(envelope.turn_id),
        user_sha256=sha256(result["user"].encode()).hexdigest(),
        assistant_sha256=sha256(result["assistant"].encode()).hexdigest())
    if "collaboration" in result:
        result["collaboration_sha256"] = digest(result["collaboration"])
    return result


def _cached_build_dialogue_item(conn, row, references, proposals, *, access):
    completion = row["completion"]
    execution = row["graph_context_execution"]
    cacheable = (row["answer_composition_kind"] == "base" and row["status"] == "completed"
                 and isinstance(completion, dict) and completion.get("schema") == "dmb_surface_native_completion_v1"
                 and isinstance(execution, dict) and execution.get("schema") == "dmb_surface_native_execution_v1")
    if not cacheable:
        return _build_dialogue_item(
            _turn_from_row(conn, row, references=references, proposal_payloads=proposals), access=access,
        )
    # The underlying codec is pure for this completion family. Include every
    # input, including Rules summary and the fresh typed provenance witnesses.
    key = sha256(to_json((row, references), inf_nan_mode="constants")).digest()
    with _build_dialogue_lock:
        cached = _build_dialogue_cache.get(key)
        if cached is not None:
            _build_dialogue_cache.move_to_end(key)
    if cached is not None:
        return json.loads(cached)
    # completed_pair returns fresh dialogue and serializes cards. Keep the
    # execution private like opening_context, without copying it to discard it.
    item = _build_dialogue_item(_turn_from_row(
        conn, row, references=references, proposal_payloads=proposals, opening=True, project_only=True,
    ))
    encoded = to_json(item)
    if len(encoded) <= _BUILD_DIALOGUE_VALUE_BYTES:
        with _build_dialogue_lock:
            _build_dialogue_cache[key] = encoded
            _build_dialogue_cache.move_to_end(key)
            if len(_build_dialogue_cache) > _BUILD_DIALOGUE_CACHE_LIMIT:
                _build_dialogue_cache.popitem(last=False)
    return item


def list_build_dialogue(conn, world_id: str, conversation_id: UUID, *, before_sequence=None,
                        with_objective=False, prose_retry_id=None, access=None, require_conversation=False):
    from .dialogue_projection import project_opening
    from .offer_lineage import BUILD_HISTORY_LIMIT
    rows, references, proposals, _ = _turn_page_inputs(
        conn, world_id, conversation_id, limit=BUILD_HISTORY_LIMIT, before_sequence=before_sequence,
        lookahead=False, opening=True,
    )
    # The turn page is scoped by the same composite foreign key as the
    # conversation. Only an empty physical page needs a separate lookup.
    if require_conversation and not rows and get_conversation(conn, world_id, conversation_id) is None:
        raise ApplicationStateNotFoundError("conversation not found in verified World")
    latest = (rows[-1].get("graph_context_execution") or {}) if rows and with_objective else {}
    if any(_offer_quote(row) for row in rows) or any(
            event.get("revision_response") for event in latest.get("events", ())):
        turns = [_turn_from_row(conn, row, references=references[row["turn_id"]], proposal_payloads=proposals)
                 for row in rows]
        result = project_opening(turns, world_id=world_id, conversation_id=conversation_id,
                                 limit=BUILD_HISTORY_LIMIT, project=lambda turn: _build_dialogue_item(turn, access=access),
                                 objectives=with_objective)
        if with_objective and prose_retry_id:
            from .revision_objective import retry_offer
            return result[0], retry_offer(turns, prose_retry_id, world_id=world_id, conversation_id=conversation_id)
        return result
    pairs = [item for row in rows if (item := _cached_build_dialogue_item(
        conn, row, references[row["turn_id"]], proposals, access=access,
    )) is not None]
    return (pairs, None) if with_objective else pairs


_FLAT_REVIEW_PATH = "$.events[*].history[*].proposal_context[0]"


def list_retained_build_turns(conn, current):
    """Freeze the complete prior terminal row set once, without a recent-window cap.

    The caller holds the actual turn/World mutation transaction. Reference rows
    identify these immutable turns; no second evidence/history selection occurs.
    Start at the newest completed V2 owner when present: its validated closure
    contains every earlier turn and read, so repeated synthesis stays linear in
    retained context instead of decoding the full prefix once per old turn.
    The fast path requires every older row completed and present at its exact
    attempt/sequence in that seed. A late completion, interruption or retry falls
    back to the complete row set, so an older in-flight turn cannot disappear.
    """
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(f"""WITH retained_anchor AS MATERIALIZED (
            SELECT s.sequence FROM agent.turn s
            WHERE s.world_id=%s AND s.conversation_id=%s AND s.sequence<%s
              AND s.status='completed' AND s.answer_composition_kind='base'
              AND s.graph_context_execution @? '$.events[*] ? (@.kind == "build_prior_body_evidence_admitted_v2" || @.kind == "build_prior_body_evidence_admitted_v3")'
              -- A flat review cannot reconstruct its options. Reopen the original
              -- turns once, then resume prefix reuse with the typed admission.
              AND NOT (s.graph_context_execution @? '{_FLAT_REVIEW_PATH}')
              AND NOT EXISTS (
                SELECT 1 FROM agent.turn p
                LEFT JOIN LATERAL (
                  SELECT h.turn_id,h.sequence,h.attempt
                  FROM jsonb_array_elements(s.graph_context_execution->'events') e,
                    jsonb_to_recordset(e->'history') AS h(turn_id uuid,sequence bigint,attempt integer)
                  WHERE e->>'kind' IN ('build_prior_body_evidence_admitted_v2','build_prior_body_evidence_admitted_v3')
                ) pin ON pin.turn_id=p.turn_id
                WHERE p.world_id=s.world_id AND p.conversation_id=s.conversation_id
                  AND p.sequence<s.sequence
                  AND (p.status<>'completed' OR pin.turn_id IS NULL
                       OR pin.attempt<>p.attempt OR pin.sequence<>p.sequence)
              )
            ORDER BY s.sequence DESC LIMIT 1
        ) SELECT {_TURN_READ_COLS_T},
            (SELECT sequence FROM retained_anchor) AS retained_anchor_sequence
            FROM agent.turn t JOIN agent.world_state w ON w.world_id=t.world_id
              AND w.active_conversation_id=t.conversation_id
            WHERE t.world_id=%s AND t.conversation_id=%s AND t.sequence<%s
              AND t.status IN ('completed','failed','interrupted')
              AND t.sequence>=COALESCE((SELECT sequence FROM retained_anchor),0)
            ORDER BY t.sequence""", (current.world_id, current.conversation_id, current.sequence,
                                    current.world_id, current.conversation_id, current.sequence))
        rows = cur.fetchall()
    anchor = rows[0]["retained_anchor_sequence"] if rows else None
    for row in rows:
        row.pop("retained_anchor_sequence")
    references = _turn_reference_page(conn, rows)
    turns = tuple(_turn_from_row(conn, row, references=references[row["turn_id"]]) for row in rows)
    from .retained_conversation import admission
    seed = admission(turns[0].graph_context_execution) if anchor is not None else None
    if anchor is not None and (not turns or turns[0].sequence != anchor or seed is None):
        raise ValueError("Retained prefix lost its exact completed owner")
    return turns, seed


def get_retry_history_anchor(
    conn: psycopg.Connection, world_id: str, conversation_id: UUID, turn_id: UUID
) -> tuple[int, UUID] | None:
    return conn.execute(
        """
        SELECT t.sequence, COALESCE(r.root_id, t.turn_id)
        FROM agent.turn t
        JOIN agent.conversation c USING (world_id, conversation_id)
        LEFT JOIN agent.turn_retry r
          ON r.successor_id = t.turn_id AND r.world_id = t.world_id
          AND r.conversation_id = t.conversation_id
        WHERE t.world_id = %s AND t.conversation_id = %s AND t.turn_id = %s
        """,
        (world_id, conversation_id, turn_id),
    ).fetchone()


def list_retry_attempt_page(
    conn: psycopg.Connection,
    world_id: str,
    conversation_id: UUID,
    root_id: UUID,
    *,
    before_sequence: int,
    limit: int,
) -> tuple[list[TurnReadModel], bool]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            SELECT {_TURN_READ_COLS_T}
            FROM (
                SELECT successor_id AS turn_id FROM agent.turn_retry
                WHERE root_id = %s AND world_id = %s AND conversation_id = %s
                UNION ALL SELECT %s::uuid
            ) lineage
            JOIN agent.turn t ON t.turn_id = lineage.turn_id
            WHERE t.world_id = %s AND t.conversation_id = %s AND t.sequence < %s
            ORDER BY t.sequence DESC LIMIT %s
            """,
            (root_id, world_id, conversation_id, root_id,
             world_id, conversation_id, before_sequence, limit + 1),
        )
        rows = cur.fetchall()
    page = rows[:limit]
    references = _turn_reference_page(conn, page)
    turns = [
        _turn_from_row(conn, row, references=references[row["turn_id"]])
        for row in reversed(page)
    ]
    return turns, len(rows) > limit


def list_retained_graph_tools(conn, world_id, conversation_id, turn_ids, authority):
    """Project only graph navigation metadata for the already selected history page."""
    if not turn_ids:
        return []
    return conn.execute("""
        SELECT t.turn_id, t.attempt, o.event
        FROM agent.turn t JOIN agent.turn_context_trace x
          ON x.turn_id=t.turn_id AND x.attempt=t.attempt
        CROSS JOIN LATERAL jsonb_array_elements(CASE
          WHEN jsonb_typeof(x.payload->'observations')='array' THEN x.payload->'observations'
          ELSE '[]'::jsonb END) WITH ORDINALITY AS o(event, ordinal)
        WHERE t.world_id=%s AND t.conversation_id=%s AND t.turn_id=ANY(%s)
          AND t.status='completed' AND (CASE
            WHEN t.graph_context_receipt->>'schema'='dmb_plan_source_context_receipt_v1'
            THEN t.graph_context_receipt->'graph_capability'->'graph_authority'
            ELSE t.graph_context_receipt->'graph_authority' END)=%s
          AND x.payload->>'world_id'=t.world_id
          AND x.payload->>'conversation_id'=t.conversation_id::text
          AND x.payload->>'turn_id'=t.turn_id::text
          AND x.payload->'attempt'=to_jsonb(t.attempt)
          AND x.payload->>'capture_status'='complete'
          AND x.payload->>'terminal_status'='completed'
          AND x.payload->>'closed_at' IS NOT NULL
          AND o.event->>'kind'='graph_tool'
        ORDER BY t.sequence DESC, o.ordinal DESC
        """, (world_id, conversation_id, list(turn_ids), Jsonb(authority.model_dump(mode='json')))).fetchall()


def list_retained_source_turns(conn, current, anchor_ids) -> list[TurnReadModel]:
    """Filter one existing history window before materializing heavy ledgers."""
    from .source_passage_reuse import source_graph_basis
    graph = source_graph_basis(current.graph_context_receipt)
    if graph is None:
        return []
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(f"""
            WITH history AS (
                SELECT turn_id FROM agent.turn WHERE world_id=%s AND conversation_id=%s
                AND sequence<%s ORDER BY sequence DESC LIMIT 50
            )
            SELECT {_TURN_COLS} FROM agent.turn
            WHERE turn_id IN (SELECT turn_id FROM history) AND status='completed'
              AND (CASE WHEN graph_context_receipt->>'schema'='dmb_plan_source_context_receipt_v1'
                THEN graph_context_receipt->'graph_capability'->'graph_authority'
                ELSE graph_context_receipt->'graph_authority' END)=%s
              AND EXISTS (
                SELECT 1 FROM jsonb_array_elements(graph_context_execution->'events') AS e
                CROSS JOIN LATERAL jsonb_array_elements(CASE WHEN e->>'kind'='validated_source_read_v2'
                    THEN e->'receipts' ELSE '[]'::jsonb END) AS r
                WHERE r->>'anchor_id'=ANY(%s))
            ORDER BY sequence
            """, (current.world_id, current.conversation_id, current.sequence,
                Jsonb(graph.graph_authority.model_dump(mode='json')), sorted(anchor_ids)))
        rows=cur.fetchall()
    references=_turn_reference_page(conn,rows)
    return [_turn_from_row(conn,row,references=references[row['turn_id']]) for row in rows]


def list_completed_plan_ask_context(
    conn: psycopg.Connection,
    verified_world_id: str,
    basis: PlanAskContextBasis,
    *,
    limit: int,
) -> list[CompletedPlanAskPair]:
    """Read eligible visible Ask pairs from the active World conversation.

    Pointer selection, completed-turn filtering, surface/basis eligibility, and
    the source limit deliberately share one statement snapshot.
    """

    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            SELECT {_TURN_COLS_T}
            FROM agent.world_state AS w
            JOIN agent.conversation AS c
              ON c.world_id = w.world_id
             AND c.conversation_id = w.active_conversation_id
             AND c.status = 'active'
            JOIN agent.turn AS t
              ON t.world_id = c.world_id
             AND t.conversation_id = c.conversation_id
            JOIN agent.turn_reference AS r
              ON r.turn_id = t.turn_id
             AND r.reference_role = 'primary'
            WHERE w.world_id = %s
              AND t.status = 'completed'
              AND t.user_text IS NOT NULL AND btrim(t.user_text) <> ''
              AND t.assistant_text IS NOT NULL AND btrim(t.assistant_text) <> ''
              AND t.surface_resolution = 'resolved' AND t.surface_id = 'plan'
              AND r.resolution = 'resolved' AND r.kind = 'plan'
              AND r.object_id = %s
              AND r.object_revision = %s
              AND r.work_revision_id = %s
              AND r.revision_n = %s
              AND r.content_sha256 = %s
            ORDER BY t.accepted_at DESC, t.sequence DESC, t.turn_id DESC
            LIMIT %s
            """,
            (
                verified_world_id,
                basis.document_id,
                basis.object_revision,
                basis.work_revision_id,
                basis.revision_n,
                basis.content_sha256,
                limit,
            ),
        )
        rows = cur.fetchall()
    pairs: list[CompletedPlanAskPair] = []
    references = _turn_reference_page(conn, rows)
    for row in reversed(rows):
        try:
            turn = _turn_from_row(conn, row, references=references[row["turn_id"]])
            history_attribution = _plan_ask_history_attribution(turn)
            envelope = turn.envelope if isinstance(turn, MixedCompletedTurnV1) else turn
        except ApplicationStateIntegrityError:
            raise
        except (KeyError, TypeError, ValueError, ValidationError) as exc:
            raise ApplicationStateIntegrityError(
                "stored Plan Ask provenance or Graph completion is malformed"
            ) from exc
        pairs.append(
            CompletedPlanAskPair(
                source_sequence=envelope.sequence,
                source_record_id=envelope.turn_id,
                accepted_at=envelope.accepted_at,
                question=envelope.user_text,
                answer=turn.assistant_text or "",
                history_attribution=history_attribution,
            )
        )
    return pairs


def _plan_ask_history_attribution(
    turn: TurnReadModel,
) -> PlanAskHistoryAttributionV1 | PlanEvidenceHistoryAttributionV1 | MixedHistoryAttributionV1 | None:
    """Project validated receipt/completion metadata without inferring legacy provenance."""
    if isinstance(turn, MixedCompletedTurnV1):
        base = (_plan_ask_history_attribution(turn.base_projection.turn)
            if turn.base_projection.kind == "approved" else None)
        return MixedHistoryAttributionV1(schema="dmb_mixed_history_attribution_v1",
            source_sequence=turn.envelope.sequence, accepted_binding=turn.accepted_binding,
            base_attribution=base)
    receipt = turn.graph_context_receipt
    completion = turn.completion
    if receipt is None and completion is None:
        return None
    if receipt is None or completion is None:
        raise ApplicationStateIntegrityError(
            "completed Plan Ask has an incomplete Graph receipt/completion pair"
        )
    if (
        turn.status != "completed"
        or turn.provenance.surface_resolution != "resolved"
        or turn.provenance.surface_id != "plan"
        or not turn.provenance.surface_instance_id
    ):
        raise ApplicationStateIntegrityError(
            "Graph Ask provenance does not identify its completed Plan surface"
        )

    primary = turn.provenance.primary_work
    try:
        turn_basis = PlanAskContextBasis(
            world_id=turn.world_id,
            document_id=primary.object_id,
            object_revision=primary.object_revision,
            work_revision_id=primary.work_revision_id,
            revision_n=primary.revision_n,
            content_sha256=primary.content_sha256,
        )
    except (ValidationError, TypeError, ValueError) as exc:
        raise ApplicationStateIntegrityError(
            "Graph Ask primary Plan basis is incomplete"
        ) from exc
    if (
        primary.resolution != "resolved"
        or primary.kind != "plan"
        or receipt.plan_basis != turn_basis
    ):
        raise ApplicationStateIntegrityError(
            "Graph Ask receipt basis does not match its persisted Plan provenance"
        )

    stored_targets = [
        reference
        for reference in turn.provenance.supporting_work
        if reference.kind == "dmb_plan_playable_target_v1"
    ]
    try:
        stored_target = (
            decode_plan_playable_target_reference(stored_targets[0])
            if stored_targets
            else None
        )
        if turn.graph_context_execution is None:
            validate_completion_against_receipt(completion, receipt)
        else:
            bindings = [
                event for event in turn.graph_context_execution.events
                if isinstance(event, CompletionBindingEventV1)
            ]
            if len(bindings) != 1:
                raise ValueError("Graph Ask execution requires one completion binding")
            binding = bindings[0]
            validate_execution_completion(
                completion, receipt, turn.graph_context_execution,
                binding.provider_attempt_id, binding.claim_graph_event_ids,
            )
    except (ValidationError, TypeError, ValueError) as exc:
        raise ApplicationStateIntegrityError(
            "Graph Ask receipt or completion failed integrity validation"
        ) from exc
    if stored_target != receipt.playable_target:
        raise ApplicationStateIntegrityError(
            "Graph Ask receipt target does not match persisted Plan target provenance"
        )
    expected_answer = "\n".join(segment.text for segment in completion.answer_segments)
    if turn.assistant_text != expected_answer:
        raise ApplicationStateIntegrityError(
            "Graph Ask completion segments do not match the stored answer text"
        )

    current = isinstance(completion, SurfaceEvidenceCompletionV1)
    history_type = PlanEvidenceHistoryAttributionV7 if isinstance(completion,SurfaceEvidenceCompletionV7) else PlanEvidenceHistoryAttributionV6 if isinstance(completion,SurfaceEvidenceCompletionV6) else PlanEvidenceHistoryAttributionV5 if isinstance(completion,SurfaceEvidenceCompletionV5) else PlanEvidenceHistoryAttributionV4 if isinstance(completion,SurfaceEvidenceCompletionV4) else PlanEvidenceHistoryAttributionV3 if isinstance(completion,SurfaceEvidenceCompletionV3) else PlanEvidenceHistoryAttributionV2 if isinstance(completion,SurfaceEvidenceCompletionV2) else PlanEvidenceHistoryAttributionV1 if current else PlanAskHistoryAttributionV1
    return history_type(
        **({'source_citations':completion.source_citations} if current else {}),
        **({'native_source_citations':completion.native_source_citations} if isinstance(completion,SurfaceEvidenceCompletionV3) else {}),
        **({'native_assertion_citations':completion.native_assertion_citations} if isinstance(completion,SurfaceEvidenceCompletionV7) else {}),
        **({'native_body_citations':completion.native_body_citations} if isinstance(completion,SurfaceEvidenceCompletionV5) else {}),
        **({'native_clause_citations':completion.native_clause_citations} if hasattr(completion,'native_clause_citations') else {}),
        source_turn_id=turn.turn_id,
        source_conversation_id=turn.conversation_id,
        source_sequence=turn.sequence,
        source_turn_status="completed",
        surface_resolution="resolved",
        surface_id="plan",
        surface_instance_id=turn.provenance.surface_instance_id,
        plan_basis=receipt.plan_basis,
        playable_target=receipt.playable_target,
        context_receipt_sha256=receipt.context_receipt_sha256,
        answer_basis=completion.answer_basis,
        answer_context_status=completion.answer_context_status,
        answer_segments=completion.answer_segments,
        citation_map=completion.citation_map,
    )


def insert_turn(
    conn: psycopg.Connection,
    *,
    turn_id: UUID,
    request_fingerprint: str,
    idempotency_fingerprint: str,
    submitted_intent_fingerprint_v1: str | None = None,
    submitted_intent_fingerprint_v2: str | None = None,
    submission: Any,
    sequence: int,
    now: datetime,
    status: str = "accepted",
    assistant_text: str | None = None,
    failure_code: str | None = None,
    attempt: int = 0,
    reuse_native_submission: bool = False,
) -> Turn:
    from .native_context import SurfaceNativeContextReceiptV1
    from .native_execution import SurfaceNativeExecutionV1
    from .types import TurnSubmission

    provenance: TurnProvenance = submission.provenance
    graph_context_receipt = getattr(submission, "graph_context_receipt", None)
    graph_context_execution = getattr(submission, "graph_context_execution", None)
    play_context_receipt = getattr(submission, "play_context_receipt", None)
    # Start the initial claim window at database insertion, after any
    # admission and lock waits. Keep the other owners' timestamp contract.
    world_opening = (type(graph_context_execution) is SurfaceNativeExecutionV1
                     and graph_context_execution.policy.action.surface_id == "world"
                     and status == "accepted")
    admission_time = None if world_opening else now
    native_ack = (reuse_native_submission and type(submission) is TurnSubmission
        and type(graph_context_receipt) is SurfaceNativeContextReceiptV1
        and type(graph_context_execution) is SurfaceNativeExecutionV1
        and not graph_context_execution.events and status == 'accepted' and attempt == 0
        and assistant_text is None and failure_code is None)
    payloads = {
        field: value.model_dump(mode="json", by_alias=True) if value is not None else None
        for field, value in (("graph_context_receipt", graph_context_receipt),
            ("graph_context_execution", graph_context_execution), ("play_context_receipt", play_context_receipt))
    }
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            INSERT INTO agent.turn (
                turn_id, conversation_id, world_id, idempotency_key, idempotency_fingerprint, sequence,
                revision, status, request_fingerprint, user_text, assistant_text,
                failure_code, surface_resolution, surface_id, surface_instance_id,
                submitted_intent_fingerprint_v1, submitted_intent_fingerprint_v2, submitted_intent_schema,
                graph_context_receipt, completion, graph_context_execution,
                play_context_receipt,
                attempt, claim_expires_at,
                accepted_at, completed_at, updated_at
            ) VALUES (
                %s, %s, %s, %s, %s, %s,
                1, %s, %s, %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, %s, %s,
                %s, NULL, COALESCE(%s, statement_timestamp()), %s, COALESCE(%s, statement_timestamp())
            )
            RETURNING {_TURN_COLS}
            """,
            (
                turn_id,
                submission.conversation_id,
                submission.world_id,
                submission.idempotency_key,
                idempotency_fingerprint,
                sequence,
                status,
                request_fingerprint,
                submission.user_text,
                assistant_text,
                failure_code,
                provenance.surface_resolution,
                provenance.surface_id,
                provenance.surface_instance_id,
                submitted_intent_fingerprint_v1,
                submitted_intent_fingerprint_v2,
                ("dmb_play_rules_intent_v1" if isinstance(submission.submitted_intent_v1, PlayRulesIntentV1) else None),
                Jsonb(payloads["graph_context_receipt"]) if graph_context_receipt is not None else None,
                None,
                Jsonb(payloads["graph_context_execution"]) if graph_context_execution is not None else None,
                Jsonb(payloads["play_context_receipt"]) if play_context_receipt is not None else None,
                attempt,
                admission_time,
                now if status in {"completed", "failed", "interrupted"} else None,
                admission_time,
            ),
        )
        row = cur.fetchone()
    if (client_turn_id := getattr(submission, "client_turn_id", None)) is not None:
        baseline = submission.conversation_baseline
        intent = submission.submitted_intent_v2 or submission.submitted_intent_v1
        conn.execute(
            """
            INSERT INTO agent.turn_client_identity
                (turn_id, client_turn_id, conversation_baseline_sha256, client_thread_id)
            VALUES (%s, %s, %s, %s)
            """,
            (turn_id, client_turn_id, model_fingerprint(baseline) if baseline is not None else None,
             intent.client_thread_id if intent is not None else None),
        )
    if provenance.direct_graph_write:
        root_turn_id = provenance.graph_write_root_turn_id or turn_id
        conn.execute(
            "INSERT INTO agent.turn_graph_write (turn_id, root_turn_id) VALUES (%s, %s)",
            (turn_id, root_turn_id),
        )
        row["graph_write_root_turn_id"] = root_turn_id
    _insert_turn_references(conn, turn_id, provenance)
    if row is None:
        raise ApplicationStateIntegrityError("turn insert did not persist")
    if native_ack:
        if world_opening:
            now = row["accepted_at"]
        # The ordinary acceptance owner has a private validated submission.
        # The deployed turn and reference write guards do not rewrite these
        # inserted rows. Reuse their typed values after checking the returned
        # root against the exact payload already serialized for persistence.
        with storage_phase("turn_admission_acknowledgement"):
            expected = dict(
                turn_id=turn_id, conversation_id=submission.conversation_id, world_id=submission.world_id,
                idempotency_key=submission.idempotency_key, sequence=sequence, revision=1, status='accepted',
                user_text=submission.user_text, assistant_text=None, failure_code=None,
                surface_resolution=provenance.surface_resolution, surface_id=provenance.surface_id,
                surface_instance_id=provenance.surface_instance_id, attempt=0,
                submitted_intent_fingerprint_v1=submitted_intent_fingerprint_v1,
                submitted_intent_fingerprint_v2=submitted_intent_fingerprint_v2,
                completion=None, claim_expires_at=None, accepted_at=now, completed_at=None, updated_at=now,
                answer_composition_kind='base', rules_summary=None, capability_projection=None, graph_write_root_turn_id=None,
                graph_write_receipt=None, **payloads,
            )
            if row != expected:
                raise ApplicationStateIntegrityError("Fresh native Turn differs from its admitted submission")
            fields = {name: row[name] for name in row.keys() & Turn.model_fields.keys()}
            fields.update(provenance=provenance, graph_context_receipt=graph_context_receipt,
                          graph_context_execution=graph_context_execution, play_context_receipt=play_context_receipt)
            turn = Turn.model_construct(**fields)
            try:
                return turn.validate_claim_expiry()
            except ValueError as exc:
                raise ApplicationStateIntegrityError("Fresh native Turn failed its admission join") from exc
    return _turn_from_row(conn, row)


def _insert_turn_references(
    conn: psycopg.Connection, turn_id: UUID, provenance: TurnProvenance,
) -> None:
    # Primary and selected are always present, even for absent resolutions.
    # Supporting work is bounded at 32. Only placeholders enter the SQL.
    rows = [(turn_id, "primary", 0, *_reference_values(provenance.primary_work))]
    rows.extend((turn_id, "supporting", ordinal, *_reference_values(reference))
                for ordinal, reference in enumerate(provenance.supporting_work))
    rows.append((turn_id, "selected", 0, *_reference_values(provenance.selected_object)))
    values = ", ".join(["(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"] * len(rows))
    conn.execute(
        f"""
        INSERT INTO agent.turn_reference (
            turn_id, reference_role, ordinal, resolution, kind, object_id, revision,
            content_sha256, object_revision, work_revision_id, revision_n
        ) VALUES {values}
        """,
        tuple(value for row in rows for value in row),
    )


def database_clock(conn: psycopg.Connection) -> datetime:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT clock_timestamp() AS now")
        row = cur.fetchone()
    if row is None:
        raise ApplicationStateIntegrityError("database clock returned no value")
    return row["now"]


def claim_turn(
    conn: psycopg.Connection,
    *,
    world_id: str,
    turn_id: UUID,
    expected_revision: int,
    lease_seconds: int,
    locked_turn: Turn | None = None,
    resume_attempt: bool = False,
    resume_opening: bool = False,
) -> Turn | None:
    from .native_execution import SurfaceNativeExecutionV1

    # A fresh native prefix has no attempt-owned events to rebind. It was
    # fully decoded under this transaction's root lock by the claim owner.
    # Turn write triggers validate the resulting row and do not rewrite it.
    reuse = (
        type(locked_turn) is Turn
        and (locked_turn.world_id, locked_turn.turn_id, locked_turn.revision, locked_turn.status, locked_turn.attempt)
        == (world_id, turn_id, expected_revision, 'accepted', 0)
        and type(locked_turn.graph_context_execution) is SurfaceNativeExecutionV1
        and not locked_turn.graph_context_execution.events
    )
    columns = ('world_id, turn_id, revision, status, attempt, assistant_text, failure_code, '
               'completed_at, updated_at, claim_expires_at') if reuse else _TURN_COLS
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            UPDATE agent.turn
            SET status = 'running', revision = revision + 1,
                assistant_text = NULL, failure_code = NULL,
                attempt = attempt + %s,
                claim_expires_at = clock_timestamp() + make_interval(secs => %s),
                completed_at = NULL, updated_at = clock_timestamp()
            WHERE world_id = %s AND turn_id = %s AND revision = %s
              AND (
                    (status = 'accepted' AND (%s OR ({_world_opening_expired()}) IS NOT TRUE))
                    OR status IN ('failed', 'interrupted')
                    OR (
                        status = 'running'
                        AND (claim_expires_at IS NULL OR claim_expires_at <= clock_timestamp())
                    )
              )
            RETURNING {columns}
            """,
            (0 if resume_attempt else 1, lease_seconds, world_id, turn_id, expected_revision, resume_opening and reuse),
        )
        row = cur.fetchone()
    if row is None:
        return None
    if reuse and ((row['world_id'], row['turn_id'], row['revision'], row['status'], row['attempt'])
            != (world_id, turn_id, expected_revision + 1, 'running', 1)
            or any(row[name] is not None for name in ('assistant_text', 'failure_code', 'completed_at'))
            or row['claim_expires_at'] is None or row['claim_expires_at'] <= row['updated_at']):
        raise ApplicationStateIntegrityError('Fresh Turn claim differs from its storage acknowledgement')
    settled = _settle_plan_checkpoint(conn, row, prior_revision=expected_revision,
        prior_attempt=row['attempt'] if resume_attempt else row['attempt'] - 1)
    if not reuse:
        return _turn_from_row(conn, row)
    if settled:
        # The compact result cannot carry an execution changed by settlement.
        claimed = get_turn(conn, world_id, turn_id)
        if type(claimed) is not Turn:
            raise ApplicationStateIntegrityError('Fresh Turn claim lost its settled row')
        return claimed
    return locked_turn.model_copy(update=row)


@storage_phase("locked_load")
def lock_turn_claim_owner(
    conn: psycopg.Connection, world_id: str, conversation_id: UUID, turn_id: UUID,
) -> bool:
    # Acquire the root before testing expiry. A lock-only holder can outlast
    # the lease without changing the tuple and forcing a predicate recheck.
    # Decode the timestamps renewal replaces. The unchanged Turn and its
    # checkpoint are decoded from the UPDATE readback before commit.
    return conn.execute(
        """
        SELECT updated_at, claim_expires_at FROM agent.turn
        WHERE world_id = %s AND conversation_id = %s AND turn_id = %s FOR UPDATE
        """,
        (world_id, conversation_id, turn_id),
    ).fetchone() is not None


def graph_opening_excerpt(conn, turn):
    from .types import WorkingText

    if turn.turn_id != turn.provenance.graph_write_root_turn_id:
        return None
    row = conn.execute(
        """SELECT opening #> '{execution,policy,action,intent,working_text}'
             FROM agent.capability_claim
            WHERE turn_id = %s""",
        (turn.turn_id,),
    ).fetchone()
    return WorkingText.model_validate(row[0]) if row and row[0] is not None else None


def claim_capability(conn, turn, capability, actor, pending, answer_to, *, continuation=None, preview=False):
    """Close the unused read path. Keep the submitted fingerprint, attempt, trace and turn key."""
    finish_retrieval_checkpoint(conn, turn)
    origin = pending.origin_turn if continuation else turn.turn_id
    if continuation:
        prior = conn.execute(
            """SELECT grant_basis FROM agent.capability_claim
               WHERE turn_id=%s AND origin_turn=%s AND actor_key=%s AND capability=%s""",
            (answer_to, origin, actor, capability.key),
        ).fetchone()
        if not prior or prior[0] not in ("instruction", "preview"):
            raise ApplicationStateConflictError("This answer has no matching instruction")
        preview = prior[0] == "preview"
        if continuation.change == "apply":
            if not preview or type(pending) is not capability.proposal_type:
                raise ApplicationStateConflictError("Apply needs a matching proposal")
            preview = False
    conn.execute(
        """INSERT INTO agent.capability_claim
               (turn_id, capability, actor_key, origin_turn, grant_basis, answer_to, opening)
           SELECT turn_id, %s, %s, %s, %s, %s, jsonb_build_object(
               'attempt', attempt, 'receipt', graph_context_receipt, 'execution', graph_context_execution)
               || %s::jsonb
           FROM agent.turn WHERE world_id=%s AND turn_id=%s""",
        (capability.key, actor, origin, "preview" if preview else "instruction", answer_to, Jsonb({"continuation": continuation.model_dump(mode="json")} if continuation else {}),
         turn.world_id, turn.turn_id),
    )
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            UPDATE agent.turn
               SET graph_context_receipt = NULL, graph_context_execution = NULL,
                   revision = revision + 1, updated_at = clock_timestamp()
             WHERE world_id = %s AND turn_id = %s AND status = 'running'
               AND revision = %s AND attempt = %s AND claim_expires_at > clock_timestamp()
               AND NOT EXISTS (SELECT 1 FROM agent.plan_execution_checkpoint WHERE turn_id = %s)
            RETURNING {_TURN_COLS}
            """,
            (turn.world_id, turn.turn_id, turn.revision, turn.attempt, turn.turn_id),
        )
        row = cur.fetchone()
    if row is None:
        raise ApplicationStateConflictError("Capability request claim expired before transfer")
    return _turn_from_row(conn, row), preview


def renew_turn_claim(
    conn: psycopg.Connection,
    *,
    world_id: str,
    turn_id: UUID,
    expected_revision: int,
    lease_seconds: int,
    retained_turn: Turn | None = None,
) -> Turn | None:
    columns = _TURN_COLS if retained_turn is None else 'revision, attempt, updated_at, claim_expires_at'
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            UPDATE agent.turn
            SET revision = revision + 1,
                claim_expires_at = clock_timestamp() + make_interval(secs => %s),
                updated_at = clock_timestamp()
            WHERE world_id = %s AND turn_id = %s AND status = 'running'
              AND revision = %s AND claim_expires_at > clock_timestamp()
            RETURNING {columns}
            """,
            (lease_seconds, world_id, turn_id, expected_revision),
        )
        row = cur.fetchone()
    if row is not None:
        checkpoint = conn.execute(
            "SELECT revision, attempt FROM agent.plan_execution_checkpoint WHERE turn_id=%s FOR UPDATE",
            (turn_id,),
        ).fetchone()
        if checkpoint is not None:
            if checkpoint != (expected_revision, row["attempt"]) or row["revision"] != expected_revision + 1:
                raise ApplicationStateIntegrityError("Plan renewal crossed its checkpoint claim")
            ack = conn.execute(
                "UPDATE agent.plan_execution_checkpoint SET revision=%s WHERE turn_id=%s "
                "RETURNING revision, attempt",
                (row["revision"], turn_id),
            ).fetchone()
            if ack != (row["revision"], row["attempt"]):
                raise ApplicationStateIntegrityError("Plan renewal changed its checkpoint")
            if retained_turn is None:
                row["graph_context_execution"] = _read_plan_checkpoint(
                    conn, turn_id, row["revision"], row["attempt"])
        elif retained_turn is not None:
            raise ApplicationStateIntegrityError('Retrieval renewal lost its locked checkpoint')
        if retained_turn is not None:
            return retained_turn.model_copy(update={
                'revision': row['revision'], 'updated_at': row['updated_at'],
                'claim_expires_at': row['claim_expires_at'],
            })
        return _turn_from_row(conn, row)
    return None


@storage_phase("write_readback")
def complete_claimed_turn(
    conn: psycopg.Connection,
    *,
    world_id: str,
    turn_id: UUID,
    expected_revision: int,
    expected_attempt: int,
    assistant_text: str,
    completion: GraphTurnCompletion | None,
    graph_context_execution: GraphTurnExecution | None = None,
    graph_write_receipt: ConversationGraphWriteReceipt | None = None,
) -> Turn | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            UPDATE agent.turn
            SET status = 'completed', revision = revision + 1,
                assistant_text = %s, failure_code = NULL,
                completion = %s,
                graph_context_execution = %s,
                claim_expires_at = NULL,
                completed_at = clock_timestamp(), updated_at = clock_timestamp()
            WHERE world_id = %s AND turn_id = %s AND status = 'running'
              AND revision = %s AND attempt = %s
              AND claim_expires_at > clock_timestamp()
            AND NOT EXISTS (SELECT 1 FROM agent.plan_execution_checkpoint
                  WHERE plan_execution_checkpoint.turn_id = agent.turn.turn_id)
            RETURNING {_TURN_COLS}
            """,
            (
                assistant_text,
                None
                if completion is None
                else Jsonb(completion.model_dump(mode="json", by_alias=True)),
                (
                    None
                    if graph_context_execution is None
                    else Jsonb(graph_context_execution.model_dump(mode="json", by_alias=True))
                ),
                world_id,
                turn_id,
                expected_revision,
                expected_attempt,
            ),
        )
        row = cur.fetchone()
    if row is not None:
        if graph_write_receipt is not None:
            receipt = graph_write_receipt.model_dump(mode="json")
            updated = conn.execute(
                "UPDATE agent.turn_graph_write SET receipt = %s WHERE turn_id = %s AND receipt IS NULL",
                (Jsonb(receipt), turn_id),
            )
            if updated.rowcount != 1:
                raise ApplicationStateIntegrityError("Graph write receipt lost its admitted turn")
            row["graph_write_receipt"] = receipt
        close_context_trace_locked(
            conn, terminal_row=row, world_id=world_id, turn_id=turn_id, attempt=expected_attempt,
            status="completed", closed_at=row["completed_at"],
        )
    return None if row is None else _turn_from_row(conn, row)


def complete_prepared_build_turn(
    conn: psycopg.Connection,
    *,
    world_id: str,
    turn_id: UUID,
    expected_revision: int,
    expected_attempt: int,
    assistant_text: str,
    completion: GraphTurnCompletion | None,
    graph_context_execution: PlanWorldGraphExecution | None = None,
) -> Turn | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            UPDATE agent.turn
            SET status = 'completed', revision = revision + 1,
                assistant_text = %s, failure_code = NULL,
                completion = %s,
                graph_context_execution = %s,
                claim_expires_at = NULL,
                completed_at = clock_timestamp(), updated_at = clock_timestamp()
            WHERE world_id = %s AND turn_id = %s AND status IN ('running', 'interrupted')
              AND revision = %s AND attempt = %s
            AND NOT EXISTS (SELECT 1 FROM agent.plan_execution_checkpoint
                  WHERE plan_execution_checkpoint.turn_id = agent.turn.turn_id)
            RETURNING {_TURN_COLS}
            """,
            (
                assistant_text,
                None
                if completion is None
                else Jsonb(completion.model_dump(mode="json", by_alias=True)),
                (
                    None
                    if graph_context_execution is None
                    else Jsonb(graph_context_execution.model_dump(mode="json", by_alias=True))
                ),
                world_id,
                turn_id,
                expected_revision,
                expected_attempt,
            ),
        )
        row = cur.fetchone()
    if row is not None:
        # Recovery does not rewrite the terminal incident trace of the original
        # interrupted attempt. An open trace can close normally; closed evidence
        # remains immutable even though the persisted proposal is now deliverable.
        trace_row = conn.execute(
            "SELECT payload->>'closed_at' FROM agent.turn_context_trace WHERE turn_id=%s AND attempt=%s FOR UPDATE",
            (turn_id, expected_attempt),
        ).fetchone()
        if trace_row is None or trace_row[0] is None:
            close_context_trace_locked(
                conn, terminal_row=row, world_id=world_id, turn_id=turn_id, attempt=expected_attempt,
                status="completed", closed_at=row["completed_at"],
            )
    return None if row is None else _turn_from_row(conn, row)


@storage_phase("write_readback")
def update_graph_execution(
    conn: psycopg.Connection,
    *,
    world_id: str,
    turn_id: UUID,
    expected_revision: int,
    execution: GraphTurnExecution,
) -> Turn | None:
    """Persist one validated execution append under the caller's locked row."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            UPDATE agent.turn
            SET graph_context_execution = %s, revision = revision + 1,
                updated_at = clock_timestamp()
            WHERE world_id = %s AND turn_id = %s AND status = 'running'
              AND revision = %s AND claim_expires_at > clock_timestamp()
            AND NOT EXISTS (SELECT 1 FROM agent.plan_execution_checkpoint
                  WHERE plan_execution_checkpoint.turn_id = agent.turn.turn_id)
            RETURNING {_TURN_COLS}
            """,
            (
                Jsonb(execution.model_dump(mode="json", by_alias=True)),
                world_id,
                turn_id,
                expected_revision,
            ),
        )
        row = cur.fetchone()
    return None if row is None else _turn_from_row(conn, row)


def acknowledge_plan_opening_outcome(conn, turn, execution):
    """Read back an ordinary Plan outcome without decoding an identical Turn."""
    from .native_execution import _join_turn_fields, _join_turn_lifecycle
    from .rules_authority_reads import validate_base_composition_summary

    changed = {"revision", "updated_at", "graph_context_execution"}
    columns = [name.strip() for name in _TURN_BASE_COLS.split(",")]
    stable = [name for name in columns if name not in changed] + ["answer_composition_kind"]
    exact_json = {"graph_context_receipt", "completion", "play_context_receipt"}
    previous = ", ".join(stable)

    def comparable_fields(alias):
        return ", ".join(
            f"pg_catalog.jsonb_send({alias}.{name})" if name in exact_json else f"{alias}.{name}"
            for name in stable
        )

    before_fields = comparable_fields("prior")
    after_fields = comparable_fields("t")
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            WITH prior AS MATERIALIZED (
                SELECT {previous}, revision FROM agent.turn
                WHERE world_id=%s AND turn_id=%s AND revision=%s
            ), payload AS (SELECT %s::jsonb AS execution)
            UPDATE agent.turn t SET graph_context_execution=payload.execution,
                revision=prior.revision+1, updated_at=clock_timestamp()
            FROM prior,payload
            WHERE t.world_id=prior.world_id AND t.turn_id=prior.turn_id
              AND t.revision=prior.revision AND t.attempt=%s
              AND t.status='running' AND t.claim_expires_at>clock_timestamp()
              AND NOT EXISTS (
                  SELECT 1 FROM agent.plan_execution_checkpoint c WHERE c.turn_id=t.turn_id)
            RETURNING t.ctid::text AS tuple_id, t.revision, t.updated_at,
                ROW({after_fields}) IS NOT DISTINCT FROM ROW({before_fields})
                AND pg_catalog.jsonb_send(t.graph_context_execution)
                    = pg_catalog.jsonb_send(payload.execution) AS exact
            """,
            (turn.world_id, turn.turn_id, turn.revision,
             Jsonb(execution.model_dump(mode="json", by_alias=True)), turn.attempt),
        )
        ack = cur.fetchone()
        if ack is None:
            return None
        if ack["revision"] != turn.revision + 1 or ack["exact"] is not True:
            raise ApplicationStateIntegrityError("Plan outcome changed its acknowledged Turn")
        # AFTER triggers run after the RETURNING projection. With the root lock
        # still held, verify that the acknowledged tuple is the actual final row.
        cur.execute(
            f"""SELECT ctid::text=%s AS exact, {_rules_summary_select("agent.turn")}
                FROM agent.turn WHERE world_id=%s AND turn_id=%s""",
            (ack["tuple_id"], turn.world_id, turn.turn_id),
        )
        final = cur.fetchone()
    if final is None or final["exact"] is not True:
        raise ApplicationStateIntegrityError("Plan outcome changed after SQL acknowledgement")
    validate_base_composition_summary(final["rules_summary"])
    refs = _turn_references(conn, turn.turn_id)
    provenance = turn.provenance
    if refs != (provenance.primary_work, list(provenance.supporting_work), provenance.selected_object):
        raise ApplicationStateIntegrityError("Plan outcome changed its historical references")
    updated = turn.model_copy(update=dict(revision=ack["revision"], updated_at=ack["updated_at"],
                                          graph_context_execution=execution))
    _join_turn_fields(updated.graph_context_receipt, execution, updated.completion, updated.assistant_text, provenance=updated.provenance)
    _join_turn_lifecycle(updated)
    return updated


def interrupt_expired_graph_execution(
    conn: psycopg.Connection,
    *,
    world_id: str,
    turn_id: UUID,
    expected_revision: int,
    expected_attempt: int,
    execution: GraphTurnExecution,
    failure_code: str,
) -> Turn | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            UPDATE agent.turn
            SET graph_context_execution = %s, status = 'interrupted',
                revision = revision + 1, failure_code = %s,
                claim_expires_at = NULL, completed_at = clock_timestamp(),
                updated_at = clock_timestamp()
            WHERE world_id = %s AND turn_id = %s AND status = 'running'
              AND revision = %s AND attempt = %s
              AND claim_expires_at <= clock_timestamp()
            RETURNING {_TURN_COLS}
            """,
            (
                Jsonb(execution.model_dump(mode="json", by_alias=True)),
                failure_code,
                world_id,
                turn_id,
                expected_revision,
                expected_attempt,
            ),
        )
        row = cur.fetchone()
    if row is not None:
        _retire_plan_checkpoint(conn, turn_id, expected_revision, expected_attempt)
        close_context_trace_locked(
            conn, terminal_row=row, world_id=world_id, turn_id=turn_id, attempt=expected_attempt,
            status="interrupted", closed_at=row["completed_at"],
        )
    return None if row is None else _turn_from_row(conn, row)


def fail_claimed_turn(
    conn: psycopg.Connection,
    *,
    world_id: str,
    turn_id: UUID,
    expected_revision: int,
    expected_attempt: int,
    status: str,
    failure_code: str,
) -> Turn | None:
    if status not in {"failed", "interrupted"}:
        raise ValueError("claim failure status must be failed or interrupted")
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            UPDATE agent.turn
            SET status = %s, revision = revision + 1,
                assistant_text = NULL, failure_code = %s,
                claim_expires_at = NULL,
                completed_at = clock_timestamp(), updated_at = clock_timestamp()
            WHERE world_id = %s AND turn_id = %s AND status = 'running'
              AND revision = %s AND attempt = %s
              AND claim_expires_at > clock_timestamp()
            RETURNING {_TURN_COLS}
            """,
            (status, failure_code, world_id, turn_id, expected_revision, expected_attempt),
        )
        row = cur.fetchone()
    if row is not None:
        _settle_plan_checkpoint(conn, row, prior_revision=expected_revision, prior_attempt=expected_attempt)
        close_context_trace_locked(
            conn, terminal_row=row, world_id=world_id, turn_id=turn_id, attempt=expected_attempt,
            status=status, closed_at=row["completed_at"],
        )
    return None if row is None else _turn_from_row(conn, row)


def get_draft(
    conn: psycopg.Connection, world_id: str, conversation_id: UUID, draft_id: UUID
) -> tuple[Draft, str] | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            SELECT {_DRAFT_COLS} FROM agent.composer_draft
            WHERE world_id = %s AND conversation_id = %s AND draft_id = %s
            """,
            (world_id, conversation_id, draft_id),
        )
        row = cur.fetchone()
    if row is None:
        return None
    fingerprint = row["request_fingerprint"]
    return _draft_from_row(conn, row), fingerprint


def lock_draft(
    conn: psycopg.Connection, world_id: str, conversation_id: UUID, draft_id: UUID
) -> tuple[Draft, str] | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            SELECT {_DRAFT_COLS} FROM agent.composer_draft
            WHERE world_id = %s AND conversation_id = %s AND draft_id = %s FOR UPDATE
            """,
            (world_id, conversation_id, draft_id),
        )
        row = cur.fetchone()
    if row is None:
        return None
    fingerprint = row["request_fingerprint"]
    return _draft_from_row(conn, row), fingerprint


def save_draft(
    conn: psycopg.Connection,
    *,
    save: Any,
    save_fingerprint: str,
    revision: int,
    now: datetime,
    create: bool,
) -> Draft:
    provenance: TurnProvenance = save.provenance
    primary = provenance.primary_work
    selected = provenance.selected_object
    values = (
        save.world_id,
        save.conversation_id,
        save.draft_id,
        revision,
        save.body,
        save_fingerprint,
        provenance.surface_resolution,
        provenance.surface_id,
        provenance.surface_instance_id,
        primary.resolution,
        primary.kind,
        primary.object_id,
        primary.revision,
        primary.content_sha256,
        primary.object_revision,
        primary.work_revision_id,
        primary.revision_n,
        selected.resolution,
        selected.kind,
        selected.object_id,
        selected.revision,
        selected.content_sha256,
        selected.object_revision,
        selected.work_revision_id,
        selected.revision_n,
        model_fingerprint(provenance),
        None,
        now,
        now,
    )
    with conn.cursor(row_factory=dict_row) as cur:
        if create:
            cur.execute(
                f"""
                INSERT INTO agent.composer_draft (
                    world_id, conversation_id, draft_id, revision, body, request_fingerprint,
                    surface_resolution, surface_id, surface_instance_id,
                    primary_resolution, primary_kind,
                    primary_object_id, primary_revision, primary_content_sha256,
                    primary_object_revision, primary_work_revision_id, primary_revision_n,
                    selected_resolution, selected_kind, selected_object_id, selected_revision,
                    selected_content_sha256, selected_object_revision,
                    selected_work_revision_id, selected_revision_n,
                    source_fingerprint, retired_at, created_at, updated_at
                ) VALUES ({", ".join(["%s"] * len(values))}) RETURNING {_DRAFT_COLS}
                """,
                values,
            )
        else:
            cur.execute(
                f"""
                UPDATE agent.composer_draft
                SET revision = %s, body = %s, request_fingerprint = %s,
                    surface_resolution = %s, surface_id = %s,
                    surface_instance_id = %s,
                    primary_resolution = %s, primary_kind = %s, primary_object_id = %s,
                    primary_revision = %s, primary_content_sha256 = %s,
                    primary_object_revision = %s, primary_work_revision_id = %s,
                    primary_revision_n = %s,
                    selected_resolution = %s, selected_kind = %s, selected_object_id = %s,
                    selected_revision = %s, selected_content_sha256 = %s,
                    selected_object_revision = %s, selected_work_revision_id = %s,
                    selected_revision_n = %s,
                    source_fingerprint = %s, updated_at = %s
                WHERE world_id = %s AND conversation_id = %s AND draft_id = %s
                RETURNING {_DRAFT_COLS}
                """,
                (
                    revision,
                    save.body,
                    save_fingerprint,
                    provenance.surface_resolution,
                    provenance.surface_id,
                    provenance.surface_instance_id,
                    primary.resolution,
                    primary.kind,
                    primary.object_id,
                    primary.revision,
                    primary.content_sha256,
                    primary.object_revision,
                    primary.work_revision_id,
                    primary.revision_n,
                    selected.resolution,
                    selected.kind,
                    selected.object_id,
                    selected.revision,
                    selected.content_sha256,
                    selected.object_revision,
                    selected.work_revision_id,
                    selected.revision_n,
                    model_fingerprint(provenance),
                    now,
                    save.world_id,
                    save.conversation_id,
                    save.draft_id,
                ),
            )
        row = cur.fetchone()
    _replace_draft_references(conn, save.draft_id, provenance.supporting_work)
    if row is None:
        raise ApplicationStateIntegrityError("draft save did not persist")
    return _draft_from_row(conn, row)


def _replace_draft_references(
    conn: psycopg.Connection, draft_id: UUID, references: list[HistoricalReference]
) -> None:
    conn.execute("DELETE FROM agent.draft_reference WHERE draft_id = %s", (draft_id,))
    for ordinal, reference in enumerate(references):
        conn.execute(
            """
            INSERT INTO agent.draft_reference (
                draft_id, ordinal, resolution, kind, object_id, revision,
                content_sha256, object_revision, work_revision_id, revision_n
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (draft_id, ordinal, *_reference_values(reference)),
        )


def retire_draft(
    conn: psycopg.Connection,
    *,
    world_id: str,
    conversation_id: UUID,
    draft_id: UUID,
    expected_revision: int,
    retired_at: datetime,
) -> Draft | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            UPDATE agent.composer_draft SET retired_at = %s, updated_at = %s
            WHERE world_id = %s AND conversation_id = %s AND draft_id = %s
              AND revision = %s AND retired_at IS NULL
            RETURNING {_DRAFT_COLS}
            """,
            (
                retired_at,
                retired_at,
                world_id,
                conversation_id,
                draft_id,
                expected_revision,
            ),
        )
        row = cur.fetchone()
    return None if row is None else _draft_from_row(conn, row)


def get_import_receipt(
    conn: psycopg.Connection, world_id: str, source_import_key: str
) -> tuple[LegacyImportReceipt, str] | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT world_id, source_import_key, conversation_id,
                   active_conversation_id, pointer_revision, imported_turn_count,
                   recorded_at, request_fingerprint
            FROM agent.import_receipt WHERE world_id = %s AND source_import_key = %s
            """,
            (world_id, source_import_key),
        )
        row = cur.fetchone()
    if row is None:
        return None
    fingerprint = row.pop("request_fingerprint")
    return LegacyImportReceipt.model_validate(row), fingerprint


def insert_import_receipt(
    conn: psycopg.Connection,
    *,
    world_id: str,
    source_import_key: str,
    source_thread_id: str,
    request_fingerprint: str,
    conversation_id: UUID,
    active_conversation_id: UUID | None,
    pointer_revision: int,
    imported_turn_count: int,
    recorded_at: datetime,
) -> LegacyImportReceipt:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            INSERT INTO agent.import_receipt (
                world_id, source_import_key, source_thread_id, request_fingerprint,
                conversation_id, active_conversation_id, pointer_revision,
                imported_turn_count, recorded_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING world_id, source_import_key, conversation_id,
                      active_conversation_id, pointer_revision, imported_turn_count, recorded_at
            """,
            (
                world_id,
                source_import_key,
                source_thread_id,
                request_fingerprint,
                conversation_id,
                active_conversation_id,
                pointer_revision,
                imported_turn_count,
                recorded_at,
            ),
        )
        row = cur.fetchone()
    if row is None:
        raise ApplicationStateIntegrityError("legacy import receipt did not persist")
    return LegacyImportReceipt.model_validate(row)


def insert_legacy_turn(
    conn: psycopg.Connection,
    *,
    turn_id: UUID,
    conversation_id: UUID,
    world_id: str,
    idempotency_key: UUID,
    sequence: int,
    request_fingerprint: str,
    legacy_turn: Any,
    now: datetime,
) -> Turn:
    provenance: TurnProvenance = legacy_turn.provenance
    assistant_text = legacy_turn.assistant_text
    status = "interrupted" if assistant_text is None else "completed"
    submission = type(
        "LegacySubmission",
        (),
        {
            "world_id": world_id,
            "conversation_id": conversation_id,
            "idempotency_key": idempotency_key,
            "user_text": legacy_turn.user_text,
            "provenance": provenance,
            # Verified transcripts have no current submitted intent. Keep the
            # shared fresh-writer contract strict rather than guessing one.
            "submitted_intent_v1": None,
        },
    )
    return insert_turn(
        conn,
        turn_id=turn_id,
        request_fingerprint=request_fingerprint,
        idempotency_fingerprint=turn_idempotency_fingerprint(
            world_id, legacy_turn.user_text, provenance
        ),
        submission=submission,
        sequence=sequence,
        now=now,
        status=status,
        assistant_text=assistant_text,
        failure_code="legacy_unanswered" if assistant_text is None else None,
    )



def _resolution_row(row: dict[str, Any] | None) -> CommandResolutionRecordV1 | None:
    if row is None:
        return None
    try:
        record = CommandResolutionRecordV1.model_validate(row["record"])
    except ValidationError as exc:
        raise ApplicationStateIntegrityError("stored command resolution is invalid") from exc
    command = record.request.original_command
    if (row["world_id"] != command.world_id or row["resolution_operation_id"] != record.request.resolution_operation_id
        or row["original_command_id"] != command.command_id or row["outcome"] != record.outcome
        or row["original_request_fingerprint"] != record.original_request_fingerprint
        or row["resolution_request_fingerprint"] != record.resolution_request_fingerprint
        or row["occupied_command_id"] != (None if record.outcome == "retired" else command.command_id)):
        raise ApplicationStateIntegrityError("stored command resolution columns disagree")
    return record


def get_command_resolution(conn: psycopg.Connection, world_id: str, operation_id: UUID) -> CommandResolutionRecordV1 | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT * FROM agent.command_resolution WHERE world_id=%s AND resolution_operation_id=%s", (world_id, operation_id))
        return _resolution_row(cur.fetchone())


def get_command_retirement(conn: psycopg.Connection, world_id: str, command_id: UUID) -> CommandResolutionRecordV1 | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT * FROM agent.command_resolution WHERE world_id=%s AND original_command_id=%s AND outcome='retired'", (world_id, command_id))
        return _resolution_row(cur.fetchone())


def insert_command_resolution(conn: psycopg.Connection, record: CommandResolutionRecordV1) -> CommandResolutionRecordV1:
    command = record.request.original_command
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("""INSERT INTO agent.command_resolution(world_id,resolution_operation_id,original_command_id,
            original_request_fingerprint,resolution_request_fingerprint,outcome,occupied_command_id,record)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *""", (command.world_id, record.request.resolution_operation_id,
            command.command_id, record.original_request_fingerprint, record.resolution_request_fingerprint, record.outcome,
            None if record.outcome == "retired" else command.command_id, Jsonb(record.model_dump(mode="json", by_alias=True))))
        result = _resolution_row(cur.fetchone())
    if result is None:
        raise ApplicationStateIntegrityError("command resolution did not persist")
    return result


def complete_mixed_claimed_turn(
    conn,
    *,
    world_id,
    turn_id,
    expected_revision,
    expected_attempt,
    assistant_text,
    completion,
    graph_context_execution,
):
    """Same UOW as accepted Rules storage; never commit a base-only intermediate."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""UPDATE agent.turn SET status='completed',revision=revision+1,assistant_text=%s,failure_code=NULL,
            completion=%s,graph_context_execution=%s,answer_composition_kind='rules_mixed_v1',claim_expires_at=NULL,
            completed_at=clock_timestamp(),updated_at=clock_timestamp()
            WHERE world_id=%s AND turn_id=%s AND status='running' AND revision=%s AND attempt=%s AND claim_expires_at>clock_timestamp()
            AND NOT EXISTS (SELECT 1 FROM agent.plan_execution_checkpoint
                  WHERE plan_execution_checkpoint.turn_id = agent.turn.turn_id)
            RETURNING {_TURN_COLS}""",
            (
                assistant_text,
                Jsonb(completion.model_dump(mode="json", by_alias=True))
                if completion is not None
                else None,
                Jsonb(graph_context_execution.model_dump(mode="json", by_alias=True))
                if graph_context_execution is not None
                else None,
                world_id,
                turn_id,
                expected_revision,
                expected_attempt,
            ),
        )
        row = cur.fetchone()
    if row is None:
        return None
    completed = _turn_from_row(conn, row)
    close_context_trace_locked(
        conn, terminal_row=row,
        world_id=world_id,
        turn_id=turn_id,
        attempt=expected_attempt,
        status="completed",
        closed_at=row["completed_at"],
    )
    return completed


def interrupt_expired_rules_claim(
    conn, *, world_id, turn_id, expected_revision, expected_attempt, failure_code
):
    """Fence an expired Rules dispatch without inventing Graph execution data."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""UPDATE agent.turn SET status='interrupted',revision=revision+1,failure_code=%s,
            claim_expires_at=NULL,completed_at=clock_timestamp(),updated_at=clock_timestamp()
            WHERE world_id=%s AND turn_id=%s AND status='running' AND revision=%s AND attempt=%s
                AND (claim_expires_at IS NULL OR claim_expires_at<=clock_timestamp()) RETURNING {_TURN_COLS}""",
            (failure_code, world_id, turn_id, expected_revision, expected_attempt),
        )
        row = cur.fetchone()
    if row is None:
        return None
    _settle_plan_checkpoint(
        conn, row, prior_revision=expected_revision, prior_attempt=expected_attempt,
    )
    close_context_trace_locked(
        conn, terminal_row=row,
        world_id=world_id,
        turn_id=turn_id,
        attempt=expected_attempt,
        status="interrupted",
        closed_at=row["completed_at"],
    )
    return _turn_from_row(conn,row)
