"""Transactional Application State service for World-scoped conversations."""

from __future__ import annotations

import hashlib
import json
from contextlib import ExitStack, closing, contextmanager, nullcontext
from contextvars import ContextVar
from dataclasses import dataclass
from threading import Lock, get_ident
from datetime import UTC, datetime
from uuid import UUID, uuid4
from typing import TYPE_CHECKING

from pydantic import ValidationError
from psycopg import Connection, Error as DatabaseError, InterfaceError, OperationalError
from psycopg.errors import CheckViolation
from psycopg.pq import TransactionStatus

from application_state.agent_conversation import repository as repo
from application_state.agent_conversation.context_trace import (
    ContextTraceObservation,
    TraceContextDecision,
    TraceProviderCall,
    TraceSourcePassage,
    TraceHistoricalSourceReferenceV1,
    TurnContextTraceV1,
)
from application_state.agent_conversation.context_trace_store import (
    TurnContextTraceStore,
    append_source_passages_locked,
    begin_context_trace_locked,
    close_context_trace_locked,
)
from application_state.agent_conversation.types import (
    ArchiveCommand,
    CompletedPlanAskPair,
    CompletionBindingEventV1,
    Conversation,
    world_turn_key,
    ConversationBaseline,
    ConversationCommand,
    ConversationCommandReceipt,
    CommandResolutionRequestV1,
    CommandResolutionRecordV1,
    OccupiedCommandProofV1,
    _fingerprint,
    Draft,
    DraftSave,
    DraftSubmit,
    DraftSubmitReceipt,
    GraphExecutionEventV1,
    GraphExecutionEventV2,
    LegacyImport,
    LegacyImportReceipt,
    PlanAskContextBasis,
    PlanWorldGraphExecutionV3,
    PlayRunTurnContextReceiptV2,
    SourceScopeExtensionEventV3,
    ValidatedGraphOperationEventV3,
    GraphExecutionEventV3,
    BuildGraphContextReceiptV1,
    BuildSectionReadAuthorizationV1,
    ValidatedBuildSectionReadV1,
    BuildSectionProviderInclusionV1,
    BuildSectionAnswerBindingV1,
    project_build_section_answer_bindings,
    validate_selected_source_binding,
    ProviderAttemptAuthorizedEventV1,
    ProviderAttemptAuthorizedEventV2,
    ProviderAttemptAuthorizedEventV3,
    ProviderOutcomeEventV1,
    RelatedRecapContextAuthorizationEventV2,
    RelatedRecapContextProviderInclusionEventV2,
    ReopenCommand,
    ConversationTrashCommand,
    ConversationDeleteCommand,
    SourceReadAuthorizationEventV2,
    SubmittedTurnIntentV1,
    SubmittedTurnIntentV2,
    BuildGraphIntentV1,
    GovernedTurnIntent, PlayGraphIntentV1, PlayWorldGraphExecutionV1, PlaySourceProviderInclusionV1,
    Turn,
    TurnClaimReceipt,
    TurnFailure,
    TurnResult,
    TurnSubmission,
    ValidatedGraphOperationEventV1,
    ValidatedRelatedRecapContextEventV2,
    ValidatedSourceReadEventV2,
    WorldPointer,
    request_fingerprint,
    submitted_turn_intent_fingerprint_v1,
    submitted_turn_intent_fingerprint_v2,
    turn_idempotency_fingerprint,
    validate_completion_against_receipt,
    validate_execution_completion,
    validate_related_recap_context_scope,
    _ask_graph_validation_inputs,
    validate_graph_provider_envelope,
)
from .rules_authority_reads import MixedCompletedTurnV1, TurnReadModel
from .rules_authority_completion import (
    MixedTurnResultV1, BuildRulesMixedTurnResultV1, NativeRulesMixedTurnResultV1,
    RulesCitedSourceTurnResultV1,
)
from .rules_authority_passages import RulesHistoricalPassageRequestV1, RulesHistoricalPassageV1
from application_state.cli import assert_at_head, assert_connection_at_head
from application_state.config import load_runtime_dsn
from application_state.errors import (
    ApplicationStateConflictError,
    ApplicationStateIntegrityError,
    ApplicationStateNotFoundError,
    ApplicationStateValidationError,
)
from application_state.engine import connect
from application_state.storage_observation import storage_phase
from application_state.unit_of_work import transaction_with_commit_hints, unit_of_work

if TYPE_CHECKING:
    from .creative_decisions import Scope
    from application_state.build_proposal.types import BuildWriteCapability
    from .rules_authority_types import RulesScopeV1
    from .rules_authority_events import (
        RulesToolAuthorizedV1, RulesProviderAuthorizedV1,
        RulesProviderIncludedV1, RulesProviderOutcomeV1,
    )
    from .rules_authority_store import RulesLedgerRecordV1
    from .rules_authority_runtime import RulesLocalReader, RulesLookupDeliveryV1

DEFAULT_TURN_CLAIM_LEASE_SECONDS = 60
MAX_TURN_CLAIM_LEASE_SECONDS = 300


def _now() -> datetime:
    return datetime.now(UTC)


def _world_id(world_id: str) -> str:
    if not world_id or not world_id.strip():
        raise ApplicationStateValidationError("verified world_id is required")
    if world_id != world_id.strip():
        raise ApplicationStateValidationError("world_id must not contain surrounding whitespace")
    return world_id


def _validate_turn_page(limit: int, before_sequence: int | None) -> None:
    if not 1 <= limit <= 100:
        raise ApplicationStateValidationError("turn page limit must be between 1 and 100")
    if before_sequence is not None and before_sequence < 1:
        raise ApplicationStateValidationError("before_sequence must be positive")


def _validate_turn_claim_lease(lease_seconds: int) -> None:
    if (
        isinstance(lease_seconds, bool)
        or not isinstance(lease_seconds, int)
        or not 1 <= lease_seconds <= MAX_TURN_CLAIM_LEASE_SECONDS
    ):
        raise ApplicationStateValidationError(
            f"turn claim lease must be between 1 and {MAX_TURN_CLAIM_LEASE_SECONDS} seconds"
        )


def _validate_source_passage_observations(
    execution,
    event: ValidatedSourceReadEventV2,
    passages: list[TraceSourcePassage] | None,
    *,
    trace_active: bool,
    trace_capture_status: str | None,
) -> list[TraceSourcePassage]:
    supplied = passages or []
    if not trace_active:
        if supplied:
            raise ApplicationStateValidationError("source passage capture requires an active turn trace")
        return []
    authorization = next(
        (
            item for item in execution.events
            if isinstance(item, SourceReadAuthorizationEventV2)
            and item.read_call_id == event.read_call_id
        ),
        None,
    )
    if authorization is None:
        raise ApplicationStateIntegrityError("validated source read has no persisted authorization")
    receipt_by_id = {item.source_read_id: item for item in event.receipts}
    expected_ids = {
        item.source_read_id for item in event.receipts
        if item.content_sha256 is not None and item.returned_chars > 0
    }
    if {item.source_read_id for item in supplied} != expected_ids:
        if not supplied and expected_ids and trace_capture_status == "incomplete":
            # The caller must suppress these bytes from model context; the trace
            # records its safe incompleteness code and the ledger keeps the read
            # receipt without making uncaptured text look inspectable.
            return []
        raise ApplicationStateValidationError(
            "active context trace requires the exact text for every content-bearing source receipt"
        )
    if len(supplied) != len(expected_ids):
        raise ApplicationStateValidationError("source passage observations must be unique")
    supplied_by_id = {item.source_read_id: item for item in supplied}
    for passage in supplied:
        receipt = receipt_by_id[passage.source_read_id]
        if (
            passage.source_read_event_id != event.event_id
            or passage.read_call_id != event.read_call_id
            or passage.world_id != authorization.world_id
            or passage.graph_revision != authorization.graph_revision
            or passage.anchor_id != receipt.anchor_id
            or passage.evidence_ref_id != receipt.evidence_ref_id
            or passage.source_artifact_id != receipt.source_artifact_id
            or passage.source_revision_id != receipt.source_revision_id
            or passage.line_start != receipt.line_start
            or passage.line_end != receipt.line_end
            or passage.outcome != receipt.outcome
            or passage.returned_chars != receipt.returned_chars
            or passage.content_sha256 != receipt.content_sha256
        ):
            raise ApplicationStateValidationError(
                "captured passage differs from its validated source-read receipt"
            )
    return [supplied_by_id[item.source_read_id] for item in event.receipts if item.source_read_id in supplied_by_id]


def _fingerprint_payload(payload: object) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _receipt_replay(
    conn,
    command: ConversationCommand,
    *,
    command_kind: str,
) -> ConversationCommandReceipt | None:
    found = repo.get_command_receipt(conn, command.world_id, command.command_id)
    if found is None:
        return None
    receipt, fingerprint = found
    if receipt.command_kind != command_kind or fingerprint != request_fingerprint(command):
        raise ApplicationStateConflictError(
            "conversation command ID was already used with a different binding"
        )
    return receipt


def _lock_pointer(conn, world_id: str) -> WorldPointer:
    return repo.lock_world_state(conn, world_id, initialize_at=_now())


def _expect_pointer(command: ConversationCommand, pointer: WorldPointer) -> None:
    if (
        pointer.revision != command.expected_pointer_revision
        or pointer.active_conversation_id != command.expected_active_conversation_id
    ):
        raise ApplicationStateConflictError(
            "World active conversation changed"
        )


@dataclass(frozen=True)
class ConversationAdmission:
    """Server-only binding. No draft, Plan, transcript or model can choose the conversation."""
    world_id: str
    actor: str
    client_turn_id: str
    conversation: Conversation
    pointer_revision: int
    observed_reply_id: UUID | None
    question_turn: UUID | None
    question_capability: str | None

    @property
    def pointer(self) -> WorldPointer:
        return WorldPointer(world_id=self.world_id, active_conversation_id=self.conversation.conversation_id,
                            revision=self.pointer_revision)


class ConversationBaselineConflict(ApplicationStateConflictError):
    """The submitted pointer no longer authorizes a new turn."""


def _expect_turn_baseline(conn, pointer: WorldPointer, submission: TurnSubmission) -> None:
    baseline = submission.conversation_baseline
    if baseline is None:
        return
    expected_id = baseline.expected_active_conversation_id
    expected_revision = baseline.expected_pointer_revision
    if expected_id is None:
        command = baseline.first_send_command(submission.world_id, submission.client_turn_id)
        receipt = _receipt_replay(conn, command, command_kind="new")
        if receipt is None or receipt.pointer_revision != expected_revision + 1:
            raise ConversationBaselineConflict("The first send does not own its conversation")
        expected_id = receipt.conversation_id
        expected_revision = receipt.pointer_revision
    if (pointer.active_conversation_id != expected_id or submission.conversation_id != expected_id
            or pointer.revision != expected_revision):
        raise ConversationBaselineConflict("The submitted World conversation pointer changed")


def _expect_replayed_turn_baseline(conn, turn_id: UUID, baseline: ConversationBaseline | None) -> None:
    expected = request_fingerprint(baseline) if baseline is not None else None
    if repo.get_turn_conversation_baseline_hash(conn, turn_id) != expected:
        raise ApplicationStateConflictError(
            "turn idempotency key was already used with a different conversation baseline"
        )


def _archive_active(conn, pointer: WorldPointer, now: datetime, *, authorize_write=None) -> None:
    if pointer.active_conversation_id is None:
        if authorize_write is not None:
            authorize_write()
        return
    active = repo.lock_conversation(conn, pointer.world_id, pointer.active_conversation_id)
    if active is None or active.status != "active":
        raise ApplicationStateIntegrityError("World active pointer does not reference an active conversation")
    if authorize_write is not None:
        authorize_write()
    archived = repo.update_conversation_state(
        conn,
        world_id=pointer.world_id,
        conversation_id=active.conversation_id,
        expected_revision=active.revision,
        status="archived",
        next_turn_sequence=active.next_turn_sequence,
        now=now,
        archived_at=now,
    )
    if archived is None:
        raise ApplicationStateConflictError("active conversation changed while archiving")


def _ready_dsn() -> str:
    dsn = load_runtime_dsn()
    assert_at_head(dsn=dsn)
    return dsn


# PostgreSQL DISCARD ALL sequence except DISCARD PLANS. Keep internal
# trigger plans, never named statements or the previous turn's session state.
# https://www.postgresql.org/docs/current/sql-discard.html
_RESET_TURN_SESSION = """
    CLOSE ALL;
    SET SESSION AUTHORIZATION DEFAULT;
    RESET ALL;
    DEALLOCATE ALL;
    UNLISTEN *;
    SELECT pg_catalog.pg_advisory_unlock_all();
    DISCARD TEMP;
    DISCARD SEQUENCES;
"""


class IdleTurnConnection:
    """Retain reset sessions up to the configured limit. Concurrent turns never wait for a lease."""

    def __init__(self, *, retain_catalog: bool = False, retain_overlap: bool = False):
        # A hosted Send may need a current grant while its writer holds locks.
        self.catalog = IdleTurnConnection() if retain_catalog else None
        self._lock = Lock()
        self._limit = 2 if retain_overlap else 1
        self._idle: list[tuple[str, Connection]] = []
        self._closed = False

    def warm_admission(self) -> None:
        """Compile the shared validator for the real row type without creating a turn."""
        for _ in range(self._limit):
            self._warm_one()

    def _warm_one(self) -> None:
        from psycopg.conninfo import make_conninfo

        target = load_runtime_dsn()
        conn = connect(make_conninfo(target, connect_timeout=5), observe_later=True)
        try:
            conn.prepare_threshold = None
            with conn.transaction():
                conn.execute("SET TRANSACTION READ ONLY")
                conn.execute("SET LOCAL statement_timeout = '2s'")
                assert_connection_at_head(conn)
                # With automatic planning PostgreSQL can compare a generic plan
                # after five custom plans. Reach that decision during warmup,
                # keeping all six read-only calls under one statement timeout.
                conn.execute("""
                    SELECT agent.validate_turn_row('INSERT', NULL::agent.turn, NULL::agent.turn)
                    FROM generate_series(1, 6)
                """)
            # A real request may already have returned its session during startup.
            self.release(target, conn)
        except BaseException:
            conn.close()
            raise

    def take_retained(self, target: str) -> Connection | None:
        for _ in range(self._limit):
            with self._lock:
                if not self._idle:
                    return None
                previous, conn = self._idle.pop()
            if previous == target and not conn.closed:
                return conn
            conn.close()
        return None

    def release(self, target: str, conn: Connection) -> None:
        if not conn.closed and conn.info.transaction_status == TransactionStatus.IDLE:
            try:
                conn.autocommit = True
                conn.execute(_RESET_TURN_SESSION, prepare=False)
                conn.autocommit = False
            except DatabaseError:
                pass
            else:
                with self._lock:
                    if not self._closed and len(self._idle) < self._limit:
                        self._idle.append((target, conn))
                        return
        conn.close()

    def close(self) -> None:
        if self.catalog is not None:
            self.catalog.close()
        with self._lock:
            self._closed = True
            idle, self._idle = self._idle, []
        for _, conn in idle:
            conn.close()


@dataclass(repr=False)
class _ConversationSession:
    thread: int
    source_only: bool
    idle: IdleTurnConnection | None
    active: bool = True
    dsn: str | None = None
    connection: Connection | None = None
    catalog: tuple[str, Connection] | None = None


_session = ContextVar("_conversation_session", default=None)


@contextmanager
def reuse_turn_connection(*, source_only=False, idle: IdleTurnConnection | None = None):
    """Reuse a session across independent turn writes and hosted catalog reads."""
    from application_state.world_catalog.service import use_world_read_transaction
    from .native_corpus import source_identity_scope

    session = _ConversationSession(get_ident(), source_only, idle)
    token = _session.set(session)
    try:
        with source_identity_scope(), (use_world_read_transaction(
                lambda: _turn_write(catalog_read=True)) if idle is not None else nullcontext()):
            yield
    except BaseException:
        session.idle = None
        raise
    finally:
        _session.reset(token)
        session.active = False
        if session.catalog is not None:
            target, catalog = session.catalog
            if session.idle is not None and session.idle.catalog is not None and target == session.dsn:
                session.idle.catalog.release(target, catalog)
            else:
                catalog.close()
        if session.connection is not None:
            if session.idle is not None and session.dsn is not None:
                session.idle.release(session.dsn, session.connection)
            else:
                session.connection.close()


@contextmanager
def reuse_source_append_connection():
    current = _session.get()
    if current and current.active and current.thread == get_ident():
        yield
    else:
        with reuse_turn_connection(source_only=True):
            yield


def evidence_connection():
    """Borrow only an idle turn connection so registration commits before file I/O."""
    session = _session.get()
    if (session is not None and session.active and session.thread == get_ident()
            and not session.source_only and session.connection is not None
            and session.dsn == load_runtime_dsn() and not session.connection.closed
            and session.connection.info.transaction_status == TransactionStatus.IDLE):
        return nullcontext(session.connection)
    return closing(connect())


@contextmanager
def _open_turn_transaction(target: str, idle: IdleTurnConnection | None):
    """Open the required transaction before handing out the connection."""
    with ExitStack() as transaction:
        conn = idle.take_retained(target) if idle is not None else None
        if conn is not None:
            try:
                # BEGIN detects an idle disconnect before any turn operation runs.
                transaction.enter_context(transaction_with_commit_hints(conn))
            except BaseException as exc:
                conn.close()
                if not isinstance(exc, (OperationalError, InterfaceError)):
                    raise
                conn = None
        if conn is None:
            conn = connect(target, observe_later=True)
            try:
                if idle is not None:
                    # Session reset drops server statements and their names.
                    conn.prepare_threshold = None
                transaction.enter_context(transaction_with_commit_hints(conn))
            except BaseException:
                conn.close()
                raise
        yield conn


@contextmanager
def _turn_write(dsn=None, *, source_append=False, catalog_read=False):
    session = _session.get()
    if (session is None or not session.active or session.thread != get_ident()
            or (session.source_only and not source_append)):
        with unit_of_work(dsn) as conn:
            yield conn
        return

    target = dsn if dsn is not None else load_runtime_dsn()
    conn = session.connection
    if conn is None or conn.closed:
        with _open_turn_transaction(target, session.idle) as conn:
            session.connection, session.dsn = conn, target
            yield conn
        return
    # A grant must see peer revocation even inside a repeatable-read write.
    # Reuse only the connection, never its transaction or a grant decision.
    if (catalog_read and session.dsn == target and session.idle is not None
            and conn.info.transaction_status != TransactionStatus.IDLE):
        if session.catalog is None or session.catalog[1].closed:
            with _open_turn_transaction(target, session.idle.catalog) as catalog:
                session.catalog = target, catalog
                yield catalog
            return
        if session.catalog[0] == target:
            conn = session.catalog[1]
    if session.dsn != target or conn.info.transaction_status != TransactionStatus.IDLE:
        # A nested operation must still have its own commit, never a savepoint.
        with unit_of_work(target) as independent:
            yield independent
        return
    with transaction_with_commit_hints(conn):
        yield conn


@contextmanager
def _execution_append_transaction(measure, *, source_append=False, validate_transaction=None):
    with ExitStack() as stack:
        with measure("first_jev_send_transaction_open"):
            conn = stack.enter_context(_turn_write(load_runtime_dsn(), source_append=source_append))
        with measure("first_jev_send_schema_check"):
            assert_connection_at_head(conn)
        yield conn
        if validate_transaction is not None:
            validate_transaction(conn)
        with measure("first_jev_send_commit_and_close"):
            stack.close()


def _ordinary_mutation_turn(turn: TurnReadModel | None, conversation_id: UUID) -> Turn | None:
    if isinstance(turn, MixedCompletedTurnV1):
        if turn.envelope.conversation_id != conversation_id:
            raise ApplicationStateNotFoundError("turn not found in verified World conversation")
        raise ApplicationStateConflictError("completed mixed Rules answer cannot accept an ordinary mutation")
    return turn


def _locked_pending_append_input(turn, authorize_current_access):
    from .build_app_access import PendingBuildWorldAccess

    # An open host callback received the mutable Turn. The ordinary access
    # owner passes only its World ID to the external authority.
    return turn if type(authorize_current_access) is PendingBuildWorldAccess else None


@dataclass
class NativeCheckpointHandoff:
    """One committed retrieval checkpoint private to the moving claim."""

    committed: tuple[Turn, repo.RetrievalCheckpointImage] | None = None

    def take(self, world_id, conversation_id, turn_id, revision, attempt, *, final_event_types=()):
        owned, self.committed = self.committed, None
        if owned is None:
            return None
        turn, _ = owned
        if (turn.world_id, turn.conversation_id, turn.turn_id, turn.revision, turn.attempt) != (
            world_id, conversation_id, turn_id, revision, attempt,
        ):
            return None
        if final_event_types:
            events = turn.graph_context_execution.events
            if not events or type(events[-1]) not in final_event_types:
                return None
        return owned


def _take_pending_checkpoint(handoff, authorize_current_access, world_id, conversation_id, turn_id,
                             revision, attempt, *, final_event_types=()):
    if type(handoff) is not NativeCheckpointHandoff:
        return None
    owned = handoff.take(world_id, conversation_id, turn_id, revision, attempt, final_event_types=final_event_types)
    if owned is not None and _locked_pending_append_input(owned[0], authorize_current_access) is not None:
        return owned
    return None


def _detach_retrieval_suffix(updated, runtime_view):
    """Extend an already matched runtime view without exposing the private Turn."""
    execution = runtime_view.graph_context_execution
    suffix = updated.graph_context_execution.events[len(execution.events):]
    return runtime_view.model_copy(update={
        'revision': updated.revision, 'updated_at': updated.updated_at,
        'graph_context_execution': execution.model_copy(update={
            'events': [*execution.events, *(event.model_copy(deep=True) for event in suffix)],
        }),
    })


def _pending_provider_checkpoint(owned, provider_attempt_id, *, context_phase='writer_selection', prior_outcomes=()):
    """Reuse only the exact predecessor of the pending provider step."""
    from .types import ProviderAttemptAuthorizedEventV5

    if owned is None:
        return None
    events = owned[0].graph_context_execution.events
    start = len(events) - len(prior_outcomes) - 1
    if start < 0:
        return None
    authorization = events[start]
    if context_phase == 'navigate':
        from .build_pending_app_coverage import BuildAppCoverageAuthorizedV1
        from .native_execution import BuildAppPageSelectionAuthorizedV1
        authorization_types = (BuildAppPageSelectionAuthorizedV1, BuildAppCoverageAuthorizedV1)
    else:
        authorization_types = (ProviderAttemptAuthorizedEventV5,)
    if (type(authorization) in authorization_types
            and authorization.context_phase == context_phase
            and authorization.provider_attempt_id == provider_attempt_id
            and all(type(event) is ProviderOutcomeEventV1 and event.provider_attempt_id == provider_attempt_id
                    and event.outcome == outcome for event, outcome in zip(events[start + 1:], prior_outcomes, strict=True))):
        return owned
    return None


def _lock_completion_app_pointer(conn, world_id, conversation_id, authorize_current_access):
    if authorize_current_access is None:
        return None
    if not callable(authorize_current_access):
        raise ApplicationStateValidationError('Pending completion requires a callable access owner')
    pointer = repo.lock_world_state(conn, world_id)
    conversation = repo.lock_conversation(conn, world_id, conversation_id)
    if (pointer is None or pointer.active_conversation_id != conversation_id
            or conversation is None or conversation.status != 'active'):
        raise ApplicationStateConflictError('Pending completion lost its active conversation')
    return pointer


def _validate_completion_app_access(conn, context, pointer, authorize_current_access, *, envelope=None):
    from .build_pending_app_coverage import pending_writer_access_pages
    from .build_source_free import build_observations
    from .native_execution import uses_build_source_observation

    if uses_build_source_observation(getattr(context, 'graph_context_execution', None)):
        if (pointer is None or pointer.revision != build_observations(context.graph_context_receipt)[1].pointer_revision
                or authorize_current_access(conn, envelope or context, pending_writer_access_pages(context)) is not True):
            raise ApplicationStateConflictError('Pending completion requires its current captured App pointer and access')
    elif authorize_current_access is not None:
        raise ApplicationStateValidationError('Pending completion owner cannot accept another receipt family')


@storage_phase("completion_binding_validation")
def _validated_base_execution_locked(
    conn, turn: Turn, result: TurnResult, *, prepared_recovery: bool = False,
    mixed_output_context=None, native_output_verified=False, revision_result=None,
):
    """Validate the unchanged base-domain completion without committing a Turn."""
    from .native_execution import SurfaceNativeExecutionV1, BuildPendingExecutionV1
    if type(turn.graph_context_execution) in (SurfaceNativeExecutionV1, BuildPendingExecutionV1):
        from .native_rules_output import NativeRulesNormalizedOutputV1
        from .rules_authority_types import canonical_sha256
        if not native_output_verified and not isinstance(mixed_output_context,NativeRulesNormalizedOutputV1):
            raise ApplicationStateValidationError('Shared native completion requires its locked producing-output owner')
        if result is None or result.completion is None or result.claim_graph_event_ids != {} or result.build_section_bindings:
            raise ApplicationStateValidationError('Shared native completion requires its exact native binding')
        binding=CompletionBindingEventV1(kind='completion_binding',event_id=uuid4(),
            revision_no_change=revision_result if isinstance(revision_result, str) else None,
            revision_receipt=None if isinstance(revision_result, str) else revision_result,
            sequence=len(turn.graph_context_execution.events),provider_attempt_id=result.producing_provider_attempt_id,
            completion_sha256=canonical_sha256(result.completion),claim_graph_event_ids={})
        try:
            execution=type(turn.graph_context_execution).model_validate_json(json.dumps(
                turn.graph_context_execution.model_dump(mode='json',by_alias=True)
                | {'events':[e.model_dump(mode='json',by_alias=True) for e in [*turn.graph_context_execution.events,binding]]}))
            validate_execution_completion(result.completion,turn.graph_context_receipt,execution,
                result.producing_provider_attempt_id,result.claim_graph_event_ids)
        except (ValueError,TypeError,KeyError,AttributeError) as exc:
            raise ApplicationStateValidationError(str(exc)) from exc
        return execution
    from .types import NativeStatementExecutionV1
    if isinstance(turn.graph_context_execution, NativeStatementExecutionV1):
        from .native_statement_answer import accept_result
        try:
            return accept_result(turn, result)
        except (ValueError, TypeError, KeyError, AttributeError) as exc:
            raise ApplicationStateValidationError(str(exc)) from exc
    from .types import (
        BuildAuthoringCompletionV1,
        BuildImagePreparationCompletionV1,
        BuildActionControllerWriterPolicyV1,
        BuildCitedSourceActionControllerWriterPolicyV1,
    )

    from .types import PlayWorldGraphCompletionV1, SurfaceSourceCompletionV1, SurfaceEvidenceCompletionV1
    from .native_rules_output import NativeRulesNormalizedOutputV1
    if (isinstance(result.completion, (PlayWorldGraphCompletionV1, SurfaceSourceCompletionV1, SurfaceEvidenceCompletionV1))
            and not native_output_verified
            and not isinstance(mixed_output_context, NativeRulesNormalizedOutputV1)):
        raise ApplicationStateValidationError("Native Play requires its actual producing-output proof owner before completion")
    execution = turn.graph_context_execution
    if isinstance(result, RulesCitedSourceTurnResultV1) and (
            mixed_output_context is None or not isinstance(getattr(execution, "policy", None),
                BuildCitedSourceActionControllerWriterPolicyV1)):
        raise ApplicationStateValidationError("Mixed base output proof requires atomic mixed acceptance and current Build source policy")
    if prepared_recovery and not isinstance(
        getattr(execution, "policy", None), BuildActionControllerWriterPolicyV1
    ):
        raise ApplicationStateValidationError(
            "Recovery requires the controller-selected Build action policy"
        )
    if execution is not None:
        if (
            result.completion is None
            or result.producing_provider_attempt_id is None
            or result.claim_graph_event_ids is None
        ):
            raise ApplicationStateValidationError(
                "execution completion requires a producing attempt and claim evidence binding"
            )
        if isinstance(
            execution.policy, BuildCitedSourceActionControllerWriterPolicyV1
        ) and (isinstance(result, RulesCitedSourceTurnResultV1) or not isinstance(
            result.completion,
            (BuildAuthoringCompletionV1, BuildImagePreparationCompletionV1),
        )):
            from .source_writer_output import validate_completion_proof

            try:
                if isinstance(result, RulesCitedSourceTurnResultV1):
                    from .rules_authority_output import validate_build_base_completion
                    rules_execution, output_proof, answer = mixed_output_context
                    captured = conn.execute(
                        "SELECT payload FROM agent.turn_context_trace WHERE turn_id=%s AND attempt=%s",
                        (turn.turn_id, turn.attempt),
                    ).fetchone()
                    validate_build_base_completion(result, turn, rules_execution=rules_execution,
                        output_proof=output_proof, answer=answer, trace=captured[0] if captured else {})
                else:
                    captured = conn.execute(
                        "SELECT payload FROM agent.turn_context_trace WHERE turn_id=%s AND attempt=%s",
                        (turn.turn_id, turn.attempt),
                    ).fetchone()
                    validate_completion_proof(result, turn, captured[0] if captured else {})
            except (ValueError, KeyError, TypeError, AttributeError) as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
        payload = result.completion.model_dump(mode="json", by_alias=True)
        digest = hashlib.sha256(
            json.dumps(
                payload,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            ).encode("utf-8")
        ).hexdigest()
        try:
            execution = project_build_section_answer_bindings(
                execution,
                result.completion,
                result.producing_provider_attempt_id,
                result.build_section_bindings,
            )
        except ValueError as exc:
            raise ApplicationStateValidationError(str(exc)) from exc
        binding = CompletionBindingEventV1(
            event_id=uuid4(),
            sequence=len(execution.events),
            kind="completion_binding",
            provider_attempt_id=result.producing_provider_attempt_id,
            completion_sha256=digest,
            claim_graph_event_ids=result.claim_graph_event_ids,
        )
        try:
            execution_type = type(execution)
            execution = execution_type.model_validate(
                execution.model_dump(mode="json", by_alias=True)
                | {
                    "events": [
                        *[
                            e.model_dump(mode="json", by_alias=True)
                            for e in execution.events
                        ],
                        binding.model_dump(mode="json", by_alias=True),
                    ]
                }
            )
            validate_execution_completion(
                result.completion,
                turn.graph_context_receipt,
                execution,
                result.producing_provider_attempt_id,
                result.claim_graph_event_ids,
            )
        except ValueError as exc:
            raise ApplicationStateValidationError(str(exc)) from exc
    if turn.graph_context_receipt is None:
        from .types import LoreSaveReviewReference
        if isinstance(result.completion, LoreSaveReviewReference):
            if result.producing_provider_attempt_id is not None or result.assistant_text != result.completion.reply_text:
                raise ApplicationStateValidationError("Lore save reference must be a local result")
            return None
        if result.completion is not None:
            raise ApplicationStateValidationError(
                "Graph completion requires a frozen context receipt"
            )
    else:
        if result.completion is None:
            raise ApplicationStateValidationError(
                "Graph receipt turn requires a completion envelope"
            )
        if execution is None:
            try:
                validate_completion_against_receipt(
                    result.completion, turn.graph_context_receipt
                )
            except ValueError as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
    from .build_authoring import validate_stored_proposal

    validate_stored_proposal(conn, turn, result.completion)
    return execution


def _retained_authored_authorizer(conn, world_id):
    checked_documents = set()
    def authorize_authored(basis):
        if basis.document_id in checked_documents:
            return
        # Legacy registry documents have no APP page identity. Their
        # validated historical World receipt remains their read owner;
        # the current request has already passed World authorization.
        try:
            UUID(basis.document_id)
        except ValueError:
            return
        from application_state.content.pages import _state
        page = _state(conn, basis.document_id, world_id)
        if page.page.status != "active":
            raise ValueError("Retained authored page is no longer available")
        checked_documents.add(basis.document_id)

    return authorize_authored


@dataclass(frozen=True)
class FreshWorldTurnClaim:
    receipt: TurnClaimReceipt
    checkpoint: tuple[Turn, repo.RetrievalCheckpointImage]


@dataclass(frozen=True)
class TurnContinuation:
    conversation_id: UUID
    turn_id: UUID
    revision: int
    client_turn_id: str

    @staticmethod
    def frozen_intent(turn, submitted, *, conn=None):
        """The browser deliberately keeps the editor excerpt out of local storage."""
        from .native_execution import NativeWorldActionV1
        from .types import WorldQuestionIntentV1

        if type(submitted) is WorldQuestionIntentV1 and submitted.working_text is None:
            execution = getattr(turn, "graph_context_execution", None)
            action = getattr(getattr(execution, "policy", None), "action", None)
            if type(action) is NativeWorldActionV1:
                return submitted.model_copy(update={"working_text": action.intent.working_text})
            if conn is not None and isinstance(turn, Turn) and turn.provenance.direct_graph_write:
                # The Graph owner retained the opening. Fill only the omitted
                # excerpt for the fingerprint check, never for a new dispatch.
                excerpt = repo.graph_opening_excerpt(conn, turn)
                if excerpt is not None:
                    return submitted.model_copy(update={"working_text": excerpt})
        return submitted

    @staticmethod
    def candidate(turn):
        """Offer only checkpoint continuation or a receipt lookup. Claim checks remain mandatory."""
        from .native_execution import NativeBuildActionV1
        from .native_plan_session import unstarted_opening
        from .native_writer import recoverable_writer_handoff
        from .writer_evidence_selection import safe_reclaimable_anchored_references

        if not isinstance(turn, Turn):
            return False
        action = getattr(getattr(turn.graph_context_execution, "policy", None), "action", None)
        return (turn.provenance.direct_graph_write or unstarted_opening(turn)
                or recoverable_writer_handoff(turn) or safe_reclaimable_anchored_references(turn)
                or (type(action) is NativeBuildActionV1 and action.write_capability is not None))

    def verify(self, conn, turn):
        from psycopg.errors import LockNotAvailable

        try:
            self._verify(conn, turn)
        except LockNotAvailable as exc:
            from application_state.errors import ApplicationStateUnavailableError

            raise ApplicationStateUnavailableError("The original request is changing") from exc

    def _verify(self, conn, turn):
        if turn is None:
            raise ApplicationStateConflictError("The original request is unavailable")
        meta = getattr(turn, "envelope", turn)
        if (meta.turn_id, meta.conversation_id) != (self.turn_id, self.conversation_id):
            raise ApplicationStateConflictError("The original request identity changed")
        row = repo.turn_delivery_status(conn, meta.world_id, meta.idempotency_key)
        if not row or row["client_turn_id"] != self.client_turn_id or row["turn_id"] != self.turn_id:
            raise ApplicationStateConflictError("The original client identity is unavailable")
        if meta.status == "completed":
            return
        if (meta.revision != self.revision or row["revision"] != self.revision
                or row["status"] not in ("expired", "effect_uncertain", "abandoned")):
            raise ApplicationStateConflictError("This revision cannot be continued")
        if not conn.execute(
            "SELECT 1 FROM agent.world_state w JOIN agent.conversation c "
            "ON c.world_id=w.world_id AND c.conversation_id=w.active_conversation_id "
            "WHERE w.world_id=%s AND c.conversation_id=%s AND c.status='active' "
            "AND c.next_turn_sequence=%s FOR SHARE OF w,c NOWAIT",
            (meta.world_id, self.conversation_id, meta.sequence + 1),
        ).fetchone():
            raise ApplicationStateConflictError("The active conversation has moved on")


class AgentConversationService:
    """Stateless storage boundary. World verification belongs to the caller."""

    continuation: TurnContinuation | None = None

    def for_continuation(self, fence: TurnContinuation):
        from copy import copy

        scoped = copy(self)
        scoped.continuation = fence
        return scoped

    def __init__(self, *, authorize_transaction=None, authorize_new_conversation=None,
                 authorize_new_turn=None, validate_transaction=None):
        self._authorize_transaction = authorize_transaction
        self._authorize_new_conversation = authorize_new_conversation
        self._authorize_new_turn = authorize_new_turn
        self._validate_transaction = validate_transaction

    @contextmanager
    def _transaction(self, dsn=None, *, read_only=False, check_schema=False):
        """Authorize retained state on the connection that owns its transaction."""
        transaction = unit_of_work if read_only else _turn_write
        with transaction(dsn) as conn:
            if read_only:
                conn.execute("SET TRANSACTION READ ONLY")
            if check_schema:
                assert_connection_at_head(conn)
            if self._authorize_transaction is not None:
                self._authorize_transaction(conn, read_only=read_only)
            yield conn
            if not read_only and self._validate_transaction is not None:
                self._validate_transaction(conn)

    def _trace_store(self):
        return TurnContextTraceStore(
            transaction=self._transaction if self._authorize_transaction is not None else None,
        )

    def conversation_draft_turn_ids(self, world_id: str, conversation_id: UUID, turn_ids: list[UUID]) -> set[UUID]:
        if not turn_ids:
            return set()
        with self._transaction(_ready_dsn()) as conn:
            rows = conn.execute(
                """
                SELECT turn_id FROM agent.conversation_draft_revision
                WHERE world_id = %s AND conversation_id = %s AND turn_id = ANY(%s)
                    AND revision = 1
                """,
                (_world_id(world_id), conversation_id, turn_ids),
            )
            return {row[0] for row in rows}

    def reviewed_variant_turn_ids(self, world_id: str, conversation_id: UUID, turn_ids: list[UUID]) -> set[UUID]:
        from .conversation_drafts import CANONICAL_REVIEWED_DRAFT

        with self._transaction(_ready_dsn()) as conn:
            rows = conn.execute(
                f"""
                SELECT t.turn_id FROM agent.turn t
                WHERE t.world_id = %s AND t.conversation_id = %s AND t.turn_id = ANY(%s)
                  AND t.status = 'completed' AND t.surface_id = 'build'
                  AND {CANONICAL_REVIEWED_DRAFT}
                """,
                (_world_id(world_id), conversation_id, turn_ids),
            )
            return {row[0] for row in rows}

    def open_conversation_draft(self, world_id: str, conversation_id: UUID, turn_id: UUID, *, draft_number: int = 1):
        from .conversation_drafts import open_draft

        with self._transaction(_ready_dsn()) as conn:
            return open_draft(conn, world_id=_world_id(world_id), conversation_id=conversation_id,
                              turn_id=turn_id, draft_number=draft_number)

    def conversation_variant_approval(self, world_id: str, conversation_id: UUID, turn_id: UUID):
        from .conversation_variant_save import approval_handoff, requested_approval

        world_id = _world_id(world_id)
        with self._transaction(_ready_dsn()) as conn:
            turn = repo.get_turn(conn, world_id, turn_id)
            envelope = turn.envelope if isinstance(turn, MixedCompletedTurnV1) else turn
            if envelope is None or envelope.conversation_id != conversation_id:
                raise ApplicationStateNotFoundError("Approval turn not found")
            primary = envelope.provenance.primary_work
            if not requested_approval(turn) or primary.resolution != "resolved":
                return {"status": "not_requested"}
            return approval_handoff(
                conn, world_id=world_id, conversation_id=conversation_id, prior_to=envelope.sequence,
                accepted_at=envelope.accepted_at, page_id=primary.object_id, page_kind=primary.kind,
            )

    def edit_conversation_draft(
        self, world_id: str, conversation_id: UUID, turn_id: UUID, *,
        expected_revision: int, markdown: str, draft_number: int = 1,
    ):
        from .conversation_drafts import edit_draft

        with self._transaction(_ready_dsn()) as conn:
            return edit_draft(
                conn, world_id=_world_id(world_id), conversation_id=conversation_id,
                turn_id=turn_id, expected_revision=expected_revision, markdown=markdown, draft_number=draft_number,
            )

    def store_conversation_variant_review(
        self, world_id: str, conversation_id: UUID, turn_id: UUID, *,
        revision: int, review_id: UUID, definition: dict, base_locator: dict,
    ) -> None:
        from .conversation_variant_save import store_review

        with self._transaction(_ready_dsn()) as conn:
            store_review(
                conn, world_id=_world_id(world_id), conversation_id=conversation_id,
                turn_id=turn_id, revision=revision, review_id=review_id,
                definition=definition, base_locator=base_locator,
            )

    def store_conversation_variant_correction(
        self, world_id: str, conversation_id: UUID, turn_id: UUID, *,
        review_id: UUID, expected_revision: int, definition: dict, markdown: str,
    ):
        from .conversation_variant_save import store_correction

        with self._transaction(_ready_dsn()) as conn:
            return store_correction(
                conn, world_id=_world_id(world_id), conversation_id=conversation_id,
                turn_id=turn_id, review_id=review_id, expected_revision=expected_revision,
                definition=definition, markdown=markdown,
            )

    def open_conversation_variant_review(
        self, world_id: str, conversation_id: UUID, turn_id: UUID, *, review_id: UUID,
    ):
        from .conversation_variant_save import open_review

        with self._transaction(_ready_dsn()) as conn:
            return open_review(
                conn, world_id=_world_id(world_id), conversation_id=conversation_id,
                turn_id=turn_id, review_id=review_id,
            )

    def open_saved_conversation_variant_receipt(
        self, world_id: str, conversation_id: UUID, turn_id: UUID, *, review_id: UUID,
    ):
        from .conversation_variant_save import open_saved_receipt

        with self._transaction(_ready_dsn()) as conn:
            return open_saved_receipt(
                conn, world_id=_world_id(world_id), conversation_id=conversation_id,
                turn_id=turn_id, review_id=review_id,
            )

    def find_conversation_variant_save(
        self, world_id: str, conversation_id: UUID, turn_id: UUID, *,
        revision: int, create_request: dict,
    ):
        from .conversation_variant_save import find_save

        with self._transaction(_ready_dsn()) as conn:
            return find_save(
                conn, world_id=_world_id(world_id), conversation_id=conversation_id,
                turn_id=turn_id, revision=revision, create_request=create_request,
            )

    def read_variant_portrait(self, world_id, conversation_id, turn_id, *, review_id, operation_id):
        from .variant_portrait import read

        with self._transaction(_ready_dsn()) as conn:
            return read(
                conn, world_id=_world_id(world_id), conversation_id=conversation_id,
                turn_id=turn_id, review_id=review_id, operation_id=operation_id,
            )

    def claim_variant_portrait(self, world_id, conversation_id, turn_id, *, review_id, operation_id,
                               intent, append_request):
        from .variant_portrait import claim

        with self._transaction(_ready_dsn()) as conn:
            return claim(
                conn, world_id=_world_id(world_id), conversation_id=conversation_id,
                turn_id=turn_id, review_id=review_id, operation_id=operation_id,
                intent=intent, append_request=append_request,
            )

    def settle_variant_portrait(self, world_id, conversation_id, turn_id, *, review_id, operation_id,
                                receipt=None, refusal=None):
        from .variant_portrait import settle

        with self._transaction(_ready_dsn()) as conn:
            settle(
                conn, world_id=_world_id(world_id), conversation_id=conversation_id,
                turn_id=turn_id, review_id=review_id, operation_id=operation_id,
                receipt=receipt, refusal=refusal,
            )

    def claim_conversation_variant_save(
        self, world_id: str, conversation_id: UUID, turn_id: UUID, *,
        revision: int, create_request: dict,
    ):
        from .conversation_variant_save import claim_save

        with self._transaction(_ready_dsn()) as conn:
            return claim_save(
                conn, world_id=_world_id(world_id), conversation_id=conversation_id,
                turn_id=turn_id, revision=revision, create_request=create_request,
            )

    def record_conversation_variant_receipt(
        self, world_id: str, conversation_id: UUID, turn_id: UUID, *,
        revision: int, receipt: dict,
    ):
        from .conversation_variant_save import record_receipt

        with self._transaction(_ready_dsn()) as conn:
            return record_receipt(
                conn, world_id=_world_id(world_id), conversation_id=conversation_id,
                turn_id=turn_id, revision=revision, receipt=receipt,
            )

    def get_world_pointer(self, world_id: str) -> WorldPointer:
        world_id = _world_id(world_id)
        dsn = _ready_dsn()
        with self._transaction(dsn) as conn:
            found = repo.get_world_state(conn, world_id)
        return found or WorldPointer(
            world_id=world_id, active_conversation_id=None, revision=0
        )

    def admit_conversation(self, world_id: str, actor: str, client_turn_id: str,
                           baseline: ConversationBaseline, *, accepted=None, message=None,
                           requires_reservation=False) -> ConversationAdmission:
        """Bind the submitted pointer once. accept_turn rechecks it under the World lock."""
        from .conversation_objective import visible_question

        world_id = _world_id(world_id)
        target, revision = baseline.expected_active_conversation_id, baseline.expected_pointer_revision
        if target is None:
            command = baseline.first_send_command(world_id, client_turn_id)
            if requires_reservation or accepted is not None:
                receipt = self.get_new_conversation_receipt(command)
                if receipt is None:
                    raise ConversationBaselineConflict("Missing first-send reservation")
            else:
                receipt = self.new_conversation(command)
            target, revision = receipt.conversation_id, receipt.pointer_revision
        with self._transaction(_ready_dsn(), read_only=True) as conn:
            if accepted is None:
                pointer, active = repo.get_active_conversation_snapshot(conn, world_id)
                active = self._checked_active(pointer, active)
                if not active or active.conversation_id != target or pointer.revision != revision:
                    raise ConversationBaselineConflict("The submitted World conversation pointer changed")
            else:
                # reconcile_turn already verified the immutable submitted intent and baseline.
                if (accepted.world_id != world_id or accepted.conversation_id != target
                        or accepted.idempotency_key != world_turn_key(world_id, client_turn_id)):
                    raise ConversationBaselineConflict("Wrong accepted conversation")
                active = repo.get_conversation(conn, world_id, target)
                if active is None:
                    raise ConversationBaselineConflict("The accepted conversation is unavailable")
            question, question_capability = visible_question(conn, world_id, target, actor, baseline.observed_reply_id,
                                        before_sequence=accepted.sequence if accepted else None)
            answer = baseline.question_answer
            if answer:
                from .conversation_objective import current_question
                pending, _ = current_question(conn, world_id, target, actor)
                if not pending or pending.question_turn != question or answer.question_turn != question:
                    raise ConversationBaselineConflict("That question is no longer active")
                if not pending.accepts(answer, message):
                    raise ConversationBaselineConflict("The answer does not match the current question")
            return ConversationAdmission(world_id, actor, client_turn_id, active, revision,
                                         baseline.observed_reply_id, question, question_capability)

    def get_active_conversation(self, world_id: str) -> Conversation | None:
        world_id = _world_id(world_id)
        dsn = _ready_dsn()
        with self._transaction(dsn) as conn:
            pointer, active = repo.get_active_conversation_snapshot(conn, world_id)
        return self._checked_active(pointer, active)

    @staticmethod
    def _checked_active(pointer: WorldPointer | None, active: Conversation | None) -> Conversation | None:
        if pointer is None or pointer.active_conversation_id is None:
            if active is not None:
                raise ApplicationStateIntegrityError("active conversation exists without a World pointer")
            return None
        if active is None or active.conversation_id != pointer.active_conversation_id:
            raise ApplicationStateIntegrityError("World active pointer has no matching conversation")
        return active

    def read_active_turn_page(
        self, world_id: str, *, limit: int, before_sequence: int | None,
    ) -> tuple[WorldPointer, Conversation | None, list[TurnReadModel], dict[UUID, str]] | None:
        """Return None if the active pointer changed during this read attempt."""
        world_id = _world_id(world_id)
        _validate_turn_page(limit, before_sequence)
        with self._transaction() as conn:
            with storage_phase("history_schema_readiness"):
                assert_connection_at_head(conn)
            with storage_phase("history_active_conversation"):
                before, active = repo.get_active_conversation_snapshot(conn, world_id)
                self._checked_active(before, active)
            turns = []
            if active is not None:
                with storage_phase("history_full_turns"):
                    turns, _ = repo.list_turn_page(
                        conn, world_id, active.conversation_id, limit=limit,
                        before_sequence=before_sequence, lookahead=False,
                    )
            # READ COMMITTED sees a concurrent rotation, including away and back.
            with storage_phase("history_pointer"):
                after = repo.get_world_state(conn, world_id)
            if before != after:
                return None
            return after or WorldPointer(
                world_id=world_id, active_conversation_id=None, revision=0
            ), active, turns, repo.history_delivery_overrides(conn, world_id, turns)

    def get_conversation(self, world_id: str, conversation_id: UUID) -> Conversation:
        world_id = _world_id(world_id)
        dsn = _ready_dsn()
        with self._transaction(dsn) as conn:
            result = repo.get_conversation(conn, world_id, conversation_id)
        if result is None:
            raise ApplicationStateNotFoundError("conversation not found in verified World")
        return result

    def list_conversations(
        self,
        world_id: str,
        *,
        status: str | None = None,
        limit: int = 100,
    ) -> list[Conversation]:
        world_id = _world_id(world_id)
        if status not in {None, "active", "archived"}:
            raise ApplicationStateValidationError("invalid conversation status filter")
        if not 1 <= limit <= 500:
            raise ApplicationStateValidationError("conversation page limit must be between 1 and 500")
        dsn = _ready_dsn()
        with self._transaction(dsn) as conn:
            return repo.list_conversations(conn, world_id, status=status, limit=limit)

    def get_new_conversation_receipt(self, command: ConversationCommand) -> ConversationCommandReceipt | None:
        """Read an exact original command receipt without creating World state."""
        _world_id(command.world_id)
        with self._transaction(_ready_dsn(), read_only=True) as conn:
            receipt = _receipt_replay(conn, command, command_kind="new")
        if receipt is not None and (
            receipt.world_id != command.world_id or receipt.command_id != command.command_id
            or receipt.active_conversation_id != receipt.conversation_id
            or receipt.conversation_id == command.expected_active_conversation_id
            or receipt.pointer_revision <= command.expected_pointer_revision
        ):
            raise ApplicationStateIntegrityError("stored new conversation receipt is invalid")
        return receipt

    def get_command_resolution(self, request: CommandResolutionRequestV1) -> CommandResolutionRecordV1 | None:
        _world_id(request.original_command.world_id)
        with self._transaction(_ready_dsn(), read_only=True) as conn:
            record = repo.get_command_resolution(conn, request.original_command.world_id, request.resolution_operation_id)
        if record is not None and record.resolution_request_fingerprint != request.fingerprint():
            raise ApplicationStateConflictError("resolution operation ID has a different binding")
        return record

    def resolve_new_conversation(self, request: CommandResolutionRequestV1, *, actor: str, authorize_world=None) -> CommandResolutionRecordV1:
        command = request.original_command
        _world_id(command.world_id)
        if not actor.strip():
            raise ApplicationStateValidationError("resolution actor is required")
        with self._transaction(_ready_dsn()) as conn:
            pointer = _lock_pointer(conn, command.world_id)
            previous = repo.get_command_resolution(conn, command.world_id, request.resolution_operation_id)
            if previous is not None:
                if authorize_world is not None:
                    authorize_world()
                if previous.resolution_request_fingerprint != request.fingerprint():
                    raise ApplicationStateConflictError("resolution operation ID has a different binding")
                return previous
            found = repo.get_command_receipt(conn, command.world_id, command.command_id)
            retired = repo.get_command_retirement(conn, command.world_id, command.command_id)
            if found is not None and retired is not None:
                raise ApplicationStateIntegrityError("successful and retired command coexist")
            if retired is not None:
                if retired.original_request_fingerprint != request_fingerprint(command):
                    raise ApplicationStateConflictError("retired command has a different binding")
                raise ApplicationStateConflictError("use_original_resolution_record")
            confirmed = occupied = None
            if found is not None:
                receipt, fingerprint = found
                if receipt.command_kind == "new" and fingerprint == request_fingerprint(command):
                    outcome = "confirmed"
                    confirmed = receipt
                else:
                    outcome = "submitted_binding_blocked"
                    occupied = OccupiedCommandProofV1(world_id=command.world_id, command_id=command.command_id,
                        command_kind=receipt.command_kind, request_fingerprint=fingerprint,
                        receipt_sha256=_fingerprint({"receipt": receipt.model_dump(mode="json"), "request_fingerprint": fingerprint}))
            else:
                if pointer.revision != request.expected_current_pointer_revision or pointer.active_conversation_id != request.expected_current_active_conversation_id:
                    raise ApplicationStateConflictError("World active conversation changed; refresh before resolving")
                outcome = "retired"
            try:
                record = CommandResolutionRecordV1.create(request=request,
                    original_request_fingerprint=request_fingerprint(command), resolution_request_fingerprint=request.fingerprint(),
                    observed_pointer=pointer, outcome=outcome, actor=actor, recorded_at=_now().isoformat(),
                    confirmed_receipt=confirmed, occupied_receipt=occupied,
                    retirement_operation_id=request.resolution_operation_id if outcome == "retired" else None)
            except ValidationError as exc:
                raise ApplicationStateIntegrityError("command resolution evidence is invalid") from exc
            if authorize_world is not None:
                authorize_world()
            return repo.insert_command_resolution(conn, record)

    def new_conversation(self, command: ConversationCommand) -> ConversationCommandReceipt:
        world_id = _world_id(command.world_id)
        dsn = _ready_dsn()
        now = _now()
        with self._transaction(dsn) as conn:
            pointer = _lock_pointer(conn, world_id)
            retirement = repo.get_command_retirement(conn, world_id, command.command_id)
            if retirement is not None:
                if repo.get_command_receipt(conn, world_id, command.command_id) is not None:
                    raise ApplicationStateIntegrityError("successful and retired command coexist")
                if retirement.original_request_fingerprint != request_fingerprint(command):
                    raise ApplicationStateConflictError("retired command has a different binding")
                raise ApplicationStateConflictError("new_conversation_request_retired")
            replay = _receipt_replay(conn, command, command_kind="new")
            if replay is not None:
                return replay
            _expect_pointer(command, pointer)
            if self._authorize_new_conversation is not None:
                self._authorize_new_conversation(conn, world_id)
            _archive_active(conn, pointer, now)
            conversation_id = uuid4()
            repo.insert_conversation(
                conn,
                conversation_id=conversation_id,
                world_id=world_id,
                status="active",
                revision=1,
                next_turn_sequence=1,
                now=now,
                archived_at=None,
            )
            new_pointer = repo.update_world_state(
                conn,
                world_id=world_id,
                active_conversation_id=conversation_id,
                pointer_revision=pointer.revision + 1,
                now=now,
            )
            return repo.insert_command_receipt(
                conn,
                world_id=world_id,
                command_id=command.command_id,
                command_kind="new",
                request_fingerprint=request_fingerprint(command),
                expected_pointer_revision=command.expected_pointer_revision,
                expected_active_conversation_id=command.expected_active_conversation_id,
                conversation_id=conversation_id,
                result_active_conversation_id=new_pointer.active_conversation_id,
                result_pointer_revision=new_pointer.revision,
                recorded_at=now,
            )

    def archive_conversation(self, command: ArchiveCommand, *, authorize_write=None) -> ConversationCommandReceipt:
        command = ArchiveCommand.model_validate_json(command.model_dump_json())
        world_id = _world_id(command.world_id)
        dsn = _ready_dsn()
        now = _now()
        with self._transaction(dsn) as conn:
            pointer = _lock_pointer(conn, world_id)
            if repo.get_command_retirement(conn, world_id, command.command_id) is not None:
                raise ApplicationStateConflictError("command ID is retired")
            replay = _receipt_replay(conn, command, command_kind="archive")
            if replay is not None:
                if authorize_write is not None:
                    authorize_write()
                return replay
            _expect_pointer(command, pointer)
            if pointer.active_conversation_id == command.conversation_id:
                _archive_active(conn, pointer, now, authorize_write=authorize_write)
                active_id = None
            else:
                target = repo.lock_conversation(conn, world_id, command.conversation_id)
                if target is None:
                    raise ApplicationStateNotFoundError("conversation not found in verified World")
                if target.status != "archived":
                    raise ApplicationStateConflictError("only a saved conversation can be archived")
                if authorize_write is not None:
                    authorize_write()
                active_id = pointer.active_conversation_id
            new_pointer = repo.update_world_state(
                conn,
                world_id=world_id,
                active_conversation_id=active_id,
                pointer_revision=pointer.revision + 1,
                now=now,
            )
            return repo.insert_command_receipt(
                conn,
                world_id=world_id,
                command_id=command.command_id,
                command_kind="archive",
                request_fingerprint=request_fingerprint(command),
                expected_pointer_revision=command.expected_pointer_revision,
                expected_active_conversation_id=command.expected_active_conversation_id,
                conversation_id=command.conversation_id,
                result_active_conversation_id=new_pointer.active_conversation_id,
                result_pointer_revision=new_pointer.revision,
                recorded_at=now,
            )

    def reopen_conversation(self, command: ReopenCommand, *, authorize_write=None) -> ConversationCommandReceipt:
        world_id = _world_id(command.world_id)
        dsn = _ready_dsn()
        now = _now()
        with self._transaction(dsn) as conn:
            pointer = _lock_pointer(conn, world_id)
            if repo.get_command_retirement(conn, world_id, command.command_id) is not None:
                raise ApplicationStateConflictError("command ID is retired")
            replay = _receipt_replay(conn, command, command_kind="reopen")
            if replay is not None:
                if authorize_write is not None:
                    authorize_write()
                return replay
            _expect_pointer(command, pointer)
            target = repo.lock_conversation(conn, world_id, command.conversation_id)
            if target is None:
                raise ApplicationStateNotFoundError("conversation not found in verified World")
            if target.status != "archived":
                raise ApplicationStateConflictError("only an archived conversation can be reopened")
            _archive_active(conn, pointer, now, authorize_write=authorize_write)
            reopened = repo.update_conversation_state(
                conn,
                world_id=world_id,
                conversation_id=target.conversation_id,
                expected_revision=target.revision,
                status="active",
                next_turn_sequence=target.next_turn_sequence,
                now=now,
                archived_at=None,
            )
            if reopened is None:
                raise ApplicationStateConflictError("archived conversation changed while reopening")
            new_pointer = repo.update_world_state(
                conn,
                world_id=world_id,
                active_conversation_id=target.conversation_id,
                pointer_revision=pointer.revision + 1,
                now=now,
            )
            return repo.insert_command_receipt(
                conn,
                world_id=world_id,
                command_id=command.command_id,
                command_kind="reopen",
                request_fingerprint=request_fingerprint(command),
                expected_pointer_revision=command.expected_pointer_revision,
                expected_active_conversation_id=command.expected_active_conversation_id,
                conversation_id=command.conversation_id,
                result_active_conversation_id=new_pointer.active_conversation_id,
                result_pointer_revision=new_pointer.revision,
                recorded_at=now,
            )

    def set_conversation_trash(
        self, command: ConversationTrashCommand, *, restore: bool, authorize_write=None,
    ) -> ConversationCommandReceipt:
        """Reversible lifecycle using the existing World command/pointer owner."""
        command = ConversationTrashCommand.model_validate_json(command.model_dump_json())
        world_id = _world_id(command.world_id)
        kind = "restore" if restore else "trash"
        now = _now()
        with self._transaction(_ready_dsn()) as conn:
            pointer = _lock_pointer(conn, world_id)
            if repo.get_command_retirement(conn, world_id, command.command_id) is not None:
                raise ApplicationStateConflictError("command ID is retired")
            replay = _receipt_replay(conn, command, command_kind=kind)
            if replay is not None:
                if authorize_write is not None:
                    authorize_write()
                return replay
            _expect_pointer(command, pointer)
            target = repo.lock_conversation(conn, world_id, command.conversation_id)
            if target is None:
                raise ApplicationStateNotFoundError("conversation not found in verified World")
            if (restore and target.status != "trashed") or (not restore and target.status == "trashed"):
                raise ApplicationStateConflictError("conversation lifecycle changed; refresh before retrying")
            if (target.status == "active") != (pointer.active_conversation_id == target.conversation_id):
                raise ApplicationStateIntegrityError("conversation status differs from its World pointer")
            if not restore and repo.conversation_has_live_reply(
                conn, world_id=world_id, conversation_id=target.conversation_id,
            ):
                raise ApplicationStateConflictError("This conversation has a reply in progress.")
            if repo.world_has_pending_build_insertion(conn, world_id=world_id):
                raise ApplicationStateConflictError("Finish the current Build insertion before changing conversation history.")
            if authorize_write is not None:
                authorize_write()
            changed = repo.update_conversation_state(
                conn, world_id=world_id, conversation_id=target.conversation_id,
                expected_revision=target.revision, status="archived" if restore else "trashed",
                next_turn_sequence=target.next_turn_sequence, now=now, archived_at=target.archived_at or now,
            )
            if changed is None:
                raise ApplicationStateConflictError("conversation changed during lifecycle update")
            new_pointer = repo.update_world_state(
                conn, world_id=world_id,
                active_conversation_id=None if pointer.active_conversation_id == target.conversation_id else pointer.active_conversation_id,
                pointer_revision=pointer.revision + 1, now=now,
            )
            return repo.insert_command_receipt(
                conn, world_id=world_id, command_id=command.command_id, command_kind=kind,
                request_fingerprint=request_fingerprint(command),
                expected_pointer_revision=command.expected_pointer_revision,
                expected_active_conversation_id=command.expected_active_conversation_id,
                conversation_id=target.conversation_id,
                result_active_conversation_id=new_pointer.active_conversation_id,
                result_pointer_revision=new_pointer.revision, recorded_at=now,
            )

    def delete_conversation(
        self, command: ConversationDeleteCommand, *, authorize_write=None,
    ) -> ConversationCommandReceipt:
        """Erase the conversation and record the exact replay in one transaction."""
        command = ConversationDeleteCommand.model_validate_json(command.model_dump_json())
        world_id = _world_id(command.world_id)
        if world_id.startswith("guest-"):
            raise ApplicationStateValidationError("Guest conversation data expires with its session.")
        now = _now()
        with self._transaction(_ready_dsn()) as conn:
            pointer = _lock_pointer(conn, world_id)
            if repo.get_command_retirement(conn, world_id, command.command_id) is not None:
                raise ApplicationStateConflictError("command ID is retired")
            replay = _receipt_replay(conn, command, command_kind="delete")
            if replay is not None:
                if authorize_write is not None:
                    authorize_write()
                return replay
            _expect_pointer(command, pointer)
            target = repo.lock_conversation(conn, world_id, command.conversation_id)
            if target is None:
                raise ApplicationStateNotFoundError("conversation not found in verified World")
            is_current = pointer.active_conversation_id == target.conversation_id
            if (target.status == "active") != is_current:
                raise ApplicationStateIntegrityError("conversation status differs from its World pointer")
            if repo.world_has_pending_build_insertion(conn, world_id=world_id):
                raise ApplicationStateConflictError("Finish the current Build insertion before changing conversation history.")
            if authorize_write is not None:
                authorize_write()
            if target.status != "trashed":
                # The database erasure trigger admits only trashed rows. Mark the
                # row inside this transaction so it never appears in Trash.
                marked = repo.update_conversation_state(
                    conn, world_id=world_id, conversation_id=target.conversation_id,
                    expected_revision=target.revision, status="trashed",
                    next_turn_sequence=target.next_turn_sequence, now=now, archived_at=target.archived_at or now,
                )
                if marked is None:
                    raise ApplicationStateConflictError("Conversation changed during permanent deletion.")
            new_pointer = repo.update_world_state(
                conn, world_id=world_id, active_conversation_id=None if is_current else pointer.active_conversation_id,
                pointer_revision=pointer.revision + 1, now=now,
            )
            repo.retire_abandoned_openings_for_erasure(conn, world_id, target.conversation_id)
            try:
                erased = conn.execute(
                    """DELETE FROM agent.conversation
                       WHERE world_id=%s AND conversation_id=%s AND status='trashed'""",
                    (world_id, target.conversation_id),
                )
            except CheckViolation as exc:
                if exc.diag.constraint_name == "conversation_erasure_in_flight":
                    raise ApplicationStateConflictError("The conversation has a reply or save still in progress.") from exc
                raise
            if erased.rowcount != 1:
                raise ApplicationStateConflictError("Conversation changed during permanent deletion.")
            return repo.insert_command_receipt(
                conn, world_id=world_id, command_id=command.command_id, command_kind="delete",
                request_fingerprint=request_fingerprint(command),
                expected_pointer_revision=command.expected_pointer_revision,
                expected_active_conversation_id=command.expected_active_conversation_id,
                conversation_id=target.conversation_id,
                result_active_conversation_id=new_pointer.active_conversation_id,
                result_pointer_revision=new_pointer.revision, recorded_at=now,
            )

    def accept_turn(
        self, submission: TurnSubmission, *, build_retry_capability: BuildWriteCapability | None = None
    ) -> TurnReadModel:
        return self._accept_turn(submission, build_retry_capability=build_retry_capability)

    def accept_and_claim_fresh_world_turn(
        self, submission: TurnSubmission, *, lease_seconds: int,
        creative_origin: tuple[ConversationAdmission, Scope] | None = None,
    ) -> TurnReadModel | FreshWorldTurnClaim:
        """Claim only the World opening inserted by this transaction."""
        _validate_turn_claim_lease(lease_seconds)
        return self._accept_turn(submission, fresh_world_lease_seconds=lease_seconds, creative_origin=creative_origin)

    def _accept_turn(
        self, submission: TurnSubmission, *,
        build_retry_capability: BuildWriteCapability | None = None,
        fresh_world_lease_seconds: int | None = None,
        creative_origin: tuple[ConversationAdmission, Scope] | None = None,
    ) -> TurnReadModel | FreshWorldTurnClaim:
        if self.continuation is not None:
            raise ApplicationStateConflictError("Continuation cannot create a turn")
        # StrictModel/model_copy is mutable. Re-run the submission owner before
        # fingerprints, idempotent replay or any database mutation. JSON mode
        # also checks copied dictionary fields through their actual wire codecs.
        try:
            submission = TurnSubmission.model_validate_json(submission.model_dump_json(by_alias=True))
        except (ValueError, TypeError, AttributeError) as exc:
            raise ApplicationStateValidationError(str(exc)) from exc
        world_id = _world_id(submission.world_id)
        if submission.provenance.world_id != world_id:
            raise ApplicationStateValidationError("turn provenance must match verified World")
        submitted_intent = submission.submitted_intent_v1
        submitted_intent_v2 = submission.submitted_intent_v2
        if submitted_intent is not None and (
            submitted_intent.world_id != world_id
            or submitted_intent.message != submission.user_text
        ):
            raise ApplicationStateValidationError(
                "submitted intent World/message must match the turn"
            )
        if fresh_world_lease_seconds is not None:
            from .native_context import NativePlayWorldPendingV1
            from .native_execution import NativeWorldActionV1, SurfaceNativeExecutionV1

            execution = submission.graph_context_execution
            if (type(execution) is not SurfaceNativeExecutionV1
                    or type(execution.policy.action) is not NativeWorldActionV1
                    or type(getattr(submission.graph_context_receipt, "native_query", None)) is not NativePlayWorldPendingV1
                    or execution.events or submission.play_context_receipt is not None
                    or submission.provenance.direct_graph_write):
                raise ApplicationStateValidationError("A fresh World discussion opening is required")
        now = _now()
        fingerprint = request_fingerprint(submission)
        stable_fingerprint = turn_idempotency_fingerprint(
            world_id, submission.user_text, submission.provenance,
            submission.play_context_receipt,
        )
        submitted_intent_fingerprint = (
            None if submitted_intent is None else submitted_turn_intent_fingerprint_v1(submitted_intent)
        )
        submitted_intent_fingerprint_v2 = (
            None
            if submitted_intent_v2 is None
            else submitted_turn_intent_fingerprint_v2(submitted_intent_v2)
        )

        def matching_receipt(conn, existing) -> TurnReadModel:
            (
                turn,
                _old_request_fingerprint,
                _old_idempotency_fingerprint,
                old_submitted_intent_fingerprint,
                old_submitted_intent_fingerprint_v2,
            ) = existing
            if isinstance(turn, MixedCompletedTurnV1):
                turn_meta = turn.envelope
                projection = turn.base_projection
                if projection.kind == "approved":
                    graph_receipt = projection.turn.graph_context_receipt
                    graph_execution = projection.turn.graph_context_execution
                elif projection.kind == "unclaimed":
                    graph_receipt = projection.graph_context_receipt
                    graph_execution = projection.graph_context_execution
                else:
                    graph_receipt = None
                    graph_execution = None
            else:
                turn_meta = turn
                graph_receipt = turn.graph_context_receipt
                graph_execution = turn.graph_context_execution
            _expect_replayed_turn_baseline(conn, turn_meta.turn_id, submission.conversation_baseline)
            if (
                turn_meta.play_context_receipt is not None
                and turn_meta.play_context_receipt != submission.play_context_receipt
            ):
                raise ApplicationStateConflictError(
                    "turn idempotency key was already used with a different Play context receipt"
                )
            if (
                old_submitted_intent_fingerprint is None
                and old_submitted_intent_fingerprint_v2 is None
            ):
                raise ApplicationStateConflictError(
                    "legacy-receipt-unverifiable: the stored turn has no submitted-intent fingerprint"
                )
            if submitted_intent_fingerprint is None and submitted_intent_fingerprint_v2 is None:
                raise ApplicationStateConflictError(
                    "turn idempotency key requires its submitted-intent fingerprint"
                )
            if submitted_intent_fingerprint is not None and (
                old_submitted_intent_fingerprint != submitted_intent_fingerprint
                or old_submitted_intent_fingerprint_v2 is not None
            ):
                raise ApplicationStateConflictError(
                    "turn idempotency key was already used with different submitted intent"
                )
            if submitted_intent_fingerprint_v2 is not None and (
                old_submitted_intent_fingerprint_v2 != submitted_intent_fingerprint_v2
                or old_submitted_intent_fingerprint is not None
                or graph_receipt != submission.graph_context_receipt
                or (
                    (graph_execution is None)
                    != (submission.graph_context_execution is None)
                )
                or (
                    graph_execution is not None
                    and submission.graph_context_execution is not None
                    and (
                        graph_execution.context_receipt_sha256
                        != submission.graph_context_execution.context_receipt_sha256
                        or graph_execution.policy
                        != submission.graph_context_execution.policy
                    )
                )
            ):
                raise ApplicationStateConflictError(
                    "turn idempotency key was already used with different submitted intent or Graph receipt"
                )
            return turn

        with self._transaction() as conn:
            assert_connection_at_head(conn)
            from .work_plan import validate_bound_intent
            validate_bound_intent(conn, world_id, submitted_intent_v2, submission.idempotency_key)
            # Read the receipt before touching mutable pointer/CAS state. The
            # second read under the World pointer lock closes a concurrent
            # first-delivery race before any conversation revision advances.
            existing = repo.get_turn_by_world_key(
                conn, world_id, submission.idempotency_key
            )
            if existing is not None:
                return matching_receipt(conn, existing)
            if submitted_intent_fingerprint is None and submitted_intent_fingerprint_v2 is None:
                raise ApplicationStateValidationError(
                    "submitted intent v1 is required for ordinary turn acceptance"
                )
            play_receipt = submission.play_context_receipt
            if isinstance(play_receipt, PlayRunTurnContextReceiptV2):
                # Acquire the Run lock before the conversation/pointer locks,
                # matching Trash's lock order. Existing receipts above remain
                # replayable after Trash; only new admissions are refused.
                if isinstance(submitted_intent_v2, PlayGraphIntentV1) or (
                        submitted_intent is not None and submitted_intent.schema_ == "dmb_play_rules_intent_v1"):
                    from .play_graph_persistence import lock_and_validate_native_play_basis
                    lock_and_validate_native_play_basis(conn, play_receipt)
                else:
                    run = conn.execute(
                        "SELECT world_id,lifecycle_status FROM play.run WHERE run_id=%s FOR UPDATE",
                        (play_receipt.run_id,),
                    ).fetchone()
                    if run is None or run[0] != world_id:
                        raise ApplicationStateNotFoundError("Play session is unavailable in this World")
                    if run[1] != "active":
                        raise ApplicationStateConflictError("Play session is in Trash")
            pointer = _lock_pointer(conn, world_id)
            existing = repo.get_turn_by_world_key(
                conn, world_id, submission.idempotency_key
            )
            if existing is not None:
                return matching_receipt(conn, existing)
            _expect_turn_baseline(conn, pointer, submission)
            if pointer.active_conversation_id != submission.conversation_id:
                raise ApplicationStateConflictError("conversation is no longer active in this World")
            if self._authorize_new_turn is not None:
                self._authorize_new_turn(conn, world_id, submission)
            from .native_execution import uses_build_source_observation
            if uses_build_source_observation(submission.graph_context_execution):
                from .build_source_free import validate_pending_conversation_pointer
                try:
                    validate_pending_conversation_pointer(submission.graph_context_receipt, pointer)
                except ValueError as exc:
                    raise ApplicationStateConflictError(str(exc)) from exc
            conversation = repo.lock_conversation(conn, world_id, submission.conversation_id)
            if conversation is None:
                raise ApplicationStateNotFoundError("conversation not found in verified World")
            if conversation.status != "active":
                raise ApplicationStateConflictError("conversation is archived")
            if isinstance(submitted_intent_v2, BuildGraphIntentV1) and submitted_intent_v2.clarification_choice:
                from .build_clarification_choice import validate_choice
                validate_choice(conn, submission, pointer, submitted_intent_v2)
            from .retry import validate_predecessor, retain_edge
            retry_parent = validate_predecessor(conn, submission, build_retry_capability)
            advanced = repo.advance_conversation_for_turn(
                conn,
                world_id=world_id,
                conversation_id=conversation.conversation_id,
                expected_revision=submission.expected_conversation_revision,
                now=now,
            )
            if advanced is None:
                raise ApplicationStateConflictError("conversation revision mismatch")
            _, sequence = advanced
            admitted = repo.insert_turn(
                conn,
                turn_id=uuid4(),
                request_fingerprint=fingerprint,
                idempotency_fingerprint=stable_fingerprint,
                submitted_intent_fingerprint_v1=submitted_intent_fingerprint,
                submitted_intent_fingerprint_v2=submitted_intent_fingerprint_v2,
                submission=submission,
                sequence=sequence,
                now=now,
                reuse_native_submission=self._authorize_new_turn is None,
            )
            if creative_origin is not None:
                from .creative_store import _pin_origin
                _pin_origin(conn, *creative_origin, admitted.turn_id)
            from .work_plan import retain_bound_intent
            retain_bound_intent(conn, admitted, submitted_intent_v2)
            retain_edge(conn, admitted, retry_parent)
            if fresh_world_lease_seconds is None:
                return admitted

            # The insert owns the row lock. This turn cannot have a recorded successor.
            claimed = repo.claim_turn(
                conn, world_id=world_id, turn_id=admitted.turn_id,
                expected_revision=admitted.revision, lease_seconds=fresh_world_lease_seconds,
                locked_turn=admitted,
            )
            if claimed is None:
                raise ApplicationStateConflictError("Fresh World turn could not be claimed")
            view, checkpoint = self._retain_shared_opening_claim(conn, admitted, claimed)
            if checkpoint is None:
                raise ApplicationStateIntegrityError("Fresh World claim requires an opening checkpoint")
            return FreshWorldTurnClaim(TurnClaimReceipt(disposition="claimed", turn=view), checkpoint)

    def reconcile_turn(
        self,
        world_id: str,
        idempotency_key: UUID,
        submitted_intent: SubmittedTurnIntentV1 | GovernedTurnIntent,
        *,
        conversation_baseline: ConversationBaseline | None = None,
    ) -> TurnReadModel | None:
        """Find an exact World receipt before resolving mutable current context.

        A legacy receipt has no lossless submitted-intent identity and therefore
        fails closed. A missing receipt remains a normal new-turn path.
        """
        world_id = _world_id(world_id)
        if submitted_intent.world_id != world_id:
            raise ApplicationStateValidationError(
                "submitted intent World does not match verified World"
            )
        with self._transaction(check_schema=True) as conn:
            existing = repo.get_turn_by_world_key(conn, world_id, idempotency_key)
            if self.continuation is not None:
                self.continuation.verify(conn, existing[0] if existing else None)
            if existing is None:
                return None
            turn, _request_hash, _idempotency_hash, stored_digest, stored_digest_v2 = existing
            turn_meta = turn.envelope if isinstance(turn, MixedCompletedTurnV1) else turn
            _expect_replayed_turn_baseline(conn, turn_meta.turn_id, conversation_baseline)
            if self.continuation is not None:
                submitted_intent = self.continuation.frozen_intent(turn, submitted_intent, conn=conn)
        from .types import WorldQuestionIntentV1

        if (stored_digest and not stored_digest_v2 and type(submitted_intent) is WorldQuestionIntentV1
                and submitted_intent.surface_id == "index" and submitted_intent.authored_references is None
                and submitted_intent.origin_work is None and submitted_intent.pending_scene is None
                and submitted_intent.working_text is None):
            # Rebuild only the caller identity on an existing pre-transfer receipt.
            # Index direct Graph writes journaled a graphless request.
            fields = submitted_intent.model_dump(by_alias=True, exclude={"schema_"})
            if turn_meta.provenance.direct_graph_write:
                fields["graph_request"] = {"mode": "none"}
            submitted_intent = SubmittedTurnIntentV1.model_validate(fields)
        if (stored_digest and not stored_digest_v2 and isinstance(turn, Turn)
                and turn.provenance.direct_graph_write and type(submitted_intent) is SubmittedTurnIntentV1
                and submitted_intent.surface_id in ("build", "plan")
                and submitted_intent.graph_request.mode != "none"):
            # Classic direct writes discarded Graph context before fingerprinting.
            # Recover that shape only against a journaled write in this World.
            from .types import SubmittedGraphRequestIntentV1
            submitted_intent = submitted_intent.model_copy(update={
                "graph_request": SubmittedGraphRequestIntentV1(mode="none"), "graph_selection": None,
            })
        if (stored_digest and not stored_digest_v2 and isinstance(turn, Turn)
                and turn.provenance.direct_graph_write and isinstance(submitted_intent, GovernedTurnIntent)
                and submitted_intent.surface_id in ("build", "plan")):
            # Pre-transfer Graph turns stored just this v1 intent. Reconstruct
            # its exact fingerprint only for an existing journaled turn.
            from .types import SubmittedGraphRequestIntentV1
            submitted_intent = SubmittedTurnIntentV1(
                world_id=world_id, client_thread_id=submitted_intent.client_thread_id,
                message=submitted_intent.message, surface_id=submitted_intent.surface_id,
                surface_instance_id=submitted_intent.surface_instance_id,
                client_work_state=submitted_intent.client_work_state, primary_work=submitted_intent.primary_work,
                playable_target=submitted_intent.playable_target, graph_selection=None,
                graph_request=SubmittedGraphRequestIntentV1(mode="none"),
            )
        if isinstance(submitted_intent, GovernedTurnIntent):
            digest_v1 = None
            digest_v2 = submitted_turn_intent_fingerprint_v2(submitted_intent)
        else:
            digest_v1 = submitted_turn_intent_fingerprint_v1(submitted_intent)
            digest_v2 = None
        if stored_digest is None and stored_digest_v2 is None:
            raise ApplicationStateConflictError(
                "legacy-receipt-unverifiable: the stored turn has no submitted-intent fingerprint"
            )
        if (
            (digest_v1 is not None and stored_digest != digest_v1)
            or (digest_v2 is not None and stored_digest_v2 != digest_v2)
            or (digest_v1 is not None and stored_digest_v2 is not None)
            or (digest_v2 is not None and stored_digest is not None)
        ):
            raise ApplicationStateConflictError(
                "turn idempotency key was already used with different submitted intent"
            )
        return turn

    def admit_lore_save_followup(self, *, world_id, **request):
        from .lore_page_confirmation import admit_lore_save_followup

        return admit_lore_save_followup(_ready_dsn(), world_id=_world_id(world_id), **request)

    def resolve_lore_save_followup(self, *, world_id, conversation_id, current_turn_id):
        from .lore_page_confirmation import resolve_lore_save_followup

        return resolve_lore_save_followup(
            _ready_dsn(), world_id=_world_id(world_id), conversation_id=conversation_id,
            current_turn_id=current_turn_id,
        )

    def prepare_lore_save_review(self, *, world_id, principal_subject, confirmation):
        from .lore_page_confirmation import prepare_lore_save_review

        prepare_lore_save_review(_ready_dsn(), world_id=_world_id(world_id),
            principal_subject=principal_subject, confirmation=confirmation)

    def confirm_lore_page(self, *, world_id, principal_subject, confirmation, verify_source):
        from .lore_page_confirmation import confirm_lore_page

        return confirm_lore_page(
            _ready_dsn(), world_id=_world_id(world_id), principal_subject=principal_subject,
            confirmation=confirmation, verify_source=verify_source,
        )

    def effect_owner(self, world_id, turn_id):
        from .conversation_objective import effect_owner
        with self._transaction(_ready_dsn(), read_only=True) as conn:
            return effect_owner(conn, _world_id(world_id), turn_id)

    def inspect_turn(self, *, world_id: str, turn_id: UUID) -> TurnReadModel:
        """Load one historical turn in its verified World; no pointer/head lookup."""
        world_id = _world_id(world_id)
        with self._transaction(_ready_dsn()) as conn:
            turn = repo.get_turn(conn, world_id, turn_id)
            if turn is None:
                raise ApplicationStateNotFoundError("turn not found in verified World")
            return turn

    def begin_rules_execution(self, scope: RulesScopeV1, *, expected_turn_revision: int,
                              adopt_existing_execution_id: bool = False) -> RulesLedgerRecordV1:
        """Internal parent port; caller already admitted current operator/World."""
        from .rules_authority_store import open_execution_locked
        with self._transaction(check_schema=True) as conn:
            record = open_execution_locked(conn, scope, expected_turn_revision=expected_turn_revision,
                adopt_existing_execution_id=adopt_existing_execution_id)
        return record

    def begin_pending_rules_execution(self, scope: RulesScopeV1, *, expected_turn_revision: int,
                                      authorize_current_access, checkpoint_handoff=None) -> RulesLedgerRecordV1:
        """Adopt only this pending attempt's frozen Rules scope under its live owner."""
        from .rules_authority_store import open_execution_locked
        from .build_pending_app_coverage import pending_writer_access_pages
        from .native_execution import NativeBuildSourceSettledV1
        from .build_intentional_response import is_anchored_discussion
        from .native_corpus import prior_conversation_work
        from .types import BuildPriorBodyEvidenceAdmittedV3, RelatedPageRead
        from .build_source_free import current_page_only
        if (not callable(authorize_current_access) or type(expected_turn_revision) is not int
                or expected_turn_revision < 1 or type(scope.product_attempt) is not int or scope.product_attempt < 1):
            raise ApplicationStateValidationError('Pending Rules requires exact revision/attempt and current App access')
        guarded_prefix = _take_pending_checkpoint(checkpoint_handoff, authorize_current_access,
            scope.world_id, scope.conversation_id, scope.turn_id, expected_turn_revision, scope.product_attempt,
            final_event_types=(NativeBuildSourceSettledV1, BuildPriorBodyEvidenceAdmittedV3, RelatedPageRead))
        if guarded_prefix is not None:
            events = guarded_prefix[0].graph_context_execution.events
            if type(events[-1]) is RelatedPageRead and not current_page_only(events):
                guarded_prefix = None
        if (guarded_prefix is not None
                and type(guarded_prefix[0].graph_context_execution.events[-1]) is BuildPriorBodyEvidenceAdmittedV3
                and not is_anchored_discussion(prior_conversation_work(
                    guarded_prefix[0].graph_context_execution.events, allow_discussion=True))):
            guarded_prefix = None
        with _execution_append_transaction(lambda _name: nullcontext()) as conn:
            turn = self._pending_source_turn_locked(conn, scope.world_id, scope.conversation_id, scope.turn_id,
                expected_revision=expected_turn_revision, expected_attempt=scope.product_attempt,
                guarded_prefix=guarded_prefix)
            pages = pending_writer_access_pages(turn)
            if authorize_current_access(conn, turn, pages) is not True:
                raise ApplicationStateConflictError('Current App access does not authorize pending Rules')
            record = open_execution_locked(conn, scope, expected_turn_revision=expected_turn_revision,
                adopt_existing_execution_id=True)
            if authorize_current_access(conn, turn, pages) is not True:
                raise ApplicationStateConflictError('Current App access changed during pending Rules recovery')
            if guarded_prefix is not None:
                checkpoint = repo.capture_retrieval_checkpoint_after_rules_open(conn, turn, guarded_prefix[1], record)
            if turn.claim_expires_at <= repo.database_clock(conn):
                raise ApplicationStateConflictError('Pending Rules claim expired during recovery')
        if guarded_prefix is not None:
            checkpoint_handoff.committed = turn, checkpoint
        return record

    def authorize_rules_lookup(self, scope: RulesScopeV1, *, expected_turn_revision: int,
                               expected_ledger_revision: int, event: RulesToolAuthorizedV1) -> RulesLedgerRecordV1:
        """Commit exact call authority before the parent starts a local read."""
        from .rules_authority_events import RulesToolAuthorizedV1
        from .rules_authority_store import append_lookup_event_locked
        if not isinstance(event, RulesToolAuthorizedV1):
            raise ApplicationStateValidationError("Rules lookup requires a tool authorization")
        with self._transaction(_ready_dsn()) as conn:
            record, _ = append_lookup_event_locked(conn, scope,
                expected_turn_revision=expected_turn_revision,
                expected_ledger_revision=expected_ledger_revision, event=event)
        return record

    def authorize_plan_jev_rules_lookup(self, scope: RulesScopeV1, *, expected_turn_revision: int,
            expected_ledger_revision: int, event, parent_request_json: str) -> RulesLedgerRecordV1:
        from .rules_authority_events import RulesPlanJevToolAuthorizedV1
        from .rules_authority_store import append_lookup_event_locked
        if not isinstance(event, RulesPlanJevToolAuthorizedV1):
            raise ApplicationStateValidationError("Plan Jev Rules lookup requires its typed decision operation")
        with self._transaction(_ready_dsn()) as conn:
            record, _ = append_lookup_event_locked(conn, scope,
                expected_turn_revision=expected_turn_revision, expected_ledger_revision=expected_ledger_revision,
                event=event, plan_jev_parent_request_json=parent_request_json)
        return record

    def execute_rules_lookup(self, scope: RulesScopeV1, *, expected_turn_revision: int,
                             call_id: str, local_reader: RulesLocalReader) -> RulesLookupDeliveryV1:
        """Serialize/reload/read/seal; return source bytes only after commit.

        local_reader is an internal bounded local-source adapter, never model or
        HTTP input. It must not dispatch inference/network work under this lock.
        """
        from .rules_authority_runtime import execute_local_lookup_locked
        with self._transaction(_ready_dsn()) as conn:
            delivery = execute_local_lookup_locked(conn, scope,
                expected_turn_revision=expected_turn_revision, call_id=call_id,
                local_reader=local_reader)
        return delivery

    def append_rules_provider_event(self, scope: RulesScopeV1, *, expected_turn_revision: int,
                                    expected_ledger_revision: int,
                                    event: RulesProviderAuthorizedV1 | RulesProviderIncludedV1 | RulesProviderOutcomeV1,
                                    prepared_request_json: str | None = None) -> RulesLedgerRecordV1:
        """Internal exact-input/lifecycle append; no dispatch permission on failure."""
        from .rules_authority_store import append_provider_event_locked
        with self._transaction(check_schema=True) as conn:
            record, _ = append_provider_event_locked(conn, scope,
                expected_turn_revision=expected_turn_revision,
                expected_ledger_revision=expected_ledger_revision, event=event,
                prepared_request_json=prepared_request_json)
        return record

    def inspect_rules_passage(
        self, request: RulesHistoricalPassageRequestV1
    ) -> RulesHistoricalPassageV1:
        """Caller verifies current World/operator admission; inspect one cited capsule."""
        from .rules_authority_passages import read_historical_rules_passage

        if _world_id(request.world_id) != request.world_id:
            raise ApplicationStateValidationError(
                "Rules passage World must be canonical"
            )
        with self._transaction(_ready_dsn()) as conn:
            return read_historical_rules_passage(conn, request)

    def source_name_labels(self, world_id: str, conversation_id: UUID, turn_ids: list[UUID]) -> list[dict]:
        """Frozen display-only source labels for one already selected history page."""
        from .source_display import read_source_names
        world_id = _world_id(world_id)
        with self._transaction(_ready_dsn()) as conn:
            return read_source_names(conn, world_id, conversation_id, turn_ids)

    def list_turns(
        self,
        world_id: str,
        conversation_id: UUID,
        *,
        limit: int = 50,
        before_sequence: int | None = None,
        opening: bool = False,
    ) -> list[TurnReadModel]:
        turns, _ = self.list_turn_page(
            world_id, conversation_id, limit=limit, before_sequence=before_sequence,
            lookahead=False, opening=opening,
        )
        return turns

    def opening_context(self, world_id: str, conversation_id: UUID, *, before_sequence=None, statement_authorizer=None):
        from .dialogue_projection import dialogue_messages
        from .statement_access import DialogueAccess
        from .offer_lineage import WORLD_HISTORY_LIMIT
        world_id = _world_id(world_id)
        _validate_turn_page(WORLD_HISTORY_LIMIT, before_sequence)
        access = DialogueAccess()
        with self._transaction(check_schema=True) as conn:
            pairs, objective, prior = repo.opening_pairs(
                conn, world_id, conversation_id, before_sequence=before_sequence, access=access,
            )
        return list(dialogue_messages(access.visible_pairs(pairs, statement_authorizer))), objective, prior

    def list_build_dialogue(self, world_id: str, conversation_id: UUID, *, with_objective=False,
                            prose_retry_id=None, statement_authorizer=None):
        """Six recent slots plus cited answers for visible offers."""
        from .statement_access import DialogueAccess

        access = DialogueAccess()
        world_id = _world_id(world_id)
        with self._transaction(check_schema=True) as conn:
            result = repo.list_build_dialogue(
                conn, world_id, conversation_id, with_objective=with_objective,
                prose_retry_id=prose_retry_id, access=access, require_conversation=True,
            )
        if with_objective:
            return access.visible_pairs(result[0], statement_authorizer), result[1]
        return access.visible_pairs(result, statement_authorizer)

    def list_turn_page(
        self,
        world_id: str,
        conversation_id: UUID,
        *,
        limit: int,
        before_sequence: int | None,
        lookahead: bool = True,
        opening: bool = False,
        connection=None,
    ) -> tuple[list[TurnReadModel], bool]:
        world_id = _world_id(world_id)
        _validate_turn_page(limit, before_sequence)
        if connection is None:
            with self._transaction(check_schema=True) as conn:
                return self.list_turn_page(
                    world_id, conversation_id, limit=limit,
                    before_sequence=before_sequence, lookahead=lookahead, opening=opening,
                    connection=conn,
                )
        turns, more = repo.list_turn_page(
            connection,
            world_id,
            conversation_id,
            limit=limit,
            before_sequence=before_sequence,
            lookahead=lookahead, opening=opening,
        )
        # Each returned turn has a composite foreign key to this conversation
        # and World. Only an empty page needs to distinguish absent from empty.
        if not turns and repo.get_conversation(connection, world_id, conversation_id) is None:
            raise ApplicationStateNotFoundError("conversation not found in verified World")
        return turns, more

    def retained_graph_navigation(self, *, world_id, conversation_id, authority, previous_turns):
        """Read a metadata projection of the caller's one canonical history page."""
        from .retained_graph_navigation import from_history
        world_id = _world_id(world_id)
        if world_id != authority.managed_world_id:
            raise ApplicationStateValidationError('Navigation authority belongs to another World')
        with self._transaction(_ready_dsn()) as conn:
            return from_history(conn, world_id=world_id, conversation_id=conversation_id,
                authority=authority, previous_turns=previous_turns)

    def list_completed_plan_ask_context(
        self,
        verified_world_id: str,
        basis: PlanAskContextBasis,
        *,
        limit: int = 6,
    ) -> list[CompletedPlanAskPair]:
        """Read the newest eligible completed Ask pairs for an exact Plan basis."""

        world_id = _world_id(verified_world_id)
        if world_id != basis.world_id:
            raise ApplicationStateValidationError(
                "Plan Ask basis World must match the verified World"
            )
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 6:
            raise ApplicationStateValidationError(
                "Plan Ask context limit must be between 1 and 6"
            )
        dsn = _ready_dsn()
        with self._transaction(dsn) as conn:
            return repo.list_completed_plan_ask_context(
                conn, world_id, basis, limit=limit
            )

    def begin_turn(self, world_id: str, conversation_id: UUID, turn_id: UUID, *, expected_revision: int) -> Turn:
        receipt = self.claim_turn(
            world_id,
            conversation_id,
            turn_id,
            expected_revision=expected_revision,
        )
        if receipt.disposition != "claimed":
            raise ApplicationStateConflictError(
                "turn claim is already pending or the turn is complete"
            )
        return receipt.turn

    def claim_build_with_draft(self, world_id, conversation_id, turn_id, *,
                               expected_revision, lease_seconds, draft, accepted_view=None, checkpoint_handoff=None):
        """Commit the claimed attempt, its trace origin and exact working draft together."""
        from .build_draft_context import BuildDraftContextRecordV1, native_build_action
        from .native_context import is_semantic_build_input
        from .types import BuildDraftContextCapturedV1

        capture = None
        checkpoint = None

        def start_capture(conn, claimed):
            nonlocal capture, checkpoint
            execution = claimed.graph_context_execution
            if (execution is None or native_build_action(execution) is None
                    or not is_semantic_build_input(claimed.graph_context_receipt)
                    or execution.events):
                raise ApplicationStateValidationError("Atomic draft capture requires fresh ordinary Build admission")
            trace = begin_context_trace_locked(
                conn, world_id=claimed.world_id, conversation_id=claimed.conversation_id,
                turn_id=claimed.turn_id, expected_revision=claimed.revision, attempt=claimed.attempt,
                trace_id=uuid4(), started_at=datetime.now(UTC),
            )
            record = BuildDraftContextRecordV1(
                record_id=uuid4(), turn_id=claimed.turn_id, conversation_id=claimed.conversation_id,
                attempt=claimed.attempt, submitted_intent_fingerprint=claimed.submitted_intent_fingerprint_v2,
                expected_pointer_revision=draft.expected_pointer_revision, snapshot=draft.snapshot,
            )
            if draft.conversation_id != claimed.conversation_id:
                raise ApplicationStateValidationError("Working draft belongs to a different conversation")
            event = BuildDraftContextCapturedV1(
                event_id=uuid4(), sequence=0, kind="build_draft_context_captured_v1", record=record,
            )
            updated, fresh = self._append_graph_execution_event(
                claimed.world_id, claimed.conversation_id, claimed.turn_id,
                expected_revision=claimed.revision, expected_attempt=claimed.attempt,
                event=event, duplicate_key="event_id", _connection=conn, _claimed_draft_turn=claimed,
            )
            if not fresh:
                raise ApplicationStateConflictError("Working draft capture was already committed")
            capture = trace, record
            if type(checkpoint_handoff) is NativeCheckpointHandoff:
                updated, checkpoint = self._retain_shared_opening_claim(conn, accepted_view, updated)
            return updated

        claim = self._claim_turn(
            world_id, conversation_id, turn_id, expected_revision=expected_revision,
            lease_seconds=lease_seconds, after_claim=start_capture,
        )
        if checkpoint is not None:
            checkpoint_handoff.committed = checkpoint
        return claim, capture

    def claim_turn(self, world_id: str, conversation_id: UUID, turn_id: UUID, *,
                   expected_revision: int, lease_seconds: int = DEFAULT_TURN_CLAIM_LEASE_SECONDS
                   ) -> TurnClaimReceipt:
        return self._claim_turn(
            world_id, conversation_id, turn_id, expected_revision=expected_revision,
            lease_seconds=lease_seconds,
        )

    def claim_shared_opening(self, accepted, *, lease_seconds):
        """Keep the locked claim private and publish an independent admitted view."""
        checkpoint = None

        def retain(conn, claimed):
            nonlocal checkpoint
            view, checkpoint = self._retain_shared_opening_claim(conn, accepted, claimed)
            return view

        claim = self._claim_turn(accepted.world_id, accepted.conversation_id, accepted.turn_id,
            expected_revision=accepted.revision, lease_seconds=lease_seconds, after_claim=retain)
        return claim, checkpoint

    @staticmethod
    def _retain_shared_opening_claim(conn, accepted, claimed):
        from .native_plan_session import eligible_fresh_opening

        if not eligible_fresh_opening(claimed):
            return claimed, None
        view = accepted.model_copy(update={
            'attempt': claimed.attempt, 'status': claimed.status,
            'claim_expires_at': claimed.claim_expires_at,
        })
        view = _detach_retrieval_suffix(claimed, view)
        if view != claimed:
            raise ApplicationStateConflictError('Opening claim changed its accepted work')
        if claimed.graph_context_execution.events:
            # Draft capture may already have opened the checkpoint.
            repo._activate_plan_checkpoint(conn, claimed)
        else:
            # claim_turn settled any prior marker under this same root lock.
            repo._insert_plan_checkpoint(conn, claimed.turn_id, claimed.revision, claimed.attempt, 0)
        image = repo.capture_retrieval_checkpoint(conn, claimed)
        if image is None:
            raise ApplicationStateIntegrityError('Opening lost its committed checkpoint')
        return view, (claimed, image)

    def _claim_turn(
        self,
        world_id: str,
        conversation_id: UUID,
        turn_id: UUID,
        *,
        expected_revision: int,
        lease_seconds: int = DEFAULT_TURN_CLAIM_LEASE_SECONDS,
        after_claim=None,
    ) -> TurnClaimReceipt:
        world_id = _world_id(world_id)
        _validate_turn_claim_lease(lease_seconds)
        interrupted_after_dispatch = False
        interrupted_domain = "Graph"
        with self._transaction() as conn:
            assert_connection_at_head(conn)
            turn = repo.lock_turn(conn, world_id, turn_id)
            if isinstance(turn, MixedCompletedTurnV1):
                if turn.envelope.conversation_id != conversation_id:
                    raise ApplicationStateNotFoundError(
                        "turn not found in verified World conversation"
                    )
                return TurnClaimReceipt(disposition="completed", turn=turn)
            if turn is None or turn.conversation_id != conversation_id:
                raise ApplicationStateNotFoundError(
                    "turn not found in verified World conversation"
                )
            if turn.status == "completed":
                return TurnClaimReceipt(disposition="completed", turn=turn)
            from .retry import require_leaf
            require_leaf(conn, turn)
            expired_at = None
            if turn.status == "running":
                expired_at = repo.database_clock(conn)
                if turn.claim_expires_at is not None and turn.claim_expires_at > expired_at:
                    return TurnClaimReceipt(disposition="pending", turn=turn)
            if turn.revision != expected_revision:
                raise ApplicationStateConflictError(
                    "turn claim fence changed before it could be acquired"
                )
            from .native_plan_graph_producer import safe_reclaimable_graph_need_prefix
            from .native_writer import recoverable_writer_handoff
            from .writer_evidence_selection import safe_reclaimable_anchored_references

            resume_handoff = recoverable_writer_handoff(turn)
            resume_attempt = resume_handoff or safe_reclaimable_anchored_references(turn)
            if resume_attempt:
                trace = conn.execute(
                    "SELECT payload->>'capture_status', payload->>'closed_at' "
                    "FROM agent.turn_context_trace WHERE turn_id=%s AND attempt=%s FOR UPDATE",
                    (turn.turn_id, turn.attempt),
                ).fetchone()
                resume_attempt = trace == ('recording', None)
            resume_opening = False
            if self.continuation is not None:
                self.continuation.verify(conn, turn)
                from .native_plan_session import unstarted_opening

                resume_opening = unstarted_opening(turn)
                if not (resume_opening or resume_attempt or turn.provenance.direct_graph_write):
                    raise ApplicationStateConflictError("No verified checkpoint for this continuation")
            if (turn.graph_context_execution is not None and any(
                isinstance(event, ProviderAttemptAuthorizedEventV1)
                for event in turn.graph_context_execution.events
            ) and not (resume_attempt or safe_reclaimable_graph_need_prefix(turn))):
                if expired_at is not None:
                    execution = turn.graph_context_execution
                    auths = [
                        e
                        for e in execution.events
                        if isinstance(e, ProviderAttemptAuthorizedEventV1)
                    ]
                    latest = auths[-1]
                    outcomes = [
                        e
                        for e in execution.events
                        if isinstance(e, ProviderOutcomeEventV1)
                        and e.provider_attempt_id == latest.provider_attempt_id
                    ]
                    outcome_unknown = False
                    if not outcomes or outcomes[-1].outcome not in {
                        "response_received",
                        "known_not_sent",
                        "outcome_unknown",
                    }:
                        outcome_unknown = True
                        unknown = ProviderOutcomeEventV1(
                            event_id=uuid4(),
                            sequence=len(execution.events),
                            kind="provider_outcome",
                            provider_attempt_id=latest.provider_attempt_id,
                            outcome="outcome_unknown",
                        )
                        execution_type = type(execution)
                        # This is a wire projection: validate it in JSON mode,
                        # including frozen dataclasses and immutable tuple fields.
                        execution = execution_type.model_validate_json(json.dumps(
                            execution.model_dump(mode="json", by_alias=True)
                            | {"events": [e.model_dump(mode="json", by_alias=True)
                                          for e in [*execution.events, unknown]]}
                        ))
                    interrupted = repo.interrupt_expired_graph_execution(
                        conn,
                        world_id=world_id,
                        turn_id=turn_id,
                        expected_revision=expected_revision,
                        expected_attempt=turn.attempt,
                        execution=execution,
                        failure_code=(
                            "provider_outcome_unknown"
                            if outcome_unknown
                            else "provider_authorized_nonreclaimable"
                        ),
                    )
                    if interrupted is None:
                        raise ApplicationStateConflictError(
                            "expired Graph provider claim could not be fenced"
                        )
                    from .rules_authority_store import fail_execution_locked

                    fail_execution_locked(conn, turn)
                    interrupted_after_dispatch = True
                else:
                    raise ApplicationStateConflictError(
                        "Graph execution with a prior provider authorization cannot be reclaimed"
                    )
            if not interrupted_after_dispatch:
                from .rules_authority_store import (
                    load_turn_rules_locked,
                    fail_execution_locked,
                )
                from .rules_authority_events import (
                    RulesProviderAuthorizedV1,
                    RulesProviderOutcomeV1,
                )

                rules = load_turn_rules_locked(conn, turn)
                dispatches = (
                    [
                        event
                        for event in rules.execution.events
                        if isinstance(event, RulesProviderAuthorizedV1)
                    ]
                    if rules is not None
                    else []
                )
                unstarted_writer = False
                if resume_attempt and resume_handoff and dispatches:
                    from .revision_output import verified_reassessment
                    last = turn.graph_context_execution.events[-1]
                    outcomes = [e for e in rules.execution.events if isinstance(e, RulesProviderOutcomeV1)]
                    unstarted_writer = (
                        dispatches[-1].provider_attempt_id == getattr(last, "provider_attempt_id", None)
                        and not any(e.provider_attempt_id == dispatches[-1].provider_attempt_id for e in outcomes)
                        and ((len(dispatches) == 1 and not outcomes and getattr(last, "prior_empty_wording", None) is None)
                             or verified_reassessment(turn.graph_context_execution, rules.execution)))
                if dispatches and not unstarted_writer:
                    if turn.status != "running":
                        raise ApplicationStateConflictError(
                            "Rules execution with a prior provider authorization cannot be reclaimed"
                        )
                    latest = dispatches[-1]
                    outcomes = [
                        event
                        for event in rules.execution.events
                        if isinstance(event, RulesProviderOutcomeV1)
                        and event.provider_attempt_id == latest.provider_attempt_id
                    ]
                    unknown = not outcomes or outcomes[-1].status == "unknown"
                    fail_execution_locked(conn, turn)
                    interrupted = repo.interrupt_expired_rules_claim(
                        conn,
                        world_id=world_id,
                        turn_id=turn_id,
                        expected_revision=expected_revision,
                        expected_attempt=turn.attempt,
                        failure_code="rules_provider_outcome_unknown"
                        if unknown
                        else "rules_provider_authorized_nonreclaimable",
                    )
                    if interrupted is None:
                        raise ApplicationStateConflictError(
                            "expired Rules provider claim could not be fenced"
                        )
                    interrupted_after_dispatch = True
                    interrupted_domain = "Rules"
                elif rules is not None and rules.execution.state == "active" and not resume_attempt:
                    # A new product attempt must never inherit old source cache or
                    # pending output authority, even when nothing was dispatched.
                    fail_execution_locked(conn, turn)
            if not interrupted_after_dispatch:
                if turn.status not in {"accepted", "failed", "interrupted", "running"}:
                    raise ApplicationStateConflictError(
                        "turn is not eligible for a runtime claim"
                    )
                if not resume_attempt and expired_at is not None:
                    close_context_trace_locked(
                        conn,
                        world_id=world_id,
                        turn_id=turn_id,
                        attempt=turn.attempt,
                        status="interrupted",
                        closed_at=expired_at,
                    )
                claimed = repo.claim_turn(
                    conn,
                    world_id=world_id,
                    turn_id=turn_id,
                    expected_revision=expected_revision,
                    lease_seconds=lease_seconds,
                    locked_turn=turn,
                    **({'resume_attempt': True} if resume_attempt else {}),
                    **({'resume_opening': True} if resume_opening else {}),
                )
                if claimed is None:
                    raise ApplicationStateConflictError(
                        "turn claim expired or changed while it was being acquired"
                    )
                if after_claim is not None:
                    claimed = after_claim(conn, claimed)
                return TurnClaimReceipt(disposition="claimed", turn=claimed)
        if interrupted_after_dispatch:
            raise ApplicationStateConflictError(
                f"expired {interrupted_domain} provider claim was recorded as potentially sent and cannot be reclaimed"
            )

    def append_native_statement_events(self, world_id, conversation_id, turn_id, *,
                                       expected_revision, expected_attempt, events):
        """One native writer append under the existing claimed-turn attempt fence."""
        from .types import NativeStatementExecutionV1
        from .native_statement_answer import validate_record
        from .retry import require_leaf
        with self._transaction(_ready_dsn()) as conn:
            turn = _ordinary_mutation_turn(repo.lock_turn(conn, _world_id(world_id), turn_id), conversation_id)
            if (turn is None or turn.conversation_id != conversation_id or turn.status != "running"
                    or turn.revision != expected_revision or turn.attempt != expected_attempt
                    or turn.claim_expires_at is None or turn.claim_expires_at <= repo.database_clock(conn)):
                raise ApplicationStateConflictError("Native writer append is fenced by its current claimed attempt")
            require_leaf(conn, turn)
            if not isinstance(turn.graph_context_execution, NativeStatementExecutionV1):
                raise ApplicationStateValidationError("Native writer requires its own frozen execution")
            try:
                execution = NativeStatementExecutionV1.model_validate(
                    turn.graph_context_execution.model_dump(mode="python", by_alias=True) |
                    {"events": [*turn.graph_context_execution.events, *events]})
                validate_record(turn.graph_context_receipt, execution, turn.provenance)
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
            updated = repo.update_graph_execution(conn, world_id=world_id, turn_id=turn_id,
                expected_revision=expected_revision, execution=execution)
            if updated is None:
                raise ApplicationStateConflictError("Native writer claim expired during append")
            return updated, True

    def _lock_execution_append_turn(self, conn, world_id, turn_id):
        return repo.lock_turn(conn, world_id, turn_id)

    def _owns_native_writer_prefix(self, turn, anchored_reference_access):
        return False

    def _persist_execution_append(self, conn, *, world_id, turn_id, expected_revision, execution,
                                  locked_turn=None):
        """Reuse a locked Turn only while it remains private to admission."""
        from .native_execution import BuildPendingExecutionV1, NativeBuildActionV1, NativePlayActionV1, SurfaceNativeExecutionV1

        checkpoint_surface = (type(execution) is BuildPendingExecutionV1
            or (type(execution) is SurfaceNativeExecutionV1
                and type(execution.policy.action) in (NativeBuildActionV1, NativePlayActionV1)))
        if checkpoint_surface and conn.execute(
            "SELECT 1 FROM agent.plan_execution_checkpoint WHERE turn_id=%s", (turn_id,),
        ).fetchone() is not None:
            previous = locked_turn if locked_turn is not None else self._lock_execution_append_turn(conn, world_id, turn_id)
            if previous is None or (previous.world_id, previous.turn_id, previous.revision) != (
                    world_id, turn_id, expected_revision):
                return None
            return repo.append_retrieval_checkpoint(conn, previous, execution)
        return repo.update_graph_execution(conn, world_id=world_id, turn_id=turn_id,
            expected_revision=expected_revision, execution=execution)

    def _materialize_execution_source(self, materialize, conn, turn):
        return materialize(conn, turn)

    @storage_phase("execution_validation")
    def _bind_execution_append(self, context, execution):
        from .native_context import BuildPendingContextReceiptV1
        from .native_execution import BuildPendingExecutionV1, validate_context_binding
        if type(context) is BuildPendingContextReceiptV1 or type(execution) is BuildPendingExecutionV1:
            from .build_source_free import validate_pending_execution_binding
            return validate_pending_execution_binding(context, execution)
        return validate_context_binding(context, execution)

    def _authorize_plan_graph_need(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, authorization, prepared_request):
        """Admit one exact prepared Graph-need request under the live claim."""
        from .native_plan_graph_producer import validate_prepared_authorization
        world_id = _world_id(world_id)
        with _execution_append_transaction(lambda _name: nullcontext(),
                validate_transaction=self._validate_transaction) as conn:
            if self._authorize_transaction is not None:
                self._authorize_transaction(conn, read_only=False)
            turn = _ordinary_mutation_turn(self._lock_execution_append_turn(conn, world_id, turn_id), conversation_id)
            if turn is None or turn.conversation_id != conversation_id:
                raise ApplicationStateNotFoundError('turn not found in verified World conversation')
            if turn.status != 'running' or turn.revision != expected_revision or turn.attempt != expected_attempt:
                raise ApplicationStateConflictError('Graph-need authorization is fenced by a stale claim')
            now = repo.database_clock(conn)
            if turn.claim_expires_at is None or turn.claim_expires_at <= now:
                raise ApplicationStateConflictError('Graph-need claim has expired')
            try:
                prospective = validate_prepared_authorization(turn.graph_context_receipt,
                    turn.graph_context_execution, authorization, prepared_request)
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
            updated = self._persist_execution_append(conn, world_id=world_id, turn_id=turn_id,
                expected_revision=expected_revision, execution=prospective, locked_turn=turn)
            if updated is None:
                raise ApplicationStateConflictError('Graph-need claim expired during authorization')
        return updated, True

    def _record_plan_graph_need_result(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, event_id, sdk_result):
        """Persist the callback's typed result under the existing live claim.

        This private owner accepts no caller-selected choice or serialized result.
        Its only production caller must be the actual decision SDK callback.
        """
        from .native_plan_graph_producer import observed_from_sdk_result
        world_id = _world_id(world_id)
        with _execution_append_transaction(lambda _name: nullcontext(),
                validate_transaction=self._validate_transaction) as conn:
            if self._authorize_transaction is not None:
                self._authorize_transaction(conn, read_only=False)
            turn = _ordinary_mutation_turn(self._lock_execution_append_turn(conn, world_id, turn_id), conversation_id)
            if turn is None or turn.conversation_id != conversation_id:
                raise ApplicationStateNotFoundError('turn not found in verified World conversation')
            if turn.status != 'running' or turn.revision != expected_revision or turn.attempt != expected_attempt:
                raise ApplicationStateConflictError('Graph-need result is fenced by a stale claim')
            now = repo.database_clock(conn)
            if turn.claim_expires_at is None or turn.claim_expires_at <= now:
                raise ApplicationStateConflictError('Graph-need claim has expired')
            try:
                execution = turn.graph_context_execution
                observed = observed_from_sdk_result(turn.graph_context_receipt, execution,
                    event_id=event_id, result=sdk_result)
                prospective = self._bind_execution_append(turn.graph_context_receipt, execution.model_copy(
                    update={'events': [*execution.events, observed]}))
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
            updated = self._persist_execution_append(conn, world_id=world_id, turn_id=turn_id,
                expected_revision=expected_revision, execution=prospective, locked_turn=turn)
            if updated is None:
                raise ApplicationStateConflictError('Graph-need claim expired during result admission')
        return updated, True

    def pending_objective(self, turn, actor_key):
        from .conversation_objective import current_question
        with self._transaction(_ready_dsn(), read_only=True) as conn:
            return current_question(conn, turn.world_id, turn.conversation_id, actor_key)

    def complete_unlinked_connect(self, result: TurnResult, *, outcome: str) -> Turn:
        """Close the original answer from a terminal journal result without visible links."""
        if outcome not in {"committed", "rejected"} or result.graph_write_receipt is not None:
            raise ApplicationStateValidationError("Expected a terminal Graph outcome without links")
        return self._complete_turn(result, prepared_recovery=False, journal_outcome=outcome)

    def complete_objective_turn(self, result: TurnResult, transition, *, command=None, subject=None) -> Turn:
        if command is not None and (transition is None or result.graph_write_receipt is not None
                                    or result.completion is not None):
            raise ApplicationStateValidationError("Only one owner may complete an objective")
        return self._complete_turn(result, prepared_recovery=False, objective_transition=transition,
                                   atomic_command=command, subject=subject)

    def claim_capability(self, world_id, conversation_id, turn_id, *,
                              expected_revision, expected_attempt, observation_id, actor, admission, capability_key, continuation=None,
                              unavailable=False):
        """Transfer an unopened request to the admitted owner under the same live claim."""
        from .retry import require_leaf
        from .surface_action_catalog import CAPABILITIES, require_selection, unavailable_reply
        from .conversation_objective import Transition, append_transition, claim_question

        with self._transaction(_ready_dsn()) as conn:
            pointer = _lock_pointer(conn, world_id)
            if (not isinstance(admission, ConversationAdmission) or admission.actor != actor
                    or admission.world_id != world_id or admission.conversation.conversation_id != conversation_id
                    or pointer.active_conversation_id != conversation_id or pointer.revision != admission.pointer_revision):
                raise ApplicationStateConflictError("Wrong conversation admission for capability transfer")
            repo.lock_conversation(conn, world_id, conversation_id)
            turn = _ordinary_mutation_turn(repo.lock_turn(conn, _world_id(world_id), turn_id), conversation_id)
            if (turn is None or turn.conversation_id != conversation_id or turn.status != "running"
                    or turn.revision != expected_revision or turn.attempt != expected_attempt):
                raise ApplicationStateConflictError("The request lost its claim")
            require_leaf(conn, turn)
            if world_turn_key(world_id, admission.client_turn_id) != turn.idempotency_key:
                raise ApplicationStateConflictError("The admission belongs to another turn")
            capability = CAPABILITIES.get(capability_key)
            if not capability:
                raise ApplicationStateConflictError("The requested capability is unavailable")
            pending, seen = claim_question(conn, turn, actor, admission.question_turn, continuation=continuation)
            if continuation is None:
                selection = require_selection(turn, observation_id, capability)
            else:
                selection = None
                if (type(continuation) is not capability.reply_type or observation_id is not None
                        or admission.question_capability != capability.key or not capability.owns(pending)):
                    raise ApplicationStateConflictError("Conflicting capability authority")
                try:
                    continuation.validate_for(pending, turn.turn_id)
                except ValueError as exc:
                    raise ApplicationStateConflictError("Invalid objective continuation") from exc
            claimed, preview = repo.claim_capability(conn, turn, capability, actor, pending, seen,
                                                      continuation=continuation, preview=selection == capability.preview_key)
            if unavailable or (continuation is not None and continuation.change == "cancel"):
                # Retain the verified decision for replay and trace, but never expose a
                # running capability claim or a resumable command outside this transaction.
                from .rules_authority_store import close_unused_locked
                close_unused_locked(conn, claimed)
                append_transition(conn, claimed, Transition(
                    capability=capability.key, actor_key=actor, previous_question=seen, outcome="rejected" if unavailable else "cancelled"))
                completed = repo.complete_claimed_turn(conn, world_id=world_id, turn_id=turn_id,
                    expected_revision=claimed.revision, expected_attempt=claimed.attempt,
                    assistant_text=(unavailable_reply(capability, preview=preview) if unavailable
                                    else "Cancelled. Nothing changed."), completion=None)
                if completed is None:
                    raise ApplicationStateConflictError("No-change reply lost its claim")
                return completed, True, None
            # Supersession closes the old question but does not import its facts.
            return claimed, True, (pending if continuation is not None else None, seen, preview)

    def _complete_plan_graph_need_clarification(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, event_id):
        """Atomically retain the host question and its admitted uncertain decision."""
        from .native_plan_graph_need import GRAPH_NEED_CLARIFICATION_QUESTION
        from .native_plan_graph_producer import clarification_terminal
        from .retry import require_leaf

        world_id = _world_id(world_id)
        with _execution_append_transaction(lambda _name: nullcontext(),
                validate_transaction=self._validate_transaction) as conn:
            if self._authorize_transaction is not None:
                self._authorize_transaction(conn, read_only=False)
            turn = _ordinary_mutation_turn(self._lock_execution_append_turn(conn, world_id, turn_id), conversation_id)
            if turn is None or turn.conversation_id != conversation_id:
                raise ApplicationStateNotFoundError('turn not found in verified World conversation')
            require_leaf(conn, turn)
            if turn.status != 'running' or turn.revision != expected_revision or turn.attempt != expected_attempt:
                raise ApplicationStateConflictError('Graph clarification is fenced by a stale claim')
            now = repo.database_clock(conn)
            if turn.claim_expires_at is None or turn.claim_expires_at <= now:
                raise ApplicationStateConflictError('Graph clarification claim has expired')
            try:
                completion, execution = clarification_terminal(turn.graph_context_receipt,
                    turn.graph_context_execution, event_id=event_id)
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
            updated = repo.complete_claimed_turn(conn, world_id=world_id, turn_id=turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt,
                assistant_text=GRAPH_NEED_CLARIFICATION_QUESTION, completion=completion,
                graph_context_execution=execution)
            if updated is None:
                raise ApplicationStateConflictError('Graph clarification claim expired before completion')
        return updated, True

    def _transition_plan_graph_need(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, action, event_id, query=None, reason=None, source_authority=None):
        """Commit a single pending-Graph transition under the live claim."""
        from .native_plan_graph_producer import query_transition
        world_id = _world_id(world_id)
        with _execution_append_transaction(lambda _name: nullcontext(),
                validate_transaction=self._validate_transaction) as conn:
            if self._authorize_transaction is not None:
                self._authorize_transaction(conn, read_only=False)
            turn = _ordinary_mutation_turn(self._lock_execution_append_turn(conn, world_id, turn_id), conversation_id)
            if turn is None or turn.conversation_id != conversation_id:
                raise ApplicationStateNotFoundError('turn not found in verified World conversation')
            if turn.status != 'running' or turn.revision != expected_revision or turn.attempt != expected_attempt:
                raise ApplicationStateConflictError('Graph transition is fenced by a stale claim')
            now = repo.database_clock(conn)
            if turn.claim_expires_at is None or turn.claim_expires_at <= now:
                raise ApplicationStateConflictError('Graph transition claim has expired')
            try:
                _event, prospective = query_transition(turn.graph_context_receipt, turn.graph_context_execution,
                    action=action, event_id=event_id, query=query, reason=reason, source_authority=source_authority)
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
            updated = self._persist_execution_append(conn, world_id=world_id, turn_id=turn_id,
                expected_revision=expected_revision, execution=prospective, locked_turn=turn)
            if updated is None:
                raise ApplicationStateConflictError('Graph claim expired during transition admission')
        return updated, True

    def _append_graph_execution_event(
        self,
        world_id: str,
        conversation_id: UUID,
        turn_id: UUID,
        *,
        expected_revision: int,
        expected_attempt: int,
        event: GraphExecutionEventV1 | GraphExecutionEventV2 | GraphExecutionEventV3,
        duplicate_key: str,
        source_passages: list[TraceSourcePassage] | None = None,
        build_source_markdown: str | None = None,
        writer_selection_proof: dict | None = None,
        native_play_prepared_request_json: str | None = None,
        plan_jev_input_proof: dict | None = None,
        plan_jev_selection_proof: dict | None = None,
        revision_access=None,
        revision_readers=None,
        build_world_selection_proof: dict | None = None,
        plan_jev_writer_proof: dict | None = None,
        native_source_materializer=None,
        build_draft_provider_request_json: str | None = None,
        related_page_proof: dict | None = None,
        requested_work_proof: dict | None = None,
        related_page_materializer=None,
        saved_statblock_materializer=None,
        session_authorize=None,
        sheet_authorize=None,
        authored_object_result_proof=None,
        authored_prepared_request_json=None,
        plan_authoring_reservation=None,
        prepared_decision_json=None,
        graph_reference_decision=None,
        native_writer_proof=None, creative_access=None,
        build_suggestion_access=None,
        anchored_reference_access=None,
        opening_authorization=None,
        _connection=None,
        _claimed_draft_turn=None,
        _measure=None,
        _checkpoint_handoff=None,
        _runtime_view=None,
    ) -> tuple[Turn, bool] | tuple[Turn, bool, RulesLedgerRecordV1]:
        # Reader-first rollout: no generic APP append may produce the new Plan
        # Graph decision or query events until their trusted producer exists.
        from .native_retrieval import NativePlanGraphNeedAuthorizedV1
        from .native_plan_graph_need import (
            NativePlanGraphNeedObservedV1, NativePlanGraphClarificationEventV1, NativePlanGraphQueryAuthorizedV1,
            NativePlanGraphQueryStartedV1, NativePlanGraphQueryClosedV1,
            NativePlanGraphQueryFailedV1, NativePlanGraphQuerySettledV1,
        )
        from .revision_selection import RevisionBallot, RevisionInvalidated, RevisionSelection
        if type(event) in (RevisionBallot, RevisionInvalidated, RevisionSelection):
            raise ApplicationStateValidationError("Revision decisions require the verified comparison owner")
        reader_only_events = (NativePlanGraphNeedAuthorizedV1, NativePlanGraphNeedObservedV1, NativePlanGraphClarificationEventV1,
            NativePlanGraphQueryAuthorizedV1, NativePlanGraphQueryStartedV1,
            NativePlanGraphQueryClosedV1, NativePlanGraphQueryFailedV1, NativePlanGraphQuerySettledV1)
        if type(event) in reader_only_events:
            raise ApplicationStateValidationError('Plan Graph-need producer is not active')
        world_id = _world_id(world_id)
        from .plan_authoring import lock_authoring_writer,validate_authoring_writer
        from .types import BuildOpeningIntentSelectedV1, BuildRequestedWorkResolutionV1
        opening_checkpoint = None
        if type(_checkpoint_handoff) is NativeCheckpointHandoff:
            owned = _checkpoint_handoff.take(world_id, conversation_id, turn_id, expected_revision,
                expected_attempt, final_event_types=(BuildOpeningIntentSelectedV1,))
            if (owned is not None and type(event) is BuildRequestedWorkResolutionV1
                    and type(_runtime_view) is Turn and _runtime_view is not owned[0] and _runtime_view == owned[0]
                    and owned[0].graph_context_execution.events[-1].controller_attempt_id == event.controller_attempt_id):
                opening_checkpoint = owned
        measure = _measure or (lambda _name: nullcontext())
        if _connection is not None:
            transaction = nullcontext(_connection)
        else:
            transaction = _execution_append_transaction(
                measure, source_append=native_source_materializer is not None,
                validate_transaction=self._validate_transaction,
            )
        committed = None
        with transaction as conn:
            if self._authorize_transaction is not None:
                self._authorize_transaction(conn, read_only=False)
                _claimed_draft_turn = None
            action=(lock_authoring_writer(conn,plan_authoring_reservation,world_id=world_id,
                conversation_id=conversation_id,turn_id=turn_id) if plan_authoring_reservation is not None else None)
            with measure("first_jev_send_locked_turn_read"):
                # Fresh draft capture still holds the claim's row lock. The trace insert
                # did not change that row, and an external authorization uses a fresh load.
                if opening_checkpoint is not None:
                    turn = self._pending_source_turn_locked(conn, world_id, conversation_id, turn_id,
                        expected_revision=expected_revision, expected_attempt=expected_attempt,
                        guarded_prefix=opening_checkpoint)
                else:
                    turn = (_claimed_draft_turn if _connection is not None and _claimed_draft_turn is not None
                            else self._lock_execution_append_turn(conn, world_id, turn_id))
            turn = _ordinary_mutation_turn(turn, conversation_id)
            if turn is None or turn.conversation_id != conversation_id:
                raise ApplicationStateNotFoundError("turn not found in verified World conversation")
            from .native_execution import BuildPendingExecutionV1, uses_build_source_observation
            from .build_related_pages import RelatedPagesSelection, RelatedPageRead
            from .types import BuildPriorBodyEvidenceAdmittedV1, BuildWriterEvidenceSelectionV1
            from .build_pending_app_coverage import BuildAppCoverageDecidedV1
            from .types import PlanJevRetrievalSelectionV1
            from .native_execution import BuildSourceScopeAuthorizedV1
            if type(event) in (BuildOpeningIntentSelectedV1, BuildSourceScopeAuthorizedV1):
                raise ApplicationStateValidationError('Build intent dispatch requires its dedicated proof owner')
            if uses_build_source_observation(turn.graph_context_execution) and (native_source_materializer is not None or isinstance(event, (
                    ProviderAttemptAuthorizedEventV1, ProviderOutcomeEventV1, RelatedPagesSelection, RelatedPageRead,
                    BuildPriorBodyEvidenceAdmittedV1, BuildWriterEvidenceSelectionV1, BuildAppCoverageDecidedV1,
                    PlanJevRetrievalSelectionV1))):
                raise ApplicationStateValidationError('Pending Build dispatch/acquisition requires its exact prepared-input admission owner')
            from .native_execution import SurfaceNativeExecutionV1, NativePlanActionV1, NATIVE_PLAN_ACTION_TYPES, NativeBuildActionV1, NativePlayActionV1, NativeWorldActionV1, NativeWriterAuthorizedV1, NATIVE_WRITER_TYPES
            from .types import PlanJevProviderAuthorizedV1, ProviderAttemptAuthorizedEventV5
            native_plan_decision = (
                type(turn.graph_context_execution) is SurfaceNativeExecutionV1
                and type(turn.graph_context_execution.policy.action) in NATIVE_PLAN_ACTION_TYPES
                and isinstance(event, PlanJevProviderAuthorizedV1)
                and plan_jev_input_proof is not None)
            # Build retains its actual mode-bound prepared-input owner below.
            # A shared root must not replace it with a Plan authorization codec.
            native_build_decision = (
                type(turn.graph_context_execution) is SurfaceNativeExecutionV1
                and type(turn.graph_context_execution.policy.action) is NativeBuildActionV1
                and type(event) is ProviderAttemptAuthorizedEventV5
                and isinstance(prepared_decision_json, str))
            from .native_retrieval import NativeRetrievalAuthorizedV1
            native_surface_retrieval = (
                type(turn.graph_context_execution) is SurfaceNativeExecutionV1
                and type(turn.graph_context_execution.policy.action) in (NativeBuildActionV1, NativePlayActionV1, NativeWorldActionV1)
                and type(event) is NativeRetrievalAuthorizedV1
                and plan_jev_input_proof is not None)
            native_writer = (type(turn.graph_context_execution) is SurfaceNativeExecutionV1
                and type(event) in NATIVE_WRITER_TYPES and native_writer_proof is not None)
            if (isinstance(turn.graph_context_execution, SurfaceNativeExecutionV1)
                    and isinstance(event, ProviderAttemptAuthorizedEventV1)
                    and not (native_plan_decision or native_build_decision or native_surface_retrieval or native_writer)):
                raise ApplicationStateValidationError(
                    "Shared native provider requires its exact prepared-input admission owner")
            validate_authoring_writer(conn,action,turn,event)
            if isinstance(event, ProviderOutcomeEventV1):
                if event.outcome == "sdk_entered" and any(
                        type(e) is RevisionBallot and e.provider_attempt_id == event.provider_attempt_id
                        for e in turn.graph_context_execution.events):
                    raise ApplicationStateValidationError("Revision dispatch requires current source authority")
                from .native_plan_opening import validate_opening_sdk_entry
                try:
                    validate_opening_sdk_entry(turn.graph_context_execution, event, opening_authorization)
                except ValueError as exc:
                    raise ApplicationStateValidationError(str(exc)) from exc
            from .work_plan import retained_bound_intent
            bound_intent = retained_bound_intent(conn, turn)
            from .types import BuildReviewedActionSelectionV1, BuildJevActionSelectionV1
            if isinstance(event, BuildReviewedActionSelectionV1):
                from .work_plan import validate_bound_intent
                if bound_intent is None or bound_intent != event.intent:
                    raise ApplicationStateValidationError("Reviewed event differs from admitted intent")
                validate_bound_intent(conn, world_id, bound_intent, turn.idempotency_key)
            if bound_intent is not None:
                if isinstance(event, BuildJevActionSelectionV1):
                    raise ApplicationStateValidationError("Model cannot select an admitted reviewed action again")
                if isinstance(event, ProviderAttemptAuthorizedEventV1) and not any(isinstance(e, BuildReviewedActionSelectionV1) for e in turn.graph_context_execution.events):
                    raise ApplicationStateValidationError("Reviewed action must precede provider authorization")
            if isinstance(event, BuildRequestedWorkResolutionV1):
                from .build_intentional_response import validate_selection
                captured = conn.execute("SELECT payload FROM agent.turn_context_trace WHERE turn_id=%s AND attempt=%s", (turn.turn_id, turn.attempt)).fetchone()
                try:
                    image_move = None
                    if (isinstance(requested_work_proof, dict) and "opening_request_json" in requested_work_proof
                            and getattr(turn.graph_context_execution.policy.action, "image_move_capture", None) is not None):
                        image_move = self._build_image_offer_locked(conn, turn)
                    validate_selection(turn, event, requested_work_proof, captured[0] if captured else None,
                        image_move=image_move)
                except (ValueError, KeyError, TypeError, AttributeError) as exc:
                    raise ApplicationStateValidationError(str(exc)) from exc
            from .types import BuildDraftProviderInclusionV1
            if isinstance(event, BuildDraftProviderInclusionV1):
                from .build_draft_context import validate_inclusion_input
                try:
                    validate_inclusion_input(event, turn.graph_context_execution, build_draft_provider_request_json)
                except (ValueError, KeyError, TypeError, AttributeError) as exc:
                    raise ApplicationStateValidationError(str(exc)) from exc
            from .types import BuildDraftContextCapturedV1
            if isinstance(event, BuildDraftContextCapturedV1):
                from .build_draft_context import validate_record
                try:
                    validate_record(event.record, turn)
                except (ValueError, TypeError, AttributeError) as exc:
                    raise ApplicationStateValidationError(str(exc)) from exc
            from .types import SourcePassageReuseEventV1
            if isinstance(event, SourcePassageReuseEventV1):
                raise ApplicationStateValidationError("reuse requires its retained-source transaction owner")
            execution = turn.graph_context_execution
            if execution is None:
                raise ApplicationStateValidationError("turn has no Graph execution policy")
            if turn.status != "running" or turn.revision != expected_revision or turn.attempt != expected_attempt:
                raise ApplicationStateConflictError("Graph execution append is fenced by a stale claim")
            with measure("first_jev_send_claim_clock"):
                now = repo.database_clock(conn)
            if turn.claim_expires_at is None or turn.claim_expires_at <= now:
                raise ApplicationStateConflictError("Graph execution claim has expired")
            if native_writer:
                from .writer_evidence_selection import anchored_reference_terminal

                if anchored_reference_terminal(execution) is not None and (
                        not callable(anchored_reference_access)
                        or anchored_reference_access(conn, turn, None) is not True):
                    raise ApplicationStateConflictError('Current World access does not authorize this anchored reply')
                if event.build_suggestion is not None:
                    event.build_suggestion.placement.require_turn(conn, turn, build_suggestion_access)
                if (not isinstance(native_writer_proof,dict) or set(native_writer_proof) !=
                        {'prepared_request_json','work_proof','expected_rules_revision'}):
                    raise ApplicationStateValidationError("Native writer requires its exact producing-input proof")
                captured = conn.execute(
                    "SELECT payload->>'capture_status' FROM agent.turn_context_trace WHERE turn_id=%s AND attempt=%s",
                    (turn.turn_id,turn.attempt)).fetchone()
                if captured is None or captured[0] != 'recording':
                    raise ApplicationStateValidationError("Native writer requires its active protected capture")
                prior = [item for item in execution.events if isinstance(item,ProviderAttemptAuthorizedEventV1)
                    and item.provider_attempt_id == event.provider_attempt_id]
                if prior and prior != [event]:
                    raise ApplicationStateConflictError("Native writer identity was reused with changed content")
                if not prior and event.sequence != len(execution.events):
                    raise ApplicationStateConflictError("Native writer execution sequence is stale")
                try:
                    from .rules_authority_store import admit_native_writer_input_locked
                    prospective,fresh,rules_record = admit_native_writer_input_locked(conn,turn,event,
                        expected_revision=native_writer_proof["expected_rules_revision"],
                        prepared_request_json=native_writer_proof["prepared_request_json"],
                        work_proof=native_writer_proof["work_proof"], admitted_prefix=execution, creative_access=creative_access,
                        owned_prefix=self._owns_native_writer_prefix(turn, anchored_reference_access))
                except (ValueError,KeyError,TypeError,AttributeError) as exc:
                    raise ApplicationStateValidationError(str(exc)) from exc
                if not fresh:
                    return turn,False,rules_record
                with storage_phase("native_writer_turn_persist"):
                    updated = self._persist_execution_append(conn, world_id=world_id, turn_id=turn_id,
                        expected_revision=expected_revision, execution=prospective, locked_turn=turn)
                if updated is None:
                    raise ApplicationStateConflictError("Native writer claim expired during atomic admission")
                return updated,True,rules_record
            from .build_related_pages import RelatedPagesSelection, RelatedPageRead, RelatedPageInclusion, validate_inclusion as validate_related_inclusion, validate_selection as validate_related_selection
            try:
                from .world_statblock_selection import WorldSheetRead, require_selection as require_sheet_selection
                if type(event) is WorldSheetRead:
                    require_sheet_selection(execution, event)
                    if not callable(sheet_authorize) or sheet_authorize(turn.world_id) is not None:
                        raise ApplicationStateConflictError("World access changed before saving sheet evidence")
                from .world_session_selection import WorldSessionRead, materialize
                if type(event) is WorldSessionRead:
                    event = materialize(execution, event, session_authorize)
                if isinstance(event,RelatedPageInclusion):
                    validate_related_inclusion(event,turn.graph_context_execution,(related_page_proof or {}).get("request_json"))
                if isinstance(event,RelatedPagesSelection):
                    captured=conn.execute("SELECT payload FROM agent.turn_context_trace WHERE turn_id=%s AND attempt=%s",(turn.turn_id,turn.attempt)).fetchone()
                    validate_related_selection(turn,event,related_page_proof,captured[0] if captured else None)
                from .build_saved_statblock import BuildSavedStatblockReadV1, validate_prior_read, validate_read
                if isinstance(event, BuildSavedStatblockReadV1):
                    validate_read(event, turn.graph_context_execution)
                    if event.reused_from_turn_id is not None:
                        previous = repo.get_turn(conn, turn.world_id, event.reused_from_turn_id)
                        validate_prior_read(event, turn, previous)
                    if not callable(saved_statblock_materializer) or saved_statblock_materializer() != event:
                        raise ValueError("Saved statblock read lacks its exact mechanics materialization")
                if isinstance(event,RelatedPageRead):
                    if not callable(related_page_materializer) or related_page_materializer()!=(event.page.model_dump(mode="json")|{"markdown":event.markdown}):
                        raise ValueError("Related page read lacks its exact source-owner materialization")
            except (ValueError,KeyError,TypeError,AttributeError) as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
            from .authored_graph_references import (
                BuildAuthoredReferenceAuthorizedV2, BuildAuthoredReferenceReadV2, WorldSourceUnavailableV1,
            )
            if native_source_materializer is None and isinstance(event, (
                    BuildAuthoredReferenceAuthorizedV2, BuildAuthoredReferenceReadV2, WorldSourceUnavailableV1)):
                raise ApplicationStateValidationError('Native authored event requires its immutable read transaction owner')
            from .native_corpus import NATIVE_BODY_EVENTS
            from .types import BuildPriorBodyEvidenceAdmittedV1
            from .native_retrieval import NativeReadBatchConcludedV1
            if native_source_materializer is None and type(event) is NativeReadBatchConcludedV1:
                raise ApplicationStateValidationError("Read-batch conclusion requires its fenced completion owner")
            if native_source_materializer is None and isinstance(event, (*NATIVE_BODY_EVENTS, BuildPriorBodyEvidenceAdmittedV1)):
                raise ApplicationStateValidationError("Native body event requires its immutable source transaction owner")
            from .types import NativeSourceCatalogObservedV1, NativeSourceSectionAuthorizedV1, NativeSourceSectionObservedV1, NativeSourceProviderInclusionV1, CorpusSourceSearchAuthorizedV1, CorpusSourceSearchObservedV1
            if native_source_materializer is None and isinstance(event, (CorpusSourceSearchAuthorizedV1, CorpusSourceSearchObservedV1, NativeSourceCatalogObservedV1,
                    NativeSourceSectionAuthorizedV1, NativeSourceSectionObservedV1, NativeSourceProviderInclusionV1)):
                raise ApplicationStateValidationError("Native source event requires its immutable source transaction owner")
            from .types import PlanJevProviderAuthorizedV1, PlanJevRetrievalPolicyV1
            from .types import PlanJevWriterAuthorizedV1
            if isinstance(event, PlanJevWriterAuthorizedV1):
                from .plan_jev_graph_packet import verify_writer_input
                try:
                    if not isinstance(plan_jev_writer_proof, dict) or set(plan_jev_writer_proof) != {"prepared_request_json", "evidence"}:
                        raise ValueError("Plan writer requires its actual prepared-input proof")
                    captured = conn.execute("SELECT payload FROM agent.turn_context_trace WHERE turn_id=%s AND attempt=%s",
                        (turn.turn_id, turn.attempt)).fetchone()
                    verify_writer_input(turn, event, plan_jev_writer_proof["prepared_request_json"],
                        plan_jev_writer_proof["evidence"], captured[0] if captured else None)
                except (ValueError, TypeError, KeyError, AttributeError) as exc:
                    raise ApplicationStateValidationError(str(exc)) from exc
            elif (isinstance(execution.policy, PlanJevRetrievalPolicyV1)
                    and isinstance(event, ProviderAttemptAuthorizedEventV1)
                    and (event.provider, event.model, event.api_mode) == execution.policy.provider_roles.writer.identity()):
                raise ApplicationStateValidationError("Plan Jev writer requires its exact evidence projection admission")
            if isinstance(event, PlanJevProviderAuthorizedV1):
                from .plan_jev_decision import verify_input
                try:
                    from .domain_link import DomainLinkV1
                    if type(event) is NativeRetrievalAuthorizedV1 and isinstance(event.domain_step, DomainLinkV1):
                        from .native_retrieval import verify_input as verify_native
                        captured = conn.execute("SELECT payload FROM agent.turn_context_trace WHERE turn_id=%s AND attempt=%s",
                            (turn.turn_id, turn.attempt)).fetchone()
                        parent = verify_native(turn, event, plan_jev_input_proof, domain_trace=captured[0] if captured else None)
                    else:
                        parent = verify_input(turn, event, plan_jev_input_proof)
                    if getattr(parent, "revision_objective", None) is not None:
                        from .revision_objective import verify_focus_locked
                        verify_focus_locked(conn, turn, parent.revision_objective)
                    if (type(execution) is SurfaceNativeExecutionV1
                            and type(execution.policy.action) is NativePlayActionV1
                            and not any(type(prior) is NativeRetrievalAuthorizedV1 and prior.domain_step != "domain_v1"
                                        for prior in execution.events)):
                        from .native_play_work import proof_from_host,validate_owner_locked
                        _frame,_sessions,proof=proof_from_host(turn.graph_context_receipt.work_context,
                            turn.provenance,parent.play_work,turn.idempotency_key)
                        validate_owner_locked(conn,turn.graph_context_receipt.work_context,turn.provenance,proof)
                except (ValueError, TypeError, KeyError, AttributeError) as exc:
                    raise ApplicationStateValidationError(str(exc)) from exc
            elif (isinstance(execution.policy, PlanJevRetrievalPolicyV1)
                    and isinstance(event, ProviderAttemptAuthorizedEventV1)
                    and (event.provider, event.model, event.api_mode) == execution.policy.provider_roles.controller.identity()):
                raise ApplicationStateValidationError("Plan Jev controller requires its own prepared-input admission")
            if isinstance(event, (BuildSectionReadAuthorizationV1, ValidatedBuildSectionReadV1)):
                receipt = turn.graph_context_receipt
                from .native_context import SurfaceNativeContextReceiptV1, BuildWorkContextV1
                native=type(receipt) is SurfaceNativeContextReceiptV1 and type(receipt.work_context) is BuildWorkContextV1
                basis=receipt.work_context.source_basis if native else receipt.source_basis if isinstance(receipt,BuildGraphContextReceiptV1) else None
                if basis is None or event.source_basis!=basis:
                    raise ApplicationStateValidationError('Saved section differs from frozen Build source')
                if native and isinstance(event,BuildSectionReadAuthorizationV1):
                    from .native_retrieval import current_selection
                    from .build_section import saved_section_catalog
                    try:
                        selection=current_selection(turn)
                        catalog=saved_section_catalog(build_source_markdown,basis)
                        handles=[h for h,(_,lines) in catalog.items() if lines==(event.line_start,event.line_end)]
                        if selection.operation!='select_candidates' or len(handles)!=1 or handles[0] not in selection.selected_handles:
                            raise ValueError('Saved section lacks its actual selected parent handle')
                        if any(isinstance(prior,(BuildSectionReadAuthorizationV1,ValidatedBuildSectionReadV1)) and prior.read_id!=event.read_id and (prior.line_start,prior.line_end)==(event.line_start,event.line_end) for prior in execution.events):
                            raise ValueError('Saved section cannot be reacquired')
                    except (ValueError,TypeError,AttributeError) as exc:
                        raise ApplicationStateValidationError(str(exc)) from exc
                if isinstance(event, ValidatedBuildSectionReadV1):
                    from application_state.agent_conversation.build_section import exact_saved_section
                    try:
                        exact = exact_saved_section(build_source_markdown, basis.content_sha256,
                            event.line_start, event.line_end)
                    except (TypeError, ValueError, UnicodeError) as exc:
                        raise ApplicationStateValidationError("Immutable Build passage proof is unavailable or invalid") from exc
                    if native and len(build_source_markdown)!=execution.policy.action.saved_source_char_count:
                        raise ApplicationStateValidationError('Saved source size differs from its frozen native work')
                    if (getattr(turn.graph_context_execution.policy, "saved_section_read_policy", None) == "exact_saved_lines_provider_capacity_v1"
                        and len(build_source_markdown) != turn.graph_context_execution.policy.saved_source_char_count):
                        raise ApplicationStateValidationError("Saved source size differs from its frozen exact-line policy")
                    if event.text != exact:
                        raise ApplicationStateValidationError("Saved passage is not the exact immutable source slice")
            if isinstance(event, PlaySourceProviderInclusionV1):
                raise ApplicationStateValidationError("Native Play source inclusion requires its actual prepared-input proof owner")
            if native_play_prepared_request_json is not None:
                from .types import PlayWorldGraphContextReceiptV1
                from .play_graph_input import MAX_REQUEST_BYTES
                if (not isinstance(execution, PlayWorldGraphExecutionV1)
                        or not isinstance(turn.graph_context_receipt, PlayWorldGraphContextReceiptV1)
                        or not isinstance(event, ProviderAttemptAuthorizedEventV3)
                        or not isinstance(native_play_prepared_request_json, str)
                        or len(native_play_prepared_request_json.encode("utf-8")) > MAX_REQUEST_BYTES
                        or hashlib.sha256(native_play_prepared_request_json.encode("utf-8")).hexdigest() != event.envelope_sha256):
                    raise ApplicationStateValidationError("Native Play input snapshot differs from its owning provider")
            from .types import ProviderAttemptAuthorizedEventV5
            if isinstance(event, ProviderAttemptAuthorizedEventV5):
                from .build_decision_context import validate_prepared
                try:
                    from .native_context import is_semantic_build_input
                    fresh_select = (native_build_decision and event.context_phase=='select'
                        and is_semantic_build_input(turn.graph_context_receipt)
                        and not any(isinstance(e,ProviderAttemptAuthorizedEventV5) for e in execution.events))
                    host_phase = 'select' if fresh_select else None
                    if event.context_phase == "graph_reference":
                        from application_state.build_proposal.graph_reference_decision import BuildGraphReferenceDecision
                        from .native_execution import effective_native_query
                        from .source_writer_output import strict_json

                        if (not native_build_decision or type(graph_reference_decision) is not BuildGraphReferenceDecision
                                or event.graph_reference_inventory_sha256 != graph_reference_decision.host_inventory_sha256()
                                or not any(isinstance(e, BuildRequestedWorkResolutionV1)
                                           and e.typed_graph_reference == "place_existing_reference" for e in execution.events)
                                or any(isinstance(e, ProviderAttemptAuthorizedEventV5)
                                       and e.context_phase == "graph_reference" for e in execution.events)):
                            raise ValueError("Graph nomination requires its unique admitted typed opening")
                        query = effective_native_query(turn.graph_context_receipt, execution)
                        authority = getattr(query, "authority", None)
                        if authority is None or authority.scope_mode != "world" or any(
                            (item.reference.managed_world_id, item.reference.native_world_id,
                             item.reference.binding_version, item.reference.graph_revision) != (
                                authority.managed_world_id, authority.native_world_id,
                                authority.binding_version, authority.revision_id,
                            ) for item in graph_reference_decision.candidates
                        ):
                            raise ValueError("Graph nomination inventory differs from the admitted World Graph pin")
                        graph_reference_decision.require_wire_request(strict_json(prepared_decision_json))
                        host_phase = "graph_reference"
                    if native_build_decision and event.context_phase=='writer_selection':
                        from .writer_evidence_selection import validate_prepared_selection, is_semantic_state
                        captured=conn.execute('SELECT payload FROM agent.turn_context_trace WHERE turn_id=%s AND attempt=%s',(turn.turn_id,turn.attempt)).fetchone()
                        request,_ = validate_prepared_selection(turn,event,prepared_decision_json,captured[0] if captured else {})
                        if is_semantic_state(request['state']):
                            host_phase = 'writer_selection'
                    validate_prepared(event, execution, prepared_decision_json,host_phase=host_phase)
                except (ValueError, KeyError, TypeError, AttributeError) as exc:
                    raise ApplicationStateValidationError(str(exc)) from exc
            elif prepared_decision_json is not None:
                raise ApplicationStateValidationError("Decision context proof has no owning authorization")
            trace_row = conn.execute(
                "SELECT payload->>'capture_status' FROM agent.turn_context_trace "
                "WHERE turn_id=%s AND attempt=%s",
                (turn_id, expected_attempt),
            ).fetchone()
            trace_active = trace_row is not None
            trace_capture_status = trace_row[0] if trace_row is not None else None
            for prior in execution.events:
                # Inclusion and outcome events share the authorization attempt ID.
                # Only an earlier authorization can be its duplicate.
                if duplicate_key == "provider_attempt_id" and not isinstance(prior, ProviderAttemptAuthorizedEventV1):
                    continue
                if (isinstance(event, BuildSectionReadAuthorizationV1)
                        and duplicate_key == "read_id" and not isinstance(prior, BuildSectionReadAuthorizationV1)):
                    continue
                if getattr(prior, duplicate_key, None) == getattr(event, duplicate_key, None):
                    if (
                        isinstance(prior, ValidatedGraphOperationEventV1)
                        and isinstance(event, ValidatedGraphOperationEventV1)
                    ):
                        if isinstance(execution, (PlanWorldGraphExecutionV3, PlayWorldGraphExecutionV1)):
                            if prior == event:
                                return turn, False
                            raise ApplicationStateConflictError("Graph origin was reused with changed content")
                        if prior.request_arguments_sha256 == event.request_arguments_sha256:
                            return turn, False
                        raise ApplicationStateConflictError("Graph operation ID was reused with changed arguments")
                    if isinstance(prior, ValidatedSourceReadEventV2) and isinstance(event, ValidatedSourceReadEventV2):
                        if prior != event:
                            raise ApplicationStateConflictError("source-read event ID was reused with changed content")
                        source_observations = _validate_source_passage_observations(
                            execution, prior, source_passages, trace_active=trace_active,
                            trace_capture_status=trace_capture_status,
                        )
                        if trace_active and source_observations:
                            persisted = append_source_passages_locked(
                                conn, world_id=world_id, turn_id=turn_id, attempt=expected_attempt,
                                event_id=prior.event_id, passages=source_observations,
                            )
                            if persisted is None:
                                raise ApplicationStateIntegrityError("active context trace disappeared during source read")
                        elif source_observations:
                            raise ApplicationStateValidationError("source passage trace is not active")
                        return turn, False
                    if getattr(prior, "revision_destination", None) is not None and type(prior) is type(event):
                        if prior.model_copy(update={"revision_destination": None}) == event:
                            return turn, False
                    if prior == event:
                        return turn, False
                    raise ApplicationStateConflictError("Graph execution event ID was reused with changed content")
            if isinstance(execution, PlanWorldGraphExecutionV3):
                from .rules_authority_store import load_turn_rules_locked
                from .rules_authority_events import RulesPlanPacketProviderAuthorizedV1
                rules = load_turn_rules_locked(conn, turn)
                writer = next((item for item in rules.execution.events
                    if isinstance(item, RulesPlanPacketProviderAuthorizedV1)), None) if rules else None
                if writer is not None and not (
                    isinstance(event, ProviderOutcomeEventV1)
                    and event.provider_attempt_id == writer.provider_attempt_id
                ):
                    raise ApplicationStateValidationError(
                        "Plan packet final writer forbids later Graph reads or providers"
                    )
            from .types import PlanJevRetrievalSelectionV1, PlanRequestedWorkSelectedV1
            from .native_plan_opening import NativePlanAuthorScopeObservedV1
            if isinstance(event, (PlanJevRetrievalSelectionV1, PlanRequestedWorkSelectedV1,
                    NativePlanAuthorScopeObservedV1)):
                from .context_trace_store import read_selection_response_trace
                from .native_retrieval import NATIVE_RETRIEVAL_SELECTION_TYPES
                from .plan_jev_decision import verify_selection
                try:
                    label = ("unvalidated-native-retrieval-result" if type(event) in NATIVE_RETRIEVAL_SELECTION_TYPES
                             else "unvalidated-plan-jev-result")
                    captured = read_selection_response_trace(conn, turn, f"{label}:{event.controller_attempt_id}")
                    verify_selection(turn, event, plan_jev_selection_proof, captured)
                    from .revision_objective import requires_destination
                    if requires_destination(getattr(event, "revision_response", None)):
                        from .revision_destination import bind_destination
                        if not callable(revision_access) or revision_access(conn, turn, None) is not True:
                            raise ApplicationStateConflictError("Current World access does not authorize this revision")
                        event = bind_destination(conn, turn, event, readers=revision_readers)
                    if isinstance(event, PlanJevRetrievalSelectionV1) and event.operation == "finish_retrieval":
                        from .rules_authority_store import native_batch_rules_settled_locked

                        if not native_batch_rules_settled_locked(conn, turn):
                            raise ValueError("Plan retrieval cannot finish with an unresolved Rules read")
                except (ValueError, TypeError, KeyError, AttributeError) as exc:
                    raise ApplicationStateValidationError(str(exc)) from exc
            from .types import BuildWorldReadSelectionV1
            if isinstance(event, BuildWorldReadSelectionV1):
                from .build_world_context import verify_world_selection
                captured = conn.execute("SELECT payload FROM agent.turn_context_trace WHERE turn_id=%s AND attempt=%s",
                    (turn.turn_id, turn.attempt)).fetchone()
                try:
                    verify_world_selection(turn, event, build_world_selection_proof, captured[0] if captured else {})
                except (ValueError, KeyError, TypeError, AttributeError) as exc:
                    raise ApplicationStateValidationError(str(exc)) from exc
            from .types import BuildAuthoredReferencesCapturedV1
            if isinstance(event, BuildAuthoredReferencesCapturedV1):
                if (event.turn_id != turn.turn_id or event.conversation_id != turn.conversation_id
                    or event.attempt != turn.attempt or event.submitted_intent_fingerprint != turn.submitted_intent_fingerprint_v2):
                    raise ApplicationStateValidationError('Authored reference capture belongs to another request or attempt')
            from .types import BuildAuthoredReferenceReadV1
            if isinstance(event, BuildAuthoredReferenceReadV1):
                from .authored_graph_references import validate_object_result_proof
                try:
                    validate_object_result_proof(event, execution, authored_object_result_proof)
                except (ValueError, KeyError, TypeError) as exc:
                    raise ApplicationStateValidationError(str(exc)) from exc
            from .types import BuildAuthoredProviderInclusionV1
            if isinstance(event, BuildAuthoredProviderInclusionV1):
                from .authored_graph_references import validate_provider_inclusion, load_protected_source_material
                try:
                    validate_provider_inclusion(event, execution, authored_prepared_request_json, load_protected_source_material(conn, turn))
                except (ValueError, KeyError, TypeError) as exc:
                    raise ApplicationStateValidationError(str(exc)) from exc
            play_body_inclusion = None
            from .native_corpus import NativeBodyProviderIncludedV1
            if isinstance(event, NativeBodyProviderIncludedV1) and isinstance(execution, PlayWorldGraphExecutionV1):
                raise ApplicationStateValidationError('Play selected-source inclusion requires its actual prepared-input owner')
            section_inclusion = None
            from .native_source_input import CAPABILITIES, prove_input
            if (isinstance(execution.policy, CAPABILITIES)
                    and isinstance(event, ProviderAttemptAuthorizedEventV3)
                    and not isinstance(event, PlanJevProviderAuthorizedV1)
                    and any(isinstance(e, NativeSourceSectionObservedV1) and e.outcome == "complete"
                            for e in execution.events)):
                raw = (plan_jev_writer_proof.get("prepared_request_json")
                    if isinstance(plan_jev_writer_proof,dict) else native_play_prepared_request_json)
                try:
                    if not isinstance(raw,str):
                        raise ValueError("Native sections require the exact prepared producing input")
                    section_inclusion = prove_input(turn,event,raw,sequence=event.sequence+1)
                except (ValueError,TypeError,KeyError,AttributeError) as exc:
                    raise ApplicationStateValidationError(str(exc)) from exc
            if native_play_prepared_request_json is not None and getattr(execution.policy, 'authored_source_context', None) is not None:
                from .play_authored_sources import prove_input as prove_play_body_input
                try:
                    play_body_inclusion = prove_play_body_input(turn, event,
                        native_play_prepared_request_json, sequence=event.sequence+1+(1 if section_inclusion is not None else 0), event_id=uuid4())
                except (ValueError, TypeError, KeyError, AttributeError) as exc:
                    raise ApplicationStateValidationError(str(exc)) from exc
            native_inclusion = None
            if native_play_prepared_request_json is not None:
                from .types import PlayWorldGraphContextReceiptV1
                from .play_graph_input import prove_play_source_input
                from .play_graph_source_owner import resolve_native_play_source_owner, resolve_native_play_sessions
                if (not isinstance(execution, PlayWorldGraphExecutionV1)
                        or not isinstance(turn.graph_context_receipt, PlayWorldGraphContextReceiptV1)
                        or not isinstance(event, ProviderAttemptAuthorizedEventV3)):
                    raise ApplicationStateValidationError("Native Play input proof requires its own provider/receipt/ledger")
                try:
                    native_inclusion = prove_play_source_input(turn.graph_context_receipt, execution, event,
                        prepared_request_json=native_play_prepared_request_json,
                        submission_id=turn.idempotency_key, original_message=turn.user_text, event_id=uuid4(),
                        owner_resolver=lambda frame: resolve_native_play_source_owner(conn, turn, frame),
                        session_owner_resolver=lambda sessions: resolve_native_play_sessions(conn, turn, sessions),
                        native_section_inclusion=section_inclusion,
                        authored_source_inclusion=play_body_inclusion)
                except ValueError as exc:
                    raise ApplicationStateValidationError(str(exc)) from exc
            from .types import PlanSourceContextReceiptV1
            if isinstance(event, PlanJevWriterAuthorizedV1) and isinstance(turn.graph_context_receipt, PlanSourceContextReceiptV1):
                from .native_corpus import prove_body_writer_input
                try:
                    native_inclusion = prove_body_writer_input(turn, event,
                        plan_jev_writer_proof['prepared_request_json'], sequence=len(execution.events), event_id=uuid4())
                except (ValueError, TypeError, KeyError, AttributeError) as exc:
                    raise ApplicationStateValidationError(str(exc)) from exc
            # Materialize only after every existing owner/Rules writer fence.
            source_batch = None
            if native_source_materializer is not None:
                event = self._materialize_execution_source(native_source_materializer, conn, turn)
                if type(event) is NativeReadBatchConcludedV1:
                    from .rules_authority_store import native_batch_rules_settled_locked

                    selection = (next(e for e in execution.events if e.event_id == event.selection_event_id)
                                 if event.scheduler_stop is not None else None)
                    scope = {'scheduler_selection': selection} if selection is not None else {}
                    if not native_batch_rules_settled_locked(conn, turn, **scope):
                        raise ApplicationStateValidationError("Plan retrieval cannot finish with an unresolved Rules read")
                if isinstance(event, (tuple, list)):
                    from .native_corpus import (NativeDirectSourceAuthorizedV1, NativeDirectSourceObservedV1,
                        NativeBodyReadAuthorizedV1, NativeBodyReadObservedV1, NativeBodySearchAuthorizedV1)
                    from .native_reads import (_NativeReadOperation, authorize_direct_sources_locked,
                        authorize_body_reads_locked, observe_body_reads_locked, observe_direct_sources_locked,
                        following_lexical_grant_id, _following_passage_grant_id)
                    family = ({authorize_direct_sources_locked: NativeDirectSourceAuthorizedV1,
                        observe_direct_sources_locked: NativeDirectSourceObservedV1,
                        authorize_body_reads_locked: NativeBodyReadAuthorizedV1,
                        observe_body_reads_locked: NativeBodyReadObservedV1}.get(native_source_materializer.producer)
                        if type(native_source_materializer) is _NativeReadOperation else None)
                    group = event
                    if (family is NativeDirectSourceObservedV1
                            and native_source_materializer.arguments.get('authorize_following_search') is True):
                        if (len(event) != len(native_source_materializer.arguments['reads']) + 1 or len(event) < 2
                                or type(event[-2]) is not NativeDirectSourceObservedV1
                                or type(event[-1]) is not NativeBodySearchAuthorizedV1
                                or event[-1].event_id != following_lexical_grant_id(event[-2].event_id)):
                            raise ApplicationStateValidationError('Native observation group lost its following lexical grant')
                        group = event[:-1]
                    if (family is NativeDirectSourceObservedV1
                            and native_source_materializer.arguments.get('following_passage_handles')):
                        count = len(native_source_materializer.arguments['reads'])
                        group, grants = event[:count], event[count:]
                        if (len(group) != count or any(type(grant) is not NativeBodyReadAuthorizedV1
                                or grant.event_id != _following_passage_grant_id(group[-1].event_id, index)
                                for index, grant in enumerate(grants))):
                            raise ApplicationStateValidationError('Native observation group changed its following passage grants')
                    if type(event) is not tuple or not group or family is None or any(type(item) is not family for item in group):
                        raise ApplicationStateValidationError("Native source groups require their exact closed producer and event family")
                    source_batch = event
                produced = source_batch or (event,)
                prior_by_id = {prior.event_id: prior for prior in execution.events}
                known = [prior_by_id.get(item.event_id) for item in produced]
                if any(known):
                    if not all(known) or any(prior != item for prior, item in zip(known, produced)):
                        raise ApplicationStateConflictError("Native source events were partially reused or changed")
                    return turn, False
                if source_batch is not None:
                    if native_source_materializer.conclude_if_terminal:
                        source_batch = self._passage_outcomes_with_closure(conn, turn, source_batch)
                    event = source_batch[-1]
            produced = source_batch or (event,)
            if any(item.sequence != len(execution.events) + index + (1 if native_inclusion is not None else 0)
                    for index, item in enumerate(produced)):
                raise ApplicationStateConflictError("Graph execution event sequence is stale")
            if isinstance(event, ProviderAttemptAuthorizedEventV1):
                receipt = turn.graph_context_receipt
                assert receipt is not None
                try:
                    from .types import PlanSourceContextReceiptV1
                    if native_plan_decision or native_build_decision or native_surface_retrieval:
                        # Each concrete surface checked its actual prepared wire.
                        # Share first-envelope accounting without constructing a
                        # classic Graph view or borrowing another work identity.
                        from .types import validate_provider_envelope_accounting
                        validate_provider_envelope_accounting(receipt.assembled_input, execution, event)
                    elif isinstance(receipt, PlanSourceContextReceiptV1):
                        from .plan_source_context import validate_source_provider_envelope
                        validate_source_provider_envelope(receipt, execution, event)
                    else:
                        validate_graph_provider_envelope(
                            _ask_graph_validation_inputs(receipt), execution, event
                        )
                except ValueError as exc:
                    raise ApplicationStateValidationError(str(exc)) from exc
            if trace_active and isinstance(event, ProviderAttemptAuthorizedEventV3):
                from . import types as graph_types
                payload = conn.execute(
                    "SELECT payload FROM agent.turn_context_trace WHERE turn_id=%s AND attempt=%s",
                    (turn_id, expected_attempt),
                ).fetchone()[0]
                captured = {(item.get("source_read_event_id"), item.get("source_read_id"), item.get("content_sha256"))
                            for item in payload["observations"] if item.get("kind") in {"source_passage", "source_passage_reuse"}}
                authored_ids, authored_captured = set(), set()
                from .authored_graph_references import policy_enabled, require_writer_inclusion, load_protected_source_material
                if (policy_enabled(execution.policy) and (event.provider,event.model,event.api_mode)
                    == execution.policy.provider_roles.writer.identity()):
                    try:
                        require_writer_inclusion(execution,event)
                        inclusion=next(e for e in execution.events if isinstance(e,graph_types.BuildAuthoredProviderInclusionV1)
                            and e.provider_attempt_id==event.provider_attempt_id)
                        authored_ids=set(inclusion.source_read_event_ids)
                        material=load_protected_source_material(conn,turn)
                        authored_captured={(p['source_read_event_id'],p['source_read_id'],p['content_sha256'])
                            for p in material['observations'] if p['source_read_event_id'] in {str(eid) for eid in authored_ids}}
                    except (ValueError,KeyError,TypeError) as exc:
                        raise ApplicationStateValidationError(str(exc)) from exc
                for read_event in execution.events:
                    if isinstance(read_event, graph_types.SOURCE_PASSAGE_EVENTS) and read_event.event_id in graph_types.included_passage_event_ids(event):
                        source_capture=authored_captured if read_event.event_id in authored_ids else captured
                        if any(read.returned_chars and (str(read_event.event_id), read.source_read_id, read.content_sha256) not in source_capture for read in read_event.receipts):
                            raise ApplicationStateValidationError("provider inclusion requires captured source passages")
            if isinstance(event, ValidatedGraphOperationEventV1):
                receipt = turn.graph_context_receipt
                assert receipt is not None
                from .types import PlanSourceContextReceiptV1
                if isinstance(receipt, PlanSourceContextReceiptV1):
                    from .plan_source_context import require_graph
                    receipt = require_graph(receipt)
                if event.graph_revision != receipt.graph_authority.graph_revision:
                    raise ApplicationStateValidationError("Graph operation event must use the frozen Graph revision")
            source_observations: list[TraceSourcePassage] = []
            if isinstance(event, ValidatedSourceReadEventV2):
                source_observations = _validate_source_passage_observations(
                    execution, event, source_passages, trace_active=trace_active,
                    trace_capture_status=trace_capture_status,
                )
            elif source_passages:
                raise ApplicationStateValidationError("passage observations require a validated source-read event")
            from .types import BuildWriterEvidenceSelectionV1
            if isinstance(event, BuildWriterEvidenceSelectionV1):
                from .writer_evidence_selection import validate_selection_proof
                captured = conn.execute(
                    "SELECT payload FROM agent.turn_context_trace WHERE turn_id=%s AND attempt=%s",
                    (turn.turn_id, turn.attempt),
                ).fetchone()
                try:
                    validate_selection_proof(turn, event, captured[0] if captured else {}, writer_selection_proof)
                except (ValueError, KeyError, TypeError, AttributeError) as exc:
                    raise ApplicationStateValidationError(str(exc)) from exc
            events = [*execution.events, *([native_inclusion] if native_inclusion is not None else []), *produced,
                *([section_inclusion] if section_inclusion is not None else []),
                *([play_body_inclusion] if play_body_inclusion is not None else [])]
            try:
                if opening_checkpoint is not None:
                    with measure("first_jev_send_prospective_validation"):
                        updated_execution = self._validate_pending_retrieval_suffix(conn, turn, (event,))
                elif type(execution) in (SurfaceNativeExecutionV1, BuildPendingExecutionV1):
                    with measure("first_jev_send_prospective_validation"):
                        updated_execution = self._bind_execution_append(turn.graph_context_receipt,
                            execution.model_copy(update={"events": events}))
                else:
                    execution_type = type(execution)
                    updated_execution = execution_type.model_validate_json(json.dumps(
                        execution.model_dump(mode="json", by_alias=True)
                        | {"events": [e.model_dump(mode="json", by_alias=True) for e in events]}
                    ))
                    if turn.graph_context_receipt is not None:
                        validate_related_recap_context_scope(
                            turn.graph_context_receipt, updated_execution
                        )
                        validate_selected_source_binding(turn.graph_context_receipt, updated_execution)
            except ValueError as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
            with measure("first_jev_send_update_and_readback"):
                from .native_reads import (_NativeReadOperation, authorize_body_reads_locked,
                    authorize_body_search_locked, authorize_direct_sources_locked,
                    authorize_initial_source_search_locked, authorize_read)
                from .native_play_source_settlement import NativePlaySourceStartedV1

                starts_source_checkpoint = (
                    (type(event) is NativePlaySourceStartedV1 and type(self) is AgentConversationService)
                    or type(native_source_materializer) is _NativeReadOperation
                    and native_source_materializer.producer in (
                        authorize_read, authorize_body_search_locked, authorize_initial_source_search_locked,
                        authorize_body_reads_locked, authorize_direct_sources_locked)
                )
                from .native_retrieval import NativePlanAuthorScopeAuthorizedV1, NativePlanOpeningAuthorizedV1

                work_checkpoint = opening_checkpoint[1] if opening_checkpoint is not None else None
                retain_work_checkpoint = False
                if (type(_checkpoint_handoff) is NativeCheckpointHandoff
                        and type(event) is BuildRequestedWorkResolutionV1
                        and type(execution) is SurfaceNativeExecutionV1
                        and uses_build_source_observation(execution)
                        and type(_runtime_view) is Turn and _runtime_view is not turn and _runtime_view == turn):
                    from .build_source_free import pending_work_requests_evidence
                    from .build_intentional_response import is_anchored_discussion
                    retain_work_checkpoint = (is_anchored_discussion(event)
                        or pending_work_requests_evidence(event, execution.policy, allow_missing_target=True))
                    if retain_work_checkpoint and work_checkpoint is None:
                        work_checkpoint = repo.capture_retrieval_checkpoint(conn, turn)
                if work_checkpoint is not None:
                    updated, checkpoint = repo.append_retrieval_checkpoint_with_image(
                        conn, turn, updated_execution, guarded_image=work_checkpoint)
                    if updated is not None and retain_work_checkpoint:
                        if checkpoint is None:
                            raise ApplicationStateIntegrityError('Work resolution has no committed checkpoint image')
                        committed = (updated, checkpoint)
                        updated = _detach_retrieval_suffix(updated, _runtime_view)
                elif (_connection is not None and _claimed_draft_turn is turn
                        and type(event) is BuildDraftContextCapturedV1):
                    updated = repo.acknowledge_plan_opening_outcome(conn, turn, updated_execution)
                elif (
                    type(self) is AgentConversationService and type(turn) is Turn
                    and turn.completion is None and type(event) is ProviderOutcomeEventV1
                    and event.outcome in {"sdk_entered", "response_received"}
                    and any(type(auth) in (NativePlanAuthorScopeAuthorizedV1, NativePlanOpeningAuthorizedV1)
                            and auth.provider_attempt_id == event.provider_attempt_id
                            for auth in execution.events)
                ):
                    updated = repo.acknowledge_plan_opening_outcome(conn, turn, updated_execution)
                elif (type(execution) is SurfaceNativeExecutionV1
                        and type(execution.policy.action) in (NativeBuildActionV1, NativePlayActionV1)
                        and starts_source_checkpoint):
                    updated = repo.append_retrieval_checkpoint(conn, turn, updated_execution, start_checkpoint=True)
                else:
                    updated = self._persist_execution_append(
                        conn, world_id=world_id, turn_id=turn_id,
                        expected_revision=expected_revision, execution=updated_execution,
                        locked_turn=turn if (native_source_materializer is None
                            or type(native_source_materializer) is _NativeReadOperation) else None,
                    )
            if (
                updated is not None and isinstance(event, ValidatedSourceReadEventV2)
                and trace_active and source_observations
            ):
                persisted = append_source_passages_locked(
                    conn, world_id=world_id, turn_id=turn_id, attempt=expected_attempt,
                    event_id=event.event_id, passages=source_observations,
                )
                if persisted is None:
                    raise ApplicationStateIntegrityError("active context trace disappeared during source read")
        if updated is None:
            raise ApplicationStateConflictError("Graph execution append lost its claim fence")
        if committed is not None:
            _checkpoint_handoff.committed = committed
        return updated, True

    def append_validated_graph_operation(
        self, world_id: str, conversation_id: UUID, turn_id: UUID, *,
        expected_revision: int, expected_attempt: int,
        operation_event: ValidatedGraphOperationEventV1 | ValidatedGraphOperationEventV3,
    ) -> tuple[Turn, bool]:
        return self._append_graph_execution_event(
            world_id, conversation_id, turn_id, expected_revision=expected_revision,
            expected_attempt=expected_attempt, event=operation_event, duplicate_key="operation_id",
        )

    def extend_source_scope(
        self, world_id: str, conversation_id: UUID, turn_id: UUID, *,
        expected_revision: int, expected_attempt: int,
        extension: SourceScopeExtensionEventV3,
    ) -> tuple[Turn, bool]:
        """Admit only exact earlier parent-validated origin pins under the live claim."""
        return self._append_graph_execution_event(
            world_id, conversation_id, turn_id, expected_revision=expected_revision,
            expected_attempt=expected_attempt, event=extension, duplicate_key="event_id",
        )

    def authorize_provider_attempt(
        self, world_id: str, conversation_id: UUID, turn_id: UUID, *,
        expected_revision: int, expected_attempt: int,
        provider_attempt_event: ProviderAttemptAuthorizedEventV1,
    ) -> tuple[Turn, bool]:
        """A True result is a fresh durable one-shot dispatch authorization."""
        return self._append_graph_execution_event(
            world_id, conversation_id, turn_id, expected_revision=expected_revision,
            expected_attempt=expected_attempt, event=provider_attempt_event,
            duplicate_key="provider_attempt_id",
        )

    def authorize_native_writer(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, expected_rules_revision, authorization,
            prepared_request_json, work_proof, authoring_reservation=None,
            anchored_reference_access=None, build_suggestion_access=None, creative_access=None) -> tuple[Turn, bool, RulesLedgerRecordV1]:
        """Return the shared writer and its Rules input after atomic admission commits."""
        from .native_execution import NativeWriterAuthorizedV1, NATIVE_WRITER_TYPES
        if type(authorization) not in NATIVE_WRITER_TYPES:
            raise ApplicationStateValidationError("The concrete shared writer authorization is required")
        arguments = dict(expected_revision=expected_revision, expected_attempt=expected_attempt,
            event=authorization, duplicate_key='provider_attempt_id',
            plan_authoring_reservation=authoring_reservation, anchored_reference_access=anchored_reference_access,
            build_suggestion_access=build_suggestion_access,
            creative_access=creative_access,
            native_writer_proof=dict(prepared_request_json=prepared_request_json,work_proof=work_proof,
                expected_rules_revision=expected_rules_revision))
        from .native_execution import NativeBuildWriterAuthorizedV2
        if type(authorization) is not NativeBuildWriterAuthorizedV2:
            return self._append_graph_execution_event(world_id, conversation_id, turn_id, **arguments)
        from .retained_conversation import admission
        with unit_of_work(_ready_dsn()) as conn:
            retained = conn.execute(
                "SELECT 1 FROM agent.turn WHERE world_id=%s AND turn_id=%s "
                "AND graph_context_execution @? "
                "'$.events[*] ? (@.kind == \"build_prior_body_evidence_admitted_v2\" "
                "|| @.kind == \"build_prior_body_evidence_admitted_v3\")'",
                (world_id, turn_id),
            ).fetchone()
            if retained:
                pointer = repo.lock_world_state(conn, world_id)
                conversation = repo.lock_conversation(conn, world_id, conversation_id)
                current = repo.lock_turn(conn, world_id, turn_id)
                value = admission(current.graph_context_execution) if current is not None else None
                if (pointer is None or pointer.active_conversation_id != conversation_id
                        or conversation is None or conversation.status != "active"
                        or value is None or pointer.revision != value.pointer_revision):
                    raise ApplicationStateConflictError("Retained writer lost its active conversation fence")
                return self._append_graph_execution_event(world_id, conversation_id, turn_id,
                    _connection=conn, **arguments)
        return self._append_graph_execution_event(world_id, conversation_id, turn_id, **arguments)

    def authorize_plan_jev_writer(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, authorization, producer_proof, authoring_reservation=None):
        from .types import PlanJevWriterAuthorizedV1
        if not isinstance(authorization, PlanJevWriterAuthorizedV1):
            raise ApplicationStateValidationError("Typed Plan Jev writer authorization required")
        return self._append_graph_execution_event(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            event=authorization, duplicate_key="provider_attempt_id", plan_jev_writer_proof=producer_proof,plan_authoring_reservation=authoring_reservation)

    def authorize_plan_intent_with_prompt(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, authorization, producer_proof, trace_id, prompt, authorized):
        from .context_trace_store import append_opening_prompt_locked
        from .native_retrieval import NativePlanAuthorScopeAuthorizedV1

        if (type(authorization) is not NativePlanAuthorScopeAuthorizedV1
                or authorization.intent_opening is not True or authorization.sequence != 0
                or authorization.provider_attempt_id != prompt.provider_attempt_id
                or len(producer_proof["request_json"].encode()) != prompt.payload_utf8_bytes):
            raise ApplicationStateValidationError("Plan intent prompt differs from its opening")
        with _execution_append_transaction(lambda _: nullcontext(),
                validate_transaction=self._validate_transaction) as conn:
            turn, fresh = self._append_graph_execution_event(world_id, conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt,
                event=authorization, duplicate_key="provider_attempt_id",
                plan_jev_input_proof=producer_proof, _connection=conn)
            if not fresh:
                raise ApplicationStateConflictError("Plan intent authorization is already committed")
            trace = append_opening_prompt_locked(conn, turn, trace_id, prompt, authorized)
        return turn, fresh, trace

    def authorize_plan_jev_provider(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, authorization, producer_proof):
        from .types import PlanJevProviderAuthorizedV1
        if not isinstance(authorization, PlanJevProviderAuthorizedV1):
            raise ApplicationStateValidationError("Typed Plan Jev authorization required")
        return self._append_graph_execution_event(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            event=authorization, duplicate_key="provider_attempt_id", plan_jev_input_proof=producer_proof)

    def record_plan_jev_retrieval_selection(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, selection, producer_proof, revision_access=None,
            revision_readers=None):
        from .types import PlanJevRetrievalSelectionV1
        if not isinstance(selection, PlanJevRetrievalSelectionV1):
            raise ApplicationStateValidationError("Typed Plan Jev selection required")
        return self._append_graph_execution_event(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            revision_access=revision_access, revision_readers=revision_readers,
            event=selection, duplicate_key="event_id", plan_jev_selection_proof=producer_proof)

    def record_plan_requested_work_selection(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, selection, producer_proof):
        from .types import PlanRequestedWorkSelectedV1
        if not isinstance(selection, PlanRequestedWorkSelectedV1):
            raise ApplicationStateValidationError('Typed Plan requested-work selection required')
        return self._append_graph_execution_event(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            event=selection, duplicate_key='event_id', plan_jev_selection_proof=producer_proof)

    def record_plan_author_scope_observation(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, observation, producer_proof, revision_access=None, revision_readers=None):
        from .native_plan_opening import NativePlanAuthorScopeObservedV1
        if type(observation) is not NativePlanAuthorScopeObservedV1:
            raise ApplicationStateValidationError('Typed Plan author-scope observation required')
        return self._append_graph_execution_event(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            event=observation, duplicate_key='event_id', plan_jev_selection_proof=producer_proof,
            revision_access=revision_access, revision_readers=revision_readers)

    def record_build_jev_action_selection(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, selection):
        from .types import BuildJevActionSelectionV1
        if not isinstance(selection, BuildJevActionSelectionV1):
            raise ApplicationStateValidationError("A typed Build selection is required")
        return self._append_graph_execution_event(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            event=selection, duplicate_key="event_id")

    def record_build_requested_work_resolution(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, selection, producer_proof, runtime_view=None, checkpoint_handoff=None):
        from .types import BuildRequestedWorkResolutionV1
        if not isinstance(selection, BuildRequestedWorkResolutionV1):
            raise ApplicationStateValidationError('A typed semantic resolution is required')
        return self._append_graph_execution_event(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            event=selection, duplicate_key='event_id', requested_work_proof=producer_proof,
            _checkpoint_handoff=checkpoint_handoff, _runtime_view=runtime_view)

    def record_build_reviewed_action_selection(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, selection):
        from .types import BuildReviewedActionSelectionV1
        if not isinstance(selection, BuildReviewedActionSelectionV1):
            raise ApplicationStateValidationError("A typed reviewed selection is required")
        return self._append_graph_execution_event(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            event=selection, duplicate_key="event_id")

    def record_world_sheet_read(self, world_id, conversation_id, turn_id, *,
                                expected_revision, expected_attempt, event, authorize):
        from .world_statblock_selection import WorldSheetRead

        if type(event) is not WorldSheetRead:
            raise ApplicationStateValidationError("Expected a World sheet read")
        return self._append_graph_execution_event(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            event=event, duplicate_key="event_id", sheet_authorize=authorize)

    def record_world_session_read(self, world_id, conversation_id, turn_id, *,
                                  expected_revision, expected_attempt, event, authorize):
        from .world_session_selection import WorldSessionRead

        if type(event) is not WorldSessionRead:
            raise ApplicationStateValidationError("Expected a World session read")
        return self._append_graph_execution_event(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            event=event, duplicate_key="event_id", session_authorize=authorize)

    def record_play_source_preparation(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, event):
        from .native_play_source_settlement import NativePlaySourceSettledV1, NativePlaySourceStartedV1

        if type(event) not in (NativePlaySourceStartedV1, NativePlaySourceSettledV1):
            raise ApplicationStateValidationError("Play source preparation requires a typed event")
        return self._append_graph_execution_event(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            event=event, duplicate_key="event_id")

    def record_build_plan_output_contract(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, event):
        from .types import BuildPlanOutputContractV1
        if not isinstance(event, BuildPlanOutputContractV1):
            raise ApplicationStateValidationError('A typed plan output contract is required')
        return self._append_graph_execution_event(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            event=event, duplicate_key='event_id')

    def record_build_world_read_selection(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, selection, producer_proof):
        from .types import BuildWorldReadSelectionV1
        if not isinstance(selection, BuildWorldReadSelectionV1):
            raise ApplicationStateValidationError("A typed Build World selection is required")
        return self._append_graph_execution_event(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            event=selection, duplicate_key="event_id", build_world_selection_proof=producer_proof)

    def record_build_writer_evidence_selection(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, selection, producer_proof=None):
        from .types import BuildWriterEvidenceSelectionV1
        if not isinstance(selection, BuildWriterEvidenceSelectionV1):
            raise ApplicationStateValidationError("A typed writer evidence selection is required")
        return self._append_graph_execution_event(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            event=selection, duplicate_key="event_id", writer_selection_proof=producer_proof)

    def record_provider_outcome(
        self, world_id: str, conversation_id: UUID, turn_id: UUID, *,
        expected_revision: int, expected_attempt: int,
        outcome: ProviderOutcomeEventV1,
        opening_authorization=None,
        measure=None,
    ) -> tuple[Turn, bool]:
        return self._append_graph_execution_event(
            world_id, conversation_id, turn_id, expected_revision=expected_revision,
            expected_attempt=expected_attempt, event=outcome, duplicate_key="event_id",
            opening_authorization=opening_authorization, _measure=measure,
        )

    def record_build_section_inclusion(
        self, world_id: str, conversation_id: UUID, turn_id: UUID, *,
        expected_revision: int, expected_attempt: int, inclusion: BuildSectionProviderInclusionV1,
    ) -> tuple[Turn, bool]:
        return self._append_graph_execution_event(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            event=inclusion, duplicate_key="event_id")

    def _append_native_read_operation(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, producer, authorize_current_access=None,
            checkpoint_handoff=None, runtime_view=None, conclude_if_terminal=False, **arguments):
        if authorize_current_access is not None:
            return self._pending_native_read_operation(world_id, conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt, producer=producer,
                authorize_current_access=authorize_current_access, checkpoint_handoff=checkpoint_handoff,
                runtime_view=runtime_view, conclude_if_terminal=conclude_if_terminal, **arguments)
        from .native_reads import _NativeReadOperation
        return self._append_graph_execution_event(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            event=None, duplicate_key="event_id",
            native_source_materializer=_NativeReadOperation(producer, arguments,
                conclude_if_terminal=conclude_if_terminal))

    def authorize_native_read(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, event_id, record_kind, record_ids):
        from .native_reads import authorize_read
        return self._append_native_read_operation(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            producer=authorize_read, event_id=event_id, record_kind=record_kind, record_ids=record_ids)

    def observe_native_read(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, event_id, authorization_event_id, reads, unavailable_ids):
        from .native_reads import observe_read
        return self._append_native_read_operation(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            producer=observe_read, event_id=event_id, authorization_event_id=authorization_event_id,
            reads=reads, unavailable_ids=unavailable_ids)

    def authorize_pending_build_writer(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, expected_rules_revision, authorization,
            prepared_request_json, work_proof, authorize_current_access, checkpoint_handoff=None,
            resume_unstarted=False) -> tuple[Turn, bool, RulesLedgerRecordV1]:
        """Return pending writer input and its Rules record after atomic admission."""
        from .native_execution import NativeBuildWriterAuthorizedV2
        from .rules_authority_store import admit_native_writer_input_locked
        if (type(authorization) is not NativeBuildWriterAuthorizedV2
                or any(type(value) is not int or value < 1 for value in (
                    expected_revision, expected_attempt, expected_rules_revision))
                or not isinstance(prepared_request_json, str) or type(work_proof) is not dict
                or not callable(authorize_current_access)):
            raise ApplicationStateValidationError('Pending writer requires its exact input, claim and Rules owner')
        from .build_pending_app_coverage import pending_writer_access_pages
        world_id = _world_id(world_id)
        try:
            authorization = NativeBuildWriterAuthorizedV2.model_validate_json(authorization.model_dump_json(by_alias=True))
        except (ValueError, TypeError, AttributeError) as exc:
            raise ApplicationStateValidationError(str(exc)) from exc
        guarded_prefix = None
        if type(checkpoint_handoff) is NativeCheckpointHandoff:
            from .build_source_free import current_page_only
            from .build_intentional_response import is_anchored_discussion
            from .types import BuildPriorBodyEvidenceAdmittedV3, BuildWriterEvidenceSelectionV2, RelatedPageRead
            from .native_retrieval import NativeReadBatchConcludedV1, NativeRetrievalSelectedV1, NativeRetrievalSelectedV2

            owned = checkpoint_handoff.take(world_id, conversation_id, turn_id, expected_revision, expected_attempt)
            if owned is not None and _locked_pending_append_input(owned[0], authorize_current_access) is not None:
                events = owned[0].graph_context_execution.events
                if events and (is_anchored_discussion(events[-1])
                        or (type(events[-1]) is RelatedPageRead and current_page_only(events))
                        or type(events[-1]) in (
                        BuildWriterEvidenceSelectionV2, BuildPriorBodyEvidenceAdmittedV3, NativeReadBatchConcludedV1,
                        NativeRetrievalSelectedV1, NativeRetrievalSelectedV2)):
                    guarded_prefix = owned
        with _execution_append_transaction(lambda _name: nullcontext()) as conn:
            turn = self._pending_source_turn_locked(conn, world_id, conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt, guarded_prefix=guarded_prefix)
            if authorize_current_access(conn, turn, pending_writer_access_pages(turn)) is not True:
                raise ApplicationStateConflictError('Current App access does not authorize pending writing')
            captured = conn.execute("SELECT payload->>'capture_status' FROM agent.turn_context_trace WHERE turn_id=%s AND attempt=%s",
                (turn.turn_id, turn.attempt)).fetchone()
            if captured is None or captured[0] != 'recording':
                raise ApplicationStateValidationError('Pending writer requires its active protected capture')
            execution = turn.graph_context_execution
            if resume_unstarted:
                if not execution.events or execution.events[-1] != authorization:
                    raise ApplicationStateConflictError('Pending writer has already entered dispatch or changed')
            elif authorization.sequence != len(execution.events):
                raise ApplicationStateConflictError('Pending writer authorization has a stale sequence')
            locked_turn = _locked_pending_append_input(turn, authorize_current_access)
            try:
                prospective, fresh, rules_record = admit_native_writer_input_locked(conn, turn, authorization,
                    expected_revision=expected_rules_revision, prepared_request_json=prepared_request_json,
                    work_proof=work_proof, admitted_prefix=execution if locked_turn is not None else None,
                    owned_prefix=locked_turn is not None)
            except (ValueError, KeyError, TypeError, AttributeError) as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
            if fresh != (not resume_unstarted):
                raise ApplicationStateConflictError('Pending writer requires a fresh one-shot Rules admission')
            if authorize_current_access(conn, turn, pending_writer_access_pages(turn)) is not True:
                raise ApplicationStateConflictError('Current App access changed during pending writer admission')
            if turn.claim_expires_at <= repo.database_clock(conn):
                raise ApplicationStateConflictError('Pending writer claim expired during input verification')
            if resume_unstarted:
                return turn, False, rules_record
            with storage_phase("native_writer_turn_persist"):
                if guarded_prefix is not None:
                    updated, _ = repo.append_retrieval_checkpoint_with_image(
                        conn, turn, prospective, guarded_image=guarded_prefix[1])
                else:
                    updated = self._persist_execution_append(conn, world_id=world_id, turn_id=turn_id,
                        expected_revision=expected_revision, execution=prospective,
                        locked_turn=locked_turn)
            if updated is None:
                raise ApplicationStateConflictError('Pending writer lost its claim before atomic admission')
            return updated, True, rules_record

    def record_pending_build_writer_lifecycle(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, outcome, prepared_request_json=None,
            authorize_current_access):
        """Only a fresh acknowledged SDK entry permits the pending writer send."""
        from . import types as t
        from .native_execution import NativeBuildWriterAuthorizedV2
        if (type(outcome) is not t.ProviderOutcomeEventV1
                or any(type(value) is not int or value < 1 for value in (expected_revision, expected_attempt))
                or not callable(authorize_current_access)
                or (outcome.outcome == 'sdk_entered') != isinstance(prepared_request_json, str)):
            raise ApplicationStateValidationError('Pending writer lifecycle requires its actual SDK/request owner')
        from .build_pending_app_coverage import pending_writer_access_pages
        world_id = _world_id(world_id)
        with _execution_append_transaction(lambda _name: nullcontext()) as conn:
            turn = self._pending_source_turn_locked(conn, world_id, conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt)
            if authorize_current_access(conn, turn, pending_writer_access_pages(turn)) is not True:
                raise ApplicationStateConflictError('Current App access does not authorize pending writer lifecycle')
            from .revision_output import producing_writer
            writer = producing_writer(turn.graph_context_execution)
            if type(writer) is not NativeBuildWriterAuthorizedV2 or outcome.provider_attempt_id != writer.provider_attempt_id:
                raise ApplicationStateValidationError('Pending writer lifecycle differs from its unique authorization')
            previous = [event for event in turn.graph_context_execution.events
                if type(event) is t.ProviderOutcomeEventV1 and event.provider_attempt_id == outcome.provider_attempt_id]
            if any(event.event_id == outcome.event_id for event in turn.graph_context_execution.events):
                raise ApplicationStateConflictError('Pending writer lifecycle event is already admitted')
            if outcome.outcome == 'sdk_entered':
                if previous:
                    raise ApplicationStateConflictError('Pending writer cannot re-enter transport')
                self._validate_pending_prompt(conn, turn, writer, prepared_request_json)
            elif outcome.outcome == 'response_received' and (not outcome.request_id or not outcome.response_sha256):
                raise ApplicationStateValidationError('Pending writer response requires its exact selected text acknowledgement')
            return self._append_pending_checked(conn, turn, outcome, expected_revision,
                authorize_current_access=authorize_current_access)

    def authorize_pending_writer_selection(self, world_id, conversation_id, turn_id, *,
                                           expected_revision, expected_attempt, authorization,
                                           prepared_request_json, initial_request_json,
                                           authorize_current_access, checkpoint_handoff=None, runtime_view=None):
        """Admit exact nonempty selection bytes and original captured dialogue."""
        from . import types as t
        from .writer_evidence_selection import validate_prepared_selection, native_terminal
        from .build_decision_context import validate_prepared
        from .build_pending_app_coverage import pending_writer_access_pages
        from .native_retrieval import NativeReadBatchConcludedV1, NativeRetrievalSelectedV1, NativeRetrievalSelectedV2
        world_id = _world_id(world_id)
        if (type(authorization) is not t.ProviderAttemptAuthorizedEventV5
                or authorization.context_phase != 'writer_selection'
                or type(expected_revision) is not int or expected_revision < 1
                or type(expected_attempt) is not int or expected_attempt < 1
                or not callable(authorize_current_access)):
            raise ApplicationStateValidationError('Pending writer selection requires its exact controller and access owner')
        try:
            authorization = t.ProviderAttemptAuthorizedEventV5.model_validate_json(authorization.model_dump_json(by_alias=True))
        except (ValueError, TypeError, AttributeError) as exc:
            raise ApplicationStateValidationError(str(exc)) from exc
        guarded_prefix = _take_pending_checkpoint(checkpoint_handoff, authorize_current_access,
            world_id, conversation_id, turn_id, expected_revision, expected_attempt,
            final_event_types=(NativeReadBatchConcludedV1, NativeRetrievalSelectedV1, NativeRetrievalSelectedV2))
        with unit_of_work(_ready_dsn()) as conn:
            turn = self._pending_source_turn_locked(conn, world_id, conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt, guarded_prefix=guarded_prefix)
            pages = pending_writer_access_pages(turn)
            if authorize_current_access(conn, turn, pages) is not True:
                raise ApplicationStateConflictError('Current App access does not authorize pending writer selection')
            self._validate_pending_initial_prompt(conn, turn, initial_request_json)
            try:
                trace = conn.execute('SELECT payload FROM agent.turn_context_trace WHERE turn_id=%s AND attempt=%s',
                    (turn.turn_id, turn.attempt)).fetchone()
                validate_prepared(authorization, turn.graph_context_execution, prepared_request_json, host_phase='writer_selection')
                validate_prepared_selection(turn, authorization, prepared_request_json, trace[0] if trace else {},
                    native_terminal(turn), pending_initial_request_json=initial_request_json)
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
            if authorize_current_access(conn, turn, pages) is not True:
                raise ApplicationStateConflictError('Current App access changed during pending selection proof')
            if turn.claim_expires_at <= repo.database_clock(conn):
                raise ApplicationStateConflictError('Pending writer selection claim expired during proof')
            prior = [e for e in turn.graph_context_execution.events if e.event_id == authorization.event_id]
            if prior:
                if len(prior) == 1 and prior[0] == authorization:
                    return turn, False
                raise ApplicationStateConflictError('Pending writer selection reused a changed authorization')
            updated, fresh, committed = self._append_pending_checkpoint_step(conn, turn, authorization,
                expected_revision, authorize_current_access=authorize_current_access, guarded_prefix=guarded_prefix,
                checkpoint_handoff=checkpoint_handoff, runtime_view=runtime_view)
        if committed is not None:
            checkpoint_handoff.committed = committed
        return updated, fresh

    def record_pending_build_writer_selection(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, selection, producer_proof, authorize_current_access,
            checkpoint_handoff=None, runtime_view=None):
        """Close actual pending evidence against its prepared producer and trace."""
        from . import types as t
        from .writer_evidence_selection import validate_selection_proof, native_work_terminal
        if (type(selection) is not t.BuildWriterEvidenceSelectionV2
                or type(expected_revision) is not int or expected_revision < 1
                or type(expected_attempt) is not int or expected_attempt < 1
                or (selection.mode == 'empty_catalog' and producer_proof is not None)
                or (selection.mode == 'jev' and not isinstance(producer_proof, dict))
                or not callable(authorize_current_access)):
            raise ApplicationStateValidationError('Pending selection requires its exact prepared-input owner')
        from .build_pending_app_coverage import pending_writer_access_pages
        world_id = _world_id(world_id)
        owned = _take_pending_checkpoint(checkpoint_handoff, authorize_current_access,
            world_id, conversation_id, turn_id, expected_revision, expected_attempt)
        guarded_prefix = _pending_provider_checkpoint(owned, selection.controller_attempt_id,
            prior_outcomes=('sdk_entered', 'response_received')) if selection.mode == 'jev' else None
        if (selection.mode == 'empty_catalog' and owned is not None
                and owned[0].graph_context_execution.events
                and type(owned[0].graph_context_execution.events[-1]) is t.BuildPriorBodyEvidenceAdmittedV3):
            guarded_prefix = owned
        with unit_of_work(_ready_dsn()) as conn:
            turn = self._pending_source_turn_locked(conn, world_id, conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt, guarded_prefix=guarded_prefix)
            if authorize_current_access(conn, turn, pending_writer_access_pages(turn)) is not True:
                raise ApplicationStateConflictError('Current App access does not authorize retained writer selection')
            if (selection.terminal_disposition != native_work_terminal(turn)
                    or selection.terminal_disposition is None):
                raise ApplicationStateValidationError('Pending writer selection has no admitted work terminal')
            captured = conn.execute('SELECT payload FROM agent.turn_context_trace WHERE turn_id=%s AND attempt=%s',
                (turn.turn_id, turn.attempt)).fetchone()
            try:
                if selection.mode == 'jev':
                    self._validate_pending_initial_prompt(conn, turn, producer_proof.get('initial_request_json'))
                validate_selection_proof(turn, selection, captured[0] if captured else {}, producer_proof)
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
            if authorize_current_access(conn, turn, pending_writer_access_pages(turn)) is not True:
                raise ApplicationStateConflictError('Current App access changed during retained selection')
            updated, fresh, committed = self._append_pending_checkpoint_step(conn, turn, selection, expected_revision,
                authorize_current_access=authorize_current_access, guarded_prefix=guarded_prefix,
                checkpoint_handoff=checkpoint_handoff, runtime_view=runtime_view)
        if committed is not None:
            checkpoint_handoff.committed = committed
        return updated, fresh

    def _append_pending_checkpoint_step(self, conn, turn, event, expected_revision, *,
                                         authorize_current_access, guarded_prefix=None,
                                         checkpoint_handoff=None, runtime_view=None):
        from .native_execution import SurfaceNativeExecutionV1

        if (type(turn.graph_context_execution) is SurfaceNativeExecutionV1
                and _locked_pending_append_input(turn, authorize_current_access) is not None):
            guarded_image = guarded_prefix[1] if guarded_prefix is not None else None
            if type(checkpoint_handoff) is NativeCheckpointHandoff and (
                    runtime_view is None or (type(runtime_view) is Turn and runtime_view is not turn and runtime_view == turn)):
                return self._append_pending_retrieval_suffix(conn, turn, (event,),
                    guarded_image=guarded_image, retain_checkpoint=True, runtime_view=runtime_view)
            updated, fresh = self._append_pending_retrieval_suffix(conn, turn, (event,), guarded_image=guarded_image)
        else:
            updated, fresh = self._append_pending_checked(conn, turn, event, expected_revision,
                authorize_current_access=authorize_current_access)
        return updated, fresh, None

    def admit_pending_build_prior_body_evidence(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, event_id, authorize_current_access,
            checkpoint_handoff=None, runtime_view=None):
        """Freeze existing App conversation under its current pointer and claim."""
        from . import types as t
        from .native_corpus import prior_conversation_work
        from .build_source_free import build_observations, pending_conversation_route_can_admit
        from .retained_conversation import capture
        world_id = _world_id(world_id)
        if (type(event_id) is not UUID or type(expected_revision) is not int or expected_revision < 1
                or type(expected_attempt) is not int or expected_attempt < 1
                or not callable(authorize_current_access)):
            raise ApplicationStateValidationError('Pending retained context requires its exact host and App access owner')
        guarded_prefix = _take_pending_checkpoint(checkpoint_handoff, authorize_current_access,
            world_id, conversation_id, turn_id, expected_revision, expected_attempt,
            final_event_types=(t.BuildRequestedWorkResolutionV1,))
        with unit_of_work(_ready_dsn()) as conn:
            turn = self._pending_source_turn_locked(conn, world_id, conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt, guarded_prefix=guarded_prefix)
            if authorize_current_access(conn, turn, None) is not True:
                raise ApplicationStateConflictError('Current App access does not authorize retained conversation')
            if turn.claim_expires_at <= repo.database_clock(conn):
                raise ApplicationStateConflictError('Pending claim expired before retained capture')
            execution, receipt = turn.graph_context_execution, turn.graph_context_receipt
            work = prior_conversation_work(execution.events, allow_discussion=True)
            if work is None or not pending_conversation_route_can_admit(receipt, execution):
                raise ApplicationStateValidationError('Pending retained context requires source-free conversation work')
            prior = [event for event in execution.events if type(event) is t.BuildPriorBodyEvidenceAdmittedV3]
            if prior:
                if len(prior) != 1 or prior[0].event_id != event_id or prior[0].work_event_id != work.event_id:
                    raise ApplicationStateConflictError('Pending conversation already has its retained closure')
                return turn, False
            try:
                turns, seed = repo.list_retained_build_turns(conn, turn)
                # Pending discussion and page review both require the V3 closure.
                event = capture(turn, turns, seed=seed, event_id=event_id, work_event_id=work.event_id,
                    pointer_revision=build_observations(receipt)[1].pointer_revision,
                    authorize_authored=_retained_authored_authorizer(conn, world_id),
                    discussion=True)
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
            if authorize_current_access(conn, turn, None) is not True:
                raise ApplicationStateConflictError('Current App access changed during retained capture')
            updated, fresh, committed = self._append_pending_checkpoint_step(conn, turn, event, expected_revision,
                authorize_current_access=authorize_current_access, guarded_prefix=guarded_prefix,
                checkpoint_handoff=checkpoint_handoff, runtime_view=runtime_view)
        if committed is not None:
            checkpoint_handoff.committed = committed
        return updated, fresh

    def admit_build_prior_body_evidence(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, event_id):
        from .native_corpus import conversation_route_can_admit, prior_conversation_work
        from .native_reads import _owner
        from .retained_conversation import capture

        def produce(conn, current):
            receipt, execution = _owner(current)
            work = prior_conversation_work(execution.events, allow_discussion=True)
            pointer = repo.get_world_state(conn, current.world_id)
            if (work is None or not conversation_route_can_admit(receipt, execution)
                    or pointer is None or pointer.active_conversation_id != current.conversation_id):
                raise ValueError("Retained context requires the current Build conversation")

            turns, seed = repo.list_retained_build_turns(conn, current)
            return capture(current, turns, seed=seed,
                event_id=event_id, work_event_id=work.event_id,
                pointer_revision=pointer.revision,
                authorize_authored=_retained_authored_authorizer(conn, current.world_id),
                discussion=work.requested_work == "discuss")

        # Match reset's World -> conversation -> turn lock order. Holding only
        # the turn would let a reset race the pointer check or deadlock later.
        world_id = _world_id(world_id)
        with unit_of_work(_ready_dsn()) as conn:
            pointer = repo.lock_world_state(conn, world_id)
            conversation = repo.lock_conversation(conn, world_id, conversation_id)
            if (pointer is None or pointer.active_conversation_id != conversation_id
                    or conversation is None or conversation.status != "active"):
                raise ApplicationStateConflictError("Retained context lost its active conversation")
            return self._append_graph_execution_event(world_id, conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt,
                event=None, duplicate_key="event_id", native_source_materializer=produce,
                _connection=conn)

    def capture_native_authored_references(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, event_id):
        from .authored_graph_references import capture_native_input
        return self._append_native_read_operation(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            producer=capture_native_input, event_id=event_id)

    def authorize_native_authored_reference(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, event_id, node_id):
        from .authored_graph_references import authorize_native_reference
        return self._append_native_read_operation(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            producer=authorize_native_reference, event_id=event_id, node_id=node_id)

    def observe_native_authored_reference(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, event_id, authorization_event_id, materialize):
        from .authored_graph_references import observe_native_reference
        return self._append_native_read_operation(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            producer=observe_native_reference, event_id=event_id,
            authorization_event_id=authorization_event_id, materialize=materialize)

    def observe_native_authored_source(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, event_id, reference_index, materialize):
        from .authored_graph_references import observe_native_source_reference
        return self._append_native_read_operation(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            producer=observe_native_source_reference, event_id=event_id,
            reference_index=reference_index, materialize=materialize)

    def authorize_native_direct_sources(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, grants, authorize_current_access=None,
            checkpoint_handoff=None, runtime_view=None):
        from .native_reads import authorize_direct_sources_locked
        return self._append_native_read_operation(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            authorize_current_access=authorize_current_access, checkpoint_handoff=checkpoint_handoff,
            runtime_view=runtime_view, producer=authorize_direct_sources_locked, grants=grants)

    def observe_native_direct_source(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, event_id, authorization_event_id, read):
        from .native_reads import observe_direct_source_locked
        return self._append_native_read_operation(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            producer=observe_direct_source_locked, event_id=event_id,
            authorization_event_id=authorization_event_id, read=read)

    def observe_native_direct_sources(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, reads, authorize_current_access=None,
            checkpoint_handoff=None, runtime_view=None, authorize_following_search=False, following_passage_handles=()):
        from .native_reads import observe_direct_sources_locked
        following = {'authorize_following_search': authorize_following_search} if authorize_following_search is not False else {}
        if following_passage_handles != ():
            following['following_passage_handles'] = following_passage_handles
        return self._append_native_read_operation(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            authorize_current_access=authorize_current_access, checkpoint_handoff=checkpoint_handoff,
            runtime_view=runtime_view, producer=observe_direct_sources_locked, reads=reads, **following)

    def conclude_native_read_batch(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, event_id, selection_event_id,
            exhausted_continuation=None, scheduler_stop=None, authorize_current_access=None,
            checkpoint_handoff=None, runtime_view=None):
        from .native_batch_completion import conclude_selected_batch
        if authorize_current_access is not None and exhausted_continuation is not None:
            raise ApplicationStateValidationError('Build closure requires its selected batch proof')
        return self._append_native_read_operation(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            authorize_current_access=authorize_current_access, checkpoint_handoff=checkpoint_handoff,
            runtime_view=runtime_view,
            producer=conclude_selected_batch, event_id=event_id, selection_event_id=selection_event_id,
            exhausted_continuation=exhausted_continuation,
            **({'scheduler_stop': scheduler_stop} if scheduler_stop is not None else {}))

    def authorize_initial_native_source_search(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, event_id, authorize_current_access=None,
            checkpoint_handoff=None, runtime_view=None):
        from .native_reads import authorize_initial_source_search_locked
        return self._append_native_read_operation(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            authorize_current_access=authorize_current_access, checkpoint_handoff=checkpoint_handoff,
            runtime_view=runtime_view,
            producer=authorize_initial_source_search_locked, event_id=event_id)

    def authorize_native_plan_request_search(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, event_id):
        from .native_reads import authorize_request_source_search_locked
        return self._append_native_read_operation(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            producer=authorize_request_source_search_locked, event_id=event_id)

    def authorize_native_body_search(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, event_id, authorize_current_access=None,
            checkpoint_handoff=None, runtime_view=None):
        from .native_reads import authorize_body_search_locked
        return self._append_native_read_operation(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            authorize_current_access=authorize_current_access, checkpoint_handoff=checkpoint_handoff,
            runtime_view=runtime_view,
            producer=authorize_body_search_locked, event_id=event_id)

    def observe_native_body_search(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, event_id, authorization_event_id, capture,
            authorize_current_access=None, checkpoint_handoff=None, runtime_view=None):
        from .native_reads import observe_body_search_locked
        return self._append_native_read_operation(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            authorize_current_access=authorize_current_access, checkpoint_handoff=checkpoint_handoff,
            runtime_view=runtime_view, producer=observe_body_search_locked, event_id=event_id,
            authorization_event_id=authorization_event_id, capture=capture)

    def authorize_native_body_reads(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, grants, authorize_current_access=None,
            checkpoint_handoff=None, runtime_view=None):
        from .native_reads import authorize_body_reads_locked
        return self._append_native_read_operation(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            authorize_current_access=authorize_current_access, checkpoint_handoff=checkpoint_handoff,
            runtime_view=runtime_view,
            producer=authorize_body_reads_locked, grants=grants)

    def observe_native_body_reads(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, reads, read=None, capture=None, authorize_current_access=None,
            checkpoint_handoff=None, runtime_view=None, conclude_if_terminal=False):
        from .native_reads import observe_body_reads_locked
        if authorize_current_access is not None and read is not None:
            raise ApplicationStateValidationError('Build body observations require detached source captures')
        if type(conclude_if_terminal) is not bool or (conclude_if_terminal and (type(capture) is not tuple or read is not None)):
            raise ApplicationStateValidationError('Terminal passage closure requires detached body outcomes')
        return self._append_native_read_operation(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            authorize_current_access=authorize_current_access, checkpoint_handoff=checkpoint_handoff,
            runtime_view=runtime_view, conclude_if_terminal=conclude_if_terminal,
            producer=observe_body_reads_locked, reads=reads, read=read, capture=capture)

    def authorize_native_source_section(
        self, world_id: str, conversation_id: UUID, turn_id: UUID, *, expected_revision: int,
        expected_attempt: int, event_id: UUID, read_id: UUID, catalog_event_id: UUID, section_id: str,
    ) -> tuple[Turn, bool]:
        from .native_source_sections import authorize_section_locked
        return self._append_graph_execution_event(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt, event=None, duplicate_key="event_id",
            native_source_materializer=lambda conn, turn: authorize_section_locked(conn, turn,
                event_id=event_id, read_id=read_id, catalog_event_id=catalog_event_id, section_id=section_id))

    def materialize_native_source_section(
        self, world_id: str, conversation_id: UUID, turn_id: UUID, *, expected_revision: int,
        expected_attempt: int, event_id: UUID, read_id: UUID, material,
    ):
        from .native_source_sections import materialize_section_locked
        observed = []
        def produce(conn, turn):
            event = materialize_section_locked(conn, turn, event_id=event_id, read_id=read_id, material=material)
            observed.append(event)
            return event
        turn, fresh = self._append_graph_execution_event(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt, event=None,
            duplicate_key="event_id", native_source_materializer=produce)
        return turn, fresh, observed[0]

    def materialize_native_source_catalog(
        self, world_id: str, conversation_id: UUID, turn_id: UUID, *,
        expected_revision: int, expected_attempt: int, navigation_id: UUID, event_id: UUID,
    ):
        from .native_source_catalog import materialize_catalog_locked
        material = []
        def produce(conn, turn):
            event, body = materialize_catalog_locked(conn, turn,
                navigation_id=navigation_id, event_id=event_id)
            material.append(body)
            return event
        turn, fresh = self._append_graph_execution_event(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            event=None, duplicate_key="event_id", native_source_materializer=produce)
        return turn, fresh, material[0] if fresh else None

    def authorize_corpus_source_search(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, authorization):
        from .corpus_source_search import validate_search_authorization
        from .types import CorpusSourceSearchAuthorizedV1
        if not isinstance(authorization, CorpusSourceSearchAuthorizedV1):
            raise ApplicationStateValidationError('Corpus search requires its exact authorization')
        def produce(conn, turn):
            for prior in turn.graph_context_execution.events:
                if prior.event_id == authorization.event_id:
                    if prior != authorization:
                        raise ApplicationStateConflictError('Corpus search identity was reused with changed content')
                    return prior
            validate_search_authorization(turn, authorization)
            return authorization
        return self._append_graph_execution_event(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            event=None, duplicate_key='event_id', native_source_materializer=produce)

    def record_corpus_source_search(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, observation):
        from .types import CorpusSourceSearchObservedV1
        if not isinstance(observation, CorpusSourceSearchObservedV1):
            raise ApplicationStateValidationError('Corpus search requires its exact observation')
        return self._append_graph_execution_event(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            event=None, duplicate_key='event_id', native_source_materializer=lambda conn, turn: observation)

    def authorize_native_source_navigation(
        self, world_id: str, conversation_id: UUID, turn_id: UUID, *,
        expected_revision: int, expected_attempt: int, authorization,
    ) -> tuple[Turn, bool]:
        from .types import NativeSourceNavigationAuthorizedV1
        if not isinstance(authorization, NativeSourceNavigationAuthorizedV1):
            raise ApplicationStateValidationError("Native navigation requires its exact authorization event")
        return self._append_graph_execution_event(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            event=authorization, duplicate_key="event_id")

    def authorize_build_section_read(
        self, world_id: str, conversation_id: UUID, turn_id: UUID, *,
        expected_revision: int, expected_attempt: int,
        authorization: BuildSectionReadAuthorizationV1,source_markdown: str | None = None,
    ) -> tuple[Turn, bool]:
        return self._append_graph_execution_event(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            event=authorization, duplicate_key="read_id",build_source_markdown=source_markdown)

    def record_build_draft_inclusion(self, world_id: str, conversation_id: UUID, turn_id: UUID, *,
        expected_revision: int, expected_attempt: int, inclusion, prepared_request_json: str):
        from .types import BuildDraftProviderInclusionV1
        if not isinstance(inclusion, BuildDraftProviderInclusionV1):
            raise ApplicationStateValidationError("Working draft inclusion requires its typed event")
        return self._append_graph_execution_event(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            event=inclusion, duplicate_key="event_id",
            build_draft_provider_request_json=prepared_request_json)

    def record_build_saved_statblock(self, world_id, conversation_id, turn_id, *,
                                     expected_revision, expected_attempt, event, materializer):
        from .build_saved_statblock import BuildSavedStatblockReadV1
        if not isinstance(event, BuildSavedStatblockReadV1):
            raise ApplicationStateValidationError("Saved statblock read requires its typed event")
        return self._append_graph_execution_event(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            event=event, duplicate_key="event_id", saved_statblock_materializer=materializer)

    def record_plan_page_catalog(self, world_id, conversation_id, turn_id, *,
                                 expected_revision, expected_attempt, event):
        from .build_related_pages import PlanPageCatalogObservedV1

        if type(event) is not PlanPageCatalogObservedV1:
            raise ApplicationStateValidationError("Plan page catalog requires its typed observation")
        return self._append_graph_execution_event(
            world_id, conversation_id, turn_id, expected_revision=expected_revision,
            expected_attempt=expected_attempt, event=event, duplicate_key="event_id",
        )

    def record_build_related_pages(self, world_id, conversation_id, turn_id, *, expected_revision, expected_attempt,
                                   event, producer_proof=None, materializer=None):
        from .build_related_pages import RelatedPagesSelection, RelatedPageRead, RelatedPageInclusion
        if not isinstance(event,(RelatedPagesSelection,RelatedPageRead,RelatedPageInclusion)):
            raise ApplicationStateValidationError("Related page owner requires its typed event")
        return self._append_graph_execution_event(world_id,conversation_id,turn_id,
            expected_revision=expected_revision,expected_attempt=expected_attempt,event=event,
            duplicate_key="event_id",related_page_proof=producer_proof,related_page_materializer=materializer)

    def read_plan_saved_pages_with_passages(self, world_id, conversation_id, turn_id, *,
                              expected_revision, expected_attempt, selection_event_id, requests,
                              following_passage_handles):
        """Settle ordered saved pages and grant their following passages in App."""
        from application_state.content.pages import read_selected_page_body_in_transaction
        from .build_related_pages import (
            PageReference, RelatedPageRead, effective_catalog, plan_handle, discussion_page_read_enabled, records, read_role,
        )
        from .native_execution import SurfaceNativeExecutionV1
        from .native_reads import authorize_following_passages, saved_page_passage_handles
        from .native_retrieval import NativeRetrievalSelectedV1, _current_selection_from_execution
        from .retry import require_leaf

        world_id = _world_id(world_id)
        if (type(expected_revision) is not int or expected_revision < 1
                or type(expected_attempt) is not int or expected_attempt < 1
                or type(selection_event_id) is not UUID or type(requests) is not tuple or not requests
                or any(type(row) is not tuple or len(row) != 3 or any(type(value) is not UUID for value in row)
                       for row in requests)
                or type(following_passage_handles) is not tuple or not following_passage_handles
                or any(type(handle) is not str or not handle.startswith('native-body:')
                       for handle in following_passage_handles)
                or any(len(set(column)) != len(requests) for column in zip(*requests))):
            raise ApplicationStateValidationError("Plan saved pages require exact selection and read identities")

        with _execution_append_transaction(lambda _name: nullcontext(),
                validate_transaction=self._validate_transaction) as conn:
            if self._authorize_transaction is not None:
                self._authorize_transaction(conn, read_only=False)
            pointer = repo.lock_world_state(conn, world_id)
            conversation = repo.lock_conversation(conn, world_id, conversation_id)
            turn = _ordinary_mutation_turn(self._lock_execution_append_turn(conn, world_id, turn_id), conversation_id)
            if (pointer is None or pointer.active_conversation_id != conversation_id
                    or conversation is None or conversation.status != "active"
                    or turn is None or turn.conversation_id != conversation_id
                    or turn.status != "running" or turn.revision != expected_revision
                    or turn.attempt != expected_attempt or turn.claim_expires_at is None
                    or turn.claim_expires_at <= repo.database_clock(conn)):
                raise ApplicationStateConflictError("Plan saved pages lost their active claimed Turn")
            require_leaf(conn, turn)

            execution = turn.graph_context_execution
            if type(execution) is not SurfaceNativeExecutionV1 or not discussion_page_read_enabled(execution):
                raise ApplicationStateValidationError("Turn does not admit saved-page reads")
            try:
                selection = _current_selection_from_execution(execution)
            except ValueError as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
            if (not isinstance(selection, NativeRetrievalSelectedV1)
                    or selection.event_id != selection_event_id or selection.operation != "select_candidates"):
                raise ApplicationStateValidationError("Plan saved pages require their current native selection")
            offered = {page.document_id: page for page in (effective_catalog(execution) or ())}
            pages = [offered.get(document_id) for document_id, _, _ in requests]
            if any(page is None or page.world_id != world_id for page in pages):
                raise ApplicationStateValidationError("Plan saved pages require their exact World catalog pointers")
            handles = tuple(plan_handle(page) for page in pages)
            if (tuple(selection.selected_handles) != (*handles, *following_passage_handles)
                    or saved_page_passage_handles(selection.selected_handles) != following_passage_handles):
                raise ApplicationStateValidationError('Passage grants must immediately follow their saved pages in the same selection')

            prior_reads = records(execution)
            read_documents = {read.page.document_id for read in prior_reads}
            read_ids = {read.read_id for read in prior_reads}
            event_ids = {event.event_id for event in execution.events}
            if any(document_id in read_documents or event_id in event_ids or read_id in read_ids
                   for document_id, event_id, read_id in requests):
                raise ApplicationStateConflictError("Plan saved page or read identity was already used")

            reads = []
            failure = None
            for page, (_, event_id, read_id) in zip(pages, requests, strict=True):
                try:
                    actual = read_selected_page_body_in_transaction(
                        conn, page.document_id, world_id=world_id, object_revision=page.registry_revision,
                        title=page.title, visibility=page.visibility,
                        expected_recap=(page.recap.campaign_id, page.recap.session) if page.recap else None,
                    )
                    if actual is None:
                        raise ApplicationStateConflictError("Selected saved page is no longer available at its exact revision")
                    markdown, digest = actual
                    reads.append(RelatedPageRead(
                        event_id=event_id, read_id=read_id, sequence=len(execution.events) + len(reads),
                        selection_event_id=selection_event_id, markdown=markdown,
                        page=PageReference(**page.model_dump(), content_sha256=digest), role=read_role(page),
                    ))
                except (ApplicationStateConflictError, ApplicationStateIntegrityError) as exc:
                    failure = exc
                    break
            if not reads:
                return turn, False, failure
            try:
                grants = ()
                if failure is None:
                    from .build_pending_native import read_source_authority
                    from .native_corpus import NativeCorpusAuthorityV1

                    if not isinstance(read_source_authority(turn.graph_context_receipt, execution), NativeCorpusAuthorityV1):
                        raise ValueError('Following passages require their frozen source authority')
                    grants = authorize_following_passages(execution, selection, following_passage_handles, reads)
                bound = self._bind_execution_append(turn.graph_context_receipt,
                    execution.model_copy(update={"events": [*execution.events, *reads, *grants]}))
            except ValueError as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
            updated = self._persist_execution_append(conn, world_id=world_id, turn_id=turn_id,
                expected_revision=expected_revision, execution=bound, locked_turn=turn)
            if updated is None:
                raise ApplicationStateConflictError("Plan saved pages lost their claim before settlement")
            return updated, True, failure

    def record_build_authored_reference(self, world_id, conversation_id, turn_id, *,
        expected_revision, expected_attempt, event, object_result_proof=None, prepared_request_json=None):
        from .types import BuildAuthoredReferencesCapturedV1, BuildAuthoredReferenceAuthorizedV1, BuildAuthoredReferenceReadV1, BuildAuthoredProviderInclusionV1
        if not isinstance(event, (BuildAuthoredReferencesCapturedV1, BuildAuthoredReferenceAuthorizedV1, BuildAuthoredReferenceReadV1, BuildAuthoredProviderInclusionV1)):
            raise ApplicationStateValidationError('Authored context requires its typed host event')
        return self._append_graph_execution_event(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt, event=event, duplicate_key='event_id', authored_object_result_proof=object_result_proof, authored_prepared_request_json=prepared_request_json)

    def settle_build_native_query(self, world_id, conversation_id, turn_id, *,
                                  expected_revision, expected_attempt, settlement):
        from .native_execution import NativeBuildQuerySettledV1

        if type(settlement) is not NativeBuildQuerySettledV1:
            raise ApplicationStateValidationError("Build Graph settlement requires its typed catalog")
        return self._append_graph_execution_event(
            world_id, conversation_id, turn_id, expected_revision=expected_revision,
            expected_attempt=expected_attempt, event=settlement, duplicate_key="event_id",
        )

    def _pending_source_turn_locked(self, conn, world_id, conversation_id, turn_id, *,
                                    expected_revision, expected_attempt, replay_event_id=None, replay_event_type=None,
                                    allow_native_build_intent=False, guarded_prefix=None, allow_revision=False):
        """Use reset's lock order and the actual moving claim, not a source grant."""
        from .native_context import SurfaceNativeContextReceiptV1
        from .native_execution import (NativeBuildActionV1, NativeWorldActionV1, NativePlayActionV1, NativePlanActionV2, NativePlanActionV3,
                                       SurfaceNativeExecutionV1, uses_build_source_observation)
        from .build_source_free import validate_pending_conversation_pointer
        pointer = repo.lock_world_state(conn, world_id)
        conversation = repo.lock_conversation(conn, world_id, conversation_id)
        if guarded_prefix is None:
            turn = _ordinary_mutation_turn(self._lock_execution_append_turn(conn, world_id, turn_id), conversation_id)
        else:
            turn, checkpoint = guarded_prefix
            with storage_phase("locked_load"):
                repo.guard_retrieval_checkpoint(conn, turn, checkpoint)
        if (turn is None or turn.conversation_id != conversation_id
                or conversation is None or conversation.status != 'active'):
            raise ApplicationStateConflictError('Pending source lost its active conversation')
        if uses_build_source_observation(turn.graph_context_execution):
            try:
                validate_pending_conversation_pointer(turn.graph_context_receipt, pointer)
            except ValueError as exc:
                raise ApplicationStateConflictError(str(exc)) from exc
        elif ((allow_native_build_intent or allow_revision)
                and type(turn.graph_context_receipt) is SurfaceNativeContextReceiptV1
                and type(turn.graph_context_execution) is SurfaceNativeExecutionV1
                and (allow_native_build_intent and type(turn.graph_context_execution.policy.action) is NativeBuildActionV1
                     or allow_revision and type(turn.graph_context_execution.policy.action) in (
                         NativeWorldActionV1, NativePlayActionV1, NativePlanActionV2, NativePlanActionV3))):
            if pointer is None or pointer.active_conversation_id != conversation_id:
                raise ApplicationStateConflictError('Native intent lost its active conversation')
        else:
            raise ApplicationStateValidationError('Source settlement requires its actual pending Build Turn')
        from .native_execution import NativeBuildSourceSettledV1
        replay_event_type = replay_event_type or NativeBuildSourceSettledV1
        replay = (replay_event_id is not None and any(
            type(event) is replay_event_type
            and event.event_id == replay_event_id
            and event.admitted_from_revision == expected_revision
            for event in turn.graph_context_execution.events))
        if (turn.status != 'running' or (turn.revision != expected_revision and not replay)
                or turn.attempt != expected_attempt or turn.claim_expires_at is None
                or turn.claim_expires_at <= repo.database_clock(conn)):
            raise ApplicationStateConflictError('Pending source settlement has a stale or expired claim')
        from .retry import require_leaf
        require_leaf(conn, turn)
        return turn

    def prepare_revision(self, world_id, conversation_id, turn_id, *, expected_revision, expected_attempt,
                         authorize_current_access, readers):
        from . import revision_commit

        with self._transaction(_ready_dsn()) as conn:
            turn = self._pending_source_turn_locked(conn, _world_id(world_id), conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt,
                allow_native_build_intent=True, allow_revision=True)
            if authorize_current_access(conn, turn, None) is not True:
                raise ApplicationStateConflictError("Revision lost World access")
            return turn, True, revision_commit.writer_input(conn, turn, readers)

    def revision_comparison(self, world_id, conversation_id, turn_id, *, expected_revision, expected_attempt,
                            authorize_current_access, readers, event=None, prepared=None, response=None):
        from . import revision_selection as selection
        from .types import ProviderOutcomeEventV1

        with self._transaction(_ready_dsn()) as conn:
            turn = self._pending_source_turn_locked(conn, _world_id(world_id), conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt,
                allow_native_build_intent=True, allow_revision=True)
            prior = turn.graph_context_execution
            opening = selection.accepted(prior.events)
            if not opening or authorize_current_access(conn, turn, None) is not True:
                raise ApplicationStateConflictError("Revision comparison requires a current accepted offer")
            invalidated = None
            if type(event) is ProviderOutcomeEventV1:
                if not any(type(e) is selection.RevisionBallot and e.provider_attempt_id == event.provider_attempt_id
                           for e in prior.events):
                    raise ApplicationStateValidationError("Provider outcome belongs to another decision")
                if event.outcome == "sdk_entered":
                    request = selection.verified_request(conn, turn, opening, readers)
                    ballot, = (e for e in prior.events if type(e) is selection.RevisionBallot)
                    selection.verify_authorization(turn, ballot, prepared, request)
            else:
                request = selection.verified_request(conn, turn, opening, readers)
                if event is None and response is None:
                    if not isinstance(request, str):
                        return turn, True, request
                    invalidated = request
                    event = selection.RevisionInvalidated(event_id=uuid4(), sequence=len(prior.events),
                        destination=request, decision_request_id=opening.event_id)
                elif type(event) is selection.RevisionBallot:
                    selection.verify_authorization(turn, event, prepared, request)
                elif event is None and isinstance(response, str):
                    event = selection.settle(conn, turn, opening, response, request)
                else:
                    raise ApplicationStateValidationError("Unexpected revision event")
            execution = self._bind_execution_append(turn.graph_context_receipt,
                prior.model_copy(update={"events": [*prior.events, event]}))
            updated = self._persist_execution_append(conn, world_id=turn.world_id, turn_id=turn.turn_id,
                expected_revision=expected_revision, execution=execution, locked_turn=turn)
            if updated is None:
                raise ApplicationStateConflictError("Revision comparison lost its claim")
            return updated, True, invalidated

    def settle_pending_build_source(self, world_id, conversation_id, turn_id, *,
                                    expected_revision, expected_attempt, event_id,
                                    materialize_source, authorize_current_access,
                                    runtime_view=None, checkpoint_handoff=None):
        """Admit one public-owner preparation after current request/access checks.

        Callbacks are host-owned, never model/client values. Materialization runs
        outside App locks and returns owner models, not another receipt. The
        access owner must affirm current App/principal/binding access both before
        preparation and immediately before admission. Later selected reads still
        perform their own current-access checks.
        """
        from . import types as t
        from .build_pending_app_coverage import BuildAppCoverageDecidedV1
        from .build_related_pages import RelatedPagesSelection
        from .native_execution import NativeBuildSourceSettledV1, SurfaceNativeExecutionV1
        from .build_source_free import (BuildAppPageCatalogObservedV1, build_observations,
            pending_source_work, validate_pending_source_settlement)
        from .native_plan_assertions import NativeGraphQueryV4
        from .native_plan_statements import NativePlanQueryUnavailableV1
        world_id = _world_id(world_id)
        if (type(event_id) is not UUID or type(expected_revision) is not int or expected_revision < 1
                or type(expected_attempt) is not int or expected_attempt < 1
                or not callable(materialize_source) or not callable(authorize_current_access)):
            raise ApplicationStateValidationError('Pending source requires its host materialization and current-access owners')
        guarded_prefix = (checkpoint_handoff.take(world_id, conversation_id, turn_id,
            expected_revision, expected_attempt,
            final_event_types=(t.BuildRequestedWorkResolutionV1, BuildAppPageCatalogObservedV1,
                               RelatedPagesSelection, BuildAppCoverageDecidedV1))
            if type(checkpoint_handoff) is NativeCheckpointHandoff else None)
        with unit_of_work(_ready_dsn()) as conn:
            before = self._pending_source_turn_locked(conn, world_id, conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt, replay_event_id=event_id,
                guarded_prefix=guarded_prefix)
            if guarded_prefix is not None:
                if runtime_view is before or runtime_view != before:
                    raise ApplicationStateConflictError('Pending source differs from its admitted App catalog Turn')
            elif (type(before.graph_context_execution) is SurfaceNativeExecutionV1
                    and type(runtime_view) is Turn and runtime_view is not before and runtime_view == before):
                checkpoint = repo.capture_retrieval_checkpoint(conn, before)
                if checkpoint is not None:
                    guarded_prefix = (before, checkpoint)
            # Callbacks use the host's separate view. The locked Turn stays private to App.
            materialization_turn = runtime_view if guarded_prefix is not None else before
            if authorize_current_access(conn, materialization_turn, None) is not True:
                raise ApplicationStateConflictError('Current access does not authorize pending source preparation')
            if guarded_prefix is not None and runtime_view != before:
                raise ApplicationStateConflictError('Pending source callback changed its admitted Turn')
            if before.claim_expires_at <= repo.database_clock(conn):
                raise ApplicationStateConflictError('Pending source claim expired before preparation')
            prior = [event for event in before.graph_context_execution.events if type(event) is NativeBuildSourceSettledV1]
            if prior:
                if (len(prior) == 1 and prior[0].event_id == event_id
                        and prior[0].admitted_from_revision == expected_revision):
                    return before, False
                raise ApplicationStateConflictError('Pending source was already settled')
            try:
                work = pending_source_work(before.graph_context_execution, allow_missing_target=True)
            except ValueError as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
            observed, _ = build_observations(before.graph_context_receipt)
            if (observed.binding is None or (observed.requested_or_observed_revision is None
                                             and not observed.deferred_head)):
                raise ApplicationStateConflictError('Pending native source has no captured scope to prepare')
            captured_receipt = before.graph_context_receipt
            captured_message, work_event_id = before.user_text, work.event_id
            event_sequence = len(before.graph_context_execution.events)
            if guarded_prefix is None:
                frozen = (captured_receipt.context_receipt_sha256,
                          before.graph_context_execution.execution_policy_sha256,
                          t.canonical_sha256(before.graph_context_execution),
                          before.submitted_intent_fingerprint_v2)
        # No App transaction/row lock remains held during external source IO.
        with storage_phase("source_materialization"):
            prepared = materialize_source(materialization_turn)
        if (type(prepared) is not tuple or len(prepared) != 2
                or type(prepared[0]) is not t.NativeCorpusAuthorityV1
                or type(prepared[1]) not in (NativeGraphQueryV4, NativePlanQueryUnavailableV1)):
            raise ApplicationStateValidationError('Source preparation must return its actual authority and query owner models')
        try:
            settlement = NativeBuildSourceSettledV1.model_validate_json(json.dumps({
                'event_id': str(event_id), 'sequence': event_sequence,
                'pending_context_receipt_sha256': captured_receipt.context_receipt_sha256, 'work_event_id': str(work_event_id),
                'admitted_from_revision': expected_revision,
                'source_authority': prepared[0].model_dump(mode='json', by_alias=True),
                'native_query': prepared[1].model_dump(mode='json', by_alias=True)}))
            validate_pending_source_settlement(captured_receipt, settlement)
            if getattr(settlement.native_query, 'question', captured_message) != captured_message:
                raise ValueError('Prepared source query changed the submitted request')
        except (ValueError, TypeError, KeyError, AttributeError) as exc:
            raise ApplicationStateValidationError(str(exc)) from exc
        prepared = (settlement.source_authority, settlement.native_query)
        with unit_of_work(_ready_dsn()) as conn:
            current = self._pending_source_turn_locked(conn, world_id, conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt, guarded_prefix=guarded_prefix)
            if guarded_prefix is None:
                actual = (current.graph_context_receipt.context_receipt_sha256,
                          current.graph_context_execution.execution_policy_sha256,
                          t.canonical_sha256(current.graph_context_execution),
                          current.submitted_intent_fingerprint_v2)
                if actual != frozen:
                    raise ApplicationStateConflictError('Pending request or execution changed during source preparation')
            if authorize_current_access(conn, runtime_view if guarded_prefix is not None else current, prepared) is not True:
                raise ApplicationStateConflictError('Current access changed during pending source preparation')
            if guarded_prefix is None:
                return self._append_pending_checked(conn, current, settlement, expected_revision,
                    authorize_current_access=authorize_current_access)
            if runtime_view != current:
                raise ApplicationStateConflictError('Pending source callback changed its admitted Turn')
            if type(checkpoint_handoff) is not NativeCheckpointHandoff:
                return self._append_pending_retrieval_suffix(conn, current, (settlement,), guarded_image=guarded_prefix[1])
            updated, fresh, committed = self._append_pending_retrieval_suffix(conn, current, (settlement,),
                guarded_image=guarded_prefix[1], retain_checkpoint=True, runtime_view=runtime_view)
        checkpoint_handoff.committed = committed
        return updated, fresh

    def reopen_pending_build_source(self, world_id, conversation_id, turn_id, *,
                                    expected_revision, expected_attempt,
                                    reopen_source, authorize_current_access):
        """Reopen a settled source/query without mutating or repeating discovery.

        The host callback runs outside App transactions. Both locked boundaries
        check the original pointer, leaf, live claim, exact execution and current
        access. Reopening grants no new provider attempt or source selection.
        """
        from . import types as t
        from .build_pending_native import observed_build_source
        world_id = _world_id(world_id)
        if (type(expected_revision) is not int or expected_revision < 1
                or type(expected_attempt) is not int or expected_attempt < 1
                or not callable(reopen_source) or not callable(authorize_current_access)):
            raise ApplicationStateValidationError('Pending reopening requires its exact host and current-access owners')
        with unit_of_work(_ready_dsn()) as conn:
            before = self._pending_source_turn_locked(conn, world_id, conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt)
            try:
                source = observed_build_source(before.graph_context_receipt, before.graph_context_execution)
            except ValueError as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
            if source is None:
                raise ApplicationStateValidationError('Pending reopening requires an already settled source')
            if authorize_current_access(conn, before, source) is not True:
                raise ApplicationStateConflictError('Current access does not authorize retained pending source')
            if before.claim_expires_at <= repo.database_clock(conn):
                raise ApplicationStateConflictError('Pending source claim expired before reopening')
            frozen = (before.graph_context_receipt.context_receipt_sha256,
                      t.canonical_sha256(before.graph_context_execution),
                      before.submitted_intent_fingerprint_v2)
        reopened = reopen_source(before, source)
        if type(reopened) is not tuple or reopened != source:
            raise ApplicationStateValidationError('Pending reopening cannot replace its original authority or query')
        with unit_of_work(_ready_dsn()) as conn:
            current = self._pending_source_turn_locked(conn, world_id, conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt)
            actual = (current.graph_context_receipt.context_receipt_sha256,
                      t.canonical_sha256(current.graph_context_execution),
                      current.submitted_intent_fingerprint_v2)
            if actual != frozen:
                raise ApplicationStateConflictError('Pending execution changed during source reopening')
            if authorize_current_access(conn, current, source) is not True:
                raise ApplicationStateConflictError('Current access changed during pending source reopening')
            if current.claim_expires_at <= repo.database_clock(conn):
                raise ApplicationStateConflictError('Pending source claim expired during reopening')
            return current, False

    def observe_pending_build_app_catalog(self, world_id, conversation_id, turn_id, *,
                                          expected_revision, expected_attempt, event_id,
                                          discover_pages, authorize_current_access,
                                          runtime_view=None, checkpoint_handoff=None):
        """Capture App navigation after selected lookup, independently of Core.

        Both callbacks are host owners. Access is App-only under the transaction;
        discovery runs outside row locks. No model dispatch or page body read is
        authorized by admitting this metadata observation.
        """
        from . import types as t
        from .native_execution import SurfaceNativeExecutionV1, uses_build_source_observation
        from .build_related_pages import PagePointer
        from .build_source_free import (BuildAppPageCatalogObservedV1,
            pending_source_work, effective_pending_app_catalog, shared_explicit_page_work)
        world_id = _world_id(world_id)
        if (type(event_id) is not UUID or type(expected_revision) is not int or expected_revision < 1
                or type(expected_attempt) is not int or expected_attempt < 1
                or not callable(discover_pages) or not callable(authorize_current_access)):
            raise ApplicationStateValidationError('App catalog requires its actual discovery and access owners')
        guarded_prefix = (checkpoint_handoff.take(world_id, conversation_id, turn_id,
            expected_revision, expected_attempt, final_event_types=(t.BuildRequestedWorkResolutionV1,))
            if type(checkpoint_handoff) is NativeCheckpointHandoff else None)
        with _execution_append_transaction(lambda _name: nullcontext()) as conn:
            before = self._pending_source_turn_locked(conn, world_id, conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt,
                replay_event_id=event_id, replay_event_type=BuildAppPageCatalogObservedV1,
                guarded_prefix=guarded_prefix, allow_native_build_intent=True)
            pending_owner = uses_build_source_observation(before.graph_context_execution)
            if guarded_prefix is not None:
                if runtime_view is before or runtime_view != before:
                    raise ApplicationStateConflictError('Pending App catalog differs from its admitted work Turn')
            elif (pending_owner and type(before.graph_context_execution) is SurfaceNativeExecutionV1
                    and type(runtime_view) is Turn and runtime_view is not before and runtime_view == before):
                checkpoint = repo.capture_retrieval_checkpoint(conn, before)
                if checkpoint is not None:
                    guarded_prefix = (before, checkpoint)
            discovery_turn = runtime_view if guarded_prefix is not None else before
            if authorize_current_access(conn, discovery_turn, None) is not True:
                raise ApplicationStateConflictError('Current App access does not authorize catalog discovery')
            if guarded_prefix is not None and runtime_view != before:
                raise ApplicationStateConflictError('Pending App catalog callback changed its admitted Turn')
            if before.claim_expires_at <= repo.database_clock(conn):
                raise ApplicationStateConflictError('Pending App catalog claim expired before discovery')
            prior = [event for event in before.graph_context_execution.events
                     if type(event) is BuildAppPageCatalogObservedV1]
            if prior:
                if (len(prior) == 1 and prior[0].event_id == event_id
                        and prior[0].admitted_from_revision == expected_revision):
                    return before, False
                raise ApplicationStateConflictError('Pending App catalog was already observed')
            try:
                work = (pending_source_work(before.graph_context_execution, allow_missing_target=True, app_catalog=True)
                        if pending_owner else shared_explicit_page_work(before.graph_context_execution))
                if work is None:
                    raise ValueError('App catalog requires admitted Build evidence-seeking work')
            except ValueError as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
            work_event_id, sequence = work.event_id, len(before.graph_context_execution.events)
            receipt_digest = before.graph_context_receipt.context_receipt_sha256
            if guarded_prefix is None:
                frozen = (receipt_digest, before.graph_context_execution.execution_policy_sha256,
                          t.canonical_sha256(before.graph_context_execution), before.submitted_intent_fingerprint_v2)
        pages = discover_pages(discovery_turn)
        if guarded_prefix is not None and runtime_view != before:
            raise ApplicationStateConflictError('Pending App catalog discovery changed its admitted Turn')
        if type(pages) not in (list, tuple) or any(type(page) not in (dict, PagePointer) for page in pages):
            raise ApplicationStateValidationError('App discovery must return its actual page pointers')
        try:
            observed = BuildAppPageCatalogObservedV1.model_validate_json(json.dumps({
                'event_id': str(event_id), 'sequence': sequence, 'work_event_id': str(work_event_id),
                'pending_context_receipt_sha256': receipt_digest, 'admitted_from_revision': expected_revision,
                'pages': [page.model_dump(mode='json') if type(page) is PagePointer else page for page in pages],
                'shared_ballot': True}))
            if guarded_prefix is None and pending_owner:
                prepared_execution = type(before.graph_context_execution).model_validate_json(json.dumps(
                    before.graph_context_execution.model_dump(mode='json', by_alias=True) | {
                        'events': [event.model_dump(mode='json', by_alias=True)
                                   for event in [*before.graph_context_execution.events, observed]]}))
                effective_pending_app_catalog(before.graph_context_receipt, prepared_execution)
        except (ValueError, TypeError, KeyError, AttributeError) as exc:
            raise ApplicationStateValidationError(str(exc)) from exc
        with _execution_append_transaction(lambda _name: nullcontext()) as conn:
            current = self._pending_source_turn_locked(conn, world_id, conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt, guarded_prefix=guarded_prefix,
                allow_native_build_intent=True)
            if guarded_prefix is None:
                actual = (current.graph_context_receipt.context_receipt_sha256,
                          current.graph_context_execution.execution_policy_sha256,
                          t.canonical_sha256(current.graph_context_execution), current.submitted_intent_fingerprint_v2)
                if actual != frozen:
                    raise ApplicationStateConflictError('Pending request or execution changed during App discovery')
            if authorize_current_access(conn, runtime_view if guarded_prefix is not None else current, observed.pages) is not True:
                raise ApplicationStateConflictError('Current App access changed during catalog discovery')
            if current.claim_expires_at <= repo.database_clock(conn):
                raise ApplicationStateConflictError('Pending App catalog claim expired before admission')
            if not pending_owner:
                return self._append_pending_checked(conn, current, observed, expected_revision,
                    authorize_current_access=authorize_current_access, allow_native_build_intent=True)
            if guarded_prefix is None:
                try:
                    execution = type(current.graph_context_execution).model_validate_json(json.dumps(
                        current.graph_context_execution.model_dump(mode='json', by_alias=True) | {
                            'events': [event.model_dump(mode='json', by_alias=True)
                                       for event in [*current.graph_context_execution.events, observed]]}))
                    effective_pending_app_catalog(current.graph_context_receipt, execution)
                except (ValueError, TypeError, KeyError, AttributeError) as exc:
                    raise ApplicationStateValidationError(str(exc)) from exc
                updated = self._persist_execution_append(conn, world_id=world_id, turn_id=turn_id,
                    expected_revision=expected_revision, execution=execution,
                    locked_turn=_locked_pending_append_input(current, authorize_current_access))
                if updated is None:
                    raise ApplicationStateConflictError('Pending App catalog claim changed before append')
                return updated, True
            if runtime_view != current:
                raise ApplicationStateConflictError('Pending App catalog callback changed its admitted Turn')
            if type(checkpoint_handoff) is not NativeCheckpointHandoff:
                return self._append_pending_retrieval_suffix(conn, current, (observed,), guarded_image=guarded_prefix[1])
            updated, fresh, committed = self._append_pending_retrieval_suffix(conn, current, (observed,),
                guarded_image=guarded_prefix[1], retain_checkpoint=True, runtime_view=runtime_view)
        checkpoint_handoff.committed = committed
        return updated, fresh

    def _validate_pending_prompt(self, conn, turn, authorization, prepared_request_json):
        """Join actual request bytes to the existing captured prompt-reference owner."""
        from .context_trace_store import read_unique_prompt_reference
        if not isinstance(prepared_request_json, str):
            raise ApplicationStateValidationError('Pending dispatch requires its actual prepared request')
        prompt = read_unique_prompt_reference(conn, turn.turn_id, authorization.provider_attempt_id)
        try:
            prepared_bytes = prepared_request_json.encode()
        except UnicodeEncodeError as exc:
            raise ApplicationStateValidationError(str(exc)) from exc
        if (prompt.payload_sha256 != authorization.envelope_sha256
                or prompt.payload_sha256 != hashlib.sha256(prepared_bytes).hexdigest()
                or prompt.payload_utf8_bytes != len(prepared_bytes)
                or any(getattr(prompt, key) != getattr(authorization, key) for key in (
                    'provider_attempt_id', 'provider', 'model', 'api_mode', 'serializer_version'))):
            raise ApplicationStateValidationError('Pending dispatch differs from its captured prompt')

    def _validate_pending_initial_prompt(self, conn, turn, initial_request_json):
        """Use the exact captured opening, never reconstruct from current history."""
        first = next((event for event in turn.graph_context_execution.events
                      if isinstance(event, ProviderAttemptAuthorizedEventV1)), None)
        if (first is None or first.envelope_sha256
                != turn.graph_context_receipt.assembled_input.assembled_input_sha256):
            raise ApplicationStateValidationError('Pending page selection has no matching initial controller')
        self._validate_pending_prompt(conn, turn, first, initial_request_json)

    def record_pending_build_opening_intent(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, decision, request_json, response_json,
            authorize_current_access, revision_readers=None, checkpoint_handoff=None, runtime_view=None):
        """Persist the intent from the exact acknowledged opening ballot."""
        from .build_intentional_response import (
            opening_discussion_scope, require_captured_controller_response, verify_build_intent_opening,
        )
        from .source_writer_output import strict_json
        from .types import BuildOpeningIntentSelectedV1

        world_id = _world_id(world_id)
        if (type(decision) is not BuildOpeningIntentSelectedV1
                or decision.revision_destination is not None
                or type(expected_revision) is not int or expected_revision < 1
                or type(expected_attempt) is not int or expected_attempt < 1
                or not isinstance(request_json, str) or not isinstance(response_json, str)
                or not callable(authorize_current_access)):
            raise ApplicationStateValidationError('Build opening intent requires its exact request and response')
        owned = _take_pending_checkpoint(checkpoint_handoff, authorize_current_access,
            world_id, conversation_id, turn_id, expected_revision, expected_attempt)
        guarded_prefix = _pending_provider_checkpoint(owned, decision.controller_attempt_id,
            context_phase='select', prior_outcomes=('sdk_entered', 'response_received'))
        with _execution_append_transaction(lambda _name: nullcontext()) as conn:
            turn = self._pending_source_turn_locked(conn, world_id, conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt, allow_native_build_intent=True,
                guarded_prefix=guarded_prefix)
            self._validate_pending_initial_prompt(conn, turn, request_json)
            try:
                decision = BuildOpeningIntentSelectedV1.model_validate_json(decision.model_dump_json())
                if hashlib.sha256(response_json.encode()).hexdigest() != decision.controller_response_sha256:
                    raise ValueError('Build opening response differs from its intent commitment')
                menu = turn.graph_context_execution.policy.action.requested_work_menu_sha256
                wire, response = strict_json(request_json), strict_json(response_json)
                work = verify_build_intent_opening(wire, response, menu_digest=menu)
                scope = opening_discussion_scope(turn.graph_context_execution, wire, response, work)
                from .revision_objective import verify_focus_locked, build_response
                objective = decision.revision_response.objective if decision.revision_response else None
                if objective is not None:
                    history = verify_focus_locked(conn, turn, objective)
                if build_response(objective, wire, response) != decision.revision_response:
                    raise ValueError("Build revision differs from the actual vote")
                from .surface_action_catalog import graph_guidance, preview_capability
                if decision.preview_capability != preview_capability(
                        response["answers"]["requested_work"]["selected"], decision.revision_response):
                    raise ValueError("Preview differs from the Build opening")
                if decision.graph_guidance != graph_guidance(response["answers"]["requested_work"]["selected"], decision.revision_response):
                    raise ValueError("Graph guidance differs from the Build opening")
                if (work, scope) != (decision.requested_work, decision.discussion_scope):
                    raise ValueError('Build opening intent differs from the actual vote')
                row = conn.execute('SELECT payload FROM agent.turn_context_trace WHERE turn_id=%s AND attempt=%s',
                    (turn.turn_id, turn.attempt)).fetchone()
                require_captured_controller_response(row[0] if row else None,
                    decision.controller_attempt_id, response_json,
                    receipt_sha256=turn.graph_context_receipt.context_receipt_sha256)
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
            if authorize_current_access(conn, turn, None) is not True:
                raise ApplicationStateConflictError('Current App access does not authorize the opening intent')
            if objective is not None:
                from .revision_destination import bind_destination
                decision = bind_destination(conn, turn, decision, history=history,
                                            readers=revision_readers)
            if guarded_prefix is None:
                return self._append_pending_checked(conn, turn, decision, expected_revision,
                    authorize_current_access=authorize_current_access, allow_native_build_intent=True)
            updated, fresh, committed = self._append_pending_checkpoint_step(conn, turn, decision, expected_revision,
                authorize_current_access=authorize_current_access, guarded_prefix=guarded_prefix,
                checkpoint_handoff=checkpoint_handoff, runtime_view=runtime_view)
        if committed is not None:
            checkpoint_handoff.committed = committed
        return updated, fresh

    def _build_image_offer_locked(self, conn, turn):
        """Rebuild an image offer from the exact current saved composed page."""
        from application_state.build_proposal.image_move_decision import BuildImageMoveDecision
        from application_state.content import pages

        capture = turn.graph_context_execution.policy.action.image_move_capture
        if capture is None:
            return None
        basis = capture.basis
        state = pages._state(conn, basis.document_id, turn.world_id, lock=True)
        saved = pages._committed_snapshot(conn, state)
        if (capture.conversation_id != turn.conversation_id
                or state.page.status != "active" or state.metadata.visibility_state != "internal"
                or state.page.object_revision != basis.registry_revision or saved.revision is None
                or saved.revision.content_sha256 != basis.content_sha256 or saved.presentation is None):
            raise ApplicationStateConflictError("The captured Page changed before the image decision")
        return BuildImageMoveDecision.from_saved(capture, turn.user_text, saved.revision.markdown, saved.presentation)

    def authorize_pending_build_source_scope(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, authorization, request_json, initial_request_json,
            authorize_current_access):
        """Authorize only the source ballot derived from the captured opening state."""
        from .build_decision_context import validate_prepared
        from .build_intentional_response import build_source_followup_wire, has_explicit_build_graph_reference
        from .native_execution import BuildSourceScopeAuthorizedV1
        from .source_writer_output import strict_json
        from .build_contextual_execution import source_scope_opening

        world_id = _world_id(world_id)
        if (type(authorization) is not BuildSourceScopeAuthorizedV1
                or type(expected_revision) is not int or expected_revision < 1
                or type(expected_attempt) is not int or expected_attempt < 1
                or not callable(authorize_current_access)):
            raise ApplicationStateValidationError('Build source scope requires its exact authorization and App owner')
        with unit_of_work(_ready_dsn()) as conn:
            turn = self._pending_source_turn_locked(conn, world_id, conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt, allow_native_build_intent=True)
            self._validate_pending_initial_prompt(conn, turn, initial_request_json)
            execution = turn.graph_context_execution
            try:
                authorization = BuildSourceScopeAuthorizedV1.model_validate_json(authorization.model_dump_json())
                intent, contextual = source_scope_opening(execution.events)
                opening = strict_json(initial_request_json)
                if intent.discussion_scope is not None:
                    raise ValueError("Build discussion already has a source vote in its opening")
                expected = build_source_followup_wire(opening["state"], intent.requested_work,
                    menu_digest=execution.policy.action.requested_work_menu_sha256,
                    write_capability=execution.policy.action.write_capability,
                    graph_reference=has_explicit_build_graph_reference(getattr(execution.policy.action.intent, "authored_references", None)),
                    related_pages=(authorization.discovered_pages if authorization.discovered_pages is not None
                                   else execution.policy.action.related_page_catalog),
                    image_move=self._build_image_offer_locked(conn, turn),
                    contextual_query=contextual.query if contextual is not None else None,
                    contextual_search_text=contextual.search_text if contextual is not None else None)
                validate_prepared(authorization, execution, request_json, host_phase="source_scope")
                if strict_json(request_json) != expected:
                    raise ValueError('Build source scope differs from the admitted opening')
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
            if authorize_current_access(conn, turn, authorization.discovered_pages) is not True:
                raise ApplicationStateConflictError('Current App access does not authorize source scope')
            return self._append_pending_checked(conn, turn, authorization, expected_revision,
                authorize_current_access=authorize_current_access, allow_native_build_intent=True)

    @staticmethod
    def _passage_outcomes_with_closure(conn, turn, outcomes):
        from .native_batch_completion import terminal_passage_closure
        from .rules_authority_store import native_batch_rules_settled_locked

        closure = terminal_passage_closure(turn.graph_context_receipt, turn.graph_context_execution, outcomes)
        if closure is None:
            return outcomes
        try:
            with storage_phase('native_batch_rules_gate'):
                settled = native_batch_rules_settled_locked(conn, turn)
        except ApplicationStateIntegrityError:
            # Preserve verified outcomes so standalone closure can report the Rules refusal.
            return outcomes
        return (*outcomes, closure) if settled else outcomes

    @staticmethod
    def _require_pending_native_rules_closed(conn, turn):
        from .rules_authority_store import native_batch_rules_settled_locked

        if not native_batch_rules_settled_locked(conn, turn):
            raise ValueError('Pending retrieval cannot finish with an unresolved Rules read')

    def _pending_native_read_operation(self, world_id, conversation_id, turn_id, *,
                                       expected_revision, expected_attempt, producer,
                                       authorize_current_access, checkpoint_handoff=None, runtime_view=None,
                                       conclude_if_terminal=False, **arguments):
        """Guard a closed native producer with current pending App ownership.

        Core callbacks receive only their detached selected grants and retain
        current public Core access checks. No generic Turn callback is accepted.
        """
        from .native_reads import (_NativeReadOperation, authorize_read,
            observe_selected_read_locked, authorize_direct_sources_locked, observe_direct_sources_locked,
            authorize_initial_source_search_locked,
            authorize_body_search_locked, observe_body_search_locked, authorize_body_reads_locked, observe_body_reads_locked)
        from .native_batch_completion import conclude_selected_batch, _conclude_owned_selected_batch
        from .build_app_access import PendingBuildWorldAccess
        from .build_related_pages import RelatedPageRead
        from .build_pending_native import pending_native_owner
        from .build_pending_app_coverage import pending_writer_access_pages
        from .native_corpus import (NativeBodyReadAuthorizedV1, NativeBodyReadObservedV1,
            NativeBodySearchAuthorizedV1, NativeBodySearchObservedV1, NativeInitialSourceSearchAuthorizedV1,
            NativeDirectSourceAuthorizedV1, NativeDirectSourceObservedV1)
        from .native_execution import NativeBuildSourceSettledV1, SurfaceNativeExecutionV1
        from .native_plan_assertions import (NativePlanAssertionReadAuthorizedV1,
            NativePlanAssertionReadObservedV1, NativePlanAssertionReadObservedV2)
        from .native_plan_statements import NativePlanStatementReadAuthorizedV1, NativePlanStatementReadObservedV1
        from .native_retrieval import NativeRetrievalSelectedV1, NativeRetrievalSelectedV2
        world_id = _world_id(world_id)
        if (not any(producer is allowed for allowed in (authorize_read, observe_selected_read_locked,
                             authorize_direct_sources_locked, observe_direct_sources_locked,
                             authorize_initial_source_search_locked,
                             authorize_body_search_locked, observe_body_search_locked, authorize_body_reads_locked, observe_body_reads_locked,
                             conclude_selected_batch))
                or type(expected_revision) is not int or expected_revision < 1
                or type(expected_attempt) is not int or expected_attempt < 1
                or not callable(authorize_current_access)):
            raise ApplicationStateValidationError('Pending native IO requires its closed producer and current App owner')
        operation = _NativeReadOperation(producer, arguments, conclude_if_terminal=conclude_if_terminal)
        closing_batch = producer is conclude_selected_batch
        family = "batch" if closing_batch else operation.timing_family
        access_metric = f"native_{family}_access" if family else None
        closed_access = type(authorize_current_access) is PendingBuildWorldAccess
        granting = producer in (authorize_read, authorize_direct_sources_locked,
                                authorize_body_reads_locked, authorize_body_search_locked)
        predecessor_types = {
            observe_selected_read_locked: (NativePlanStatementReadAuthorizedV1, NativePlanAssertionReadAuthorizedV1),
            observe_direct_sources_locked: (NativeDirectSourceAuthorizedV1,),
            observe_body_reads_locked: (NativeBodyReadAuthorizedV1,),
            authorize_initial_source_search_locked: (NativeBuildSourceSettledV1, NativeInitialSourceSearchAuthorizedV1),
            observe_body_search_locked: (NativeBodySearchAuthorizedV1, NativeInitialSourceSearchAuthorizedV1),
        }.get(producer)
        if granting or closing_batch:
            # Grants and closure still prove the current selection under App's lock.
            predecessor_types = (NativeRetrievalSelectedV1, NativeRetrievalSelectedV2,
                RelatedPageRead,
                NativePlanStatementReadObservedV1, NativePlanAssertionReadObservedV1, NativePlanAssertionReadObservedV2,
                NativeDirectSourceObservedV1, NativeBodyReadObservedV1, NativeBodySearchObservedV1)
        reuse_locked_owner = closed_access and predecessor_types is not None
        guarded_prefix = None
        owns_handoff = type(checkpoint_handoff) is NativeCheckpointHandoff
        if owns_handoff:
            if reuse_locked_owner:
                guarded_prefix = checkpoint_handoff.take(world_id, conversation_id, turn_id,
                    expected_revision, expected_attempt, final_event_types=predecessor_types)
            else:
                checkpoint_handoff.committed = None
        with _execution_append_transaction(lambda _name: nullcontext(), source_append=True) as conn:
            turn = self._pending_source_turn_locked(conn, world_id, conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt,
                guarded_prefix=guarded_prefix)
            try:
                with storage_phase("execution_validation"):
                    owner = pending_native_owner(turn, reuse_locked_turn=reuse_locked_owner,
                        allow_saved_page_ballot=closing_batch)
                    validated_receipt, validated_execution, _ = owner
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
            with storage_phase("native_batch_access_scope") if closing_batch else nullcontext():
                pages = pending_writer_access_pages(turn)
            with storage_phase(access_metric) if access_metric else nullcontext():
                if authorize_current_access(conn, turn, pages) is not True:
                    raise ApplicationStateConflictError('Current App access does not authorize pending native IO')
            if turn.claim_expires_at <= repo.database_clock(conn):
                raise ApplicationStateConflictError('Pending native IO claim expired before materialization')
            if closing_batch:
                try:
                    with storage_phase("native_batch_rules_gate"):
                        if arguments.get('scheduler_stop') is None:
                            self._require_pending_native_rules_closed(conn, turn)
                        else:
                            from .native_retrieval import _current_selection_from_execution
                            from .rules_authority_store import native_batch_rules_settled_locked

                            selection = _current_selection_from_execution(validated_execution)
                            if not native_batch_rules_settled_locked(conn, turn, scheduler_selection=selection):
                                raise ValueError('Scheduler closure requires the selected Rules outcome')
                except ValueError as exc:
                    raise ApplicationStateValidationError(str(exc)) from exc
                try:
                    produced = _conclude_owned_selected_batch(validated_receipt, validated_execution, **arguments)
                except (ValueError, TypeError, KeyError, AttributeError) as exc:
                    raise ApplicationStateValidationError(str(exc)) from exc
            else:
                if reuse_locked_owner:
                    operation = _NativeReadOperation(producer, arguments | {"_admitted_pending_owner": owner})
                produced = operation(conn, turn)
            events = produced if type(produced) is tuple else (produced,)
            if not events:
                raise ApplicationStateValidationError('Pending native producer returned no records')
            with storage_phase(access_metric) if access_metric else nullcontext():
                if authorize_current_access(conn, turn, pages) is not True:
                    raise ApplicationStateConflictError('Current App access changed during pending native IO')
            if turn.claim_expires_at <= repo.database_clock(conn):
                raise ApplicationStateConflictError('Pending native IO claim expired during materialization')
            if (turn.graph_context_receipt != validated_receipt
                    or turn.graph_context_execution != validated_execution):
                raise ApplicationStateValidationError('Pending native IO changed its validated prefix')
            prior_by_id = {e.event_id: e for e in turn.graph_context_execution.events}
            known = [prior_by_id.get(e.event_id) for e in events]
            if any(known):
                if not all(known) or any(old != new for old, new in zip(known, events)):
                    raise ApplicationStateConflictError('Pending native producer repeated a partial or changed batch')
                return turn, False
            if conclude_if_terminal:
                events = self._passage_outcomes_with_closure(conn, turn, events)
            append_view = None
            if (owns_handoff and reuse_locked_owner
                    and type(turn.graph_context_execution) is SurfaceNativeExecutionV1
                    and type(runtime_view) is Turn and runtime_view is not turn):
                with storage_phase(f"native_{family or 'source'}_handoff_view_check"):
                    if runtime_view == turn:
                        append_view = runtime_view
            if append_view is not None:
                updated, fresh, committed = self._append_pending_retrieval_suffix(conn, turn, events,
                    guarded_image=guarded_prefix[1] if guarded_prefix is not None else None,
                    retain_checkpoint=True, runtime_view=append_view)
            else:
                return self._append_pending_retrieval_suffix(conn, turn, events,
                    guarded_image=guarded_prefix[1] if guarded_prefix is not None else None)
        checkpoint_handoff.committed = committed
        return updated, fresh

    def _append_pending_retrieval_suffix(self, conn, turn, events, *, guarded_image=None, retain_checkpoint=False,
                                         runtime_view=None):
        """Advance the shared checkpoint from a locked, verified Build prefix."""
        execution = self._validate_pending_retrieval_suffix(conn, turn, events)
        if guarded_image is None and not retain_checkpoint:
            updated = repo.append_retrieval_checkpoint(conn, turn, execution, start_checkpoint=True)
            checkpoint = None
        else:
            updated, checkpoint = repo.append_retrieval_checkpoint_with_image(
                conn, turn, execution, start_checkpoint=True, guarded_image=guarded_image,
            )
        if updated is None:
            raise ApplicationStateConflictError('Pending retrieval lost its claim fence')
        if retain_checkpoint:
            if checkpoint is None:
                raise ApplicationStateIntegrityError('Pending append has no committed checkpoint image')
            if runtime_view is not None:
                return _detach_retrieval_suffix(updated, runtime_view), True, (updated, checkpoint)
            return updated, True, (updated.model_copy(deep=True), checkpoint)
        return updated, True

    @staticmethod
    def _validate_pending_retrieval_suffix(conn, turn, events):
        from .native_execution import _append_owned_native_events, uses_build_source_observation

        try:
            with storage_phase("execution_validation"):
                if not uses_build_source_observation(turn.graph_context_execution):
                    raise ValueError('Build read append requires its locked source observation')
                execution = _append_owned_native_events(turn, events)
        except (ValueError, TypeError, KeyError, AttributeError) as exc:
            raise ApplicationStateValidationError(str(exc)) from exc
        if turn.claim_expires_at <= repo.database_clock(conn):
            raise ApplicationStateConflictError('Pending retrieval claim expired before append')
        return execution

    def authorize_pending_native_read(self, world_id, conversation_id, turn_id, *,
                                      expected_revision, expected_attempt, event_id,
                                      record_kind, record_ids, authorize_current_access,
                                      checkpoint_handoff=None, runtime_view=None):
        from .native_reads import authorize_read
        return self._pending_native_read_operation(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            producer=authorize_read, event_id=event_id, record_kind=record_kind, record_ids=record_ids,
            authorize_current_access=authorize_current_access, checkpoint_handoff=checkpoint_handoff,
            runtime_view=runtime_view)

    def observe_pending_native_read(self, world_id, conversation_id, turn_id, *,
                                    expected_revision, expected_attempt, event_id,
                                    authorization_event_id, reads, unavailable_ids, authorize_current_access,
                                    checkpoint_handoff=None, runtime_view=None):
        from .native_reads import observe_selected_read_locked
        return self._pending_native_read_operation(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            producer=observe_selected_read_locked, event_id=event_id,
            authorization_event_id=authorization_event_id, reads=reads, unavailable_ids=unavailable_ids,
            authorize_current_access=authorize_current_access, checkpoint_handoff=checkpoint_handoff,
            runtime_view=runtime_view)

    def authorize_pending_native_retrieval(self, world_id, conversation_id, turn_id, *,
                                           expected_revision, expected_attempt, authorization,
                                           prepared_input_proof, authorize_current_access):
        """Admit exact native SDK bytes under the pending pointer/claim fence.

        This grants dispatch admission only. Core public access and selected-read
        admission remain with their existing IO owners. Exact replay is non-fresh.
        """
        from .native_retrieval import NativeRetrievalAuthorizedV1, verify_input
        from .build_pending_app_coverage import pending_writer_access_pages
        world_id = _world_id(world_id)
        if (type(authorization) is not NativeRetrievalAuthorizedV1
                or type(expected_revision) is not int or expected_revision < 1
                or type(expected_attempt) is not int or expected_attempt < 1
                or not callable(authorize_current_access)):
            raise ApplicationStateValidationError('Pending retrieval requires its exact native authorization and access owner')
        try:
            authorization = NativeRetrievalAuthorizedV1.model_validate_json(authorization.model_dump_json(by_alias=True))
        except (ValueError, TypeError, AttributeError) as exc:
            raise ApplicationStateValidationError(str(exc)) from exc
        with _execution_append_transaction(lambda _name: nullcontext()) as conn:
            turn = self._pending_source_turn_locked(conn, world_id, conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt)
            pages = pending_writer_access_pages(turn)
            if authorize_current_access(conn, turn, pages) is not True:
                raise ApplicationStateConflictError('Current App access does not authorize native retrieval')
            try:
                verify_input(turn, authorization, prepared_input_proof,
                    reuse_locked_pending_turn=_locked_pending_append_input(turn, authorize_current_access) is not None)
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
            if authorize_current_access(conn, turn, pages) is not True:
                raise ApplicationStateConflictError('Current App access changed during native retrieval proof')
            if turn.claim_expires_at <= repo.database_clock(conn):
                raise ApplicationStateConflictError('Pending native retrieval claim expired during proof')
            prior = [e for e in turn.graph_context_execution.events if e.event_id == authorization.event_id]
            if prior:
                if len(prior) == 1 and prior[0] == authorization:
                    return turn, False
                raise ApplicationStateConflictError('Pending retrieval identity was reused with changed content')
            return self._append_pending_retrieval_suffix(conn, turn, (authorization,))

    def record_pending_native_selection(self, world_id, conversation_id, turn_id, *,
                                        expected_revision, expected_attempt, selection,
                                        producer_proof, authorize_current_access, checkpoint_handoff=None):
        """Join native choices to their protected actual SDK request/response."""
        from .native_retrieval import NativeRetrievalSelectedV1, NativeRetrievalSelectedV2, verify_selection
        from .build_pending_app_coverage import pending_writer_access_pages
        from .context_trace import controller_response_item_id
        from .context_trace_store import read_selection_response_trace
        world_id = _world_id(world_id)
        if (type(selection) not in (NativeRetrievalSelectedV1, NativeRetrievalSelectedV2)
                or type(expected_revision) is not int or expected_revision < 1
                or type(expected_attempt) is not int or expected_attempt < 1
                or not callable(authorize_current_access)):
            raise ApplicationStateValidationError('Pending native selection requires its exact producer and access owner')
        try:
            selection = type(selection).model_validate_json(selection.model_dump_json(by_alias=True))
        except (ValueError, TypeError, AttributeError) as exc:
            raise ApplicationStateValidationError(str(exc)) from exc
        guarded_prefix = None
        if type(checkpoint_handoff) is NativeCheckpointHandoff:
            owned = checkpoint_handoff.take(world_id, conversation_id, turn_id, expected_revision, expected_attempt,
                final_event_types=(ProviderOutcomeEventV1,))
            if owned is not None and _locked_pending_append_input(owned[0], authorize_current_access) is not None:
                guarded_prefix = owned
        with _execution_append_transaction(lambda _name: nullcontext()) as conn:
            turn = self._pending_source_turn_locked(conn, world_id, conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt, guarded_prefix=guarded_prefix)
            pages = pending_writer_access_pages(turn)
            if authorize_current_access(conn, turn, pages) is not True:
                raise ApplicationStateConflictError('Current App access does not authorize native selection')
            try:
                item_id = controller_response_item_id(
                    selection.controller_attempt_id, turn.graph_context_receipt.context_receipt_sha256)
                captured = read_selection_response_trace(conn, turn, item_id)
                verify_selection(turn, selection, producer_proof, captured,
                    reuse_locked_pending_turn=_locked_pending_append_input(turn, authorize_current_access) is not None)
                if selection.operation == 'finish_retrieval':
                    self._require_pending_native_rules_closed(conn, turn)
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
            if authorize_current_access(conn, turn, pages) is not True:
                raise ApplicationStateConflictError('Current App access changed during native selection proof')
            if turn.claim_expires_at <= repo.database_clock(conn):
                raise ApplicationStateConflictError('Pending native selection claim expired during proof')
            prior = [e for e in turn.graph_context_execution.events if e.event_id == selection.event_id]
            if prior:
                if len(prior) == 1 and prior[0] == selection:
                    return turn, False
                raise ApplicationStateConflictError('Pending native selection identity was reused with changed content')
            if guarded_prefix is None:
                return self._append_pending_retrieval_suffix(conn, turn, (selection,))
            return self._append_pending_retrieval_suffix(conn, turn, (selection,), guarded_image=guarded_prefix[1])

    def enter_pending_app_page_sdk(self, world_id, conversation_id, turn_id, *,
                                    expected_revision, expected_attempt, outcome,
                                    prepared_request_json, authorize_current_access,
                                    checkpoint_handoff=None, runtime_view=None):
        """True is the one-shot SDK-entry grant for an already admitted request.

        A lost entry response must not be retried as another model call. Exact
        recorded entry is non-fresh; stale revision/claim or changed entry is a
        conflict. The host App access callback performs no Core/network IO.
        """
        from .native_execution import BuildAppPageSelectionAuthorizedV1, BuildSourceScopeAuthorizedV1
        from .types import ProviderAttemptAuthorizedEventV5
        from .build_source_free import BuildAppPageCatalogObservedV1
        world_id = _world_id(world_id)
        if (type(outcome) is not ProviderOutcomeEventV1 or outcome.outcome != 'sdk_entered'
                or type(expected_revision) is not int or expected_revision < 1
                or type(expected_attempt) is not int or expected_attempt < 1
                or not callable(authorize_current_access)):
            raise ApplicationStateValidationError('Pending SDK entry requires its actual outcome and App access owner')
        try:
            outcome = ProviderOutcomeEventV1.model_validate_json(outcome.model_dump_json(by_alias=True))
        except (ValueError, TypeError, AttributeError) as exc:
            raise ApplicationStateValidationError(str(exc)) from exc
        owned = _take_pending_checkpoint(checkpoint_handoff, authorize_current_access,
            world_id, conversation_id, turn_id, expected_revision, expected_attempt)
        guarded_prefix = (_pending_provider_checkpoint(owned, outcome.provider_attempt_id, context_phase='navigate')
                          or _pending_provider_checkpoint(owned, outcome.provider_attempt_id, context_phase='select')
                          or _pending_provider_checkpoint(owned, outcome.provider_attempt_id))
        with _execution_append_transaction(lambda _name: nullcontext()) as conn:
            turn = self._pending_source_turn_locked(conn, world_id, conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt, guarded_prefix=guarded_prefix)
            authorizations = [event for event in turn.graph_context_execution.events
                              if isinstance(event, ProviderAttemptAuthorizedEventV1)]
            authorization = authorizations[-1] if authorizations else None
            initial = (type(authorization) is ProviderAttemptAuthorizedEventV5 and authorization.context_phase == 'select'
                       or type(authorization) is BuildSourceScopeAuthorizedV1)
            writer_selection = (type(authorization) is ProviderAttemptAuthorizedEventV5 and authorization.context_phase == 'writer_selection')
            from .build_pending_app_coverage import BuildAppCoverageAuthorizedV1, pending_app_coverage_reads
            from .native_retrieval import NativeRetrievalAuthorizedV1
            if (not initial and not writer_selection and type(authorization) not in (BuildAppPageSelectionAuthorizedV1, BuildAppCoverageAuthorizedV1, NativeRetrievalAuthorizedV1)
                    or authorization is None or outcome.provider_attempt_id != authorization.provider_attempt_id):
                raise ApplicationStateValidationError('Pending SDK entry lacks its latest admitted Build controller')
            self._validate_pending_prompt(conn, turn, authorization, prepared_request_json)
            catalogs = [event for event in turn.graph_context_execution.events
                        if type(event) is BuildAppPageCatalogObservedV1]
            from .build_pending_app_coverage import pending_writer_access_pages
            pages = (pending_writer_access_pages(turn) if writer_selection or type(authorization) is NativeRetrievalAuthorizedV1
                else tuple(row.page for row in pending_app_coverage_reads(turn.graph_context_receipt, turn.graph_context_execution, allow_missing_target=True))
                if type(authorization) is BuildAppCoverageAuthorizedV1 else None if initial else catalogs[0].pages)
            if authorize_current_access(conn, turn, pages) is not True:
                raise ApplicationStateConflictError('Current App access does not authorize SDK entry')
            if turn.claim_expires_at <= repo.database_clock(conn):
                raise ApplicationStateConflictError('Pending SDK entry claim expired during access validation')
            prior = [event for event in turn.graph_context_execution.events
                     if isinstance(event, ProviderOutcomeEventV1)
                     and event.provider_attempt_id == authorization.provider_attempt_id]
            if prior:
                if len(prior) == 1 and prior[0] == outcome:
                    return turn, False
                raise ApplicationStateConflictError('Pending controller already has an observed SDK outcome')
            if type(authorization) is NativeRetrievalAuthorizedV1:
                return self._append_pending_retrieval_suffix(conn, turn, (outcome,))
            if not writer_selection and guarded_prefix is None:
                return self._append_pending_checked(conn, turn, outcome, expected_revision,
                    authorize_current_access=authorize_current_access)
            updated, fresh, committed = self._append_pending_checkpoint_step(conn, turn, outcome, expected_revision,
                authorize_current_access=authorize_current_access, guarded_prefix=guarded_prefix,
                checkpoint_handoff=checkpoint_handoff, runtime_view=runtime_view)
        if committed is not None:
            checkpoint_handoff.committed = committed
        return updated, fresh

    def append_build_contextual_reasoning(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, event, captured, authorize_current_access,
            prepared=None):
        """Append a contextual SDK step under the active Build claim and access fence."""
        from .build_contextual_execution import (
            BuildReasoningAuthorizedV1, BuildReasoningSettledV1, REASONING_EVENTS, reasoning_body, request_hash,
        )
        from .build_source_free import build_observations
        from .contextual_followup import ContextualBuildSearchV1, ContextualHandoffV1
        from .rules_authority_types import canonical_sha256

        if type(event) not in REASONING_EVENTS or not callable(authorize_current_access):
            raise ApplicationStateValidationError("Contextual reasoning requires its Build owner")
        with unit_of_work(_ready_dsn()) as conn:
            turn = self._pending_source_turn_locked(conn, _world_id(world_id), conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt)
            if authorize_current_access(conn, turn, None) is not True:
                raise ApplicationStateConflictError("Current access does not authorize Build reasoning")
            _, observation = build_observations(turn.graph_context_receipt)
            if (captured.world_id, captured.conversation_id, captured.pointer_revision,
                    captured.turn_id, captured.dialogue[-1].text) != (
                    turn.world_id, turn.conversation_id, observation.pointer_revision, turn.turn_id, turn.user_text):
                raise ApplicationStateValidationError("Contextual dialogue changed its Build turn")
            try:
                if type(event) is BuildReasoningAuthorizedV1:
                    import json
                    from hashlib import sha256

                    pairs = tuple(zip(captured.dialogue[:-1:2], captured.dialogue[1:-1:2], strict=True))
                    pins = turn.graph_context_receipt.assembled_input.included_history
                    actual_pins = tuple((answer.turn_id, sha256(answer.text.encode()).hexdigest())
                                        for _, answer in pairs if answer.text)
                    if (actual_pins != tuple((pin.turn_id, pin.answer_sha256) for pin in pins)
                            or any(user.role != "user" or answer.role != "assistant"
                                or user.turn_id != answer.turn_id for user, answer in pairs)):
                        raise ValueError("Contextual dialogue differs from the frozen opening history")
                    from .revision_offer import RevisionOffer
                    if any(isinstance(answer.proposed_work, RevisionOffer) for _, answer in pairs):
                        # Rebind the support summary to the original opening under the owner lock.
                        frozen = repo.list_build_dialogue(conn, turn.world_id, turn.conversation_id,
                                                          before_sequence=turn.sequence)
                        stored = {UUID(row["turn_id"]): (row["user"], row.get("collaboration")) for row in frozen}
                    else:
                        stored = {key: (user, card) for key, user, card in conn.execute(
                            "SELECT turn_id, user_text, COALESCE(jsonb_path_query_first(completion, "
                            "'$.answer_segments[*] ? (@.kind == \"revision_offer\")'), completion->'collaboration') "
                            "FROM agent.turn "
                            "WHERE world_id=%s AND conversation_id=%s AND status='completed' "
                            "AND sequence<%s AND turn_id=ANY(%s)",
                            (turn.world_id, turn.conversation_id, turn.sequence, [user.turn_id for user, _ in pairs]),
                        ).fetchall()}
                    for user, answer in pairs:
                        if user.turn_id not in stored or stored[user.turn_id][0] != user.text:
                            raise ValueError("Contextual dialogue changed earlier user messages")
                        card = answer.proposed_work
                        if stored[user.turn_id][1] != (card.model_dump(mode="json") if card is not None else None):
                            raise ValueError("Contextual dialogue changed earlier proposed work")
                    body = json.loads(prepared.body)
                    if (event.input_sha256 != canonical_sha256(captured)
                            or event.sdk_attempt_id != UUID(prepared.attempt_id)
                            or event.body_sha256 != request_hash(prepared)
                            or (prepared.provider, prepared.model, prepared.api_mode) !=
                               ("openai", "gpt-6-luna", "responses")
                            or body != reasoning_body(captured)):
                        raise ValueError("Contextual authorization differs from its exact prepared input")
                if type(event) is BuildReasoningSettledV1:
                    event.proposal.require_input(captured)
                    expected_search = (ContextualBuildSearchV1.from_proposal(
                        captured, event.proposal, submission_id=turn.idempotency_key)
                        if isinstance(event.proposal.result, ContextualHandoffV1) else None)
                    if event.search != expected_search:
                        raise ValueError("Contextual query differs from its admitted proposal")
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
            return self._append_pending_checked(conn, turn, event, expected_revision,
                authorize_current_access=authorize_current_access)

    def complete_inventory(self, world_id, conversation_id, turn_id, *, result,
            expected_revision, expected_attempt, authorize_current_access):
        from .inventory_answer import bind

        with self._transaction(_ready_dsn()) as conn:
            turn = self._pending_source_turn_locked(conn, _world_id(world_id), conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt, allow_revision=True)
            if authorize_current_access(turn.world_id) is not True:
                raise ApplicationStateConflictError("Lost access to inventory")
            execution = turn.graph_context_execution
            if getattr(execution.events[-1], "world_action", None) == "read_saved_lineup":
                from .inventory_answer import read_lineup

                if result is not None:
                    raise ApplicationStateConflictError("Lineup must come from the saved encounter")
                result = read_lineup(conn, execution.policy.action.intent, authorize_current_access)
            execution, completion = bind(turn, result)
            repo.finish_retrieval_checkpoint(conn, turn)
            updated = repo.complete_claimed_turn(conn, world_id=turn.world_id, turn_id=turn.turn_id,
                expected_revision=turn.revision, expected_attempt=turn.attempt,
                assistant_text=completion.answer_segments[0].text, completion=completion,
                graph_context_execution=execution)
            if updated is None:
                raise ApplicationStateConflictError("Inventory claim expired before completion")
        return updated, True

    def complete_revision_replay(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, authorize_current_access):
        from .revision_objective import verify_focus_locked
        from .revision_replay import ALREADY_SAVED, bind

        with self._transaction(_ready_dsn()) as conn:
            turn = self._pending_source_turn_locked(conn, _world_id(world_id), conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt,
                allow_native_build_intent=True, allow_revision=True)
            if not callable(authorize_current_access) or authorize_current_access(conn, turn, None) is not True:
                raise ApplicationStateConflictError("Current access does not authorize saved reply")
            try:
                execution, completion = bind(turn)
                verify_focus_locked(conn, turn, execution.events[-2].revision_response.objective)
            except (ValueError, IndexError, AttributeError) as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
            repo.finish_retrieval_checkpoint(conn, turn)
            updated = repo.complete_claimed_turn(conn, world_id=turn.world_id, turn_id=turn.turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt,
                assistant_text=ALREADY_SAVED, completion=completion, graph_context_execution=execution)
            if updated is None:
                raise ApplicationStateConflictError("Saved reply claim expired before completion")
        return updated, True

    def complete_build_contextual_reasoning(self, world_id, conversation_id, turn_id, *,
            expected_revision, expected_attempt, authorize_current_access):
        """Close a contextual answer without granting acquisition or writer authority."""
        from .build_contextual_execution import conversation_completion
        from .retry import require_leaf

        with unit_of_work(_ready_dsn()) as conn:
            turn = self._pending_source_turn_locked(conn, _world_id(world_id), conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt)
            require_leaf(conn, turn)
            if authorize_current_access(conn, turn, None) is not True:
                raise ApplicationStateConflictError("Current access does not authorize Build completion")
            completion = conversation_completion(turn.graph_context_receipt, turn.graph_context_execution)
            if completion is None:
                raise ApplicationStateValidationError("Build reasoning has no acknowledged conversation reply")
            repo.finish_retrieval_checkpoint(conn, turn)
            updated = repo.complete_claimed_turn(conn, world_id=turn.world_id, turn_id=turn.turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt,
                assistant_text=completion.answer_segments[0].text, completion=completion,
                graph_context_execution=turn.graph_context_execution)
            if updated is None:
                raise ApplicationStateConflictError("Build reasoning claim expired before completion")
        return updated, True

    def _append_pending_checked(self, conn, turn, event, expected_revision, *additional_events,
                                authorize_current_access, allow_native_build_intent=False,
                                start_checkpoint=False):
        """Append only after the caller's locked claim and proof checks."""
        from .native_execution import SurfaceNativeExecutionV1, uses_build_source_observation
        prior = turn.graph_context_execution
        try:
            if (not uses_build_source_observation(prior)
                    and not (allow_native_build_intent and type(prior) is SurfaceNativeExecutionV1)):
                raise ValueError('Observed Build append requires its exact execution owner')
            execution = self._bind_execution_append(turn.graph_context_receipt,
                prior.model_copy(update={'events': [*prior.events, event, *additional_events]}))
        except (ValueError, TypeError, KeyError, AttributeError) as exc:
            raise ApplicationStateValidationError(str(exc)) from exc
        if turn.claim_expires_at <= repo.database_clock(conn):
            raise ApplicationStateConflictError('Pending claim expired before verified append')
        locked_turn = _locked_pending_append_input(turn, authorize_current_access)
        if start_checkpoint and locked_turn is not None and type(prior) is SurfaceNativeExecutionV1:
            updated = repo.append_retrieval_checkpoint(conn, locked_turn, execution, start_checkpoint=True)
        else:
            updated = self._persist_execution_append(conn, world_id=turn.world_id, turn_id=turn.turn_id,
                expected_revision=expected_revision, execution=execution, locked_turn=locked_turn)
        if updated is None:
            raise ApplicationStateConflictError('Pending verified append lost its claim fence')
        return updated, True

    def record_pending_app_controller_outcome(self, world_id, conversation_id, turn_id, *,
                                              expected_revision, expected_attempt, outcome,
                                              authorize_current_access, checkpoint_handoff=None, runtime_view=None):
        """Record the actual resolved/unknown observation; never grant SDK entry."""
        from .native_execution import BuildAppPageSelectionAuthorizedV1, BuildSourceScopeAuthorizedV1
        from .types import ProviderAttemptAuthorizedEventV5
        from .build_source_free import BuildAppPageCatalogObservedV1
        world_id = _world_id(world_id)
        if (type(outcome) is not ProviderOutcomeEventV1 or outcome.outcome == 'sdk_entered'
                or type(expected_revision) is not int or expected_revision < 1
                or type(expected_attempt) is not int or expected_attempt < 1
                or not callable(authorize_current_access)):
            raise ApplicationStateValidationError('Pending outcome requires its actual non-entry observation and App owner')
        try:
            outcome = ProviderOutcomeEventV1.model_validate_json(outcome.model_dump_json(by_alias=True))
        except (ValueError, TypeError, AttributeError) as exc:
            raise ApplicationStateValidationError(str(exc)) from exc
        owned = _take_pending_checkpoint(checkpoint_handoff, authorize_current_access,
            world_id, conversation_id, turn_id, expected_revision, expected_attempt)
        guarded_prefix = (
            _pending_provider_checkpoint(owned, outcome.provider_attempt_id,
                context_phase='navigate', prior_outcomes=('sdk_entered',))
            or _pending_provider_checkpoint(owned, outcome.provider_attempt_id,
                context_phase='select', prior_outcomes=('sdk_entered',))
            or _pending_provider_checkpoint(owned, outcome.provider_attempt_id, prior_outcomes=('sdk_entered',))
        )
        with _execution_append_transaction(lambda _name: nullcontext()) as conn:
            turn = self._pending_source_turn_locked(conn, world_id, conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt, guarded_prefix=guarded_prefix)
            authorizations = [event for event in turn.graph_context_execution.events
                              if isinstance(event, ProviderAttemptAuthorizedEventV1)]
            authorization = authorizations[-1] if authorizations else None
            initial = (type(authorization) is ProviderAttemptAuthorizedEventV5 and authorization.context_phase == 'select'
                       or type(authorization) is BuildSourceScopeAuthorizedV1)
            writer_selection = (type(authorization) is ProviderAttemptAuthorizedEventV5 and authorization.context_phase == 'writer_selection')
            from .build_pending_app_coverage import BuildAppCoverageAuthorizedV1, pending_app_coverage_reads
            from .native_retrieval import NativeRetrievalAuthorizedV1
            if (not initial and not writer_selection and type(authorization) not in (BuildAppPageSelectionAuthorizedV1, BuildAppCoverageAuthorizedV1, NativeRetrievalAuthorizedV1)
                    or authorization is None or authorization.provider_attempt_id != outcome.provider_attempt_id):
                raise ApplicationStateValidationError('Pending outcome differs from its latest Build controller')
            catalogs = [event for event in turn.graph_context_execution.events
                        if type(event) is BuildAppPageCatalogObservedV1]
            from .build_pending_app_coverage import pending_writer_access_pages
            pages = (pending_writer_access_pages(turn) if writer_selection or type(authorization) is NativeRetrievalAuthorizedV1
                else tuple(row.page for row in pending_app_coverage_reads(turn.graph_context_receipt, turn.graph_context_execution, allow_missing_target=True))
                if type(authorization) is BuildAppCoverageAuthorizedV1 else None if initial else catalogs[0].pages)
            if authorize_current_access(conn, turn, pages) is not True:
                raise ApplicationStateConflictError('Current App access does not authorize pending outcome admission')
            if turn.claim_expires_at <= repo.database_clock(conn):
                raise ApplicationStateConflictError('Pending outcome claim expired during access validation')
            prior = [event for event in turn.graph_context_execution.events if event.event_id == outcome.event_id]
            if prior:
                if len(prior) == 1 and prior[0] == outcome:
                    return turn, False
                raise ApplicationStateConflictError('Pending outcome identity was reused with changed content')
            if writer_selection or guarded_prefix is not None:
                updated, fresh, committed = self._append_pending_checkpoint_step(conn, turn, outcome, expected_revision,
                    authorize_current_access=authorize_current_access, guarded_prefix=guarded_prefix,
                    checkpoint_handoff=checkpoint_handoff if outcome.outcome == 'response_received' else None,
                    runtime_view=runtime_view)
            elif type(authorization) is not NativeRetrievalAuthorizedV1:
                return self._append_pending_checked(conn, turn, outcome, expected_revision,
                    authorize_current_access=authorize_current_access)
            else:
                from .native_execution import SurfaceNativeExecutionV1
                if (outcome.outcome != 'response_received' or type(checkpoint_handoff) is not NativeCheckpointHandoff
                        or type(turn.graph_context_execution) is not SurfaceNativeExecutionV1
                        or _locked_pending_append_input(turn, authorize_current_access) is None):
                    return self._append_pending_retrieval_suffix(conn, turn, (outcome,))
                updated, fresh, committed = self._append_pending_retrieval_suffix(
                    conn, turn, (outcome,), retain_checkpoint=True,
                )
        if committed is not None:
            checkpoint_handoff.committed = committed
        return updated, fresh

    def read_pending_app_pages(self, world_id, conversation_id, turn_id, *,
                               expected_revision, expected_attempt, requests,
                               materialize_page, authorize_current_access, following_passage_handles=(),
                               checkpoint_handoff=None, runtime_view=None):
        """Open one admitted ballot's exact pages outside App row locks.

        Settle the completed prefix before reporting a materialization failure to
        the claim owner. Replay uses the original read identities and pointers.
        """
        from . import types as t
        from .build_related_pages import PageReference, RelatedPagesSelection, RelatedPageRead, plan_handle
        from .build_source_free import (BuildAppPageCatalogObservedV1, shared_build_page_catalog,
            shared_build_page_selection, shared_explicit_page_work, current_page_only)
        from .native_execution import uses_build_source_observation
        from .native_reads import authorize_following_passages, saved_page_passage_handles
        from .native_retrieval import NativeRetrievalSelectedV2
        world_id = _world_id(world_id)
        if (type(requests) is not tuple or not requests
                or any(type(row) is not tuple or len(row) != 3 or any(type(value) is not UUID for value in row)
                       for row in requests)
                or any(len(set(column)) != len(requests) for column in zip(*requests))
                or type(expected_revision) is not int or expected_revision < 1
                or type(expected_attempt) is not int or expected_attempt < 1
                or type(following_passage_handles) is not tuple
                or not callable(materialize_page) or not callable(authorize_current_access)):
            raise ApplicationStateValidationError('Pending page read requires its exact host selection and read/access owners')
        guarded_prefix = _take_pending_checkpoint(checkpoint_handoff, authorize_current_access,
            world_id, conversation_id, turn_id, expected_revision, expected_attempt)
        with _execution_append_transaction(lambda _name: nullcontext()) as conn:
            before = self._pending_source_turn_locked(conn, world_id, conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt, guarded_prefix=guarded_prefix,
                allow_native_build_intent=True)
            pending_owner = uses_build_source_observation(before.graph_context_execution)
            if not pending_owner and shared_explicit_page_work(before.graph_context_execution) is None:
                raise ApplicationStateValidationError('Selected saved pages require admitted Build evidence-seeking work')
            detached = type(runtime_view) is Turn and runtime_view is not before and runtime_view == before
            if guarded_prefix is not None and not detached:
                raise ApplicationStateConflictError('Pending saved-page runtime view differs from its acknowledged Turn')
            events = before.graph_context_execution.events
            if shared_build_page_catalog(events) is not None:
                try:
                    pages = tuple(shared_build_page_selection(events, document_id) for document_id, _, _ in requests)
                except ValueError as exc:
                    raise ApplicationStateValidationError(str(exc)) from exc
            else:
                catalogs = [event for event in before.graph_context_execution.events
                            if type(event) is BuildAppPageCatalogObservedV1]
                selections = [event for event in before.graph_context_execution.events if type(event) is RelatedPagesSelection]
                offered = {page.document_id: page for catalog in catalogs for page in catalog.pages}
                if (len(catalogs) != 1 or len(selections) != 1
                        or any(document_id not in offered or document_id not in selections[0].document_ids
                               for document_id, _, _ in requests)):
                    raise ApplicationStateValidationError('Pending page read lacks its actual admitted page choice')
                pages = tuple((offered[document_id], selections[0]) for document_id, _, _ in requests)
            if following_passage_handles:
                ballot = pages[0][1]
                if (_locked_pending_append_input(before, authorize_current_access) is None
                        or type(ballot) is not NativeRetrievalSelectedV2
                        or tuple(plan_handle(pointer) for pointer, _ in pages) != tuple(
                            handle for handle in ballot.selected_handles if handle.startswith('saved-authored-page:'))
                        or saved_page_passage_handles(ballot.selected_handles) != following_passage_handles):
                    raise ApplicationStateValidationError('Saved pages and following passages require one exact Build ballot')
            if authorize_current_access(conn, before, tuple(pointer for pointer, _ in pages)) is not True:
                raise ApplicationStateConflictError('Current App access does not authorize the selected saved page')
            if before.claim_expires_at <= repo.database_clock(conn):
                raise ApplicationStateConflictError('Pending saved-page claim expired before materialization')
            by_document = {event.page.document_id: event for event in events if type(event) is RelatedPageRead}
            event_ids = {event.event_id for event in events}
            read_ids = {event.read_id for event in by_document.values()}
            pending = []
            for (document_id, event_id, read_id), (pointer, selection) in zip(requests, pages):
                prior = by_document.get(document_id)
                if prior is not None:
                    if (pending or prior.event_id != event_id or prior.read_id != read_id
                            or prior.selection_event_id != selection.event_id):
                        raise ApplicationStateConflictError('Pending saved page was already read or read identity was reused')
                    continue
                if event_id in event_ids or read_id in read_ids:
                    raise ApplicationStateConflictError('Pending saved-page event identity is already in use')
                pending.append((pointer, selection.event_id, event_id, read_id))
            if not pending:
                if following_passage_handles:
                    try:
                        authorize_following_passages(before.graph_context_execution, ballot, following_passage_handles,
                            [by_document[document_id] for document_id, _, _ in requests], replay=True)
                    except ValueError as exc:
                        raise ApplicationStateValidationError(str(exc)) from exc
                return runtime_view if detached else before, False, None
            if following_passage_handles and len(pending) != len(requests):
                raise ApplicationStateConflictError('Previously settled pages cannot issue another mixed passage grant')
            sequence = len(events)
            if (pending_owner and guarded_prefix is None
                    and _locked_pending_append_input(before, authorize_current_access) is not None):
                checkpoint = repo.capture_retrieval_checkpoint(conn, before)
                if checkpoint is not None:
                    guarded_prefix = before, checkpoint
            if guarded_prefix is None:
                frozen = (before.graph_context_receipt.context_receipt_sha256,
                          before.graph_context_execution.execution_policy_sha256,
                          t.canonical_sha256(before.graph_context_execution), before.submitted_intent_fingerprint_v2)
        reads = []
        failure = None
        for pointer, selection_id, event_id, read_id in pending:
            try:
                materialized = materialize_page(pointer.model_copy())
                page = PageReference.from_snapshot(pointer, materialized)
                read = RelatedPageRead(event_id=event_id, sequence=sequence + len(reads), read_id=read_id,
                    selection_event_id=selection_id, markdown=materialized['markdown'], page=page)
                if (current_page_only(events)
                        and read.page.content_sha256 != before.graph_context_receipt.work_context.source_basis.content_sha256):
                    raise ValueError('Current-page read changed the captured content')
                reads.append(read)
            except Exception as exc:
                if isinstance(exc, (ValueError, TypeError, KeyError, AttributeError)):
                    failure = ApplicationStateValidationError(str(exc))
                    failure.__cause__ = exc
                else:
                    failure = exc
                if not reads:
                    raise failure
                break
        committed = None
        with _execution_append_transaction(lambda _name: nullcontext()) as conn:
            current = self._pending_source_turn_locked(conn, world_id, conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt, guarded_prefix=guarded_prefix,
                allow_native_build_intent=True)
            if guarded_prefix is None:
                actual = (current.graph_context_receipt.context_receipt_sha256,
                          current.graph_context_execution.execution_policy_sha256,
                          t.canonical_sha256(current.graph_context_execution), current.submitted_intent_fingerprint_v2)
                if actual != frozen:
                    raise ApplicationStateConflictError('Pending request or execution changed during saved-page materialization')
            if authorize_current_access(conn, current, tuple(read.page for read in reads)) is not True:
                raise ApplicationStateConflictError('Current App access changed during saved-page materialization')
            suffix = tuple(reads)
            if failure is None and following_passage_handles:
                from .build_pending_native import read_source_authority
                from .native_corpus import NativeCorpusAuthorityV1

                try:
                    execution = current.graph_context_execution
                    if not isinstance(read_source_authority(current.graph_context_receipt, execution), NativeCorpusAuthorityV1):
                        raise ValueError('Following passages require their frozen source authority')
                    suffix += authorize_following_passages(execution, ballot, following_passage_handles, reads)
                except ValueError as exc:
                    raise ApplicationStateValidationError(str(exc)) from exc
            if guarded_prefix is not None:
                checkpoint = guarded_prefix[1]
                if detached and type(checkpoint_handoff) is NativeCheckpointHandoff:
                    if runtime_view != current:
                        raise ApplicationStateConflictError('Pending saved-page runtime view changed during materialization')
                    updated, fresh, committed = self._append_pending_retrieval_suffix(conn, current, suffix,
                        guarded_image=checkpoint, retain_checkpoint=True, runtime_view=runtime_view)
                else:
                    updated, fresh = self._append_pending_retrieval_suffix(conn, current, suffix,
                        guarded_image=checkpoint)
            else:
                updated, fresh = self._append_pending_checked(conn, current, suffix[0], expected_revision, *suffix[1:],
                    authorize_current_access=authorize_current_access, allow_native_build_intent=not pending_owner)
        if committed is not None:
            checkpoint_handoff.committed = committed
        return updated, fresh, failure

    def authorize_pending_build_opening_with_prompt(self, world_id, conversation_id, turn_id, *,
                                                    expected_revision, expected_attempt,
                                                    provider_attempt_event, prepared_decision_json,
                                                    trace_id, prompt, authorized, authorize_current_access,
                                                    checkpoint_handoff=None, runtime_view=None):
        """Atomically admit exact initial Build bytes and their existing prompt trace."""
        from .types import BuildDraftContextCapturedV1, ProviderAttemptAuthorizedEventV5, validate_provider_envelope_accounting
        from .build_decision_context import validate_prepared
        from .context_trace import TracePromptReference, TraceProviderCall
        from .context_trace_store import append_opening_prompt_locked
        from .native_execution import SurfaceNativeExecutionV1
        world_id = _world_id(world_id)
        if (type(provider_attempt_event) is not ProviderAttemptAuthorizedEventV5
                or provider_attempt_event.context_phase != 'select'
                or type(expected_revision) is not int or expected_revision < 1
                or type(expected_attempt) is not int or expected_attempt < 1
                or type(trace_id) is not UUID or type(prompt) is not TracePromptReference
                or type(authorized) is not TraceProviderCall or not isinstance(prepared_decision_json, str)
                or not callable(authorize_current_access)):
            raise ApplicationStateValidationError('Pending opening requires its exact prepared-input and App access owners')
        try:
            event = ProviderAttemptAuthorizedEventV5.model_validate_json(provider_attempt_event.model_dump_json(by_alias=True))
        except (ValueError, TypeError, AttributeError) as exc:
            raise ApplicationStateValidationError(str(exc)) from exc
        retained = _take_pending_checkpoint(checkpoint_handoff, authorize_current_access,
            world_id, conversation_id, turn_id, expected_revision, expected_attempt)
        if (retained is not None and (tuple(map(type, retained[0].graph_context_execution.events))
                not in ((), (BuildDraftContextCapturedV1,))
                or type(runtime_view) is not Turn or retained[0] != runtime_view
                or retained[0] is runtime_view)):
            retained = None
        committed = None
        with _execution_append_transaction(lambda _name: nullcontext()) as conn:
            turn = self._pending_source_turn_locked(conn, world_id, conversation_id, turn_id,
                expected_revision=expected_revision, expected_attempt=expected_attempt, guarded_prefix=retained)
            initial = turn.graph_context_receipt.assembled_input
            if (event.envelope_sha256 != initial.assembled_input_sha256
                    or event.input_tokens != initial.provider_envelope_input_tokens
                    or event.output_token_reserve != initial.output_token_reserve
                    or event.input_estimator != initial.tokenizer_name
                    or prompt.provider_attempt_id != event.provider_attempt_id
                    or prompt.payload_sha256 != event.envelope_sha256
                    or prompt.payload_utf8_bytes != len(prepared_decision_json.encode())):
                raise ApplicationStateValidationError('Pending opening differs from its frozen first request')
            try:
                validate_prepared(event, turn.graph_context_execution, prepared_decision_json, host_phase='select')
                validate_provider_envelope_accounting(initial, turn.graph_context_execution, event)
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
            if authorize_current_access(conn, turn, None) is not True:
                raise ApplicationStateConflictError('Current App access does not authorize pending opening')
            if any(getattr(prior, 'provider_attempt_id', None) == event.provider_attempt_id
                   for prior in turn.graph_context_execution.events):
                raise ApplicationStateConflictError('Pending opening provider authorization is already committed')
            if (type(checkpoint_handoff) is NativeCheckpointHandoff
                    and type(turn.graph_context_execution) is SurfaceNativeExecutionV1 and type(runtime_view) is Turn
                    and runtime_view is not turn and runtime_view == turn
                    and _locked_pending_append_input(turn, authorize_current_access) is not None):
                updated, fresh, committed = self._append_pending_retrieval_suffix(conn, turn, (event,),
                    guarded_image=retained[1] if retained is not None else None,
                    retain_checkpoint=True, runtime_view=runtime_view)
            else:
                updated, fresh = self._append_pending_checked(conn, turn, event, expected_revision,
                    authorize_current_access=authorize_current_access, start_checkpoint=True)
            trace = append_opening_prompt_locked(conn, updated, trace_id, prompt, authorized)
        if type(checkpoint_handoff) is NativeCheckpointHandoff:
            checkpoint_handoff.committed = committed
        return updated, fresh, trace

    def record_build_draft_context(self, world_id: str, conversation_id: UUID, turn_id: UUID, *,
        expected_revision: int, expected_attempt: int, event):
        from .types import BuildDraftContextCapturedV1
        if not isinstance(event, BuildDraftContextCapturedV1):
            raise ApplicationStateValidationError("Working draft requires its typed capture event")
        return self._append_graph_execution_event(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            event=event, duplicate_key="event_id")

    def record_validated_build_section(
        self, world_id: str, conversation_id: UUID, turn_id: UUID, *,
        expected_revision: int, expected_attempt: int,
        receipt: ValidatedBuildSectionReadV1, source_markdown: str,
    ) -> tuple[Turn, bool]:
        return self._append_graph_execution_event(world_id, conversation_id, turn_id,
            expected_revision=expected_revision, expected_attempt=expected_attempt,
            event=receipt, duplicate_key="event_id", build_source_markdown=source_markdown)

    def admit_retained_source_passages(
        self, world_id: str, conversation_id: UUID, turn_id: UUID, *,
        expected_revision: int, expected_attempt: int, request: dict,
    ) -> tuple[Turn, bool]:
        """Select and persist retained evidence under one reset/claim fence."""
        from . import types as t
        from .source_passage_reuse import retained_candidates
        world_id = _world_id(world_id)
        if (not isinstance(request, dict) or set(request) != {"anchor_ids", "max_chars", "elapsed_ms", "request_id"}
                or not isinstance(request["anchor_ids"], list)
                or not 1 <= len(request["anchor_ids"]) <= 8
                or any(not isinstance(a, str) or not a for a in request["anchor_ids"])
                or len(set(request["anchor_ids"])) != len(request["anchor_ids"])
                or type(request["max_chars"]) is not int or not 1 <= request["max_chars"] <= 12000
                or type(request["elapsed_ms"]) not in {int, float} or not 0 <= request["elapsed_ms"] < float("inf")):
            raise ApplicationStateValidationError("invalid retained source selection")
        try:
            request_id = UUID(str(request["request_id"]))
        except (ValueError, TypeError) as exc:
            raise ApplicationStateValidationError("invalid reuse request identity") from exc
        request_sha = t.canonical_sha256({"anchor_ids": request["anchor_ids"], "max_chars": request["max_chars"]})
        with self._transaction(_ready_dsn()) as conn:
            pointer = repo.lock_world_state(conn, world_id)
            conversation = repo.lock_conversation(conn, world_id, conversation_id)
            turn = _ordinary_mutation_turn(repo.lock_turn(conn, world_id, turn_id), conversation_id)
            if (pointer.active_conversation_id != conversation_id or conversation is None
                    or conversation.status != "active" or turn is None
                    or turn.status != "running"
                    or turn.attempt != expected_attempt or turn.claim_expires_at is None
                    or turn.claim_expires_at <= repo.database_clock(conn)):
                raise ApplicationStateConflictError("retained passage admission lost its active claim")
            execution = turn.graph_context_execution
            if (turn.provenance.surface_id not in {"plan", "play"}
                    or not isinstance(execution, (t.PlanWorldGraphExecutionV3, t.PlayWorldGraphExecutionV1))):
                raise ApplicationStateValidationError("retained passages require current native Plan/Play")
            prior = [e for e in execution.events if isinstance(e, t.SourcePassageReuseEventV1)
                and e.reuse_request_id == request_id]
            if prior:
                if any(e.request_sha256 != request_sha or e.request_turn_revision != expected_revision for e in prior):
                    raise ApplicationStateConflictError("reuse request identity changed its selection")
                return turn, False
            if turn.revision != expected_revision:
                raise ApplicationStateConflictError("retained passage admission lost its revision")
            latest_provider = next((e for e in reversed(execution.events)
                if isinstance(e, (t.ProviderAttemptAuthorizedEventV1, t.ProviderAttemptAuthorizedEventV2))), None)
            latest_outcome = next((e for e in reversed(execution.events)
                if isinstance(e, t.ProviderOutcomeEventV1) and latest_provider is not None
                and e.provider_attempt_id == latest_provider.provider_attempt_id), None)
            if latest_provider is None or latest_outcome is None or latest_outcome.outcome != "response_received":
                raise ApplicationStateValidationError("retained passage admission requires an acknowledged current provider")
            if isinstance(execution, t.PlanWorldGraphExecutionV3):
                from .rules_authority_store import load_turn_rules_locked
                from .rules_authority_events import RulesPlanPacketProviderAuthorizedV1
                rules = load_turn_rules_locked(conn, turn)
                if rules and any(isinstance(e, RulesPlanPacketProviderAuthorizedV1) for e in rules.execution.events):
                    raise ApplicationStateValidationError("Plan packet final writer forbids later Graph reads or providers")
            pins = execution.effective_source_pins()
            if any(a not in pins for a in request["anchor_ids"]) or request["max_chars"] > execution.policy.max_chars_per_source_read:
                raise ApplicationStateValidationError("retained passage selection differs from current scope")
            captured = conn.execute("SELECT payload FROM agent.turn_context_trace WHERE turn_id=%s AND attempt=%s FOR UPDATE",
                (turn_id, expected_attempt)).fetchone()
            if not captured or captured[0].get("capture_status") != "recording":
                return turn, False  # No complete current trace: ordinary fresh reader remains available.
            used = {r.anchor_id for e in execution.events if isinstance(e, t.SOURCE_PASSAGE_EVENTS) for r in e.receipts}
            pending = set(request["anchor_ids"]) - used
            if not pending:
                return turn, False
            candidates = retained_candidates(conn, turn, pending, request["max_chars"])
            events, passages = [], []
            usage = t.source_read_character_usage(execution.policy, execution.events)
            for candidate in candidates:
                if usage + candidate.receipt.returned_chars > execution.policy.max_source_read_chars:
                    continue
                event, passage = candidate.admission(len(execution.events) + len(events), request["elapsed_ms"],
                    request_id, request_sha, expected_revision)
                events.append(event); passages.append(passage)
                usage += candidate.receipt.returned_chars
            if not events:
                return turn, False
            updated_execution = type(execution).model_validate({**execution.model_dump(mode="python", by_alias=True),
                "events": [*execution.events, *events]})
            updated = repo.update_graph_execution(conn, world_id=world_id, turn_id=turn_id,
                expected_revision=expected_revision, execution=updated_execution)
            if updated is None:
                raise ApplicationStateConflictError("retained passage admission lost its claim")
            for event, passage in zip(events, passages, strict=True):
                if append_source_passages_locked(conn, world_id=world_id, turn_id=turn_id,
                        attempt=expected_attempt, event_id=event.event_id, passages=[passage]) is None:
                    raise ApplicationStateIntegrityError("retained passage trace disappeared")
            return updated, True

    def authorize_source_read(
        self, world_id: str, conversation_id: UUID, turn_id: UUID, *,
        expected_revision: int, expected_attempt: int,
        authorization: SourceReadAuthorizationEventV2,
    ) -> tuple[Turn, bool]:
        """Persist the one-shot source-read authorization before the external read."""
        return self._append_graph_execution_event(
            world_id, conversation_id, turn_id, expected_revision=expected_revision,
            expected_attempt=expected_attempt, event=authorization,
            duplicate_key="read_call_id",
        )

    def record_validated_source_read(
        self, world_id: str, conversation_id: UUID, turn_id: UUID, *,
        expected_revision: int, expected_attempt: int,
        receipt: ValidatedSourceReadEventV2,
        source_passages: list[TraceSourcePassage] | None = None,
    ) -> tuple[Turn, bool]:
        """Persist the validated receipt and optional exact trace passages atomically."""
        return self._append_graph_execution_event(
            world_id, conversation_id, turn_id, expected_revision=expected_revision,
            expected_attempt=expected_attempt, event=receipt,
            duplicate_key="event_id", source_passages=source_passages,
        )

    def start_context_trace(
        self, *, world_id: str, conversation_id: UUID, turn_id: UUID,
        expected_revision: int, attempt: int, trace_id: UUID, started_at: datetime,
    ) -> TurnContextTraceV1:
        """Start optional trace capture under the active turn claim."""
        world_id = _world_id(world_id)
        with self._transaction(load_runtime_dsn(), check_schema=True) as conn:
            return begin_context_trace_locked(
                conn, world_id=world_id, conversation_id=conversation_id,
                turn_id=turn_id, expected_revision=expected_revision, attempt=attempt,
                trace_id=trace_id, started_at=started_at,
            )

    def append_context_trace(
        self, *, world_id: str, conversation_id: UUID, turn_id: UUID,
        expected_revision: int, attempt: int, trace_id: UUID,
        observation: ContextTraceObservation,
        following_decisions: tuple[TraceContextDecision, ...] = (),
        following_authorization: TraceProviderCall | None = None,
    ) -> TurnContextTraceV1:
        return TurnContextTraceStore(transaction=self._transaction).append(
            world_id=_world_id(world_id), conversation_id=conversation_id,
            turn_id=turn_id, expected_revision=expected_revision, attempt=attempt,
            trace_id=trace_id, observation=observation, following_decisions=following_decisions,
            following_authorization=following_authorization,
        )

    def mark_context_trace_incomplete(
        self, *, world_id: str, conversation_id: UUID, turn_id: UUID,
        expected_revision: int, attempt: int, trace_id: UUID, failure_code: str,
    ) -> TurnContextTraceV1:
        return self._trace_store().mark_incomplete(
            world_id=_world_id(world_id), conversation_id=conversation_id,
            turn_id=turn_id, expected_revision=expected_revision, attempt=attempt,
            trace_id=trace_id, failure_code=failure_code,
        )

    def read_historical_source_passage(self, reference: TraceHistoricalSourceReferenceV1) -> TraceSourcePassage:
        return self._trace_store().read_historical_passage(reference)

    def list_context_trace_attempts(
        self, *, world_id: str, turn_id: UUID, include_exchange: bool = False, trace_owner=None,
    ) -> list[TurnContextTraceV1]:
        return self._trace_store().list_attempts(
            world_id=_world_id(world_id), turn_id=turn_id, include_exchange=include_exchange, trace_owner=trace_owner,
        )

    def authorize_related_recap_context(
        self, world_id: str, conversation_id: UUID, turn_id: UUID, *,
        expected_revision: int, expected_attempt: int,
        authorization: RelatedRecapContextAuthorizationEventV2,
    ) -> tuple[Turn, bool]:
        """Persist the parent-authorized context scope before the Buddy read."""
        return self._append_graph_execution_event(
            world_id, conversation_id, turn_id, expected_revision=expected_revision,
            expected_attempt=expected_attempt, event=authorization,
            duplicate_key="read_call_id",
        )

    def record_validated_related_recap_context(
        self, world_id: str, conversation_id: UUID, turn_id: UUID, *,
        expected_revision: int, expected_attempt: int,
        result: ValidatedRelatedRecapContextEventV2,
    ) -> tuple[Turn, bool]:
        """Persist context-read metadata without passage text or continuation tokens."""
        return self._append_graph_execution_event(
            world_id, conversation_id, turn_id, expected_revision=expected_revision,
            expected_attempt=expected_attempt, event=result, duplicate_key="event_id",
        )

    def record_related_recap_context_inclusion(
        self, world_id: str, conversation_id: UUID, turn_id: UUID, *,
        expected_revision: int, expected_attempt: int,
        inclusion: RelatedRecapContextProviderInclusionEventV2,
    ) -> tuple[Turn, bool]:
        """Persist context inclusion before its matching provider authorization."""
        return self._append_graph_execution_event(
            world_id, conversation_id, turn_id, expected_revision=expected_revision,
            expected_attempt=expected_attempt, event=inclusion, duplicate_key="event_id",
        )

    def authorize_provider_attempt_v2(
        self, world_id: str, conversation_id: UUID, turn_id: UUID, *,
        expected_revision: int, expected_attempt: int,
        provider_attempt_event: ProviderAttemptAuthorizedEventV2,
        prepared_decision_json: str | None = None,
        graph_reference_decision=None,
    ) -> tuple[Turn, bool]:
        """Authorize a V2 provider envelope that may include validated source reads."""
        return self._append_graph_execution_event(
            world_id, conversation_id, turn_id, expected_revision=expected_revision,
            expected_attempt=expected_attempt, event=provider_attempt_event,
            duplicate_key="provider_attempt_id", prepared_decision_json=prepared_decision_json,
            graph_reference_decision=graph_reference_decision,
        )

    def authorize_build_opening_with_prompt(
        self, world_id, conversation_id, turn_id, *, expected_revision, expected_attempt,
        provider_attempt_event, prepared_decision_json, trace_id, prompt, authorized,
    ):
        from .context_trace_store import append_opening_prompt_locked
        from .native_context import NativeBuildQueryPendingV1
        from .types import ProviderAttemptAuthorizedEventV5

        if (type(provider_attempt_event) is not ProviderAttemptAuthorizedEventV5
                or provider_attempt_event.context_phase != "select"
                or provider_attempt_event.provider_attempt_id != prompt.provider_attempt_id
                or len(prepared_decision_json.encode("utf-8")) != prompt.payload_utf8_bytes):
            raise ApplicationStateValidationError("opening prompt does not bind the prepared decision")
        with self._transaction(_ready_dsn()) as conn:
            turn, fresh = self._append_graph_execution_event(
                world_id, conversation_id, turn_id, expected_revision=expected_revision,
                expected_attempt=expected_attempt, event=provider_attempt_event,
                duplicate_key="provider_attempt_id", prepared_decision_json=prepared_decision_json,
                _connection=conn,
            )
            if not fresh:
                raise ApplicationStateConflictError("opening provider authorization is already committed")
            if not isinstance(getattr(turn.graph_context_receipt, 'native_query', None), NativeBuildQueryPendingV1):
                raise ApplicationStateValidationError("opening prompt requires pending Build Graph admission")
            trace = append_opening_prompt_locked(conn, turn, trace_id, prompt, authorized)
        return turn, fresh, trace

    def authorize_native_play_provider(
        self, world_id: str, conversation_id: UUID, turn_id: UUID, *,
        expected_revision: int, expected_attempt: int,
        provider_attempt_event: ProviderAttemptAuthorizedEventV3,
        prepared_request_json: str,
    ) -> tuple[Turn, bool]:
        """Atomically commit exact Play source inclusion + provider authorization.

        A fresh=False replay is not another SDK send permission. The caller also
        owns the general actual-envelope validation and Rules-domain fence.
        """
        if not isinstance(prepared_request_json, str):
            raise ApplicationStateValidationError("Native Play requires its actual prepared input snapshot")
        return self._append_graph_execution_event(
            world_id, conversation_id, turn_id, expected_revision=expected_revision,
            expected_attempt=expected_attempt, event=provider_attempt_event,
            duplicate_key="provider_attempt_id", native_play_prepared_request_json=prepared_request_json,
        )

    def renew_turn_claim(
        self,
        world_id: str,
        conversation_id: UUID,
        turn_id: UUID,
        *,
        expected_revision: int,
        lease_seconds: int = DEFAULT_TURN_CLAIM_LEASE_SECONDS,
        checkpoint_handoff: NativeCheckpointHandoff | None = None,
        runtime_view: Turn | None = None,
    ) -> Turn:
        world_id = _world_id(world_id)
        _validate_turn_claim_lease(lease_seconds)
        owned = None
        if type(checkpoint_handoff) is NativeCheckpointHandoff:
            attempt = runtime_view.attempt if type(runtime_view) is Turn else None
            owned = checkpoint_handoff.take(world_id, conversation_id, turn_id, expected_revision, attempt)
            if owned is not None and (owned[0] is runtime_view or owned[0] != runtime_view):
                owned = None
        if owned is not None:
            with self._transaction(_ready_dsn()) as conn:
                renewed, checkpoint = repo.renew_retrieval_checkpoint(conn, *owned, lease_seconds=lease_seconds)
            checkpoint_handoff.committed = renewed, checkpoint
            return runtime_view.model_copy(update={'revision': renewed.revision, 'updated_at': renewed.updated_at,
                                                   'claim_expires_at': renewed.claim_expires_at})
        dsn = _ready_dsn()
        with self._transaction(dsn) as conn:
            if not repo.lock_turn_claim_owner(conn, world_id, conversation_id, turn_id):
                raise ApplicationStateNotFoundError(
                    "turn not found in verified World conversation"
                )
            renewed = repo.renew_turn_claim(
                conn,
                world_id=world_id,
                turn_id=turn_id,
                expected_revision=expected_revision,
                lease_seconds=lease_seconds,
            )
            if renewed is None:
                _ordinary_mutation_turn(repo.lock_turn(conn, world_id, turn_id), conversation_id)
                raise ApplicationStateConflictError(
                    "turn claim is expired or fenced by a newer attempt"
                )
        return renewed

    def reserve_plan_authoring_action(self, *, capture, turn_id: UUID, expected_revision: int,
                                      adventure=None, authorize_current_access=None):
        """Reserve an Agent-owned current-Plan proposal under both owners' locks."""
        from .plan_authoring import PlanAuthoringCaptureV1, parse_authoring_capture, reserve_authoring_locked
        if not isinstance(capture,PlanAuthoringCaptureV1):
            raise ApplicationStateValidationError('Exact live Plan authoring capture required')
        with self._transaction(_ready_dsn()) as conn:
            return reserve_authoring_locked(conn, adventure=adventure, authorize_current_access=authorize_current_access,
                capture=parse_authoring_capture(
                capture.model_dump(mode='json',by_alias=True)),turn_id=turn_id,expected_revision=expected_revision)

    def complete_turn(self, result: TurnResult) -> Turn:
        return self._complete_turn(result, prepared_recovery=False)

    def complete_revision_turn(self, result, *, output_proof, expected_rules_revision, work_proof,
                               authorize_current_access, readers, authorize_write, write_paragraph):
        return self._complete_turn(result, prepared_recovery=False, native_output_proof=output_proof,
            expected_rules_revision=expected_rules_revision, native_work_proof=work_proof,
            revision_authority=dict(authorize_current_access=authorize_current_access, readers=readers,
                                    authorize_write=authorize_write, write_paragraph=write_paragraph))

    def complete_pending_native_base_turn(self, result: TurnResult, *, output_proof,
            expected_rules_revision: int, work_proof=None, authorize_current_access):
        """Accept only a pending native reply through its live App pointer owner."""
        with storage_phase("pending_completion_input_validation"):
            if (type(result) is not TurnResult or type(expected_rules_revision) is not int
                    or expected_rules_revision < 1 or not callable(authorize_current_access)):
                raise ApplicationStateValidationError('Pending completion requires its exact output and live App owner')
            result = TurnResult.model_validate_json(result.model_dump_json(by_alias=True))
        return self._complete_turn(result, prepared_recovery=False, native_output_proof=output_proof,
            expected_rules_revision=expected_rules_revision, native_work_proof=work_proof,
            pending_current_access=authorize_current_access)

    def complete_native_base_turn(self, result: TurnResult, *, output_proof,
                                  expected_rules_revision: int, work_proof=None, decision_scope=None) -> Turn:
        """Accept a captured native answer and close its unused Rules scope atomically."""
        return self._complete_turn(result, prepared_recovery=False,
            native_output_proof=output_proof, expected_rules_revision=expected_rules_revision,
            native_work_proof=work_proof, decision_scope=decision_scope)

    def complete_build_graph_reference_turn(self, *, world_id, conversation_id, turn_id,
                                            expected_revision, provider_attempt_id, decision,
                                            request_json, response_json, authorize_placement):
        """Commit the acknowledged Jev nomination and any inert Review atomically."""
        from generationengine.types import DecisionResult
        from application_state.build_proposal.graph_reference_decision import BuildGraphReferenceDecision
        from application_state.build_proposal.graph_reference_review import BuildGraphReferenceReviewService
        from application_state.build_proposal.prose_catalog import catalog_for_build_capability
        from . import types as t
        from .authored_graph_references import object_selections
        from .native_execution import NativeBuildActionV1, SurfaceNativeExecutionV1
        from .retry import require_leaf
        from .rules_authority_store import close_unused_locked
        from .source_writer_output import strict_json

        world_id = _world_id(world_id)
        response_digest = hashlib.sha256(response_json.encode()).hexdigest()
        with self._transaction(_ready_dsn()) as conn:
            _lock_pointer(conn, world_id)
            turn = _ordinary_mutation_turn(repo.lock_turn(conn, world_id, turn_id), conversation_id)
            if turn is None or turn.conversation_id != conversation_id:
                raise ApplicationStateNotFoundError("Build reference turn not found in its World conversation")
            execution = turn.graph_context_execution
            if not isinstance(execution, SurfaceNativeExecutionV1) or not isinstance(execution.policy.action, NativeBuildActionV1):
                raise ApplicationStateValidationError("Graph reference requires a native Build turn")
            if turn.status == "completed":
                binding = execution.events[-1]
                if (type(binding) is t.BuildGraphReferenceCompletionBindingV1
                        and binding.provider_attempt_id == provider_attempt_id
                        and binding.decision_response_sha256 == response_digest
                        and turn.revision == expected_revision + 1):
                    return turn
                raise ApplicationStateConflictError("The Build turn has a different completed result")
            require_leaf(conn, turn)
            if turn.status != "running" or turn.revision != expected_revision:
                raise ApplicationStateConflictError("The Build turn claim changed before Graph reference review")
            action = execution.policy.action
            capability = action.write_capability
            if (type(decision) is not BuildGraphReferenceDecision or capability is None
                    or capability.conversation_id != conversation_id or decision.basis != capability.basis
                    or decision.question != turn.user_text or decision.catalog != catalog_for_build_capability(capability)):
                raise ApplicationStateValidationError("Graph nomination differs from the admitted Build capture")
            captured = next((event for event in execution.events if isinstance(event, t.BuildAuthoredReferencesCapturedV1)), None)
            selections = object_selections(captured.references if captured is not None else None)
            if selections != (() if decision.author_selected is None else (decision.author_selected,)):
                raise ApplicationStateValidationError("Graph nomination changed the admitted author selection")
            opening = next((event for event in execution.events if isinstance(event, t.BuildRequestedWorkResolutionV1)), None)
            authorization = next((event for event in execution.events if isinstance(event, t.ProviderAttemptAuthorizedEventV1)
                                  and event.provider_attempt_id == provider_attempt_id), None)
            if (opening is None or opening.typed_graph_reference != "place_existing_reference"
                    or type(authorization) is not t.ProviderAttemptAuthorizedEventV5
                    or authorization.context_phase != "graph_reference"
                    or authorization.graph_reference_inventory_sha256 != decision.host_inventory_sha256()
                    or authorization.envelope_sha256 != hashlib.sha256(request_json.encode()).hexdigest()):
                raise ApplicationStateValidationError("Graph nomination has no exact authorized request")
            trace_row = conn.execute('SELECT payload FROM agent.turn_context_trace WHERE turn_id=%s AND attempt=%s',
                                     (turn.turn_id, turn.attempt)).fetchone()
            trace = trace_row[0] if trace_row else {}
            responses = [m.get("text") for observation in trace.get("observations", [])
                         if observation.get("kind") == "context_snapshot"
                         for m in observation.get("materials", [])
                         if m.get("item_id", "").startswith(f"unvalidated-controller-decision:{provider_attempt_id}:")]
            if responses != [response_json]:
                raise ApplicationStateValidationError("Graph nomination lacks the actual captured response")
            try:
                decision.require_wire_request(strict_json(request_json))
                nomination = decision.resolve(DecisionResult.model_validate(strict_json(response_json)))
                placement = nomination.placement
                completion = t.BuildGraphReferenceCompletionV1(
                    context_receipt_sha256=execution.context_receipt_sha256,
                    disposition=nomination.disposition, action_id=turn_id if placement is not None else None,
                    placement_sha256=t.canonical_sha256(placement) if placement is not None else None,
                )
                binding = t.BuildGraphReferenceCompletionBindingV1(
                    kind="build_graph_reference_completion_binding_v1", event_id=uuid4(), sequence=len(execution.events),
                    provider_attempt_id=provider_attempt_id, completion_sha256=t.canonical_sha256(completion),
                    claim_graph_event_ids={}, opening_event_id=opening.event_id, decision_response_sha256=response_digest,
                )
                execution = SurfaceNativeExecutionV1.model_validate_json(json.dumps(
                    execution.model_dump(mode="json", by_alias=True) | {
                        "events": [e.model_dump(mode="json", by_alias=True) for e in [*execution.events, binding]],
                    }))
                validate_execution_completion(completion, turn.graph_context_receipt, execution, provider_attempt_id, {})
            except (ValueError, KeyError, TypeError) as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
            if placement is not None:
                BuildGraphReferenceReviewService().stage_in_transaction(
                    conn, turn_id, conversation_id, capability.expected_pointer_revision,
                    placement, capability.boundary_editor_json, capability.draft_markdown,
                    admit=lambda _conn, review: authorize_placement(review),
                )
            close_unused_locked(conn, turn)
            updated = repo.complete_claimed_turn(
                conn, world_id=world_id, turn_id=turn_id, expected_revision=expected_revision,
                expected_attempt=turn.attempt, assistant_text=completion.answer_segments[0].text,
                completion=completion, graph_context_execution=execution,
            )
            if updated is None:
                raise ApplicationStateConflictError("The Build turn claim expired before Graph reference review")
            return updated

    def validate_build_generated_image_application(
        self, *, world_id, turn_id, after_editor_json, after_draft, owner, asset_owner, admit,
    ) -> None:
        """Verify the proposed draft edit on the exact currently authorized Page."""
        from application_state.build_proposal.images import BuildImageService
        from .types import BuildGeneratedImageCompletionV1

        world_id = _world_id(world_id)
        with self._transaction(_ready_dsn()) as conn:
            pointer = _lock_pointer(conn, world_id)
            turn = repo.lock_turn(conn, world_id, turn_id)
            completion = turn.completion if turn is not None else None
            if (turn is None or turn.status != "completed"
                    or type(completion) is not BuildGeneratedImageCompletionV1
                    or completion.placement is None):
                raise ApplicationStateNotFoundError("Generated image placement is unavailable")
            placement = completion.placement
            work = turn.provenance.primary_work
            if (turn.conversation_id != placement.conversation_id
                    or turn.provenance.surface_id != "build" or placement.basis.world_id != world_id
                    or work.kind != "build" or work.object_id != placement.basis.document_id):
                raise ApplicationStateNotFoundError("Generated image placement does not match its Build turn")
            if (pointer.active_conversation_id != placement.conversation_id
                    or pointer.revision != placement.pointer_revision):
                raise ApplicationStateConflictError("The image placement conversation changed")
            admit()
            capability = turn.graph_context_execution.policy.action.write_capability
            self._require_generated_image_saved_page(conn, placement.basis, capability)
            asset = BuildImageService().resolve_conversation_image(
                owner, asset_owner=asset_owner, conversation_id=placement.conversation_id,
                before_sequence=turn.sequence, basis=placement.basis, conn=conn,
            )
            if asset != (placement.asset_id, placement.alt):
                raise ApplicationStateConflictError("The generated image is no longer selected or available")
            placement.require_postimage(
                capability.boundary_editor_json, capability.draft_markdown, after_editor_json, after_draft,
            )
            admit()

    @staticmethod
    def _require_generated_image_saved_page(conn, basis, capability):
        from application_state.content import pages, repository

        state = pages._state(conn, basis.document_id, basis.world_id, lock=True)
        saved = pages._committed_snapshot(conn, state)
        copy = repository.get_working_copy(conn, state.page.work_object_id)
        if (state.page.status != "active" or state.metadata.visibility_state != "internal"
                or state.page.object_revision != basis.registry_revision or saved.revision is None
                or saved.revision.content_sha256 != basis.content_sha256
                or (copy is not None and copy.content_sha256 != basis.content_sha256)):
            raise ApplicationStateConflictError("The captured Page changed before image placement")
        if basis.draft_sha256 != basis.content_sha256:
            from application_state.build_proposal.prose_catalog import freeze_build_prose_catalog

            # The saved bytes can differ from the editor's canonical Markdown.
            # Authenticate every saved block against the same frozen editor.
            saved_basis = basis.model_copy(update={"draft_sha256": basis.content_sha256})
            try:
                freeze_build_prose_catalog(saved_basis, capability.boundary_editor_json, saved.revision.markdown)
            except ValueError as exc:
                raise ApplicationStateConflictError("The captured editor differs from the saved Page") from exc

    def complete_build_generated_image_turn(
        self, *, world_id, conversation_id, turn_id, expected_revision, owner, asset_owner, admit,
    ):
        """Finalize an inert placement using the admitted Build choice and current App state."""
        from application_state.build_proposal.images import BuildImageService
        from application_state.build_proposal.prose_catalog import catalog_for_build_capability
        from application_state.build_proposal.types import BuildGeneratedImagePlacement
        from . import types as t
        from .native_execution import BuildPendingExecutionV1, NativeBuildActionV1, SurfaceNativeExecutionV1
        from .retry import require_leaf
        from .rules_authority_store import close_unused_locked

        world_id = _world_id(world_id)
        with self._transaction(_ready_dsn()) as conn:
            pointer = _lock_pointer(conn, world_id)
            turn = _ordinary_mutation_turn(repo.lock_turn(conn, world_id, turn_id), conversation_id)
            if turn is None or turn.conversation_id != conversation_id:
                raise ApplicationStateNotFoundError("Generated image placement turn is unavailable")
            admit(conn, turn)
            execution = turn.graph_context_execution
            if (not isinstance(execution, (SurfaceNativeExecutionV1, BuildPendingExecutionV1))
                    or not isinstance(execution.policy.action, NativeBuildActionV1)):
                raise ApplicationStateValidationError("Placement requires a native Build turn")
            if (turn.status == "completed" and turn.revision == expected_revision + 1
                    and type(turn.completion) is t.BuildGeneratedImageCompletionV1):
                return turn
            require_leaf(conn, turn)
            if turn.status != "running" or turn.revision != expected_revision:
                raise ApplicationStateConflictError("The Build claim changed before image placement")
            opening = execution.events[-1] if execution.events else None
            if (type(opening) is not t.BuildRequestedWorkResolutionV1
                    or opening.requested_work != "place_generated_image"
                    or opening.resolution.get("source_scope") != "anchored"):
                raise ApplicationStateValidationError("Placement requires its acknowledged Build choice")

            capability = execution.policy.action.write_capability
            target = opening.paragraph_placement.target if opening.paragraph_placement is not None else None
            placement = None
            disposition = "missing_target"
            if capability is not None and target is not None and opening.resolution.get("barrier") is None:
                if (capability.conversation_id != conversation_id or pointer.active_conversation_id != conversation_id
                        or pointer.revision != capability.expected_pointer_revision):
                    raise ApplicationStateConflictError("The captured Build conversation changed")
                basis = capability.basis
                if basis.world_id != world_id or basis.visibility != "internal":
                    raise ApplicationStateConflictError("Open the saved internal page before asking for placement")
                self._require_generated_image_saved_page(conn, basis, capability)
                disposition = "missing_asset"
                try:
                    asset = BuildImageService().resolve_conversation_image(
                        owner, asset_owner=asset_owner, conversation_id=conversation_id,
                        before_sequence=turn.sequence, basis=basis, conn=conn,
                    )
                except ApplicationStateConflictError:
                    disposition = "ambiguous_asset"
                else:
                    if asset is not None:
                        asset_id, alt = asset
                        catalog = catalog_for_build_capability(capability)
                        alias, _ = target.alias.rsplit(":", 1)
                        occurrence = next((item for item in catalog.passages if item.alias == alias), None) if catalog else None
                        if occurrence is None:
                            raise ApplicationStateConflictError("The offered image placement paragraph changed")
                        placement = BuildGeneratedImagePlacement(
                            basis=basis, boundary=target, asset_id=asset_id, alt=alt,
                            conversation_id=conversation_id, pointer_revision=pointer.revision,
                            anchor_text=occurrence.passage,
                        )
                        disposition = "ready"
            completion = t.BuildGeneratedImageCompletionV1(
                context_receipt_sha256=execution.context_receipt_sha256,
                disposition=disposition, placement=placement,
            )
            producer = opening.controller_attempt_id
            binding = t.BuildGeneratedImageCompletionBindingV1(
                kind="build_generated_image_completion_binding_v1", event_id=uuid4(),
                sequence=len(execution.events), provider_attempt_id=producer,
                completion_sha256=t.canonical_sha256(completion), claim_graph_event_ids={},
                opening_event_id=opening.event_id,
            )
            payload = execution.model_dump(mode="json", by_alias=True)
            payload["events"].append(binding.model_dump(mode="json", by_alias=True))
            execution = type(execution).model_validate_json(json.dumps(payload))
            validate_execution_completion(completion, turn.graph_context_receipt, execution, producer, {})
            close_unused_locked(conn, turn)
            updated = repo.complete_claimed_turn(
                conn, world_id=world_id, turn_id=turn_id, expected_revision=expected_revision,
                expected_attempt=turn.attempt, assistant_text=completion.answer_segments[0].text,
                completion=completion, graph_context_execution=execution,
            )
            if updated is None:
                raise ApplicationStateConflictError("The Build claim expired before image placement")
            return updated

    def complete_build_image_move_turn(self, *, world_id, conversation_id, turn_id, expected_revision,
                                       request_json, response_json, admit):
        """Reconstruct the nomination against the locked saved Page and stage an inert Review."""
        from generationengine.types import DecisionResult
        from application_state.build_proposal.image_move_decision import BuildImageMoveDecision, admitted_image_move_choice
        from application_state.build_proposal.image_move_review import BuildImageMoveReviewService
        from application_state.content import pages
        from . import types as t
        from .native_execution import BuildPendingExecutionV1, NativeBuildActionV1, SurfaceNativeExecutionV1
        from .retry import require_leaf
        from .rules_authority_store import close_unused_locked
        from .source_writer_output import strict_json

        world_id = _world_id(world_id)
        response_digest = hashlib.sha256(response_json.encode()).hexdigest()
        request_digest = hashlib.sha256(request_json.encode()).hexdigest()
        with self._transaction(_ready_dsn()) as conn:
            pointer = _lock_pointer(conn, world_id)
            turn = _ordinary_mutation_turn(repo.lock_turn(conn, world_id, turn_id), conversation_id)
            if turn is None or turn.conversation_id != conversation_id:
                raise ApplicationStateNotFoundError("Image move turn is unavailable")
            execution = turn.graph_context_execution
            if not isinstance(execution, (SurfaceNativeExecutionV1, BuildPendingExecutionV1)):
                raise ApplicationStateValidationError("Image movement requires native Build")
            action = execution.policy.action
            opening = next((event for event in execution.events if isinstance(event, t.BuildRequestedWorkResolutionV1)), None)
            if (not isinstance(action, NativeBuildActionV1) or action.image_move_capture is None
                    or opening is None or opening.typed_image_move not in {"move_existing", "unresolved"}
                    or opening.controller_envelope_sha256 != request_digest
                    or opening.controller_response_sha256 != response_digest):
                raise ApplicationStateValidationError("Image movement requires its exact admitted opening")
            if (turn.status == "completed" and turn.revision == expected_revision + 1
                    and type(execution.events[-1]) is t.BuildImageMoveCompletionBindingV1):
                return turn
            require_leaf(conn, turn)
            if turn.status != "running" or turn.revision != expected_revision:
                raise ApplicationStateConflictError("The Build turn claim changed before image move Review")
            capture = action.image_move_capture
            if (capture.conversation_id != conversation_id or pointer.active_conversation_id != conversation_id
                    or pointer.revision != capture.expected_pointer_revision):
                raise ApplicationStateConflictError("The captured image move conversation changed")
            basis = capture.basis
            state = pages._state(conn, basis.document_id, world_id, lock=True)
            saved = pages._committed_snapshot(conn, state)
            if (state.page.status != "active" or state.metadata.visibility_state != "internal"
                    or state.page.object_revision != basis.registry_revision or saved.revision is None
                    or saved.revision.content_sha256 != basis.content_sha256 or saved.presentation is None):
                raise ApplicationStateConflictError("The captured Page changed before image move Review")
            try:
                decision = BuildImageMoveDecision.from_saved(capture, turn.user_text, saved.revision.markdown, saved.presentation)
                answers = decision.opening_answers(
                    strict_json(request_json), DecisionResult.model_validate(strict_json(response_json)),
                    allow_retained=True,
                )
                if admitted_image_move_choice(answers, turn.user_text) != opening.typed_image_move:
                    raise ValueError("The image move choice differs from its admitted response")
                nomination = decision.resolve(answers)
                placement = nomination.placement
                completion = t.BuildImageMoveCompletionV1(
                    context_receipt_sha256=execution.context_receipt_sha256, disposition=nomination.disposition,
                    action_id=turn_id if placement is not None else None,
                    placement_sha256=t.canonical_sha256(placement) if placement is not None else None,
                )
                binding = t.BuildImageMoveCompletionBindingV1(
                    kind="build_image_move_completion_binding_v1", event_id=uuid4(), sequence=len(execution.events),
                    provider_attempt_id=opening.controller_attempt_id, completion_sha256=t.canonical_sha256(completion),
                    claim_graph_event_ids={}, opening_event_id=opening.event_id,
                )
                execution = type(execution).model_validate_json(json.dumps(
                    execution.model_dump(mode="json", by_alias=True) | {
                        "events": [event.model_dump(mode="json", by_alias=True) for event in [*execution.events, binding]],
                    }))
                validate_execution_completion(completion, turn.graph_context_receipt, execution, opening.controller_attempt_id, {})
            except (ValueError, KeyError, TypeError) as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
            if placement is not None:
                BuildImageMoveReviewService().stage_in_transaction(
                    conn, turn_id, conversation_id, capture.expected_pointer_revision, placement, capture.editor_json, admit=admit,
                )
            close_unused_locked(conn, turn)
            repo.finish_retrieval_checkpoint(conn, turn)
            updated = repo.complete_claimed_turn(
                conn, world_id=world_id, turn_id=turn_id, expected_revision=expected_revision,
                expected_attempt=turn.attempt, assistant_text=completion.answer_segments[0].text,
                completion=completion, graph_context_execution=execution,
            )
            if updated is None:
                raise ApplicationStateConflictError("The Build turn claim expired before image move Review")
            return updated

    def complete_plan_authoring_turn(self,result:TurnResult,*,proposal,output_proof,expected_rules_revision:int,work_proof=None):
        """Native evidence acceptance and the Plan result share one transaction."""
        return self._complete_turn(result,prepared_recovery=False,native_output_proof=output_proof,
            expected_rules_revision=expected_rules_revision,authoring_proposal=proposal,native_work_proof=work_proof)

    def complete_plan_authoring_mixed_turn(self,result:NativeRulesMixedTurnResultV1,*,proposal,work_proof=None):
        if not isinstance(result,NativeRulesMixedTurnResultV1):
            raise ApplicationStateValidationError('Plan authoring requires its actual native mixed output proof')
        return self._complete_mixed_turn(result,authoring_proposal=proposal,native_work_proof=work_proof)

    def get_plan_authoring_proposal(self,world_id:str,action_id:UUID):
        """Read the same saved object; missing or mismatched owners never regenerate."""
        from .plan_authoring import validate_stored_authoring_result
        from application_state.plan_action_dialogue import repository as actions
        with self._transaction(_ready_dsn()) as conn:
            action=actions.lock_authoring_action(conn,action_id)
            if action is None or action.basis.world_id!=_world_id(world_id):
                raise ApplicationStateNotFoundError('Plan authoring action not found in this World')
            if action.status!='completed':
                return None
            origin=action.authoring_origin
            if origin is None:
                raise ApplicationStateValidationError('Action is not an Agent-authored Plan proposal')
            turn=repo.get_turn(conn,world_id,origin.turn_id)
            return validate_stored_authoring_result(action,turn)

    def get_plan_authoring_proposal_for_turn(self, *, world_id: str, conversation_id: UUID,
                                           turn_id: UUID, attempt: int):
        """Join a completed authoring turn to its sole Plan-owned saved result."""
        from .plan_authoring import validate_stored_authoring_result, turn_parts
        from application_state.plan_action_dialogue import repository as actions
        with self._transaction(_ready_dsn()) as conn:
            turn = repo.get_turn(conn, _world_id(world_id), turn_id)
            envelope, _ = turn_parts(turn) if turn is not None else (None, None)
            if (envelope is None or envelope.conversation_id != conversation_id
                    or envelope.attempt != attempt or envelope.status != 'completed'):
                raise ApplicationStateIntegrityError('Plan proposal has no exact completed Agent attempt')
            action = actions.get_authoring_for_turn(conn, world_id=world_id, turn_id=turn_id, attempt=attempt)
            if action is None or action.status != 'completed':
                raise ApplicationStateIntegrityError('Completed Plan writing has no paired Plan proposal')
            return validate_stored_authoring_result(action, turn)

    def recover_prepared_build_turn(self, result: TurnResult, *, authorize_current_access=None) -> Turn:
        """Recover an immutable acknowledged proposal, never a provider claim."""
        return self._complete_turn(result, prepared_recovery=True, pending_current_access=authorize_current_access)

    def _complete_turn(self, result: TurnResult, *, prepared_recovery: bool,
                       native_output_proof=None, expected_rules_revision=None, authoring_proposal=None, native_work_proof=None,
                       pending_current_access=None, revision_authority=None, objective_transition=None,
                       journal_outcome=None, atomic_command=None, subject=None, decision_scope=None) -> Turn:
        from .types import BuildAuthoringCompletionV1, BuildImagePreparationCompletionV1
        if prepared_recovery and not isinstance(result.completion, (BuildAuthoringCompletionV1, BuildImagePreparationCompletionV1)):
            raise ApplicationStateValidationError("Recovery requires a typed prepared Build proposal")
        world_id = _world_id(result.world_id)
        from .plan_authoring import lock_authoring_owners,validate_authoring_transaction,validate_stored_authoring_result
        from application_state.plan_action_dialogue import repository as actions
        with self._transaction(check_schema=True) as conn:
            with storage_phase("completion_locked_owner_validation"):
                if pending_current_access is not None and prepared_recovery and type(result.completion) is not BuildAuthoringCompletionV1:
                    raise ApplicationStateValidationError('Pending completion cannot borrow another lifecycle owner')
                if atomic_command is not None:
                    from .document_journal import Write
                    if type(atomic_command) is Write:
                        # Pin the original selection through commit. World precedes conversation and Page.
                        repo.lock_world_state(conn, world_id)
                pending_pointer = _lock_completion_app_pointer(
                    conn, world_id, result.conversation_id, revision_authority["authorize_current_access"]
                    if revision_authority is not None else pending_current_access)
                from .lore_page_review import ProposedLorePage
                from .types import LoreSaveReviewReference
                if isinstance(result.completion, LoreSaveReviewReference):
                    from .lore_page_confirmation import resolve_lore_save_followup_locked

                    reference = resolve_lore_save_followup_locked(
                        conn, world_id=world_id, conversation_id=result.conversation_id, current_turn_id=result.turn_id,
                    )
                    if reference != result.completion:
                        raise ApplicationStateConflictError("The current lore review changed")
                if (journal_outcome is not None or objective_transition is not None or result.graph_write_receipt is not None
                        or isinstance(getattr(result.completion, "collaboration", None), ProposedLorePage)):
                    repo.lock_conversation(conn, world_id, result.conversation_id)
                action=(lock_authoring_owners(conn,authoring_proposal,world_id=world_id,
                    conversation_id=result.conversation_id,turn_id=result.turn_id) if authoring_proposal is not None else None)
                turn = repo.lock_turn(conn, world_id, result.turn_id)
                turn = _ordinary_mutation_turn(turn, result.conversation_id)
                if turn is None or turn.conversation_id != result.conversation_id:
                    raise ApplicationStateNotFoundError("turn not found in verified World conversation")
                if prepared_recovery and self.continuation is not None:
                    self.continuation.verify(conn, turn)
                if revision_authority is not None:
                    from .native_execution import uses_build_source_observation

                    access = revision_authority["authorize_current_access"]
                    if access(conn, turn, None) is not True:
                        raise ApplicationStateConflictError("Revision lost World access")
                    if uses_build_source_observation(turn.graph_context_execution):
                        _validate_completion_app_access(conn, turn, pending_pointer, access)
                else:
                    _validate_completion_app_access(conn, turn, pending_pointer, pending_current_access)
                validate_authoring_transaction(conn,action,authoring_proposal,turn,result,native_output_proof)
                if turn.status == "completed":
                    if atomic_command is not None:
                        # Retries read the completed turn at admission. Matching reply
                        # text cannot establish equality of two domain commands.
                        raise ApplicationStateConflictError("Read the original saved action")
                    stored_binding = None
                    if turn.graph_context_execution is not None:
                        stored_binding = next(
                            (
                                event
                                for event in turn.graph_context_execution.events
                                if isinstance(event, CompletionBindingEventV1)
                            ),
                            None,
                        )
                    if (
                        turn.assistant_text == result.assistant_text
                        and turn.graph_write_receipt == result.graph_write_receipt
                        and turn.completion == result.completion
                        and [item for event in (turn.graph_context_execution.events if turn.graph_context_execution else [])
                            if isinstance(event, BuildSectionAnswerBindingV1) for item in event.bindings] == result.build_section_bindings
                        and turn.revision == result.expected_revision + 1
                        and (
                            turn.graph_context_execution is None
                            or (
                                stored_binding is not None
                                and stored_binding.provider_attempt_id == result.producing_provider_attempt_id
                                and stored_binding.claim_graph_event_ids == result.claim_graph_event_ids
                            )
                        )
                    ):
                        if action is not None and validate_stored_authoring_result(action,turn)!=authoring_proposal:
                            raise ApplicationStateConflictError('Replayed Plan proposal differs from the stored result')
                        return turn
                    raise ApplicationStateConflictError(
                        "completed turn has a different recorded result or a different claim fence"
                    )
                from .retry import require_leaf
                require_leaf(conn, turn)
                allowed_status = {"running", "interrupted"} if prepared_recovery else {"running"}
                if turn.revision != result.expected_revision or turn.status not in allowed_status:
                    raise ApplicationStateConflictError("turn revision or lifecycle state changed")
            native_output_verified = False
            recovered_rules_state = None
            if prepared_recovery:
                from .build_authoring import _native_build,validate_prepared_native_authoring
                if _native_build(turn):
                    captured=conn.execute('SELECT payload FROM agent.turn_context_trace WHERE turn_id=%s AND attempt=%s',
                        (turn.turn_id,turn.attempt)).fetchone()
                    try:
                        recovered_rules_state=validate_prepared_native_authoring(conn,turn,result,
                            trace=captured[0] if captured else {})
                    except (ValueError,TypeError,AttributeError,KeyError,UnicodeError) as exc:
                        raise ApplicationStateValidationError(str(exc)) from exc
                    native_output_verified = True
            conversation_variant = None
            if native_output_proof is not None:
                from .native_rules_output import NativeRulesOutputProofV1, normalize_unused_native_output
                from .rules_authority_store import load_turn_rules_locked
                with storage_phase("completion_locked_proof_inputs"):
                    current = load_turn_rules_locked(conn, turn)
                    if (current is None or current.revision != expected_rules_revision
                            or not isinstance(native_output_proof, NativeRulesOutputProofV1)):
                        raise ApplicationStateConflictError("Native completion differs from its Rules ledger")
                try:
                    with storage_phase("completion_locked_proof_inputs"):
                        captured=conn.execute('SELECT payload FROM agent.turn_context_trace WHERE turn_id=%s AND attempt=%s',
                            (turn.turn_id,turn.attempt)).fetchone()
                    with storage_phase("native_completion_output_verification"):
                        from .types import BuildAuthoringCompletionV1,BuildImagePreparationCompletionV1
                        if isinstance(result.completion,(BuildAuthoringCompletionV1,BuildImagePreparationCompletionV1)):
                            from .build_authoring import normalize_native_authoring
                            completion,bindings,text=normalize_native_authoring(conn,turn,current.execution,native_output_proof,
                                trace=captured[0] if captured else None,work_proof=native_work_proof)
                        else:
                            completion, bindings, text, conversation_variant = normalize_unused_native_output(
                                turn, current.execution, native_output_proof, work_proof=native_work_proof,
                                trace=captured[0] if captured else None, include_variant=True)
                        if (completion != result.completion or bindings != result.claim_graph_event_ids
                                or text != result.assistant_text or result.producing_provider_attempt_id
                                    != (native_output_proof.producing_provider_attempt_id
                                        if completion is not None else None)):
                            raise ValueError("Native result differs from its actual captured output")
                except (ValueError, KeyError, TypeError, AttributeError, UnicodeError) as exc:
                    raise ApplicationStateValidationError(str(exc)) from exc
                native_output_verified = True
            revision_result = None
            if native_output_verified and native_output_proof is not None:
                from . import revision_commit, revision_output

                if revision_output.eligible(turn.graph_context_execution) != (revision_authority is not None):
                    raise ApplicationStateValidationError("Revision requires its own authorized completion")
                if revision_authority is not None:
                    revision_result = revision_commit.commit(conn, turn, native_output_proof, **revision_authority)
            execution = _validated_base_execution_locked(conn, turn, result, revision_result=revision_result,
                prepared_recovery=prepared_recovery, native_output_verified=native_output_verified)
            with storage_phase("completion_before_turn_write"):
                if pending_current_access is not None:
                    _validate_completion_app_access(conn, turn, pending_pointer, pending_current_access)
                if (pending_current_access is not None and not prepared_recovery
                        and turn.claim_expires_at <= repo.database_clock(conn)):
                    raise ApplicationStateConflictError('Pending claim expired during final output verification')
                from .rules_authority_store import close_unused_locked
                # A recovered object does not reopen or erase the failed unused capability.
                if recovered_rules_state != 'failed':
                    close_unused_locked(conn, turn)
            completion_update = repo.complete_prepared_build_turn if prepared_recovery else repo.complete_claimed_turn
            graph_outcome = "committed" if result.graph_write_receipt is not None else journal_outcome
            if graph_outcome is not None and (
                prepared_recovery or turn.provenance.graph_write_root_turn_id is None
                or result.completion is not None or execution is not None
            ):
                raise ApplicationStateValidationError("A Graph write receipt requires the original local operation")
            if objective_transition is None and graph_outcome is not None:
                from .conversation_objective import recovered_transition
                objective_transition = recovered_transition(conn, turn, outcome=graph_outcome)
            if objective_transition is not None:
                from .conversation_objective import append_transition, commit_atomic
                committed = graph_outcome == "committed" or atomic_command is not None
                if (not turn.provenance.owner_reply or result.completion is not None
                        or (objective_transition.outcome == "committed") != committed):
                    raise ApplicationStateValidationError("Objective transition does not match the verified outcome")
                append_transition(conn, turn, objective_transition)
                if atomic_command is not None:
                    commit_atomic(conn, turn, objective_transition, atomic_command, subject, result.assistant_text)
            updated = completion_update(
                conn,
                world_id=world_id,
                turn_id=turn.turn_id,
                expected_revision=result.expected_revision,
                expected_attempt=turn.attempt,
                assistant_text=result.assistant_text,
                completion=result.completion,
                graph_context_execution=execution,
                **({"graph_write_receipt": result.graph_write_receipt} if result.graph_write_receipt else {}),
            )
            if updated is None:
                raise ApplicationStateConflictError(
                    "turn claim expired or was fenced before completion"
                )
            from .types import BuildIntentionalResponseCompletionV1, BuildRequestedWorkResolutionV1, SurfaceNativeCompletionV1

            if conversation_variant is not None:
                from apps.live_control_server.services.conversation_variant_save import variant_review_is_valid
                if not variant_review_is_valid(conversation_variant.definition, native_output_proof.variant_validation):
                    conversation_variant = None
            selected_draft = False
            if isinstance(result.completion, SurfaceNativeCompletionV1):
                from .conversation_drafts import create_drafts, verified_passages
                from application_state.build_proposal.world_suggestion import store as store_build_suggestion

                if result.completion.surface_id == "build":
                    store_build_suggestion(conn, updated)
                if passages := verified_passages(execution, result.completion):
                    create_drafts(conn, world_id=world_id, conversation_id=turn.conversation_id,
                                  turn_id=turn.turn_id, passages=passages)
            if isinstance(result.completion, (BuildIntentionalResponseCompletionV1, SurfaceNativeCompletionV1)) and execution is not None:
                selected_draft = any(
                    isinstance(event, BuildRequestedWorkResolutionV1)
                    and event.requested_work == "draft_in_conversation"
                    and event.operation == "answer_from_sources"
                    and event.resolution["barrier"] is None
                    for event in execution.events
                )
                if selected_draft:
                    from .conversation_drafts import create_draft

                    if not result.assistant_text.strip():
                        raise ApplicationStateValidationError("Conversation draft requires Markdown text")
                    markdown = result.assistant_text
                    if conversation_variant is not None:
                        from apps.live_control_server.services.conversation_variant_markdown import render_variant_markdown

                        markdown = render_variant_markdown(conversation_variant.definition)
                    create_draft(
                        conn, world_id=world_id, conversation_id=turn.conversation_id,
                        turn_id=turn.turn_id, markdown=markdown,
                    )
            if conversation_variant is not None:
                from .build_saved_statblock import BuildSavedStatblockReadV1
                from .conversation_variant_save import store_review

                if not selected_draft:
                    raise ApplicationStateValidationError("Statblock review requires a conversation draft")
                bases = [
                    event for event in execution.events
                    if isinstance(event, BuildSavedStatblockReadV1)
                    and event.event_id == conversation_variant.base_event_id
                ]
                if len(bases) != 1:
                    raise ApplicationStateValidationError("Statblock review requires an exact base read")
                store_review(
                    conn, world_id=world_id, conversation_id=turn.conversation_id,
                    turn_id=turn.turn_id, revision=1, review_id=uuid4(),
                    definition=conversation_variant.definition.model_dump(mode="json"),
                    base_locator=bases[0].locator.model_dump(mode="json"),
                )
            if decision_scope is not None and native_output_verified and native_output_proof is not None:
                from .creative_capture import record
                record(conn, updated, decision_scope, native_output_proof)
            if action is not None:
                actions.finish_authoring_result(conn,action,authoring_proposal,updated)
        return updated

    def complete_mixed_turn(self, result: MixedTurnResultV1, *, work_proof=None,
                            authorize_current_access=None) -> MixedCompletedTurnV1:
        return self._complete_mixed_turn(result, native_work_proof=work_proof,
                                         pending_current_access=authorize_current_access)

    def _complete_mixed_turn(self, result: MixedTurnResultV1, *, authoring_proposal=None,
                             native_work_proof=None, pending_current_access=None) -> MixedCompletedTurnV1:
        """Accept both domains and an optional owned Plan result in one transaction."""
        from .rules_authority_completion import prepare_rules_acceptance
        from .rules_authority_store import (
            load_turn_rules_locked,
            persist_accepted_locked,
        )
        from .rules_authority_types import RulesScopeV1, canonical_sha256

        from .rules_authority_policy import capability_for_policy_sha256
        from .rules_authority_output import (
            parse_answer,
            verify_build_output,
        )
        from .rules_authority_types import RulesSupportRefV1

        from .lore_page_review import ProposedLorePage

        if isinstance(getattr(getattr(result.base_result, "completion", None), "collaboration", None),
                      ProposedLorePage):
            raise ApplicationStateValidationError("Confirmable lore review requires an ordinary Build completion")
        scope = result.scope
        world_id = _world_id(scope.world_id)
        if (capability_for_policy_sha256(scope.capability_policy_sha256) is not None
                and not isinstance(result, (BuildRulesMixedTurnResultV1, NativeRulesMixedTurnResultV1))):
            raise ApplicationStateValidationError("Current runtime Rules completion requires actual outer output proof")
        from .plan_authoring import lock_authoring_owners,validate_authoring_transaction,validate_stored_authoring_result
        from application_state.plan_action_dialogue import repository as actions
        with self._transaction(_ready_dsn()) as conn:
            pending_pointer = _lock_completion_app_pointer(
                conn, world_id, scope.conversation_id, pending_current_access)
            action=(lock_authoring_owners(conn,authoring_proposal,world_id=world_id,
                conversation_id=scope.conversation_id,turn_id=scope.turn_id) if authoring_proposal is not None else None)
            turn = repo.lock_turn(conn, world_id, scope.turn_id)
            if turn is not None:
                validate_authoring_transaction(conn,action,authoring_proposal,turn,result,
                    result.output_proof if isinstance(result,NativeRulesMixedTurnResultV1) else None)
            if isinstance(turn, MixedCompletedTurnV1):
                if turn.envelope.conversation_id != scope.conversation_id:
                    raise ApplicationStateNotFoundError(
                        "turn not found in verified World conversation"
                    )
                base = turn.base_projection
                if base.kind == 'approved':
                    _validate_completion_app_access(conn, base.turn, pending_pointer, pending_current_access)
                else:
                    _validate_completion_app_access(
                        conn, base, pending_pointer, pending_current_access, envelope=turn.envelope)
                # Read only frozen scope metadata, never source bodies on replay.
                frozen = conn.execute(
                    """SELECT revision,CASE WHEN octet_length((payload->'scope')::text)<=4096
                    THEN payload->'scope' ELSE NULL END FROM agent.turn_rules_execution
                    WHERE turn_id=%s AND product_attempt=%s""",
                    (scope.turn_id, scope.product_attempt),
                ).fetchone()
                try:
                    exact_scope = (
                        RulesScopeV1.model_validate_json(json.dumps(frozen[1]))
                        if frozen and frozen[1] is not None
                        else None
                    )
                except ValueError as exc:
                    raise ApplicationStateIntegrityError(
                        "accepted Rules scope is malformed"
                    ) from exc
                if exact_scope is None:
                    raise ApplicationStateIntegrityError(
                        "accepted Rules scope is missing or oversized"
                    )
                binding = turn.accepted_binding
                if (
                    exact_scope.world_id,
                    exact_scope.conversation_id,
                    exact_scope.turn_id,
                    exact_scope.product_attempt,
                    exact_scope.execution_id,
                    exact_scope.corpus_sha256,
                    exact_scope.ruleset_id,
                ) != (
                    binding.world_id,
                    binding.conversation_id,
                    binding.turn_id,
                    binding.product_attempt,
                    binding.execution_id,
                    binding.corpus_sha256,
                    binding.ruleset_id,
                ):
                    raise ApplicationStateIntegrityError(
                        "accepted Rules scope differs from its sealed binding"
                    )
                base_matches = (
                    result.base_result is None
                    if base.kind != "approved"
                    else result.base_result is not None
                    and base.turn.completion == result.base_result.completion
                    and base.turn.assistant_text == result.base_result.assistant_text
                    and [
                        item
                        for event in (
                            base.turn.graph_context_execution.events
                            if base.turn.graph_context_execution
                            else []
                        )
                        if isinstance(event, BuildSectionAnswerBindingV1)
                        for item in event.bindings
                    ]
                    == result.base_result.build_section_bindings
                )
                if base.kind=='unclaimed' and base.completion is not None:
                    base_matches=(result.base_result is not None
                        and result.base_result.completion==base.completion
                        and result.base_result.assistant_text==''
                        and result.base_result.producing_provider_attempt_id==binding.producing_provider_attempt_id
                        and result.base_result.claim_graph_event_ids=={})
                if (
                    base.kind == "approved"
                    and base.turn.graph_context_execution is not None
                ):
                    graph_binding = next(
                        item
                        for item in base.turn.graph_context_execution.events
                        if isinstance(item, CompletionBindingEventV1)
                    )
                    base_matches = (
                        base_matches
                        and graph_binding.claim_graph_event_ids
                        == result.base_result.claim_graph_event_ids
                    )
                if isinstance(result, BuildRulesMixedTurnResultV1):
                    try:
                        proof = result.output_proof
                        base_segments = (tuple(item.text for item in result.base_result.completion.answer_segments)
                            if result.base_result is not None else ())
                        derived = parse_answer(proof.raw_output_json).composition(
                            base_completion=None if result.base_result is None else result.base_result.completion,
                            supplied_refs=tuple(RulesSupportRefV1(support_id=item.support_id,
                                support_sha256=item.support_sha256) for item in binding.support_table),
                            base_segments=base_segments, base_disposition=result.composition.base_disposition)
                        if (hashlib.sha256(proof.prepared_request_json.encode()).hexdigest() != binding.request_envelope_sha256
                                or derived != result.composition):
                            raise ValueError("Replayed output differs from accepted producing request/composition")
                    except (ValueError, KeyError, TypeError, AttributeError) as exc:
                        raise ApplicationStateValidationError(str(exc)) from exc
                elif isinstance(result, NativeRulesMixedTurnResultV1):
                    try:
                        proof = result.output_proof
                        base_segments = (tuple(item.text for item in result.base_result.completion.answer_segments)
                            if result.base_result is not None else ())
                        supplied = tuple(RulesSupportRefV1(
                            support_id=item.support_id,
                            support_sha256=item.support_sha256,
                        ) for item in binding.support_table)
                        from .rules_authority_output import parse_producing_answer, producing_rules_frame
                        from .rules_authority_types import RulesAcceptedBindingV2, producing_supports_sha256
                        from .rules_authority_plan_packet import ModelRulesFrame
                        from pydantic import TypeAdapter
                        request_bytes = proof.prepared_request_json.encode("utf-8")
                        output_bytes = proof.raw_output_json.encode("utf-8")
                        sealed = conn.execute(
                            """SELECT e.value->>'authorization_id',e.value->>'api_request_id',
                            e.value->>'request_envelope_sha256',e.value->>'output_sha256',
                            (e.value->>'output_utf8_bytes')::integer,
                            (SELECT jsonb_agg(jsonb_build_object(
                                'request_envelope_sha256',CASE WHEN inc.value->>'request_envelope_sha256' ~ '^[a-f0-9]{64}$'
                                    THEN inc.value->>'request_envelope_sha256' ELSE NULL END,
                                'support_refs',CASE WHEN jsonb_typeof(inc.value->'support_refs')='array'
                                    THEN CASE WHEN jsonb_array_length(inc.value->'support_refs')<=16
                                      AND octet_length((inc.value->'support_refs')::text)<=4096
                                      THEN inc.value->'support_refs' ELSE NULL END
                                    ELSE NULL END))
                             FROM (SELECT i.value FROM jsonb_array_elements(r.payload->'events') i(value)
                               WHERE i.value->>'kind' IN ('provider_included',
                                 'plan_packet_provider_included','build_provider_included')
                               AND i.value->>'provider_attempt_id'=e.value->>'provider_attempt_id'
                               LIMIT 2) inc)
                            FROM agent.turn_rules_execution r
                            CROSS JOIN LATERAL jsonb_array_elements(r.payload->'events') AS e(value)
                            WHERE r.turn_id=%s AND r.product_attempt=%s
                            AND e.value->>'kind'='native_provider_outcome'
                            AND e.value->>'provider_attempt_id'=%s
                            AND octet_length(e.value::text)<=2048""",
                            (scope.turn_id, scope.product_attempt,
                             str(result.producing_provider_attempt_id)),
                        ).fetchall()
                        if len(sealed) != 1:
                            raise ValueError("Replayed native output has no unique compact provider witness")
                        if (hashlib.sha256(request_bytes).hexdigest() != binding.request_envelope_sha256
                                or len(output_bytes) != proof.raw_output_utf8_bytes
                                or hashlib.sha256(output_bytes).hexdigest() != proof.raw_output_sha256
                                or (proof.authorization_id, proof.api_request_id,
                                    proof.request_envelope_sha256, proof.raw_output_sha256,
                                    proof.raw_output_utf8_bytes) != sealed[0][:5]):
                            raise ValueError("Replayed native output differs from its sealed raw producer")
                        frame = producing_rules_frame(proof.prepared_request_json)
                        if isinstance(binding, RulesAcceptedBindingV2):
                            maps = sealed[0][5]
                            if (not isinstance(maps, list) or len(maps) != 1
                                    or maps[0]['request_envelope_sha256'] != binding.request_envelope_sha256
                                    or maps[0]['support_refs'] is None):
                                raise ValueError("Replay has no unique bounded producing support map")
                            supplied = TypeAdapter(tuple[RulesSupportRefV1, ...]).validate_json(
                                json.dumps(maps[0]['support_refs']))
                            if producing_supports_sha256(supplied) != binding.producing_support_refs_sha256:
                                raise ValueError("Replayed producing support map differs from its accepted seal")
                        elif isinstance(frame, ModelRulesFrame):
                            raise ValueError("Semantic Rules replay requires its committed complete support map")
                        derived = parse_producing_answer(proof.raw_output_json,
                            proof.prepared_request_json, supplied).composition(
                            base_completion=None if result.base_result is None else result.base_result.completion,
                            supplied_refs=supplied,
                            base_segments=base_segments,
                            base_disposition=result.composition.base_disposition,
                        )
                        if derived != result.composition:
                            raise ValueError("Replayed native output differs from the accepted composition")
                    except (ValueError, KeyError, TypeError, AttributeError, UnicodeError) as exc:
                        raise ApplicationStateValidationError(str(exc)) from exc
                if (
                    exact_scope == scope
                    and frozen[0] == result.expected_rules_revision + 1
                    and turn.envelope.revision == result.expected_turn_revision + 1
                    and turn.envelope.attempt == scope.product_attempt
                    and turn.assistant_text == result.assistant_text
                    and binding.composition_sha256
                    == canonical_sha256(result.composition)
                    and binding.producing_provider_attempt_id
                    == result.producing_provider_attempt_id
                    and base_matches
                ):
                    if action is not None and validate_stored_authoring_result(action,turn)!=authoring_proposal:
                        raise ApplicationStateConflictError('Replayed Plan proposal differs from the stored mixed result')
                    return turn
                raise ApplicationStateConflictError(
                    "completed mixed turn has a different result or acceptance fence"
                )
            if turn is None or turn.conversation_id != scope.conversation_id:
                raise ApplicationStateNotFoundError(
                    "turn not found in verified World conversation"
                )
            _validate_completion_app_access(conn, turn, pending_pointer, pending_current_access)
            now = repo.database_clock(conn)
            if (
                turn.status != "running"
                or turn.revision != result.expected_turn_revision
                or turn.attempt != scope.product_attempt
                or turn.claim_expires_at is None
                or turn.claim_expires_at <= now
            ):
                raise ApplicationStateConflictError(
                    "mixed completion is fenced by a stale or expired claim"
                )
            current = load_turn_rules_locked(conn, turn)
            if (
                current is None
                or current.execution.scope != scope
                or current.revision != result.expected_rules_revision
            ):
                raise ApplicationStateConflictError(
                    "mixed completion differs from its frozen Rules execution"
                )
            output_context = None
            if isinstance(result, BuildRulesMixedTurnResultV1):
                captured = conn.execute(
                    "SELECT payload FROM agent.turn_context_trace WHERE turn_id=%s AND attempt=%s",
                    (turn.turn_id, turn.attempt),
                ).fetchone()
                try:
                    proof = result.output_proof
                    answer = verify_build_output(current.execution,
                        producing_provider_attempt_id=result.producing_provider_attempt_id,
                        prepared_request_json=proof.prepared_request_json, raw_output_json=proof.raw_output_json,
                        trace=captured[0] if captured else {})
                    output_context = (current.execution, proof, answer)
                except (ValueError, KeyError, TypeError, AttributeError) as exc:
                    raise ApplicationStateValidationError(str(exc)) from exc
            elif isinstance(result, NativeRulesMixedTurnResultV1):
                try:
                    from .native_rules_output import normalize_native_mixed_output

                    proof = result.output_proof
                    from .native_rules_output import sealed_native_producer
                    capture, graph_support = sealed_native_producer(turn, current.execution, proof)
                    from .native_execution import SurfaceNativeExecutionV1, BuildPendingExecutionV1
                    if type(turn.graph_context_execution) in (SurfaceNativeExecutionV1, BuildPendingExecutionV1):
                        from .native_rules_output import normalize_shared_native_output
                        captured=conn.execute('SELECT payload FROM agent.turn_context_trace WHERE turn_id=%s AND attempt=%s',
                            (turn.turn_id,turn.attempt)).fetchone()
                        normalized=normalize_shared_native_output(turn.graph_context_receipt,turn.graph_context_execution,
                            current.execution,proof,capture,trace=captured[0] if captured else None,
                            idempotency_key=turn.idempotency_key,submitted_intent_fingerprint=turn.submitted_intent_fingerprint_v2,
                            world_id=turn.world_id,conversation_id=turn.conversation_id,turn_id=turn.turn_id,attempt=turn.attempt,
                            provenance=turn.provenance,work_proof=native_work_proof,play_context_receipt=turn.play_context_receipt)
                    else:
                        normalized = normalize_native_mixed_output(
                            turn, turn.graph_context_execution, current.execution,
                            proof, capture, graph_support=graph_support,
                        )
                    if (normalized.composition != result.composition
                            or normalized.assistant_text != result.assistant_text):
                        raise ValueError("Native mixed result differs from its actual outer output normalization")
                    if normalized.base_completion is None:
                        if result.base_result is not None:
                            raise ValueError("Native unclaimed output cannot attach a base completion")
                    elif (result.base_result is None
                            or result.base_result.completion != normalized.base_completion
                            or result.base_result.assistant_text != "\n".join(
                                item.text for item in normalized.base_completion.answer_segments)
                            or result.base_result.producing_provider_attempt_id
                                != result.producing_provider_attempt_id
                            or result.base_result.claim_graph_event_ids
                                != normalized.claim_graph_event_ids):
                        raise ValueError("Native base result differs from its owning Plan/Play normalization")
                    output_context = normalized
                except (ValueError, KeyError, TypeError, AttributeError, UnicodeError) as exc:
                    raise ApplicationStateValidationError(str(exc)) from exc
            disposition = result.composition.base_disposition
            base_result = result.base_result
            execution = turn.graph_context_execution
            completion = None
            segments = ()
            graph_used = False
            if disposition == "approved":
                execution = _validated_base_execution_locked(conn, turn, base_result, mixed_output_context=output_context)
                completion = base_result.completion
                segments = tuple(item.text for item in completion.answer_segments)
                graph_used = any(item.kind in {'graph_claim','native_assertion_claim'} for item in completion.answer_segments)
            elif disposition == "absent":
                if turn.graph_context_receipt is not None or execution is not None:
                    raise ApplicationStateValidationError(
                        "absent base cannot retain Graph authority"
                    )
            elif turn.graph_context_receipt is None or execution is None:
                raise ApplicationStateValidationError(
                    "unclaimed base requires genuine Graph receipt and execution"
                )
            elif base_result is not None:
                from .native_completion import require_object_only_completion
                require_object_only_completion(base_result.completion)
                execution=_validated_base_execution_locked(conn,turn,base_result,mixed_output_context=output_context)
                completion=base_result.completion
            try:
                if isinstance(result, NativeRulesMixedTurnResultV1):
                    if (output_context is None
                            or output_context.composition != result.composition
                            or output_context.assistant_text != result.assistant_text):
                        raise ValueError("Native mixed result differs from its actual outer output normalization")
                elif output_context is not None:
                    derived = output_context[2].composition(base_completion=completion, supplied_refs=next(
                        e.support_refs for e in current.execution.events
                        if e.kind == "build_provider_included" and e.provider_attempt_id == result.producing_provider_attempt_id),
                        base_segments=segments, base_disposition=disposition)
                    if derived != result.composition or derived.render(segments) != result.assistant_text:
                        raise ValueError("Mixed result differs from its actual outer output normalization")
                accepted, binding = prepare_rules_acceptance(
                    current.execution,
                    result.composition,
                    producing_provider_attempt_id=result.producing_provider_attempt_id,
                    accepted_turn_revision=turn.revision + 1,
                    event_id=uuid4(),
                    base_segments=segments,
                    graph_used=graph_used,
                )
            except ValueError as exc:
                raise ApplicationStateValidationError(
                    "Rules completion lacks exact producing evidence or composition"
                ) from exc
            if execution is not None:
                from .rules_authority_reads import (
                    validate_graph_producer_join,
                    validate_unclaimed_receipt_owner,
                )

                try:
                    validate_graph_producer_join(execution, binding)
                    if disposition == "unclaimed":
                        validate_unclaimed_receipt_owner(
                            turn, turn.graph_context_receipt
                        )
                except ValueError as exc:
                    raise ApplicationStateValidationError(
                        "Rules/base producing request or provenance differs"
                    ) from exc
            if pending_current_access is not None:
                _validate_completion_app_access(conn, turn, pending_pointer, pending_current_access)
            persist_accepted_locked(conn, current, accepted, binding)
            updated = repo.complete_mixed_claimed_turn(
                conn,
                world_id=world_id,
                turn_id=turn.turn_id,
                expected_revision=turn.revision,
                expected_attempt=turn.attempt,
                assistant_text=result.assistant_text,
                completion=completion,
                graph_context_execution=execution,
            )
            if updated is None:
                raise ApplicationStateConflictError(
                    "mixed completion lost its turn claim fence"
                )
            if action is not None:
                actions.finish_authoring_result(conn,action,authoring_proposal,updated)
            return updated

    def fail_turn(self, failure: TurnFailure, *, interrupted: bool = False) -> Turn:
        world_id = _world_id(failure.world_id)
        status = "interrupted" if interrupted else "failed"
        dsn = _ready_dsn()
        with self._transaction(dsn) as conn:
            turn = repo.lock_turn(conn, world_id, failure.turn_id)
            turn = _ordinary_mutation_turn(turn, failure.conversation_id)
            if turn is None or turn.conversation_id != failure.conversation_id:
                raise ApplicationStateNotFoundError("turn not found in verified World conversation")
            if turn.status == status:
                if (
                    turn.failure_code == failure.failure_code
                    and turn.revision == failure.expected_revision + 1
                ):
                    return turn
                raise ApplicationStateConflictError(
                    "turn failure is fenced by a different claim or failure"
                )
            if turn.revision != failure.expected_revision or turn.status != "running":
                raise ApplicationStateConflictError("turn revision or lifecycle state changed")
            from .rules_authority_store import fail_execution_locked
            fail_execution_locked(conn, turn)
            updated = repo.fail_claimed_turn(
                conn,
                world_id=world_id,
                turn_id=turn.turn_id,
                expected_revision=failure.expected_revision,
                expected_attempt=turn.attempt,
                status=status,
                failure_code=failure.failure_code,
            )
            if updated is None:
                raise ApplicationStateConflictError(
                    "turn claim expired or was fenced before failure was recorded"
                )
        return updated

    def get_draft(self, world_id: str, conversation_id: UUID, draft_id: UUID) -> Draft:
        world_id = _world_id(world_id)
        dsn = _ready_dsn()
        with self._transaction(dsn) as conn:
            found = repo.get_draft(conn, world_id, conversation_id, draft_id)
        if found is None:
            raise ApplicationStateNotFoundError("composer draft not found in verified World conversation")
        return found[0]

    def save_draft(self, save: DraftSave) -> Draft:
        world_id = _world_id(save.world_id)
        if save.provenance.world_id != world_id:
            raise ApplicationStateValidationError("draft provenance must match verified World")
        dsn = _ready_dsn()
        now = _now()
        fingerprint = request_fingerprint(save)
        with self._transaction(dsn) as conn:
            pointer = _lock_pointer(conn, world_id)
            conversation = repo.lock_conversation(conn, world_id, save.conversation_id)
            if conversation is None:
                raise ApplicationStateNotFoundError("conversation not found in verified World")
            current = repo.lock_draft(conn, world_id, save.conversation_id, save.draft_id)
            if current is not None:
                draft, old_fingerprint = current
                if draft.revision == save.expected_revision + 1 and old_fingerprint == fingerprint:
                    return draft
                if draft.revision != save.expected_revision:
                    raise ApplicationStateConflictError("composer draft revision mismatch")
                if draft.retired_at is not None:
                    raise ApplicationStateConflictError("submitted composer draft is retired")
                if draft.provenance != save.provenance and not save.explicitly_revalidated_source:
                    raise ApplicationStateConflictError(
                        "composer source changed; explicitly revalidate before rebinding this draft"
                    )
            elif save.expected_revision != 0:
                raise ApplicationStateConflictError("composer draft does not exist at expected revision")
            if pointer.active_conversation_id != save.conversation_id or conversation.status != "active":
                raise ApplicationStateConflictError("composer draft conversation is no longer active")
            saved = repo.save_draft(
                conn,
                save=save,
                save_fingerprint=fingerprint,
                revision=save.expected_revision + 1,
                now=now,
                create=current is None,
            )
        return saved

    def submit_draft(self, submit: DraftSubmit) -> DraftSubmitReceipt:
        world_id = _world_id(submit.world_id)
        if submit.provenance.world_id != world_id:
            raise ApplicationStateValidationError("submission provenance must match verified World")
        dsn = _ready_dsn()
        now = _now()
        with self._transaction(dsn) as conn:
            pointer = _lock_pointer(conn, world_id)
            conversation = repo.lock_conversation(conn, world_id, submit.conversation_id)
            if conversation is None:
                raise ApplicationStateNotFoundError("conversation not found in verified World")
            current = repo.lock_draft(conn, world_id, submit.conversation_id, submit.draft_id)
            if current is None:
                raise ApplicationStateNotFoundError("composer draft not found in verified World conversation")
            draft, _ = current
            if draft.provenance != submit.provenance:
                raise ApplicationStateConflictError("submission source binding differs from saved draft")
            fingerprint = _fingerprint_payload(
                {
                    "world_id": world_id,
                    "conversation_id": str(submit.conversation_id),
                    "draft_id": str(submit.draft_id),
                    "draft_revision": submit.expected_draft_revision,
                    "idempotency_key": str(submit.idempotency_key),
                    "expected_conversation_revision": submit.expected_conversation_revision,
                    "body": draft.body,
                    "provenance": submit.provenance.model_dump(mode="json"),
                }
            )
            existing = repo.get_turn_by_world_key(
                conn, world_id, submit.idempotency_key
            )
            if existing is not None:
                (
                    turn,
                    old_fingerprint,
                    _old_idempotency_fingerprint,
                    old_submitted_intent_fingerprint,
                    old_submitted_intent_fingerprint_v2,
                ) = existing
                if (
                    old_submitted_intent_fingerprint is not None
                    or old_submitted_intent_fingerprint_v2 is not None
                ):
                    raise ApplicationStateConflictError(
                        "turn idempotency key was already used by an Agent turn"
                    )
                if old_fingerprint != fingerprint:
                    raise ApplicationStateConflictError(
                        "turn idempotency key was already used with different draft submission"
                    )
                if draft.retired_at is None:
                    raise ApplicationStateIntegrityError("committed draft turn has an unretired draft")
                return DraftSubmitReceipt(
                    turn=turn,
                    draft_id=draft.draft_id,
                    retired_draft_revision=draft.revision,
                    retired_at=draft.retired_at,
                )
            if draft.revision != submit.expected_draft_revision or draft.retired_at is not None:
                raise ApplicationStateConflictError("composer draft changed or was already submitted")
            if pointer.active_conversation_id != submit.conversation_id or conversation.status != "active":
                raise ApplicationStateConflictError("composer draft conversation is no longer active")
            if conversation.revision != submit.expected_conversation_revision:
                raise ApplicationStateConflictError("conversation revision mismatch")
            submission = TurnSubmission(
                world_id=world_id,
                conversation_id=submit.conversation_id,
                idempotency_key=submit.idempotency_key,
                expected_conversation_revision=submit.expected_conversation_revision,
                user_text=draft.body,
                provenance=submit.provenance,
            )
            advanced = repo.advance_conversation_for_turn(
                conn,
                world_id=world_id,
                conversation_id=submit.conversation_id,
                expected_revision=submit.expected_conversation_revision,
                now=now,
            )
            if advanced is None:
                raise ApplicationStateConflictError("conversation revision mismatch")
            _, sequence = advanced
            turn = repo.insert_turn(
                conn,
                turn_id=uuid4(),
                request_fingerprint=fingerprint,
                idempotency_fingerprint=turn_idempotency_fingerprint(
                    world_id, draft.body, submit.provenance
                ),
                submission=submission,
                sequence=sequence,
                now=now,
            )
            retired = repo.retire_draft(
                conn,
                world_id=world_id,
                conversation_id=submit.conversation_id,
                draft_id=submit.draft_id,
                expected_revision=submit.expected_draft_revision,
                retired_at=now,
            )
            if retired is None:
                raise ApplicationStateConflictError("composer draft revision changed during submission")
            return DraftSubmitReceipt(
                turn=turn,
                draft_id=retired.draft_id,
                retired_draft_revision=retired.revision,
                retired_at=retired.retired_at,
            )

    def import_legacy_conversation(self, request: LegacyImport) -> LegacyImportReceipt:
        world_id = _world_id(request.world_id)
        if any(turn.world_id != world_id or turn.provenance.world_id != world_id for turn in request.turns):
            raise ApplicationStateValidationError("every imported turn must match the verified World")
        dsn = _ready_dsn()
        now = _now()
        fingerprint = request_fingerprint(request)
        with self._transaction(dsn) as conn:
            pointer = _lock_pointer(conn, world_id)
            existing = repo.get_import_receipt(conn, world_id, request.source_import_key)
            if existing is not None:
                receipt, old_fingerprint = existing
                if old_fingerprint != fingerprint:
                    raise ApplicationStateConflictError("legacy import key was already used with different data")
                return receipt
            _expect_pointer(request, pointer)
            if request.activate:
                _archive_active(conn, pointer, now)
            conversation_id = uuid4()
            repo.insert_conversation(
                conn,
                conversation_id=conversation_id,
                world_id=world_id,
                status="active" if request.activate else "archived",
                revision=1,
                next_turn_sequence=len(request.turns) + 1,
                now=now,
                archived_at=None if request.activate else now,
            )
            if request.activate:
                pointer = repo.update_world_state(
                    conn,
                    world_id=world_id,
                    active_conversation_id=conversation_id,
                    pointer_revision=pointer.revision + 1,
                    now=now,
                )
            for index, legacy_turn in enumerate(request.turns, start=1):
                turn_id = uuid4()
                turn_fingerprint = _fingerprint_payload(
                    {
                        "source_thread_id": request.source_thread_id,
                        "source_turn_id": legacy_turn.source_turn_id,
                        "user_text": legacy_turn.user_text,
                        "assistant_text": legacy_turn.assistant_text,
                        "provenance": legacy_turn.provenance.model_dump(mode="json"),
                    }
                )
                repo.insert_legacy_turn(
                    conn,
                    turn_id=turn_id,
                    conversation_id=conversation_id,
                    world_id=world_id,
                    idempotency_key=uuid4(),
                    sequence=index,
                    request_fingerprint=turn_fingerprint,
                    legacy_turn=legacy_turn,
                    now=now,
                )
            return repo.insert_import_receipt(
                conn,
                world_id=world_id,
                source_import_key=request.source_import_key,
                source_thread_id=request.source_thread_id,
                request_fingerprint=fingerprint,
                conversation_id=conversation_id,
                active_conversation_id=pointer.active_conversation_id,
                pointer_revision=pointer.revision,
                imported_turn_count=len(request.turns),
                recorded_at=now,
            )
