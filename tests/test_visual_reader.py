"""The reader retains only typed, bounded regions on the original raster."""

import asyncio
from base64 import b64decode
from io import BytesIO
import json

from generationengine import GenerationEngineError
import httpx
from PIL import Image
from pydantic import ValidationError
import pytest

from apps.live_control_server.models.visual_evidence import VisualReadingCandidates, visual_pixel_regions
from apps.live_control_server.services import automatic_visual_reader as reader


def test_visual_region_points_to_exif_oriented_original():
    original = BytesIO()
    image = Image.new("RGB", (2800, 400), "white")
    exif = Image.Exif()
    exif[274] = 6
    image.save(original, format="JPEG", exif=exif)
    assert reader._reader_image(original.getvalue())[1:] == (400, 2800)
    record = {"kind": "visible_text", "text": "Harrow Gate", "left": 125, "top": 250, "right": 500, "bottom": 750}
    reading = VisualReadingCandidates.model_validate({"regions": [record, record]})
    assert visual_pixel_regions(reading, width=400, height=2800) == [
        {**record, "left": 50, "top": 700, "right": 200, "bottom": 2100},
    ]


@pytest.mark.parametrize("change", [
    {"kind": "place_identity"},
    {"text": " "},
    {"right": 1001},
    {"bottom": 250},
    {"entity_id": "ent:unsupported"},
])
def test_visual_region_rejects_unsupported_meaning_and_geometry(change):
    record = {"kind": "observation", "text": "A tower beside a gate", "left": 125, "top": 250, "right": 500, "bottom": 750}
    with pytest.raises(ValidationError):
        VisualReadingCandidates.model_validate({"regions": [{**record, **change}]})

def test_reader_dispatch_contains_only_the_image_and_bounded_task(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "fixture")
    monkeypatch.setattr(reader, "_model", lambda: "gpt-6-luna")
    original = BytesIO()
    Image.new("RGB", (80, 50), "white").save(original, format="PNG")
    calls = []

    def handle(request):
        calls.append(json.loads(request.content))
        return httpx.Response(200, json={
            "id": "resp_visual_fixture", "object": "response", "created_at": 1,
            "model": "gpt-6-luna", "status": "completed",
            "output": [{
                "id": "msg_visual_fixture", "type": "message", "role": "assistant",
                "status": "completed", "content": [{
                    "type": "output_text", "text": '{"regions":[]}', "annotations": [],
                }],
            }],
            "usage": {"input_tokens": 25, "output_tokens": 9, "total_tokens": 34},
        })

    from apps.live_control_server.services.provider_transcript import capture_calls
    with capture_calls() as trace:
        result = asyncio.run(reader.read_visual_evidence(original.getvalue(), transport=httpx.MockTransport(handle)))
    call, = trace.values()
    assert json.loads(call["request"]) == calls[0]
    assert json.loads(call["response"])["id"] == "resp_visual_fixture"
    assert (result["width"], result["height"], result["regions"]) == (80, 50, [])
    assert result["usage"]["requested_model"] == "gpt-6-luna"
    assert len(calls) == 1
    body = calls[0]
    assert body["instructions"] == reader._INSTRUCTIONS
    assert not body.get("tools")
    assert body["store"] is False
    assert body["input"] == reader._image_input(reader._PROMPT, reader._reader_image(original.getvalue())[0])

def test_transparent_pixel_contents_are_excluded_from_reader_input():
    original = BytesIO()
    Image.new("RGBA", (12, 9), (220, 0, 25, 0)).save(original, format="PNG")
    image, width, height = reader._reader_image(original.getvalue())
    with Image.open(BytesIO(b64decode(image.split(",", 1)[1]))) as raster:
        assert raster.size == (width, height) == (12, 9)
        assert set(raster.getdata()) == {(255, 255, 255)}


def test_expired_claim_cannot_dispatch_a_model_call(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "fixture")
    monkeypatch.setattr(reader, "_model", lambda: "gpt-6-luna")
    claim = object()
    monkeypatch.setattr(reader, "renew_visual_reading", lambda work: work is not claim)
    original = BytesIO()
    Image.new("RGB", (80, 50), "white").save(original, format="PNG")

    def handle(request):
        pytest.fail("An expired image claim reached the provider transport")

    with pytest.raises(GenerationEngineError):
        asyncio.run(reader.read_visual_evidence(
            original.getvalue(), current_work=claim, transport=httpx.MockTransport(handle),
        ))


def test_map_labels_require_one_world_place_and_explicit_depiction():
    from apps.live_control_server.services.automatic_map_grounding import MapPlaceMatch, match_map_label
    from apps.live_control_server.services.automatic_markdown_identity import PublicationIdentity

    place = PublicationIdentity("gate", None, "location", ("Harrow Gate",))
    namesake = PublicationIdentity("other", "campaign", "location", ("Harrow Gate",))
    character = PublicationIdentity("npc", None, "character", ("Harrow Gate",))
    assert match_map_label("HARROW GATE", (place, character), selected_place_id="gate") == MapPlaceMatch("gate", "HARROW GATE")
    assert match_map_label("HARROW GATE", (place, namesake), selected_place_id="gate") is None
    assert match_map_label("HARROW GATE", (namesake,), selected_place_id="other") is None
    assert match_map_label("HARROW GATE", (place, character), selected_place_id="npc") is None
    assert match_map_label("GATE", (place,), selected_place_id="gate") is None

def test_visual_backlog_does_not_starve_ready_maps(monkeypatch):
    from types import SimpleNamespace

    from apps.live_control_server import config
    from apps.live_control_server.services import automatic_map_publication

    async def run():
        stop = asyncio.Event()
        events = []

        def sweep(_stop):
            events.append("map")

        async def visual(_, **kwargs):
            events.append("visual")
            stop.set()
            return {"regions": []}

        monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: "current-core")
        monkeypatch.setattr(automatic_map_publication, "reconcile_map_publications", sweep)
        monkeypatch.setattr(reader, "claim_visual_reading", lambda: SimpleNamespace(
            asset_id="asset", owner="owner", content_sha256="digest",
        ))
        monkeypatch.setattr(reader, "read_staged_bytes", lambda *_: b"image")
        monkeypatch.setattr(reader, "read_visual_evidence", visual)
        monkeypatch.setattr(reader, "settle_visual_reading", lambda *_: None)
        await reader.run_visual_reader(stop)
        assert events == ["map", "visual"]

    asyncio.run(run())
