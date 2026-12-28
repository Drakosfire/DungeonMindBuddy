"""Single configured streaming Action call. Keep request and result on the turn ledger."""

import os
import json
from openai import AsyncOpenAI
from generationengine.dispatch_observation import _Capture
from generationengine.providers.openrouter_text import OpenRouterTextProvider
from generationengine.providers.base import (
    TextGenerationCall,
    TextCompleted,
    TextFailed,
)
from application_state.agent_conversation.hybrid_action import OPTIONS
from hashlib import sha256
from types import SimpleNamespace
from uuid import uuid4
import httpx
from application_state.agent_conversation.hybrid_action import decode, body

URL = "https://openrouter.ai/api/v1/chat/completions"


class Prepared:
    def __init__(self, payload):
        self.provider, self.model, self.api_mode = (
            "openrouter",
            OPTIONS["model"],
            "chat_completions",
        )
        self.attempt_id = str(uuid4())
        self.body = payload
        self.body_size = len(payload)
        self.body_sha256 = sha256(payload).hexdigest()


class Transport(httpx.AsyncHTTPTransport):
    def __init__(self, controller, prepared):
        super().__init__(retries=0)
        self.controller = controller
        self.prepared = prepared
        self.entered = False

    def record(self, outcome, status=None):
        if not self.controller.record(
            SimpleNamespace(request=self.prepared, outcome=outcome, http_status=status)
        ):
            raise ValueError("Missing Flash lifecycle")

    async def handle_async_request(self, request):
        if (
            self.entered
            or request.method != "POST"
            or str(request.url) != URL
            or json.loads(request.content) != json.loads(self.prepared.body)
        ):
            raise ValueError("Unexpected Flash transport")
        self.entered = True
        # Keep the registered B8 key order after checking the SDK's structured body.
        headers = request.headers.copy()
        del headers["content-length"]
        outgoing = httpx.Request(
            "POST",
            URL,
            content=self.prepared.body,
            headers=headers,
            extensions=request.extensions,
        )
        if not self.controller.authorize(self.prepared):
            raise ValueError("Flash authorization rejected")
        capture = _Capture(self.prepared)
        self.record("sending")
        capture.emit("sending")
        try:
            response = await super().handle_async_request(outgoing)
            capture.response(response, httpx.AsyncByteStream)
            self.response = (await response.aread()).decode()
        except BaseException:
            capture.emit("outcome_unknown")
            self.record("outcome_unknown")
            raise
        self.record("response_received", response.status_code)
        return response


class RememberProvider(OpenRouterTextProvider):
    def _request_kwargs(self, call, *, streaming=False):
        kwargs = super()._request_kwargs(call, streaming=streaming)
        kwargs["extra_body"] = {
            "provider": OPTIONS["provider"],
            "reasoning": OPTIONS["reasoning"],
        }
        kwargs["stream_options"] = OPTIONS["stream_options"]
        return kwargs


async def decide(controller, request, *, live_transport):
    if not live_transport:
        raise ValueError(
            "A custom decision transport requires an explicit Flash adapter"
        )
    prepared = Prepared(body(request))
    data = json.loads(prepared.body)
    fmt = data["response_format"]["json_schema"]
    call = TextGenerationCall(
        model=data["model"],
        system_prompt=data["messages"][0]["content"],
        user_prompt=data["messages"][1]["content"],
        temperature=0,
        reasoning_effort="none",
        json_schema=fmt["schema"],
        schema_name=fmt["name"],
        max_transport_retries=0,
        max_conformance_retries=0,
    )
    transport = Transport(controller, prepared)
    async with httpx.AsyncClient(
        transport=transport, follow_redirects=False, timeout=30
    ) as client:
        sdk = AsyncOpenAI(
            api_key=os.environ.get("OPENROUTER_API_KEY")
            or os.environ["DUNGEONBUDDY_OPENROUTER"],
            base_url="https://openrouter.ai/api/v1",
            http_client=client,
            max_retries=0,
        )
        provider = RememberProvider(client=sdk)
        async for event in provider.stream(call):
            if isinstance(event, TextCompleted):
                result = decode(transport.response)
                if event.final_text != result.raw:
                    raise ValueError("Flash text differs from provider response")
                return result
            if isinstance(event, TextFailed):
                raise ValueError("Flash request failed")
    raise ValueError("Missing Flash completion")
