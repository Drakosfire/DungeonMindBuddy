from contextlib import nullcontext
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

    wire = []

    def handle(request):
        wire.append(request.content)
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

    from apps.live_control_server.services.provider_transcript import capture_calls
    with capture_calls() as captured:
        result = asyncio.run(
            importer.extract(pages, check, transport=httpx.MockTransport(handle))
        )
    call, = captured.values()
    assert call["request"].encode() == wire[0]
    assert "Scout" in call["response"]
    assert "Authorization" not in json.dumps(call)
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


@pytest.mark.parametrize("binary", [False, True])
@pytest.mark.parametrize("level,flag", [(None, False), (3, True)])
def test_inconsistent_level_profile_rejected_before_save(monkeypatch, binary, level, flag):
    from contextlib import nullcontext
    from uuid import uuid4

    from apps.live_control_server.routes import players

    monkeypatch.setattr(players, "authorized", lambda *_: nullcontext((None, None, 1)))
    data = dict(native_world_id="test", binding_version=1, graph_revision="r",
                operation_id=str(uuid4()), expected=0, level_free=flag,
                sheet=dict(name="Pilot", extraction="manual", level=level))
    if not binary:
        data["pdf"] = "JVBERg=="
    raw = json.dumps(data).encode() + (b"\n%PDF" if binary else b"")
    with pytest.raises(HTTPException) as exc:
        players.save(None, "test", raw, binary)
    assert exc.value.status_code == 422


@pytest.mark.parametrize("binary", [False, True])
def test_explicit_level_free_save(monkeypatch, binary):
    from contextlib import nullcontext
    from types import SimpleNamespace
    from uuid import uuid4

    from apps.live_control_server.routes import players

    scope = players.store.Scope(world_id="test", native_world_id="test")
    monkeypatch.setattr(players, "authorized", lambda *_: nullcontext((SimpleNamespace(subject="owner"), scope, 1)))
    monkeypatch.setattr(players, "catalog", lambda *_: {"characters": [{"id": "pilot"}]})
    monkeypatch.setattr(players, "check", lambda *_: None)
    monkeypatch.setattr(players, "validate_pdf", lambda *_: None)
    monkeypatch.setattr(players.store, "reserve", lambda *_: nullcontext())
    monkeypatch.setattr(players.store, "append", lambda _, **kw: kw)
    data = dict(native_world_id="test", binding_version=1, graph_revision="r",
                operation_id=str(uuid4()), expected=0, pc_id="pilot", level_free=True,
                sheet=dict(name="Pilot", extraction="manual", level=None))
    if not binary:
        data["pdf"] = "JVBERg=="
    raw = json.dumps(data).encode() + (b"\n%PDF" if binary else b"")
    saved = players.save(None, "test", raw, binary)
    assert saved["sheet"].level is None and saved["pdf"] == b"%PDF"


@pytest.mark.parametrize("revoked", [True, False])
def test_failed_private_extraction_rechecks_access(monkeypatch, revoked):
    from fastapi import Response
    from apps.live_control_server.routes import players

    async def uploaded(_):
        return b"%PDF"

    async def extract(*_):
        raise RuntimeError("private exception")

    def check(*_):
        if revoked:
            raise HTTPException(403, "revoked")

    monkeypatch.setattr(players, "authorized", lambda *_: nullcontext((None, None, 1)))
    monkeypatch.setattr(players, "_uploaded_pdf", uploaded)
    monkeypatch.setattr(players, "validate_pdf", lambda _: 1)
    monkeypatch.setattr(importer, "render", lambda *_: ["page"])
    monkeypatch.setattr(importer, "extract", extract)
    monkeypatch.setattr(players, "check", check)
    task = players.extract_sheet(None, Response(), "test", True)
    if revoked:
        with pytest.raises(HTTPException) as exc:
            asyncio.run(task)
        assert exc.value.status_code == 403
    else:
        response = asyncio.run(task)
        assert response.status_code == 503
        assert response.headers["cache-control"] == "no-store"
        assert json.loads(response.body)["trace"]["outcome"] == "Failed"
        assert b"private exception" not in response.body
