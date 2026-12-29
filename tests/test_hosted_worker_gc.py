import asyncio

import pytest

from apps.live_control_server import hosted_worker


@pytest.mark.parametrize(
    ("scope_type", "message_type", "expected_gc"),
    (
        ("lifespan", "lifespan.startup.complete", ["collect", "freeze"]),
        ("lifespan", "lifespan.startup.failed", []),
        ("lifespan", "lifespan.shutdown.complete", []),
        ("http", "http.response.start", []),
    ),
)
def test_hosted_worker_freezes_before_startup_completion(
    monkeypatch, scope_type, message_type, expected_gc
):
    order = []
    original = {"type": message_type}

    async def app(scope, receive, send):
        await send(original)

    async def receive():
        raise AssertionError("A standalone lifecycle message needs no receive")

    async def send(message):
        assert message is original
        order.append("forward")

    monkeypatch.setattr(hosted_worker.gc, "collect", lambda: order.append("collect"))
    monkeypatch.setattr(hosted_worker.gc, "freeze", lambda: order.append("freeze"))
    worker = hosted_worker.with_startup_gc(app)
    asyncio.run(worker({"type": scope_type}, receive, send))
    assert order == [*expected_gc, "forward"]


def test_shutdown_drains_disconnected_turn_before_application_cleanup(monkeypatch):
    from apps.live_control_server.services import build_construction_stream as streams

    order = []

    async def exercise():
        async def turn():
            await asyncio.sleep(0)
            order.append("commit")

        async def receive():
            return {"type": "lifespan.shutdown"}

        async def app(scope, receive, send):
            assert await receive() == {"type": "lifespan.shutdown"}
            order.append("cleanup")

        monkeypatch.setattr(streams, "_running", {asyncio.create_task(turn())})
        await hosted_worker.with_startup_gc(app)({"type": "lifespan"}, receive, None)

    asyncio.run(exercise())
    assert order == ["commit", "cleanup"]


def test_drain_deadline_does_not_cancel_or_restart_work(monkeypatch):
    from apps.live_control_server.services import build_construction_stream as streams

    async def exercise():
        release = asyncio.Event()
        task = asyncio.create_task(release.wait())
        monkeypatch.setattr(streams, "_running", {task})
        assert await streams.drain_turns(timeout=0) == 1
        assert not task.done()
        release.set()
        assert await task

    asyncio.run(exercise())


@pytest.mark.parametrize("environment, supplied, expected", [
    ("production", None, "1"),
    ("production", "0", "0"),
    ("development", None, None),
])
def test_hosted_build_enrollment_default(monkeypatch, environment, supplied, expected):
    monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT", environment)
    monkeypatch.setenv("DMB_BUILD_AUTOSAVE", supplied or "")
    if supplied is None:
        monkeypatch.delenv("DMB_BUILD_AUTOSAVE")

    async def app(scope, receive, send):
        assert hosted_worker.os.environ.get("DMB_BUILD_AUTOSAVE") == expected

    asyncio.run(hosted_worker.with_startup_gc(app)({"type": "lifespan"}, None, None))


@pytest.mark.parametrize("enabled", [True, False])
@pytest.mark.parametrize("fails", [True, False])
def test_import_restores_worker_collection(monkeypatch, enabled, fails):
    import builtins

    state = [enabled]
    monkeypatch.setattr(hosted_worker.gc, "isenabled", lambda: state[-1])
    monkeypatch.setattr(hosted_worker.gc, "disable", lambda: state.append(False))
    monkeypatch.setattr(hosted_worker.gc, "enable", lambda: state.append(True))
    original = builtins.__import__

    def importing(name, *args, **kwargs):
        if name == "main":
            assert state[-1] is False
            if fails:
                raise ImportError("startup fixture")
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", importing)
    if fails:
        with pytest.raises(ImportError, match="startup fixture"):
            hosted_worker._load_application()
    else:
        assert callable(hosted_worker._load_application())
    assert state[-1] is enabled


@pytest.mark.parametrize("environment, message_type, count", [
    ("production", "lifespan.startup.complete", 1),
    ("production", "lifespan.startup.failed", 0),
    ("local", "lifespan.startup.complete", 0),
])
def test_prestart_only_after_successful_hosted_startup(monkeypatch, environment, message_type, count):
    from unittest.mock import Mock
    from apps.live_control_server.services import pi_world_loop

    prestart = Mock()
    monkeypatch.setattr(pi_world_loop, "prestart_worker", prestart)
    monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT", environment)
    monkeypatch.setenv("DMB_BUILD_AUTOSAVE", "1")
    monkeypatch.setattr(hosted_worker.gc, "collect", lambda: None)
    monkeypatch.setattr(hosted_worker.gc, "freeze", lambda: None)

    async def app(scope, receive, send):
        await send({"type": message_type})

    async def forward(message):
        assert prestart.call_count == count

    asyncio.run(hosted_worker.with_startup_gc(app)({"type": "lifespan"}, None, forward))


@pytest.mark.parametrize("environment,key,override,expected", [
    ("production", "configured", None, None),
    ("production", "configured", "1", "1"),
    ("production", "configured", "0", "0"),
    ("production", "  ", None, None),
    ("development", "configured", None, None),
])
def test_remember_enrollment(monkeypatch, environment, key, override, expected):
    monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT", environment)
    monkeypatch.setenv("DMB_BUILD_AUTOSAVE", "1")
    monkeypatch.setenv("DUNGEONBUDDY_OPENROUTER", key)
    monkeypatch.delenv("DMB_REMEMBER_FLASH", raising=False)
    if override is not None:
        monkeypatch.setenv("DMB_REMEMBER_FLASH", override)

    async def app(scope, receive, send):
        assert hosted_worker.os.environ.get("DMB_REMEMBER_FLASH") == expected

    asyncio.run(hosted_worker.with_startup_gc(app)({"type": "lifespan"}, None, None))
