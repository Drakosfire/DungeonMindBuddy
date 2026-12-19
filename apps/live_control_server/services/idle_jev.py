"""One hosted Build and Adventure routing connection, owned by its event loop."""
import asyncio
from contextvars import Context, copy_context
import logging
from threading import Lock

import httpx2


class IdleJev:
    def __init__(self):
        self._lock = Lock()
        self._closed = False
        self._runner = self._transport = None

    def run(self, decide):
        # Never queue a turn behind another user's provider request.
        if not self._lock.acquire(blocking=False):
            return asyncio.run(decide(None))
        try:
            if self._closed:
                return asyncio.run(decide(None))
            if self._runner is None:
                # No worker-thread default loop or retained first-turn context.
                self._runner = asyncio.Runner(loop_factory=asyncio.new_event_loop)
                Context().run(self._runner.get_loop)
                self._transport = httpx2.AsyncHTTPTransport(
                    retries=0, limits=httpx2.Limits(max_keepalive_connections=1, keepalive_expiry=30))
            # The SDK and gate are recreated and closed by each decision.
            # Only the underlying transport survives their aclose().
            result = self._runner.run(decide(_Borrowed(self._transport)), context=copy_context())
            if asyncio.all_tasks(self._runner.get_loop()):
                self._discard()
            return result
        except BaseException:
            self._discard()
            raise
        finally:
            self._lock.release()

    def _discard(self):
        runner, transport = self._runner, self._transport
        self._runner = self._transport = None
        if runner is None:
            return
        try:
            with runner:
                if transport is not None:
                    runner.run(transport.aclose(), context=Context())
        except Exception:
            # Cleanup must not replace an admitted decision or its failure.
            logging.getLogger(__name__).warning("Jev connection cleanup failed")

    def close(self):
        with self._lock:
            self._closed = True
            self._discard()


class _Borrowed(httpx2.AsyncBaseTransport):
    def __init__(self, transport):
        self.handle_async_request = transport.handle_async_request


class BufferedJevTransport(httpx2.AsyncBaseTransport):
    """Bridge a non-streaming decision to the idle loop without moving SDK callbacks."""

    buffers_jev_body = True

    def __init__(self, slot):
        self._slot = slot

    async def handle_async_request(self, request):
        async def exchange(transport):
            async with transport or httpx2.AsyncHTTPTransport(retries=0) as wire:
                response = await wire.handle_async_request(request)
                # Finish socket I/O on its owning loop. Preserve raw encoding
                # for the caller's normal HTTP decoding and response hooks.
                try:
                    body = b"".join([chunk async for chunk in response.stream])
                finally:
                    await response.aclose()
                return httpx2.Response(response.status_code, headers=response.headers,
                                       stream=httpx2.ByteStream(body),
                                       extensions={key: response.extensions[key] for key in
                                                   ("http_version", "reason_phrase") if key in response.extensions})

        return await asyncio.to_thread(self._slot.run, exchange)
