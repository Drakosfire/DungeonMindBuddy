import pytest


def test_current_document_support_restricts_only_registered_sources(monkeypatch):
    from uuid import UUID

    from dungeonmind.contracts.vnext.common import LabelsAllVisibility
    from dungeonmind.contracts.vnext.native_source import NativeTextSourceOriginV1
    from graph_memory.vnext.domain_runtime import GM_LABEL
    from apps.live_control_server.integrations.dungeonmind import native_document_support as support

    internal, public, gone = (UUID(int=number) for number in range(1, 4))

    def current(world, ids):
        assert world == "world:test"
        assert ids == {internal, public, gone}
        return {(internal, "current"): "internal", (public, "current"): "player_safe"}

    monkeypatch.setattr(support, "current_document_support_visibility", current)

    def origin(document, namespace=support.ORIGIN_NAMESPACE):
        return NativeTextSourceOriginV1(
            namespace=namespace, object_id=str(document), revision_id="registry-revision:1",
        )

    assert support.document_support_restrictions("world:test", (
        (origin(internal), "current"),
        (origin(internal), "old"),
        (origin(public), "current"),
        (origin(gone), "current"),
        (origin("invalid"), "current"),
        (origin(UUID(int=4), "unrelated"), "current"),
    )) == (LabelsAllVisibility(labels=[GM_LABEL]), False, None, False, False, None)


@pytest.mark.parametrize(
    ("status", "visibility", "expected"),
    [
        ("active", "player_safe", [("old", "edited")]),
        ("active", "internal", [("old", "edited"), ("public", "visibility")]),
        ("discarded", "internal", [(doc, "discarded") for doc in ("old", "private", "public")]),
        ("deleted", None, [(doc, "deleted") for doc in ("old", "private", "public")]),
    ],
)
def test_reconciliation_plans_exact_stale_document_admissions(status, visibility, expected):
    from types import SimpleNamespace
    from uuid import UUID

    from application_state.ingest.document_support_work import DocumentSupportWork
    from apps.live_control_server.services.document_support_reconciliation import plan_document_support_changes
    from apps.live_control_server.integrations.dungeonmind.native_world_source_admission import ORIGIN_NAMESPACE
    from dungeonmind.contracts.vnext.common import LabelsAnyVisibility, PublicVisibility
    from graph_memory.vnext.domain_runtime import GM_LABEL

    work = DocumentSupportWork(
        world_id="world", source_id=UUID(int=1), generation=2, status=status,
        revision_id=None if status == "deleted" else UUID(int=2), visibility=visibility,
    )
    admissions = [
        SimpleNamespace(
            source_artifact_id=identity, source_revision_id=identity,
            source_authority_epoch=epoch,
        )
        for epoch, identity in enumerate(("old", "private", "public", "already-retracted", "after-pin"), start=1)
    ]
    for_page = SimpleNamespace(
        get_artifact=lambda identity: SimpleNamespace(
            status="retracted" if identity == "already-retracted" else "active",
            visibility=PublicVisibility() if identity == "public" else LabelsAnyVisibility(labels=[GM_LABEL]),
        ),
        get_revision=lambda identity: SimpleNamespace(content_sha256="old" if identity == "old" else "current"),
    )
    view = SimpleNamespace(
        epoch=4, get_native_metadata_snapshot=lambda **_: SimpleNamespace(provenance=for_page),
    )
    calls = []

    def page(**selector):
        calls.append(selector)
        return tuple(
            item for item in admissions
            if selector["after_epoch"] < item.source_authority_epoch <= selector["through_epoch"]
        )[:2]

    repository = SimpleNamespace(
        list_native_origin_admissions=page, open_native_source_view=lambda _: view,
    )
    changes = list(plan_document_support_changes(
        repository, native_world_id="native", work=work,
        saved_content_sha256="current" if status == "active" else None,
    ))
    assert [(item.admission.source_revision_id, item.reason) for item in changes] == expected
    assert calls == [
        dict(space_id="native", namespace=ORIGIN_NAMESPACE, object_id=str(work.source_id),
             through_epoch=4, after_epoch=after)
        for after in (0, 2, 4)
    ]


@pytest.mark.parametrize("scenario", ["stale", "edited", "visibility", "discarded", "rebound"])
def test_reconciliation_applies_only_exact_current_retired_sources(monkeypatch, scenario):
    from types import SimpleNamespace
    from unittest.mock import Mock
    from uuid import UUID

    from application_state.ingest.document_support_work import DocumentSupportWork
    from apps.live_control_server.services import document_support_reconciliation as service

    work = DocumentSupportWork(
        world_id="world", source_id=UUID(int=1), generation=2,
        status="discarded" if scenario == "discarded" else "active",
        revision_id=UUID(int=2), visibility="internal",
    )
    repository = Mock()
    conn = Mock()
    conn.execute.return_value.fetchone.return_value = ("saved",)
    native = SimpleNamespace(native_world_id="native", binding_version=1)
    binding = Mock(side_effect=[native, SimpleNamespace(native_world_id="other") if scenario == "rebound" else native])
    monkeypatch.setattr(service, "_source_world_binding", binding)
    monkeypatch.setattr(service, "_repository", lambda: repository)

    def complete(observed, apply):
        assert observed == work
        if scenario == "stale":
            return False
        apply(conn, work)
        return True

    monkeypatch.setattr(service, "complete_document_support_work", complete)
    admission = SimpleNamespace(source_artifact_id="artifact:old", source_revision_id="revision:old")
    plan = Mock(return_value=[
        service.DocumentSupportChange(admission, "visibility" if scenario == "visibility" else "edited"),
    ])
    monkeypatch.setattr(service, "plan_document_support_changes", plan)

    if scenario == "rebound":
        with pytest.raises(ValueError, match="World binding changed"):
            service.reconcile_retired_document_support(work)
    else:
        assert service.reconcile_retired_document_support(work) is (scenario != "stale")

    if scenario == "edited":
        plan.assert_called_once_with(repository, native_world_id="native", work=work, saved_content_sha256="saved")
        repository.withdraw_native_source.assert_called_once_with(
            space_id="native", source_artifact_id="artifact:old", source_revision_id="revision:old",
        )
    else:
        repository.withdraw_native_source.assert_not_called()
    if scenario in {"stale", "discarded"}:
        binding.assert_not_called()
        plan.assert_not_called()


def test_support_worker_retries_failed_generation_without_blocking_later_work(monkeypatch):
    import asyncio
    from types import SimpleNamespace

    from apps.live_control_server.services import document_support_reconciliation as service

    first, second = SimpleNamespace(generation=1), SimpleNamespace(generation=2)
    pending = {1: first, 2: second}
    attempts = []

    async def run():
        stop = asyncio.Event()
        loop = asyncio.get_running_loop()

        def apply(item):
            attempts.append(item.generation)
            if attempts == [1]:
                raise RuntimeError("temporarily unavailable")
            del pending[item.generation]
            if not pending:
                loop.call_soon_threadsafe(stop.set)

        monkeypatch.setattr(service, "reconcile_retired_document_support", apply)
        monkeypatch.setattr(service, "pending_document_support_work", lambda *, after_generation: [
            item for generation, item in pending.items() if generation > after_generation
        ][:1])
        await asyncio.wait_for(
            service.reconcile_document_support_until_stopped(stop, retry_seconds=0.001),
            timeout=2,
        )

    asyncio.run(run())
    assert attempts == [1, 2, 1]
