"""Single configured streaming Action call. Keep request and result on the turn ledger."""

import os
from hashlib import sha256
from types import SimpleNamespace
from uuid import uuid4
import httpx
from application_state.agent_conversation.hybrid_action import decode, body

URL = "https://openrouter.ai/api/v1/chat/completions"


class Prepared:
    def __init__(self, payload):
        self.attempt_id = str(uuid4())
        self.body = payload
        self.body_size = len(payload)
        self.body_sha256 = sha256(payload).hexdigest()


async def decide(controller, request):
    key = os.environ["OPENROUTER_API_KEY"]
    prepared = Prepared(body(request))

    def record(outcome, status=None):
        if not controller.record(
            SimpleNamespace(request=prepared, outcome=outcome, http_status=status)
        ):
            raise ValueError("Missing Flash lifecycle")

    async with httpx.AsyncClient(
        transport=httpx.AsyncHTTPTransport(retries=0),
        follow_redirects=False,
        timeout=30,
    ) as client:
        outgoing = client.build_request(
            "POST",
            URL,
            headers={
                "Authorization": "Bearer " + key,
                "Content-Type": "application/json",
            },
            content=prepared.body,
        )
        if outgoing.content != prepared.body or not controller.authorize(prepared):
            raise ValueError("Flash authorization rejected")
        record("sending")
        try:
            response = await client.send(outgoing)
        except BaseException:
            record("outcome_unknown")
            raise
        record("response_received", response.status_code)
        response.raise_for_status()
        return decode(response.content.decode())
