import json
from hashlib import sha256
from uuid import UUID

import pytest

from application_state.build_proposal.image_placement import BuildGeneratedImagePlacement
from application_state.build_proposal.prose_catalog import freeze_build_prose_catalog
from application_state.build_proposal.types import BuildProposalBasis
from application_state.errors import ApplicationStateConflictError


@pytest.fixture
def postimage():
    paragraphs = [
        {"type": "paragraph", "content": [{"type": "text", "text": "The roof is copper."}]},
        {"type": "paragraph", "content": [{"type": "text", "text": "Keep this paragraph."}]},
    ]
    protected_list = {"type": "bulletList", "content": [
        {"type": "listItem", "content": [
            {"type": "paragraph", "content": [{"type": "text", "text": "Keep the bell quiet."}]}
        ]}
    ]}
    editor = json.dumps({"type": "doc", "content": [*paragraphs, protected_list]})
    draft = "The roof is copper.\n\nKeep this paragraph.\n\n- Keep the bell quiet.\n"
    digest = sha256(draft.encode()).hexdigest()
    basis = BuildProposalBasis(
        world_id="test", document_id="test-page", registry_revision=1,
        content_sha256=digest, visibility="internal", caret=1, draft_sha256=digest,
        editor_sha256=sha256(editor.encode()).hexdigest(), draft_generation=0,
        selection_generation=0,
    )
    boundary = freeze_build_prose_catalog(basis, editor, draft).target("passage1", "insert_after")
    asset = UUID("34ddb176-487b-4efc-b01b-a8950a49446b")
    placement = BuildGeneratedImagePlacement(
        basis=basis, boundary=boundary, asset_id=asset, alt="Roof [at] dusk",
        conversation_id=UUID("423a5099-54be-4526-aef6-48dc80265c20"), pointer_revision=1,
        anchor_text="The roof is copper.",
    )
    inserted = {"type": "paragraph", "content": [{"type": "mediaImage", "attrs": {
        "assetId": str(asset), "alt": placement.alt, "width": None, "collapsed": None,
    }}]}
    after = {"type": "doc", "content": [paragraphs[0], inserted, paragraphs[1], protected_list]}
    markdown = f"The roof is copper.\n\n![Roof \\[at\\] dusk](dmb-media:{asset})\n\nKeep this paragraph.\n\n- Keep the bell quiet.\n"
    return placement, editor, draft, after, markdown


@pytest.mark.parametrize("changed", [False, True])
def test_saved_image_page_proves_escaped_markdown_against_frozen_editor(postimage, monkeypatch, changed):
    from types import SimpleNamespace

    from application_state.agent_conversation.service import AgentConversationService
    from application_state.content import pages, repository

    placement, editor, draft, _, _ = postimage
    saved = draft.replace("Keep the bell quiet.", r"Keep the bell quiet\.").rstrip("\n")
    if changed:
        saved = saved.replace("Keep the bell", "Move the bell")
    basis = placement.basis.model_copy(update={"content_sha256": sha256(saved.encode()).hexdigest()})
    state = SimpleNamespace(
        page=SimpleNamespace(status="active", object_revision=basis.registry_revision, work_object_id="page"),
        metadata=SimpleNamespace(visibility_state="internal"),
    )
    monkeypatch.setattr(pages, "_state", lambda *args, **kwargs: state)
    monkeypatch.setattr(pages, "_committed_snapshot", lambda *_: SimpleNamespace(
        revision=SimpleNamespace(content_sha256=basis.content_sha256, markdown=saved),
    ))
    monkeypatch.setattr(repository, "get_working_copy", lambda *_: None)
    exact = SimpleNamespace(boundary_editor_json=editor)
    validate = AgentConversationService._require_generated_image_saved_page
    if changed:
        with pytest.raises(ApplicationStateConflictError, match="editor differs"):
            validate(object(), basis, exact)
    else:
        validate(object(), basis, exact)


def test_exact_managed_image_between_unchanged_paragraphs(postimage):
    placement, editor, draft, after, markdown = postimage
    placement.require_postimage(editor, draft, json.dumps(after), markdown)


@pytest.mark.parametrize("mutation", ["asset", "location", "neighbor_editor", "neighbor_markdown", "stale_capture"])
def test_postimage_refuses_substitution_or_other_edits(postimage, mutation):
    placement, editor, draft, after, markdown = postimage
    match mutation:
        case "asset":
            markdown = markdown.replace(str(placement.asset_id), "fed98776-188f-40a2-a495-55a781404b1a")
        case "location":
            after["content"].append(after["content"].pop(1))
        case "neighbor_editor":
            after["content"][2]["content"][0]["text"] = "Changed."
        case "neighbor_markdown":
            markdown = markdown.replace("Keep this paragraph.", "Changed.")
        case "stale_capture":
            editor += " "
    with pytest.raises(ApplicationStateConflictError):
        placement.require_postimage(editor, draft, json.dumps(after), markdown)


def test_generated_image_completion_requires_its_acknowledged_boundary(postimage):
    from types import SimpleNamespace
    from uuid import uuid4

    from application_state.agent_conversation import types as ledger
    from application_state.agent_conversation.native_completion import _join_build_generated_image_completion
    from application_state.agent_conversation.native_execution import NativeBuildActionV1

    placement, _, _, _, _ = postimage
    producer = uuid4()
    digest = "a" * 64
    completion = ledger.BuildGeneratedImageCompletionV1(
        context_receipt_sha256=digest, disposition="ready", placement=placement,
    )
    opening = ledger.BuildRequestedWorkResolutionV1(
        kind="build_requested_work_resolved_v1", sequence=0, event_id=uuid4(),
        controller_attempt_id=producer, requested_work="place_generated_image",
        controller_envelope_sha256=digest, controller_response_sha256=digest,
        machine_request_id="placement-request", operation="propose_build_insertion",
        broker_operation_id="placement-operation", capability_sha256=digest, arguments_sha256=digest,
        intent_family="create", menu_sha256=digest, resolver_sha256=digest,
        response_capabilities_sha256=digest,
        paragraph_placement=ledger.BuildBoundaryResolution(disposition="unique", target=placement.boundary),
        resolution={"source_scope": "anchored", "barrier": None},
    )
    assert ledger.BuildRequestedWorkResolutionV1.model_validate_json(opening.model_dump_json()) == opening
    binding = ledger.BuildGeneratedImageCompletionBindingV1(
        kind="build_generated_image_completion_binding_v1", event_id=uuid4(), sequence=1,
        provider_attempt_id=producer, completion_sha256=ledger.canonical_sha256(completion),
        claim_graph_event_ids={}, opening_event_id=opening.event_id,
    )
    execution = SimpleNamespace(
        policy=SimpleNamespace(action=NativeBuildActionV1.model_construct(
            write_capability=SimpleNamespace(
                basis=placement.basis, conversation_id=placement.conversation_id,
                expected_pointer_revision=placement.pointer_revision,
            ),
        )),
        events=[opening, binding],
    )
    receipt = SimpleNamespace(context_receipt_sha256=digest)
    _join_build_generated_image_completion(completion, receipt, execution, producer, {})

    with pytest.raises(ValueError, match="acknowledged Build choice"):
        _join_build_generated_image_completion(completion, receipt, execution, uuid4(), {})
    execution.events[0] = opening.model_copy(update={"paragraph_placement": None})
    with pytest.raises(ValueError, match="captured page or paragraph"):
        _join_build_generated_image_completion(completion, receipt, execution, producer, {})


def test_review_text_cannot_differ_from_its_offered_paragraph(postimage):
    placement, _, _, _, _ = postimage
    with pytest.raises(ValueError, match="must match the offered paragraph"):
        BuildGeneratedImagePlacement.model_validate(
            placement.model_dump() | {"anchor_text": "A different paragraph."},
        )


@pytest.mark.parametrize("mode", ["verified", "stale_pointer", "substituted_asset"])
def test_apply_owner_checks_current_scope_before_accepting_postimage(postimage, monkeypatch, mode):
    from contextlib import nullcontext
    from types import SimpleNamespace
    from unittest.mock import Mock

    from application_state.agent_conversation import service as conversation
    from application_state.agent_conversation.types import BuildGeneratedImageCompletionV1
    from application_state.build_proposal.images import BuildImageService

    placement, editor, draft, after, markdown = postimage
    capability = SimpleNamespace(boundary_editor_json=editor, draft_markdown=draft)
    turn = SimpleNamespace(
        status="completed", conversation_id=placement.conversation_id, sequence=4,
        completion=BuildGeneratedImageCompletionV1(
            context_receipt_sha256="a" * 64, disposition="ready", placement=placement,
        ),
        provenance=SimpleNamespace(surface_id="build", primary_work=SimpleNamespace(
            kind="build", object_id=placement.basis.document_id,
        )),
        graph_context_execution=SimpleNamespace(policy=SimpleNamespace(action=SimpleNamespace(
            write_capability=capability,
        ))),
    )
    conn = object()
    service = conversation.AgentConversationService()
    monkeypatch.setattr(service, "_transaction", lambda _: nullcontext(conn))
    monkeypatch.setattr(conversation, "_ready_dsn", lambda: None)
    monkeypatch.setattr(conversation.repo, "lock_turn", lambda *_: turn)
    monkeypatch.setattr(conversation, "_lock_pointer", lambda *_: SimpleNamespace(
        active_conversation_id=placement.conversation_id,
        revision=placement.pointer_revision + (mode == "stale_pointer"),
    ))
    monkeypatch.setattr(service, "_require_generated_image_saved_page", lambda *_: None)
    asset = "a substituted ID" if mode == "substituted_asset" else placement.asset_id
    resolver = Mock(return_value=(asset, placement.alt))
    monkeypatch.setattr(BuildImageService, "resolve_conversation_image", resolver)
    admit = Mock()
    def validate():
        service.validate_build_generated_image_application(
            world_id=placement.basis.world_id, turn_id=placement.asset_id,
            after_editor_json=json.dumps(after), after_draft=markdown,
            owner="owner", asset_owner="world-media", admit=admit,
        )
    if mode == "verified":
        validate()
        assert admit.call_count == 2
        assert resolver.call_args.kwargs["conn"] is conn
    else:
        with pytest.raises(ApplicationStateConflictError):
            validate()
        assert admit.call_count == (0 if mode == "stale_pointer" else 1)


def test_serving_placement_menu_preserves_the_prior_intentional_build_contract():
    from application_state.agent_conversation import build_intentional_response as contract

    prior = contract.IMAGE_DIRECTION_MENU_DIGEST
    assert contract.known_semantics(prior, contract.IMAGE_DIRECTION_RESOLVER_DIGEST)
    assert contract.known_semantics(contract.MENU_DIGEST, contract.RESOLVER_DIGEST)
    assert "place_generated_image" not in contract._menu_work(prior)
    assert contract._menu_work(contract.MENU_DIGEST)["place_generated_image"].operation == "propose_build_insertion"
    assert "choose prepare_image even when the author says not to generate yet" in contract.decision_instructions(prior)
