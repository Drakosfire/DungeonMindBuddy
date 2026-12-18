from hashlib import sha256
from io import BytesIO

import pytest
from pypdf import PdfWriter
from pypdf.generic import (
    ArrayObject,
    DictionaryObject,
    NameObject,
    TextStringObject,
    DecodedStreamObject,
)

from apps.live_control_server.services.character_evidence import (
    ReviewedRegion,
    VisualReview,
    extract_evidence,
)
from src.contracts.character_interpretation import Source, Resolver, Region, Evidence


def obj(**fields):
    return DictionaryObject({NameObject("/" + k): v for k, v in fields.items()})


def widget(name=None, text=None, **extra):
    item = obj(Subtype=NameObject("/Widget"), **extra)
    if name is not None:
        item[NameObject("/T")] = TextStringObject(name)
    if text is not None:
        item[NameObject("/V")] = TextStringObject(text)
    return item


def sheet(*pages):
    writer = PdfWriter()
    for widgets in pages:
        page = writer.add_blank_page(width=400, height=300)
        page[NameObject("/Annots")] = writer._add_object(
            ArrayObject([writer._add_object(w) for w in widgets])
        )
        if not widgets:
            font = obj(
                Type=NameObject("/Font"),
                Subtype=NameObject("/Type1"),
                BaseFont=NameObject("/Helvetica"),
            )
            page[NameObject("/Resources")] = obj(Font=obj(F1=writer._add_object(font)))
            stream = DecodedStreamObject()
            stream.set_data(b"BT /F1 12 Tf (Unplaced text) Tj ET")
            page[NameObject("/Contents")] = writer._add_object(stream)
    buf = BytesIO()
    writer.write(buf)
    pdf = buf.getvalue()
    return pdf, pin(pdf)


def pin(pdf):
    return Source(
        managed_world="m",
        native_world="w",
        pc="p",
        revision=1,
        sha256=sha256(pdf).hexdigest(),
    )


def test_source_order_hierarchy_and_exact_join():
    def part(value):
        return widget(
            "Notes",
            Parent=obj(
                T=TextStringObject("Moves"),
                FT=NameObject("/Tx"),
                V=TextStringObject(value),
            ),
        )

    pdf, source = sheet([part("  🔥 Brace spends"), part(" one")], [part(" spark.\n")])
    result = extract_evidence(pdf, source)
    assert not result.unresolved
    evidence = Evidence.model_validate_json(result.evidence.model_dump_json())
    assert [
        (s.page, s.ordinal, s.path, s.locator.field, s.locator.occurrence)
        for s in evidence.spans
    ] == [
        (1, 0, ("Moves",), "Moves.Notes", 0),
        (1, 1, ("Moves",), "Moves.Notes", 1),
        (2, 2, ("Moves",), "Moves.Notes", 0),
    ]
    resolve = Resolver(evidence).resolve
    assert (
        "".join(resolve((s.id, 0, len(s.text))) for s in evidence.spans)
        == "  🔥 Brace spends one spark.\n"
    )
    assert result == extract_evidence(pdf, source)


def test_partial_failure_preserves_neighbors_and_text():
    text = NameObject("/Tx")
    pdf, source = sheet(
        [
            widget("Heat", FT=text),
            widget(None, "Keep me", FT=text),
            widget("Flag", FT=NameObject("/Btn")),
            widget("Heat", "0", FT=text),
        ],
        [],
    )
    result = extract_evidence(pdf, source)
    assert [s.text for s in result.evidence.spans] == ["", "0"]
    assert [(i.page, i.reason, i.text.strip()) for i in result.unresolved] == [
        (1, "malformed-widget", "Keep me"),
        (1, "unsupported-widget", ""),
        (2, "needs-visual-review", "Unplaced text"),
    ]


def region(page, body, x=0.0):
    return ReviewedRegion(
        page=page,
        text=body,
        path=("Notes",),
        locator=Region(rectangle=(x, 0.0, 0.4, 0.5)),
    )


def test_review_order_identity_and_digest():
    pdf, source = sheet([], [])

    def read(text):
        return extract_evidence(
            pdf,
            source,
            review=VisualReview(
                source=source,
                regions=(
                    region(1, text, 0.5),
                    region(1, " left"),
                    region(2, "next"),
                    region(1, "late", 0.2),
                    region(2, "duplicate"),
                    region(3, "foreign"),
                ),
            ),
        )

    first = read("right")
    assert [s.text for s in first.evidence.spans] == ["right", " left", "next"]
    assert [i.text for i in first.unresolved] == ["late", "duplicate", "foreign"]
    edited = read("revised")
    assert first.evidence.spans[0].id == edited.evidence.spans[0].id
    assert first.input_digest != edited.input_digest
    assert first.input_digest == read("right").input_digest


def test_source_and_missing_pages():
    pdf, source = sheet([], [])
    review = VisualReview(source=source, regions=(region(1, "ok"),))
    assert extract_evidence(pdf, source, review=review).unresolved[0].page == 2
    with pytest.raises(ValueError, match="Mismatched"):
        extract_evidence(pdf + b" ", source)
    with pytest.raises(ValueError, match="Mismatched"):
        extract_evidence(pdf, source.model_copy(update={"revision": 2}), review=review)


def test_broken_pdf_preserves_review_without_inventing_spans():
    pdf = b"malformed"
    source = pin(pdf)
    review = VisualReview(source=source, regions=(region(1, "readable"),))
    result = extract_evidence(pdf, source, review=review)
    assert not result.evidence.spans
    assert result.unresolved[0].reason == "unreadable-pdf"
    assert result.unresolved[1].text == "readable"


def test_broken_annotation_list_keeps_page_text():
    pdf, _ = sheet([])
    import re

    broken, count = re.subn(
        rb"/Annots (\d+) 0 R", lambda m: b"/Annots " + b"0" * len(m[1]) + b"    ", pdf
    )
    assert count == 1
    result = extract_evidence(broken, pin(broken))
    assert [issue.reason for issue in result.unresolved] == [
        "malformed-annotations",
        "needs-visual-review",
    ]
    assert result.unresolved[-1].text.strip() == "Unplaced text"


def test_choice_export_and_unnamed_inheritance_are_review_only():
    options = ArrayObject(
        [ArrayObject([TextStringObject("abc"), TextStringObject("Visible")])]
    )
    pdf, source = sheet(
        [
            widget("Pick", "abc", FT=NameObject("/Ch"), Opt=options),
            widget(Parent=obj(FT=NameObject("/Tx"), V=TextStringObject("Keep me"))),
            widget("Next", "Read me", FT=NameObject("/Tx")),
        ]
    )
    result = extract_evidence(pdf, source)
    assert [s.text for s in result.evidence.spans] == ["Read me"]
    assert [i.text for i in result.unresolved] == ["abc\nVisible", "Keep me"]


def test_invalid_header_is_private(caplog):
    pdf = b"PRIVATE SAMPLE"
    assert extract_evidence(pdf, pin(pdf)).unresolved[0].reason == "unreadable-pdf"
    assert "PRIVA" not in caplog.text
