from contextlib import contextmanager
from dataclasses import replace
from types import SimpleNamespace
from uuid import UUID

import pytest

from scripts import cleanup_expired_guest_graphs as cleanup


SID = UUID(int=13)
GUEST = cleanup.Guest(str(SID), "buddy-index-graph:" + "a" * 32, "expired", "copy", "seed", "source", True)


class Rows(list):
    def fetchone(self):
        return self[0] if self else None

    def fetchall(self):
        return list(self)


class App:
    def __init__(self):
        self.data = dict(space_id="copy", source_snapshot='{"space_id":"source"}', genesis_revision_id="seed")
        self.owner = [(GUEST.owner, 1)]
        self.catalog = [(GUEST.world, "copy", "active", 1, "seed")]
        self.busy = False
        self.shared = False
        self.eligible = True
        self.deleted = False

    @contextmanager
    def transaction(self, *, force_rollback=False):
        before = self.data.copy(), self.deleted
        try:
            yield
        except BaseException:
            self.data, self.deleted = before
            raise
        if force_rollback:
            self.data, self.deleted = before

    def execute(self, sql, params=None):
        if sql.startswith("SET LOCAL"):
            return
        if "SELECT allocation_id" in sql:
            assert params == (SID,) and cleanup.DUE in sql and "FOR UPDATE" in sql
            return Rows([(GUEST.allocation, SimpleNamespace(isoformat=lambda: GUEST.expires))] if self.eligible else [])
        if "SELECT key,value" in sql:
            return Rows(self.data.items())
        if "try_advisory" in sql:
            return Rows([(not self.busy,)])
        if "guest_graph_id" in sql:
            return Rows([()] if self.shared else [])
        if "SELECT owner_subject" in sql:
            return Rows(self.owner)
        if "SELECT world_id,native_world_id" in sql:
            return Rows(self.catalog)
        if "INSERT INTO" in sql:
            self.data[params[1]] = params[2]
            return
        raise AssertionError(sql)


@pytest.mark.parametrize("case", ["renewed", "shared", "busy", "source", "owner", "alias", "detached"])
def test_fails_closed_before_dispatch(case):
    conn = App()
    if case == "source":
        conn.data["space_id"] = "source"
    if case == "renewed":
        conn.eligible = False
    if case == "shared":
        conn.shared = True
    if case == "busy":
        conn.busy = True
    if case == "owner":
        conn.owner = [("player", 1)]
    if case == "alias":
        conn.catalog.append(("other", "copy", "active", 1, "seed"))
    if case == "detached":
        conn.catalog = []
    with pytest.raises(cleanup.Refused):
        cleanup.locked_guest(conn, SID)


def test_direct_session_requires_its_own_allocation_and_completed_copy(monkeypatch):
    conn = App()
    conn.catalog = conn.owner = []
    guest, _ = cleanup.locked_guest(conn, SID)
    assert guest == replace(GUEST, managed=False)
    repo = SimpleNamespace(
        get_space_provisioning_receipt=lambda key: SimpleNamespace(space_id="copy"),
    )
    db = object()
    verified = []

    def verify_completion(database, *, space_id, expected_revision_id):
        verified.append((database, space_id, expected_revision_id))
        return False

    monkeypatch.setattr(cleanup, "read_native_copy_completion", verify_completion)
    with pytest.raises(cleanup.Refused, match="copy"):
        cleanup.verify_copy(repo, db, guest)
    assert verified == [(db, "copy", "seed")]
    repo.get_space_provisioning_receipt = lambda key: SimpleNamespace(space_id="other")
    with pytest.raises(cleanup.Refused, match="allocation"):
        cleanup.verify_copy(repo, db, guest)


def test_receipt_recovers_after_lost_confirmation_without_redeleting(monkeypatch):
    monkeypatch.setattr(cleanup, "read_native_copy_completion", lambda *a, **kw: True)
    app = App()
    confirmations = []
    repo = SimpleNamespace(
        get_head=lambda _: SimpleNamespace(head_revision_id="head"),
        get_space_provisioning_receipt=lambda _: SimpleNamespace(space_id="copy") if not confirmations else None,
    )

    class Service:
        def __init__(self, db, guard):
            self.guard = guard

        def preview(self, **kw):
            return {"preview_sha256": "1" * 64}

        def receipt(self, **kw):
            if confirmations:
                assert confirmations == [kw]
                return {"verified": True}

        def confirm(self, confirmed, **kw):
            assert confirmed and app.deleted and cleanup.JOURNAL in app.data
            confirmations.append(kw)
            raise ConnectionError("reply lost")

    monkeypatch.setattr(cleanup, "PostgresKnowledgeRevisionRepository", lambda db: repo)
    monkeypatch.setattr(cleanup, "PostgresDeletionAuthority", Service)
    monkeypatch.setattr(cleanup, "retire_app", lambda c, guest: setattr(c, "deleted", True))
    cleanup.clean_one(app, None, SID, False)
    assert not confirmations and not app.deleted and cleanup.JOURNAL not in app.data
    with pytest.raises(ConnectionError):
        cleanup.clean_one(app, None, SID, True)
    assert len(confirmations) == 1 and not app.deleted
    app.eligible = False
    with pytest.raises(cleanup.Refused):
        cleanup.clean_one(app, None, SID, True)
    app.eligible = True
    cleanup.clean_one(app, None, SID, True)
    assert len(confirmations) == 1 and app.deleted


def test_preview_rechecks_a_pending_intent(monkeypatch):
    app = App()
    saved = dict(head="head", digest="1" * 64,
                 request=cleanup.canonical_sha256(GUEST.request("head").wire()))
    app.data[cleanup.JOURNAL] = cleanup.json.dumps(saved)
    previous = app.data.copy()
    service = SimpleNamespace(receipt=lambda **kw: None, preview=lambda **kw: {"preview_sha256": "2" * 64})
    monkeypatch.setattr(cleanup, "authority", lambda *a: (service, {}))
    monkeypatch.setattr(cleanup, "verify_copy", lambda *a: None)
    with pytest.raises(cleanup.Refused, match="stale_intent"):
        cleanup.clean_one(app, None, SID, False)
    assert previous == app.data and not app.deleted
