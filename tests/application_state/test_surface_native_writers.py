"""Actual shared writer/Rules atomic dispatch, using SDK/local Rules/disposable APP."""

import asyncio
from copy import deepcopy
import json
from uuid import UUID, uuid4

import httpx
import psycopg
from psycopg.types.json import Jsonb
import pytest
from generationengine import GenerationClient, TextRequest, GenerationEngineError
from generationengine.text_dispatch import TextDispatchGate

from application_state.agent_conversation import AgentConversationService
from application_state.agent_conversation import types as t
from application_state.agent_conversation.native_execution import (
    NativeWriterAuthorizedV1,
)
from application_state.agent_conversation.native_writer import (
    model_frame,
    model_work_frame,
)
from application_state.agent_conversation.plan_writer_output_schema import (
    native_output_format,
)
from application_state.agent_conversation.rules_authority_events import (
    RulesExecutionV1,
    RulesProviderAuthorizedV1,
    RulesProviderIncludedV1,
)
from application_state.agent_conversation.rules_authority_policy import (
    rules_capability,
    rules_submission_authorization_id,
)
from application_state.agent_conversation.rules_authority_plan_packet import (
    build_plan_rules_frame,
)
from application_state.agent_conversation.rules_authority_types import (
    RulesScopeV1,
    canonical_bytes,
)
from application_state.agent_conversation.plan_jev_rules_lookup import (
    prepare_authorization,
)
from application_state.errors import (
    ApplicationStateValidationError,
    ApplicationStateConflictError,
)
from apps.live_control_server.services import rules_lookup_broker as broker
from apps.live_control_server.services.plan_jev_writer import PlanWriterProvider
from tests.test_surface_native_context import WORK_MARKDOWN
from tests.test_surface_native_completion import answer
from tests.application_state.test_surface_native_decisions import (
    sdk_case,
    append,
    digest,
)


def open_rules(case):
    if not hasattr(case, "scope"):
        cap = rules_capability(graph=True)
        turn = case.turn
        case.scope = RulesScopeV1(
            schema="dmb_rules_scope_v1",
            execution_id=uuid4(),
            world_id=turn.world_id,
            conversation_id=turn.conversation_id,
            turn_id=turn.turn_id,
            product_attempt=turn.attempt,
            ruleset_id=cap.ruleset_id,
            corpus_sha256=cap.corpus_sha256,
            capability_policy_sha256=cap.policy_sha256,
            authorization_id=rules_submission_authorization_id(
                world_id=turn.world_id,
                conversation_id=turn.conversation_id,
                idempotency_key=turn.idempotency_key,
                submitted_intent_sha256=turn.submitted_intent_fingerprint_v2,
                capability=cap,
            ),
            budget=cap.budget,
        )
    case.rules = case.service.begin_rules_execution(
        case.scope, expected_turn_revision=case.turn.revision
    )
    return case.rules


def acquire_rules(case):
    current = open_rules(case)
    parent = case.steps[-1].proof["parent_request_json"]
    auth = prepare_authorization(current.execution, case.turn, parent)
    case.rules = case.service.authorize_plan_jev_rules_lookup(
        case.scope,
        expected_turn_revision=case.turn.revision,
        expected_ledger_revision=current.revision,
        event=auth,
        parent_request_json=parent,
    )
    case.delivery = case.service.execute_rules_lookup(
        case.scope,
        expected_turn_revision=case.turn.revision,
        call_id=auth.call_id,
        local_reader=lambda owner: broker.prepare_lookup(
            owner,
            auth.call_id,
            broker.LookupRulesArguments(
                question=case.turn.user_text, ruleset_id=case.scope.ruleset_id
            ),
        ),
    )
    case.rules = case.delivery.record


def prepared_case(dsn, *, used=False, acquired=None):
    from application_state.agent_conversation.plan_jev_rules_lookup import (
        rules_candidate,
    )

    case = (
        acquired
        if acquired is not None
        else sdk_case(
            dsn,
            acquisitions=((lambda case: (rules_candidate(),), acquire_rules),)
            if used
            else (),
            question="Can I end my move in an occupied space?" if used else None,
        )
    )
    assert append(case)
    open_rules(case)
    turn = case.turn
    case.work_proof = dict(
        plan_markdown=WORK_MARKDOWN, session_evidence=[], dialogue=[]
    )
    work = dict(
        world_id=turn.world_id,
        conversation_id=turn.conversation_id,
        turn_id=turn.turn_id,
        attempt=turn.attempt,
        provenance=turn.provenance,
        idempotency_key=turn.idempotency_key,
        work_proof=case.work_proof,
    )
    case.frame = model_frame(turn.graph_context_receipt, turn.graph_context_execution)
    case.work_frame = model_work_frame(
        turn.graph_context_receipt, turn.graph_context_execution, **work
    )
    calls = tuple(
        event.call_id
        for event in case.rules.execution.events
        if event.kind == "query_observed"
    )
    case.rule_frame = build_plan_rules_frame(case.rules.execution, calls)
    case.messages = [
        dict(role="user", content=canonical_bytes(value).decode())
        for value in (case.frame, case.rule_frame, case.work_frame)
    ]
    case.fmt = native_output_format(case.frame, case.rule_frame, case.work_frame)
    base = answer(
        [dict(kind="proposal", label="invented_idea", text="An unplayed possibility.")]
    )
    if used:
        base = dict(
            schema="dmb_rules_mixed_answer_v1",
            base_output=base,
            rules_segments=[
                dict(
                    kind="rules_claim",
                    text="An occupied space prevents ending movement.",
                    support_ids=[
                        str(
                            case.delivery.prepared.observation.support_refs[
                                0
                            ].support_id
                        )
                    ],
                )
            ],
            ordered_refs=[
                dict(domain="base", segment_index=None),
                dict(domain="rules", segment_index=0),
            ],
        )
    case.output = json.dumps(base)
    case.writer_calls = []
    return case


def writer_auth(case, raw, attempt=None):
    from apps.live_control_server.services.agent_turn_service import _json_node_count

    body = json.loads(raw)
    return NativeWriterAuthorizedV1(
        event_id=uuid4(),
        sequence=len(case.turn.graph_context_execution.events),
        provider_attempt_id=attempt or uuid4(),
        envelope_sha256=digest(raw),
        serializer_version="openai-sdk-json-v1",
        provider="openai",
        model=body["model"],
        api_mode="responses",
        tool_schema_sha256=t.canonical_sha256(body.get("tools", [])),
        input_accounting_kind="conservative_upper_bound",
        input_estimator=case.turn.graph_context_execution.policy.provider_input_accounting.estimator,
        input_tokens=len(raw.encode()) + 64 * (1 + _json_node_count(body)),
        output_token_reserve=4096,
        included_assertion_ids=[],
        included_relationship_ids=[],
        included_evidence_ref_ids=[],
        included_graph_event_ids=[],
        included_source_read_event_ids=[],
        frame_sha256=t.canonical_sha256(case.frame),
        native_read_event_ids=tuple(
            sorted(
                (
                    e.event_id
                    for e in case.turn.graph_context_execution.events
                    if isinstance(
                        e,
                        (
                            t.NativeBodyReadObservedV1,
                            t.NativePlanStatementReadObservedV1,
                            t.NativePlanAssertionReadObservedV1,
                        ),
                    )
                ),
                key=str,
            )
        ),
    )


def admit(case, raw, auth, **updates):
    values = dict(
        expected_revision=case.turn.revision,
        expected_attempt=case.turn.attempt,
        expected_rules_revision=case.rules.revision,
        authorization=auth,
        prepared_request_json=raw,
        work_proof=case.work_proof,
    )
    case.turn, fresh, record = case.service.authorize_native_writer(
        case.turn.world_id,
        case.turn.conversation_id,
        case.turn.turn_id,
        **(values | updates),
    )
    assert record.revision == case.rules.revision + int(fresh)
    case.rules = record
    return fresh


def snapshot(case):
    with psycopg.connect(case.dsn) as conn:
        return conn.execute(
            "SELECT t.revision,t.graph_context_execution,r.revision,r.payload FROM agent.turn t JOIN agent.turn_rules_execution r ON r.turn_id=t.turn_id AND r.product_attempt=t.attempt WHERE t.turn_id=%s",
            (case.turn.turn_id,),
        ).fetchone()


def raw_request(case):
    # Owner-built pre-send body for negative admission tests; positive tests use
    # the actual GE/SDK callback bytes and assert these fields in physical IO.
    return json.dumps(
        dict(
            model="gpt-6-luna",
            input=case.messages,
            tools=[],
            stream=False,
            text=dict(format=case.fmt),
            max_output_tokens=4096,
        ),
        ensure_ascii=False,
    )


def run_writer(case, *, timeout=False, change_input=None):
    async def authorize(prepared):
        case.prepared = prepared
        raw = prepared.body.decode()
        case.auth = writer_auth(case, raw, UUID(prepared.attempt_id))
        if change_input is not None:
            raw, case.auth = change_input(raw, case.auth)
        assert admit(case, raw, case.auth)
        return True

    async def record(event):
        transition = {
            "sending": "sdk_entered",
            "response_received": "response_received",
            "known_not_sent": "known_not_sent",
            "outcome_unknown": "outcome_unknown",
        }[event.outcome]
        outcome = t.ProviderOutcomeEventV1(
            kind="provider_outcome",
            event_id=uuid4(),
            sequence=len(case.turn.graph_context_execution.events),
            provider_attempt_id=case.auth.provider_attempt_id,
            outcome=transition,
            request_id=f"generationengine:{case.auth.provider_attempt_id}"
            if transition == "response_received"
            else None,
            response_sha256=digest(case.output)
            if transition == "response_received"
            else None,
        )
        case.turn, _ = case.service.record_provider_outcome(
            case.turn.world_id,
            case.turn.conversation_id,
            case.turn.turn_id,
            expected_revision=case.turn.revision,
            expected_attempt=case.turn.attempt,
            outcome=outcome,
        )
        return True

    def physical(request):
        case.writer_calls.append(request)
        assert request.content == case.prepared.body
        fresh = AgentConversationService().inspect_turn(
            world_id=case.turn.world_id, turn_id=case.turn.turn_id
        )
        assert fresh.graph_context_execution.events[-1].outcome == "sdk_entered"
        assert open_rules(case).execution.events[-1].kind == "provider_included"
        if timeout:
            raise httpx.ReadTimeout("synthetic writer timeout", request=request)
        return httpx.Response(
            200,
            request=request,
            json=dict(
                id="resp_shared_actual",
                object="response",
                created_at=1,
                model="gpt-6-luna",
                status="completed",
                output=[
                    dict(
                        type="message",
                        id="msg_native",
                        role="assistant",
                        status="completed",
                        content=[
                            dict(type="output_text", text=case.output, annotations=[])
                        ],
                    )
                ],
            ),
        )

    async def run():
        provider = PlanWriterProvider(
            api_key="synthetic-not-secret",
            dispatch_gate=TextDispatchGate(authorize, record),
            transport=httpx.MockTransport(physical),
        )
        client = GenerationClient(text_providers={"openai": provider})
        try:
            result = await client.generate_structured(
                TextRequest(
                    provider="openai",
                    model="gpt-6-luna",
                    user_prompt=json.dumps(case.messages),
                    temperature=None,
                    max_output_tokens=4096,
                    json_schema=case.fmt["schema"],
                    schema_name=case.fmt["name"],
                    max_conformance_retries=0,
                    max_transport_retries=0,
                )
            )
            case.selected = provider.consume_selected_text(provider.actual_response)
            assert case.selected == result.text == case.output
        finally:
            await client.aclose()

    asyncio.run(run())


@pytest.mark.parametrize("used", [False, True])
@pytest.mark.parametrize("prefix_matches", [True, False], ids=["exact-prefix", "changed-prefix"])
def test_actual_sdk_shared_writer_atomically_seals_rules_and_replay_cannot_send(
    application_state_dsn, used, prefix_matches, monkeypatch,
):
    from application_state.agent_conversation import native_writer, rules_authority_plan_packet, rules_authority_store
    from application_state.agent_conversation.native_execution import NATIVE_WRITER_TYPES
    from application_state.storage_observation import StorageIntervals, observe_storage

    case = prepared_case(application_state_dsn, used=used)
    prefix_length = len(case.rules.execution.events)
    bindings = []
    proofs = []
    ledger_validations = []
    validate_ledger = RulesExecutionV1.model_validate_json
    prove = rules_authority_plan_packet.packet_input_records
    verify = rules_authority_plan_packet._verify_bound_native_rules_packet_input
    bind = native_writer._validate_writer_binding
    admit_locked = rules_authority_store.admit_native_writer_input_locked

    def record_binding(receipt, execution):
        bindings.append(any(type(event) in NATIVE_WRITER_TYPES for event in execution.events))
        return bind(receipt, execution)

    def verify_prefix(*args, **kwargs):
        prefix = kwargs.get("admitted_prefix")
        if prefix is not None and not prefix_matches:
            kwargs["admitted_prefix"] = prefix.model_copy(update={"events": prefix.events[:-1]})
        return verify(*args, **kwargs)

    def record_proof(execution, raw, **kwargs):
        proofs.append(raw.encode())
        return prove(execution, raw, **kwargs)

    def record_ledger_validation(raw, **kwargs):
        ledger = validate_ledger(raw, **kwargs)
        ledger_validations.append(len(ledger.events))
        return ledger

    def record_locked_admission(*args, **kwargs):
        with monkeypatch.context() as patch:
            patch.setattr(native_writer, "_validate_writer_binding", record_binding)
            patch.setattr(rules_authority_plan_packet, "_verify_bound_native_rules_packet_input", verify_prefix)
            patch.setattr(rules_authority_plan_packet, "packet_input_records", record_proof)
            patch.setattr(RulesExecutionV1, "model_validate_json", staticmethod(record_ledger_validation))
            return admit_locked(*args, **kwargs)

    monkeypatch.setattr(rules_authority_store, "admit_native_writer_input_locked", record_locked_admission)
    intervals = StorageIntervals()
    with observe_storage(intervals=intervals):
        run_writer(case)
    assert bindings == ([True] if prefix_matches else [True, False])
    assert proofs == [case.prepared.body]
    assert ledger_validations == [prefix_length, prefix_length + 2]
    writer_phases = [(name, failed) for name, _, _, failed in intervals.rows
                     if name.startswith("native_writer_")]
    assert writer_phases == [(name, False) for name in (
        "native_writer_execution_binding", "native_writer_rules_load",
        "native_writer_rules_prepare", "native_writer_packet_verification",
        "native_writer_rules_persist", "native_writer_turn_persist",
    )]
    owner = open_rules(case)
    auths = [e for e in owner.execution.events if type(e) is RulesProviderAuthorizedV1]
    included = [e for e in owner.execution.events if type(e) is RulesProviderIncludedV1]
    assert len(auths) == len(included) == len(case.writer_calls) == 1
    assert (
        auths[0].provider_attempt_id
        == included[0].provider_attempt_id
        == case.auth.provider_attempt_id
    )
    if used:
        prepared = case.delivery.prepared
        wire = json.loads(case.writer_calls[0].content)
        rules_frame = json.loads(wire["input"][1]["content"])
        assert rules_frame == json.loads(canonical_bytes(case.rule_frame))
        assert rules_frame["supports"]
        assert all(row["excerpt_text"] for row in rules_frame["supports"])
        assert auths[0].declared_support_refs == included[0].support_refs == prepared.observation.support_refs
        [output] = included[0].matched_outputs
        assert auths[0].matched_outputs == (output,)
        assert (output.call_id, output.packet_sha256) == (
            prepared.observation.call_id, prepared.observation.packet_sha256,
        )
    before = snapshot(case)
    bindings.clear()
    proofs.clear()
    ledger_validations.clear()
    assert not admit(case, case.prepared.body.decode(), case.auth)
    assert bindings == [True, False]
    assert proofs == [case.prepared.body]
    assert ledger_validations == [prefix_length + 2, prefix_length + 2]
    assert snapshot(case) == before and len(case.writer_calls) == 1
    assert (
        AgentConversationService().inspect_turn(
            world_id=case.turn.world_id, turn_id=case.turn.turn_id
        )
        == case.turn
    )
    # Actual writer is terminal for acquisition; a new generic Rules query cannot
    # reopen it, and its reader must never run.
    from tests.test_rules_lookup_broker import args

    event = broker.prepare_authorization(owner.execution, "late:rules", args())
    with pytest.raises(ApplicationStateValidationError):
        case.service.authorize_rules_lookup(
            case.scope,
            expected_turn_revision=case.turn.revision,
            expected_ledger_revision=owner.revision,
            event=event,
        )
    assert snapshot(case) == before


@pytest.mark.parametrize("mutation", ["request_bytes", "rules_excerpt"])
def test_actual_sdk_refuses_tampered_rules_writer_input(application_state_dsn, mutation):
    case = prepared_case(application_state_dsn, used=True)
    before = snapshot(case)

    def change_input(raw, auth):
        if mutation == "request_bytes":
            return raw + " ", auth
        body = json.loads(raw)
        message = body["input"][1]
        frame = json.loads(message["content"])
        frame["supports"][0]["excerpt_text"] = "Substituted Rules evidence."
        message["content"] = json.dumps(frame)
        changed = json.dumps(body, ensure_ascii=False)
        return changed, writer_auth(case, changed, auth.provider_attempt_id)

    with pytest.raises(GenerationEngineError):
        run_writer(case, change_input=change_input)
    assert not case.writer_calls
    assert snapshot(case) == before


def test_actual_sdk_refuses_writer_with_unsettled_rules_work(application_state_dsn, monkeypatch):
    from tests.test_rules_lookup_broker import args

    case = prepared_case(application_state_dsn)
    event = broker.prepare_authorization(case.rules.execution, "pending:rules", args())
    data = case.rules.execution.model_dump(mode="json", by_alias=True)
    data["events"].append(event.model_dump(mode="json", by_alias=True))
    data["budget_use"].update(calls=1, distinct_questions=1)
    pending = RulesExecutionV1.model_validate_json(json.dumps(data))
    # Load a valid but unfinished ledger at the writer boundary. The ordinary
    # scheduler also checks settlement before it gets this far.
    with psycopg.connect(case.dsn) as conn:
        conn.execute(
            "UPDATE agent.turn_rules_execution SET payload=%s WHERE turn_id=%s AND product_attempt=%s",
            (Jsonb(pending.model_dump(mode="json", by_alias=True)), case.turn.turn_id, case.turn.attempt),
        )
    before = snapshot(case)
    authorize = case.service.authorize_native_writer
    rejections = []

    def record_rejection(*args, **kwargs):
        try:
            return authorize(*args, **kwargs)
        except ApplicationStateValidationError as error:
            rejections.append(str(error))
            raise

    monkeypatch.setattr(case.service, "authorize_native_writer", record_rejection)
    with pytest.raises(GenerationEngineError):
        run_writer(case)
    assert rejections == ["Shared Rules writer requires all prior operations to settle"]
    assert not case.writer_calls
    assert snapshot(case) == before


@pytest.mark.parametrize(
    "mutation",
    [
        "native",
        "work",
        "schema",
        "tools",
        "missing_rules",
        "rules_revision",
        "turn_revision",
        "attempt",
        "work_proof",
        "capture",
        "generic",
        "graph_cas",
        "output_allowance",
        "output_allowance_missing",
        "output_allowance_type",
        "input_underreport",
        "input_overreport",
    ],
)
def test_shared_writer_failure_leaves_both_ledgers_unchanged(
    application_state_dsn, monkeypatch, mutation
):
    from application_state.storage_observation import StorageIntervals, observe_storage

    case = prepared_case(application_state_dsn)
    body = json.loads(raw_request(case))
    if mutation == "native":
        body["input"][0]["content"] = body["input"][0]["content"].replace(
            "What did the check reveal?", "Foreign request"
        )
    elif mutation == "work":
        work = deepcopy(case.work_frame)
        work["dialogue_reference"] = [dict(role="user", content="Forged")]
        body["input"][2]["content"] = json.dumps(work)
    elif mutation == "schema":
        body["text"]["format"]["name"] = "wrong"
    elif mutation == "tools":
        body["tools"] = [dict(type="web_search")]
    elif mutation == "missing_rules":
        body["input"].pop(1)
    elif mutation == "capture":
        with psycopg.connect(case.dsn) as conn:
            conn.execute(
                "UPDATE agent.turn_context_trace SET payload=jsonb_set(payload,'{capture_status}',%s) WHERE turn_id=%s AND attempt=%s",
                (Jsonb("complete"), case.turn.turn_id, case.turn.attempt),
            )
    if mutation == "output_allowance":
        body["max_output_tokens"] = 4097
    elif mutation == "output_allowance_missing":
        del body["max_output_tokens"]
    elif mutation == "output_allowance_type":
        body["max_output_tokens"] = 4096.0
    raw = json.dumps(body, ensure_ascii=False)
    auth = writer_auth(case, raw)
    if mutation in {"input_underreport", "input_overreport"}:
        auth = auth.model_copy(update={"input_tokens": 0 if mutation == "input_underreport" else auth.input_tokens + 1})
    options = {}
    if mutation == "rules_revision":
        options["expected_rules_revision"] = case.rules.revision + 1
    elif mutation == "turn_revision":
        options["expected_revision"] = case.turn.revision - 1
    elif mutation == "attempt":
        options["expected_attempt"] = case.turn.attempt + 1
    elif mutation == "work_proof":
        options["work_proof"] = dict(case.work_proof, plan_markdown="Forged")
    elif mutation == "graph_cas":
        from application_state.agent_conversation import repository

        monkeypatch.setattr(repository, "update_graph_execution", lambda *a, **k: None)
    before = snapshot(case)
    intervals = StorageIntervals()
    with observe_storage(intervals=intervals), pytest.raises(
        (ApplicationStateValidationError, ApplicationStateConflictError)
    ):
        if mutation == "generic":
            case.service.authorize_provider_attempt(
                case.turn.world_id,
                case.turn.conversation_id,
                case.turn.turn_id,
                expected_revision=case.turn.revision,
                expected_attempt=case.turn.attempt,
                provider_attempt_event=auth,
            )
        else:
            admit(case, raw, auth, **options)
    assert snapshot(case) == before and not case.writer_calls
    if mutation == "work_proof":
        writer_phases = {name: failed for name, _, _, failed in intervals.rows
                         if name.startswith("native_writer_")}
        assert writer_phases["native_writer_packet_verification"] is True
        assert "native_writer_rules_persist" not in writer_phases
        assert "native_writer_turn_persist" not in writer_phases


def test_rolled_back_shared_writer_admission_never_reaches_transport(application_state_dsn, monkeypatch):
    case = prepared_case(application_state_dsn)
    before = snapshot(case)

    def reject_commit(conn):
        pending = conn.execute(
            "SELECT revision FROM agent.turn_rules_execution WHERE turn_id=%s AND product_attempt=%s",
            (case.turn.turn_id, case.turn.attempt),
        ).fetchone()
        assert pending == (case.rules.revision + 1,)
        raise ApplicationStateConflictError("synthetic writer admission rollback")

    monkeypatch.setattr(case.service, "_validate_transaction", reject_commit)
    with pytest.raises(GenerationEngineError):
        run_writer(case)
    assert not case.writer_calls
    assert snapshot(case) == before


def test_uncertain_shared_writer_retains_input_and_cannot_be_reclaimed(
    application_state_dsn,
):
    case = prepared_case(application_state_dsn)
    with pytest.raises(GenerationEngineError):
        run_writer(case, timeout=True)
    assert (
        len(case.writer_calls) == 1
        and case.turn.graph_context_execution.events[-1].outcome == "outcome_unknown"
    )
    before = snapshot(case)
    assert not admit(case, case.prepared.body.decode(), case.auth)
    assert snapshot(case) == before
    with psycopg.connect(case.dsn) as conn:
        conn.execute(
            "UPDATE agent.turn SET claim_expires_at=clock_timestamp()-interval '1 second' WHERE turn_id=%s",
            (case.turn.turn_id,),
        )
    with pytest.raises(ApplicationStateConflictError):
        case.service.claim_turn(
            case.turn.world_id,
            case.turn.conversation_id,
            case.turn.turn_id,
            expected_revision=case.turn.revision,
        )
    restored = case.service.inspect_turn(
        world_id=case.turn.world_id, turn_id=case.turn.turn_id
    )
    assert (
        restored.status == "interrupted"
        and restored.graph_context_execution.events[0]
        == case.turn.graph_context_execution.events[0]
    )


def test_shared_rules_input_cannot_use_the_old_standalone_provider_route(
    application_state_dsn,
):
    case = prepared_case(application_state_dsn)
    raw = raw_request(case)
    auth = RulesProviderAuthorizedV1(
        kind="provider_authorized",
        event_id=uuid4(),
        sequence=len(case.rules.execution.events),
        execution_id=case.scope.execution_id,
        provider_attempt_id=uuid4(),
        request_envelope_sha256=digest(raw),
        matched_outputs=(),
        declared_support_refs=(),
    )
    before = snapshot(case)
    with pytest.raises(ApplicationStateValidationError, match="atomic"):
        case.service.append_rules_provider_event(
            case.scope,
            expected_turn_revision=case.turn.revision,
            expected_ledger_revision=case.rules.revision,
            event=auth,
            prepared_request_json=raw,
        )
    assert snapshot(case) == before


@pytest.mark.parametrize("phase", ["writer", "outcome"])
@pytest.mark.parametrize("mutation", ["receipt", "execution"])
def test_native_admission_rejects_mutated_locked_components_before_persistence(
    application_state_dsn, monkeypatch, phase, mutation
):
    from application_state.agent_conversation import repository as repo
    from application_state.errors import ApplicationStateValidationError

    case = prepared_case(application_state_dsn)
    raw = raw_request(case)
    auth = writer_auth(case, raw)
    if phase == "outcome":
        assert admit(case, raw, auth)
    before = snapshot(case)
    original_lock = repo.lock_turn
    original_update = repo.update_graph_execution
    writes = []

    def mutated_lock(*args, **kwargs):
        turn = original_lock(*args, **kwargs)
        if mutation == "receipt":
            object.__setattr__(turn.graph_context_receipt, "context_receipt_sha256", "0" * 64)
        else:
            object.__setattr__(turn.graph_context_execution, "execution_policy_sha256", "0" * 64)
        return turn

    def track_update(*args, **kwargs):
        writes.append(True)
        return original_update(*args, **kwargs)

    monkeypatch.setattr(repo, "lock_turn", mutated_lock)
    monkeypatch.setattr(repo, "update_graph_execution", track_update)
    with pytest.raises(ApplicationStateValidationError):
        if phase == "writer":
            admit(case, raw, auth)
        else:
            case.service.record_provider_outcome(
                case.turn.world_id, case.turn.conversation_id, case.turn.turn_id,
                expected_revision=case.turn.revision, expected_attempt=case.turn.attempt,
                outcome=t.ProviderOutcomeEventV1(kind="provider_outcome", event_id=uuid4(),
                    sequence=len(case.turn.graph_context_execution.events),
                    provider_attempt_id=auth.provider_attempt_id, outcome="sdk_entered"))
    assert not writes
    assert snapshot(case) == before

@pytest.mark.parametrize("failure", [None, "before_commit", "after_commit", "extra_suffix", "clock_compact", "clock_full"])
def test_readonly_plan_writer_settles_checkpoint_with_rules_authorization(
    application_state_dsn, monkeypatch, failure,
):
    from contextlib import contextmanager

    from application_state.agent_conversation import service
    from application_state.agent_conversation.native_plan_session import (
        NativePlanSession,
        PlanSessionCommand,
    )

    acquired = sdk_case(application_state_dsn, native="current", readonly_session=True)
    case = prepared_case(application_state_dsn, acquired=acquired)
    turn = case.turn
    session = NativePlanSession(turn)
    from application_state.agent_conversation.native_evidence_view import (
        output_frame, render_plan_evidence, semantic_frame,
    )
    from application_state.agent_conversation.native_plan_work_view import semantic_frame as plan_work_view

    execution = turn.graph_context_execution
    host = model_frame(turn.graph_context_receipt, execution, passages_only=True)
    evidence = semantic_frame(host)
    work = plan_work_view(case.work_frame, execution)
    case.frame = output_frame(host, evidence)
    case.messages = [{"role": "user", "content": render_plan_evidence(evidence, work)}]
    case.fmt = native_output_format(
        case.frame, case.rule_frame, case.work_frame | work, execution=execution,
    )
    raw = raw_request(case)
    auth = writer_auth(case, raw).model_copy(update={"frame_sha256": t.canonical_sha256(evidence)})
    fields = dict(
        expected_revision=turn.revision,
        expected_attempt=turn.attempt,
        expected_rules_revision=case.rules.revision,
        authorization=auth,
        prepared_request_json=raw,
        work_proof=case.work_proof,
    )
    before = snapshot(case)
    original = service.unit_of_work

    @contextmanager
    def write_fault(dsn):
        with original(dsn) as conn:
            if failure == "extra_suffix":
                sequence = len(execution.events) + 1
                conn.execute(
                    "INSERT INTO agent.plan_execution_event (turn_id,sequence,payload) VALUES (%s,%s,%s)",
                    (turn.turn_id, sequence, Jsonb({"sequence": sequence})),
                )
            if failure in {"clock_compact", "clock_full"}:
                conn.execute("CREATE FUNCTION pg_temp.shift_writer_time() RETURNS trigger "
                             "LANGUAGE plpgsql AS $$ BEGIN NEW.updated_at := NEW.updated_at + "
                             "interval '1 day'; RETURN NEW; END $$")
                conn.execute("CREATE TRIGGER shift_writer_time BEFORE UPDATE OF graph_context_execution "
                             "ON agent.turn FOR EACH ROW EXECUTE FUNCTION pg_temp.shift_writer_time()")
            yield conn
            if failure == "before_commit":
                raise RuntimeError(failure)
        if failure == "after_commit":
            raise RuntimeError(failure)

    with monkeypatch.context() as patch:
        from application_state.agent_conversation import repository

        statement_modes = []
        execute = psycopg.Cursor.execute

        def observe_settlement(cursor, query, *args, **kwargs):
            if isinstance(query, str) and "UPDATE agent.turn SET graph_context_execution=expected.execution" in query:
                statement_modes.append("compact" if query.startswith("WITH prefix AS MATERIALIZED") else "full")
            return execute(cursor, query, *args, **kwargs)

        patch.setattr(psycopg.Cursor, "execute", observe_settlement)
        if failure == "after_commit":
            patch.setattr(repository, "_writer_prefix_digest", lambda _prefix: b"\x00" * 32)
        if failure in {"clock_compact", "clock_full"}:
            from application_state.errors import ApplicationStateIntegrityError

            patch.setattr(service, "unit_of_work", write_fault)
            if failure == "clock_full":
                patch.setattr(repository, "_writer_prefix_digest", lambda _prefix: None)
            with pytest.raises(ApplicationStateIntegrityError, match="writer settlement changed"):
                session.execute(PlanSessionCommand.WRITER, **fields)
            assert statement_modes == [failure.removeprefix("clock_")]
        elif failure:
            patch.setattr(service, "unit_of_work", write_fault)
            if failure == "extra_suffix":
                with pytest.raises(psycopg.errors.CheckViolation, match="not contiguous"):
                    session.execute(PlanSessionCommand.WRITER, **fields)
            else:
                with pytest.raises(RuntimeError, match=failure):
                    session.execute(PlanSessionCommand.WRITER, **fields)
        else:
            def unexpected_reopen(*args, **kwargs):
                pytest.fail("Writer settlement decoded the Turn again")

            def unexpected_full_binding(*args, **kwargs):
                pytest.fail("Writer authorization decoded the already guarded execution again")

            from application_state.agent_conversation import native_writer

            lock_image = repository._lock_plan_session_image
            compact_sizes = []

            def observe_compact_image(conn, world_id, turn_id, *, execution_digest=True):
                assert execution_digest
                image = lock_image(conn, world_id, turn_id, execution_digest=execution_digest)
                compact_sizes.append(len(dict(image[0])["graph_context_execution"]))
                return image

            patch.setattr(repository, "lock_turn", unexpected_reopen)
            patch.setattr(repository, "_lock_plan_session_image", observe_compact_image)
            patch.setattr(native_writer, "_validate_writer_binding", unexpected_full_binding)
            updated, fresh, record = session.execute(PlanSessionCommand.WRITER, **fields)
            assert fresh
            assert compact_sizes == [32, 32, 32]
    if failure is None:
        assert statement_modes == ["compact"]
    elif failure == "after_commit":
        assert statement_modes == ["compact", "full"]
    with pytest.raises(ApplicationStateConflictError, match="sealed"):
        session.execute(PlanSessionCommand.WRITER, **fields)
    reopened = AgentConversationService().inspect_turn(world_id=turn.world_id, turn_id=turn.turn_id)
    with psycopg.connect(application_state_dsn) as conn:
        checkpoint = conn.execute(
            "SELECT revision, attempt FROM agent.plan_execution_checkpoint WHERE turn_id=%s",
            (turn.turn_id,),
        ).fetchone()
    if failure in {"before_commit", "extra_suffix", "clock_compact", "clock_full"}:
        assert reopened == turn and snapshot(case) == before
        assert checkpoint == (turn.revision, turn.attempt)
    else:
        assert checkpoint is None
        assert reopened.graph_context_execution.events == [*turn.graph_context_execution.events, auth]
        if failure is None:
            assert reopened == updated
        case.turn = reopened
        open_rules(case)
        if failure is None:
            assert record == case.rules
        after = snapshot(case)
        assert not admit(case, raw, auth)
        assert snapshot(case) == after


@pytest.mark.parametrize("drift", [None, "after", "before"])
def test_compact_opening_outcome_acknowledges_the_final_locked_row(
    application_state_dsn, monkeypatch, drift,
):
    from application_state.agent_conversation import repository as repo
    from application_state.errors import ApplicationStateIntegrityError

    case = prepared_case(application_state_dsn,
                         acquired=sdk_case(application_state_dsn, native="current", readonly_session=True))
    turn = case.turn
    with psycopg.connect(application_state_dsn) as conn:
        if drift == "after":
            conn.execute("""
                CREATE FUNCTION pg_temp.perturb_outcome_ack() RETURNS trigger
                LANGUAGE plpgsql AS $$ BEGIN
                    IF pg_trigger_depth() = 1 THEN
                        UPDATE agent.turn SET updated_at=NEW.updated_at + interval '1 second'
                        WHERE turn_id=NEW.turn_id;
                    END IF;
                    RETURN NULL;
                END $$
                """)
            conn.execute("""
                CREATE TRIGGER perturb_outcome_ack AFTER UPDATE ON agent.turn
                FOR EACH ROW EXECUTE FUNCTION pg_temp.perturb_outcome_ack()
                """)
        if drift == "before":
            conn.execute("""
                CREATE FUNCTION pg_temp.perturb_receipt_encoding() RETURNS trigger
                LANGUAGE plpgsql AS $$ BEGIN
                    NEW.graph_context_receipt := jsonb_set(NEW.graph_context_receipt,
                        '{assembled_input,output_token_reserve}',
                        to_jsonb(((NEW.graph_context_receipt #>>
                            '{assembled_input,output_token_reserve}') || '.0')::numeric));
                    RETURN NEW;
                END $$
                """)
            conn.execute("""
                CREATE TRIGGER perturb_receipt_encoding BEFORE UPDATE ON agent.turn
                FOR EACH ROW EXECUTE FUNCTION pg_temp.perturb_receipt_encoding()
                """)
        locked = repo.lock_turn(conn, turn.world_id, turn.turn_id)
        assert locked == turn
        with monkeypatch.context() as patch:
            def repeated_decode(*args, **kwargs):
                pytest.fail("Compact acknowledgement decoded the Turn again")

            patch.setattr(repo, "_turn_from_row", repeated_decode)
            if drift:
                with pytest.raises(ApplicationStateIntegrityError, match="Plan outcome changed"):
                    repo.acknowledge_plan_opening_outcome(conn, locked, turn.graph_context_execution)
                conn.rollback()
            else:
                acknowledged = repo.acknowledge_plan_opening_outcome(conn, locked, turn.graph_context_execution)
                assert acknowledged.revision == locked.revision + 1
                assert repo.acknowledge_plan_opening_outcome(conn, locked, turn.graph_context_execution) is None
    reopened = AgentConversationService().inspect_turn(world_id=turn.world_id, turn_id=turn.turn_id)
    assert reopened == (turn if drift else acknowledged)
