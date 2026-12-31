import pytest

from application_state.agent_conversation.document_patch import Patch


def edit(operation, original, replacement):
    return Patch(target="named", title="Recap", operation=operation,
                 original=original, replacement=replacement)


@pytest.mark.parametrize("operation,quote,text,expected", [
    ("replace", "dusk", "dawn", "Élan at dawn."),
    ("replace", " at dusk", "", "Élan."),
    ("before", "dusk", "early ", "Élan at early dusk."),
    ("after", "Élan", " stood", "Élan stood at dusk."),
    ("append", "", "Then rain.", "Élan at dusk.\n\nThen rain."),
    ("rewrite", "", "Rain.", "Rain."),
])
def test_preserve_envelope(operation, quote, text, expected):
    header = "---\ntitle: dusk\n---\n"
    assert edit(operation, quote, text).apply(header + "Élan at dusk.", None) == (header + expected, None)


@pytest.mark.parametrize("body,quote,text", [
    ("aaa", "aa", "b"), ("rain rain", "rain", "sun"), ("foo", "bar", "baz"),
    ("foo", "foo", ""), ("foo", "foo", "foo"), ("foo", "foo", "---\na: b\n---\ntext"),
    ("---\na: b\n---\nfoo", "a: b", "c: d"), ("foo", " ", "x"),
])
def test_no_guess(body, quote, text):
    with pytest.raises(ValueError):
        edit("replace", quote, text).apply(body, None)


def test_layout_coordinates(monkeypatch):
    from application_state.agent_conversation import document_patch
    layout = object()
    def check(actual, body, start, end, delta):
        assert actual is layout and body == "Élan stood."
        assert (start, end, delta) == (6, 9, 2)
        return actual

    monkeypatch.setattr(document_patch.presentation, "rebind_paragraph", check)
    assert edit("replace", "sat", "stood").apply("Élan sat.", layout)[1] is layout


@pytest.mark.parametrize("body,added,expected", [
    ("End.", "\n\nNote.", "End.\n\nNote."),
    ("End.", "\nNote.", "End.\n\nNote."),
    ("End.\n", "\nNote.", "End.\n\nNote."),
    ("End.\n\n", "\nNote.", "End.\n\nNote."),
    ("End.", "\n\n    indented", "End.\n\n    indented"),
    ("End.\n", "\n\nNote.", "End.\n\nNote."),
    ("End.\n", "\n\n\nNote.", "End.\n\n\nNote."),
    ("", "Note.", "Note."),
])
def test_append_only_adds_missing_line_breaks(body, added, expected):
    assert edit("append", "", added).apply(body, None) == (expected, None)


def test_open_page_uses_shared_boundaries(monkeypatch):
    from types import SimpleNamespace
    from uuid import uuid4
    from application_state.agent_conversation.document_caret import OpenPageInsertion, SavedBuildTarget
    from application_state.errors import ApplicationStateConflictError

    page = SimpleNamespace(title="Ruins", document_id=uuid4(), object_revision=3)
    body = "# Gate\n\nÉlan.\n\n# Lake\n\nFog."
    seen = []
    monkeypatch.setattr(SavedBuildTarget, "verify", lambda self, *args: seen.append(args))

    def apply(mode, key, text="Bells."):
        return OpenPageInsertion(None, None, mode, key, text).apply("turn", page, 7, body)

    assert apply("section_end", "section1") == body.replace("# Lake", "Bells.\n\n# Lake")
    assert seen == [("turn", page, 7, body)]
    assert apply("section_start", "section2") == body.replace("Fog.", "Bells.\n\nFog.")
    assert apply("append", None) == body + "\n\nBells."
    for mode, key in (("section_end", "section8"), ("append", "section1"), ("section_start", None)):
        with pytest.raises((ValueError, ApplicationStateConflictError)):
            apply(mode, key)
    with pytest.raises(ValueError):
        apply("section_end", "section1", "# Escape")
