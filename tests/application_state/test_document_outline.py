from uuid import uuid4

import pytest

from application_state.content.document_outline import DocumentOutline


def test_section_edges_use_frozen_bytes_and_preserve_children():
    prefix = "---\ntitle: draft\n---\n\n"
    body = "Encounters\r\n==========\r\n\r\nÉlan 🐦\r\n\r\n## First\r\n\r\nA bell.\r\n\r\n"
    text = prefix + body + "# Notes\n"
    page = uuid4()
    outline = DocumentOutline.capture(page, 5, text)
    assert outline.offers() == {"section1": ["Encounters"], "section2": ["Encounters", "First"],
                                "section3": ["Notes"]}
    def at(key, edge):
        return outline.resolve(document_id=page, revision=5, markdown=text, selected=(key,), edge=edge)
    assert at("section1", "before") == len(prefix.encode())
    assert text.encode()[at("section1", "start"):].startswith("\r\nÉlan".encode())
    assert at("section1", "end") == at("section2", "end") == len((prefix + body).encode())
    assert at("section3", "end") == len(text.encode())


def test_only_root_sections_and_one_current_offer():
    text = ("# A\n\n> # Quote\n\n::: note\n# Inside\n:::\n\n```\n# Code\n```\n\n"
            "## Notes\n# B\n## Notes")
    page = uuid4()
    outline = DocumentOutline.capture(page, 2, text)
    assert list(outline.offers().values()) == [["A"], ["A", "Notes"], ["B"], ["B", "Notes"]]
    args = dict(document_id=page, revision=2, markdown=text, selected=("section2",), edge="end")
    assert text.encode()[outline.resolve(**args):].startswith(b"# B")
    for change in (dict(selected=()), dict(selected=("section2", "section4")), dict(selected=("missing",)),
                   dict(document_id=uuid4()), dict(revision=3), dict(markdown=text+"!"), dict(edge="append")):
        with pytest.raises(ValueError):
            outline.resolve(**(args | change))
