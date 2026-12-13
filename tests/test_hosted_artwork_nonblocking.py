"""Hosted artwork owner lookup must not stall unrelated async requests."""

import asyncio
from threading import Event
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from fastapi import HTTPException

from apps.live_control_server.services import hosted_native_graph_access as access


def request():
    return SimpleNamespace(
        state=SimpleNamespace(hosted_route_asset_id=str(uuid4())),
        query_params={},
        method="GET",
        body=_empty_body,
    )


async def _empty_body():
    return b""


class TestHostedArtworkNonblocking(TestCase):
    def test_slow_owner_lookup_does_not_block_other_requests(self):
        entered = Event()
        release = Event()
        timed_out = Event()

        def slow_candidates(subject):
            self.assertEqual(subject, "owner")
            entered.set()
            if not release.wait(timeout=2):
                timed_out.set()
            return frozenset({"world"})

        async def exercise():
            async def unrelated_request():
                # Yield until the resolver starts its candidate lookup.
                while not entered.is_set():
                    await asyncio.sleep(0.001)
                stalled = timed_out.is_set()
                release.set()
                return stalled

            pending = asyncio.create_task(access.resolve_hosted_saved_artwork(req))
            try:
                stalled = await asyncio.wait_for(unrelated_request(), timeout=3)
                self.assertFalse(stalled, "owner lookup blocked the event loop")
                self.assertEqual(await pending, "world")
                self.assertEqual(req.state.hosted_saved_artwork, (req.state.hosted_route_asset_id, "world"))
            finally:
                release.set()
                await asyncio.gather(pending, return_exceptions=True)

        req = request()
        with (
            patch.object(access, "_hosted_subject", return_value="owner"),
            patch.object(access, "_owner_world_candidates", side_effect=slow_candidates),
            patch.object(access, "_owned_world") as owned,
            patch("application_state.media.match_asset_owner", return_value="hosted_world:world") as match,
        ):
            asyncio.run(exercise())
        owned.assert_called_once_with("owner", "world")
        match.assert_called_once_with(req.state.hosted_route_asset_id, ["hosted_world:world"])

    def test_empty_candidates_still_deny(self):
        with (
            patch.object(access, "_hosted_subject", return_value="owner"),
            patch.object(access, "_owner_world_candidates", return_value=frozenset()),
        ):
            with self.assertRaises(HTTPException) as caught:
                asyncio.run(access.resolve_hosted_saved_artwork(request()))
        self.assertEqual(caught.exception.status_code, 403)

    def test_lookup_unavailable_remains_unavailable(self):
        with (
            patch.object(access, "_hosted_subject", return_value="owner"),
            patch.object(access, "_owner_world_candidates", side_effect=access._unavailable()),
        ):
            with self.assertRaises(HTTPException) as caught:
                asyncio.run(access.resolve_hosted_saved_artwork(request()))
        self.assertEqual(caught.exception.status_code, 503)

    def test_owner_revocation_after_asset_read_still_denies(self):
        req = request()
        with (
            patch.object(access, "_hosted_subject", return_value="owner"),
            patch.object(access, "_owner_world_candidates", return_value=frozenset({"world"})),
            patch.object(access, "_owned_world", side_effect=access._denied()),
            patch("application_state.media.match_asset_owner", return_value="hosted_world:world"),
        ):
            with self.assertRaises(HTTPException) as caught:
                asyncio.run(access.resolve_hosted_saved_artwork(req))
        self.assertEqual(caught.exception.status_code, 403)
        self.assertFalse(hasattr(req.state, "hosted_saved_artwork"))

    def test_storage_unavailable_does_not_bind_a_world(self):
        from application_state.errors import ApplicationStateUnavailableError

        req = request()
        with (
            patch.object(access, "_hosted_subject", return_value="owner"),
            patch.object(access, "_owner_world_candidates", return_value=frozenset({"world"})),
            patch("application_state.media.match_asset_owner", side_effect=ApplicationStateUnavailableError("down")),
        ):
            with self.assertRaises(HTTPException) as caught:
                asyncio.run(access.resolve_hosted_saved_artwork(req))
        self.assertEqual(caught.exception.status_code, 503)
        self.assertFalse(hasattr(req.state, "hosted_saved_artwork"))


def test_many_worlds_match_once_and_foreign_asset_stays_private(application_state_dsn, monkeypatch):
    import io

    import psycopg
    import pytest
    from PIL import Image
    from application_state import media

    req = request()
    image = io.BytesIO()
    Image.new("RGB", (2, 2)).save(image, format="PNG")
    media.stage_image(image.getvalue(), "hosted_world:z", {}, asset_id=req.state.hosted_route_asset_id)
    worlds = {f"world-{i}" for i in range(49)}
    statements = []
    execute = psycopg.Cursor.execute

    def count(cursor, query, *args, **kwargs):
        if "media.asset" in str(query):
            statements.append(query)
        return execute(cursor, query, *args, **kwargs)

    monkeypatch.setattr(psycopg.Cursor, "execute", count)
    with (
        patch.object(access, "_hosted_subject", return_value="owner"),
        patch.object(access, "_owner_world_candidates", side_effect=lambda _: frozenset(worlds)),
        patch.object(access, "_owned_world") as owned,
    ):
        with pytest.raises(HTTPException) as caught:
            asyncio.run(access.resolve_hosted_saved_artwork(req))
        assert caught.value.status_code == 403
        assert not hasattr(req.state, "hosted_saved_artwork")
        owned.assert_not_called()
        assert len(statements) == 1
        statements.clear()
        worlds.add("z")
        assert asyncio.run(access.resolve_hosted_saved_artwork(req)) == "z"
        assert len(statements) == 1
        owned.assert_called_once_with("owner", "z")
