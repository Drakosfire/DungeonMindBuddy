"""Shared captured output acceptance through real SDK, claim, Rules and read owners."""

from datetime import datetime, timezone
import json
from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb
import pytest

from application_state.agent_conversation import AgentConversationService, types as t
from application_state.agent_conversation.context_trace import (
    TraceContextSnapshot,
    TraceContextMaterial,
)
from application_state.agent_conversation.native_rules_output import (
    NativeRulesOutputProofV1,
    normalize_shared_native_output,
)
from application_state.agent_conversation.rules_authority_events import (
    RulesNativeProviderOutcomeV1,
)
from application_state.agent_conversation.rules_authority_completion import (
    NativeRulesMixedTurnResultV1,
    prepare_rules_acceptance,
)
from application_state.agent_conversation.rules_authority_reads import (
    MixedCompletedTurnV1,
    CompletedTurnEnvelopeV1,
)
from application_state.errors import (
    ApplicationStateValidationError,
    ApplicationStateConflictError,
    ApplicationStateIntegrityError,
)
from apps.live_control_server.services.native_rules_capture import NativeProviderReply
from tests.application_state.test_surface_native_writers import (
    prepared_case,
    run_writer,
    snapshot,
    digest,
)
from tests.test_surface_native_execution import execution
from tests.test_surface_native_writer import published_lane as published_lane


def completed_input(dsn, *, used=False, base=True, acquired=None, answer_rows=None, gaps=None):
    case = prepared_case(dsn, used=used, acquired=acquired)
    candidate = json.loads(case.output)
    selection = next(
        b["selection_id"]
        for b in case.work_frame["committed_plan_blocks"]
        if b.get("selection_id")
    )
    authored = {"kind": "authored_excerpt", "selection_id": selection}
    rows = answer_rows(case) if answer_rows is not None else [authored]
    if used:
        candidate["base_output"]["answer_segments"] = rows
        if not base:
            candidate["base_output"] = None
            candidate["ordered_refs"] = [
                r for r in candidate["ordered_refs"] if r["domain"] != "base"
            ]
    else:
        candidate["answer_segments"] = rows
    if gaps is not None:
        (candidate["base_output"] if used else candidate)["requested_detail_gaps"] = gaps
    case.output = json.dumps(candidate)
    run_writer(case)
    case.capture = NativeProviderReply(
        str(case.scope.authorization_id),
        f"generationengine:{case.auth.provider_attempt_id}",
        case.auth.provider,
        case.auth.model,
        case.auth.api_mode,
        case.auth.envelope_sha256,
        "stop",
        "answered",
        case.selected,
        digest(case.selected),
        len(case.selected.encode()),
        (),
    )
    case.rules = case.service.append_rules_provider_event(
        case.scope,
        expected_turn_revision=case.turn.revision,
        expected_ledger_revision=case.rules.revision,
        event=RulesNativeProviderOutcomeV1.from_capture(
            case.capture,
            event_id=uuid4(),
            sequence=len(case.rules.execution.events),
            execution_id=case.scope.execution_id,
            provider_attempt_id=case.auth.provider_attempt_id,
            request_envelope_sha256=case.auth.envelope_sha256,
        ),
    )
    case.proof = NativeRulesOutputProofV1.from_capture(
        case.capture,
        prepared_request_json=case.prepared.body.decode(),
        rules_execution_id=case.scope.execution_id,
        producing_provider_attempt_id=case.auth.provider_attempt_id,
    )
    case.service.append_context_trace(
        world_id=case.turn.world_id,
        conversation_id=case.turn.conversation_id,
        turn_id=case.turn.turn_id,
        expected_revision=case.turn.revision,
        attempt=case.turn.attempt,
        trace_id=case.trace_id,
        observation=TraceContextSnapshot(
            sequence=len(case.steps),
            elapsed_ms=1,
            stage="after",
            materials=[
                TraceContextMaterial(
                    item_id=f"unvalidated-provider-answer:{case.auth.provider_attempt_id}:{case.turn.graph_context_receipt.context_receipt_sha256}",
                    state="model_context",
                    role="assistant",
                    text=case.selected,
                )
            ],
        ),
    )
    case.trace = case.service.list_context_trace_attempts(
        world_id=case.turn.world_id, turn_id=case.turn.turn_id
    )[0].model_dump(mode="json")
    case.normalized = normalize_shared_native_output(
        case.turn.graph_context_receipt,
        case.turn.graph_context_execution,
        case.rules.execution,
        case.proof,
        case.capture,
        trace=case.trace,
        idempotency_key=case.turn.idempotency_key,
        submitted_intent_fingerprint=case.turn.submitted_intent_fingerprint_v2,
        world_id=case.turn.world_id,
        conversation_id=case.turn.conversation_id,
        turn_id=case.turn.turn_id,
        attempt=case.turn.attempt,
        provenance=case.turn.provenance,
        work_proof=case.work_proof,
    )
    case.result = None
    if base:
        case.result = t.TurnResult(
            world_id=case.turn.world_id,
            conversation_id=case.turn.conversation_id,
            turn_id=case.turn.turn_id,
            expected_revision=case.turn.revision,
            assistant_text="\n".join(
                s.text for s in case.normalized.base_completion.answer_segments
            ),
            completion=case.normalized.base_completion,
            producing_provider_attempt_id=case.auth.provider_attempt_id,
            claim_graph_event_ids={},
        )
    if used:
        case.result = NativeRulesMixedTurnResultV1(
            schema="dmb_native_rules_mixed_turn_result_v1",
            scope=case.scope,
            expected_turn_revision=case.turn.revision,
            expected_rules_revision=case.rules.revision,
            assistant_text=case.normalized.assistant_text,
            composition=case.normalized.composition,
            producing_provider_attempt_id=case.auth.provider_attempt_id,
            base_result=case.result,
            output_proof=case.proof,
        )
    return case


def finish(case, *, work_proof=None):
    work = case.work_proof if work_proof is None else work_proof
    if isinstance(case.result, NativeRulesMixedTurnResultV1):
        return case.service.complete_mixed_turn(case.result, work_proof=work)
    return case.service.complete_native_base_turn(
        case.result,
        output_proof=case.proof,
        expected_rules_revision=case.rules.revision,
        work_proof=work,
    )


@pytest.mark.parametrize("used,base", [(False, True), (True, True), (True, False)])
def test_actual_native_sdk_output_is_accepted_reloaded_and_replayed(
    application_state_dsn, used, base
):
    from application_state.storage_observation import observe_storage

    case = completed_input(application_state_dsn, used=used, base=base)
    completed = finish(case)
    assert completed.assistant_text == case.normalized.assistant_text
    if used:
        from apps.live_control_server.services.rules_answer_presentation import project_rules_answer_context
        projected=project_rules_answer_context(completed,delivery_replay=True)
        assert (projected.base_context is not None) == base
        assert (projected.unclaimed_context is not None) != base
        projected.validate_answer(completed.assistant_text)
    with observe_storage() as replay_metrics:
        assert finish(case) == completed and len(case.writer_calls) == 1
    if not used:
        owner = replay_metrics["completion_locked_owner_validation"]
        assert owner.count == 1 and owner.failures == 0
        assert not {"completion_locked_proof_inputs", "completion_before_turn_write", "write_readback"} & replay_metrics.keys()
    assert (
        AgentConversationService().inspect_turn(
            world_id=case.turn.world_id, turn_id=case.turn.turn_id
        )
        == completed
    )
    assert AgentConversationService().list_turns(
        case.turn.world_id, case.turn.conversation_id
    ) == [completed]
    actual = (
        completed.base_projection.turn
        if used and base
        else completed
        if not used
        else None
    )
    if actual is not None:
        assert actual.completion == case.normalized.base_completion
        assert (
            actual.completion.answer_segments[0].object_id
            == case.turn.provenance.primary_work.object_id
        )
        assert actual.graph_context_execution.events[
            -1
        ].completion_sha256 == t.canonical_sha256(actual.completion)
    else:
        assert completed.base_projection.kind == "unclaimed"
        assert completed.base_projection.completion is None


@pytest.mark.parametrize(
    "mutation",
    [
        "work",
        "output",
        "trace",
        "outcome",
        "result",
        "no_proof",
        "rules_revision",
        "claim",
        "turn_cas",
    ],
)
def test_failed_native_acceptance_cannot_change_either_ledger(
    application_state_dsn, monkeypatch, mutation
):
    from application_state.storage_observation import observe_storage

    case = completed_input(application_state_dsn)
    if mutation == "work":
        case.work_proof = dict(case.work_proof, plan_markdown="Foreign body")
    elif mutation == "output":
        case.proof = case.proof.model_copy(
            update={"raw_output_json": case.proof.raw_output_json + " "}
        )
    elif mutation == "result":
        case.result = case.result.model_copy(update={"assistant_text": "Forged result"})
    elif mutation == "rules_revision":
        case.rules = case.rules.model_copy(update={"revision": case.rules.revision + 1})
    elif mutation in {"trace", "outcome", "claim"}:
        with psycopg.connect(case.dsn) as conn:
            if mutation == "trace":
                conn.execute(
                    "UPDATE agent.turn_context_trace SET payload=jsonb_set(payload,'{observations}',%s) WHERE turn_id=%s",
                    (Jsonb([]), case.turn.turn_id),
                )
            elif mutation == "outcome":
                payload = case.rules.execution.model_dump(mode="json", by_alias=True)
                payload["events"][-1]["output_sha256"] = "a" * 64
                conn.execute(
                    "UPDATE agent.turn_rules_execution SET payload=%s WHERE turn_id=%s",
                    (Jsonb(payload), case.turn.turn_id),
                )
            else:
                conn.execute(
                    "UPDATE agent.turn SET claim_expires_at=clock_timestamp()-interval '1 second' WHERE turn_id=%s",
                    (case.turn.turn_id,),
                )
    elif mutation == "turn_cas":
        from application_state.agent_conversation import repository

        monkeypatch.setattr(repository, "complete_claimed_turn", lambda *a, **k: None)
    before = snapshot(case)
    with observe_storage() as metrics, pytest.raises(
        (
            ApplicationStateValidationError,
            ApplicationStateConflictError,
            ApplicationStateIntegrityError,
        )
    ):
        if mutation == "no_proof":
            case.service.complete_turn(case.result)
        else:
            finish(case)
    assert snapshot(case) == before and len(case.writer_calls) == 1
    if mutation == "output":
        verification = metrics["native_completion_output_verification"]
        assert verification.count == verification.failures == 1
        assert "completion_binding_validation" not in metrics and "write_readback" not in metrics
        assert "completion_before_turn_write" not in metrics
    if mutation == "rules_revision":
        proof_inputs = metrics["completion_locked_proof_inputs"]
        assert proof_inputs.count == proof_inputs.failures == 1
        assert "native_completion_output_verification" not in metrics
        assert "completion_before_turn_write" not in metrics


def test_retained_native_authored_owner_cannot_be_rebound(application_state_dsn):
    case = completed_input(application_state_dsn)
    completed = finish(case)
    completion = completed.completion.model_dump(mode="json", by_alias=True)
    completion["answer_segments"][0]["object_id"] = "foreign-plan"
    graph = completed.graph_context_execution.model_dump(mode="json", by_alias=True)
    graph["events"][-1]["completion_sha256"] = t.canonical_sha256(completion)
    with psycopg.connect(case.dsn) as conn:
        conn.execute(
            "UPDATE agent.turn SET completion=%s,graph_context_execution=%s WHERE turn_id=%s",
            (Jsonb(completion), Jsonb(graph), case.turn.turn_id),
        )
    with pytest.raises(ApplicationStateIntegrityError):
        AgentConversationService().inspect_turn(
            world_id=case.turn.world_id, turn_id=case.turn.turn_id
        )


def test_object_only_mixed_native_review_remains_typed_without_approved_text():
    # Component/read boundary: Build controller activation is a separate gate.
    from tests.test_surface_native_collaboration import case as review_case, output
    from tests.test_surface_native_rules import producing_case, normalize
    from application_state.agent_conversation.native_writer import model_work_frame

    context, ledger, work = review_case("questions")
    frame = model_work_frame(context, ledger, **work)
    produced = producing_case(
        None,
        "build",
        context_record=(context, ledger),
        work_override=work,
        candidate_mutation=lambda candidate: candidate.update(
            base_output=output(frame)
        ),
    )
    context, ledger, rules, auth, proof, _capture, _kwargs = produced
    normalized = normalize(produced)
    assert normalized.composition.base_disposition == "unclaimed"
    result = t.TurnResult(
        world_id=work["world_id"],
        conversation_id=work["conversation_id"],
        turn_id=work["turn_id"],
        expected_revision=8,
        assistant_text="",
        completion=normalized.base_completion,
        producing_provider_attempt_id=auth.provider_attempt_id,
        claim_graph_event_ids={},
    )
    mixed = NativeRulesMixedTurnResultV1(
        schema="dmb_native_rules_mixed_turn_result_v1",
        scope=rules.scope,
        expected_turn_revision=8,
        expected_rules_revision=5,
        assistant_text=normalized.assistant_text,
        composition=normalized.composition,
        producing_provider_attempt_id=auth.provider_attempt_id,
        base_result=result,
        output_proof=proof,
    )
    _, binding = prepare_rules_acceptance(
        rules,
        normalized.composition,
        producing_provider_attempt_id=auth.provider_attempt_id,
        accepted_turn_revision=9,
        event_id=uuid4(),
    )
    event = t.CompletionBindingEventV1(
        kind="completion_binding",
        event_id=uuid4(),
        sequence=len(ledger.events),
        provider_attempt_id=auth.provider_attempt_id,
        completion_sha256=t.canonical_sha256(result.completion),
        claim_graph_event_ids={},
    )
    ledger = execution(
        context.context_receipt_sha256, ledger.policy, [*ledger.events, event]
    )
    now = datetime.now(timezone.utc)
    envelope = CompletedTurnEnvelopeV1(
        turn_id=work["turn_id"],
        conversation_id=work["conversation_id"],
        world_id=work["world_id"],
        idempotency_key=work["idempotency_key"],
        sequence=1,
        revision=9,
        status="completed",
        user_text=ledger.policy.action.intent.message,
        failure_code=None,
        provenance=work["provenance"],
        submitted_intent_fingerprint_v1=None,
        submitted_intent_fingerprint_v2=t.submitted_turn_intent_fingerprint_v2(
            ledger.policy.action.intent
        ),
        play_context_receipt=None,
        attempt=1,
        claim_expires_at=None,
        accepted_at=now,
        completed_at=now,
        updated_at=now,
    )
    retained = MixedCompletedTurnV1(
        schema="dmb_mixed_completed_turn_v1",
        envelope=envelope,
        assistant_text=mixed.assistant_text,
        accepted_binding=binding,
        accepted_binding_sha256=t.canonical_sha256(binding),
        base_projection=dict(
            kind="unclaimed",
            graph_context_receipt=context,
            graph_context_execution=ledger,
            completion=result.completion,
        ),
    )
    assert (
        MixedCompletedTurnV1.model_validate_json(
            retained.model_dump_json(by_alias=True)
        )
        == retained
    )
    assert (
        retained.base_projection.completion.collaboration
        == result.completion.collaboration
    )
    assert retained.accepted_binding.base_disposition == "unclaimed"
    from apps.live_control_server.services.rules_answer_presentation import project_rules_answer_context
    projected=project_rules_answer_context(retained,delivery_replay=True)
    assert projected.base_context is None
    assert projected.unclaimed_context.completion == retained.base_projection.completion
    assert not projected.unclaimed_context.completion.answer_segments
    projected.validate_answer(retained.assistant_text)

    dropped = retained.model_dump(mode="json", by_alias=True)
    dropped["base_projection"]["completion"] = None
    with pytest.raises(ValueError, match="completion|binding"):
        MixedCompletedTurnV1.model_validate_json(json.dumps(dropped))

    changed = retained.model_dump(mode="json", by_alias=True)
    changed["envelope"]["user_text"] = "Different admitted question"
    with pytest.raises(ValueError, match="request"):
        MixedCompletedTurnV1.model_validate_json(json.dumps(changed))


@pytest.mark.parametrize("used", [False, True], ids=["native-base", "mixed-rules"])
def test_oversized_admitted_request_completes_and_reloads(application_state_dsn, monkeypatch, used):
    from tests import test_surface_native_context as context_owner
    from tests.application_state import test_surface_native_writers as writer_helpers

    markdown = "# Work\n\nA retained short passage.\n\n" + "Unselected background material. " * 36_000
    monkeypatch.setattr(context_owner, "WORK_MARKDOWN", markdown)
    monkeypatch.setattr(writer_helpers, "WORK_MARKDOWN", markdown)
    from tests.application_state import test_surface_native_decisions as decisions

    # Keep this synthetic byte-counting fixture about post-capture proof. Its
    # explicit test allowance does not claim or change real-provider capacity.
    monkeypatch.setattr(writer_helpers, "sdk_case", lambda *a, **kw:
        decisions.sdk_case(*a, **kw, context_window_limit=8_000_000))
    case = completed_input(application_state_dsn, used=used)
    assert len(case.prepared.body) > 1_050_000
    completed = finish(case)
    assert completed.assistant_text == case.normalized.assistant_text
    assert len(case.writer_calls) == 1
    assert finish(case) == completed
    assert AgentConversationService().inspect_turn(world_id=case.turn.world_id,
        turn_id=case.turn.turn_id) == completed



@pytest.mark.parametrize("gap", ["an unbound paraphrase", "occupied space"])
def test_mixed_cited_answer_keeps_generic_gap_on_reopen(application_state_dsn, published_lane, gap):
    from dataclasses import replace

    from application_state.agent_conversation.plan_jev_rules_lookup import rules_candidate
    from apps.live_control_server.services.plan_jev_driver import PlanJevDriver
    from tests.application_state.test_surface_native_acquisition import host, record_candidates
    from tests.application_state.test_surface_native_decisions import sdk_case
    from tests.application_state.test_surface_native_writers import acquire_rules
    from tests.test_native_plan_statements import query
    from tests.test_surface_native_writer import published_case

    context, record = published_case("plan", published_lane)
    record = execution(context.context_receipt_sha256, record.policy)
    query_context, result = query(published_lane, scope_mode="world")

    question = "Can I end my move in an occupied space?"

    def acquire(case):
        bound_query = replace(query_context, query=case.turn.graph_context_receipt.native_query)
        with host(case, query_context=bound_query) as adapter:
            driver = PlanJevDriver(adapter)
            driver._read_native("statement", [m.statement_id for m in result.matches])
            driver._read_native("assertion", [m.assertion_id for m in result.assertion_matches])

    acquired = sdk_case(application_state_dsn, context_record=(context, record), native="current",
        acquisitions=((record_candidates, acquire), (lambda case: (rules_candidate(),), acquire_rules)),
        question=question)

    def cited_rows(case):
        handle = case.frame["native_assertions"]["assertions"][0]["assertion_handle"]
        return [dict(kind="native_assertion_claim", text="The Graph preserves a provisional report.",
                     assertion_handles=[handle])]

    case = completed_input(application_state_dsn, used=True, acquired=acquired,
        answer_rows=cited_rows, gaps=[{"question_phrase": gap}])
    base = case.normalized.base_completion
    assert base.native_assertion_citations
    assert any(getattr(s, "code", None) == "missing_requested_details" for s in base.answer_segments)
    assert not any(getattr(s, "question_phrase", None) for s in base.answer_segments)
    assert f"do not establish: “{gap}”" not in case.normalized.assistant_text
    completed = finish(case)
    assert finish(case) == completed
    assert AgentConversationService().inspect_turn(world_id=case.turn.world_id,
        turn_id=case.turn.turn_id) == completed


@pytest.mark.parametrize("interrupted", [False, True])
def test_opening_validation_reuses_terminal_failure_only(application_state_dsn, monkeypatch, interrupted):
    from application_state.agent_conversation import repository as repo
    from application_state.agent_conversation.types import TurnFailure

    case = completed_input(application_state_dsn)
    turn = case.turn
    scope = turn.world_id, turn.conversation_id
    cache = repo._validated_opening_turn
    cache.cache_clear()
    try:
        case.service.list_turns(*scope, opening=True)
        assert cache.cache_info().misses == 0
        failed = case.service.fail_turn(TurnFailure(
            world_id=turn.world_id, conversation_id=turn.conversation_id, turn_id=turn.turn_id,
            expected_revision=turn.revision, failure_code="delivery_failed"), interrupted=interrupted)
        first, = case.service.list_turns(*scope, opening=True)
        assert first == failed and cache.cache_info().misses == 1
        assert case.service.opening_context(*scope) == ([], None, None)
        assert cache.cache_info().hits == 1
        first.graph_context_execution.events.clear()
        assert case.service.list_turns(*scope, opening=True) == [failed]
        assert cache.cache_info().hits == 2
        page = repo._turn_page_inputs

        def changed(*args, **kwargs):
            rows, refs, proposals, more = page(*args, **kwargs)
            rows[0]["failure_code"] = "different_failure"
            return rows, refs, proposals, more

        monkeypatch.setattr(repo, "_turn_page_inputs", changed)
        updated, = case.service.list_turns(*scope, opening=True)
        assert updated.failure_code == "different_failure"
        assert cache.cache_info().misses == 2
    finally:
        cache.cache_clear()


def test_opening_validation_reuses_only_exact_native_inputs(application_state_dsn, monkeypatch):
    from application_state.agent_conversation import repository as repo

    case = completed_input(application_state_dsn)
    completed = finish(case)
    service = AgentConversationService()
    read = service.list_turns
    scope = completed.world_id, completed.conversation_id
    cache = repo._validated_opening_turn
    cache.cache_clear()
    try:
        first, = read(*scope, opening=True)
        assert first == completed and cache.cache_info().misses == 1
        hits = cache.cache_info().hits
        from application_state.agent_conversation.service import reuse_turn_connection
        from application_state.storage_observation import observe_storage
        def reject_turn_copy(self, **kwargs):
            pytest.fail("Dialogue projection copied a complete Turn")

        with monkeypatch.context() as patch, reuse_turn_connection(), observe_storage() as metrics:
            patch.setattr(type(completed), "model_copy", reject_turn_copy)
            dialogue = service.list_build_dialogue(*scope)
        assert metrics["connection"].count == 1
        assert metrics["commit"].count == 1
        assert dialogue[0]["assistant"] == completed.assistant_text
        assert cache.cache_info().hits == hits + 1
        first.completion.answer_segments.clear()
        again, = read(*scope, opening=True)
        assert again == completed and cache.cache_info().hits == 2
        again.graph_context_execution.events.clear()
        assert read(*scope, opening=True) == [completed]
        before = cache.cache_info()
        assert read(*scope) == [completed]
        assert cache.cache_info() == before
        # Valid JSON whitespace changes wire size without changing the turn.
        encode = repo.to_json
        for size in (80 * 1024, 80 * 1024 + 1):
            def padded(value, *, width=size, **kwargs):
                wire = encode(value, **kwargs)
                if isinstance(value, dict) and "provenance" in value and "completion" in value:
                    assert len(wire) < width
                    return wire.ljust(width)
                return wire

            with monkeypatch.context() as patch:
                patch.setattr(repo, "to_json", padded)
                assert read(*scope, opening=True) == [completed]
                assert read(*scope, opening=True) == [completed]
            if size == 80 * 1024:
                assert cache.cache_info().misses == before.misses + 1
                assert cache.cache_info().hits == before.hits + 1
                before = cache.cache_info()
            else:
                assert cache.cache_info() == before

        page = repo._turn_page_inputs

        def changed(*args, **kwargs):
            rows, refs, proposals, more = page(*args, **kwargs)
            rows[0]["assistant_text"] = "Mismatched answer"
            return rows, refs, proposals, more

        monkeypatch.setattr(repo, "_turn_page_inputs", changed)
        with pytest.raises(ApplicationStateIntegrityError):
            read(*scope, opening=True)
        assert cache.cache_info().misses == before.misses + 1
    finally:
        cache.cache_clear()


@pytest.mark.parametrize("used, pending", [(False, False), (True, False), (False, True)])
def test_resolved_preview_uses_saved_excerpt_only_for_ordered_answers(
    application_state_dsn, monkeypatch, used, pending,
):
    from types import SimpleNamespace
    from apps.live_control_server.services.native_rules_runtime import NativeRulesRuntime
    from apps.live_control_server.services.plan_jev_rules_runtime import PlanRulesRuntime

    case = completed_input(application_state_dsn, used=used)
    events = []
    runtime = object.__new__(NativeRulesRuntime)
    runtime.record = case.rules
    runtime.graph_enabled = False
    runtime.last_provider = {"providerAttemptId": str(case.auth.provider_attempt_id)}
    runtime.last_prepared_json = case.proof.prepared_request_json
    runtime.adapter = SimpleNamespace(
        producing_provider_attempt_id=case.auth.provider_attempt_id,
        context_capture=SimpleNamespace(
            trace=SimpleNamespace(model_dump=lambda **kw: case.trace),
            answer_context=lambda text: events.append(("context", text)),
        ),
        service=case.service,
    )
    owner = object.__new__(PlanRulesRuntime)
    owner.authoring = None
    owner.adapter = runtime.adapter
    owner._initialize = lambda: runtime
    if pending:
        from application_state.agent_conversation import native_execution, native_rules_output, revision_output

        # Isolate the publication gate after normalization and before current access.
        turn = case.turn.model_copy(update={
            "graph_context_execution": native_execution.BuildPendingExecutionV1.model_construct(),
        })
        monkeypatch.setattr(revision_output, "eligible", lambda execution: False)
        monkeypatch.setattr(native_rules_output, "normalize_unused_native_output", lambda *args, **kw: (
            case.normalized.base_completion, {}, case.normalized.assistant_text, None,
        ))

        def deny():
            events.append(("access", "denied"))
            raise PermissionError("source access revoked")

        def settle(result, *, authorize_current_access, **kwargs):
            authorize_current_access()

        runtime.adapter.pending_build_access = deny
        monkeypatch.setattr(case.service, "complete_pending_native_base_turn", settle)
        with pytest.raises(PermissionError, match="source access revoked"):
            owner.complete(turn, case.capture, work_proof=case.work_proof,
                           preview=lambda text: events.append(("preview", text)))
        assert events == [("context", case.normalized.assistant_text), ("access", "denied")]
        return
    result = owner.complete(case.turn, case.capture, work_proof=case.work_proof,
                            preview=lambda text: events.append(("preview", text)))
    assert result.assistant_text == case.normalized.assistant_text
    assert events == [(kind, result.assistant_text) for kind in (["context"] if used else ["context", "preview"])]


@pytest.mark.parametrize("used", [False, True])
def test_projected_opening_matches_history_without_lending_turns(application_state_dsn, monkeypatch, used):
    from application_state.agent_conversation import repository as repo
    from application_state.agent_conversation.dialogue_projection import opening_dialogue
    from application_state.agent_conversation.native_plan_opening import prior_graph_save
    from application_state.errors import ApplicationStateNotFoundError

    case = completed_input(application_state_dsn, used=used)
    finish(case)
    service = AgentConversationService()
    scope = case.turn.world_id, case.turn.conversation_id
    turns = service.list_turns(*scope, opening=True)
    expected = (*opening_dialogue(turns, world_id=scope[0], conversation_id=scope[1]), prior_graph_save(turns))
    result = service.opening_context(*scope)
    assert result == expected
    result[0][0]["content"] = "caller change"
    assert service.opening_context(*scope) == expected
    assert service.list_turns(*scope, opening=True) == turns
    assert service.opening_context(*scope, before_sequence=1) == ([], None, None)
    with pytest.raises(ApplicationStateNotFoundError):
        service.opening_context(scope[0], uuid4())

    if not used:
        page = repo._turn_page_inputs

        def changed(*args, **kwargs):
            rows, refs, proposals, more = page(*args, **kwargs)
            rows[0]["assistant_text"] = "Mismatched answer"
            return rows, refs, proposals, more

        monkeypatch.setattr(repo, "_turn_page_inputs", changed)
        with pytest.raises(ApplicationStateIntegrityError):
            service.opening_context(*scope)
