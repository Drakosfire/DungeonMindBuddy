"""ASGI entry point for a dedicated hosted Buddy worker."""

import gc
import logging

from starlette.types import ASGIApp, Receive, Scope, Send

from .main import app as application
from .services.build_construction_stream import drain_turns


def with_startup_gc(app: ASGIApp) -> ASGIApp:
    async def worker(scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "lifespan":
            await app(scope, receive, send)
            return

        async def report(message):
            if message["type"] == "lifespan.startup.complete":
                # The worker has no in-flight requests. Collect existing cycles
                # before moving startup objects out of subsequent GC scans.
                gc.collect()
                gc.freeze()
            await send(message)

        async def receive_lifecycle():
            message = await receive()
            if message["type"] == "lifespan.shutdown":
                pending = await drain_turns()
                if pending:
                    logging.getLogger(__name__).warning("Shutdown deadline reached with %d unfinished turns", pending)
            return message

        await app(scope, receive_lifecycle, report)

    return worker


app = with_startup_gc(application)
