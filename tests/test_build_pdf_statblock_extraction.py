import asyncio
import json
from pathlib import Path

import httpx
import pytest
from generationengine.failures import FailureCode

from apps.live_control_server.services import build_pdf_statblock_extraction as extraction


def _inline_openai_platform_lookup(monkeypatch):
    # The SDK runs this host-only lookup in asyncio.to_thread. The local Python
    # runtime returns its result but leaves the selector loop asleep, so keep
    # this unrelated metadata lookup inline in provider-wire tests.
    import openai._base_client

    def asyncify(function):
        async def call(*args, **kwargs):
            return function(*args, **kwargs)
        return call

    monkeypatch.setattr(openai._base_client, "asyncify", asyncify)


def test_model_request_contains_transcriptions_and_guidance_only(monkeypatch):
    _inline_openai_platform_lookup(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "fixture-key")
    monkeypatch.setattr(extraction, "_model", lambda: "gpt-6-luna")
    calls = []
    def handle(request):
        calls.append(json.loads(request.content))
        return httpx.Response(400, json={"error": {"message": "fixture stop"}})

    with pytest.raises(extraction.StatblockExtractionError):
        asyncio.run(extraction.extract_statblock(
            ["Armor Class 16 transcription", "actions transcription"],
            "Preserve the printed action names.",
            transport=httpx.MockTransport(handle),
        ))

    assert len(calls) == 1
    body = calls[0]
    assert body["model"] == "gpt-6-luna"
    assert body["input"] == json.dumps({
        "author_guidance": "Preserve the printed action names.",
        "ocr_transcriptions": ["Armor Class 16 transcription", "actions transcription"],
    }, ensure_ascii=False)
    assert body["instructions"] == extraction.INSTRUCTIONS
    assert not body.get("tools")
    prompt = body["input"]
    for forbidden in ("source_revision_id", "content_sha256", "page_number", "left", "receipt", "telemetry"):
        assert forbidden not in prompt
    assert body["text"]["format"]["name"] == extraction.SCHEMA_NAME
    assert body["text"]["format"]["strict"] is True
    wire_schema = body["text"]["format"]["schema"]
    assert '"$ref"' not in json.dumps(wire_schema)
    assert "$defs" not in wire_schema



def test_valid_structured_response_becomes_a_complete_candidate(monkeypatch):
    _inline_openai_platform_lookup(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "fixture-key")
    monkeypatch.setattr(extraction, "_model", lambda: "gpt-6-luna")
    from apps.live_control_server.integrations.dungeonmind_statblocks.generated import StatblockDefinitionV1Input

    fixture = Path(__file__).parent / "fixtures" / "statblocks" / "v1" / "candidate-response.json"
    definition = StatblockDefinitionV1Input.model_validate(
        json.loads(fixture.read_text())["definition"],
    ).model_dump(mode="json", by_alias=True)
    output = json.dumps({"status": "complete", "definition": definition, "missing_details": []})
    calls = []

    def handle(request):
        body = json.loads(request.content)
        calls.append(body)
        response = {
            "id": "resp_pdf_statblock_fixture",
            "object": "response",
            "created_at": 1,
            "status": "completed",
            "model": body["model"],
            "output": [{
                "type": "message", "id": "msg_pdf_statblock_fixture", "role": "assistant",
                "status": "completed",
                "content": [{"type": "output_text", "text": output, "annotations": []}],
            }],
        }
        return httpx.Response(200, request=request, json=response)

    from apps.live_control_server.services.provider_transcript import capture_calls
    with capture_calls() as trace:
        result = asyncio.run(extraction.extract_statblock(
            ["Ironhide Brute. Armor Class 15."], "Preserve printed values.",
            transport=httpx.MockTransport(handle),
        ))
    call, = trace.values()
    assert "Ironhide Brute" in call["request"]
    assert json.loads(call["response"])["output"][0]["id"] == "msg_pdf_statblock_fixture"
    assert result.status == "complete"
    assert result.definition.model_dump(mode="json", by_alias=True) == definition
    assert result.missing_details == []
    assert len(calls) == 1


@pytest.mark.parametrize("failure_code", list(FailureCode))
def test_generation_failure_is_observed_without_exposing_prompt(monkeypatch, caplog, failure_code):
    from generationengine import GenerationEngineError
    from generationengine.failures import InferenceFailure
    from generationengine.observation import InferenceObservation, ObservationState

    monkeypatch.setenv("OPENAI_API_KEY", "fixture-key")
    monkeypatch.setattr(extraction, "_model", lambda: "gpt-6-luna")
    error = GenerationEngineError(
        InferenceFailure.from_code(failure_code, message="private fixture diagnostic"),
        InferenceObservation(
            provider="openai", requested_model="gpt-6-luna", resolved_model="gpt-6-luna",
            response_model="gpt-6-luna-2026-10-01", provider_response_id="resp-safe-id",
            provider_request_id="req-safe-id", provider_transport="openai-responses",
            provider_attempt_count=1,
            latency_ms=1, retry_count=0, state=ObservationState.FAILED,
            failure_code=failure_code,
        ),
    )

    class FailedClient:
        async def generate_structured(self, *_args, **_kwargs):
            raise error

        async def aclose(self):
            return None

    monkeypatch.setattr(extraction, "GenerationClient", lambda **_kwargs: FailedClient())
    with pytest.raises(extraction.StatblockExtractionError) as captured:
        asyncio.run(extraction.extract_statblock(["OCR text"], "Keep printed values."))

    expected = (
        "pdf_statblock_output_invalid"
        if failure_code is FailureCode.STRUCTURED_OUTPUT_INVALID
        else f"pdf_statblock_generation_{failure_code.value.lower()}"
    )
    assert captured.value.code == expected
    assert str(captured.value) == expected
    assert "private fixture diagnostic" not in str(captured.value)
    assert f"code={failure_code.value}" in caplog.text
    assert "provider=openai" in caplog.text
    assert "requested_model=gpt-6-luna" in caplog.text
    assert "response_model=gpt-6-luna-2026-10-01" in caplog.text
    assert "response_id=resp-safe-id" in caplog.text
    assert "request_id=req-safe-id" in caplog.text
    assert "provider_transport=openai-responses" in caplog.text
    assert "provider_attempt_count=1" in caplog.text
    assert "OCR text" not in caplog.text
    assert "Keep printed values." not in caplog.text


def test_extraction_prompt_does_not_add_host_locators():
    prompt = extraction.extraction_prompt(["OCR text"], "author note")
    assert json.loads(prompt) == {
        "author_guidance": "author note",
        "ocr_transcriptions": ["OCR text"],
    }


def test_incomplete_output_requires_missing_details():
    with pytest.raises(ValueError):
        extraction.StatblockExtractionOutput.model_validate({
            "status": "incomplete", "definition": None, "missing_details": [],
        })


@pytest.mark.parametrize(("unresolved", "interrupt"), [
    ("movement", None), ("proficiency_bonus", None),
    ("movement", "render"), ("movement", "ocr"), ("movement", "model"),
    ("movement", "revoke"),
])
@pytest.mark.parametrize("traced", [False, True])
def test_pdf_regions_create_only_a_source_linked_review_draft(monkeypatch, unresolved, interrupt, traced):
    from pathlib import Path
    from fastapi import HTTPException
    from application_state import pdf_statblock_review
    from apps.live_control_server.integrations.dungeonmind_statblocks.generated import StatblockDefinitionV1Input
    from apps.live_control_server.routes import agent
    from uuid import UUID

    fixtures = Path(__file__).parent / "fixtures" / "statblocks" / "v1"
    definition = json.loads((fixtures / "candidate-response.json").read_text())["definition"]
    candidate = StatblockDefinitionV1Input.model_validate(definition)
    calls = []
    saved = {}

    def authorize(request):
        if request.headers.get("authorization") != "Bearer fixture":
            raise HTTPException(status_code=401)

    monkeypatch.setattr("apps.live_control_server.services.hosted_native_graph_access.require_build_pdf_access", lambda request, _world: authorize(request))
    monkeypatch.setattr(agent, "_verified_world_id", lambda world: world)

    class Region:
        def __init__(self, values):
            self.values = values

        @property
        def page(self):
            return self.values["page"]

        def model_dump(self, *, mode):
            return {"schema_version": "dm_native_pdf_region_v1", **self.values}

    def open_region(world, locator, request, **kwargs):
        calls.append(("open", locator["page"]))
        return b"verified PDF", Region(locator)

    from apps.live_control_server.integrations.dungeonmind import native_world_source_admission as sources

    binding = current = object()
    monkeypatch.setattr(sources, "_source_world_binding", lambda *_: current)
    monkeypatch.setattr(agent, "_read_build_pdf", lambda *a, **kw: (*open_region(*a, **kw), None, binding))

    def render(*args, **kwargs):
        nonlocal current
        if interrupt == "render":
            current = object()
        return b"verified crop"

    monkeypatch.setattr(agent, "_render_build_pdf_region", render)

    def read_crop(crop):
        nonlocal current
        calls.append(("ocr", crop))
        if len(calls) == 4:
            if interrupt == "ocr":
                current = object()
            if interrupt == "revoke":
                request.headers.clear()
        from apps.live_control_server.services.build_pdf_ocr import _attempt, _text
        with _attempt(crop, "Local OCR") as record:
            return {"text": _text(json.dumps({"text": f"OCR for region {len(calls)}"}).encode(), record)}

    monkeypatch.setattr(agent, "read_crop_png", read_crop)

    definition = candidate.model_dump(mode="json", by_alias=True)
    if unresolved == "movement":
        definition["movement"] = None
    else:
        definition["challenge"]["proficiency_bonus"] = None

    async def extract(transcriptions, instruction):
        nonlocal current
        if interrupt == "model":
            current = object()
        calls.append(("extract", transcriptions, instruction))
        return extraction.StatblockExtractionOutput(
            status="complete", definition=extraction.PdfStatblockDraftDefinition.model_validate(
                definition,
            ), missing_details=[],
        )

    monkeypatch.setattr(extraction, "extract_statblock", extract)

    def save_review(*, world_id, review_id, expected_revision, definition, regions):
        assert expected_revision == 0
        result = {"revision": 1, "definition": definition, "regions": regions}
        saved[world_id, str(review_id)] = result
        return result

    monkeypatch.setattr(pdf_statblock_review, "save_review", save_review)
    monkeypatch.setattr(
        pdf_statblock_review, "read_review",
        lambda *, world_id, review_id: saved.get((world_id, str(review_id))),
    )

    review_id = "00000000-0000-4000-8000-000000000088"
    regions = [
        {"source_revision_id": "srev:one", "content_sha256": "a" * 64,
         "page": 1, "left": 0.0, "top": 0.0, "right": 0.5, "bottom": 1.0},
        {"source_revision_id": "srev:one", "content_sha256": "a" * 64,
         "page": 2, "left": 0.1, "top": 0.0, "right": 0.9, "bottom": 1.0},
    ]
    payload = {"regions": regions, "instruction": "Keep the printed names."}
    if traced:
        payload["trace"] = True

    class Request:
        def __init__(self, authorization=None):
            self.headers = {} if authorization is None else {"authorization": authorization}

    with pytest.raises(HTTPException) as unauthorized:
        agent.post_extract_pdf_statblock_review("world-a", UUID(review_id), payload, Request())
    assert unauthorized.value.status_code == 401
    assert calls == []

    if interrupt:
        request = Request("Bearer fixture")
        with pytest.raises(HTTPException) as stopped:
            agent.post_extract_pdf_statblock_review("world-a", UUID(review_id), payload, request)
        assert stopped.value.status_code == (401 if interrupt == "revoke" else 409)
        assert len(calls) == {"render": 1, "ocr": 4, "revoke": 4, "model": 5}[interrupt]
        assert not saved
        return

    response = agent.post_extract_pdf_statblock_review(
        "world-a", UUID(review_id), payload, Request("Bearer fixture"),
    )
    if traced:
        assert response.headers["cache-control"] == "no-store"
        response = json.loads(response.body)
        trace = response.pop("trace")
        assert [json.loads(c["response"])["text"] for c in trace["calls"]] == [
            "OCR for region 2", "OCR for region 4"]
        assert trace["result"] == response
    assert response["revision"] == 1
    assert response["definition"] == definition
    assert "source_confirmation_required" not in response
    assert response["regions"] == [
        {"schema_version": "dm_native_pdf_region_v1", **region} for region in regions
    ]
    assert calls[:4] == [("open", 1), ("ocr", b"verified crop"),
                         ("open", 2), ("ocr", b"verified crop")]
    assert calls[4] == ("extract", ["OCR for region 2", "OCR for region 4"],
                        "Keep the printed names.")
    assert len(saved) == 1
    repeated = agent.post_extract_pdf_statblock_review(
        "world-a", UUID(review_id), payload, Request("Bearer fixture"),
    )
    if traced:
        repeated = json.loads(repeated.body)
    assert repeated == response
    assert agent.get_pdf_statblock_review("world-a", UUID(review_id), Request("Bearer fixture")) == response
    assert len([call for call in calls if call[0] == "extract"]) == 1


def _stub_pdf_region(monkeypatch, region):
    from apps.live_control_server.integrations.dungeonmind import native_world_source_admission as sources
    from apps.live_control_server.routes import agent

    binding = object()
    monkeypatch.setattr(sources, "_source_world_binding", lambda *_: binding)
    monkeypatch.setattr(agent, "_read_build_pdf", lambda *args, **kwargs: (b"PDF", region, None, binding))


@pytest.mark.parametrize("rebind", [False, True])
def test_incomplete_pdf_statblock_extraction_does_not_save(monkeypatch, rebind):
    from fastapi import HTTPException
    from application_state import pdf_statblock_review
    from apps.live_control_server.routes import agent
    from uuid import UUID

    def authorize(request):
        if request.headers.get("authorization") != "Bearer fixture":
            raise HTTPException(status_code=401)

    monkeypatch.setattr("apps.live_control_server.services.hosted_native_graph_access.require_build_pdf_access", lambda request, _world: authorize(request))
    monkeypatch.setattr(agent, "_verified_world_id", lambda world: world)

    class Region:
        page = 1
        def model_dump(self, *, mode):
            return {"schema_version": "dm_native_pdf_region_v1", **locator}

    locator = {"source_revision_id": "srev:one", "content_sha256": "a" * 64,
               "page": 1, "left": 0.0, "top": 0.0, "right": 1.0, "bottom": 1.0}
    _stub_pdf_region(monkeypatch, Region())
    monkeypatch.setattr(agent, "_render_build_pdf_region", lambda *args, **kwargs: b"PNG")
    monkeypatch.setattr(agent, "read_crop_png", lambda crop: {"text": "partial transcription"})

    async def incomplete(transcriptions, instruction):
        if rebind:
            from apps.live_control_server.integrations.dungeonmind import native_world_source_admission as sources
            monkeypatch.setattr(sources, "_source_world_binding", lambda *_: object())
        return extraction.StatblockExtractionOutput(
            status="incomplete", definition=None, missing_details=["Hit Points", "ability scores"],
        )

    monkeypatch.setattr(extraction, "extract_statblock", incomplete)
    writes = []
    monkeypatch.setattr(pdf_statblock_review, "save_review", lambda **kwargs: writes.append(kwargs))
    monkeypatch.setattr(pdf_statblock_review, "read_review", lambda **kwargs: None)

    class Request:
        headers = {"authorization": "Bearer fixture"}

    review_id = UUID("00000000-0000-4000-8000-000000000089")
    with pytest.raises(HTTPException) as response:
        agent.post_extract_pdf_statblock_review(
            "world-a", review_id, {"regions": [locator], "instruction": ""}, Request(),
        )
    if rebind:
        assert response.value.status_code == 409
        assert "Hit Points" not in str(response.value.detail)
        assert writes == []
        return
    assert response.value.status_code == 422
    assert response.value.detail == {
        "code": "pdf_statblock_extraction_incomplete", "missing_details": ["Hit Points", "ability scores"],
    }
    assert writes == []


@pytest.mark.parametrize("failure", ["invalid_region", "ocr", "invalid_png", "model"])
def test_pdf_statblock_failures_never_save_a_review(monkeypatch, failure):
    from fastapi import HTTPException
    from application_state import pdf_statblock_review
    from apps.live_control_server.routes import agent

    monkeypatch.setattr("apps.live_control_server.services.hosted_native_graph_access.require_build_pdf_access", lambda *_: None)
    monkeypatch.setattr(agent, "_verified_world_id", lambda world: world)
    locator = {"source_revision_id": "srev:one", "content_sha256": "a" * 64,
               "page": 1, "left": 0.0, "top": 0.0, "right": 1.0, "bottom": 1.0}
    calls = []

    if failure == "invalid_region":
        def reject_region(*args, **kwargs):
            calls.append("region")
            raise HTTPException(status_code=403, detail={"code": "pdf_source_not_authorized"})

        monkeypatch.setattr(agent, "_read_build_pdf", reject_region)
    else:
        class Region:
            page = 1

            def model_dump(self, *, mode):
                return {"schema_version": "dm_native_pdf_region_v1", **locator}

        _stub_pdf_region(monkeypatch, Region())
        monkeypatch.setattr(agent, "_render_build_pdf_region", lambda *args, **kwargs: b"PNG")
        if failure in ("ocr", "invalid_png"):
            from io import BytesIO
            from PIL import Image

            png = BytesIO()
            Image.new("RGB", (8, 8)).save(png, format="PNG")
            monkeypatch.setenv("BUDDY_OCR_REMOTE_URL", "")
            monkeypatch.delenv("BUDDY_OCR_REMOTE_TOKEN", raising=False)

            def render(*args, **kwargs):
                calls.append("render")
                return png.getvalue() if failure == "ocr" else b"invalid"

            monkeypatch.setattr(agent, "_render_build_pdf_region", render)
            monkeypatch.setattr(extraction, "extract_statblock", lambda *_: pytest.fail("unexpected generation"))
        else:
            monkeypatch.setattr(agent, "read_crop_png", lambda crop: {"text": "Ironhide Brute"})

            async def reject_model(transcriptions, instruction):
                calls.append("model")
                raise extraction.StatblockExtractionError("pdf_statblock_generation_provider_error")

            monkeypatch.setattr(extraction, "extract_statblock", reject_model)
            from src.llm import generation_sync
            monkeypatch.setattr(generation_sync, "run_awaitable_sync", lambda factory: asyncio.run(factory()))

    writes = []
    monkeypatch.setattr(pdf_statblock_review, "save_review", lambda **kwargs: writes.append(kwargs))
    monkeypatch.setattr(pdf_statblock_review, "read_review", lambda **kwargs: None)
    try:
        agent.post_extract_pdf_statblock_review(
            "world-a", "00000000-0000-4000-8000-000000000090",
            {"regions": [locator], "instruction": ""}, object(),
        )
    except HTTPException as response:
        status_code, detail = response.status_code, response.detail
    else:
        pytest.fail("expected the route to reject the failed PDF statblock request")

    assert status_code == {"invalid_region": 403, "invalid_png": 422}.get(failure, 503)
    assert writes == []
    assert calls == {"invalid_region": ["region"], "model": ["model"]}.get(failure, ["render"])
    if failure == "ocr":
        assert detail == {"code": "pdf_statblock_ocr_unavailable"}
    if failure == "model":
        assert detail == {"code": "pdf_statblock_generation_provider_error"}


def test_extraction_prompt_pairs_embedded_text_with_ocr_by_region():
    import json

    from apps.live_control_server.services.build_pdf_statblock_extraction import extraction_prompt

    payload = json.loads(extraction_prompt(
        ["first crop OCR", "second crop OCR"],
        "",
        [None, "second crop embedded text"],
    ))
    assert payload["ocr_transcriptions"] == ["first crop OCR", "second crop OCR"]
    assert payload["embedded_texts"] == [None, "second crop embedded text"]


def test_validate_pdf_region_uses_open_authority_without_returning_pdf(monkeypatch):
    from fastapi import HTTPException
    from apps.live_control_server.routes import agent

    from apps.live_control_server.integrations.dungeonmind import native_world_source_admission as sources

    binding = object()
    monkeypatch.setattr(sources, "_source_world_binding", lambda _, world: binding)
    request = object()
    locator = {"revision": "exact"}
    seen = []

    def authorize(world, body, incoming, **kwargs):
        assert incoming is request and kwargs["hosted_read"]
        seen.append((world, body))
        if world != "allowed":
            raise HTTPException(status_code=403)
        if body != locator:
            raise HTTPException(status_code=404)
        return b"%PDF-verified fixture", object(), None, binding

    monkeypatch.setattr(agent, "_read_build_pdf", authorize)
    monkeypatch.setattr("apps.live_control_server.services.hosted_native_graph_access.require_build_pdf_access", lambda *_: None)
    validated = agent.post_validate_build_pdf_region("allowed", locator, request)
    reopened = agent.post_open_build_pdf_source("allowed", locator, request)
    assert validated.status_code == 204
    assert validated.body == b""
    assert validated.headers["cache-control"] == "no-store"
    assert reopened.body == b"%PDF-verified fixture"
    assert seen == [("allowed", locator), ("allowed", locator)]
    for world, body, status in (("foreign", locator, 403), ("allowed", {}, 404)):
        with pytest.raises(HTTPException) as error:
            agent.post_validate_build_pdf_region(world, body, request)
        assert error.value.status_code == status


def test_request_page_renderer_reuses_only_exact_pdf_page(monkeypatch):
    from io import BytesIO
    from types import SimpleNamespace

    from PIL import Image

    from apps.live_control_server.services import build_pdf_region_render as renderer

    encoded = BytesIO()
    Image.new("RGB", (10, 10), "white").save(encoded, format="PPM")
    calls = []

    def rasterize(pdf, page, *, reader):
        calls.append((pdf, page))
        return encoded.getvalue()

    monkeypatch.setattr(renderer, "_render_page", rasterize)
    cached = renderer.request_pdf_tools()[0]
    first = SimpleNamespace(page=1, left=0, top=0, right=0.5, bottom=0.5)
    second = SimpleNamespace(page=1, left=0, top=0, right=0.7, bottom=0.7)
    for region in (first, second):
        assert renderer.render_region(b"pdf-a", region, render_page=cached) == (
            renderer.render_region(b"pdf-a", region, render_page=lambda *_: encoded.getvalue())
        )
    renderer.render_region(b"pdf-b", first, render_page=cached)
    renderer.render_region(b"pdf-b", SimpleNamespace(**{**vars(first), "page": 2}), render_page=cached)
    renderer.render_region(b"pdf-b", first, render_page=renderer.request_pdf_tools()[0])
    assert calls == [(b"pdf-a", 1), (b"pdf-b", 1), (b"pdf-b", 2), (b"pdf-b", 1)]


def test_extraction_shares_only_the_last_exact_reader_across_render_and_text(monkeypatch):
    from io import BytesIO
    from types import SimpleNamespace

    from pypdf import PdfWriter

    from apps.live_control_server.services import build_pdf_region_render as renderer

    def document(width):
        writer = PdfWriter()
        writer.add_blank_page(width, 100)
        writer.add_blank_page(width, 200)
        out = BytesIO()
        writer.write(out)
        return out.getvalue()

    a, b = document(100), document(125)
    opened = []
    original = renderer.PdfReader

    def count(stream):
        opened.append(stream.getvalue())
        return original(stream)

    def convert(args, **kwargs):
        if args[0] == "pdftotext":
            assert args[args.index("-H") + 1] == "200"
            assert args[args.index("-W") + 1] == "100"
        return SimpleNamespace(stdout=b"result")

    monkeypatch.setattr(renderer, "PdfReader", count)
    monkeypatch.setattr(renderer, "run", convert)
    render, text = renderer.request_pdf_tools()
    assert render(a, 1) == render(a, 2) == b"result"
    region = SimpleNamespace(page=2, left=0, top=0, right=1, bottom=1)
    assert text(memoryview(a).tobytes(), region) == "result"
    assert opened == [a]
    render(b, 1)
    text(a, region)
    renderer.request_pdf_tools()[1](a, region)
    assert opened == [a, b, a, a]


@pytest.mark.parametrize("reject", [True, False])
def test_private_ocr_wire_and_token_boundary(monkeypatch, reject):
    from contextlib import contextmanager
    from apps.live_control_server.services import build_pdf_ocr as ocr

    wire = []
    calls = {}

    @contextmanager
    def mocked(method, url, **kwargs):
        wire.append(kwargs["content"])
        assert kwargs["headers"]["Authorization"] == "Bearer secret"
        response = httpx.Response(403 if reject else 200, request=httpx.Request(method, url),
                                  stream=httpx.ByteStream(b'{"text": "exact OCR"}'))
        yield response

    monkeypatch.setattr(httpx, "stream", mocked)
    with ocr.observe_ocr(calls):
        try:
            text = ocr.read_remote_text(b"fixture", "http://localhost/ocr", "secret")
        except httpx.HTTPStatusError:
            assert reject
        else:
            assert not reject and text == "exact OCR"
    call, = calls.values()
    assert wire == [b"fixture"]
    assert call["request"] == "Zml4dHVyZQ=="
    assert "secret" not in json.dumps(call)
    if reject:
        assert call["status"] == 403 and "response" not in call
    else:
        assert call["response"] == '{"text": "exact OCR"}'


def test_ocr_nonzero_exit_preserves_code_without_stderr():
    from apps.live_control_server.services import build_pdf_ocr as ocr
    import subprocess

    calls = {}
    with pytest.raises(subprocess.CalledProcessError), ocr.observe_ocr(calls):
        with ocr._attempt(b"png", "Local OCR"):
            raise subprocess.CalledProcessError(7, "private-path", stderr=b"private-stderr")
    call, = calls.values()
    assert call["exit_code"] == 7
    assert call["phase"] == "interrupted"
    assert "private" not in json.dumps(call)
