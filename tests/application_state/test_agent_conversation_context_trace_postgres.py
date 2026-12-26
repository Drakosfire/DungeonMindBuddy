from datetime import UTC, datetime
import json
from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb
import pytest

from application_state.agent_conversation import AgentConversationService
from application_state.agent_conversation.context_trace import (
    CONTEXT_TRACE_TERMINAL_RESERVE_BYTES, MAX_CONTEXT_TRACE_BYTES,
    TraceContextSnapshot, TraceContextMaterial,
)
from application_state.agent_conversation.types import (
    TurnSubmission, TurnProvenance, HistoricalReference, SubmittedTurnIntentV1,
    SubmittedGraphRequestIntentV1, TurnFailure, TurnResult,
)
from application_state.errors import ApplicationStateUnavailableError, ApplicationStateValidationError
from tests.application_state.test_agent_conversation_postgres import _new


@pytest.mark.parametrize('mutation', [None, 'kind', 'digest', 'provider', 'attempt', 'before_trace', 'duplicate'])
def test_opening_prompt_witness_requires_exact_current_durable_authorization(mutation):
    from application_state.agent_conversation.context_trace import TracePromptReference
    from application_state.agent_conversation.context_trace_store import validate_prompt_authorization
    attempt = uuid4()
    observation = TracePromptReference(sequence=0, elapsed_ms=0, evidence_id=uuid4(),
        provider_attempt_id=attempt, provider='typesafe', model='controller', api_mode='decision',
        serializer_version='actual-sdk-v1', payload_sha256='a' * 64, payload_utf8_bytes=123)
    event = dict(kind='native_plan_opening_authorized_v1', sequence=3,
        provider_attempt_id=str(attempt), provider=observation.provider, model=observation.model,
        api_mode=observation.api_mode, serializer_version=observation.serializer_version,
        envelope_sha256=observation.payload_sha256)
    changes = {'kind': ('kind', 'invented_opening_authority'), 'digest': ('envelope_sha256', 'b' * 64),
        'provider': ('provider', 'other'), 'attempt': ('provider_attempt_id', str(uuid4())),
        'before_trace': ('sequence', 1)}
    if mutation in changes:
        key, value = changes[mutation]
        event[key] = value
    events = [event, dict(event)] if mutation == 'duplicate' else [event]
    if mutation is None:
        validate_prompt_authorization(observation, {'events': events}, 2)
    else:
        with pytest.raises(ApplicationStateValidationError, match='durable provider authorization'):
            validate_prompt_authorization(observation, {'events': events}, 2)


def _setup_turn():
    service = AgentConversationService()
    world_id = "trace-regression-" + uuid4().hex
    conversation = _new(service, world_id)
    intent = SubmittedTurnIntentV1(
        world_id=world_id, client_thread_id="trace", message="question", surface_id="index",
        surface_instance_id="index-home", client_work_state="none", primary_work=None,
        graph_request=SubmittedGraphRequestIntentV1(mode="none"), graph_selection=None,
    )
    turn = service.accept_turn(TurnSubmission(
        world_id=world_id, conversation_id=conversation.conversation_id, idempotency_key=uuid4(),
        expected_conversation_revision=1, user_text=intent.message, submitted_intent_v1=intent,
        provenance=TurnProvenance(world_id=world_id, surface_resolution="resolved", surface_id="index",
                                 primary_work=HistoricalReference(resolution="absent"),
                                 selected_object=HistoricalReference(resolution="absent")),
    ))
    turn = service.claim_turn(world_id, conversation.conversation_id, turn.turn_id,
                              expected_revision=turn.revision, lease_seconds=60).turn
    identity = dict(world_id=world_id, conversation_id=conversation.conversation_id,
                    turn_id=turn.turn_id, expected_revision=turn.revision,
                    attempt=turn.attempt, trace_id=uuid4())
    trace = service.start_context_trace(**identity, started_at=datetime.now(UTC))
    return service, turn, identity, trace


def test_trace_start_checks_current_session_before_authorization(application_state_dsn, monkeypatch):
    from application_state.agent_conversation import service as owner

    _, _, identity, trace = _setup_turn()
    events = []
    check = owner.assert_connection_at_head

    def checked(conn):
        check(conn)
        events.append(("schema", conn))

    def authorize(conn, *, read_only):
        assert not read_only
        events.append(("authorize", conn))

    service = AgentConversationService(
        authorize_transaction=authorize,
        validate_transaction=lambda conn: events.append(("validate", conn)),
    )
    monkeypatch.setattr(owner, "assert_connection_at_head", checked)
    with owner.reuse_turn_connection():
        with owner._turn_write() as leased:
            pass
        assert service.start_context_trace(**identity, started_at=trace.started_at) == trace
        assert events == [(stage, leased) for stage in ("schema", "authorize", "validate")]
        events.clear()

        def unavailable(conn):
            assert conn is leased
            raise ApplicationStateUnavailableError("schema changed")

        monkeypatch.setattr(owner, "assert_connection_at_head", unavailable)
        with pytest.raises(ApplicationStateUnavailableError, match="schema changed"):
            service.start_context_trace(**identity, started_at=trace.started_at)
        assert not events


@pytest.mark.parametrize('label', ['unvalidated-native-retrieval-result', 'unvalidated-plan-jev-result'])
def test_selection_response_projection_reads_only_current_matching_materials(application_state_dsn, label):
    from application_state.agent_conversation.context_trace_store import read_selection_response_trace

    _, turn, _, trace = _setup_turn()
    item_id = f'{label}:{uuid4()}'
    response = {'item_id': item_id, 'text': 'Exact SDK response 🌿'}
    snapshot = {'kind': 'context_snapshot', 'stage': 'after', 'materials': [response]}
    payload = trace.model_dump(mode='json', by_alias=True)
    owner_fields = ('world_id', 'conversation_id', 'turn_id', 'attempt', 'capture_status')
    owner = {name: payload[name] for name in owner_fields}
    payload['observations'] = [
        snapshot | {'kind': ['context_snapshot']},
        snapshot | {'stage': ['after']},
        snapshot | {'stage': 'before'},
        snapshot | {'materials': [response | {'item_id': [item_id]}]},
        snapshot | {'materials': [{'item_id': f'{label}:{uuid4()}', 'text': 'unrelated' * 1024}]},
        snapshot,
        snapshot,
        'malformed observation',
        snapshot | {'materials': [False]},
    ]
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute('UPDATE agent.turn_context_trace SET payload=%s WHERE turn_id=%s AND attempt=%s',
                     (Jsonb(payload), turn.turn_id, turn.attempt))
        projected = read_selection_response_trace(conn, turn, item_id)
        assert read_selection_response_trace(conn, turn.model_copy(update={'attempt': turn.attempt + 1}), item_id) is None

    assert {name: projected[name] for name in owner_fields} == owner
    result, = projected['observations']
    assert result['kind'] == 'context_snapshot' and result['stage'] == 'after'
    materials = result['materials']
    assert len(materials) == 4 and materials.count(response) == 2
    assert 'malformed observation' in materials and False in materials


def test_trace_append_checks_live_schema_on_one_connection(application_state_dsn, monkeypatch):
    from application_state import cli
    from application_state.errors import ApplicationStateMigrationError
    from application_state.storage_observation import observe_storage

    service, _, identity, _ = _setup_turn()
    observation = TraceContextSnapshot(sequence=0, elapsed_ms=0, stage="before", materials=[
        TraceContextMaterial(item_id="question", state="model_context", role="user", text="question"),
    ])

    with monkeypatch.context() as stale:
        stale.setattr(cli, "_alembic_head", lambda: "unexpected_test_head")
        with observe_storage() as rejected, pytest.raises(ApplicationStateMigrationError, match="behind Alembic head"):
            service.append_context_trace(**identity, observation=observation)
    assert rejected["connection"].count == rejected["sql_select"].count == 1
    assert "sql_mutation" not in rejected
    assert "commit" not in rejected
    assert service.list_context_trace_attempts(
        world_id=identity["world_id"], turn_id=identity["turn_id"],
    )[0].observations == []

    with observe_storage() as accepted:
        saved = service.append_context_trace(**identity, observation=observation)
    assert accepted["connection"].count == accepted["commit"].count == 1
    assert saved.observations == [observation]


def test_observational_trace_appends_skip_execution_reconstruction(application_state_dsn, monkeypatch):
    from application_state.agent_conversation.context_trace import TraceFailure
    from application_state.errors import ApplicationStateConflictError

    service, turn, identity, _ = _setup_turn()
    snapshot = TraceContextSnapshot(
        sequence=0, elapsed_ms=1, stage="after", snapshot_kind="provider_response",
        materials=[TraceContextMaterial(item_id="response", state="model_context", role="assistant", text="Result")],
    )
    failure = TraceFailure(sequence=1, elapsed_ms=2, phase="delivery", code="delivery_error")
    execute = psycopg.Connection.execute

    def execute_without_execution(conn, query, *args, **kwargs):
        assert "reconstruct_plan_execution" not in query
        return execute(conn, query, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(psycopg.Connection, "execute", execute_without_execution)
        assert service.append_context_trace(**identity, observation=snapshot).observations == [snapshot]
        saved = service.append_context_trace(**identity, observation=failure)
        assert saved.observations == [snapshot, failure]
        assert service.append_context_trace(**identity, observation=snapshot) == saved
        with pytest.raises(ApplicationStateConflictError, match="stale or expired claim"):
            service.append_context_trace(
                **(identity | {"expected_revision": turn.revision - 1}), observation=snapshot,
            )

    assert AgentConversationService().list_context_trace_attempts(
        world_id=turn.world_id, turn_id=turn.turn_id,
    ) == [saved]


@pytest.mark.parametrize(("kind", "queries"), [
    ("provider_response", 0), ("validated_answer", 0), ("provider_input", 1),
])
def test_prior_attempt_reference_only_reads_execution_for_retry_input(
    application_state_dsn, monkeypatch, kind, queries,
):
    from application_state.agent_conversation.context_trace import TraceHistoricalSourceReferenceV1

    service, turn, identity, trace = _setup_turn()
    current = identity | {"attempt": turn.attempt + 1, "trace_id": uuid4()}
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("UPDATE agent.turn SET attempt=%s WHERE turn_id=%s", (current["attempt"], turn.turn_id))
    service.start_context_trace(**current, started_at=datetime.now(UTC))
    reference = TraceHistoricalSourceReferenceV1(
        world_id=turn.world_id, conversation_id=turn.conversation_id, turn_id=turn.turn_id,
        attempt=turn.attempt, trace_id=trace.trace_id, source_read_event_id=uuid4(),
        source_read_id="earlier-passage", content_sha256="a" * 64,
    )
    observation = TraceContextSnapshot(
        sequence=0, elapsed_ms=0, stage="before" if kind == "provider_input" else "after", snapshot_kind=kind,
        materials=[TraceContextMaterial(item_id="prior", state="model_context", role="source",
                                        historical_source_reads=[reference])],
    )
    execution_reads = []
    execute = psycopg.Connection.execute

    def track_execution(conn, query, *args, **kwargs):
        if "reconstruct_plan_execution" in query:
            execution_reads.append(query)
        return execute(conn, query, *args, **kwargs)

    monkeypatch.setattr(psycopg.Connection, "execute", track_execution)
    saved = service.append_context_trace(**current, observation=observation)
    assert len(execution_reads) == queries
    assert saved.capture_failure_code == "historical_source_unavailable"
    assert not saved.observations


def test_settled_progress_appends_in_order_with_one_trace_write(application_state_dsn, monkeypatch):
    from application_state.agent_conversation import context_trace_store
    from application_state.agent_conversation.context_trace import TraceContextDecision
    from application_state.errors import ApplicationStateConflictError
    from application_state.storage_observation import observe_storage

    service, turn, identity, _ = _setup_turn()
    first, second = (TraceContextDecision(sequence=index, elapsed_ms=10, action=action,
        item_ids=[f"passage:{index}"], reason_code=reason, policy_version="native_source_section_read_progress_v2")
        for index, (action, reason) in enumerate((("retrieved", "question_relevance"), ("retained", "unavailable"))))
    writes = []
    save = context_trace_store._save_trace

    def record_save(conn, trace):
        writes.append(trace)
        return save(conn, trace)

    monkeypatch.setattr(context_trace_store, "_save_trace", record_save)
    with pytest.raises(ApplicationStateValidationError, match="contiguous ordered sequences"):
        service.append_context_trace(**identity, observation=first,
            following_decisions=(second.model_copy(update={"sequence": 2}),))
    with pytest.raises(ApplicationStateConflictError, match="stale or expired claim"):
        service.append_context_trace(**(identity | {"expected_revision": turn.revision - 1}),
            observation=first, following_decisions=(second,))
    with observe_storage() as storage:
        trace = service.append_context_trace(**identity, observation=first, following_decisions=(second,))
    assert storage["connection"].count == storage["commit"].count == 1
    for name in ("context_trace_append_schema_readiness", "context_trace_append_decode",
                 "context_trace_append_validation", "context_trace_payload_projection"):
        assert storage[name].count == 1 and storage[name].failures == 0
    assert trace.observations == [first, second]
    assert service.append_context_trace(**identity, observation=first, following_decisions=(second,)) == trace
    with pytest.raises(ApplicationStateConflictError, match="differs from the recorded"):
        service.append_context_trace(**identity, observation=first,
            following_decisions=(second.model_copy(update={"item_ids": ["changed"]}),))
    assert writes == [trace]


@pytest.mark.parametrize("terminal", ["completed", "failed", "interrupted"])
def test_near_capacity_trace_preserves_core_terminal_and_marks_overflow(application_state_dsn, terminal, monkeypatch):
    service, turn, identity, trace = _setup_turn()
    event = TraceContextSnapshot(sequence=0, elapsed_ms=0, stage="before", materials=[
        TraceContextMaterial(item_id="question", state="model_context", role="user", text=""),
    ])
    payload = {**trace.model_dump(mode="json", by_alias=True), "observations": [event.model_dump(mode="json")]}
    overhead = len(json.dumps(payload, ensure_ascii=True, sort_keys=True).encode())
    text = "x" * (MAX_CONTEXT_TRACE_BYTES - CONTEXT_TRACE_TERMINAL_RESERVE_BYTES - overhead - 20)
    event.materials[0].text = text
    saved = service.append_context_trace(**identity, observation=event)
    assert saved.capture_status == "recording"
    overflow = TraceContextSnapshot(sequence=1, elapsed_ms=1, stage="after", materials=[
        TraceContextMaterial(item_id="extra", state="model_context", role="user", text="é" * 4096),
    ])
    limited = service.append_context_trace(**identity, observation=overflow)
    assert limited.capture_status == "incomplete"
    assert limited.capture_failure_code == "trace_size_limit"
    assert limited.observations == [event]
    execute = psycopg.Connection.execute

    def check_terminal_reads(conn, query, *args, **kwargs):
        assert not str(query).startswith("SELECT agent.reconstruct_plan_execution(")
        return execute(conn, query, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(psycopg.Connection, "execute", check_terminal_reads)
        if terminal == "completed":
            final = service.complete_turn(TurnResult(world_id=turn.world_id, conversation_id=turn.conversation_id,
                turn_id=turn.turn_id, expected_revision=turn.revision, assistant_text="answer" * 1000))
        else:
            final = service.fail_turn(TurnFailure(world_id=turn.world_id, conversation_id=turn.conversation_id,
                turn_id=turn.turn_id, expected_revision=turn.revision, failure_code="synthetic_failure"),
                interrupted=terminal == "interrupted")
    assert final.status == terminal
    closed = AgentConversationService().list_context_trace_attempts(world_id=turn.world_id, turn_id=turn.turn_id)[0]
    assert closed.exchange is None
    inspected, = service.list_context_trace_attempts(world_id=turn.world_id, turn_id=turn.turn_id, include_exchange=True)
    assert inspected.exchange.user_text == turn.user_text == "question"
    assert inspected.exchange.assistant_text == ("answer" * 1000 if terminal == "completed" else None)
    from apps.live_control_server.models.agent_turn import AgentTurnContextTraceResponseV1
    response = AgentTurnContextTraceResponseV1(world_id=turn.world_id, turn_id=turn.turn_id, attempts=[inspected])
    assert response.model_dump()["attempts"][0]["exchange"] == inspected.exchange.model_dump()
    assert closed.terminal_status == terminal
    assert closed.closed_at == final.completed_at
    assert closed.observations[0].materials[0].text == text
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT octet_length(payload::text) FROM agent.turn_context_trace WHERE turn_id=%s", (turn.turn_id,)).fetchone()[0] <= MAX_CONTEXT_TRACE_BYTES


@pytest.mark.parametrize(("kind", "failure"), [
    ("validated_graph_operation_v3", "graph_result_projection_missing"),
    ("validated_source_read_v2", "source_passage_snapshot_missing"),
])
def test_terminal_trace_checks_returned_execution_for_missing_evidence(application_state_dsn, kind, failure):
    from application_state.agent_conversation.context_trace_store import close_context_trace_locked

    _, turn, _, _ = _setup_turn()
    event = {"kind": kind, "sequence": 0, "event_id": str(uuid4()),
             "receipts": [{"content_sha256": "a" * 64, "source_read_id": "missing"}]}
    with psycopg.connect(application_state_dsn) as conn:
        close_context_trace_locked(
            conn, world_id=turn.world_id, turn_id=turn.turn_id, attempt=turn.attempt,
            status="failed", closed_at=datetime.now(UTC),
            terminal_row={"graph_context_execution": {"events": [event]}},
        )
        payload, = conn.execute(
            "SELECT payload FROM agent.turn_context_trace WHERE turn_id=%s AND attempt=%s",
            (turn.turn_id, turn.attempt),
        ).fetchone()
        assert payload["capture_status"] == "incomplete"
        assert payload["capture_failure_code"] == failure


@pytest.mark.parametrize("state", ["recording", "incomplete", "closed"])
def test_exact_trace_byte_limit_rejects_without_updating_row(application_state_dsn, state):
    from application_state.agent_conversation.context_trace_store import _save_trace

    _, turn, _, trace = _setup_turn()
    reserve = CONTEXT_TRACE_TERMINAL_RESERVE_BYTES
    if state == "incomplete":
        trace.capture_status = "incomplete"
        trace.capture_failure_code = "trace_size_limit"
        reserve //= 2
    elif state == "closed":
        trace.closed_at = datetime.now(UTC)
        trace.terminal_status = "failed"
        trace.capture_status = "complete"
        reserve = 0
    material = TraceContextMaterial(item_id="question", state="model_context", role="user", text='é🦉"\\')
    trace.observations = [TraceContextSnapshot(sequence=0, elapsed_ms=0, stage="before", materials=[material])]
    ceiling = MAX_CONTEXT_TRACE_BYTES - reserve
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute(
            "SELECT NOT relrowsecurity AND NOT relforcerowsecurity "
            "AND has_table_privilege(current_user,oid,'UPDATE') "
            "FROM pg_class WHERE oid='agent.turn_context_trace'::regclass"
        ).fetchone()[0]
        assert not conn.execute(
            "SELECT 1 FROM pg_trigger WHERE tgrelid='agent.turn_context_trace'::regclass "
            "AND (tgtype::int & 1)=0"
        ).fetchall()
        conn.execute("SELECT turn_id FROM agent.turn_context_trace WHERE turn_id=%s FOR UPDATE", (turn.turn_id,))
        size = conn.execute("SELECT octet_length(%s::jsonb::text)",
            (Jsonb(trace.model_dump(mode="json", by_alias=True)),)).fetchone()[0]
        material.text += "x" * (ceiling - size)
        expected = trace.model_dump(mode="json", by_alias=True)
        _save_trace(conn, trace)
        before = conn.execute("SELECT payload,xmin::text,ctid::text,octet_length(payload::text) "
            "FROM agent.turn_context_trace WHERE turn_id=%s", (turn.turn_id,)).fetchone()
        assert before[0] == expected and before[3] == ceiling
        material.text += "x"
        with pytest.raises(ApplicationStateValidationError, match="explicit 1 MiB"):
            _save_trace(conn, trace)
        # Catch without rolling back: a no-op UPDATE in this same transaction
        # would retain xmin, but change the row's tuple location (ctid).
        after = conn.execute("SELECT payload,xmin::text,ctid::text,octet_length(payload::text) "
            "FROM agent.turn_context_trace WHERE turn_id=%s", (turn.turn_id,)).fetchone()
        assert after == before


def test_missing_trace_retains_noop_and_oversize_error(application_state_dsn):
    from application_state.agent_conversation.context_trace_store import _save_trace

    _, turn, _, trace = _setup_turn()
    trace.trace_id = uuid4()
    with psycopg.connect(application_state_dsn) as conn:
        before = conn.execute("SELECT payload,xmin::text,ctid::text FROM agent.turn_context_trace WHERE turn_id=%s",
            (turn.turn_id,)).fetchone()
        _save_trace(conn, trace)
        trace.observations = [TraceContextSnapshot(sequence=0, elapsed_ms=0, stage="before", materials=[
            TraceContextMaterial(item_id="question", state="model_context", role="user", text="x" * MAX_CONTEXT_TRACE_BYTES),
        ])]
        with pytest.raises(ApplicationStateValidationError, match="explicit 1 MiB"):
            _save_trace(conn, trace)
        assert conn.execute("SELECT payload,xmin::text,ctid::text FROM agent.turn_context_trace WHERE turn_id=%s",
            (turn.turn_id,)).fetchone() == before


def test_unknown_present_source_is_rejected_and_core_failure_still_commits(application_state_dsn):
    service, turn, identity, _ = _setup_turn()
    event = TraceContextSnapshot(sequence=0, elapsed_ms=0, stage="after", materials=[
        TraceContextMaterial(item_id="phantom", state="model_context", role="source",
            source_read_event_id=uuid4(), source_reads=[{"source_read_id": "missing", "content_sha256": "a" * 64}]),
    ])
    with pytest.raises(ApplicationStateValidationError, match="earlier captured same-turn"):
        service.append_context_trace(**identity, observation=event)
    final = service.fail_turn(TurnFailure(world_id=turn.world_id, conversation_id=turn.conversation_id,
        turn_id=turn.turn_id, expected_revision=turn.revision, failure_code="synthetic_failure"))
    assert final.status == "failed"
    assert not service.list_context_trace_attempts(world_id=turn.world_id, turn_id=turn.turn_id)[0].observations


def test_trace_migration_rejects_missing_identity_fields(application_state_dsn):
    _, turn, _, _ = _setup_turn()
    with pytest.raises(psycopg.errors.CheckViolation):
        with psycopg.connect(application_state_dsn) as conn:
            conn.execute("UPDATE agent.turn_context_trace SET payload=%s WHERE turn_id=%s",
                (Jsonb({"execution_start_sequence": 0, "observations": []}), turn.turn_id))


def test_pending_prompt_lookup_projects_one_reference_across_attempts(application_state_dsn):
    from hashlib import sha256
    from types import SimpleNamespace

    from application_state.agent_conversation.context_trace import TracePromptReference

    service, turn, _, trace = _setup_turn()
    wire = '{"input":"An exact prompt 🦉"}'
    prompt = TracePromptReference(sequence=0, elapsed_ms=0, evidence_id=uuid4(),
        provider_attempt_id=uuid4(), provider="typesafe", model="controller", api_mode="decision",
        serializer_version="actual-sdk-v1", payload_sha256=sha256(wire.encode()).hexdigest(),
        payload_utf8_bytes=len(wire.encode()))
    authorization = SimpleNamespace(provider_attempt_id=prompt.provider_attempt_id,
        provider=prompt.provider, model=prompt.model, api_mode=prompt.api_mode,
        serializer_version=prompt.serializer_version, envelope_sha256=prompt.payload_sha256)
    prompt_row = prompt.model_dump(mode="json")
    unrelated = TraceContextSnapshot(sequence=1, elapsed_ms=0, stage="before", materials=[
        TraceContextMaterial(item_id="unrelated", state="model_context", role="user", text="irrelevant"),
    ]).model_dump(mode="json")
    first = {**trace.model_dump(mode="json", by_alias=True), "observations": [prompt_row, unrelated]}
    second_id = uuid4()
    other_prompt = {**prompt_row, "provider_attempt_id": str(uuid4())}
    second = {**first, "trace_id": str(second_id), "attempt": 2, "observations": [other_prompt, unrelated]}

    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("UPDATE agent.turn_context_trace SET payload=%s WHERE turn_id=%s AND attempt=1",
            (Jsonb(first), turn.turn_id))
        conn.execute(
            "INSERT INTO agent.turn_context_trace(turn_id,attempt,trace_id,payload) VALUES(%s,2,%s,%s)",
            (turn.turn_id, second_id, Jsonb(second)),
        )
        # The current attempt can still depend on a prompt captured before retry.
        current = turn.model_copy(update={"attempt": 2})
        service._validate_pending_prompt(conn, current, authorization, wire)
        with pytest.raises(ApplicationStateValidationError, match="differs from its captured prompt"):
            service._validate_pending_prompt(conn, current, authorization, wire + " ")

        duplicate = {**second, "observations": [prompt_row, unrelated]}
        conn.execute("UPDATE agent.turn_context_trace SET payload=%s WHERE turn_id=%s AND attempt=2",
            (Jsonb(duplicate), turn.turn_id))
        with pytest.raises(ApplicationStateValidationError, match="unique captured prompt"):
            service._validate_pending_prompt(conn, current, authorization, wire)

        malformed = {**second, "observations": [None]}
        conn.execute("UPDATE agent.turn_context_trace SET payload=%s WHERE turn_id=%s AND attempt=2",
            (Jsonb(malformed), turn.turn_id))
        with pytest.raises(ApplicationStateValidationError):
            service._validate_pending_prompt(conn, current, authorization, wire)


def _captured_passage_fixture(dsn):
    from hashlib import sha256
    from application_state.agent_conversation.context_trace import TraceSourcePassage, TraceHistoricalSourceReferenceV1
    service, turn, identity, trace = _setup_turn()
    text = 'Earlier 🦉 source.'
    passage = TraceSourcePassage(sequence=0, elapsed_ms=1, source_read_event_id=uuid4(), read_call_id=uuid4(),
        world_id=turn.world_id, graph_revision='revision', source_read_id='source/a ?&=', anchor_id='anchor',
        evidence_ref_id='evidence', source_artifact_id='artifact', source_name='Longmont C2 · Session 24', source_revision_id='revision',
        outcome='enough', returned_chars=len(text), content_sha256=sha256(text.encode()).hexdigest(), text=text)
    payload = trace.model_dump(mode='json', by_alias=True)
    payload['observations'] = [passage.model_dump(mode='json')]
    with psycopg.connect(dsn) as conn:
        conn.execute('UPDATE agent.turn_context_trace SET payload=%s WHERE turn_id=%s AND attempt=1', (Jsonb(payload), turn.turn_id))
        # Deliberately invalid model in another attempt: exact reads must not load it.
        other = {**payload, 'attempt': 2, 'trace_id': str(uuid4()), 'observations': [{'invalid': True}]}
        conn.execute('INSERT INTO agent.turn_context_trace(turn_id,attempt,trace_id,payload) VALUES(%s,2,%s,%s)',
            (turn.turn_id, other['trace_id'], Jsonb(other)))
    reference = TraceHistoricalSourceReferenceV1(world_id=turn.world_id, conversation_id=turn.conversation_id,
        turn_id=turn.turn_id, attempt=1, trace_id=trace.trace_id, source_read_event_id=passage.source_read_event_id,
        source_read_id=passage.source_read_id, content_sha256=passage.content_sha256)
    return service, reference, passage, payload


def test_exact_historical_read_loads_only_one_attempt(application_state_dsn, monkeypatch):
    from application_state.agent_conversation import context_trace_store
    service, reference, passage, _ = _captured_passage_fixture(application_state_dsn)
    load = context_trace_store._load_trace
    seen = []
    def record(payload):
        seen.append(payload['attempt'])
        return load(payload)
    monkeypatch.setattr(context_trace_store, '_load_trace', record)
    read = service.read_historical_source_passage(reference)
    assert read == passage
    assert read.source_name == "Longmont C2 · Session 24"
    assert seen == [1]


@pytest.mark.parametrize('field', ['world_id', 'conversation_id', 'turn_id', 'trace_id', 'attempt', 'source_read_event_id', 'source_read_id', 'content_sha256'])
def test_exact_historical_read_rejects_every_changed_pin(application_state_dsn, field):
    from application_state.errors import ApplicationStateNotFoundError
    service, reference, _, _ = _captured_passage_fixture(application_state_dsn)
    value = 3 if field == 'attempt' else 'b' * 64 if field == 'content_sha256' else 'foreign' if field in {'world_id', 'source_read_id'} else uuid4()
    changed = type(reference).model_validate({**reference.model_dump(), field: value})
    with pytest.raises(ApplicationStateNotFoundError):
        service.read_historical_source_passage(changed)


@pytest.mark.parametrize('corruption', ['hash', 'count', 'world', 'duplicate'])
def test_exact_historical_read_fails_closed_on_stored_corruption(application_state_dsn, corruption):
    service, reference, _, payload = _captured_passage_fixture(application_state_dsn)
    if corruption == 'hash': payload['observations'][0]['text'] = 'Changed source!'
    if corruption == 'count': payload['observations'][0]['returned_chars'] += 1
    if corruption == 'world': payload['world_id'] = 'foreign'
    if corruption == 'duplicate': payload['observations'].append({**payload['observations'][0], 'sequence': 1})
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute('UPDATE agent.turn_context_trace SET payload=%s WHERE turn_id=%s AND attempt=1', (Jsonb(payload), reference.turn_id))
    from application_state.errors import ApplicationStateError
    with pytest.raises(ApplicationStateError):
        service.read_historical_source_passage(reference)


def test_source_name_page_projection_is_exact_and_excludes_source_bytes(application_state_dsn):
    service, reference, passage, _ = _captured_passage_fixture(application_state_dsn)
    labels = service.source_name_labels(reference.world_id, reference.conversation_id, [reference.turn_id])
    assert len(labels) == 1
    assert labels[0]['source_name'] == passage.source_name
    assert labels[0]['source_read_event_id'] == str(passage.source_read_event_id)
    assert labels[0]['content_sha256'] == passage.content_sha256
    assert set(labels[0]) == {'turn_id','source_read_event_id','source_read_id','source_artifact_id',
        'source_revision_id','anchor_id','evidence_ref_id','graph_revision','content_sha256','source_name'}
    assert 'text' not in labels[0]
    assert service.source_name_labels('foreign',reference.conversation_id,[reference.turn_id]) == []
    assert service.source_name_labels(reference.world_id,uuid4(),[reference.turn_id]) == []


@pytest.mark.parametrize('field', ['world_id','conversation_id','turn_id','trace_id','attempt'])
def test_source_name_page_refuses_changed_trace_owner(application_state_dsn,field):
    service, reference, _, payload = _captured_passage_fixture(application_state_dsn)
    payload[field] = 2 if field == 'attempt' else 'foreign'
    if field in {'turn_id', 'trace_id', 'attempt'}:
        with pytest.raises(psycopg.errors.CheckViolation), psycopg.connect(application_state_dsn) as conn:
            conn.execute('UPDATE agent.turn_context_trace SET payload=%s WHERE turn_id=%s AND attempt=1',
                (Jsonb(payload), reference.turn_id))
        return
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute('UPDATE agent.turn_context_trace SET payload=%s WHERE turn_id=%s AND attempt=1',
            (Jsonb(payload),reference.turn_id))
    assert service.source_name_labels(reference.world_id,reference.conversation_id,[reference.turn_id]) == []


def test_authored_observation_requires_a_recorded_event_at_the_real_trace_append_boundary(application_state_dsn):
    from tests.test_agent_context_trace_types import _authored_trace_fixture
    service, turn, identity, _ = _setup_turn()
    _, _, observation = _authored_trace_fixture()
    with pytest.raises(ApplicationStateValidationError, match='exact turn ledger'):
        service.append_context_trace(**identity, observation=observation)
    assert not service.list_context_trace_attempts(world_id=turn.world_id, turn_id=turn.turn_id)[0].observations


@pytest.mark.parametrize("batched", [False, True])
def test_prompt_projection_still_requires_durable_authorization(application_state_dsn, batched):
    from application_state.agent_conversation.context_trace import TracePromptReference, TraceProviderCall

    service, turn, identity, _ = _setup_turn()
    observation = TracePromptReference(
        sequence=0, elapsed_ms=0, evidence_id=uuid4(), provider_attempt_id=uuid4(),
        provider="typesafe", model="controller", api_mode="decision",
        serializer_version="actual-sdk-v1", payload_sha256="a" * 64, payload_utf8_bytes=123,
    )
    following = None
    if batched:
        following = TraceProviderCall(sequence=1, elapsed_ms=1, provider="typesafe",
            model="controller", provider_attempt_id=observation.provider_attempt_id, outcome="authorized")
        with pytest.raises(ApplicationStateValidationError, match="matching authorization"):
            service.append_context_trace(**identity, observation=observation,
                following_authorization=following.model_copy(update={"provider_attempt_id": uuid4()}))
    with pytest.raises(ApplicationStateValidationError, match="durable provider authorization"):
        service.append_context_trace(**identity, observation=observation, following_authorization=following)
    [trace] = service.list_context_trace_attempts(world_id=turn.world_id, turn_id=turn.turn_id)
    assert not trace.observations


def test_trace_session_reuses_connection_with_independent_commits(application_state_dsn):
    from application_state.agent_conversation.context_trace import TraceFailure
    from application_state.agent_conversation.service import reuse_turn_connection
    from application_state.storage_observation import observe_storage

    service, turn, identity, _ = _setup_turn()
    snapshot = TraceContextSnapshot(
        sequence=0, elapsed_ms=1, stage="after", snapshot_kind="provider_response",
        materials=[TraceContextMaterial(item_id="response", state="model_context", role="assistant", text="Result")],
    )
    failure = TraceFailure(sequence=1, elapsed_ms=2, phase="delivery", code="delivery_error")
    with reuse_turn_connection():
        with observe_storage() as first:
            saved = service.append_context_trace(**identity, observation=snapshot)
        assert first["connection"].count == first["commit"].count == 1
        assert service.list_context_trace_attempts(world_id=turn.world_id, turn_id=turn.turn_id) == [saved]
        with observe_storage() as second:
            saved = service.append_context_trace(**identity, observation=failure)
        assert "connection" not in second
        assert second["commit"].count == 1
        assert saved.observations == [snapshot, failure]
        assert service.list_context_trace_attempts(world_id=turn.world_id, turn_id=turn.turn_id) == [saved]


def test_trace_exchange_matches_the_completed_attempt_only(application_state_dsn, monkeypatch):
    from apps.live_control_server.models.agent_turn import AgentTurnContextTraceResponseV1

    service, turn, identity, _ = _setup_turn()
    scope = dict(world_id=turn.world_id, conversation_id=turn.conversation_id, turn_id=turn.turn_id)
    interrupted = service.fail_turn(TurnFailure(
        **scope, expected_revision=turn.revision, failure_code="synthetic_failure",
    ), interrupted=True)
    retry = service.claim_turn(**scope, expected_revision=interrupted.revision).turn
    service.start_context_trace(**scope, expected_revision=retry.revision, attempt=retry.attempt,
                                trace_id=uuid4(), started_at=datetime.now(UTC))
    service.complete_turn(TurnResult(**scope, expected_revision=retry.revision, assistant_text="Recovered."))
    attempts = service.list_context_trace_attempts(world_id=turn.world_id, turn_id=turn.turn_id, include_exchange=True)
    response = AgentTurnContextTraceResponseV1(world_id=turn.world_id, turn_id=turn.turn_id, attempts=attempts)
    before, after = response.model_dump(mode="json", by_alias=True)["attempts"]
    assert before["trace_id"] == str(identity["trace_id"])
    assert before["exchange"] == {"user_text": "question", "assistant_text": None}
    assert after["exchange"] == {"user_text": "question", "assistant_text": "Recovered."}
    # Keep the two genuine attempts and isolate the journal projection from the writer.
    from application_state.agent_conversation import document_journal
    from apps.live_control_server.services.trace_export import export_attempt

    link = document_journal.SavedDocument(
        turn_id=turn.turn_id, document_id=uuid4(), title="River", work_revision_id=uuid4(),
        change=document_journal.VerifiedChange(before=None, after="River · revision 1"),
    )
    monkeypatch.setattr(document_journal, "read_receipts", lambda *_: {turn.turn_id: link})
    attempts = service.list_context_trace_attempts(world_id=turn.world_id, turn_id=turn.turn_id, include_exchange=True)
    failed, completed = [export_attempt(t, service)["trace"]["exchange"] for t in attempts]
    assert "saved_document" not in failed
    assert completed["saved_document"] == link.model_dump(mode="json")
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute(
            "SELECT COUNT(*) FROM agent.turn_context_trace WHERE turn_id=%s AND payload ? 'exchange'",
            (turn.turn_id,),
        ).fetchone() == (0,)
