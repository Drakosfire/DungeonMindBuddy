from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from apps.live_control_server.services import document_receipts as receipt


@pytest.mark.parametrize(("visible", "epoch", "same_binding", "expected"), [
    (("a", "b"), 4, True, "supported"),
    (("a",), 4, True, "partial"),
    ((), 4, True, "not_visible"),
    (("a", "b"), 5, True, "unknown"),
    (("a", "b"), 4, False, "unknown"),
])
def test_receipt_read_checks_only_its_assertions(monkeypatch, visible, epoch, same_binding, expected):
    binding = SimpleNamespace(managed_world_id="world", native_world_id="space")
    head = SimpleNamespace(head_revision_id="revision")
    database = object()
    ids = ("a", "b")

    class Repository:
        record_database = database

        def get_head(self, space):
            assert space == "space"
            return head

        def open_native_source_view(self, space):
            assert space == "space"
            return SimpleNamespace(epoch=epoch)

    def reject_snapshot(*_args, **_kwargs):
        pytest.fail("Record-backed receipts must not load the complete graph")

    @contextmanager
    def assertions(selected_database, *, space_id, revision_id, assertion_ids, authorize, **_kwargs):
        assert selected_database is database
        assert (space_id, revision_id, assertion_ids) == ("space", "revision", ids)
        assert not authorize(None, "space", "revision", ("a", "unrelated"))
        if not authorize(None, space_id, revision_id, assertion_ids):
            raise PermissionError
        yield SimpleNamespace(
            support=SimpleNamespace(space_id=space_id, revision_id=revision_id, source_view=SimpleNamespace(epoch=4)),
            results=tuple(
                SimpleNamespace(requested_assertion_id=key, available=key in visible,
                                assertion=SimpleNamespace(assertion_id=key) if key in visible else None,
                                completeness=SimpleNamespace(status="complete"))
                for key in ids
            ),
        )

    monkeypatch.setattr(receipt.native, "GraphReadRepository", Repository)
    monkeypatch.setattr(receipt.native, "read_repository", Repository)
    monkeypatch.setattr(receipt, "_binding", lambda _: binding if same_binding else None)
    monkeypatch.setattr(receipt, "open_record_assertions_if_active", assertions)
    monkeypatch.setattr(receipt, "_snapshot_support", reject_snapshot)
    assert receipt._current_support(binding, {"campaign_id": "world", "session": None}, ids) == expected
