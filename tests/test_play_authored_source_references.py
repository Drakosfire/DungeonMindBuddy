"""Play adopts actual Core human source reads without borrowing model grants."""

import json
from types import SimpleNamespace
from uuid import uuid4

import pytest

from application_state.agent_conversation import types as t
from application_state.agent_conversation.play_authored_sources import (
    PlayAuthoredSourceContextV1,
    capture_input,
    observe_source,
    model_frame,
)
from application_state.agent_conversation.play_graph_authority import (
    play_source_frame,
    play_graph_execution_policy_digest,
)
from application_state.agent_conversation.play_graph_context import (
    validate_play_graph_execution_binding,
    validate_play_graph_intent_receipt,
)
from apps.live_control_server.integrations.dungeonmind.native_corpus_source import (
    read_authored_source,
)
from tests.test_native_authored_source_references import selected, BODY
from tests.test_native_corpus_source_access import lane as native_source_lane  # noqa: F401
from tests.test_surface_native_writer import published_lane as published_lane  # noqa: F401
from tests.test_play_graph_context import fixture, seal_receipt
from tests.test_play_graph_authority import intent_wire


@pytest.fixture
def source_case(request):
    return request.getfixturevalue("native_source_lane")


def play_case(lane, kind="section"):
    core, ref, sections = selected(lane, kind=kind)
    ctx = PlayAuthoredSourceContextV1(
        authority=core.authority, references=t.AuthoredReferencesV2(references=(ref,))
    )
    receipt, execution, frame = fixture()
    a = core.authority
    sources = tuple(
        source.model_copy(
            update={
                "locator": source.locator.model_copy(
                    update={"world_id": a.managed_world_id}
                )
            }
        )
        for source in frame.sources
    )
    frame = play_source_frame(sources)
    wire = receipt.model_dump(mode="json", by_alias=True)
    wire["play_basis"]["world_id"] = a.managed_world_id
    wire["play_sources"] = frame.manifest.model_dump(mode="json", by_alias=True)
    wire["play_source_frame_sha256"] = t.canonical_sha256(frame)
    wire["graph_authority"].update(
        managed_world_id=a.managed_world_id,
        native_world_id=a.native_world_id,
        binding_version=a.binding_version,
        graph_revision=a.revision_id,
    )
    wire["authored_source_context"] = ctx.model_dump(mode="json", by_alias=True)
    receipt = seal_receipt(wire)
    policy = execution.policy.model_dump(mode="json", by_alias=True)
    policy["source_read_scope"].update(
        world_id=a.managed_world_id, graph_revision=a.revision_id
    )
    policy["authored_source_context"] = ctx.model_dump(mode="json", by_alias=True)
    policy = type(execution.policy).model_validate(policy)
    execution = t.PlayWorldGraphExecutionV1(
        context_receipt_sha256=receipt.context_receipt_sha256,
        execution_policy_sha256=play_graph_execution_policy_digest(
            receipt.context_receipt_sha256, policy
        ),
        policy=policy,
        events=[],
    )
    turn = SimpleNamespace(
        graph_context_receipt=receipt,
        graph_context_execution=execution,
        turn_id=uuid4(),
        conversation_id=uuid4(),
        attempt=1,
        submitted_intent_fingerprint_v2="a" * 64,
        idempotency_key=uuid4(),
        user_text="What does the selected episode describe?",
        source_frame=frame,
    )
    return turn, core, ref, sections


def append(turn, event):
    execution = turn.graph_context_execution
    turn.graph_context_execution = type(execution).model_validate_json(
        json.dumps(
            execution.model_dump(mode="json", by_alias=True)
            | {
                "events": [
                    e.model_dump(mode="json", by_alias=True)
                    for e in [*execution.events, event]
                ]
            }
        )
    )
    validate_play_graph_execution_binding(
        turn.graph_context_receipt, turn.graph_context_execution
    )


@pytest.mark.parametrize("kind", ["section", "full_document"])
def test_play_captures_and_reads_exact_core_source_before_any_provider(
    source_case, kind
):
    turn, core, ref, sections = play_case(source_case, kind)
    append(turn, capture_input(turn, event_id=uuid4()))
    calls = []

    def opening(actual):
        calls.append(actual)
        return read_authored_source(core, actual)

    event = observe_source(
        turn, event_id=uuid4(), reference_index=0, materialize=opening
    )
    append(turn, event)
    assert calls == [ref]
    assert not any(
        isinstance(e, t.ProviderAttemptAuthorizedEventV1)
        for e in turn.graph_context_execution.events
    )
    expected = (
        BODY
        if kind == "full_document"
        else BODY[sections[1].char_start : sections[1].char_end]
    )
    (row,) = model_frame(turn.graph_context_execution)["excerpts"]
    assert row["text"] == expected and row["excerpt_handle"] == "r0"
    assert row["extent_kind"] == (
        "full_document" if kind == "full_document" else "section"
    )
    assert (
        turn.graph_context_receipt.play_sources.entries
    )  # Original Run frame retained.


def test_play_source_capture_requires_exact_original_intent(source_case):
    turn, _, ref, _ = play_case(source_case)
    wire = intent_wire()
    wire["world_id"] = wire["graph_request"]["world_id"] = ref.managed_world_id
    wire["authored_references"] = t.AuthoredReferencesV2(references=(ref,)).model_dump(
        mode="json", by_alias=True
    )
    intent = t.PlayGraphIntentV1.model_validate(wire)
    validate_play_graph_intent_receipt(intent, turn.graph_context_receipt)
    with pytest.raises(ValueError, match="references differ"):
        validate_play_graph_intent_receipt(
            intent.model_copy(update={"authored_references": None}),
            turn.graph_context_receipt,
        )


@pytest.mark.parametrize("change", ["capture", "index", "world", "extent", "repeat"])
def test_play_source_events_cannot_change_or_repeat_the_human_selection(
    source_case, change
):
    turn, core, _, _ = play_case(source_case)
    append(turn, capture_input(turn, event_id=uuid4()))
    event = observe_source(
        turn,
        event_id=uuid4(),
        reference_index=0,
        materialize=lambda ref: read_authored_source(core, ref),
    )
    if change == "capture":
        event = event.model_copy(update={"capture_event_id": uuid4()})
    if change == "index":
        event = event.model_copy(update={"reference_index": 1})
    if change == "world":
        event = event.model_copy(
            update={
                "catalog": event.catalog.model_copy(
                    update={
                        "authority": event.catalog.authority.model_copy(
                            update={"managed_world_id": "foreign"}
                        )
                    }
                )
            }
        )
    if change == "extent":
        event = event.model_copy(
            update={
                "excerpt": event.excerpt.model_copy(
                    update={"section": event.catalog.sections[0]}
                )
            }
        )
    if change == "repeat":
        append(turn, event)
        event = event.model_copy(update={"event_id": uuid4(), "sequence": 2})
    with pytest.raises(ValueError):
        append(turn, event)


def test_unreferenced_play_cannot_admit_a_human_read_event(source_case):
    turn, _, _, _ = play_case(source_case)
    event = capture_input(turn, event_id=uuid4())
    _, execution, _ = fixture()
    with pytest.raises(ValueError, match="frozen source capability"):
        type(execution).model_validate(
            execution.model_dump(mode="python", by_alias=True) | {"events": [event]}
        )


def prepared_reference_request(lane, mutate=None):
    from hashlib import sha256
    from application_state.agent_conversation.play_session_input import pack
    from application_state.agent_conversation.play_graph_input import NativePlayInputV6
    from application_state.agent_conversation.surface_evidence_answer import (
        BODY_POLICY,
        BODY_INSTRUCTIONS,
    )
    from tests.test_play_graph_authority import native_provider

    turn, core, _, _ = play_case(lane)
    append(turn, capture_input(turn, event_id=uuid4()))
    append(
        turn,
        observe_source(
            turn,
            event_id=uuid4(),
            reference_index=0,
            materialize=lambda ref: read_authored_source(core, ref),
        ),
    )
    frame, sessions = pack(turn.source_frame, str(turn.idempotency_key), [])
    carrier = NativePlayInputV6(
        submission_id=turn.idempotency_key,
        message=turn.user_text,
        source_frame=frame,
        session_evidence=sessions,
        native_body_evidence=model_frame(turn.graph_context_execution),
        answer_policy=BODY_POLICY,
        answer_instructions=BODY_INSTRUCTIONS,
    )
    body = {
        "model": "synthetic",
        "messages": [
            {"role": "user", "content": carrier.model_dump_json(by_alias=True)}
        ],
    }
    if mutate:
        mutate(body)
    raw = json.dumps(body, ensure_ascii=False, separators=(",", ":"))
    auth = native_provider(3).model_copy(
        update={
            "envelope_sha256": sha256(raw.encode()).hexdigest(),
            "api_mode": "chat_completions",
        }
    )
    return turn, auth, raw


def test_play_reference_inclusion_binds_exact_actual_producer_bytes(source_case):
    from application_state.agent_conversation.play_authored_sources import prove_input
    from application_state.agent_conversation.native_corpus import body_frame

    turn, auth, raw = prepared_reference_request(source_case)
    proof = prove_input(turn, auth, raw, sequence=auth.sequence + 1, event_id=uuid4())
    assert proof.provider_attempt_id == auth.provider_attempt_id
    assert proof.envelope_sha256 == auth.envelope_sha256
    assert proof.read_event_ids == (turn.graph_context_execution.events[1].event_id,)
    assert proof.frame_sha256 == t.canonical_sha256(
        body_frame((turn.graph_context_execution.events[1],))
    )


@pytest.mark.parametrize(
    "change",
    [
        "text",
        "extent",
        "missing",
        "submission",
        "message",
        "model",
        "role",
        "duplicate",
    ],
)
def test_play_reference_input_rejects_resealed_substitution(source_case, change):
    from application_state.agent_conversation.play_authored_sources import prove_input

    def mutate(body):
        message = body["messages"][0]
        carrier = json.loads(message["content"])
        if change == "text":
            carrier["native_body_evidence"]["excerpts"][0]["text"] = (
                "Unadmitted different passage"
            )
        if change == "extent":
            carrier["native_body_evidence"]["excerpts"][0]["extent_kind"] = (
                "full_document"
            )
        if change == "missing":
            carrier["native_body_evidence"] = None
        if change == "submission":
            carrier["submission_id"] = str(uuid4())
        if change == "message":
            carrier["message"] = "A different question"
        if change == "model":
            body["model"] = "different-model"
        if change == "role":
            message["role"] = "assistant"
        message["content"] = json.dumps(carrier)
        if change == "duplicate":
            body["messages"].append(dict(message))

    turn, auth, raw = prepared_reference_request(source_case, mutate)
    with pytest.raises(ValueError):
        prove_input(turn, auth, raw, sequence=auth.sequence + 1, event_id=uuid4())


def accepted_play_source_case(source_case, *, token_ceilings=True, provider_capacity=None):
    """Actual Core read and APP Run acceptance; no model or provider is invoked."""
    from hashlib import sha256
    from application_state.agent_conversation import AgentConversationService
    from application_state.agent_conversation.play_session_input import pack
    from application_state.agent_conversation.play_graph_input import NativePlayInputV6
    from application_state.agent_conversation.surface_evidence_answer import (
        BODY_POLICY,
        BODY_INSTRUCTIONS,
    )
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import (
        prepare_native_source_context,
    )
    from apps.live_control_server.services.native_play_graph_owner import (
        prepare_authored_sources,
    )
    from tests.application_state.test_native_play_graph_postgres import make_submission
    from tests.test_play_graph_records import provenance
    from tests.test_native_corpus_source_access import GM
    from tests.test_play_graph_authority import native_provider

    service, sub, frame = make_submission()
    _, origin, _ = selected(source_case)
    binding = SimpleNamespace(
        managed_world_id=sub.world_id,
        native_world_id="world:test",
        binding_version=1,
        provisioning_id=source_case.bound.provisioning_id,
    )
    core = prepare_native_source_context(
        managed_world_id=sub.world_id,
        principal=GM,
        repository=source_case.repo,
        resolve_identity=lambda _: binding,
    )
    ref = origin.model_copy(update={"managed_world_id": sub.world_id})
    refs = t.AuthoredReferencesV2(references=(ref,))
    request = SimpleNamespace(
        authored_references=refs,
        surface=SimpleNamespace(surface_id="play"),
        owner_scope=SimpleNamespace(world_id=sub.world_id),
    )
    prepared = prepare_authored_sources(request, GM, prepared=core)
    packed, sessions = pack(frame, str(sub.idempotency_key), [])
    carrier = NativePlayInputV6(
        submission_id=sub.idempotency_key,
        message=sub.user_text,
        source_frame=packed,
        session_evidence=sessions,
        native_body_evidence=prepared.model_frame(),
        answer_policy=BODY_POLICY,
        answer_instructions=BODY_INSTRUCTIONS,
    )
    raw = json.dumps(
        {
            "model": "synthetic",
            "messages": [
                {"role": "user", "content": carrier.model_dump_json(by_alias=True)}
            ],
            "tools": [],
        },
        ensure_ascii=False,
    )
    wire = sub.graph_context_receipt.model_dump(mode="json", by_alias=True)
    wire["graph_authority"].update(
        native_world_id="world:test", graph_revision=core.authority.revision_id
    )
    wire["assembled_input"]["assembled_input_sha256"] = sha256(raw.encode()).hexdigest()
    wire["authored_source_context"] = prepared.context.model_dump(
        mode="json", by_alias=True
    )
    provider_capacity = not token_ceilings if provider_capacity is None else provider_capacity
    if provider_capacity:
        wire['assembled_input'].update(context_window_limit=None,output_token_reserve=0)
    receipt = seal_receipt(wire)
    policy = sub.graph_context_execution.policy.model_dump(mode="json", by_alias=True)
    policy["source_read_scope"]["graph_revision"] = core.authority.revision_id
    policy["authored_source_context"] = wire["authored_source_context"]
    if not token_ceilings:
        policy.update(max_total_provider_input_tokens=None,max_total_provider_output_tokens=None)
    policy = t.NativePlayGraphPolicyV1.model_validate(policy)
    execution = t.PlayWorldGraphExecutionV1(
        context_receipt_sha256=receipt.context_receipt_sha256,
        execution_policy_sha256=play_graph_execution_policy_digest(
            receipt.context_receipt_sha256, policy
        ),
        policy=policy,
        events=[],
    )
    intent = sub.submitted_intent_v2.model_copy(update={"authored_references": refs})
    sub = sub.model_copy(
        update={
            "submitted_intent_v2": intent,
            "graph_context_receipt": receipt,
            "graph_context_execution": execution,
            "provenance": provenance(receipt),
        }
    )
    turn = service.accept_turn(sub)
    turn = service.claim_turn(
        sub.world_id, sub.conversation_id, turn.turn_id, expected_revision=turn.revision
    ).turn
    turn, _ = service.capture_native_authored_references(
        sub.world_id,
        sub.conversation_id,
        turn.turn_id,
        expected_revision=turn.revision,
        expected_attempt=turn.attempt,
        event_id=uuid4(),
    )
    (row,) = prepared.reads
    turn, _ = service.observe_native_authored_source(
        sub.world_id,
        sub.conversation_id,
        turn.turn_id,
        expected_revision=turn.revision,
        expected_attempt=turn.attempt,
        event_id=uuid4(),
        reference_index=0,
        materialize=lambda _: (row.catalog, row.excerpt),
    )
    assert model_frame(turn.graph_context_execution) == prepared.model_frame()
    auth = native_provider(len(turn.graph_context_execution.events) + 1).model_copy(
        update={
            "envelope_sha256": sha256(raw.encode()).hexdigest(),
            "api_mode": "chat_completions",
        }
    )
    if provider_capacity:
        auth=auth.model_copy(update={'output_token_reserve':0})
    assert (
        AgentConversationService().inspect_turn(
            world_id=sub.world_id, turn_id=turn.turn_id
        )
        == turn
    )
    return service, sub, turn, auth, raw


def test_play_reference_reads_and_actual_input_commit_at_the_app_owner(source_case):
    service, sub, turn, auth, raw = accepted_play_source_case(source_case)
    updated, fresh = service.authorize_native_play_provider(
        sub.world_id,
        sub.conversation_id,
        turn.turn_id,
        expected_revision=turn.revision,
        expected_attempt=turn.attempt,
        provider_attempt_event=auth,
        prepared_request_json=raw,
    )
    assert fresh
    assert [e.kind for e in updated.graph_context_execution.events] == [
        "build_authored_references_captured_v1",
        "native_authored_source_read_v1",
        "play_source_provider_inclusion_v1",
        "provider_attempt_authorized_v3",
        "native_body_provider_included_v1",
    ]
    assert service.inspect_turn(world_id=sub.world_id, turn_id=turn.turn_id) == updated
    replay, fresh = service.authorize_native_play_provider(
        sub.world_id,
        sub.conversation_id,
        turn.turn_id,
        expected_revision=updated.revision,
        expected_attempt=updated.attempt,
        provider_attempt_event=auth,
        prepared_request_json=raw,
    )
    assert not fresh and replay == updated


def test_later_play_provider_cannot_reseal_different_selected_source_bytes(source_case):
    from hashlib import sha256
    from application_state.errors import ApplicationStateValidationError
    from tests.test_play_graph_authority import native_provider

    service, sub, turn, auth, raw = accepted_play_source_case(source_case)
    turn, _ = service.authorize_native_play_provider(
        sub.world_id,
        sub.conversation_id,
        turn.turn_id,
        expected_revision=turn.revision,
        expected_attempt=turn.attempt,
        provider_attempt_event=auth,
        prepared_request_json=raw,
    )
    for value in ("sdk_entered", "response_received"):
        turn, _ = service.record_provider_outcome(
            sub.world_id,
            sub.conversation_id,
            turn.turn_id,
            expected_revision=turn.revision,
            expected_attempt=turn.attempt,
            outcome=t.ProviderOutcomeEventV1(
                kind="provider_outcome",
                event_id=uuid4(),
                sequence=len(turn.graph_context_execution.events),
                provider_attempt_id=auth.provider_attempt_id,
                outcome=value,
            ),
        )
    body = json.loads(raw)
    carrier = json.loads(body["messages"][0]["content"])
    carrier["native_body_evidence"]["excerpts"][0]["text"] = (
        "Unadmitted replacement text."
    )
    body["messages"][0]["content"] = json.dumps(carrier)
    changed = json.dumps(body)
    auth = native_provider(len(turn.graph_context_execution.events) + 1).model_copy(
        update={
            "envelope_sha256": sha256(changed.encode()).hexdigest(),
            "api_mode": "chat_completions",
        }
    )
    with pytest.raises(
        ApplicationStateValidationError, match="selected sources changed"
    ):
        service.authorize_native_play_provider(
            sub.world_id,
            sub.conversation_id,
            turn.turn_id,
            expected_revision=turn.revision,
            expected_attempt=turn.attempt,
            provider_attempt_event=auth,
            prepared_request_json=changed,
        )
    assert service.inspect_turn(world_id=sub.world_id, turn_id=turn.turn_id) == turn


@pytest.mark.parametrize(
    "change",
    [
        "receipt_only",
        "policy_only",
        "extra_context_key",
        "world",
        "revision",
        "binding",
        "object",
        "unknown_event",
        "extra_policy_key",
    ],
)
@pytest.mark.parametrize("token_ceilings", [True, False])
def test_play_source_storage_rejects_malformed_or_foreign_context(
    source_case, application_state_dsn, change, token_ceilings
):
    import psycopg
    from psycopg.types.json import Jsonb

    _, _, turn, _, _ = accepted_play_source_case(source_case,token_ceilings=token_ceilings)
    receipt = turn.graph_context_receipt.model_dump(mode="json", by_alias=True)
    execution = turn.graph_context_execution.model_dump(mode="json", by_alias=True)
    ctx = receipt["authored_source_context"]
    if change == "receipt_only":
        del execution["policy"]["authored_source_context"]
    elif change == "policy_only":
        del receipt["authored_source_context"]
    elif change == "extra_context_key":
        ctx["unowned"] = True
    elif change in ("world", "revision", "binding"):
        key, value = {
            "world": ("managed_world_id", "foreign"),
            "revision": ("revision_id", "other-revision"),
            "binding": ("binding_version", 999),
        }[change]
        ctx["authority"][key] = value
    elif change == "object":
        ctx["references"]["references"][0]["schema"] = "dmb_authored_graph_reference_v1"
    elif change == "unknown_event":
        execution["events"].append({"kind": "unowned_read"})
    elif change == "extra_policy_key":
        execution["policy"]["unowned"] = True
    if change not in ("receipt_only", "policy_only"):
        execution["policy"]["authored_source_context"] = ctx
    with psycopg.connect(application_state_dsn) as conn:
        with pytest.raises(psycopg.errors.CheckViolation):
            conn.execute(
                "UPDATE agent.turn SET graph_context_receipt=%s, graph_context_execution=%s WHERE turn_id=%s",
                (Jsonb(receipt), Jsonb(execution), turn.turn_id),
            )


@pytest.mark.parametrize("include_scene", [False, True])
def test_play_selected_source_normalizes_and_persists_inspectable_body_citation(
    source_case, application_state_dsn, include_scene
):
    import psycopg
    from psycopg.types.json import Jsonb
    from application_state.agent_conversation.play_authored_sources import (
        producing_bodies,
    )
    from application_state.agent_conversation.surface_evidence_answer import (
        BODY_POLICY,
        normalize,
        producing_authored,
        authored_block_index,
    )
    from apps.live_control_server.services.agent_turn_service import _BuildClaimEvidence

    service, sub, turn, auth, raw = accepted_play_source_case(source_case)
    turn, _ = service.authorize_native_play_provider(
        sub.world_id,
        sub.conversation_id,
        turn.turn_id,
        expected_revision=turn.revision,
        expected_attempt=turn.attempt,
        provider_attempt_event=auth,
        prepared_request_json=raw,
    )
    support = _BuildClaimEvidence(
        auth.provider_attempt_id,
        auth.envelope_sha256,
        turn.graph_context_receipt.context_receipt_sha256,
        turn.graph_context_receipt.graph_authority.graph_revision,
        (),
        current_policy=BODY_POLICY,
        authored=producing_authored(turn, auth, raw),
        body_excerpts=producing_bodies(turn, auth, raw),
    )
    for outcome in ("sdk_entered", "response_received"):
        turn, _ = service.record_provider_outcome(
            sub.world_id,
            sub.conversation_id,
            turn.turn_id,
            expected_revision=turn.revision,
            expected_attempt=turn.attempt,
            outcome=t.ProviderOutcomeEventV1(
                kind="provider_outcome",
                event_id=uuid4(),
                sequence=len(turn.graph_context_execution.events),
                provider_attempt_id=auth.provider_attempt_id,
                outcome=outcome,
            ),
        )
    candidate = dict(
        schema=BODY_POLICY,
        answer_segments=[
            dict(
                kind="native_body_claim",
                text="The selected source describes the sample.",
                excerpt_handles=["r0"],
            )
        ],
        limitations=[],
        requested_detail_gaps=[],
    )
    if include_scene:
        _, selectors = authored_block_index(support.authored, str(turn.idempotency_key))
        candidate["answer_segments"].append(
            dict(kind="authored_excerpt", selection_id=next(iter(selectors)))
        )
    completion, bindings, answer = normalize(
        candidate, turn, auth.provider_attempt_id, support
    )
    # Exercise the actual raw-output owner too, with the same SDK bytes and
    # producer. Rules remain unused; no alternative answer acceptance path.
    from hashlib import sha256
    from tests.test_rules_build_input import execution as rules_execution, append
    from application_state.agent_conversation.rules_authority_events import (
        RulesProviderAuthorizedV1,
        RulesProviderIncludedV1,
        RulesNativeProviderOutcomeV1,
    )
    from application_state.agent_conversation.native_rules_output import (
        NativeRulesOutputProofV1,
        normalize_unused_native_output,
    )

    rules = rules_execution()
    rules = rules.model_copy(
        update={
            "scope": rules.scope.model_copy(
                update={
                    "world_id": turn.world_id,
                    "conversation_id": turn.conversation_id,
                    "turn_id": turn.turn_id,
                    "product_attempt": turn.attempt,
                }
            )
        }
    )
    common = dict(
        execution_id=rules.scope.execution_id,
        provider_attempt_id=auth.provider_attempt_id,
        request_envelope_sha256=auth.envelope_sha256,
    )
    rules = append(
        rules,
        RulesProviderAuthorizedV1(
            kind="provider_authorized",
            event_id=uuid4(),
            sequence=len(rules.events),
            matched_outputs=(),
            declared_support_refs=(),
            **common,
        ),
    )
    rules = append(
        rules,
        RulesProviderIncludedV1(
            kind="provider_included",
            event_id=uuid4(),
            sequence=len(rules.events),
            matched_outputs=(),
            support_refs=(),
            **common,
        ),
    )
    output = json.dumps(candidate)
    capture = SimpleNamespace(
        authorization_id="host:play-source-test",
        api_request_id="api:play-source-test",
        provider=auth.provider,
        model=auth.model,
        api_mode=auth.api_mode,
        request_sha256=auth.envelope_sha256,
        status="answered",
        finish_reason="stop",
        text=output,
        text_sha256=sha256(output.encode()).hexdigest(),
        text_utf8_bytes=len(output.encode()),
        tool_calls=(),
    )
    rules = append(
        rules,
        RulesNativeProviderOutcomeV1.from_capture(
            capture, event_id=uuid4(), sequence=len(rules.events), **common
        ),
    )
    proof = NativeRulesOutputProofV1.from_capture(
        capture,
        prepared_request_json=raw,
        rules_execution_id=rules.scope.execution_id,
        producing_provider_attempt_id=auth.provider_attempt_id,
    )
    assert normalize_unused_native_output(turn, rules, proof) == (
        completion,
        bindings,
        answer,
    )
    (citation,) = completion.native_body_citations
    assert completion.surface_id == "play"
    assert citation.read_event_id == support.body_excerpts[0].read.event_id
    assert (
        citation.source_artifact_id
        == support.body_excerpts[0].read.catalog.source.artifact.source_artifact_id
    )
    assert not completion.native_source_citations and not completion.source_citations
    # SQL storage-shape check only; this deliberately does not claim to replace
    # APP's separate mandatory producing-output proof and Rules settlement owner.
    execution = turn.graph_context_execution
    binding = t.CompletionBindingEventV1(
        kind="completion_binding",
        event_id=uuid4(),
        sequence=len(execution.events),
        provider_attempt_id=auth.provider_attempt_id,
        completion_sha256=t.canonical_sha256(completion),
        claim_graph_event_ids=bindings,
    )
    execution = type(execution).model_validate_json(
        execution.model_copy(
            update={"events": [*execution.events, binding]}
        ).model_dump_json(by_alias=True)
    )
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute(
            "UPDATE agent.turn SET status='completed',assistant_text=%s,completed_at=clock_timestamp(),claim_expires_at=NULL,completion=%s,graph_context_execution=%s WHERE turn_id=%s",
            (
                answer,
                Jsonb(completion.model_dump(mode="json", by_alias=True)),
                Jsonb(execution.model_dump(mode="json", by_alias=True)),
                turn.turn_id,
            ),
        )
    reopened = service.inspect_turn(world_id=sub.world_id, turn_id=turn.turn_id)
    assert reopened.completion == completion
    from apps.live_control_server.services.agent_native_source_sections import (
        open_native_body_excerpt,
    )
    from apps.live_control_server.services.agent_source_passages import (
        SourcePassageOpenError,
    )
    from tests.test_native_corpus_source_access import GM

    identity = SimpleNamespace(
        managed_world_id=sub.world_id,
        native_world_id="world:test",
        binding_version=1,
        provisioning_id=source_case.bound.provisioning_id,
    )
    opened = open_native_body_excerpt(
        world_id=sub.world_id,
        turn_id=turn.turn_id,
        citation_index=0,
        principal=GM,
        service=service,
        repository=source_case.repo,
        resolve_identity=lambda _: identity,
    )
    assert (
        opened.citation == citation
        and opened.content == support.body_excerpts[0].read.excerpt.text
    )
    with pytest.raises(SourcePassageOpenError):
        open_native_body_excerpt(
            world_id=sub.world_id,
            turn_id=turn.turn_id,
            citation_index=0,
            principal=SimpleNamespace(role="player"),
            service=service,
            repository=source_case.repo,
            resolve_identity=lambda _: identity,
        )
    candidate["answer_segments"][0]["excerpt_handles"] = ["another-attempt"]
    with pytest.raises(ValueError, match="excerpt"):
        normalize(candidate, turn, auth.provider_attempt_id, support)


def test_play_reclaim_reuses_exact_persisted_source_prefix_without_new_capture(
    source_case,
):
    from apps.live_control_server.services.native_play_graph_owner import (
        prepare_authored_sources,
        acquire_authored_sources,
    )
    from tests.test_native_corpus_source_access import GM

    service, sub, turn, _, _ = accepted_play_source_case(source_case)
    request = SimpleNamespace(
        authored_references=sub.submitted_intent_v2.authored_references,
        surface=SimpleNamespace(surface_id="play"),
        owner_scope=SimpleNamespace(world_id=sub.world_id),
    )
    import psycopg
    from application_state.agent_conversation.service import _ready_dsn
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import (
        prepare_native_source_context,
    )

    with psycopg.connect(_ready_dsn()) as conn:
        conn.execute(
            "UPDATE agent.turn SET claim_expires_at=clock_timestamp()-interval '1 second' WHERE turn_id=%s",
            (turn.turn_id,),
        )
    turn = service.claim_turn(
        sub.world_id, sub.conversation_id, turn.turn_id, expected_revision=turn.revision
    ).turn
    assert turn.attempt == 2 and turn.graph_context_execution.events[0].attempt == 1
    identity = SimpleNamespace(
        managed_world_id=sub.world_id,
        native_world_id="world:test",
        binding_version=1,
        provisioning_id=source_case.bound.provisioning_id,
    )
    core = prepare_native_source_context(
        managed_world_id=sub.world_id,
        principal=GM,
        revision_id=turn.graph_context_receipt.authored_source_context.authority.revision_id,
        repository=source_case.repo,
        resolve_identity=lambda _: identity,
    )
    prepared = prepare_authored_sources(request, GM, existing_turn=turn, prepared=core)

    def append(*args, **kwargs):
        pytest.fail(
            "A fully captured retry must not append another source capture/read"
        )

    adapter = SimpleNamespace(
        work=SimpleNamespace(play_authored_sources=prepared),
        fence=SimpleNamespace(turn=turn, append=append),
        turn=None,
    )
    acquire_authored_sources(adapter)
    assert adapter.turn == turn
    assert service.inspect_turn(world_id=sub.world_id, turn_id=turn.turn_id) == turn
    from dataclasses import replace

    adapter.work.play_authored_sources = replace(prepared, reads=())
    with pytest.raises(ValueError, match="prefix"):
        acquire_authored_sources(adapter)


@pytest.mark.parametrize(
    "field,value",
    [
        ("turn_id", str(uuid4())),
        ("conversation_id", str(uuid4())),
        ("attempt", 9),
        ("submitted_intent_fingerprint", "f" * 64),
    ],
)
def test_play_source_capture_cannot_borrow_another_turn_or_attempt(
    source_case, field, value
):
    _, _, turn, _, _ = accepted_play_source_case(source_case)
    wire = turn.model_dump(mode="json", by_alias=True)
    wire["graph_context_execution"]["events"][0][field] = value
    with pytest.raises(ValueError, match="another request or attempt"):
        t.Turn.model_validate_json(json.dumps(wire))


@pytest.mark.parametrize('provider_capacity',[False,True])
def test_exact_selected_play_source_admits_no_aggregate_token_ceiling(source_case,provider_capacity):
    service,sub,turn,auth,raw=accepted_play_source_case(source_case,token_ceilings=False,provider_capacity=provider_capacity)
    updated,fresh=service.authorize_native_play_provider(sub.world_id,sub.conversation_id,turn.turn_id,
        expected_revision=turn.revision,expected_attempt=turn.attempt,
        provider_attempt_event=auth,prepared_request_json=raw)
    assert fresh and updated.graph_context_execution.policy.max_total_provider_input_tokens is None
    assert updated.graph_context_execution.policy.max_total_provider_output_tokens is None
    assert updated.graph_context_execution.policy.max_provider_attempts > 0


@pytest.mark.parametrize("mode",["work","selected","automatic","passage","memory","rules","graph","object","mixed","unknown","writer_failure","source_failure","preparation_failure","receipt_failure","forged_work","forged_choice","clarify","handoff","scene_edit"])
def test_shared_play_ordinary_factory_uses_jev_writer_and_replays_saved_run_answer(
    application_state_dsn,monkeypatch,tmp_path,source_case,mode,request,*,acquisition_timeout=False,
    two_passages=False,
):
    from apps.live_control_server.models.agent_turn import AgentTurnRequest
    from apps.live_control_server.routes import agent
    from apps.live_control_server.services import agent_turn_trace, plan_source_turn
    from apps.live_control_server.services.agent_turn_service import AgentTurnServiceError, execute_agent_turn
    from apps.live_control_server.services.play_jev_harness import PlayJevHarness
    from apps.live_control_server.services.hermes_session_store import HermesSessionPointerStore
    from application_state.agent_conversation import AgentConversationService
    from tests.application_state.test_native_play_graph_postgres import make_submission
    from tests.test_plan_jev_harness import Finish
    from tests.test_agent_turn_trace import (
        assert_app_base_reply_acceptance, assert_writer_completion_trace, assert_writer_post_app_authorization_trace,
    )
    from tests.test_plan_jev_dispatch import assert_controller_sdk_trace, assert_retrieval_driver_entry_trace
    import httpx2
    from tests.test_plan_jev_writer import WriterWire
    from application_state.agent_conversation.native_context import SurfaceNativeContextReceiptV1
    import httpx
    passage = mode == 'passage'
    graph_lane=request.getfixturevalue('published_lane') if mode in {'graph','object','mixed'} else None
    service,sub,_frame=make_submission(edition=True,world=graph_lane.world.world_id if graph_lane is not None else None)
    world=sub.world_id
    query_context=query_result=None
    if graph_lane is not None:
        from tests.test_native_plan_statements import query
        query_context,query_result=query(graph_lane,scope_mode='world')
    core=ref=None
    deferred_work = {
        "clarify": ("clarify_request", "Ask focused questions needed to resolve the current request"),
        "handoff": ("different_destination", "Explain the requested destination"),
        "scene_edit": ("play_edit", "Direct the user to the scene edit control"),
    }
    if mode in {'selected','automatic','source_failure'} or passage or mode in deferred_work:
        from apps.live_control_server.integrations.dungeonmind import native_corpus_source as native_owner
        from tests.test_native_corpus_source_access import GM
        old,ref,_sections=selected(source_case)
        if two_passages:
            from tests.test_native_corpus_source_access import admit

            admit(source_case, name='second-episode', body=(
                '# Opening\nA second field note.\n# Episode\nThe source-local episode ended by the gate.\n'))
        source_case.bound.managed_world_id=world
        core=native_owner.prepare_native_source_context(managed_world_id=world,principal=GM,
            repository=source_case.repo,resolve_identity=lambda _:source_case.bound)
        ref=ref.model_copy(update={'managed_world_id':world})
    if mode == 'graph':
        from apps.live_control_server.integrations.dungeonmind import native_corpus_source as native_owner
        from tests.test_native_corpus_source_access import GM

        core = native_owner.prepare_native_source_context(
            managed_world_id=world, principal=GM, repository=graph_lane.repo,
            resolve_identity=lambda _: SimpleNamespace(managed_world_id=world,
                native_world_id=world, binding_version=1, provisioning_id="synthetic-play"),
        )
        query_context, query_result = query(graph_lane, scope_mode='world', source_context=core)
    from application_state.agent_conversation.authored_graph_references import AuthoredGraphReferenceV1, AuthoredSourceReferenceV1
    references=()
    if mode in {'selected','source_failure'} or mode in deferred_work:
        references=(ref,)
    if mode in {'object','mixed'}:
        authority=query_result.authority
        object_ref=AuthoredGraphReferenceV1(managed_world_id=world,
            native_world_id=authority.native_world_id,binding_version=authority.binding_version,
            graph_revision=authority.revision_id,node_id=graph_lane.ids['B'],label='B')
        references=(object_ref,)
        if mode=='mixed':
            from apps.live_control_server.integrations.dungeonmind import native_corpus_source as native_owner
            from tests.test_native_corpus_source_access import GM
            core=native_owner.prepare_native_source_context(managed_world_id=world,principal=GM,
                repository=graph_lane.repo,resolve_identity=lambda _:SimpleNamespace(
                    managed_world_id=world,native_world_id=world,binding_version=1,provisioning_id="synthetic-play"))
            captured=native_owner.capture_native_sources(managed_world_id=world,principal=GM,prepared=core)
            member=captured.members[0]
            source_ref=AuthoredSourceReferenceV1(managed_world_id=world,native_world_id=world,
                binding_version=1,knowledge_revision=core.authority.revision_id,
                source_artifact_id=member.artifact.source_artifact_id,
                source_revision_id=member.revision.source_revision_id,evidence_ref_id=member.evidence_ref_id,
                content_sha256=member.revision.content_sha256,selection_kind='full_document',label='Selected source')
            # Source first verifies that object grants do not renumber source indexes.
            references=(source_ref,object_ref)
        query_context,query_result=query(graph_lane,scope_mode='world',source_context=core,
            authored_references=t.AuthoredReferencesV2(references=references))
    intent=sub.submitted_intent_v2
    if mode == 'work':
        intent = intent.model_copy(update={'message': (
            'Using only the saved current scene, quote its exact heading and say whether the broken wizard '
            'towers have remained sealed. Answer in chat only. Do not search elsewhere, move scenes, or edit anything.'
        )})
    if mode == 'automatic':
        intent = intent.model_copy(update={'message': (
            'Use the original Longmont C2 Session 3 recap to explain what the mages agreed about the storms. '
            'Quote the exact supporting sentence and cite it. Answer in chat only, without changing the scene.'
        )})
    if passage:
        intent = intent.model_copy(update={'message': 'Search the original sources for the source-local episode and quote the exact passage.'})
    if mode=='memory':
        from application_state.play.session_review import commit_review,ReviewCommand
        basis=sub.play_context_receipt
        commit_review(world_id=world,run_id=basis.run_id,command_id=str(uuid4()),request=ReviewCommand(
            action='end',expected_revision=0,expected_run_revision=basis.run_revision,
            expected_content_sha256=basis.content_sha256,final_thoughts='Players want more exploration next time.'))
    if mode in {'graph','object','mixed'}:intent=intent.model_copy(update={'message':query_result.question})
    if mode=='rules':
        intent=intent.model_copy(update={'message':'Can I end my move in an occupied space?'})
    if mode in deferred_work:
        intent = intent.model_copy(update={"message": {
            "clarify": "Can you do that now?",
            "handoff": "Revise the Corrupted Edge page in Build.",
            "scene_edit": "Revise the current scene to begin after sunset.",
        }[mode]})
    request=AgentTurnRequest.model_validate_json(json.dumps(dict(
        schema='dmb_agent_turn_request_v1',graph_selection=None,
        client_thread_id='shared-play-native',turn_id=str(uuid4()),message=intent.message,
        surface=dict(surface_id='play',instance_id=intent.surface_instance_id),
        owner_scope=dict(kind='world',world_id=world),client_work_state='saved_clean',
        primary_work=intent.primary_work.model_dump(mode='json'),
        graph_request=intent.graph_request.model_dump(mode='json'),
        play_target=intent.play_target.model_dump(mode='json'),
        **({'authored_references':t.AuthoredReferencesV2(references=references).model_dump(mode='json',by_alias=True)}
          if references else {}))))
    monkeypatch.setattr('apps.live_control_server.services.world_container_registry.get_world_container',
        lambda world_id:SimpleNamespace(world_id=world_id,name="Synthetic Play World"))
    monkeypatch.setattr(agent,'_managed_world_root',lambda:tmp_path)
    monkeypatch.setattr('apps.live_control_server.services.agent_graph_policy.resolve_agent_graph_openai_inference',
        lambda **_:('openai-api','gpt-6-luna','https://api.openai.com/v1'))
    source_preparations = []

    def prepare_source(world_id, *_args, **_kwargs):
        source_preparations.append(len(decisions.calls))
        if mode == 'preparation_failure':
            raise ValueError('Synthetic interruption after Play source preparation starts')
        return (core, core.authority) if core is not None else (None, t.NativeCorpusUnavailableV1(
            managed_world_id=world_id, failure_code='native_source_head_unavailable'))

    monkeypatch.setattr('apps.live_control_server.services.plan_source_turn.prepare', prepare_source)
    class Decisions(Finish):
        async def handle_async_request(self,request):
            if mode=='unknown':
                self.calls.append(request)
                raise httpx2.ReadTimeout('Synthetic ambiguous Play controller outcome',request=request)
            body=json.loads(request.content)
            opening=body["state"].get("surface")=="play"
            if acquisition_timeout and not opening:
                self.calls.append(request)
                raise httpx2.ReadTimeout('Synthetic ambiguous acquisition outcome', request=request)
            if not opening and mode not in {'automatic','rules','graph','passage'}:
                return await super().handle_async_request(request)
            self.calls.append(request)
            answers={}
            for name,question in body['questions'].items():
                include=name.startswith('candidate_') and body['state']['candidates'][int(name.split('_')[1])]['kind']==('public_rules_lookup' if mode=='rules' else 'Native Graph object; open its complete admitted statement and assertion support' if mode=='graph' else 'Explicit admitted full-source read; metadata choice, not evidence') and len(self.calls)==2
                if passage and name.startswith('candidate_'):
                    candidate = body['state']['candidates'][int(name.split('_')[1])]
                    include = (candidate['kind'].startswith('Source lexical navigation') if len(self.calls) == 2
                               else candidate['kind'] == 'Exact source section' and 'Episode' in candidate['label'])
                if opening:
                    choice = (deferred_work[mode][0] if mode in deferred_work else
                              'read_source' if mode in {'automatic','rules','graph','passage','preparation_failure'} else 'discuss')
                else:
                    if name == 'post_read_plan':
                        choice = 'finish_if_selected_reads_succeed'
                    else:
                        choice = 'finish_retrieval' if name == 'operation' else 'include' if include else 'exclude'
                answers[name]={'type':'choice','choice':choice,'confidence':1,
                    'probabilities':{key:float(key==choice) for key in question['criteria']}}
            return httpx2.Response(200,request=request,json={'model':'jev-1.14.0','answers':answers,
                'usage':{'input_tokens':31,'output_tokens':7}})
    decisions=Decisions()
    class Answer(WriterWire):
        async def handle_async_request(self,wire_request):
            body=json.loads(wire_request.content)
            frames=[json.loads(row['content']) for row in body['input'] if row['content'].startswith('{')]
            work=next(frame for frame in frames if 'current_play' in frame)
            evidence=next(frame for frame in frames if 'native_body_evidence' in frame)
            selected=next(row for source in work['current_play'] if source['source_kind']=='scene_note'
                for row in source['text_blocks'])
            answer_segments=[dict(kind='authored_excerpt',selection_id=selected['selection_id'])]
            if mode in {'selected','automatic','mixed','passage'}:
                excerpts=evidence['native_body_evidence']['excerpts']
                assert len(excerpts)==1
                answer_segments.append(dict(kind='native_body_claim',text=excerpts[0]['text'].strip(),
                    excerpt_handles=[excerpts[0]['excerpt_handle']]))
            if mode in {'graph','object','mixed'}:
                assertion=evidence['native_assertions']['assertions'][0]
                answer_segments.append(dict(kind='native_assertion_claim',text=str(assertion['assertion']['value']),
                    assertion_handles=[assertion['assertion_handle']]))
            if mode=='memory':
                source=next(source for packet in work['session_evidence'] for source in packet['sources']
                    if source['kind']=='closing_reflections')
                answer_segments.append(dict(kind='session_summary',text='Players want more exploration next time.',
                    selection_ids=[block['selection_id'] for block in source['text_blocks']]))
            output=dict(schema=evidence.get('answer_policy','dmb_surface_evidence_answer_v8'),
                answer_segments=answer_segments,limitations=[],requested_detail_gaps=[])
            if mode=='rules':
                rule=next(frame for frame in frames if 'ruleset' in frame)['supports'][0]
                output=dict(kind='rules_answer',base_output=output,
                    rules_segments=[dict(kind='rules_claim',text=rule['excerpt_text'],support_ids=[rule['support_id']])],
                    ordered_refs=[dict(domain='base',segment_index=None),dict(domain='rules',segment_index=0)])
            self.text=json.dumps(output)
            return await super().handle_async_request(wire_request)
    wire=Answer(None,'',status='incomplete' if mode=='writer_failure' else 'completed')
    class Harness(PlayJevHarness):
        def execute(self,adapter,**kwargs):
            wire.adapter=adapter
            return super().execute(adapter,**kwargs)
    harness=Harness(decision_transport=decisions,writer_transport=wire,
        decision_api_key='synthetic-not-secret',writer_api_key='synthetic-not-secret')
    monkeypatch.setattr('apps.live_control_server.services.play_jev_harness.default_play_jev_runtime',lambda:harness)
    graph_queries = []

    def resolve_graph_query(request, *_args):
        graph_queries.append(request)
        return (query_context,query_result) if graph_lane is not None else (None,t.NativePlanQueryUnavailableV1(
            managed_world_id=world,reason='native_graph_head_unavailable'))

    kwargs=dict(root=tmp_path,pointer_store=HermesSessionPointerStore(tmp_path/'pointers'),
        owner_resolver=lambda _:{'kind':'world','id':world,'name':'Synthetic Play World'},
        work_resolver=agent._work_resolver,conversation_service=service,native_principal=SimpleNamespace(role='gm'),
        native_graph_query_resolver=resolve_graph_query,
        graph_resolver=lambda *_args:pytest.fail('No classic Graph fallback'),
        plan_graph_resolver=lambda *_args:pytest.fail('No legacy Play Graph bootstrap'))
    logs = []
    if mode in {'work', 'automatic', 'rules', 'graph', 'passage', 'receipt_failure'}:
        monkeypatch.setattr(agent_turn_trace, 'emit_baseline_trace_log',
            lambda payload: logs.append(agent_turn_trace.retained_trace_payload(payload)))
    if mode == 'receipt_failure':
        from unittest.mock import Mock

        failure = ValueError('synthetic Play admission receipt failure')
        freeze_play = Mock(side_effect=failure)
        monkeypatch.setattr(plan_source_turn, 'freeze_play', freeze_play)
        with pytest.raises(AgentTurnServiceError) as raised:
            execute_agent_turn(request, **kwargs)
        assert raised.value.code == 'play_jev_delivery_failure'
        freeze_play.assert_called_once()
        assert not decisions.calls and not wire.calls
        logged, = logs
        admission, = [row for row in logged['retrieval_work']
                      if row['operation'] == 'turn_admission_receipt_preparation']
        assert logged['status'] == 'error' and admission['failed']
        assert 0 <= admission['start_offset_ms'] <= admission['end_offset_ms']
        assert not logged.get('jev_transport')
        return
    if mode=='source_failure':
        def missing(*_args, **_kwargs):raise ValueError('The exact selected source is unavailable')
        monkeypatch.setattr('apps.live_control_server.services.native_authored_references.read_authored_source',missing)
    if mode=='forged_work':
        original=plan_source_turn.play_work_proof
        def forged(*args):
            proof=original(*args)
            frames=[t.PlaySourcePayloadV1.model_validate_json(json.dumps(source)) for source in proof['source_frame']['sources']]
            frames=[source.model_copy(update={'text':source.text+' Invented Run text.'})
                if source.source_kind=='current_moment' else source for source in frames]
            proof['source_frame']=play_source_frame(tuple(frames)).model_dump(mode='json',by_alias=True)
            return proof
        monkeypatch.setattr(plan_source_turn,'play_work_proof',forged)
    if mode == "forged_choice":
        from application_state.agent_conversation import native_retrieval

        original = native_retrieval.verify_selection

        def verify_forged_choice(turn, event, proof, trace):
            if type(event) is native_retrieval.NativePlayIntentSelectedV1:
                event = event.model_copy(update={"requested_work": "different_destination"})
            return original(turn, event, proof, trace)

        monkeypatch.setattr(native_retrieval, "verify_selection", verify_forged_choice)
    if (acquisition_timeout
            or mode in {'unknown','writer_failure','source_failure','preparation_failure','forged_work','forged_choice'}):
        with pytest.raises(AgentTurnServiceError):execute_agent_turn(request,**kwargs)
        kept=service.list_turns(world,wire.adapter.fence.turn.conversation_id)[-1]
        assert kept.status in {'interrupted','failed'} and kept.completion is None
        assert len(decisions.calls)==(2 if acquisition_timeout else 0 if mode == 'forged_work' else 1)
        assert len(wire.calls)==(1 if mode=='writer_failure' else 0)
        if mode=='unknown':assert any(getattr(e,'outcome',None)=='outcome_unknown' for e in kept.graph_context_execution.events)
        if acquisition_timeout:
            from application_state.agent_conversation.native_retrieval import NativeRetrievalAuthorizedV1

            authorization, = [event for event in kept.graph_context_execution.events
                              if type(event) is NativeRetrievalAuthorizedV1 and not event.play_intent_opening]
            assert [event.outcome for event in kept.graph_context_execution.events
                    if type(event) is t.ProviderOutcomeEventV1
                    and event.provider_attempt_id == authorization.provider_attempt_id] == [
                        'sdk_entered', 'outcome_unknown',
                    ]
            [logged] = [log for log in logs if log.get('jev_transport')]
            outcomes = [row for row in logged['app_storage'] if row['operation'] == 'record_provider_outcome']
            assert len(outcomes) == 4
            assert all('turn_decode_validation' not in row['metrics']
                       and row['metrics']['commit']['count'] == 1 for row in outcomes[2:])
        if mode == "forged_choice":
            assert not any(e.kind == "native_play_intent_selected_v1"
                           for e in kept.graph_context_execution.events)
        trace=service.list_context_trace_attempts(world_id=world,turn_id=kept.turn_id)[-1]
        assert trace.capture_status!='recording'
        before=(len(decisions.calls),len(wire.calls))
        with pytest.raises(AgentTurnServiceError):execute_agent_turn(request,**kwargs)
        assert before==(len(decisions.calls),len(wire.calls))
        if mode == 'preparation_failure':
            kinds = [event.kind for event in kept.graph_context_execution.events]
            assert kinds.count('native_play_source_started_v1') == 1
            assert 'native_play_source_settled_v1' not in kinds
            assert source_preparations == [1]
        return
    from application_state.agent_conversation import repository

    appended = []
    append = repository._append_plan_session_events

    def record_append(conn, **fields):
        image = append(conn, **fields)
        if image is not None:
            assert dict(image.storage[0])["graph_context_execution"] == dict(fields["before"][0])["graph_context_execution"]
            appended.extend(event.kind for event in fields["execution"].events[fields["prior_count"]:])
        return image

    monkeypatch.setattr(repository, "_append_plan_session_events", record_append)
    response=execute_agent_turn(request,**kwargs)
    if mode == 'graph':
        [logged] = [log for log in logs if log.get('jev_transport')]
        assert_app_base_reply_acceptance(logged)
        scopes = [s for s in logged['spans'] if s['name'] == 'native_selected_graph_materialization']
        assert any(s['attributes']['selected_graph_record_family'] == 'assertion' for s in scopes)
        assert any(s['name'] == 'native_graph_assertion_lookup' and s['attributes']['count'] == 1
                   for s in logged['spans'])
        graph_operations = {'authorize_native_read', 'observe_native_read'}
        app = [row for row in logged['app_storage'] if row['operation'] in graph_operations]
        assert {row['operation'] for row in app} == graph_operations
        assert all(row['metrics']['native_graph_event']['count'] == 1
                   and 'native_graph_access' not in row['metrics'] for row in app)
        assert all('turn_decode_validation' not in row['metrics']
                   and row['metrics']['commit']['count'] == 1 for row in app)
        pre_grant = [row for row in logged['retrieval_work'] if row['operation'].startswith('native_graph_read_')
                     and row['end_offset_ms'] <= app[0]['start_offset_ms']]
        assert [row['operation'] for row in pre_grant] == [
            'native_graph_read_state', 'native_graph_read_catalog', 'native_graph_read_record_ids',
            'native_graph_read_grant_binding',
        ]
        assert all(not row['failed'] for row in pre_grant)
        selection = max((row for row in logged['app_storage']
                         if row['operation'] == 'record_plan_jev_retrieval_selection'
                         and row['end_offset_ms'] <= app[0]['start_offset_ms']),
                        key=lambda row: row['end_offset_ms'])
        tail = [row for row in logged['retrieval_work']
                if row['operation'] in {'controller_usage_capture', 'controller_owned_client_close'}
                and selection['end_offset_ms'] <= row['start_offset_ms']
                and row['end_offset_ms'] <= app[0]['start_offset_ms']]
        assert [row['operation'] for row in tail] == ['controller_usage_capture']
        assert not tail[0]['failed']
        work = logged['retrieval_work']
        last_application = max(row['end_offset_ms'] for row in work if row['operation'] == 'retrieval_selection_apply')
        [close] = [row for row in work if row['operation'] == 'retrieval_client_close']
        [proof] = [row for row in work if row['operation'] == 'retrieval_proof_preparation']
        [packet] = [row for row in work if row['operation'] == 'writer_packet_composition']
        assert last_application <= close['start_offset_ms'] <= close['end_offset_ms'] <= proof['start_offset_ms']
        assert proof['end_offset_ms'] <= packet['start_offset_ms']
        assert not (close['failed'] or proof['failed'])
    if mode == 'work':
        [logged] = [log for log in logs if log.get('jev_transport')]
        assert not any(row['operation'].startswith('native_graph_read_') for row in logged['retrieval_work'])
    if mode in {'work', 'automatic', 'rules'}:
        [logged] = [log for log in logs if log.get('jev_transport')]
        [client_setup] = [row['attributes'] for row in logged['spans']
                          if row['name'] == 'jev_client_setup' and row['status'] == 'ok']
        assert round(client_setup['end_offset_ms'], 1) <= logged['jev_transport'][0]['dispatch_offset_ms']
        assert_controller_sdk_trace(logged['retrieval_work'])
        assert_writer_completion_trace(logged)
        assert_retrieval_driver_entry_trace(logged['retrieval_work'], next_operation='writer_packet_composition')
    if mode in {'work', 'automatic'}:
        admission, = [row for row in logged['retrieval_work']
                      if row['operation'] == 'turn_admission_receipt_preparation']
        acceptance, = [row for row in logged['app_storage'] if row['operation'] == 'durable_turn_accept']
        assert 'turn_decode_validation' not in acceptance['metrics']
        assert acceptance['metrics']['turn_admission_acknowledgement']['count'] == 1
        claim, = [row for row in logged['app_storage'] if row['operation'] == 'durable_turn_claim']
        assert claim['metrics']['turn_decode_validation']['count'] == 1
        assert not admission['failed']
        assert 0 <= admission['start_offset_ms'] <= admission['end_offset_ms'] <= acceptance['start_offset_ms']
        assert acceptance['end_offset_ms'] <= logged['jev_transport'][0]['dispatch_offset_ms']
        segments = {row['operation']: row for row in logged['retrieval_work']}
        packet = segments['writer_packet_composition']
        sdk = segments['writer_sdk_preparation']
        pre_app = segments['writer_pre_app_authorization']
        writer_app, = [row for row in logged['app_storage'] if row['operation'] == 'authorize_native_writer']
        assert not any(row['failed'] for row in (packet, sdk, pre_app, writer_app))
        assert packet['end_offset_ms'] <= sdk['start_offset_ms'] <= sdk['end_offset_ms'] <= pre_app['start_offset_ms']
        # Host work and writer marks retain tenths of a millisecond.
        assert pre_app['end_offset_ms'] <= round(writer_app['start_offset_ms'], 1)
        assert round(writer_app['end_offset_ms'], 1) <= logged['writer_timing']['ready_offset_ms']
        assert_writer_post_app_authorization_trace(logged)
    assert response.answer.status=='ok'  and response.answer.text.startswith('Saved native note 🦉.')
    delivered=response.rules_context.base_context if mode=='rules' else response.play_context
    assert type(delivered.receipt) is SurfaceNativeContextReceiptV1
    assert delivered.delivery_replay is False
    expected_decisions = 3 if mode in {'rules', 'passage'} else 2 if mode in {'automatic', 'graph'} else 1
    assert len(decisions.calls) == expected_decisions
    assert len(wire.calls) == 1
    if mode in {'work', 'automatic'}:
        authorizations = [row for row in logged['app_storage']
                          if row['operation'] == 'authorize_plan_jev_provider']
        assert len(authorizations) == expected_decisions
        assert [row['metrics'].get('turn_decode_validation', {}).get('count', 0)
                for row in authorizations] == ([1, 0] if mode == 'automatic' else [1])
        assert all(row['metrics']['commit']['count'] == 1 for row in authorizations)
        preparations = [row['metrics'] for row in logged['app_storage']
                        if row['operation'] == 'record_play_source_preparation']
        assert len(preparations) == (2 if mode == 'automatic' else 0)
        assert all('turn_decode_validation' not in metrics and metrics['commit']['count'] == 1
                   for metrics in preparations)
        outcomes = [row['metrics'] for row in logged['app_storage']
                    if row['operation'] == 'record_provider_outcome']
        selections = [row['metrics'] for row in logged['app_storage']
                      if row['operation'] == 'record_plan_jev_retrieval_selection']
        assert len(outcomes) >= 2 * expected_decisions
        assert len(selections) == expected_decisions
        assert all('turn_decode_validation' not in metrics and metrics['commit']['count'] == 1
                   for metrics in [*outcomes[:2 * expected_decisions], *selections])
    if mode == "automatic":
        source_scopes = [row for row in logged["app_storage"] if row["operation"] in {
            "authorize_native_direct_sources", "observe_native_direct_sources", "conclude_native_read_batch",
        }]
        assert [row["operation"] for row in source_scopes] == [
            "authorize_native_direct_sources", "observe_native_direct_sources", "conclude_native_read_batch",
        ]
        assert all("turn_decode_validation" not in row["metrics"]
                   and row["metrics"]["commit"]["count"] == 1 for row in source_scopes)
    openings=[json.loads(call.content) for call in decisions.calls
              if 'requested_work' in json.loads(call.content)['questions']]
    assert len(openings) == 1
    if openings:
        assert set(openings[0]['questions'])=={'requested_work'}
        from application_state.agent_conversation.surface_action_catalog import opening_action_menu
        assert openings[0]["state"]["surface"] == "play"
        assert openings[0]["questions"]["requested_work"]["criteria"] == opening_action_menu("play")
        assert 'candidates' not in openings[0]['state']
        if mode in {'work', 'automatic'}:
            assert openings[0]['state']['user_utterance'] == request.message
            criteria = openings[0]['questions']['requested_work']['criteria']
            assert 'restricted to the saved current scene' in criteria['discuss']
            assert 'named recap' in criteria['read_source']
            assert 'even if the reply belongs in chat only' in criteria['read_source']
    for call in [*decisions.calls,*wire.calls]:
        assert 'max_output_tokens' not in json.loads(call.content)
        raw=call.content.decode()
        assert sub.play_context_receipt.run_id not in raw
        assert sub.play_context_receipt.runbook_object_id not in raw
        assert 'play_source_frame_sha256' not in raw and 'edition revision 1' not in raw
    replay=execute_agent_turn(request,**kwargs)
    assert (replay.rules_context.base_context if mode=='rules' else replay.play_context).delivery_replay is True
    assert replay.answer.text==response.answer.text
    if mode == 'work':
        assert replay.play_context.receipt == response.play_context.receipt
    assert len(decisions.calls) == expected_decisions and len(wire.calls) == 1
    stored=AgentConversationService().list_turns(world,wire.adapter.turn.conversation_id)[-1]
    if mode=='rules':stored=stored.base_projection.turn
    if mode in {'work', 'automatic', 'graph'}:
        from application_state.agent_conversation.native_play_source_settlement import (
            NativePlaySourceSettledV1, NativePlaySourceStartedV1,
        )
        source_events = [event for event in stored.graph_context_execution.events
                         if type(event) in (NativePlaySourceStartedV1, NativePlaySourceSettledV1)]
        if mode == 'work':
            assert source_preparations == []
            assert graph_queries == []
            assert source_events == []
        else:
            assert source_preparations == [1]
            assert len(graph_queries) == 1
            started, settled = source_events
            assert settled.started_event_id == started.event_id
            assert started.kind in appended and settled.kind in appended
        if mode == 'graph':
            from application_state.agent_conversation.native_retrieval import NativePlayIntentSelectedV1
            intent_event, = (event for event in stored.graph_context_execution.events
                             if type(event) is NativePlayIntentSelectedV1)
            assert intent_event.sequence < started.sequence
            projection = response.play_context.settled_world_graph
            assert projection.context_receipt_sha256 == stored.graph_context_receipt.context_receipt_sha256
            assert projection.producing_provider_attempt_id == stored.completion.producing_provider_attempt_id
            assert projection.native_world_id == response.graph.world_id == settled.query.authority.native_world_id
            assert projection.settled_revision_id == response.graph.revision_id == settled.query.authority.revision_id
            assert projection.assertions == sorted({(c.assertion_id, c.assertion_sha256)
                for c in stored.completion.native_assertion_citations})
            assert replay.play_context.settled_world_graph == projection
            from apps.live_control_server.services import native_graph_reads
            from apps.live_control_server.services.native_statement_clause_reads import open_assertion_source
            from tests.test_source_statements import BODY

            monkeypatch.setattr(native_graph_reads, "resolve_managed_world_binding", query_context.resolve_binding)
            opened = open_assertion_source(world_id=world, turn_id=stored.turn_id, citation_index=0,
                                           principal=query_context.principal, service=service)
            assert opened.citation == stored.completion.native_assertion_citations[0]
            assert opened.content == BODY.splitlines(keepends=True)[0]
        else:
            assert response.play_context.settled_world_graph is None

    if openings:
        from application_state.agent_conversation.native_retrieval import NativePlayIntentSelectedV1

        recorded = [event.requested_work for event in stored.graph_context_execution.events
                    if type(event) is NativePlayIntentSelectedV1]
        assert recorded == [deferred_work[mode][0] if mode in deferred_work else
                            "read_source" if mode in {"automatic", "rules", "graph", "passage"} else "discuss"]
    if mode in deferred_work:
        assert deferred_work[mode][1] in wire.calls[0].content.decode()
        assert not any(isinstance(event, t.NativeAuthoredSourceReadV1)
                       for event in stored.graph_context_execution.events)
    assert stored.play_context_receipt==sub.play_context_receipt
    assert stored.completion.answer_segments[0].source_kind=='play'
    # Exercise the actual saved-history consumer, not only execution replay.
    # Native object/source/mixed Play references must remain readable afterward.
    from starlette.requests import Request
    monkeypatch.setattr(agent,'enforce_native_graph_gm',lambda _request:None)
    monkeypatch.setattr(agent,'_verified_world_id',lambda value:value)
    monkeypatch.setattr(agent,'_conversation_service',lambda _request:service)
    history_request=Request({'type':'http','method':'GET','path':'/','headers':[],'query_string':b''})
    for correlation in (False,True):
        saved_history=agent.get_world_conversation_history(world,history_request,limit=50,
            before_sequence=None,include_turn_correlation=correlation)
        history_row=next(row for row in saved_history.turns if row.turn_id==stored.turn_id)
        assert history_row.assistant_text==response.answer.text
        assert history_row.authored_references==request.authored_references
        if mode!='rules':
            assert history_row.play_context.receipt==stored.graph_context_receipt
            assert history_row.play_context.delivery_replay is True
            assert not hasattr(history_row,'plan_context')
            if mode in {'work', 'automatic', 'graph'}:
                assert history_row.play_context.settled_world_graph == response.play_context.settled_world_graph
    if mode=='work':
        followup=request.model_copy(update={'turn_id':str(uuid4()),'message':'Continue from my previous request.'})
        next_reply=execute_agent_turn(followup,**kwargs)
        assert next_reply.answer.status=='ok'
        state=json.loads(decisions.calls[-1].content)['state']
        assert state['prior_dialogue']==[dict(role='user',content=request.message),
            dict(role='assistant',content=response.answer.text)]
        assert 'surface_work' not in state
    if mode in {'selected','automatic','mixed'}:assert stored.completion.native_body_citations
    if passage:
        from hashlib import sha256
        from application_state.agent_conversation.native_corpus import NativeBodyReadObservedV1
        from application_state.agent_conversation.native_retrieval import NativeReadBatchConcludedV1
        from apps.live_control_server.services.agent_native_source_sections import open_native_body_excerpt
        from tests.test_native_authored_source_references import BODY as source_body

        [trace] = [row for row in logs if row.get('jev_transport')]
        read_operations = {'authorize_native_body_search', 'observe_native_body_search',
                           'authorize_native_body_reads', 'observe_native_body_reads'}
        operations = [row for row in trace['app_storage'] if row['operation'] in read_operations]
        assert len(operations) == 4 and {row['operation'] for row in operations} == read_operations
        assert not any(row['operation'] == 'conclude_native_read_batch' for row in trace['app_storage'])
        assert all('turn_decode_validation' not in row['metrics'] and row['metrics']['commit']['count'] == 1
                   for row in operations)
        discovery, = [row for row in operations if row['operation'] == 'observe_native_body_search']
        continuation, = [row for row in trace['app_storage']
                         if row['operation'] == 'authorize_plan_jev_provider'
                         and row['start_offset_ms'] >= discovery['end_offset_ms']]
        assert 'turn_decode_validation' not in continuation['metrics']
        [read] = [e for e in stored.graph_context_execution.events if type(e) is NativeBodyReadObservedV1]
        [closure] = [e for e in stored.graph_context_execution.events if type(e) is NativeReadBatchConcludedV1]
        assert closure.sequence == read.sequence + 1 and closure.read_event_ids == (read.event_id,)
        opened = open_native_body_excerpt(world_id=world, turn_id=stored.turn_id, citation_index=0,
            principal=GM, repository=source_case.repo, resolve_identity=lambda _: source_case.bound)
        [citation] = stored.completion.native_body_citations
        assert opened.citation == citation and citation.read_event_id == read.event_id
        assert opened.content == read.excerpt.text and opened.content != source_body
        assert sha256(opened.content.encode()).hexdigest() == citation.excerpt_sha256
    if mode == "automatic":
        conclusion, = [event for event in stored.graph_context_execution.events
                       if event.kind == "native_read_batch_concluded_v1"]
        assert appended.count("native_retrieval_authorized_v1") == 2
        assert [event.play_intent_opening for event in stored.graph_context_execution.events
                if event.kind == "native_retrieval_authorized_v1"] == [True, None]
        assert appended.index("native_direct_source_observed_v1") < appended.index(conclusion.kind)
        assert "native_direct_source_authorized_v1" in appended
        assert "native_direct_source_observed_v1" in appended
        import psycopg
        with psycopg.connect(application_state_dsn) as conn:
            assert conn.execute(
                "SELECT count(*) FROM agent.plan_execution_checkpoint WHERE turn_id=%s", (stored.turn_id,),
            ).fetchone() == (0,)
        from hashlib import sha256
        from apps.live_control_server.services.agent_native_source_sections import open_native_body_excerpt
        from apps.live_control_server.services.agent_source_passages import SourcePassageOpenError

        arguments = dict(world_id=world, turn_id=stored.turn_id, citation_index=0,
            repository=source_case.repo, resolve_identity=lambda _: source_case.bound)
        opened = open_native_body_excerpt(principal=GM, **arguments)
        assert opened.citation == stored.completion.native_body_citations[0]
        assert sha256(opened.content.encode()).hexdigest() == opened.citation.excerpt_sha256
        with pytest.raises(SourcePassageOpenError) as denied:
            open_native_body_excerpt(principal=SimpleNamespace(role="player"), **arguments)
        assert denied.value.status_code == 403
    if mode in {"work", "clarify"}:
        assert "native_play_intent_selected_v1" in appended
        assert "native_play_source_started_v1" not in appended
    if mode in {"selected", "mixed"}:
        events = stored.graph_context_execution.events
        choice = next(event.sequence for event in events if event.kind == "native_play_intent_selected_v1")
        assert choice < next(event.sequence for event in events if isinstance(event, t.NativeAuthoredSourceReadV1))
    if mode=='memory':assert stored.completion.answer_segments[-1].kind=='session_summary'
    if mode in {'graph','object','mixed'}:assert stored.completion.native_assertion_citations
    if mode in {'object','mixed'}:
        assert stored.graph_context_execution.policy.action.intent.authored_references.references==references
        events=stored.graph_context_execution.events
        assert len([event for event in events if event.kind=='build_authored_reference_read_v3'])==1
        assert next(event.sequence for event in events if event.kind == "native_play_intent_selected_v1") < next(
            event.sequence for event in events if event.kind == "build_authored_reference_read_v3")
    if mode=='selected':
        import os
        from pathlib import Path
        if destination:=os.environ.get('DMB_NATIVE_PLAY_WIRE'):
            Path(destination).write_text(json.dumps(dict(response={key:response.model_dump(mode='json',by_alias=True)[key] for key in ('play_context','graph')},
                request=request.model_dump(mode='json',by_alias=True),
                provenance=stored.provenance.model_dump(mode='json',by_alias=True)),ensure_ascii=False,indent=2)+'\n')


@pytest.mark.parametrize(("ballot", "drift"), [
    ("opening", "marker"), ("opening", "expiry"), ("acquisition", "marker"), ("acquisition", "expiry"),
])
def test_play_checkpoint_fences_the_next_jev_before_sdk_entry(
    application_state_dsn, monkeypatch, tmp_path, source_case, request, ballot, drift,
):
    from application_state.agent_conversation import AgentConversationService, repository
    from application_state.agent_conversation.native_retrieval import NativeRetrievalAuthorizedV1
    from apps.live_control_server.services.agent_turn_service import AgentTurnServiceError

    guard = repository.guard_retrieval_checkpoint
    clock = repository.database_clock
    refused = []

    def inject_drift(conn, turn, image):
        authorization = turn.graph_context_execution.events[-1]
        if (type(authorization) is not NativeRetrievalAuthorizedV1
                or bool(authorization.play_intent_opening) != (ballot == "opening")):
            return guard(conn, turn, image)
        refused.append((turn.world_id, turn.turn_id, authorization.provider_attempt_id))
        if drift == "marker":
            with conn.transaction(force_rollback=True):
                assert conn.execute(
                    "UPDATE agent.plan_execution_checkpoint SET event_count=event_count WHERE turn_id=%s",
                    (turn.turn_id,),
                ).rowcount == 1
                return guard(conn, turn, image)
        guard(conn, turn, image)

        def expired(connection):
            monkeypatch.setattr(repository, "database_clock", clock)
            assert connection is conn
            return turn.claim_expires_at

        monkeypatch.setattr(repository, "database_clock", expired)

    monkeypatch.setattr(repository, "guard_retrieval_checkpoint", inject_drift)
    with pytest.raises(AgentTurnServiceError):
        test_shared_play_ordinary_factory_uses_jev_writer_and_replays_saved_run_answer(
            application_state_dsn, monkeypatch, tmp_path, source_case, "automatic", request,
        )
    [(world_id, turn_id, attempt_id)] = refused
    reopened = AgentConversationService().inspect_turn(world_id=world_id, turn_id=turn_id)
    assert reopened.status in {"interrupted", "failed"}
    assert not any(
        type(event) is t.ProviderOutcomeEventV1 and event.provider_attempt_id == attempt_id
        and event.outcome in {"sdk_entered", "response_received"}
        for event in reopened.graph_context_execution.events
    )


@pytest.mark.parametrize("predecessor", [
    "native_play_intent_selected_v1", "native_play_source_started_v1", "native_play_source_settled_v1",
])
def test_play_preparation_handoff_refuses_replaced_checkpoint(
    application_state_dsn, monkeypatch, tmp_path, source_case, request, predecessor,
):
    from application_state.agent_conversation import AgentConversationService, repository
    from apps.live_control_server.services.agent_turn_service import AgentTurnServiceError

    guard = repository.guard_retrieval_checkpoint
    refused = []

    def replace_marker(conn, turn, image):
        events = turn.graph_context_execution.events
        if events[-1].kind != predecessor:
            return guard(conn, turn, image)
        refused.append((turn.world_id, turn.turn_id, list(events)))
        with conn.transaction(force_rollback=True):
            assert conn.execute(
                "UPDATE agent.plan_execution_checkpoint SET event_count=event_count WHERE turn_id=%s",
                (turn.turn_id,),
            ).rowcount == 1
            return guard(conn, turn, image)

    monkeypatch.setattr(repository, "guard_retrieval_checkpoint", replace_marker)
    with pytest.raises(AgentTurnServiceError):
        test_shared_play_ordinary_factory_uses_jev_writer_and_replays_saved_run_answer(
            application_state_dsn, monkeypatch, tmp_path, source_case, "automatic", request,
        )
    [(world_id, turn_id, events)] = refused
    reopened = AgentConversationService().inspect_turn(world_id=world_id, turn_id=turn_id)
    assert reopened.status in {"interrupted", "failed"} and reopened.completion is None
    assert reopened.graph_context_execution.events == events


@pytest.mark.parametrize("boundary", ["grant", "observation"])
def test_play_graph_read_checkpoint_refuses_replaced_marker(
    application_state_dsn, monkeypatch, tmp_path, source_case, request, boundary,
):
    from application_state.agent_conversation import AgentConversationService, repository
    from application_state.agent_conversation.native_plan_assertions import NativePlanAssertionReadAuthorizedV1
    from application_state.agent_conversation.native_plan_statements import NativePlanStatementReadAuthorizedV1
    from application_state.agent_conversation.native_retrieval import NativeRetrievalSelectedV1, NativeRetrievalSelectedV2
    from apps.live_control_server.services.agent_turn_service import AgentTurnServiceError

    guard = repository.guard_retrieval_checkpoint
    refused = []
    predecessors = ((NativeRetrievalSelectedV1, NativeRetrievalSelectedV2) if boundary == "grant"
                    else (NativePlanAssertionReadAuthorizedV1, NativePlanStatementReadAuthorizedV1))

    def replace_marker(conn, turn, image):
        events = turn.graph_context_execution.events
        if type(events[-1]) not in predecessors:
            return guard(conn, turn, image)
        refused.append((turn.world_id, turn.turn_id, list(events)))
        with conn.transaction(force_rollback=True):
            assert conn.execute(
                "UPDATE agent.plan_execution_checkpoint SET event_count=event_count WHERE turn_id=%s",
                (turn.turn_id,),
            ).rowcount == 1
            return guard(conn, turn, image)

    monkeypatch.setattr(repository, "guard_retrieval_checkpoint", replace_marker)
    with pytest.raises(AgentTurnServiceError):
        test_shared_play_ordinary_factory_uses_jev_writer_and_replays_saved_run_answer(
            application_state_dsn, monkeypatch, tmp_path, source_case, "graph", request,
        )
    [(world_id, turn_id, events)] = refused
    reopened = AgentConversationService().inspect_turn(world_id=world_id, turn_id=turn_id)
    assert reopened.status in {"interrupted", "failed"} and reopened.completion is None
    assert reopened.graph_context_execution.events == events


def test_play_graph_core_failure_keeps_grant_without_reposting(
    application_state_dsn, monkeypatch, tmp_path, source_case, request,
):
    from application_state.agent_conversation import AgentConversationService
    from apps.live_control_server.services import agent_turn_service, native_graph_reads

    service = AgentConversationService()
    execute = agent_turn_service.execute_agent_turn
    requests = []
    grants = []

    def record_request(body, **kwargs):
        requests.append((body, kwargs))
        return execute(body, **kwargs)

    def fail_after_grant(context, grant, principal, **kwargs):
        world_id = context.query.authority.managed_world_id
        pointer = service.get_world_pointer(world_id)
        turn, = service.list_turns(world_id, pointer.active_conversation_id)
        assert turn.status == "running" and turn.graph_context_execution.events[-1] == grant
        grants.append((turn.world_id, turn.turn_id, list(turn.graph_context_execution.events)))
        raise ValueError("Synthetic Core failure after selected Graph grant")

    monkeypatch.setattr(agent_turn_service, "execute_agent_turn", record_request)
    monkeypatch.setattr(native_graph_reads, "read_selected", fail_after_grant)
    with pytest.raises(agent_turn_service.AgentTurnServiceError):
        test_shared_play_ordinary_factory_uses_jev_writer_and_replays_saved_run_answer(
            application_state_dsn, monkeypatch, tmp_path, source_case, "graph", request,
        )
    [(world_id, turn_id, events)] = grants
    reopened = service.inspect_turn(world_id=world_id, turn_id=turn_id)
    assert reopened.status in {"interrupted", "failed"} and reopened.completion is None
    assert reopened.graph_context_execution.events == events
    [(body, options)] = requests
    with pytest.raises(agent_turn_service.AgentTurnServiceError):
        execute(body, **options)
    assert len(grants) == 1


@pytest.mark.parametrize("boundary", ["grant", "observation", "closure"])
def test_play_direct_source_checkpoint_refuses_replaced_marker(
    application_state_dsn, monkeypatch, tmp_path, source_case, request, boundary,
):
    from application_state.agent_conversation import AgentConversationService, repository
    from application_state.agent_conversation.native_corpus import NativeDirectSourceAuthorizedV1, NativeDirectSourceObservedV1
    from application_state.agent_conversation.native_retrieval import NativeRetrievalSelectedV1, NativeRetrievalSelectedV2
    from apps.live_control_server.services.agent_turn_service import AgentTurnServiceError

    guard = repository.guard_retrieval_checkpoint
    refused = []
    predecessors = {
        "grant": (NativeRetrievalSelectedV1, NativeRetrievalSelectedV2),
        "observation": (NativeDirectSourceAuthorizedV1,),
        "closure": (NativeDirectSourceObservedV1,),
    }[boundary]

    def replace_marker(conn, turn, image):
        events = turn.graph_context_execution.events
        if type(events[-1]) not in predecessors:
            return guard(conn, turn, image)
        refused.append((turn.world_id, turn.turn_id, list(events)))
        with conn.transaction(force_rollback=True):
            assert conn.execute(
                "UPDATE agent.plan_execution_checkpoint SET event_count=event_count WHERE turn_id=%s",
                (turn.turn_id,),
            ).rowcount == 1
            return guard(conn, turn, image)

    monkeypatch.setattr(repository, "guard_retrieval_checkpoint", replace_marker)
    with pytest.raises(AgentTurnServiceError):
        test_shared_play_ordinary_factory_uses_jev_writer_and_replays_saved_run_answer(
            application_state_dsn, monkeypatch, tmp_path, source_case, "automatic", request,
        )
    [(world_id, turn_id, events)] = refused
    reopened = AgentConversationService().inspect_turn(world_id=world_id, turn_id=turn_id)
    assert reopened.status in {"interrupted", "failed"} and reopened.completion is None
    assert reopened.graph_context_execution.events == events


@pytest.mark.parametrize("drift", ["marker", "rules_revision", "rules_binding"])
def test_play_writer_checkpoint_refuses_storage_drift(
    application_state_dsn, monkeypatch, tmp_path, source_case, request, drift,
):
    from application_state.agent_conversation import AgentConversationService, repository
    from application_state.agent_conversation.rules_authority_store import load_turn_rules_locked
    from application_state.errors import ApplicationStateConflictError, ApplicationStateIntegrityError
    from apps.live_control_server.services.agent_turn_service import AgentTurnServiceError

    guard = repository.guard_retrieval_checkpoint
    authorize = AgentConversationService.authorize_native_writer
    expected_error = ApplicationStateConflictError if drift == "rules_revision" else ApplicationStateIntegrityError
    rejected = []
    refusals = []

    def change_storage(conn, turn, image, *, writer_admission=False):
        if not writer_admission:
            return guard(conn, turn, image)
        rules = load_turn_rules_locked(conn, turn)
        assert rules is not None and not rules.execution.events
        rejected.append((turn, rules))
        if drift == "marker":
            assert conn.execute(
                "UPDATE agent.plan_execution_checkpoint SET event_count=event_count WHERE turn_id=%s",
                (turn.turn_id,),
            ).rowcount == 1
        elif drift == "rules_revision":
            assert conn.execute(
                "UPDATE agent.turn_rules_execution SET revision=revision+1 WHERE turn_id=%s AND product_attempt=%s",
                (turn.turn_id, turn.attempt),
            ).rowcount == 1
        else:
            # Simulate an inconsistent ledger. Both this DDL and the write roll back with admission.
            conn.execute("ALTER TABLE agent.turn_rules_execution DROP CONSTRAINT rules_execution_accepted_binding_check")
            assert conn.execute(
                "UPDATE agent.turn_rules_execution SET accepted_binding_sha256=repeat('a',64) "
                "WHERE turn_id=%s AND product_attempt=%s",
                (turn.turn_id, turn.attempt),
            ).rowcount == 1
        return guard(conn, turn, image, writer_admission=True)

    def capture_refusal(self, *args, **kwargs):
        try:
            return authorize(self, *args, **kwargs)
        except expected_error as exc:
            refusals.append(str(exc))
            raise

    monkeypatch.setattr(repository, "guard_retrieval_checkpoint", change_storage)
    monkeypatch.setattr(AgentConversationService, "authorize_native_writer", capture_refusal)
    with pytest.raises(AgentTurnServiceError):
        test_shared_play_ordinary_factory_uses_jev_writer_and_replays_saved_run_answer(
            application_state_dsn, monkeypatch, tmp_path, source_case, "automatic", request,
        )
    assert len(refusals) == 1
    [(prior, rules)] = rejected
    service = AgentConversationService()
    reopened = service.inspect_turn(world_id=prior.world_id, turn_id=prior.turn_id)
    assert reopened.status in {"failed", "interrupted"} and reopened.completion is None
    assert reopened.graph_context_execution.events == prior.graph_context_execution.events
    with service._transaction(application_state_dsn) as conn:
        closed = load_turn_rules_locked(conn, reopened, require_unbound=True)
    assert closed.revision == rules.revision + 1
    assert closed.execution == rules.execution.model_copy(update={"state": "failed"})


def test_play_passage_checkpoint_refuses_replaced_marker_after_capture(
    application_state_dsn, monkeypatch, tmp_path, source_case, request,
):
    from application_state.agent_conversation import AgentConversationService, repository
    from application_state.agent_conversation.native_corpus import NativeBodyReadAuthorizedV1
    from application_state.errors import ApplicationStateIntegrityError
    from apps.live_control_server.services.agent_turn_service import AgentTurnServiceError

    guard = repository.guard_retrieval_checkpoint
    observe = AgentConversationService.observe_native_body_reads
    refused = []
    settlement_errors = []

    def replace_marker(conn, turn, image):
        if type(turn.graph_context_execution.events[-1]) is NativeBodyReadAuthorizedV1:
            refused.append(turn)
            assert conn.execute(
                'UPDATE agent.plan_execution_checkpoint SET event_count=event_count WHERE turn_id=%s',
                (turn.turn_id,),
            ).rowcount == 1
        return guard(conn, turn, image)

    def settle(self, *args, **fields):
        [material] = fields['capture']
        assert 'source-local episode' in material.text
        try:
            return observe(self, *args, **fields)
        except ApplicationStateIntegrityError as exc:
            settlement_errors.append(str(exc))
            raise

    monkeypatch.setattr(repository, 'guard_retrieval_checkpoint', replace_marker)
    monkeypatch.setattr(AgentConversationService, 'observe_native_body_reads', settle)
    with pytest.raises(AgentTurnServiceError):
        test_shared_play_ordinary_factory_uses_jev_writer_and_replays_saved_run_answer(
            application_state_dsn, monkeypatch, tmp_path, source_case, 'passage', request,
        )
    [prior] = refused
    assert len(settlement_errors) == 1
    reopened = AgentConversationService().inspect_turn(world_id=prior.world_id, turn_id=prior.turn_id)
    assert reopened.status in {'interrupted', 'failed'} and reopened.completion is None
    assert reopened.graph_context_execution.events == prior.graph_context_execution.events


@pytest.mark.parametrize('changed_view', [False, True])
def test_play_passage_checkpoint_settles_only_captured_prefix(
    application_state_dsn, monkeypatch, tmp_path, source_case, request, changed_view,
):
    from application_state import storage_observation
    from application_state.agent_conversation import AgentConversationService
    from application_state.agent_conversation.native_corpus import NativeBodyReadAuthorizedV1, NativeBodyReadObservedV1
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source
    from apps.live_control_server.services import agent_turn_service

    execute = agent_turn_service.execute_agent_turn
    read = native_corpus_source.read_native_corpus_member
    observe = AgentConversationService.observe_native_body_reads
    requests, attempted, settled = [], [], []

    def record_request(body, **fields):
        requests.append((body, fields))
        return execute(body, **fields)

    def interrupt_second_member(**fields):
        attempted.append(fields['member'])
        if len(attempted) == 2:
            raise RuntimeError('Interrupted synthetic source reader')
        return read(**fields)

    def observe_prefix(self, *args, **fields):
        [capture] = fields['capture']
        assert capture.member == attempted[0]
        if changed_view:
            fields['runtime_view'] = fields['runtime_view'].model_copy(update={'user_text': 'Different runtime view'})
        metric = 'turn_decode_validation'
        with storage_observation.observe_storage() as owned:
            metrics = owned if owned is not None else storage_observation._active.get().metrics
            before = metrics[metric].count if metric in metrics else 0
            updated, fresh = observe(self, *args, **fields)
            after = metrics[metric].count if metric in metrics else 0
        assert fresh and after - before == int(changed_view)
        settled.append(updated)
        return updated, fresh

    monkeypatch.setattr(agent_turn_service, 'execute_agent_turn', record_request)
    # Exercise per-member failure even when the composed Core owner can batch two bodies.
    monkeypatch.setattr(native_corpus_source, 'read_selected_native_body_batch', lambda **_fields: None, raising=False)
    monkeypatch.setattr(native_corpus_source, 'read_native_corpus_member', interrupt_second_member)
    monkeypatch.setattr(AgentConversationService, 'observe_native_body_reads', observe_prefix)
    with pytest.raises(agent_turn_service.AgentTurnServiceError):
        test_shared_play_ordinary_factory_uses_jev_writer_and_replays_saved_run_answer(
            application_state_dsn, monkeypatch, tmp_path, source_case, 'passage', request, two_passages=True,
        )
    [admitted] = settled
    reopened = AgentConversationService().inspect_turn(world_id=admitted.world_id, turn_id=admitted.turn_id)
    assert reopened.status == 'interrupted' and reopened.completion is None
    assert reopened.graph_context_execution.events == admitted.graph_context_execution.events
    first, _ = [e for e in reopened.graph_context_execution.events if type(e) is NativeBodyReadAuthorizedV1]
    [observed] = [e for e in reopened.graph_context_execution.events if type(e) is NativeBodyReadObservedV1]
    assert observed.authorization_event_id == first.event_id and observed.excerpt is not None
    [(body, fields)] = requests
    with pytest.raises(agent_turn_service.AgentTurnServiceError):
        execute(body, **fields)
    assert len(attempted) == 2 and len(settled) == 1


@pytest.mark.parametrize('rule_state', ['unresolved', 'malformed'])
def test_terminal_passage_rules_refusal_preserves_saved_observations(
    application_state_dsn, monkeypatch, tmp_path, source_case, request, rule_state,
):
    from psycopg.types.json import Jsonb
    from application_state.agent_conversation import AgentConversationService
    from application_state.agent_conversation.native_corpus import NativeBodyReadObservedV1
    from application_state.agent_conversation.rules_authority_events import RulesExecutionV1
    from application_state.errors import ApplicationStateIntegrityError, ApplicationStateValidationError
    from apps.live_control_server.services.agent_turn_service import AgentTurnServiceError
    from tests.application_state.test_rules_authority_store import authorization
    from tests.application_state.test_surface_native_writers import open_rules

    observe = AgentConversationService.observe_native_body_reads
    conclude = AgentConversationService.conclude_native_read_batch
    expected_error = ApplicationStateValidationError if rule_state == 'unresolved' else ApplicationStateIntegrityError
    saved = []
    refusals = []

    def observe_with_rules(self, *args, **fields):
        assert fields['conclude_if_terminal'] is True
        turn = fields['runtime_view']
        record = open_rules(SimpleNamespace(service=self, turn=turn))
        payload = record.execution.model_dump(mode='json', by_alias=True)
        if rule_state == 'unresolved':
            call = authorization(record.execution.scope)
            payload['events'] = [call.model_dump(mode='json', by_alias=True)]
            payload['budget_use'].update(calls=1, distinct_questions=1)
            RulesExecutionV1.model_validate_json(json.dumps(payload))
        else:
            payload['unexpected_fixture_field'] = True
        with self._transaction(application_state_dsn) as conn:
            assert conn.execute(
                'UPDATE agent.turn_rules_execution SET payload=%s, revision=revision+1 '
                'WHERE turn_id=%s AND product_attempt=%s AND revision=%s',
                (Jsonb(payload), turn.turn_id, turn.attempt, record.revision),
            ).rowcount == 1
        # Admit the current storage image after changing the fixture ledger.
        updated, fresh = observe(self, *args, **(fields | {'checkpoint_handoff': None, 'runtime_view': None}))
        assert fresh and type(updated.graph_context_execution.events[-1]) is NativeBodyReadObservedV1
        saved.append(updated)
        return updated, fresh

    def record_refusal(self, *args, **fields):
        try:
            return conclude(self, *args, **fields)
        except expected_error as exc:
            refusals.append(str(exc))
            raise

    monkeypatch.setattr(AgentConversationService, 'observe_native_body_reads', observe_with_rules)
    monkeypatch.setattr(AgentConversationService, 'conclude_native_read_batch', record_refusal)
    with pytest.raises(AgentTurnServiceError):
        test_shared_play_ordinary_factory_uses_jev_writer_and_replays_saved_run_answer(
            application_state_dsn, monkeypatch, tmp_path, source_case, 'passage', request,
        )
    [admitted] = saved
    assert len(refusals) == 1
    reopened = AgentConversationService().inspect_turn(world_id=admitted.world_id, turn_id=admitted.turn_id)
    assert reopened.completion is None
    assert reopened.graph_context_execution.events == admitted.graph_context_execution.events


def test_play_direct_checkpoint_settles_partial_group_after_core_failure(
    application_state_dsn, monkeypatch, tmp_path, source_case, request,
):
    from application_state.agent_conversation import AgentConversationService
    from application_state.agent_conversation.native_corpus import NativeDirectSourceAuthorizedV1, NativeDirectSourceObservedV1
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source
    from apps.live_control_server.services.agent_turn_service import AgentTurnServiceError
    from tests.test_native_corpus_source_access import admit

    original_selection = selected
    original_read = native_corpus_source.DirectNativeSourceBatch.read
    observe = AgentConversationService.observe_native_direct_sources
    calls, committed = [], []

    def admit_second_source(lane, **kwargs):
        result = original_selection(lane, **kwargs)
        admit(lane, "second", body="# Road\n\nThe bridge remains open.\n")
        return result

    def fail_second_read(batch, **kwargs):
        calls.append(kwargs["source_artifact_id"])
        if len(calls) == 2:
            raise ValueError("Synthetic failure during the second direct Core read")
        return original_read(batch, **kwargs)

    def verify_partial(self, *args, **kwargs):
        handoff = kwargs["checkpoint_handoff"]
        before, _ = handoff.committed
        grants = [event for event in before.graph_context_execution.events
                  if type(event) is NativeDirectSourceAuthorizedV1]
        assert len(grants) == 2
        assert tuple(row["authorization_event_id"] for row in kwargs["reads"]) == (grants[0].event_id,)
        runtime, fresh = observe(self, *args, **kwargs)
        assert fresh
        private, _ = handoff.committed
        exposed, owned = (turn.graph_context_execution.events[-1] for turn in (runtime, private))
        assert type(owned) is NativeDirectSourceObservedV1 and exposed == owned
        assert exposed is not owned
        event_id = exposed.event_id
        try:
            object.__setattr__(exposed, "event_id", grants[1].event_id)
            assert owned.event_id == event_id
        finally:
            object.__setattr__(exposed, "event_id", event_id)
        committed.append((runtime.world_id, runtime.turn_id, list(private.graph_context_execution.events)))
        return runtime, fresh

    monkeypatch.setattr(__name__ + ".selected", admit_second_source)
    monkeypatch.setattr(native_corpus_source.DirectNativeSourceBatch, "read", fail_second_read)
    monkeypatch.setattr(AgentConversationService, "observe_native_direct_sources", verify_partial)
    with pytest.raises(AgentTurnServiceError):
        test_shared_play_ordinary_factory_uses_jev_writer_and_replays_saved_run_answer(
            application_state_dsn, monkeypatch, tmp_path, source_case, "automatic", request,
        )
    assert len(set(calls)) == 2
    [(world_id, turn_id, events)] = committed
    reopened = AgentConversationService().inspect_turn(world_id=world_id, turn_id=turn_id)
    assert reopened.status in {"interrupted", "failed"}
    assert reopened.completion is None and reopened.graph_context_execution.events == events


def test_play_checkpoint_reopens_unknown_acquisition_without_reposting(
    application_state_dsn, monkeypatch, tmp_path, source_case, request,
):
    test_shared_play_ordinary_factory_uses_jev_writer_and_replays_saved_run_answer(
        application_state_dsn, monkeypatch, tmp_path, source_case, "automatic", request,
        acquisition_timeout=True,
    )


def test_play_checkpoint_refuses_a_changed_protected_selection_response(
    application_state_dsn, monkeypatch, tmp_path, source_case, request,
):
    from application_state.agent_conversation import AgentConversationService, context_trace_store
    from application_state.agent_conversation.native_retrieval import (
        NativeRetrievalAuthorizedV1, NATIVE_RETRIEVAL_SELECTION_TYPES,
    )
    from apps.live_control_server.services.agent_turn_service import AgentTurnServiceError

    read_capture = context_trace_store.read_selection_response_trace
    challenged = []

    def changed_capture(conn, turn, item_id):
        capture = read_capture(conn, turn, item_id)
        authorization = turn.graph_context_execution.events[-3]
        assert type(authorization) is NativeRetrievalAuthorizedV1
        if not authorization.play_intent_opening:
            challenged.append((turn.world_id, turn.turn_id, authorization.provider_attempt_id))
            [observation] = capture['observations']
            [material] = observation['materials']
            material['text'] += ' '
        return capture

    monkeypatch.setattr(context_trace_store, "read_selection_response_trace", changed_capture)
    with pytest.raises(AgentTurnServiceError):
        test_shared_play_ordinary_factory_uses_jev_writer_and_replays_saved_run_answer(
            application_state_dsn, monkeypatch, tmp_path, source_case, "automatic", request,
        )
    [(world_id, turn_id, attempt_id)] = challenged
    reopened = AgentConversationService().inspect_turn(world_id=world_id, turn_id=turn_id)
    events = reopened.graph_context_execution.events
    assert [event.outcome for event in events if type(event) is t.ProviderOutcomeEventV1
            and event.provider_attempt_id == attempt_id] == ['sdk_entered', 'response_received']
    assert not any(type(event) in NATIVE_RETRIEVAL_SELECTION_TYPES
                   and event.controller_attempt_id == attempt_id for event in events)
    assert not any(type(event) is t.NativeDirectSourceAuthorizedV1 for event in events)


@pytest.mark.parametrize("mode", ["graph", "work"])
def test_play_ordinary_selective_preparation_follows_admitted_intent(
    application_state_dsn, monkeypatch, tmp_path, source_case, mode, request,
):
    from apps.live_control_server.services import plan_source_turn

    monkeypatch.setenv("DMB_SELECTIVE_PREPARATION", "1")
    calls = []

    def selective(managed_world_id, principal, resolve_query, *, revision_id, resolve_identity, **_):
        source, authority = plan_source_turn.prepare(
            managed_world_id, principal, revision_id=revision_id, resolve_identity=resolve_identity,
        )
        assert source is not None and source.authority == authority
        context, query = resolve_query(source)
        calls.append((authority, query))
        return source, authority, context, query

    monkeypatch.setattr(plan_source_turn, "prepare_selective_query", selective)
    test_shared_play_ordinary_factory_uses_jev_writer_and_replays_saved_run_answer(
        application_state_dsn, monkeypatch, tmp_path, source_case, mode, request,
    )
    assert len(calls) == (1 if mode == "graph" else 0)


@pytest.mark.parametrize('fault',['foreign_world','graph_off','missing_target','empty'])
def test_native_play_object_input_keeps_exact_scope_and_target(fault):
    from apps.live_control_server.models.agent_turn import AgentTurnRequest
    from application_state.agent_conversation.authored_graph_references import AuthoredGraphReferenceV1
    intent=intent_wire()
    world=intent['world_id']
    reference=AuthoredGraphReferenceV1(managed_world_id=world,native_world_id='native',
        binding_version=1,graph_revision='revision:selected',node_id='entity:selected',label='Selected object')
    refs=t.AuthoredReferencesV2(references=(reference,)).model_dump(mode='json',by_alias=True)
    if fault=='foreign_world':refs['references'][0]['managed_world_id']='different-world'
    elif fault=='empty':refs['references']=[]
    intent['authored_references']=refs
    if fault=='graph_off':intent['graph_request']={'mode':'none'}
    elif fault=='missing_target':intent['play_target']=None
    with pytest.raises(ValueError):t.PlayGraphIntentV1.model_validate(intent)
    wire=dict(schema='dmb_agent_turn_request_v1',client_thread_id='play-test',turn_id=str(uuid4()),
        message=intent['message'],surface=dict(surface_id='play',instance_id=intent['surface_instance_id']),
        owner_scope=dict(kind='world',world_id=world),primary_work=intent['primary_work'],
        client_work_state=intent['client_work_state'],graph_request=intent['graph_request'],
        play_target=intent['play_target'],graph_selection=None,authored_references=refs)
    with pytest.raises(ValueError):AgentTurnRequest.model_validate(wire)
