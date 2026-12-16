"""Offer a new objective only after resolving the admitted World question."""

import asyncio
from dataclasses import dataclass

from .conversation_graph_write import can_connect, resolve_question


@dataclass
class Opening:
    adapter: object
    calls: list
    claim: object = None

    def pending(self):
        request = self.adapter.request
        admission = getattr(request, "_admission", None)
        return (admission is not None and admission.question_turn is not None and not request.retry_of
                and can_connect(request, self.adapter.native_principal))


class PendingOpening:
    """Pause the real SDK envelope before authorization, only when a claim needs it.

    No provider attempt is authorized for preparation. A new request releases
    the original envelope. A continuation discards it before any dispatch.
    """

    def __init__(self, opening, transport, authorize, record):
        self.opening = opening
        self.transport = transport
        self.authorize = authorize
        self.record = record
        self.waiting = None
        self.prepared = None
        self.consumed = False

    async def authorize_wire(self, prepared):
        if self.waiting is not None:
            self.prepared = prepared
            self.ready.set_result(prepared)
            await self.waiting
            self.prepared = None
        return await self.authorize(prepared)

    async def record_wire(self, event):
        if event.request is self.prepared and event.outcome == "known_not_sent":
            return True
        return await self.record(event)

    async def decide(self, request):
        if self.consumed:
            return await self.client.decide(request)
        self.consumed = True
        opening = self.opening
        if opening.adapter.fence is not None:
            answer = await resolve_question(opening.adapter, opening.calls, self.transport)
            if answer is not None:
                return answer
            return await self.client.decide(request)

        loop = asyncio.get_running_loop()
        self.ready = loop.create_future()
        self.waiting = loop.create_future()
        task = asyncio.create_task(self.client.decide(request))
        try:
            done, _ = await asyncio.wait((task, self.ready), return_when=asyncio.FIRST_COMPLETED)
            if task in done:
                return await task
            opening.claim(self.ready.result())
            answer = await resolve_question(opening.adapter, opening.calls, self.transport)
            if answer is not None:
                return answer
            self.waiting.set_result(None)
            return await task
        finally:
            if not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    if not task.cancelled():
                        raise
            self.waiting = None
            self.prepared = None

    async def aclose(self):
        await self.client.aclose()
