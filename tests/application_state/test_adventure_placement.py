"""Argument selection does not classify the request again or choose among duplicate locations."""
from uuid import uuid4

import pytest

from application_state.agent_conversation.adventure_placement import AdventureCapture, Placement
from application_state.agent_conversation.adventure_reservation import _fragment_work
from application_state.agent_conversation.native_retrieval import NativeRetrievalSelectedV1
from application_state.agent_conversation.plan_placement import PlanPlacementCatalogV2, PlanPlacementOptionV2
from application_state.agent_conversation.surface_action_catalog import ADVENTURE_EDIT, ADVENTURE_EDIT_WITH_SOURCE
from tests.application_state.test_plan_authoring import playable_body_capture
from tests.application_state.test_plan_contextual_targets import captured_catalog, composed_snapshot
from tests.application_state.test_plan_placement import complete_paragraph_only_catalog


def opening(choice=ADVENTURE_EDIT):
    return NativeRetrievalSelectedV1(event_id=uuid4(), sequence=2, decision_request_id=uuid4(),
        controller_attempt_id=uuid4(), controller_envelope_sha256="a"*64, controller_response_sha256="b"*64,
        context_receipt_sha256="c"*64, execution_policy_sha256="d"*64, parent_request_sha256="e"*64,
        selected_handles=[], world_action=choice,
        operation="discover_more" if choice == ADVENTURE_EDIT_WITH_SOURCE else "finish_retrieval")


def offer(capture, catalog, question, choice=ADVENTURE_EDIT):
    editor = AdventureCapture(capture=capture, catalog=catalog)
    event = opening(choice)
    dialogue = [{"role":role, "content":f"turn-{i} " + "x"*1250}
                for i in range(4) for role in ("user", "assistant")]
    placement = Placement(event, editor, question=question, dialogue=dialogue)
    request = placement.request
    assert request.state["user_request"] == question
    assert request.state["dialogue_reference"] == [
        dict(row, content=row["content"][:1200]) for row in dialogue[-6:]]
    assert not {"requested_work", "confirmed_work"} & {q.name for q in request.questions}
    encoded = request.model_dump_json()
    for forbidden in (capture.world_id, capture.document_id, capture.editor_sha256, capture.selection_sha256,
                      str(capture.conversation_id), str(capture.idempotency_key), str(event.controller_attempt_id),
                      "selection_json", "editor_json", "left-block", "right-block"):
        assert forbidden not in encoded
    return placement


@pytest.mark.parametrize("duplicate", [True, False])
def test_plain_placement_preserves_all_occurrences(duplicate):
    capture, _ = captured_catalog(duplicate=duplicate)
    catalog = complete_paragraph_only_catalog(capture)
    placement = offer(capture, catalog, "Add a visitor after Alpha.")
    answers = {q.name:"exclude" for q in placement.request.questions}
    answers.update(placement_relation="after_paragraph", paragraph_scope="unscoped",
                   scope_qualifier="none", passage_0="include")
    resolution, target = placement.resolve(answers)
    if duplicate:
        assert (resolution, target) == ("ambiguous", None)
    else:
        assert resolution == "unique" and target.root_boundary == 1
        work = _fragment_work(placement.editor, target)
        assert work["current_page_draft"] == {"markdown": capture.draft_markdown}
        assert work["focused_edit_target"]["kind"] == "insert_at_boundary"
        assert work["focused_edit_target"]["location"] == dict(preceding_text="Alpha.", following_text="Beta.")
        assert target.sha256 == catalog.resolve(capture, "place1").sha256
    assert placement.resolve(answers | {"passage_0":"exclude"}) == ("missing", None)
    for change in ({"requested_work":"write_current_page"}, {"passage_0":"unknown"},
                   {"passage_99":"include"}, {"placement_relation":"after_section"}):
        with pytest.raises(ValueError):
            placement.resolve(answers | change)
    del answers["passage_0"]
    with pytest.raises(ValueError):
        placement.resolve(answers)


def test_placement_never_interprets_gm_wording_on_the_host(monkeypatch):
    from application_state.agent_conversation import plan_author_location, native_plan_opening

    def forbidden(*args, **kwargs):
        pytest.fail("Placement attempted a second interpretation using GM wording")

    for name in ("explicit_scope_conflict", "explicit_paragraph_locator", "quoted_paragraph_locator",
                 "unsupported_paragraph_scope", "paragraph_label_conflict"):
        monkeypatch.setattr(plan_author_location, name, forbidden)
    monkeypatch.setattr(native_plan_opening, "explicit_capture_rewrite", forbidden)
    capture, _ = captured_catalog()
    catalog = complete_paragraph_only_catalog(capture)
    for text in ("Put that after Alpha.", "Insère ceci après Alpha.", "Rewrite this."):
        placement = offer(capture, catalog, text)
        answers = {q.name:"exclude" for q in placement.request.questions}
        answers.update(placement_relation="after_paragraph", paragraph_scope="named",
                       scope_qualifier="none", passage_0="include")
        assert placement.resolve(answers) == ("missing", None)
        assert placement.resolve(answers | {"paragraph_scope":"unscoped"})[0] == "unique"


def test_writer_distinguishes_carets_on_the_same_page_without_editor_coordinates():
    from application_state.agent_conversation.plan_authoring import text_digest
    import json

    capture, _ = captured_catalog()
    def work_at(position):
        selection = json.dumps(dict(type="text", anchor=position, head=position), separators=(",", ":"))
        editor = capture.editor_json.replace("Alpha.", "🌿here")
        target = capture.model_copy(update=dict(from_=position, to=position, editor_json=editor,
            editor_sha256=text_digest(editor), selection_json=selection, selection_sha256=text_digest(selection),
            draft_markdown="🌿here\n\nBeta.", draft_sha256=text_digest("🌿here\n\nBeta.")))
        target = type(target).model_validate_json(target.model_dump_json(by_alias=True))
        placement = offer(target, complete_paragraph_only_catalog(target), "Continue from here.")
        answers = {q.name:"exclude" for q in placement.request.questions}
        answers.update(placement_relation="captured", paragraph_scope="not_applicable",
                       scope_qualifier="none", anchor_0="include")
        _, resolved = placement.resolve(answers)
        return _fragment_work(placement.editor, resolved)

    first, second = work_at(3), work_at(11)
    assert first["current_page_draft"] == second["current_page_draft"]
    assert first["focused_edit_target"]["location"] == dict(preceding_text="🌿", following_text="here\n\nBeta.")
    assert second["focused_edit_target"]["location"] == dict(preceding_text="🌿here\n\nBe", following_text="ta.")
    for work in (first, second):
        assert set(work["focused_edit_target"]) == {"kind", "instruction", "location"}
        assert "selection_json" not in str(work) and "editor_json" not in str(work)


def test_open_placement_can_use_the_caret_only_when_nominated():
    capture, _ = captured_catalog()
    placement = offer(capture, complete_paragraph_only_catalog(capture), "Add that here.")
    answers = {q.name:"exclude" for q in placement.request.questions}
    answers.update(placement_relation="captured", paragraph_scope="not_applicable", scope_qualifier="none")
    assert placement.resolve(answers) == ("missing", None)
    assert placement.resolve(answers | {"anchor_0":"include"}) == ("unique", capture)


@pytest.mark.parametrize("kind", ["card", "selection"])
def test_replacement_cannot_broaden_a_focus(kind):
    if kind == "selection":
        capture, catalog = captured_catalog(selected=True)
    else:
        capture = playable_body_capture("The lantern breaks.")
        row = PlanPlacementOptionV2(selector="captured", kind="captured_target",
            label="Replace only the captured playable body", source_root_index=None, root_boundary=None,
            position=None, target_capture_sha256=capture.sha256)
        catalog = PlanPlacementCatalogV2(original_capture_sha256=capture.sha256,
            editor_sha256=capture.editor_sha256, entries=(row,))
    placement = offer(capture, catalog, "Make this reflect the recorded meeting.", ADVENTURE_EDIT_WITH_SOURCE)
    assert placement.request.state["focus"]["text"] == ("Alpha." if kind == "selection" else "The lantern breaks.")
    assert capture.draft_markdown not in placement.request.model_dump_json()
    assert placement.resolve({"target":kind}) == ("unique", capture)
    other = "selection" if kind == "card" else "card"
    assert placement.resolve({"target":other}) == ("unresolved", None)
    work = _fragment_work(placement.editor, capture)
    assert "current_page_draft" not in work
    assert work["focused_edit_target"]["playable_body" if kind == "card" else "selected_text"] == (
        placement.request.state["focus"]["text"])
    assert placement.resolve({"target":"unresolved"}) == ("unresolved", None)
    with pytest.raises(ValueError):
        placement.resolve({"target":"end_page"})


def test_composed_placement_requires_a_unique_paragraph_or_selected_slot():
    capture = composed_snapshot(selected=True)
    placement = offer(capture, None, "Add it before the gate in the right column.")
    answers = {q.name:"exclude" for q in placement.request.questions}
    answers.update(relation="before", scope="unscoped", row_choice="any_row", passage0="include")
    from application_state.agent_conversation.plan_composed_targeting import composed_nomination_from_answers
    with pytest.raises(ValueError, match="exactly one work decision"):
        composed_nomination_from_answers(placement.request, answers)
    assert placement.resolve(answers) == ("ambiguous", None)
    resolution, target = placement.resolve(answers | {"scope":"qualified", "location1":"include"})
    assert resolution == "unique" and target.slot_address.slot_id == "right"
    assert target.slot_address.relation == "before"
    work = _fragment_work(placement.editor, target)
    assert "right-block" not in str(work) and "editor_json" not in str(work)
    assert work["focused_edit_target"]["existing_paragraph_text"] == placement.catalog.paragraph_for(target.slot_address).text
    assert placement.resolve(answers | {"scope":"selected_paragraph"}) == ("unique", target)
    with pytest.raises(ValueError):
        placement.resolve(answers | {"confirmed_work":"write_current_page"})


@pytest.mark.parametrize("layout", ["document", "selection", "composed"])
def test_shared_argument_wire_has_one_placement_decision(monkeypatch, layout):
    import asyncio
    import json
    from types import SimpleNamespace
    import httpx2
    from apps.live_control_server.services.action_arguments import decide_arguments

    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    if layout == "composed":
        capture, catalog = composed_snapshot(selected=True), None
        choices = dict(relation="before", scope="selected_paragraph", row_choice="any_row")
    elif layout == "selection":
        capture, catalog = captured_catalog(selected=True)
        choices = dict(target="selection")
    else:
        capture, _ = captured_catalog()
        catalog = complete_paragraph_only_catalog(capture)
        choices = dict(placement_relation="captured", paragraph_scope="not_applicable",
                       scope_qualifier="none", anchor_0="include")
    placement = offer(capture, catalog, "Add that here.")
    observed = []

    class Transport(httpx2.AsyncBaseTransport):
        async def handle_async_request(self, request):
            assert observed == ["renewed"]
            wire = json.loads(request.content)
            assert not {"confirmed_work", "requested_work"} & wire["questions"].keys()
            answers = {}
            for name, entry in wire["questions"].items():
                choice = choices.get(name, "exclude")
                answers[name] = dict(type="choice", choice=choice, confidence=1.0,
                    probabilities={key:float(key == choice) for key in entry["criteria"]})
            return httpx2.Response(200, request=request, json=dict(model="jev-1.14.0", answers=answers,
                usage={"input_tokens":37, "output_tokens":9}))

    action = SimpleNamespace(renew=lambda: observed.append("renewed"), calls=[], transport=Transport(),
                             trace=None, observe=observed.append)
    answers = asyncio.run(decide_arguments(action, placement.request,
        lambda values, result: {"resolution":placement.resolve(values)[0]}))
    assert len(action.calls) == 1
    assert action.calls[0]["response_model"] == "jev-1.14.0"
    assert observed[1]["resolution"] == "unique"
    assert placement.resolve(answers)[1].draft_sha256 == capture.draft_sha256


@pytest.mark.parametrize("choice", [None, "graph_connect", "prepare_combat"])
def test_other_openings_cannot_request_placement(choice):
    capture, catalog = captured_catalog(selected=True)
    with pytest.raises(ValueError, match="selected Adventure suggestion"):
        Placement(opening(choice), AdventureCapture(capture=capture, catalog=catalog),
                  question="Change the selection.", dialogue=())
