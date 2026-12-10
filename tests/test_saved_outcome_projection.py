"""Canonical attachments derive from validated completion types."""

from uuid import uuid4

from application_state.agent_conversation import types as t
from application_state.agent_conversation.collaboration import ProposedQuestion, ProposedQuestions
from application_state.agent_conversation.native_completion import SurfaceNativeCompletionV1
from application_state.agent_conversation.native_plan_graph_need import NativePlanGraphClarificationCompletionV1
from application_state.agent_conversation.saved_outcome import project_saved_turn


def _project(surface, completion, *, assistant_text, **options):
    """The repository owns receipt and execution validation before projection."""
    world_id = "projection-world"
    origin = t.TurnProvenance(
        world_id=world_id,
        surface_resolution="resolved",
        surface_id=surface,
        primary_work=t.HistoricalReference(
            resolution="resolved", kind=surface, object_id=f"{surface}-origin",
            revision="saved-origin-revision",
        ),
        selected_object=t.HistoricalReference(resolution="absent"),
    )
    turn = t.Turn.model_construct(
        turn_id=uuid4(), conversation_id=uuid4(), world_id=world_id, idempotency_key=uuid4(),
        sequence=4, revision=3,
        status="completed", user_text="Original question", assistant_text=assistant_text,
        failure_code=None, provenance=origin, completion=completion,
    )
    saved = project_saved_turn(
        turn, client_turn_id="ordinary-client-key", retry_context=None, retry_lineage=None, **options,
    )
    assert saved["provenance"] == origin.model_dump(mode="json")
    assert saved["trace_ref"] == {"turn_id": str(turn.turn_id)}
    assert saved["client_turn_id"] == "ordinary-client-key"
    assert saved["assistant_text"] == assistant_text
    assert "graph_context_execution" not in saved
    return saved


def test_build_choices_keep_continuations_and_original_page():
    completion = SurfaceNativeCompletionV1(
        surface_id="build",
        context_receipt_sha256="1" * 64,
        producing_provider_attempt_id=uuid4(),
        answer_context_status="discussion",
        answer_segments=[],
        collaboration=ProposedQuestions(kind="questions", questions=[
            ProposedQuestion(text="Who should lead the defense?", options=("Scout", "Captain")),
        ]),
        contextual_choice_requests=("Name the scout", "Name the captain"),
        saved_source_citations=[], native_body_citations=[], native_clause_citations=[],
        native_assertion_citations=[],
    )
    saved = _project("build", completion, assistant_text=None)
    descriptor = next(item["value"] for item in saved["attachments"] if item["kind"] == "reply_object")
    assert descriptor == {
        "kind": "questions",
        "questions": [{"text": "Who should lead the defense?", "options": ["Scout", "Captain"]}],
        "continuations": ["Name the scout", "Name the captain"],
        "source": {
            "world_id": saved["world_id"], "conversation_id": saved["conversation_id"],
            "turn_id": saved["turn_id"], "document_id": "build-origin", "surface_id": "build",
        },
    }


def test_build_authoring_acknowledgement_exposes_saved_action_id():
    action_id = uuid4()
    completion = t.BuildAuthoringCompletionV1(
        context_receipt_sha256="1" * 64, action_id=action_id,
        reservation_sha256="2" * 64, proposal_result_sha256="3" * 64,
        provider_attempt_id=uuid4(), envelope_sha256="4" * 64,
        answer_segments=[t.PlanWorldGraphConnectiveSegmentV1(
            kind="connective", text=t.BUILD_PROPOSAL_READY_TEXT,
        )],
    )
    saved = _project("build", completion, assistant_text=t.BUILD_PROPOSAL_READY_TEXT)
    assert {
        "kind": "action", "family": "build_authoring",
        "action_id": str(action_id), "turn_id": saved["turn_id"],
    } in saved["attachments"]


def test_plan_scope_clarification_is_actionable_without_execution_record():
    completion = NativePlanGraphClarificationCompletionV1(
        context_receipt_sha256="1" * 64, observation_event_id=uuid4(),
    )
    question = completion.answer_segments[0].text
    saved = _project("plan", completion, assistant_text=question)
    assert {
        "kind": "clarification", "family": "plan_graph_scope",
        "question": question, "turn_id": saved["turn_id"],
    } in saved["attachments"]


def test_play_projects_recorded_graph_and_run_source_references():
    context_digest = "1" * 64
    play_source_id = "play-source:" + "2" * 64
    play_segment = t.PlayContextClaimV1(
        kind="play_context_claim", text="The Run notes describe a broken gate.",
        source_ids=[play_source_id],
    )
    graph_segment = t.PlanWorldGraphClaimSegmentV1(
        kind="graph_claim", claim_id="claim-1", text="A scout opened it.",
        target_kind="assertion", target_id="assertion-1", graph_revision="graph-1",
        evidence_ref_ids=["source-evidence-1"],
    )
    complete = t.PlayWorldGraphCompletionV1(
        context_receipt_sha256=context_digest, answer_basis="play_sources_plus_world_graph",
        answer_context_status="graph_grounded",
        answer_segments=[play_segment, graph_segment],
        citation_map=t.PlanWorldGraphCitationMapV2(
            context_receipt_sha256=context_digest,
            entries=[t.PlanWorldGraphCitationV2(
                claim_id=graph_segment.claim_id, target_kind=graph_segment.target_kind,
                target_id=graph_segment.target_id, graph_revision=graph_segment.graph_revision,
                evidence_ref_ids=graph_segment.evidence_ref_ids, source_opened=False,
                source_read_ids=[],
            )],
        ),
    )
    saved = _project("play", complete, assistant_text=f"{play_segment.text}\n{graph_segment.text}")
    assert [item for item in saved["attachments"] if item["kind"] == "citation"] == [
        {"kind": "citation", "family": "play_source", "segment_index": 0,
         "source_ids": [play_source_id], "turn_id": saved["turn_id"]},
        {"kind": "citation", "family": "graph_evidence", "claim_id": "claim-1",
         "evidence_ref_ids": ["source-evidence-1"], "turn_id": saved["turn_id"]},
    ]
