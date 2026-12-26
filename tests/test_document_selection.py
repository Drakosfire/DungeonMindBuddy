"""Model selection binds to the offered body, including exact typography."""
import unittest
import pytest

from apps.live_control_server.services.conversation_document_edit import _anchors, _resolve_edit, _schema


def select(source, **changes):
    args = dict(target="named", title="Crossing", operation="replace", replacement="dawn",
                first_id=2, last_id=2, requires_recap=False, campaign=None, session=None,
                session_literal=None, background_campaigns=[])
    return _resolve_edit(args | changes, source, _anchors(source))[1]


def test_body_only_exact_selection():
    envelope = "---\ntitle: Passage\n---\n"
    body = "At dusk,\n  O’Brien’s bell rang."
    source = envelope + body
    patch = select(source, last_id=8)
    assert patch.original == "dusk,\n  O’Brien’s"
    assert patch.apply(source, None)[0] == envelope + "At dawn bell rang."
    assert "original" not in _schema()["properties"]


@pytest.mark.parametrize("changes", [
    dict(first_id=0), dict(first_id=True), dict(last_id=4), dict(last_id=1),
    dict(first_id=None), dict(last_id=None), dict(original="dusk"),
    dict(operation="append"), dict(operation="rewrite"),
])
def test_bad_selection(changes):
    with pytest.raises(ValueError):
        select("At dusk.", **changes)


@pytest.mark.parametrize("operation,expected", [
    ("replace", "At dusk. Before dawn."),
    ("before", "At dusk. Before dawndusk."),
    ("after", "At dusk. Before duskdawn."),
])
def test_ids_identify_the_second_occurrence(operation, expected):
    header = "---\ntitle: dusk\n---\n"
    source = header + "At dusk. Before dusk."
    patch = select(source, operation=operation, first_id=5, last_id=5)
    assert patch.apply(source, None)[0] == header + expected
    with pytest.raises(ValueError):
        patch.apply(source.replace("At", "By"), None)


def test_repeated_word_layout_uses_selected_byte_offset(monkeypatch):
    from application_state.agent_conversation import document_patch
    source = "Été été été."
    offsets = []
    monkeypatch.setattr(document_patch.presentation, "rebind_paragraph",
                        lambda _, body, start, end, delta: offsets.append((start, end, delta)))
    patch = select(source, first_id=3, last_id=3)
    assert patch.apply(source, object())[0] == "Été été dawn."
    assert offsets == [(12, 17, -1)]


@pytest.mark.parametrize(("operation", "expected"), [
    ("before", "At dawndusk."), ("after", "At duskdawn."), ("replace", "At dawn."),
])
def test_adjacent_punctuation(operation, expected):
    source = "At dusk."
    assert select(source, operation=operation).apply(source, None)[0] == expected


@pytest.mark.parametrize("word", ["cafe\u0301", "re\u0301cit"])
def test_combining_marks_stay_with_the_word(word):
    source = f"At {word}."
    assert select(source).apply(source, None)[0] == "At dawn."


def test_competing_titles_use_literal_append_arguments():
    from apps.live_control_server.services.conversation_document_edit import _MULTIPLE, _literal_schema
    assert "copy the entire block after the first line" in _MULTIPLE
    fields = _literal_schema()["properties"]
    assert {"campaign", "session", "session_literal"} <= fields.keys()
    assert "destination_source" not in fields
    assert fields["operation"]["enum"] == ["append", "clarify"]
    assert fields["target"]["enum"] == ["named", "unresolved"]
    assert fields["first_id"]["type"] == "null"
    assert fields["last_id"]["type"] == "null"


@pytest.mark.parametrize("changes", [
    dict(section_id="section9"), dict(section_id=None), dict(first_id=1),
    dict(operation="append"), dict(replacement="## Outside"), dict(replacement="```"),
])
def test_section_boundary_no_fallback(changes):
    from uuid import uuid4
    from apps.live_control_server.services.conversation_document_edit import SectionArguments, DocumentOutline

    text = "## One\n\nText.\n\n## Two\n"
    outline = DocumentOutline.capture(uuid4(), 2, text)
    fields = dict(target="named", operation="section_end", title="Page", section_id="section1",
                  replacement="New.", first_id=None, last_id=None, requires_recap=False, campaign=None,
                  session=None, session_literal=None, background_campaigns=[])
    with pytest.raises(ValueError):
        _, patch = _resolve_edit(fields | changes, text, _anchors(text), contract=SectionArguments, outline=outline)
        patch.apply(text, None)


@pytest.mark.parametrize("operation,body,payload", [
    ("section_end", "## One\n\n```\nCode", "Storm"),
    ("section_start", "## One\n\nKeep.", "```"),
    ("section_start", "## One\n\nKeep.", "::: note"),
    ("section_end", "## One\n\n### First\n\nFog.", "#### Storm"),
])
def test_section_boundary_protects_branch_and_neighbor(operation, body, payload):
    from uuid import uuid4
    from application_state.agent_conversation.document_patch import SectionInsert
    from application_state.content.document_outline import DocumentOutline

    patch = SectionInsert(target="named", title="Night", operation=operation, replacement=payload,
                          original="", section_id="section1", outline=DocumentOutline.capture(uuid4(), 1, body))
    with pytest.raises(ValueError):
        patch.apply(body, None)


def test_move_previous_before_requires_unique_complete_delta():
    from uuid import uuid4
    from application_state.agent_conversation.document_move import InsertedBlocks
    from application_state.content.document_outline import DocumentOutline

    page = uuid4()
    prior = "# A\n\n## B\n\nKeep.\n\n## C\n"
    def delta(text):
        return InsertedBlocks.identify(DocumentOutline.capture(page, 3, text), prior, text)

    assert delta(prior.replace("Keep.", "Keep. More.")) is None
    assert delta(prior.replace("Keep.", "Keep.\n\nKeep.")) is None
    assert delta(prior.replace("Keep.", "A new paragraph.")) is None
    inserted = prior.replace("## C", "## Added\n\nNew.\n\n## C")
    change = delta(inserted)
    assert change.move_before(inserted, "section2") == prior.replace("## B", "## Added\n\nNew.\n\n## B")
    for text, key in [(inserted+"!", "section2"), (inserted, "section3"), (inserted, "section4"),
                      (inserted, "section1"), (inserted, "section9")]:
        with pytest.raises(ValueError):
            change.move_before(text, key)


def test_move_previous_before_preserves_parent_identity():
    from uuid import uuid4
    from application_state.agent_conversation.document_move import InsertedBlocks
    from application_state.content.document_outline import DocumentOutline

    prior = "## Encounters\n\n### Fog\n\n## Encounters\n\n## Notes\n"
    text = prior.replace("## Notes", "### Storm\n\n## Notes")
    change = InsertedBlocks.identify(DocumentOutline.capture(uuid4(), 2, text), prior, text)
    with pytest.raises(ValueError, match="hierarchy"):
        change.move_before(text, "section2")




class SectionArgumentOwnership(unittest.TestCase):
    def test_move_previous_before_requires_an_offer(self):
        from apps.live_control_server.services.conversation_document_edit import MoveArguments, SectionArguments, _schema
        for contract, allowed in ((MoveArguments, True), (SectionArguments, False)):
            operations = _schema(contract)["properties"]["operation"]["enum"]
            self.assertEqual("move_previous_before" in operations, allowed)

    def test_section_boundary_contract(self):
        from apps.live_control_server.services.conversation_document_edit import SectionArguments, RecapSectionArguments, _schema
        for model in (SectionArguments, RecapSectionArguments):
            schema = _schema(model)
            self.assertIn("section_id", schema["required"])
            self.assertIn("section_end", schema["properties"]["operation"]["enum"])
            self.assertNotIn("at_byte", schema["properties"])
        self.assertNotIn("section_id", _schema()["properties"])


def test_existing_adventure_ids_round_trip_in_journal_and_history():
    from uuid import uuid4

    from application_state.agent_conversation.action_change import SavedDocument
    from application_state.agent_conversation.scene_document import SceneChange

    version = dict(kind="plan", world_id="world", document_id=uuid4(), title="Prep",
                   work_revision_id=uuid4(), revision_n=1, object_revision=2,
                   content_sha256="a" * 64, presentation_sha256=None)
    after = version | dict(work_revision_id=uuid4(), revision_n=2, object_revision=3,
                           content_sha256="b" * 64)
    journal = dict(turn_id=uuid4(), conversation_id=uuid4(), actor_key="gm",
                   before=version, after=after, inverse=False)
    history = dict(turn_id=journal["turn_id"], document_id=version["document_id"],
                   title="Prep", work_revision_id=after["work_revision_id"],
                   change=dict(before="Before", after="After"))
    assert "plan_scene_id" not in SavedDocument(**history).model_dump()
    for model, row in ((SceneChange, journal), (SavedDocument, history)):
        for tail in ("immediate-aftermath", "a" * 32, "1._-" * 32):
            scene = "scene:" + tail
            saved = model(**row, plan_scene_id=scene)
            assert model.model_validate_json(saved.model_dump_json()).plan_scene_id == scene
        for bad in ("beat:x", "scene:", "scene:Upper", "scene:_abc", "scene:a/b",
                    "scene:a:b", "scene:" + "x" * 129):
            with pytest.raises(ValueError):
                model(**row, plan_scene_id=bad)
