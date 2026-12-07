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
from application_state.unit_of_work import unit_of_work
from . import repository as repo
from .native_execution import (
    NativePlanActionV2, NativePlanActionV3, NATIVE_PLAN_WORK_SELECTION_TYPES, NativeWriterAuthorizedV1, SurfaceNativeEvent,
    SurfaceNativeExecutionV1, _join_turn_fields, _join_turn_lifecycle,
    _locked_plan_read_turn, _validate_owned_context_binding,
)
from .native_record_execution import _OwnedRecordPrefix
from .service import AgentConversationService, _detach_retrieval_suffix, _ready_dsn, _validate_turn_claim_lease
from .types import ProviderAttemptAuthorizedEventV1, Turn


class PlanSessionCommand(str, Enum):
    WRITER = 'authorize_native_writer'
    CONTROLLER = 'authorize_plan_jev_provider'
    OUTCOME = 'record_provider_outcome'
    SELECTION = 'record_plan_jev_retrieval_selection'
    OPENING_SELECTION = 'record_plan_requested_work_selection'
    SCOPE_OBSERVATION = 'record_plan_author_scope_observation'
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
    PAGE_CATALOG = 'record_plan_page_catalog'
    BODY_GRANTS = 'authorize_native_body_reads'
    BODY_OBSERVATIONS = 'observe_native_body_reads'
    AUTHORED_CAPTURE = 'capture_native_authored_references'
    AUTHORED_GRANT = 'authorize_native_authored_reference'
    AUTHORED_OBSERVATION = 'observe_native_authored_reference'
    AUTHORED_SOURCE = 'observe_native_authored_source'
    RELATED_PAGE = 'record_build_related_pages'
    BUILD_BALLOT = 'authorize_pending_native_retrieval'
    BUILD_ENTRY = 'enter_pending_app_page_sdk'
    BUILD_OUTCOME = 'record_pending_app_controller_outcome'
    BUILD_SELECTION = 'record_pending_native_selection'
    BUILD_DRAFT = 'record_build_draft_context'


_OPENING_COMMANDS = frozenset({
    PlanSessionCommand.CONTROLLER, PlanSessionCommand.OUTCOME,
    PlanSessionCommand.REQUEST_SEARCH_GRANT, PlanSessionCommand.BODY_SEARCH_OBSERVATION,
    PlanSessionCommand.SCOPE_OBSERVATION, PlanSessionCommand.OPENING_SELECTION, PlanSessionCommand.PAGE_CATALOG,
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
    from .plan_contextual_targets import is_question
    execution = getattr(turn, 'graph_context_execution', None)
    if (type(execution) is not SurfaceNativeExecutionV1
            or type(execution.policy.action) not in (NativePlanActionV2, NativePlanActionV3)
            or turn.status != 'running'):
        return False
    choices = [event for event in execution.events if isinstance(event, PlanRequestedWorkSelectedV2)]
    return (len(choices) == 1 and type(choices[0]) in NATIVE_PLAN_WORK_SELECTION_TYPES
            and choices[0].requested_work in {'discuss', 'clarify'} and not is_question(execution))


def _opening_prefix(execution):
    from .build_related_pages import PlanPageCatalogObservedV1

    if type(execution) is not SurfaceNativeExecutionV1:
        return ()
    events = execution.events
    if events and type(events[-1]) is PlanPageCatalogObservedV1:
        return events[:-1]
    return events


def _after_graph_opening_event(execution, *opening_events):
    from .native_plan_opening import NativePlanAuthorScopeObservedV1

    events = _opening_prefix(execution)
    return (bool(events) and type(events[-1]) in opening_events
            and any(type(event) is NativePlanAuthorScopeObservedV1
                    and event.scope_observation.requested_work == 'discuss' for event in events))


def _after_saved_page_intent(execution):
    from .native_plan_opening import NativePlanAuthorScopeObservedV1

    events = _opening_prefix(execution)
    if not events or type(events[-1]) is not NativePlanAuthorScopeObservedV1:
        return False
    scope = events[-1].scope_observation
    return scope.requested_work == 'discuss' and scope.source_use == 'saved_page_only'


def _eligible_opening_turn(turn, *, status="running"):
    from .authored_graph_references import native_references
    from .native_context import NativePlanRequestAdmissionV1

    execution = turn.graph_context_execution
    if (type(execution) is not SurfaceNativeExecutionV1
            or type(execution.policy.action) not in (NativePlanActionV2, NativePlanActionV3)
            or type(turn.graph_context_receipt.assembled_input) is not NativePlanRequestAdmissionV1
            or turn.status != status):
        return False
    references = native_references(execution)
    return references is None or not references.references


def eligible_graph_opening_checkpoint(turn, prospective):
    from .native_plan_graph_need import (
        NativePlanGraphQueryClosedV1, NativePlanGraphQuerySettledV1, NativePlanGraphQueryStartedV1,
    )
    from .native_retrieval import NativePlanGraphNeedAuthorizedV1

    return _eligible_opening_turn(turn) and _after_graph_opening_event(
        prospective, NativePlanGraphNeedAuthorizedV1, NativePlanGraphQueryStartedV1,
        NativePlanGraphQueryClosedV1, NativePlanGraphQuerySettledV1,
    )


def eligible_opening_intent_checkpoint(turn, *, status="running"):
    from .native_context import NativePlanGraphQueryPendingV1

    return (_eligible_opening_turn(turn, status=status) and not turn.graph_context_execution.events
            and type(turn.graph_context_receipt.native_query) is NativePlanGraphQueryPendingV1)


def eligible_opening(turn):
    from .native_corpus import NativeBodySearchObservedV1, NativePlanRequestSearchAuthorizedV1
    from .native_plan_graph_need import NativePlanGraphQueryClosedV1, NativePlanGraphQuerySettledV1

    if not _eligible_opening_turn(turn):
        return False
    execution = turn.graph_context_execution
    return _after_saved_page_intent(execution) or _after_graph_opening_event(
        execution, NativePlanGraphQueryClosedV1, NativePlanGraphQuerySettledV1) or (
        type(execution.policy.action) is NativePlanActionV3
        and tuple(type(event) for event in execution.events) in (
            (), (NativePlanRequestSearchAuthorizedV1, NativeBodySearchObservedV1),
        )
    )


def eligible_after_selection(turn, selection):
    """Apply the session policy to the candidate suffix before locking its World."""
    execution = turn.graph_context_execution
    if type(execution) is not SurfaceNativeExecutionV1 or selection.sequence != len(execution.events):
        return False
    candidate = execution.model_copy(update={'events': [*execution.events, selection]})
    return eligible(turn.model_copy(update={'graph_context_execution': candidate}))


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

    def _append_pending_retrieval_suffix(self, conn, turn, events, *, guarded_image=None, retain_checkpoint=False):
        owner = self._owner
        if (not owner.build_ballot or guarded_image is not None or retain_checkpoint
                or (owner._build_admission is None and turn is not owner._committed)):
            raise ApplicationStateIntegrityError('Build ballot append differs from its guarded Turn')
        execution = self._validate_pending_retrieval_suffix(conn, turn, events)
        updated, checkpoint = repo.append_retrieval_checkpoint_with_image(
            conn, turn, execution, start_checkpoint=True, guarded_image=owner._checkpoint,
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
        verified_count = 0 if type(candidate.events[-1]) is NativeWriterAuthorizedV1 else count
        with self._owner._measure("plan_append_binding"):
            return _validate_owned_context_binding(
                context, candidate, record_prefix=self._owner._record_prefix, verified_prefix_count=verified_count)

    def _persist_execution_append(self, conn, *, world_id, turn_id, expected_revision, execution,
                                  locked_turn=None):
        owner = self._owner
        if locked_turn is not owner._committed or (world_id, turn_id) != (locked_turn.world_id, locked_turn.turn_id):
            raise ApplicationStateIntegrityError('Session append differs from its guarded Turn')
        if expected_revision != owner._committed.revision:
            raise ApplicationStateConflictError('Session append has a stale revision')
        if type(execution.events[-1]) is NativeWriterAuthorizedV1:
            settled = repo._persist_plan_writer_frontier(
                conn, owner._committed, execution, owner._checkpoint.storage, guarded_checkpoint=owner._checkpoint,
            )
            if settled is not None:
                owner._pending = settled, None
            return settled
        with owner._measure("plan_append_storage_write_ack"):
            image = repo._append_plan_session_events(conn, world_id=world_id,
                turn_id=turn_id, before=owner._checkpoint.storage, execution=execution,
                prior_count=len(owner._committed.graph_context_execution.events), guarded_image=owner._checkpoint)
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
                          candidate.completion, candidate.assistant_text)
        _join_turn_lifecycle(candidate)
        owner._pending = candidate, image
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
                 committed_checkpoint: tuple[Turn, repo.RetrievalCheckpointImage] | None = None,
                 authorize_transaction=None, validate_transaction=None):
        self.opening = opening
        self.build_ballot = build_ballot
        from .native_plan_graph_need import NativePlanGraphQueryClosedV1, NativePlanGraphQuerySettledV1

        execution = expected.graph_context_execution
        self._guard_opening_conversation = opening and (
            _after_saved_page_intent(execution) or _after_graph_opening_event(
                execution, NativePlanGraphQueryClosedV1, NativePlanGraphQuerySettledV1))
        self._authorize_transaction = authorize_transaction
        self._validate_transaction = validate_transaction
        accepts = eligible_opening if opening else eligible
        self._measure = measure if measure is not None else lambda _: nullcontext()
        self._lock = RLock()
        self._record_prefix = _OwnedRecordPrefix()
        self._committed = self._checkpoint = self._pending = None
        self._runtime_view = None
        self._build_admission = expected if build_ballot else None
        self._build_view = None
        self._sealed = False
        self._busy = False
        self._admission = _SessionAdmission(self)
        if committed_checkpoint is not None:
            current, checkpoint = committed_checkpoint
            if (build_ballot or current is expected or current != expected
                    or checkpoint.marker_version is None or not accepts(current)):
                raise ApplicationStateIntegrityError('Readonly session differs from its committed admission')
            self._committed, self._checkpoint = current, checkpoint
            self._runtime_view = expected
            return
        if build_ballot:
            if build_checkpoint is not None and build_checkpoint[0] == expected:
                self._committed, self._checkpoint = build_checkpoint
                self._build_view = expected
                self._build_admission = None
            return
        with self._transaction(_ready_dsn()) as conn:
            image = repo._lock_plan_session_image(conn, expected.world_id, expected.turn_id)
            current = repo.lock_turn(conn, expected.world_id, expected.turn_id)
            if (current is None or not accepts(current)
                    or (current.conversation_id, current.revision, current.attempt)
                    != (expected.conversation_id, expected.revision, expected.attempt)
                    or current.claim_expires_at is None
                    or current.claim_expires_at <= repo.database_clock(conn)
                    or repo._lock_plan_session_image(conn, expected.world_id, expected.turn_id) != image):
                raise ApplicationStateConflictError('Readonly session requires its current classified Plan claim')
            base_count = repo._activate_plan_checkpoint(conn, current)
        self._committed = current
        self._checkpoint = repo.RetrievalCheckpointImage(image, base_count)
        if current == expected:
            self._runtime_view = expected

    def _transaction(self, dsn):
        if self._authorize_transaction is None and self._validate_transaction is None:
            return unit_of_work(dsn)
        return AgentConversationService(authorize_transaction=self._authorize_transaction,
            validate_transaction=self._validate_transaction)._transaction(dsn)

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
        checkpoint = self._checkpoint
        if self.opening and self._guard_opening_conversation:
            pointer = repo.lock_world_state(conn, turn.world_id)
            conversation = repo.lock_conversation(conn, turn.world_id, turn.conversation_id)
            if (pointer is None or pointer.active_conversation_id != turn.conversation_id
                    or conversation is None or conversation.status != 'active'):
                raise ApplicationStateConflictError('Plan opening lost its active conversation')
        repo.guard_retrieval_checkpoint(conn, turn, checkpoint)
        return checkpoint.storage

    def _seal(self):
        self._sealed = True
        self._record_prefix.clear()
        self._committed = self._checkpoint = self._pending = None
        self._runtime_view = None
        self._build_admission = self._build_view = None

    def abort(self):
        """Discard a generation when its runtime owner refuses before dispatch."""
        with self._lock:
            self._seal()

    def finish_build_ballot(self, handoff):
        """Move the acknowledged checkpoint to the claim's next retrieval step."""
        with self._lock:
            try:
                self._enter()
                if not self.build_ballot or self._checkpoint is None or self._pending is not None:
                    raise ApplicationStateIntegrityError('Build ballot has no acknowledged checkpoint')
                handoff.committed = self._committed, self._checkpoint
            finally:
                self._seal()
                self._busy = False

    def execute(self, command: PlanSessionCommand, *, expected_revision, expected_attempt, **fields):
        return self._execute(command, expected_revision=expected_revision,
            expected_attempt=expected_attempt, fields=fields)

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
                require_passage=type(execution.policy.action) in (NativePlanActionV2, NativePlanActionV3),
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
                if self.build_ballot != (command in BUILD_BALLOT_COMMANDS):
                    raise ApplicationStateIntegrityError('Session command crossed its action family')
                if self.build_ballot and command is not PlanSessionCommand.BUILD_DRAFT:
                    from .build_app_access import PendingBuildWorldAccess

                    if type(fields.get('authorize_current_access')) is not PendingBuildWorldAccess:
                        raise ApplicationStateIntegrityError('Build ballot requires its closed App access owner')
                if self._build_admission is not None and command is not PlanSessionCommand.BUILD_BALLOT:
                    raise ApplicationStateConflictError('Build ballot requires its committed authorization')
                if self.opening:
                    if command not in _OPENING_COMMANDS:
                        raise ApplicationStateConflictError("Plan opening cannot execute this command")
                    if command is PlanSessionCommand.CONTROLLER:
                        from .native_retrieval import NativePlanAuthorScopeAuthorizedV1, NativePlanOpeningAuthorizedV1

                        if type(fields.get("authorization")) not in (
                            NativePlanAuthorScopeAuthorizedV1, NativePlanOpeningAuthorizedV1,
                        ):
                            raise ApplicationStateConflictError("Plan opening requires its scope or opening decision")
                turn = self._build_admission if self._build_admission is not None else self._committed
                if (expected_revision, expected_attempt) != (turn.revision, turn.attempt):
                    raise ApplicationStateConflictError('Session command crossed its claim fence')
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
                updated, fresh = method(self._admission, turn.world_id,
                    turn.conversation_id, turn.turn_id, expected_revision=expected_revision,
                    expected_attempt=expected_attempt, **owned)
                if type(fresh) is not bool:
                    raise ApplicationStateIntegrityError('Session admission returned an invalid disposition')
                if self.build_ballot:
                    return self._publish_build_ballot(updated, fresh)
                if command is PlanSessionCommand.WRITER:
                    if not fresh or self._pending is None or self._pending[0] is not updated:
                        raise ApplicationStateIntegrityError('Plan writer requires its fresh settled execution')
                    self._seal()
                    return updated, fresh
                # Service return occurs only after its transaction commits.
                if fresh:
                    if self._pending is None or updated is not self._pending[0]:
                        raise ApplicationStateIntegrityError('Session append has no committed successor')
                    self._committed, self._checkpoint = self._pending
                    if command is PlanSessionCommand.OPENING_SELECTION and eligible(updated):
                        self.opening = False
                elif updated is not self._committed or self._pending is not None:
                    raise ApplicationStateIntegrityError('Session replay changed its committed generation')
                self._pending = None
                view = self._publish_plan_view(turn, updated)
                if export_ids is not None:
                    committed = self._committed
                    matches = {}
                    for event in reversed(committed.graph_context_execution.events):
                        if event.event_id in export_ids:
                            matches[event.event_id] = event
                            if len(matches) == len(export_ids):
                                break
                    exported = tuple(matches[event_id] for event_id in export_ids)
                    if command is PlanSessionCommand.DIRECT_OBSERVATIONS and owned.get('following_passage_handles'):
                        from .native_reads import following_passage_grants
                        exported += following_passage_grants(committed.graph_context_execution.events, exported[-1])
                    return self._plan_claim(committed, view), deepcopy(exported)
                if export_claim:
                    return self._plan_claim(self._committed, view), fresh
                return view, fresh
            except ApplicationStateValidationError:
                if not self.opening:
                    self._seal()
                raise
            except BaseException:
                self._seal()
                raise
            finally:
                self._busy = False

    def _publish_plan_view(self, previous, updated):
        # Orchestration can change its detached view. Only reuse it while it
        # exactly matches the prefix App owned before this committed append.
        view = self._runtime_view
        if view is None or view != previous:
            view = deepcopy(updated)
        elif updated is not previous:
            view = _detach_retrieval_suffix(updated, view)
        self._runtime_view = view
        return view

    @staticmethod
    def _plan_claim(committed, view):
        def snapshot():
            return view if view == committed else deepcopy(committed)

        return PlanSessionClaim(committed.world_id, committed.conversation_id,
            committed.turn_id, committed.revision, committed.attempt, snapshot)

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
        self._committed, self._checkpoint = self._pending
        self._pending = self._build_admission = None
        return self._build_view, fresh

    def finish(self):
        """Rehydrate the genuine complete Turn before the writer frontier."""
        with self._lock:
            try:
                self._enter()
                with self._transaction(_ready_dsn()) as conn:
                    self._guard_locked(conn)
                    turn = self._committed
                    repo.finish_retrieval_checkpoint(conn, turn)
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
                with self._transaction(_ready_dsn()) as conn:
                    renewed, checkpoint = repo.renew_retrieval_checkpoint(conn, turn, self._checkpoint,
                        lease_seconds=lease_seconds)
                self._committed, self._checkpoint = renewed, checkpoint
                if self.build_ballot:
                    self._build_view = self._build_view.model_copy(update={
                        'revision': renewed.revision, 'updated_at': renewed.updated_at,
                        'claim_expires_at': renewed.claim_expires_at,
                    })
                    return self._build_view
                return self._publish_plan_view(turn, renewed)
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
                with self._transaction(_ready_dsn()) as conn:
                    before = self._guard_locked(conn)
                    if self._committed.claim_expires_at <= repo.database_clock(conn):
                        raise ApplicationStateConflictError('Session claim expired before Rules checkpoint')
                    prior = load_turn_rules_locked(conn, self._committed)
                result = operation()
                expected = record()
                expected = (None if expected is None else
                    RulesLedgerRecordV1.model_validate_json(expected.model_dump_json(by_alias=True)))
                turn = self._committed
                with self._transaction(_ready_dsn()) as conn:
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
                self._checkpoint = replace(self._checkpoint, storage=image)
                return result
            except BaseException:
                self._seal()
                raise
            finally:
                self._busy = False
