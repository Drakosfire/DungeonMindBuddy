"""Hosted Jev transports with explicit event-loop ownership."""
import asyncio
from contextvars import Context, copy_context
import logging
from threading import Lock

import httpx2


KEEPALIVE_SECONDS = 30
WORLD_KEEPALIVE_SECONDS = 60


class WorldJevTransport(httpx2.AsyncBaseTransport):
    """Lend raw Jev HTTP exchanges to the hosted app's event loop."""

    def __init__(self):
        self._loop = asyncio.get_running_loop()
        self._closed = False
        self._opening = set()
        self._transport = httpx2.AsyncHTTPTransport(
            retries=0,
            limits=httpx2.Limits(max_connections=None, max_keepalive_connections=2,
                                 keepalive_expiry=WORLD_KEEPALIVE_SECONDS),
        )

    async def _on_host_loop(self, operation):
        if asyncio.get_running_loop() is self._loop:
            return await operation
        try:
            if not self._loop.is_running():
                raise RuntimeError("Hosted Jev event loop is stopped")
            future = asyncio.run_coroutine_threadsafe(operation, self._loop)
        except RuntimeError:
            operation.close()
            raise
        return await asyncio.wrap_future(future)

    async def handle_async_request(self, request):
        response = None
        abandoned = False

        async def open_response():
            nonlocal response
            if self._closed:
                raise httpx2.ConnectError("Hosted Jev transport is closed", request=request)
            task = asyncio.current_task()
            self._opening.add(task)
            try:
                response = await self._transport.handle_async_request(request)
            finally:
                self._opening.discard(task)
            if abandoned:
                await response.aclose()
                raise asyncio.CancelledError
            return httpx2.Response(
                response.status_code, headers=response.headers,
                stream=_WorldJevStream(response, self._on_host_loop),
                extensions={key: response.extensions[key] for key in ("http_version", "reason_phrase")
                            if key in response.extensions},
            )

        async def abandon():
            nonlocal abandoned
            abandoned = True
            if response is not None:
                await response.aclose()

        try:
            return await self._on_host_loop(open_response())
        except asyncio.CancelledError:
            # Cancellation may race with delivery of the headers to the turn loop.
            await self._on_host_loop(abandon())
            raise

    async def shutdown(self):
        # SDK clients borrow this transport. Only the host closes the pool.
        self._closed = True
        opening = tuple(self._opening)
        for task in opening:
            task.cancel()
        await asyncio.gather(*opening, return_exceptions=True)
        await self._transport.aclose()


class _WorldJevStream(httpx2.AsyncByteStream):
    def __init__(self, response, on_host_loop):
        self._response = response
        self._iterator = aiter(response.stream)
        self._on_host_loop = on_host_loop

    async def _next(self):
        return await anext(self._iterator)

    async def __aiter__(self):
        while True:
            try:
                yield await self._on_host_loop(self._next())
            except StopAsyncIteration:
                return

    async def aclose(self):
        await self._on_host_loop(self._response.aclose())


class IdleJev:
    def __init__(self, *, world_transport=None):
        self.world_transport = world_transport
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
                    retries=0, limits=httpx2.Limits(max_keepalive_connections=1, keepalive_expiry=KEEPALIVE_SECONDS))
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
