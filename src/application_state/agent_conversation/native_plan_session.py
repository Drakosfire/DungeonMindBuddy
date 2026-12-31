"""Exclusive APP materialization for one claimed readonly Plan retrieval.

The database remains authority. This owner guards the complete stored image on
every transaction; its private typed materialization never crosses an export or
external callback boundary. Existing service admission and complete prospective
execution validation remain in force.
"""
from __future__ import annotations

from contextlib import nullcontext
from copy import deepcopy
from dataclasses import dataclass, field, replace
from typing import Callable
from uuid import UUID
from enum import Enum
from threading import RLock

from pydantic import BaseModel, TypeAdapter

from application_state.errors import ApplicationStateValidationError, ApplicationStateConflictError, ApplicationStateIntegrityError
from application_state.storage_observation import storage_phase
from application_state.config import load_runtime_dsn
from . import repository as repo
from .native_execution import (
    NativePlanActionV2, NativePlanActionV3, NATIVE_PLAN_WORK_SELECTION_TYPES, SurfaceNativeEvent,
    SurfaceNativeExecutionV1, _join_turn_fields, _join_turn_lifecycle,
    _locked_plan_read_turn, _validate_owned_context_binding,
)
from .native_record_execution import _OwnedRecordPrefix
from .service import AgentConversationService, _detach_retrieval_suffix, _validate_turn_claim_lease
from .types import ProviderAttemptAuthorizedEventV1, Turn


class PlanSessionCommand(str, Enum):
    WRITER = 'authorize_native_writer'
    PLAN_INTENT = 'authorize_plan_intent_with_prompt'
    CONTROLLER = 'authorize_plan_jev_provider'
    OUTCOME = 'record_provider_outcome'
    SELECTION = 'record_plan_jev_retrieval_selection'
    OPENING_SELECTION = 'record_plan_requested_work_selection'
    SCOPE_OBSERVATION = 'record_plan_author_scope_observation'
    GRAPH_NEED_AUTHORIZATION = '_authorize_plan_graph_need'
    GRAPH_NEED_RESULT = '_record_plan_graph_need_result'
    GRAPH_PREPARATION = '_transition_plan_graph_need'
    PLAN_PAGE_CATALOG = 'record_plan_page_catalog'
    PLAY_PREPARATION = 'record_play_source_preparation'
    BATCH_CONCLUSION = 'conclude_native_read_batch'
    RECORD_GRANT = 'authorize_native_read'
    RECORD_OBSERVATION = 'observe_native_read'
    DIRECT_GRANTS = 'authorize_native_direct_sources'
    DIRECT_OBSERVATION = 'observe_native_direct_source'
    DIRECT_OBSERVATIONS = 'observe_native_direct_sources'
    BODY_SEARCH_GRANT = 'authorize_native_body_search'
    INITIAL_SEARCH_GRANT = 'authorize_initial_native_source_search'
    REQUEST_SEARCH_GRANT = 'authorize_native_plan_request_search'
    BODY_SEARCH_OBSERVATION = 'observe_native_body_search'
    BODY_GRANTS = 'authorize_native_body_reads'
    BODY_OBSERVATIONS = 'observe_native_body_reads'
    AUTHORED_CAPTURE = 'capture_native_authored_references'
    AUTHORED_GRANT = 'authorize_native_authored_reference'
    AUTHORED_OBSERVATION = 'observe_native_authored_reference'
    AUTHORED_SOURCE = 'observe_native_authored_source'
    RANKED_WORLD = 'observe_ranked_world'
    BUILD_OPENING = 'authorize_build_opening_with_prompt'
    BUILD_QUERY_SETTLED = 'settle_build_native_query'
    BUILD_WORK = 'record_build_requested_work_resolution'
    WORLD_SESSION_READ = 'record_world_session_read'
    WORLD_SHEET_READ = 'record_world_sheet_read'
    RELATED_PAGE = 'record_build_related_pages'
    RELATED_PAGES_WITH_PASSAGES = 'read_plan_saved_pages_with_passages'
    BUILD_BALLOT = 'authorize_pending_native_retrieval'
    BUILD_ENTRY = 'enter_pending_app_page_sdk'
    BUILD_OUTCOME = 'record_pending_app_controller_outcome'
    BUILD_SELECTION = 'record_pending_native_selection'
    BUILD_DRAFT = 'record_build_draft_context'


_OPENING_COMMANDS = frozenset({
    PlanSessionCommand.PLAN_INTENT, PlanSessionCommand.CONTROLLER, PlanSessionCommand.OUTCOME,
    PlanSessionCommand.REQUEST_SEARCH_GRANT, PlanSessionCommand.BODY_SEARCH_OBSERVATION,
    PlanSessionCommand.SCOPE_OBSERVATION, PlanSessionCommand.OPENING_SELECTION,
    PlanSessionCommand.GRAPH_NEED_AUTHORIZATION, PlanSessionCommand.GRAPH_NEED_RESULT,
    PlanSessionCommand.GRAPH_PREPARATION, PlanSessionCommand.PLAN_PAGE_CATALOG,
})
_PLAY_OPENING_COMMANDS = frozenset({
    PlanSessionCommand.CONTROLLER, PlanSessionCommand.OUTCOME, PlanSessionCommand.SELECTION,
    PlanSessionCommand.PLAY_PREPARATION,
})
_BUILD_REFERENCE_OPENING_COMMANDS = frozenset({
    PlanSessionCommand.AUTHORED_CAPTURE, PlanSessionCommand.BUILD_DRAFT,
    PlanSessionCommand.BUILD_OPENING, PlanSessionCommand.OUTCOME,
    PlanSessionCommand.BUILD_QUERY_SETTLED, PlanSessionCommand.BUILD_WORK,
    PlanSessionCommand.AUTHORED_GRANT, PlanSessionCommand.AUTHORED_OBSERVATION,
    PlanSessionCommand.AUTHORED_SOURCE,
})

BUILD_BALLOT_COMMANDS = frozenset({
    PlanSessionCommand.BUILD_BALLOT, PlanSessionCommand.BUILD_ENTRY,
    PlanSessionCommand.BUILD_OUTCOME, PlanSessionCommand.BUILD_SELECTION,
    PlanSessionCommand.BUILD_DRAFT,
})


_EVENT = TypeAdapter(SurfaceNativeEvent)
_EVENT_ID = TypeAdapter(UUID)


def _owned_event(event):
    if not isinstance(event, BaseModel):
        raise ApplicationStateIntegrityError('Session event requires its concrete native codec')
    return _EVENT.validate_json(event.model_dump_json(by_alias=True))


def eligible(turn):
    from .types import PlanRequestedWorkSelectedV2
    execution = getattr(turn, 'graph_context_execution', None)
    from .plan_contextual_targets import is_question
    if type(execution) is SurfaceNativeExecutionV1 and is_question(execution):
        return False
    choices = ([] if type(execution) is not SurfaceNativeExecutionV1 else
        [e for e in execution.events if isinstance(e, PlanRequestedWorkSelectedV2)])
    return (type(execution) is SurfaceNativeExecutionV1
        and type(execution.policy.action) in (NativePlanActionV2, NativePlanActionV3)
        and turn.status == 'running'
        and len(choices) == 1 and type(choices[0]) in NATIVE_PLAN_WORK_SELECTION_TYPES
        and choices[0].requested_work in {'discuss', 'clarify'})


def eligible_opening(turn):
    from .authored_graph_references import native_references
    from .native_context import NativePlanRequestAdmissionV1
    from .native_corpus import NativeBodySearchObservedV1, NativePlanRequestSearchAuthorizedV1

    execution = turn.graph_context_execution
    if (type(execution) is not SurfaceNativeExecutionV1
            or type(execution.policy.action) is not NativePlanActionV3
            or type(turn.graph_context_receipt.assembled_input) is not NativePlanRequestAdmissionV1
            or turn.status != "running"
            or tuple(type(event) for event in execution.events) not in (
                (), (NativePlanRequestSearchAuthorizedV1, NativeBodySearchObservedV1),
            )):
        return False
    references = native_references(execution)
    return references is None or not references.references


def unstarted_opening(turn):
    from .native_context import NativePlayWorldPendingV1
    from .native_execution import NativeWorldActionV1, SurfaceNativeExecutionV1

    execution = turn.graph_context_execution
    return (turn.status in ("accepted", "running")
            and type(execution) is SurfaceNativeExecutionV1 and not execution.events
            and type(execution.policy.action) is NativeWorldActionV1
            and type(turn.graph_context_receipt.native_query) is NativePlayWorldPendingV1)


def eligible_fresh_opening(turn):
    from .authored_graph_references import native_references
    from .native_context import NativeBuildQueryPendingV1, NativeBuildRequestQueryV1, NativePlanGraphQueryPendingV1, NativePlayWorldPendingV1
    from .native_execution import NativeBuildActionV1, NativePlayActionV1, NativeWorldActionV1
    from .types import BuildDraftContextCapturedV1

    execution = turn.graph_context_execution
    if turn.status != 'running' or type(execution) is not SurfaceNativeExecutionV1:
        return False
    action, query = execution.policy.action, turn.graph_context_receipt.native_query
    if turn.attempt != 1 and not (turn.attempt > 1 and unstarted_opening(turn)):
        return False
    references = native_references(execution)
    if (type(action) is NativeBuildActionV1 and type(query) is NativeBuildQueryPendingV1
            and not execution.events and action.intent.reviewed_step is None):
        return references is not None and bool(references.references)
    if not (
        type(action) in (NativePlanActionV2, NativePlanActionV3) and type(query) is NativePlanGraphQueryPendingV1
            and not execution.events
        or type(action) in (NativePlayActionV1, NativeWorldActionV1) and type(query) is NativePlayWorldPendingV1 and not execution.events
        or type(action) is NativeBuildActionV1 and type(query) is NativeBuildRequestQueryV1
            and execution.policy.build_request_opening is True
            and tuple(map(type, execution.events)) in ((), (BuildDraftContextCapturedV1,))
    ):
        return False
    return references is None or not references.references


class _SessionAdmission(AgentConversationService):
    """Reuse the actual append admission, with a single private storage owner."""

    def __init__(self, owner):
        super().__init__(authorize_transaction=owner._authorize_transaction,
                         validate_transaction=owner._validate_transaction)
        self._owner = owner

    def _lock_execution_append_turn(self, conn, world_id, turn_id):
        if self._owner._pending is not None:
            raise ApplicationStateConflictError('Session command cannot reenter before publication')
        if self._owner._build_admission is not None:
            # The authorization's existing locked load admits the Build prefix.
            return super()._lock_execution_append_turn(conn, world_id, turn_id)
        with self._owner._measure("plan_append_storage_guard"):
            self._owner._guard_locked(conn)
        turn = self._owner._committed
        if (world_id, turn_id) != (turn.world_id, turn.turn_id):
            raise ApplicationStateIntegrityError('Session append crossed its claimed Turn')
        return turn

    def _owns_native_writer_prefix(self, turn, anchored_reference_access):
        from .build_app_access import PendingBuildWorldAccess

        return (turn is self._owner._committed
                and (anchored_reference_access is None
                     or type(anchored_reference_access) is PendingBuildWorldAccess))

    def _append_pending_retrieval_suffix(self, conn, turn, events, *, guarded_image=None, retain_checkpoint=False):
        owner = self._owner
        if (not owner.build_ballot or guarded_image is not None or retain_checkpoint
                or (owner._build_admission is None and turn is not owner._committed)):
            raise ApplicationStateIntegrityError('Build ballot append differs from its guarded Turn')
        execution = self._validate_pending_retrieval_suffix(conn, turn, events)
        updated, checkpoint = repo.append_retrieval_checkpoint_with_image(
            conn, turn, execution, start_checkpoint=True, guarded_image=owner._build_checkpoint,
        )
        if updated is None or checkpoint is None:
            raise ApplicationStateConflictError('Build ballot lost its claim fence')
        owner._pending = updated, checkpoint
        return updated, True

    def _materialize_execution_source(self, materialize, conn, turn):
        from .native_reads import _NativeReadOperation
        if type(materialize) is not _NativeReadOperation:
            raise ApplicationStateIntegrityError('Readonly session requires its closed native read producer')
        # Only existing, closed read producers inspect the private materialized
        # prefix. Those owners detach each value passed to an external callback;
        # no generic callback receives the Turn, and no whole-history copy is needed.
        if turn is not self._owner._committed:
            raise ApplicationStateIntegrityError('Native read requires the guarded Plan Turn')
        token = _locked_plan_read_turn.set(turn)
        try:
            produced = materialize(conn, turn)
        finally:
            _locked_plan_read_turn.reset(token)
        return tuple(_owned_event(e) for e in produced) if type(produced) is tuple else _owned_event(produced)

    @storage_phase("execution_validation")
    def _bind_execution_append(self, context, execution):
        prior = self._owner._committed.graph_context_execution
        count = len(prior.events)
        if (context is not self._owner._committed.graph_context_receipt
                or type(execution) is not SurfaceNativeExecutionV1
                or execution.policy is not prior.policy
                or execution.schema_ != prior.schema_
                or execution.context_receipt_sha256 != prior.context_receipt_sha256
                or execution.execution_policy_sha256 != prior.execution_policy_sha256
                or len(execution.events) < count
                or any(a is not b for a, b in zip(execution.events[:count], prior.events))):
            raise ApplicationStateIntegrityError('Session transition replaced its owned committed prefix')
        # Preserve the genuine complete execution. Only its new group crosses
        # the strict storage codec; every existing predicate still inspects the
        # actual complete prefix, including source, role and record invariants.
        candidate = execution.model_copy(update={'events': [*prior.events,
            *(_owned_event(event) for event in execution.events[count:])]})
        with self._owner._measure("plan_append_binding"):
            return _validate_owned_context_binding(
                context, candidate, record_prefix=self._owner._record_prefix, verified_prefix_count=count)

    def _persist_execution_append(self, conn, *, world_id, turn_id, expected_revision, execution,
                                  locked_turn=None):
        from .native_execution import NATIVE_WRITER_TYPES

        owner = self._owner
        if locked_turn is not owner._committed or (world_id, turn_id) != (locked_turn.world_id, locked_turn.turn_id):
            raise ApplicationStateIntegrityError('Session append differs from its guarded Turn')
        if expected_revision != owner._committed.revision:
            raise ApplicationStateConflictError('Session append has a stale revision')
        if type(execution.events[-1]) in NATIVE_WRITER_TYPES:
            settled = repo._persist_plan_writer_frontier(conn, owner._committed, execution, owner._image,
                guarded_checkpoint=owner._opening_checkpoint)
            if settled is not None:
                owner._pending = settled, None
            return settled
        with owner._measure("plan_append_storage_write_ack"):
            image = repo._append_plan_session_events(conn, world_id=world_id,
                turn_id=turn_id, before=owner._image, execution=execution,
                prior_count=len(owner._committed.graph_context_execution.events))
        if image is None:
            return None
        root = dict(image.storage[0])
        # The complete prospective execution has just passed the existing
        # context owner. All other root/provenance fields are byte-identical to
        # the validated committed root, apart from the verified revision/clock.
        candidate = owner._committed.model_copy(update={
            'revision': root['revision'], 'updated_at': root['updated_at'],
            'graph_context_execution': execution})
        _join_turn_fields(candidate.graph_context_receipt, execution,
                          candidate.completion, candidate.assistant_text, provenance=candidate.provenance)
        _join_turn_lifecycle(candidate)
        owner._pending = candidate, image if owner.build_ballot or owner._opening_checkpoint is not None else image.storage
        return candidate


@dataclass(frozen=True)
class PlanSessionClaim:
    world_id: str
    conversation_id: UUID
    turn_id: UUID
    revision: int
    attempt: int
    snapshot: Callable[[], object] = field(repr=False, compare=False)


@dataclass(frozen=True)
class PlanExecutionCheckpoint:
    sequence: int
    context_receipt_sha256: str
    execution_policy_sha256: str


@dataclass(frozen=True)
class PlanProviderCheckpoint:
    sequence: int
    identity: tuple[str, str, str]
    writer_identity: tuple[str, str, str] | None


class NativePlanSession:
    """One nonescaping materialization, serialized with the runtime claim fence."""

    def __init__(self, expected, *, measure=None, opening=False, build_ballot=False,
                 build_checkpoint: tuple[Turn, repo.RetrievalCheckpointImage] | None = None,
                 opening_checkpoint: tuple[Turn, repo.RetrievalCheckpointImage] | None = None,
                 authorize_transaction=None, validate_transaction=None):
        self.opening = opening
        self.build_ballot = build_ballot
        self._authorize_transaction = authorize_transaction
        self._validate_transaction = validate_transaction
        accepts = eligible_opening if opening else eligible
        self._measure = measure if measure is not None else lambda _: nullcontext()
        self._lock = RLock()
        self._record_prefix = _OwnedRecordPrefix()
        self._committed = self._image = self._pending = None
        self._build_admission = expected if build_ballot else None
        self._build_checkpoint = self._build_view = None
        self._opening_view = self._opening_checkpoint = None
        self._sealed = False
        self._busy = False
        self._admission = _SessionAdmission(self)
        if build_ballot:
            if build_checkpoint is not None and build_checkpoint[0] == expected:
                self._committed, self._build_checkpoint = build_checkpoint
                self._image = self._build_checkpoint.storage
                self._build_view = expected
                self._build_admission = None
            return
        if opening_checkpoint is not None:
            current, checkpoint = opening_checkpoint
            if not opening or current is expected or current != expected or not eligible_fresh_opening(current):
                raise ApplicationStateIntegrityError('Plan opening checkpoint differs from its fresh claim')
            self._committed, self._image = current, checkpoint.storage
            self._checkpoint_base_count = checkpoint.base_count
            self._opening_view = expected
            self._opening_checkpoint = checkpoint
            # A World discussion is already read-only at admission. Keep its
            # verified prefix through the writer without a second work decision.
            if current.graph_context_execution.policy.action.surface_id == "world":
                self.opening = False
            return
        with self._transaction() as conn:
            image = repo._lock_plan_session_image(conn, expected.world_id, expected.turn_id)
            current = repo.lock_turn(conn, expected.world_id, expected.turn_id)
            if (current is None or not accepts(current)
                    or (current.conversation_id, current.revision, current.attempt)
                    != (expected.conversation_id, expected.revision, expected.attempt)
                    or current.claim_expires_at is None
                    or current.claim_expires_at <= repo.database_clock(conn)
                    or repo._lock_plan_session_image(conn, expected.world_id, expected.turn_id) != image):
                raise ApplicationStateConflictError('Readonly session requires its current classified Plan claim')
            self._checkpoint_base_count = repo._activate_plan_checkpoint(conn, current)
        self._committed, self._image = current, image

    def _transaction(self):
        # Each guard owns its commit even when the worker can reuse its session.
        return AgentConversationService(
            authorize_transaction=self._authorize_transaction,
            validate_transaction=self._validate_transaction,
        )._transaction(load_runtime_dsn(), check_schema=True)

    def _require_live(self):
        if self._sealed or (self._committed is None and self._build_admission is None):
            raise ApplicationStateConflictError('Plan session is sealed')

    def _enter(self):
        self._require_live()
        if self._busy:
            raise ApplicationStateConflictError('Session command cannot reenter before publication')
        self._busy = True

    def _guard_locked(self, conn):
        self._require_live()
        turn = self._committed
        checkpoint = (self._build_checkpoint or self._opening_checkpoint
            or repo.RetrievalCheckpointImage(self._image, self._checkpoint_base_count))
        repo.guard_retrieval_checkpoint(conn, turn, checkpoint)
        return checkpoint.storage

    def _seal(self):
        self._sealed = True
        self._record_prefix.clear()
        self._committed = self._image = self._pending = None
        self._build_admission = self._build_checkpoint = self._build_view = None
        self._opening_view = self._opening_checkpoint = None

    def abort(self):
        """Discard a generation when its runtime owner refuses before dispatch."""
        with self._lock:
            self._seal()

    def finish_build_ballot(self, handoff):
        """Move the acknowledged checkpoint to the claim's next retrieval step."""
        with self._lock:
            try:
                self._enter()
                if not self.build_ballot or self._build_checkpoint is None or self._pending is not None:
                    raise ApplicationStateIntegrityError('Build ballot has no acknowledged checkpoint')
                handoff.committed = self._committed, self._build_checkpoint
            finally:
                self._seal()
                self._busy = False

    def execute(self, command: PlanSessionCommand, *, expected_revision, expected_attempt, **fields):
        return self._execute(command, expected_revision=expected_revision,
            expected_attempt=expected_attempt, fields=fields)

    @property
    def explicit_build_opening(self):
        return (self.opening and self._committed is not None
                and self._committed.graph_context_execution.policy.action.surface_id == 'build')

    def accepts_explicit_build_command(self, method_name):
        return method_name in _BUILD_REFERENCE_OPENING_COMMANDS or method_name == PlanSessionCommand.WRITER

    def matches_verified_execution(self, receipt, execution) -> bool:
        """Recognize an exact detached snapshot of the committed Plan execution."""
        with self._lock:
            turn = self._committed
            if turn is None or self._sealed or self._busy:
                return False
            return (type(receipt) is type(turn.graph_context_receipt)
                and type(execution) is type(turn.graph_context_execution)
                and receipt == turn.graph_context_receipt
                and execution == turn.graph_context_execution)

    def execution_checkpoint(self) -> PlanExecutionCheckpoint:
        with self._lock:
            self._require_live()
            execution = self._committed.graph_context_execution
            return PlanExecutionCheckpoint(len(execution.events), execution.context_receipt_sha256,
                execution.execution_policy_sha256)

    def provider_checkpoint(self, attempt_id: UUID) -> PlanProviderCheckpoint:
        with self._lock:
            self._require_live()
            execution = self._committed.graph_context_execution
            authorization = next((event for event in reversed(execution.events)
                if isinstance(event, ProviderAttemptAuthorizedEventV1)
                and event.provider_attempt_id == attempt_id), None)
            if authorization is None:
                raise ApplicationStateConflictError('Plan provider attempt has no committed authorization')
            roles = getattr(execution.policy, 'provider_roles', None)
            return PlanProviderCheckpoint(len(execution.events),
                (authorization.provider, authorization.model, authorization.api_mode),
                roles.writer.identity() if roles is not None else None)

    def record_provider_outcome(self, *, expected_revision, expected_attempt, outcome):
        return self._execute(PlanSessionCommand.OUTCOME, expected_revision=expected_revision,
            expected_attempt=expected_attempt, fields={'outcome': outcome}, export_claim=True)

    def source_coordinates(self):
        with self._lock:
            self._require_live()
            return self._committed.world_id, self._committed.user_text

    def source_batch_catalog(self, catalog_sha256):
        from .native_corpus import NativeBodySearchObservedV1
        from .native_retrieval import _current_selection_from_execution

        with self._lock:
            self._require_live()
            execution = self._committed.graph_context_execution
            search = next(event for event in execution.events
                          if isinstance(event, NativeBodySearchObservedV1))
            catalog = next(row for row in search.catalogs if row.catalog_sha256 == catalog_sha256)
            selection = _current_selection_from_execution(execution)
            return search.event_id, tuple(selection.selected_handles), deepcopy(catalog)

    def covers_source_selection(self, handle, *, current_selection_only=False):
        from .native_corpus import selected_batch_covering_reads
        from .native_retrieval import _current_selection_from_execution

        with self._lock:
            self._require_live()
            execution = self._committed.graph_context_execution
            selection = _current_selection_from_execution(execution)
            return bool(selected_batch_covering_reads(execution, selection, handle,
                current_selection_only=current_selection_only))

    def execute_source_events(self, command: PlanSessionCommand, *, expected_revision, expected_attempt, **fields):
        return self._execute(command, expected_revision=expected_revision,
            expected_attempt=expected_attempt, fields=fields, export_source=True)

    def _execute(self, command, *, expected_revision, expected_attempt, fields, export_source=False, export_claim=False):
        with self._lock:
            try:
                self._enter()
                if type(command) is not PlanSessionCommand:
                    raise ApplicationStateIntegrityError('Session requires a closed native command')
                build_opening = self.explicit_build_opening
                if (self.build_ballot != (command in BUILD_BALLOT_COMMANDS)
                        and not (build_opening and command is PlanSessionCommand.BUILD_DRAFT)):
                    raise ApplicationStateIntegrityError('Session command crossed its action family')
                if self.build_ballot and command is not PlanSessionCommand.BUILD_DRAFT:
                    from .build_app_access import PendingBuildWorldAccess

                    if type(fields.get('authorize_current_access')) is not PendingBuildWorldAccess:
                        raise ApplicationStateIntegrityError('Build ballot requires its closed App access owner')
                if self._build_admission is not None and command is not PlanSessionCommand.BUILD_BALLOT:
                    raise ApplicationStateConflictError('Build ballot requires its committed authorization')
                if self.opening:
                    from .native_plan_opening import anchored_discussion
                    from .native_retrieval import (
                        NativePlayIntentSelectedV1, NativePlanAuthorScopeAuthorizedV1,
                        NativePlanOpeningAuthorizedV1, NativeRetrievalAuthorizedV1,
                    )

                    execution = self._committed.graph_context_execution
                    play = execution.policy.action.surface_id == 'play'
                    last = execution.events[-1] if execution.events else None
                    if build_opening:
                        from .build_app_access import PendingBuildWorldAccess
                        from .writer_evidence_selection import anchored_reference_terminal

                        opening_commands = _BUILD_REFERENCE_OPENING_COMMANDS
                        anchored_writer = (command is PlanSessionCommand.WRITER
                            and type(fields.get('anchored_reference_access')) is PendingBuildWorldAccess
                            and anchored_reference_terminal(execution) is not None)
                    else:
                        opening_commands = _PLAY_OPENING_COMMANDS if play else _OPENING_COMMANDS
                        anchored_writer = (command is PlanSessionCommand.WRITER
                            and (type(last) is NativePlayIntentSelectedV1 and last.operation == 'finish_retrieval'
                                 if play else anchored_discussion(execution) is not None))
                    if command not in opening_commands and not anchored_writer:
                        raise ApplicationStateConflictError("Native opening cannot execute this command")
                    if command is PlanSessionCommand.SELECTION and type(fields.get('selection')) is not NativePlayIntentSelectedV1:
                        raise ApplicationStateConflictError("Play opening requires its actual intent result")
                    if command in (PlanSessionCommand.CONTROLLER, PlanSessionCommand.PLAN_INTENT):
                        authorization = fields.get('authorization')
                        if play:
                            admissible = (type(authorization) is NativeRetrievalAuthorizedV1
                                          and authorization.play_intent_opening is True)
                        else:
                            admissible = type(authorization) in (NativePlanAuthorScopeAuthorizedV1, NativePlanOpeningAuthorizedV1)
                        if not admissible:
                            raise ApplicationStateConflictError("Native opening requires its actual intent decision")
                turn = self._build_admission if self._build_admission is not None else self._committed
                if (expected_revision, expected_attempt) != (turn.revision, turn.attempt):
                    raise ApplicationStateConflictError('Session command crossed its claim fence')
                if self._opening_view is not None and self._opening_view != turn:
                    raise ApplicationStateIntegrityError('Plan opening runtime view differs from its committed checkpoint')
                owned = {name: (value if callable(value) else deepcopy(value)) for name, value in fields.items()}
                for name in ('authorization', 'outcome', 'selection', 'event'):
                    if name in owned:
                        owned[name] = _owned_event(owned[name])
                export_ids = None
                if export_source:
                    if command in (PlanSessionCommand.BODY_GRANTS, PlanSessionCommand.DIRECT_GRANTS):
                        rows = owned['grants']
                    elif command in (PlanSessionCommand.BODY_OBSERVATIONS, PlanSessionCommand.DIRECT_OBSERVATIONS):
                        rows = owned['reads']
                    elif command is PlanSessionCommand.DIRECT_OBSERVATION:
                        rows = (owned,)
                    else:
                        raise ApplicationStateIntegrityError('Session source export requires a supported native read command')
                    export_ids = tuple(_EVENT_ID.validate_python(row['event_id']) for row in rows)
                    if (command is PlanSessionCommand.DIRECT_OBSERVATIONS
                            and owned.get('authorize_following_search') is True and export_ids):
                        from .native_reads import following_lexical_grant_id
                        export_ids += (following_lexical_grant_id(export_ids[-1]),)
                self._pending = None
                # This dispatch is closed over APP methods, not an arbitrary
                # caller-supplied method name or a new admission implementation.
                method = getattr(AgentConversationService, command.value)
                result = method(self._admission, turn.world_id,
                    turn.conversation_id, turn.turn_id, expected_revision=expected_revision,
                    expected_attempt=expected_attempt, **owned)
                combined_page_read = command is PlanSessionCommand.RELATED_PAGES_WITH_PASSAGES
                writing = command is PlanSessionCommand.WRITER
                opening_prompt = command in (PlanSessionCommand.BUILD_OPENING, PlanSessionCommand.PLAN_INTENT)
                if combined_page_read:
                    updated, fresh, page_failure = result
                elif writing:
                    updated, fresh, rules_record = result
                elif opening_prompt:
                    updated, fresh, trace = result
                else:
                    updated, fresh = result
                if type(fresh) is not bool:
                    raise ApplicationStateIntegrityError('Session admission returned an invalid disposition')
                if self.build_ballot:
                    return self._publish_build_ballot(updated, fresh)
                if writing:
                    if not fresh or self._pending is None or self._pending[0] is not updated:
                        raise ApplicationStateIntegrityError('Plan writer requires its fresh settled execution')
                    published = (_detach_retrieval_suffix(updated, self._opening_view)
                        if self._opening_view is not None else updated)
                    self._seal()
                    return published, fresh, rules_record
                # Service return occurs only after its transaction commits.
                if fresh:
                    if self._pending is None or updated is not self._pending[0]:
                        raise ApplicationStateIntegrityError('Session append has no committed successor')
                    self._committed, image = self._pending
                    if self._opening_checkpoint is not None:
                        self._opening_checkpoint, self._image = image, image.storage
                    else:
                        self._image = image
                    if command is PlanSessionCommand.OPENING_SELECTION and eligible(updated):
                        self.opening = False
                elif updated is not self._committed or self._pending is not None:
                    raise ApplicationStateIntegrityError('Session replay changed its committed generation')
                self._pending = None
                if self._opening_view is not None:
                    if fresh:
                        self._opening_view = _detach_retrieval_suffix(updated, self._opening_view)
                    if combined_page_read:
                        return self._opening_view, fresh, page_failure
                    if opening_prompt:
                        return self._opening_view, fresh, trace
                    if export_ids is None and not export_claim:
                        return self._opening_view, fresh
                if export_ids is not None:
                    committed = self._committed
                    from .native_reads import committed_source_events
                    exported = committed_source_events(
                        committed.graph_context_execution.events, export_ids,
                        include_passages=command is PlanSessionCommand.DIRECT_OBSERVATIONS
                        and bool(owned.get('following_passage_handles')),
                    )
                    return (PlanSessionClaim(committed.world_id, committed.conversation_id,
                        committed.turn_id, committed.revision, committed.attempt, lambda: deepcopy(committed)),
                        deepcopy(exported))
                if export_claim:
                    committed = self._committed
                    return PlanSessionClaim(committed.world_id, committed.conversation_id,
                        committed.turn_id, committed.revision, committed.attempt,
                        lambda: deepcopy(committed)), fresh
                if combined_page_read:
                    return deepcopy(self._committed), fresh, page_failure
                if opening_prompt:
                    return deepcopy(self._committed), fresh, trace
                return deepcopy(self._committed), fresh
            except ApplicationStateValidationError:
                if not self.opening:
                    self._seal()
                raise
            except BaseException:
                self._seal()
                raise
            finally:
                self._busy = False

    def _publish_build_ballot(self, updated, fresh):
        # Service return acknowledges the commit. Keep storage and orchestration
        # views separate. Only the initial publication copies the full Turn.
        if not fresh or self._pending is None or self._pending[0] is not updated:
            raise ApplicationStateConflictError('Build ballot requires a fresh committed successor')
        if self._build_view is None:
            with self._measure('build_ballot_admission_view_copy'):
                self._build_view = deepcopy(updated)
        else:
            prior_count = len(self._committed.graph_context_execution.events)
            suffix = deepcopy(updated.graph_context_execution.events[prior_count:])
            view = self._build_view.graph_context_execution
            self._build_view = self._build_view.model_copy(update={
                'revision': updated.revision, 'updated_at': updated.updated_at,
                'graph_context_execution': view.model_copy(update={'events': [*view.events, *suffix]}),
            })
        self._committed, self._build_checkpoint = self._pending
        self._image = self._build_checkpoint.storage
        self._pending = self._build_admission = None
        return self._build_view, fresh

    def finish(self):
        """Rehydrate the genuine complete Turn before the writer frontier."""
        with self._lock:
            try:
                self._enter()
                with self._transaction() as conn:
                    self._guard_locked(conn)
                    turn = self._committed
                    repo.finish_retrieval_checkpoint(conn, turn)
                    if self._opening_view is not None and self._opening_view == turn:
                        return self._opening_view
                    return repo.lock_turn(conn, turn.world_id, turn.turn_id)
            finally:
                self._seal()
                self._busy = False

    def renew(self, *, expected_revision, lease_seconds):
        """Renew through the existing owner, then adopt its exact committed row."""
        with self._lock:
            try:
                self._enter()
                _validate_turn_claim_lease(lease_seconds)
                turn = self._committed
                if expected_revision != turn.revision:
                    raise ApplicationStateConflictError('Session renewal has a stale claim')
                with self._transaction() as conn:
                    checkpoint = self._build_checkpoint or self._opening_checkpoint or repo.RetrievalCheckpointImage(
                        self._image, self._checkpoint_base_count)
                    renewed, checkpoint = repo.renew_retrieval_checkpoint(conn, turn, checkpoint,
                        lease_seconds=lease_seconds)
                self._committed, self._image = renewed, checkpoint.storage
                if self.build_ballot:
                    self._build_checkpoint = checkpoint
                    self._build_view = self._build_view.model_copy(update={
                        'revision': renewed.revision, 'updated_at': renewed.updated_at,
                        'claim_expires_at': renewed.claim_expires_at,
                    })
                    return self._build_view
                if self._opening_view is not None:
                    self._opening_checkpoint = checkpoint
                    self._opening_view = self._opening_view.model_copy(update={
                        'revision': renewed.revision, 'updated_at': renewed.updated_at,
                        'claim_expires_at': renewed.claim_expires_at,
                    })
                    return self._opening_view
                return deepcopy(renewed)
            except BaseException:
                self._seal()
                raise
            finally:
                self._busy = False

    def rules_checkpoint(self, operation, record):
        """Join an existing Rules operation without trusting an image refresh.

        Each Rules write keeps its existing transaction owner. The runtime holds
        the moving claim lock throughout this checkpoint; any failure seals this
        generation, including a failure after a successfully committed child.
        """
        from .rules_authority_store import load_turn_rules_locked, RulesLedgerRecordV1
        with self._lock:
            try:
                self._enter()
                with self._transaction() as conn:
                    before = self._guard_locked(conn)
                    if self._committed.claim_expires_at <= repo.database_clock(conn):
                        raise ApplicationStateConflictError('Session claim expired before Rules checkpoint')
                    prior = load_turn_rules_locked(conn, self._committed)
                result = operation()
                expected = record()
                expected = (None if expected is None else
                    RulesLedgerRecordV1.model_validate_json(expected.model_dump_json(by_alias=True)))
                turn = self._committed
                with self._transaction() as conn:
                    image = repo._lock_plan_session_image(conn, turn.world_id, turn.turn_id)
                    actual = load_turn_rules_locked(conn, turn)
                    if image is None or image[:2] != before[:2] or actual != expected:
                        raise ApplicationStateIntegrityError('Rules checkpoint differs from its committed owner result')
                    if prior is not None and (actual is None or actual.revision < prior.revision
                            or actual.execution.scope != prior.execution.scope
                            or actual.execution.events[:len(prior.execution.events)] != prior.execution.events):
                        raise ApplicationStateIntegrityError('Rules checkpoint replaced its committed prefix')
                    old_row = dict(before[2]) if before[2] is not None else None
                    new_row = dict(image[2]) if image[2] is not None else None
                    if new_row is not None:
                        if old_row is not None:
                            expected_row = old_row | {'payload': new_row['payload'], 'revision': new_row['revision']}
                            if new_row != expected_row:
                                raise ApplicationStateIntegrityError('Rules checkpoint changed non-ledger child fields')
                        elif new_row['accepted_binding'] is not None or new_row['accepted_binding_sha256'] is not None:
                            raise ApplicationStateIntegrityError('Readonly Rules checkpoint cannot accept a completion')
                    if self._opening_checkpoint is not None:
                        checkpoint = self._opening_checkpoint
                        repo._verify_plan_checkpoint(conn, turn, checkpoint.base_count,
                            marker_version=checkpoint.marker_version)
                        self._opening_checkpoint = replace(checkpoint, storage=image)
                self._image = image
                return result
            except BaseException:
                self._seal()
                raise
            finally:
                self._busy = False
