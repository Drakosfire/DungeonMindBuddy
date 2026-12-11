import pytest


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
