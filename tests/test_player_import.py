import asyncio
from io import BytesIO
import json

import httpx
import pytest
from fastapi import HTTPException
from pypdf import PdfWriter

from apps.live_control_server.services import player_import as importer
from tests.test_build_pdf_statblock_extraction import _inline_openai_platform_lookup


def test_visual_player_import_wire(monkeypatch):
    _inline_openai_platform_lookup(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "fixture")
    pdf = PdfWriter()
    pdf.add_blank_page(200, 200)
    out = BytesIO()
    pdf.write(out)
    pages = importer.render(out.getvalue(), 1)
    calls = []

    async def check():
        calls.append("owner")

    def handle(request):
        body = json.loads(request.content)
        assert calls == ["owner"]
        assert body["model"] == "gpt-6-luna" and body["store"] is False
        assert body["input"] == pages and body["input"][0]["content"][1][
            "image_url"
        ].startswith("data:image/png;base64,iVBOR")
        schema = body["text"]["format"]["schema"]
        data = {
            k: (dict.fromkeys(v["properties"]) if v["type"] == "object" else None)
            for k, v in schema["properties"].items()
        }
        data.update(name="Scout", current_hp=0)
        return httpx.Response(
            200,
            request=request,
            json={
                "id": "resp_test",
                "object": "response",
                "created_at": 1,
                "status": "completed",
                "model": body["model"],
                "output": [
                    {
                        "type": "message",
                        "id": "msg_test",
                        "role": "assistant",
                        "status": "completed",
                        "content": [
                            {
                                "type": "output_text",
                                "text": json.dumps(data),
                                "annotations": [],
                            }
                        ],
                    }
                ],
            },
        )

    result = asyncio.run(
        importer.extract(pages, check, transport=httpx.MockTransport(handle))
    )
    assert result["name"] == "Scout" and result["level"] is None
    assert result["current_hp"] == 0 and result["max_hp"] is None
    assert result["player"] == "" and result["extraction"] == "luna"


def test_render_limit_before_work():
    with pytest.raises(HTTPException, match="ten pages"):
        importer.render(b"", 11)


def test_owner_revocation_stops_visual_dispatch(monkeypatch):
    _inline_openai_platform_lookup(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "fixture")
    calls = []

    async def denied():
        calls.append("denied")
        raise HTTPException(403, "Revoked")

    def handle(request):
        calls.append("sent")
        return httpx.Response(403)

    pages = [{"role": "user", "content": [{"type": "input_text", "text": importer.PROMPT}]}]
    with pytest.raises(Exception):
        asyncio.run(importer.extract(pages, denied, transport=httpx.MockTransport(handle)))
    assert calls == ["denied"]
