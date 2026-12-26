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
    assert request.state["dialogue_reference"] == dialogue
    assert not {"work", "requested_work", "confirmed_work"} & {q.name for q in request.questions}
    for hidden in (editor.basis.world_id, editor.basis.document_id, editor.basis.editor_sha256,
                   str(editor.conversation_id), str(editor.idempotency_key), "editor_json", "selection_generation"):
        assert hidden not in request.model_dump_json()
    return placement


@pytest.mark.parametrize("choice", [BUILD_EDIT, BUILD_EDIT_WITH_SOURCE])
def test_paragraph_requires_one_match_and_complete_answers(captured_page, choice):
    placement = offer(capture(captured_page), choice)
    votes = {q.name:"exclude" for q in placement.request.questions}
    votes.update(target="after", scope="unscoped", text0="include")
    assert placement.resolve(votes) is None
    assert placement.resolve(dict(votes, scope="named")) is None
    for i in range(2):
        qualified = dict(votes, scope="named", **{f"scope{i}": "include"})
        assert placement.resolve(qualified) == placement.catalog.target(f"passage{i+1}", "insert_after")
        assert placement.resolve(dict(qualified, target="unresolved")) is None
        assert placement.resolve(dict(qualified, target="caret")) is None
    for invalid in ({}, dict(votes, text0="other"), dict(votes, text1="include")):
        with pytest.raises(ValueError, match="offered"):
            placement.resolve(invalid)


@pytest.mark.parametrize("key", ["caret", "page_end", "page_body"])
def test_catalog_cannot_default_while_scope_is_unresolved(captured_page, key):
    placement = offer(capture(captured_page))
    votes = {q.name:"exclude" for q in placement.request.questions}
    votes.update(target=key, scope="unscoped")
    assert "relation" not in votes
    assert placement.resolve(votes) == key
    for scope in ("unresolved", "named"):
        assert placement.resolve(dict(votes, scope=scope)) is None


def test_selection_cannot_broaden_to_page_extent(captured_page):
    placement = offer(capture(captured_page, selection=True))
    assert placement.request.state["selected_passage"] == "West"
    assert "moon" not in placement.request.model_dump_json()
    assert placement.resolve(dict(target="selection")) == "selection"
    assert placement.resolve(dict(target="unresolved")) is None
    for key in ("page_end", "page_body", "caret", "before", "after"):
        with pytest.raises(ValueError, match="offered"):
            placement.resolve(dict(target=key))


@pytest.mark.parametrize("target", ["page_body", "page_end", "before", "caret"])
def test_world_reservation_retains_only_chosen_location(captured_page, target):
    from types import SimpleNamespace
    from application_state.agent_conversation import types as t
    from application_state.agent_conversation.build_reservation import BuildReservation, argument_digest
    from application_state.agent_conversation.native_execution import NativeWorldActionV1

    client = uuid4()
    if target in ("page_end", "caret"):
        from tests.test_build_prose_catalog import digest
        original, tree, markdown = captured_page
        long_heading = "West" + " coast" * 240
        tree = tree.replace("West", long_heading)
        markdown = markdown.replace("West", long_heading)
        original = original.model_copy(update=dict(editor_sha256=digest(tree), draft_sha256=digest(markdown)))
        captured_page = original, tree, markdown
    editor = capture(captured_page)
    basis = editor.basis
    editor.idempotency_key = t.world_turn_key(basis.world_id, str(client))
    intent = t.WorldQuestionIntentV1(world_id=basis.world_id, surface_id="build", surface_instance_id="open-page",
        client_work_state="none", message="Propose this change.", client_thread_id="conversation",
        origin_work=dict(work=dict(kind="build", object_id=basis.document_id, expected_revision=basis.registry_revision,
                                   expected_content_sha256=basis.content_sha256)),
        graph_request=dict(mode="world", world_id=basis.world_id, focus=dict(kind="none")))
    opening = event(BUILD_EDIT_WITH_SOURCE)
    execution = SimpleNamespace(policy=SimpleNamespace(action=NativeWorldActionV1(intent=intent)), events=(opening,))
    location = BuildPlacement(opening, editor, question=intent.message, title="Shores", dialogue=())
    votes = {q.name:"exclude" for q in location.request.questions}
    votes.update(target=target, scope="unscoped")
    if target == "before":
        votes.update(scope="named", scope1="include", text0="include")
    proof = BuildReservation(turn_id=uuid4(), client_turn_id=client, attempt=1, title="Shores", dialogue=(),
        opening_id=opening.event_id, editor=editor, answers=votes, arguments_sha256=argument_digest(location, editor, votes),
        baseline=dict(expected_active_conversation_id=editor.conversation_id, expected_pointer_revision=1))
    saved = BuildReservation.model_validate_json(proof.model_dump_json())
    identity = dict(turn_id=proof.turn_id, attempt=1, idempotency_key=editor.idempotency_key,
                    conversation_id=editor.conversation_id)
    work = saved.writer_work(execution, dialogue=(), **identity)
    assert "history_format" not in saved.model_dump()
    history = [dict(role=role, content=f"{i} " + "x"*1250 + " left")
               for i in range(5) for role in ("user", "assistant")]
    for legacy in (True, False):
        admitted = ([dict(row, content=row["content"][:1200]) for row in history[-6:]]
                    if legacy else history)
        decision = BuildPlacement(opening, editor, question=intent.message, title="Shores", dialogue=admitted)
        data = saved.model_dump()
        data.update(dialogue=admitted, arguments_sha256=argument_digest(decision, editor, votes))
        if not legacy:
            data["history_format"] = "complete_v2"
        restored = BuildReservation.model_validate(data)
        assert restored.writer_work(execution, dialogue=history, **identity) == work
        if not legacy:
            for index in (0, -1):
                changed_history = history.copy()
                changed_history[index] = dict(history[index], content=history[index]["content"] + " right")
                with pytest.raises(ValueError, match="dialogue"):
                    restored.writer_work(execution, dialogue=changed_history, **identity)
    if target in ("page_end", "caret"):
        assert "insertion_context_format" not in saved.model_dump()
        current = BuildReservation.model_validate(dict(data, insertion_context_format="page_v1"))
        current = BuildReservation.model_validate_json(current.model_dump_json())
        assert current.reservation(execution) == restored.reservation(execution)
        full = current.writer_work(execution, dialogue=history, **identity)
        if target == "page_end":
            assert work == dict(target=target, ending=markdown[-1200:])
            assert full == dict(target=target, page=markdown)
        else:
            assert len(work["following_text"]) == 360
            assert full == dict(work, page=markdown)
    reservation = saved.reservation(execution)
    assert reservation.origin.arguments_sha256 == proof.arguments_sha256
    assert reservation.page_body_offer == (editor.page_body_offer if target == "page_body" else None)
    assert reservation.page_end_offer == (editor.page_end_offer if target == "page_end" else None)
    if target == "before":
        assert reservation.prose_target == location.catalog.target("passage2", "insert_before")
        assert work == dict(target="insert_before", passage="The moon is 🌘.", headings=["East"])
    else:
        assert work["target"] == target
        assert not hasattr(reservation, "prose_target")
    with pytest.raises(ValueError, match="dialogue"):
        saved.writer_work(execution, dialogue=[dict(role="user", content="new"),
            dict(role="assistant", content="unrelated")], **identity)
    if target == "caret":
        assert work["preceding_text"] == "" and work["following_text"].startswith("West")
        # At the second occurrence, immediately after the moon glyph (two UTF-16 units).
        new_basis = basis.model_copy(update=dict(caret=location.catalog.passages[1].after - 2))
        moved = editor.model_copy(update=dict(basis=new_basis))
        other = saved.model_copy(update=dict(editor=moved, arguments_sha256=argument_digest(location, moved, votes)))
        nearby = other.writer_work(execution, dialogue=(), **identity)
        assert nearby["preceding_text"].endswith("East\n\nThe moon is 🌘") and nearby["following_text"] == "."
        assert "page" not in nearby
    changed = dict(votes, target="page_end" if target != "page_end" else "caret")
    with pytest.raises(ValueError, match="exact original target"):
        saved.model_copy(update=dict(answers=changed)).reservation(execution)


def test_only_offered_targets_and_original_choice(captured_page):
    editor = capture(captured_page, catalog=False)
    placement = offer(editor)
    for key in ("page_end", "page_body", "caret"):
        assert placement.resolve(dict(target=key)) == key
    narrow = offer(editor.model_copy(update=dict(page_end_offer=None, page_body_offer=None)))
    for key in ("page_end", "page_body", "before", "after", "selection"):
        with pytest.raises(ValueError, match="offered"):
            narrow.resolve(dict(target=key))
    for choice in (None, EDITABLE_CHAT, ADVENTURE_EDIT):
        with pytest.raises(ValueError, match="selected Build"):
            offer(editor, choice)
    with pytest.raises(ValueError, match="own World"):
        NativeRetrievalSelectedV1.model_validate(dict(event(BUILD_EDIT).model_dump(), operation="discover_more"))
