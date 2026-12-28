"""ASGI entry point for a dedicated hosted Buddy worker."""

import gc
import logging
import os

from starlette.types import ASGIApp, Receive, Scope, Send


def _load_application() -> ASGIApp:
    # The hosted worker imports routes before accepting traffic. Avoid scanning
    # partially constructed schema graphs repeatedly. Lifespan collects once.
    enabled = gc.isenabled()
    try:
        gc.disable()
        from .main import app
        return app
    finally:
        if enabled:
            gc.enable()


def with_startup_gc(app: ASGIApp) -> ASGIApp:
    async def worker(scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "lifespan":
            await app(scope, receive, send)
            return

        # App cutover preserves Docker's serving environment exactly. Set
        # enrollment in the hosted process and honor an explicit operator opt-out.
        if os.environ.get("DMB_DEPLOYMENT_ENVIRONMENT") == "production":
            os.environ.setdefault("DMB_BUILD_AUTOSAVE", "1")
            if os.environ.get("DUNGEONBUDDY_OPENROUTER", "").strip():
                os.environ.setdefault("DMB_REMEMBER_FLASH", "1")

        async def report(message):
            if message["type"] == "lifespan.startup.complete":
                if os.environ.get("DMB_DEPLOYMENT_ENVIRONMENT") == "production":
                    from .services.pi_world_loop import prestart_worker

                    prestart_worker()
                # The worker has no in-flight requests. Collect existing cycles
                # before moving startup objects out of subsequent GC scans.
                gc.collect()
                gc.freeze()
            await send(message)

        async def receive_lifecycle():
            message = await receive()
            if message["type"] == "lifespan.shutdown":
                from .services.build_construction_stream import drain_turns

                pending = await drain_turns()
                if pending:
                    logging.getLogger(__name__).warning("Shutdown deadline reached with %d unfinished turns", pending)
            return message

        await app(scope, receive_lifecycle, report)

    return worker


app = with_startup_gc(_load_application())
