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
