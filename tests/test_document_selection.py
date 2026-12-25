"""Model selection binds to the offered body, including exact typography."""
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
