from io import BytesIO
from types import SimpleNamespace

import pytest
from PIL import Image
from pypdf import PdfWriter
from pypdf.generic import RectangleObject

from apps.live_control_server.services.build_pdf_region_render import render_region


@pytest.mark.parametrize(("rotation", "expected"), [(0, (667, 500)), (90, (1000, 334))])
def test_disjoint_cropbox_uses_rotated_mediabox(rotation, expected):
    writer = PdfWriter()
    page = writer.add_blank_page(width=200, height=300)
    page.cropbox = RectangleObject((300, 350, 500, 600))
    page.rotate(rotation)
    pdf = BytesIO()
    writer.write(pdf)

    region = SimpleNamespace(page=1, left=0, top=0, right=1, bottom=0.5)
    with Image.open(BytesIO(render_region(pdf.getvalue(), region))) as image:
        assert image.format == "PNG"
        assert image.size == expected


def test_graph_pdf_crop_rejects_locator_revision_mismatch():
    import json
    from types import SimpleNamespace

    import pytest

    from apps.live_control_server.services.native_pdf_evidence import render_admitted_pdf_evidence

    evidence = SimpleNamespace(
        source_revision_id="srev:other",
        source_locator=json.dumps({
            "schema_version": "dm_native_pdf_region_v1",
            "source_revision_id": "srev:reviewed",
            "content_sha256": "a" * 64,
            "page": 1,
            "left": 0.1,
            "top": 0.2,
            "right": 0.7,
            "bottom": 0.8,
        }),
    )

    def load(*args):
        pytest.fail("A mismatched locator must be rejected before loading PDF bytes")

    with pytest.raises(ValueError, match="PDF evidence revision differs from its locator"):
        render_admitted_pdf_evidence(evidence, space_id="fixture-world", load=load)


def test_statblock_pdf_quote_must_match_the_selected_crop():
    from application_state.agent_conversation.native_build_work_view import resolve_statblock_pdf_quote

    pin = {"revision_id": "rev:fixture"}
    work = {"saved_statblocks": [{"pdf_support": {"scope": pin, "support": [
        {"text": "Hit Points 207", "assertion_id": "assertion:fixture", "evidence_ref_id": "pdf-region:hp"},
        {"text": "Seeping Miasma", "assertion_id": "assertion:fixture", "evidence_ref_id": "pdf-region:action"},
    ]}}]}
    assert resolve_statblock_pdf_quote(work, "pdf0:0", "Hit Points 207") == (
        pin, "assertion:fixture", "pdf-region:hp",
    )
    with pytest.raises(ValueError):
        resolve_statblock_pdf_quote(work, "pdf0:1", "Hit Points 207")
    with pytest.raises(ValueError, match="not offered"):
        resolve_statblock_pdf_quote(work, "pdf0:2", "Hit Points 207")


@pytest.mark.parametrize("passages", [0, 1, 2])
def test_statblock_support_reads_only_the_exact_stored_passage(monkeypatch, passages):
    from dungeonmind.contracts.vnext.pdf_region import NativePdfRegionV1

    from apps.live_control_server.services import native_graph_inspection as inspection

    region = NativePdfRegionV1(
        schema_version="dm_native_pdf_region_v1",
        source_revision_id="srev:reviewed",
        content_sha256="a" * 64,
        page=1,
        left=0.1,
        top=0.2,
        right=0.7,
        bottom=0.8,
    )
    region_text_id = inspection.pdf_region_text_evidence_id("native", region)
    ids = ["pdf-region:reviewed"]
    second = region.model_copy(update={"page": 2})
    second_id = inspection.pdf_region_text_evidence_id("native", second)
    source_view = SimpleNamespace(epoch=1)
    access = SimpleNamespace(source_view=source_view)
    reference = SimpleNamespace(
        managed_world_id="world", native_world_id="native", binding_version=1,
        graph_revision="rev:graph", node_id="creature",
    )
    monkeypatch.setattr(inspection, "_pinned", lambda pin, principal: (None, None, access, pin, None))
    monkeypatch.setattr(inspection, "_response", lambda bound, pin, **payload: payload)
    monkeypatch.setattr(inspection, "_repository", lambda: SimpleNamespace(
        get_native_pdf_source=lambda *args: pytest.fail("Retrieval tried to load a PDF"),
        open_native_source_view=lambda *_: source_view,
    ))
    monkeypatch.setattr(inspection, "EntityReadService", lambda: SimpleNamespace(
        get_complete_entity=lambda *args: SimpleNamespace(
            found=True, completeness=SimpleNamespace(status="complete"),
            assertions=[
                SimpleNamespace(subject_entity_id="creature", assertion_id=f"assertion:{name}")
                for name in ("reviewed", "later", "last")
            ],
        ),
    ))
    evidence_reads = []

    def read_evidence(context, assertion_id):
        evidence_reads.append(assertion_id)
        refs = ids.copy()
        if passages and assertion_id == "assertion:reviewed":
            refs.append(region_text_id)
        if passages == 2 and assertion_id == "assertion:later":
            refs.append(second_id)
        return SimpleNamespace(
            available=True, completeness=SimpleNamespace(status="complete"),
            evidence=[SimpleNamespace(evidence_ref_id=ref, evidence_role="support") for ref in refs],
        )

    monkeypatch.setattr(inspection, "EvidenceReadService", lambda: SimpleNamespace(
        get_assertion_evidence=read_evidence,
    ))
    reads = []

    def open_text(context, ref_id):
        reads.append(ref_id)
        return SimpleNamespace(
            status="available", body_text="é Stored passage. Trailing text.",
            span_start_byte=3, span_end_byte=18,
        )

    monkeypatch.setattr(inspection, "open_admitted_native_text", open_text)
    regions = (region, second) if passages == 2 else (region, region)
    result = inspection.statblock_pdf_support(reference, regions, object())
    assertions = ["assertion:reviewed", "assertion:later", "assertion:last"]
    assert evidence_reads == assertions[:passages or 3]
    expected_refs = [region_text_id, second_id][:passages]
    assert reads == expected_refs
    assert result["support"] == [
        {"assertion_id": assertions[i], "evidence_ref_id": ref, "text": "Stored passage."}
        for i, ref in enumerate(expected_refs)
    ]


def test_creature_review_reopens_each_crop_but_parses_the_pdf_once(monkeypatch):
    from apps.live_control_server.services import build_pdf_region_render as renderer, native_pdf_evidence as evidence
    from dungeonmind.contracts.vnext.pdf_region import NativePdfRegionV1

    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    stream = BytesIO()
    writer.write(stream)
    pdf = stream.getvalue()
    regions = [
        NativePdfRegionV1(source_revision_id="srev:reviewed", content_sha256="a" * 64,
                          page=1, left=left, top=0, right=left + 0.5, bottom=1)
        for left in (0, 0.5)
    ]
    opened, parsed = [], []
    reader = renderer.PdfReader

    def open_crop(locator, *, space_id, load):
        opened.append(locator)
        return locator, pdf

    def count_reader(stream):
        parsed.append(stream.getvalue())
        return reader(stream)

    monkeypatch.setattr(evidence, "open_admitted_pdf_evidence", open_crop)
    monkeypatch.setattr(renderer, "PdfReader", count_reader)
    monkeypatch.setattr(renderer, "run", lambda *args, **kwargs: SimpleNamespace(stdout=b""))
    repo = SimpleNamespace(get_native_source_admission_receipt=lambda *_: None, get_native_pdf_source=None)
    access = SimpleNamespace(parsed=SimpleNamespace(get_evidence=lambda key: key))
    for _ in range(2):
        assert evidence.register_reviewed_region_text(repo, "world", regions, {}, access, None)[2] == ()
    assert len(set(opened)) == 2
    assert opened == opened[:2] * 2
    assert parsed == [pdf, pdf]


def test_page_raster_is_uncompressed_until_the_selected_crop():
    from pypdf.generic import DecodedStreamObject

    from apps.live_control_server.services.build_pdf_region_render import _render_page

    writer = PdfWriter()
    page = writer.add_blank_page(width=200, height=100)
    content = DecodedStreamObject()
    content.set_data(b"1 0 0 rg 0 0 100 100 re f 0 0 1 rg 100 0 100 100 re f")
    page.replace_contents(content)
    pdf = BytesIO()
    writer.write(pdf)
    raster = _render_page(pdf.getvalue(), 1)
    assert raster.startswith(b"P6")
    region = SimpleNamespace(page=1, left=0.4505, top=0, right=0.5505, bottom=1)
    cropped = render_region(pdf.getvalue(), region, render_page=lambda *_: raster)
    with Image.open(BytesIO(cropped)) as image:
        assert image.format == "PNG"
        assert image.size == (101, 500)
        assert image.getpixel((0, 250)) == (255, 0, 0)
        assert image.getpixel((100, 250)) == (0, 0, 255)
