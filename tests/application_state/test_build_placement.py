"""Selection, page and paragraph targets stay separate in the shared World turn."""
from uuid import uuid4

import pytest

from application_state.agent_conversation.build_placement import BuildPlacement
from application_state.agent_conversation.native_retrieval import NativeRetrievalSelectedV1
from application_state.agent_conversation.surface_action_catalog import (
    ADVENTURE_EDIT, BUILD_EDIT, BUILD_EDIT_WITH_SOURCE, EDITABLE_CHAT,
)
from application_state.build_proposal.prose_catalog import freeze_build_prose_catalog
from application_state.build_proposal.types import BuildWriteCapability
from tests.test_build_prose_catalog import captured_page


def event(choice):
    return NativeRetrievalSelectedV1(event_id=uuid4(), sequence=2, decision_request_id=uuid4(),
        controller_attempt_id=uuid4(), controller_envelope_sha256="a"*64, controller_response_sha256="b"*64,
        context_receipt_sha256="c"*64, execution_policy_sha256="d"*64, parent_request_sha256="e"*64,
        selected_handles=[], world_action=choice,
        operation="discover_more" if choice == BUILD_EDIT_WITH_SOURCE else "finish_retrieval")


def capture(page, *, selection=False, catalog=True):
    basis, editor, draft = page
    size = freeze_build_prose_catalog(basis, editor, draft).editor_size
    if selection:
        basis = dict(basis.model_dump(), selection=dict(end=5, text="West"))
    return BuildWriteCapability(basis=basis, boundary_editor_json=editor if catalog and not selection else None,
        page_end_offer=dict(end=size), page_body_offer=dict(end=size), draft_markdown=draft,
        expected_pointer_revision=1, idempotency_key=uuid4(), conversation_id=uuid4())


def offer(editor, choice=BUILD_EDIT):
    dialogue = [dict(role=role, content=str(i)+"x"*1300) for i in range(4) for role in ("user", "assistant")]
    placement = BuildPlacement(event(choice), editor, question="Make that change.", title="Shores", dialogue=dialogue)
    request = placement.request
    assert request.state["dialogue_reference"] == [dict(row, content=row["content"][:1200]) for row in dialogue[-6:]]
    assert not {"work", "requested_work", "confirmed_work"} & {q.name for q in request.questions}
    for hidden in (editor.basis.world_id, editor.basis.document_id, editor.basis.editor_sha256,
                   str(editor.conversation_id), str(editor.idempotency_key), "editor_json", "selection_generation"):
        assert hidden not in request.model_dump_json()
    return placement


@pytest.mark.parametrize("choice", [BUILD_EDIT, BUILD_EDIT_WITH_SOURCE])
def test_paragraph_requires_one_match_and_complete_answers(captured_page, choice):
    placement = offer(capture(captured_page), choice)
    votes = {q.name:"exclude" for q in placement.request.questions}
    votes.update(target="paragraph", relation="after", scope="unscoped", text0="include")
    assert placement.resolve(votes) is None
    assert placement.resolve(dict(votes, scope="named")) is None
    for i in range(2):
        qualified = dict(votes, scope="named", **{f"scope{i}": "include"})
        assert placement.resolve(qualified) == placement.catalog.target(f"passage{i+1}", "insert_after")
        assert placement.resolve(dict(qualified, relation="unresolved")) is None
        assert placement.resolve(dict(qualified, target="caret")) is None
    for invalid in ({}, dict(votes, text0="other"), dict(votes, text1="include")):
        with pytest.raises(ValueError, match="offered"):
            placement.resolve(invalid)


@pytest.mark.parametrize("key", ["caret", "page_end", "page_body"])
def test_catalog_cannot_default_while_scope_is_unresolved(captured_page, key):
    placement = offer(capture(captured_page))
    votes = {q.name:"exclude" for q in placement.request.questions}
    votes.update(target=key, relation="unresolved", scope="unscoped")
    assert placement.resolve(votes) == key
    for scope in ("unresolved", "named"):
        assert placement.resolve(dict(votes, scope=scope)) is None


def test_selection_cannot_broaden_to_page_extent(captured_page):
    placement = offer(capture(captured_page, selection=True))
    assert placement.request.state["selected_passage"] == "West"
    assert "moon" not in placement.request.model_dump_json()
    assert placement.resolve(dict(target="selection")) == "selection"
    assert placement.resolve(dict(target="unresolved")) is None
    for key in ("page_end", "page_body", "caret", "paragraph"):
        with pytest.raises(ValueError, match="offered"):
            placement.resolve(dict(target=key))


def test_only_offered_targets_and_original_choice(captured_page):
    editor = capture(captured_page, catalog=False)
    placement = offer(editor)
    for key in ("page_end", "page_body", "caret"):
        assert placement.resolve(dict(target=key)) == key
    narrow = offer(editor.model_copy(update=dict(page_end_offer=None, page_body_offer=None)))
    for key in ("page_end", "page_body", "paragraph", "selection"):
        with pytest.raises(ValueError, match="offered"):
            narrow.resolve(dict(target=key))
    for choice in (None, EDITABLE_CHAT, ADVENTURE_EDIT):
        with pytest.raises(ValueError, match="selected Build"):
            offer(editor, choice)
    with pytest.raises(ValueError, match="own World"):
        NativeRetrievalSelectedV1.model_validate(dict(event(BUILD_EDIT).model_dump(), operation="discover_more"))
