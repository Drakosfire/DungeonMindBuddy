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

@pytest.mark.parametrize("marker", ["-", "*", "1."])
@pytest.mark.parametrize("edge", ["section_start", "section_end"])
def test_section_boundary_list_siblings(marker, edge):
    from uuid import uuid4
    from application_state.agent_conversation.document_patch import SectionInsert
    from application_state.content.document_outline import DocumentOutline
    from application_state.content.markdown_source_blocks import placement_spans, source_block_spans
    first = "## Côte\n\n"
    old = marker + " Gull\n   - Nest\n\n"
    new = marker + " **Clue**\n\n"
    last = "## Notes\n\nKeep."
    body = first + old + last
    outline = DocumentOutline.capture(uuid4(), 1, body)
    patch = SectionInsert(target="named", title="Night", operation=edge, replacement=new.strip(),
                          original="", section_id="section1", outline=outline)
    updated, _ = patch.apply(body, None)
    parts = [first, new, old, last] if edge == "section_start" else [first, old, new, last]
    assert updated == "".join(parts)
    assert [updated.encode()[a:b].decode() for a,b in placement_spans(updated)] == parts[:-1] + ["## Notes\n\n", "Keep."]
    assert len(source_block_spans(updated)) == 4


@pytest.mark.parametrize("block", ["::: note\n\n- A\n- B\n\n:::", "- A\n  - B", "```\n- A\n- B\n```"])
def test_section_boundary_never_splits_protected_items(block):
    from application_state.content.markdown_source_blocks import placement_spans
    assert placement_spans(block) == ((0, len(block.encode())),)


def test_sibling_insert_rejects_ambiguous_move_and_accidental_nesting():
    from uuid import uuid4
    from application_state.agent_conversation.document_move import InsertedBlocks
    from application_state.agent_conversation.document_patch import SectionInsert
    from application_state.content.document_outline import DocumentOutline

    key = uuid4()
    item = "- Gull\n\n"
    prior = "## Coast\n\n" + item + "## Notes"
    duplicate = prior.replace(item, item * 2)
    outline = DocumentOutline.capture(key, 2, duplicate)
    assert InsertedBlocks.identify(outline, prior, duplicate) is None
    patch = SectionInsert(target="named", title="Night", operation="section_end", replacement="  - Nested",
                          original="", section_id="section1", outline=DocumentOutline.capture(key, 1, prior))
    with pytest.raises(ValueError, match="absorbed"):
        patch.apply(prior, None)


def test_quoted_paragraph_offers_skip_protected_nested_and_partial_matches():
    from uuid import uuid4
    from application_state.content.document_outline import DocumentOutline
    source = ("---\ntitle: Côte\n---\n## Session\n\nAct\n\n- Actors\n\n::: note\n\nActors\n\n:::\n\n"
              "```\nActors\n```\n\n### Players\n\nActors\n\n## Notes")
    outline = DocumentOutline.capture(uuid4(), 7, source)
    offers = outline.paragraph_offers(source, "Insert a clue after Actors.")
    assert list(offers) == ["paragraph1"]
    picked = offers["paragraph1"]
    assert picked.path == ("Session", "Players")
    assert source.encode()[picked.start:picked.end] == b"Actors\n\n"
    with pytest.raises(ValueError):
        outline.paragraph_offers(source + "!", "Actors")


@pytest.mark.parametrize("prefix", ["\n", "  \n", "\r\n", "---\ntitle: Côte\n---\n\n"])
def test_first_paragraph_after_front_matter_preserves_source_spans(prefix):
    from application_state.agent_conversation.document_move import InsertedBlocks
    from uuid import uuid4
    from application_state.content.document_outline import DocumentOutline
    from application_state.content.markdown_source_blocks import source_block_spans
    from application_state.agent_conversation.document_patch import ParagraphInsert

    body = "Écho.\n\n## Notes\n\nÉcho."
    source = prefix + body
    assert source_block_spans("\n" + body)[0] == (0, len("\nÉcho.\n\n".encode()))
    outline = DocumentOutline.capture(uuid4(), 7, source)
    first, second = outline.paragraph_offers(source, "Insert before Écho.").values()
    assert first.path == () and second.path == ("Notes",)
    assert first.start == len(prefix.encode())
    assert first.end == len((prefix + "Écho.\n\n").encode())
    for side, boundary in (("before", first.start), ("after", first.end)):
        patch = ParagraphInsert(target="named", title="Test", operation=side, original=first.text,
                                replacement="Clue.", outline=outline, boundary=boundary)
        updated, _ = patch.apply(source, None)
        raw = source.encode()
        assert updated.encode() == raw[:boundary] + b"Clue.\n\n" + raw[boundary:]
        current = DocumentOutline.capture(uuid4(), 8, updated)
        assert InsertedBlocks.identify(current, source, updated) is not None


def test_ferry_draft_move_above_first_paragraph():
    from uuid import uuid4
    from apps.live_control_server.services.conversation_document_edit import placement
    from application_state.content.document_outline import DocumentOutline

    prior = "A sagging rope ferry waits on the far bank."
    added = "The ferryman refuses silver."
    text = prior + "\n\n" + added
    outline = DocumentOutline.capture(uuid4(), 2, text)
    context = {"document": {}}
    _, contract, schema, paragraphs, insertion = placement(
        context, "", outline, text, "Move that paragraph above the first paragraph in the same draft.", prior=prior)
    assert context["document"]["move_paragraphs"] == {"paragraph1": {"text": prior, "heading_path": []}}
    assert schema["properties"]["move_paragraph_id"]["enum"] == ["paragraph1", None]
    assert "move_paragraph_id" in schema["required"]

    def apply(markdown=text, **changes):
        args = dict(target="previous", title="Draft 2", operation="move_previous_before", replacement="",
                    first_id=None, last_id=None, requires_recap=False, campaign=None, session=None,
                    session_literal=None, background_campaigns=[], section_id=None, section_name=None,
                    move_paragraph_id="paragraph1")
        _, patch = _resolve_edit(args | changes, text, [], contract=contract, outline=outline,
                                 insertion=insertion, paragraphs=paragraphs)
        return patch.apply(markdown, None)[0]

    assert apply() == added + "\n\n" + prior
    for bad in (dict(markdown=text + "!"), dict(first_id=1), dict(section_id="section1"),
                dict(target="named"), dict(move_paragraph_id="paragraph2"), dict(move_paragraph_id=None),
                dict(operation="append"), dict(replacement="Invented.")):
        with pytest.raises(ValueError):
            apply(**bad)


def test_after_insertion_cursor_allows_only_null_move_destination():
    from apps.live_control_server.services.conversation_document_edit import _without_unused_move
    from apps.live_control_server.services.conversation_caret import CursorArguments

    fields = dict(target="cursor", operation="insert_at_caret", title="", replacement="A bell.",
                  first_id=None, last_id=None, requires_recap=False, campaign=None, session=None,
                  session_literal=None, background_campaigns=[])
    assert CursorArguments.model_validate(_without_unused_move(dict(fields, move_paragraph_id=None)))
    with pytest.raises(ValueError):
        CursorArguments.model_validate(_without_unused_move(dict(fields, move_paragraph_id="paragraph1")))


@pytest.mark.parametrize("mode,body", [("blank", ""), ("copy_reply", "Exact — text.\n")])
def test_ordinary_creation_projects_metadata_without_rewriting_body(mode, body):
    from apps.live_control_server.services.conversation_document import _materialize
    args = dict(mode=mode, title="Session prep", kind="document", session=33,
                session_literal="33", campaign="C20", background_campaigns=[], markdown="")
    state = {"completed_exchanges": [{"earlier_reply": "Exact — text.\n"}]}
    (result, saved), _ = _materialize(args, state)
    assert saved == body
    assert (result.session, result.session_literal, result.campaign) == (None, None, None)
    with pytest.raises(ValueError):
        _materialize(args | {"markdown": "Replacement"}, state)
