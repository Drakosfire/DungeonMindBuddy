"""Preview and consent on disposable databases. No native commit."""
from datetime import UTC, datetime
from hashlib import sha256
from io import BytesIO
from uuid import UUID, uuid4

import psycopg
import pytest
from dungeonmind.application.vnext import initialize_empty_knowledge_space
from dungeonmind.application.vnext.native_pdf_access import register_native_pdf_evidence
from dungeonmind.contracts.vnext.pdf_region import NativePdfRegionV1, NativePdfSourceAdmissionV1
from dungeonmind.infrastructure.postgres import PostgresDatabase, PostgresNativeSourceEvidenceRepository
from pydantic import TypeAdapter
from pypdf import PdfWriter
from worldkeeper import PurgePreview, PurgeVersionConflict

from application_state.errors import (
    ApplicationStateConflictError, ApplicationStateIntegrityError, ApplicationStateNotFoundError,
)
from application_state.pdf_statblock_review import save_review
from application_state.world_catalog.service import save_world
from apps.live_control_server.integrations.dungeonmind.pdf_purge_preview import claim_pdf_purge, preview_pdf_purge
from graph_memory.vnext.domain_runtime import (
    dungeonbuddy_dnd5e_custom_predicate_profile, dungeonbuddy_world_domain_contract,
)
from tests.application_state.test_world_catalog_postgres import _catalog
from tests.test_native_recap_source_admission import native_core_dsn  # noqa: F401


def test_pdf_preview_separates_identical_uploads_and_rechecks_dependencies(
    application_state_dsn, native_core_dsn, monkeypatch, tmp_path,
):
    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(tmp_path))
    record = _catalog().records[0].model_copy(update={"access_grants": []})
    save_world(record, expected_revision=0)
    space = record.native_graph_binding.native_world_id
    db = PostgresDatabase(native_core_dsn)
    repo = PostgresNativeSourceEvidenceRepository(db)
    now = datetime.now(UTC)
    initialize_empty_knowledge_space(
        repository=repo, space_id=space, initialization_id="fixture:preview", created_at=now,
        domain_contract=dungeonbuddy_world_domain_contract(),
        semantic_profile=dungeonbuddy_dnd5e_custom_predicate_profile(),
    )
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    out = BytesIO()
    writer.write(out)
    data = out.getvalue()
    digest = sha256(data).hexdigest()

    def upload(key):
        admission = NativePdfSourceAdmissionV1(
            space_id=space, admission_id=key, created_at=now, content_sha256=digest,
            source_classification="test:pdf", authority="primary", visibility={"kind": "public"},
        )
        return repo.retain_native_pdf_source(admission, data).source_revision_id

    first, second = upload("fixture:first"), upload("fixture:second")
    head = repo.get_head(space)

    def preview(key, **overrides):
        args = dict(actor_subject=record.owner_subject, world_id=record.world_id,
                    source_revision_id=key, content_sha256=digest,
                    dependent_publications=0, shared_byte_references=0)
        return preview_pdf_purge(db, **(args | overrides))

    def claim(key, result, **overrides):
        args = dict(actor_subject=record.owner_subject, world_id=record.world_id,
                    source_revision_id=key, content_sha256=digest,
                    dependent_publications=0, shared_byte_references=0,
                    operation_id=UUID(result.native_preview["request"]["operation_id"]),
                    confirmation=result.owner_preview.confirmation)
        claim_pdf_purge(db, **(args | overrides))

    def review(key):
        region = NativePdfRegionV1(source_revision_id=key, content_sha256=digest,
                                   page=1, left=0, top=0, right=1, bottom=1)
        save_review(world_id=record.world_id, review_id=uuid4(), expected_revision=0,
                    definition={}, regions=[region.model_dump(mode="json")])
        return region

    def blockers(key, **overrides):
        result = preview(key, **overrides)
        assert not result.owner_preview.eligible and result.native_preview is None
        return {item.code: item.count for item in result.owner_preview.blockers}

    region = review(first)
    with pytest.raises(ApplicationStateNotFoundError):
        preview(first, actor_subject="subject:other")
    for invalid in ({"dependent_publications": None}, {"shared_byte_references": False}):
        with pytest.raises(ApplicationStateIntegrityError, match="dependency inventory"):
            preview(second, **invalid)
    assert blockers(first) == {"dependent_citations": 1}
    clean = preview(second)
    assert clean.owner_preview.eligible and clean.owner_preview.affected.source_bytes == len(data)
    assert clean.native_preview["request"]["target_id"] == second
    assert clean.native_preview["preview_sha256"] == clean.owner_preview.authority_version
    with pytest.raises(PurgeVersionConflict, match="stale_pdf"):
        preview(second, content_sha256="0" * 64)
    assert blockers(second, dependent_publications=2, shared_byte_references=1) == {
        "publication_dependency": 2, "shared_source_bytes": 1,
    }
    with pytest.raises(ApplicationStateNotFoundError):
        claim(second, clean, actor_subject="subject:other")
    for change in ({"operation_id": uuid4()}, {"confirmation": "bad"}, {"shared_byte_references": 1}):
        with pytest.raises(ApplicationStateConflictError, match="confirmation"):
            claim(second, clean, **change)
    review(second)
    with pytest.raises(ApplicationStateConflictError, match="confirmation"):
        claim(second, clean)
    assert blockers(second) == {"dependent_citations": 1}
    assert repo.get_head(space) == head
    third = upload("fixture:third")
    fourth = upload("fixture:fourth")
    stale = preview(third)
    register_native_pdf_evidence(
        region, authorized_space_id=space, audience=frozenset(), declared_labels=frozenset(),
        load=repo.get_native_pdf_source, repository=repo, created_at=now,
        expected_parent_revision_id=head.head_revision_id, publication_id="fixture:region",
    )
    assert blockers(first) == {
        "dependent_citations": 1, "graph_evidence": 1, "dependent_revisions": 1, "publication_dependency": 1,
    }
    assert blockers(second) == {"dependent_citations": 1}
    with pytest.raises(ApplicationStateConflictError, match="confirmation"):
        claim(third, stale)
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT count(*) FROM workspace.purge_operation").fetchone() == (0,)

    selected = preview(third)
    with pytest.raises(ApplicationStateConflictError, match="confirmation"):
        claim(fourth, selected)
    claim(third, selected)
    with pytest.raises(ApplicationStateConflictError, match="already claimed"):
        claim(third, selected)
    with pytest.raises(ApplicationStateConflictError, match="being deleted"):
        review(third)
    with psycopg.connect(application_state_dsn) as conn:
        rows = conn.execute(
            """SELECT native_preview, owner_preview, confirmation, receipt, cleaned_at
               FROM workspace.purge_operation"""
        ).fetchall()

    assert len(rows) == 1
    native, owner, consent, receipt, cleaned = rows[0]
    assert native == selected.native_preview
    assert owner == TypeAdapter(PurgePreview).dump_python(selected.owner_preview, mode="json")
    assert consent == {"confirmed_by": record.owner_subject, "confirmation": selected.owner_preview.confirmation}
    assert receipt is None and cleaned is None
    assert {r.source_revision_id for r in repo.list_public_native_pdf_revisions(space)} == {
        first, second, third, fourth,
    }
