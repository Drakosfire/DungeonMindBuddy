"""Opt-in qualification on separate disposable APP and paired native databases."""

from datetime import UTC, datetime
from functools import partial
from uuid import uuid4

import psycopg
import pytest
from dungeonmind.application.vnext import initialize_empty_knowledge_space
from dungeonmind.infrastructure.postgres import PostgresDatabase, PostgresNativeSourceEvidenceRepository

from application_state.world_catalog.service import save_world
from apps.live_control_server.integrations.dungeonmind.world_purge_preview import preview_native_world
from apps.live_control_server.services.world_batch_preview import preview_world_batch
from apps.live_control_server.services.world_local_review import review_local_world
from graph_memory.vnext.domain_runtime import (
    dungeonbuddy_dnd5e_custom_predicate_profile, dungeonbuddy_world_domain_contract,
)
from tests.application_state.test_world_catalog_postgres import _catalog, stamp_dsn
from tests.test_native_recap_source_admission import native_core_dsn  # noqa: F401


@pytest.fixture
def owned(stamp_dsn, native_core_dsn, monkeypatch, tmp_path):
    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(tmp_path))
    record = _catalog().records[0].model_copy(update={"access_grants": []})
    save_world(record, expected_revision=0)
    database = PostgresDatabase(native_core_dsn)
    return record, database, PostgresNativeSourceEvidenceRepository(database)


def initialize(repo, space):
    initialize_empty_knowledge_space(
        repository=repo, space_id=space, initialization_id="fixture:"+space, created_at=datetime.now(UTC),
        domain_contract=dungeonbuddy_world_domain_contract(),
        semantic_profile=dungeonbuddy_dnd5e_custom_predicate_profile(),
    )


def test_native_review_requires_owned_existing_head_and_replays_exact_digest(owned, stamp_dsn):
    from application_state.errors import ApplicationStateNotFoundError
    from apps.live_control_server.services.world_batch_recovery import _expire_unclaimed

    record, database, repo = owned
    actor, world = record.owner_subject, record.world_id
    space = record.native_graph_binding.native_world_id
    local = review_local_world(actor_subject=actor, world_id=world)
    operation = uuid4()
    with pytest.raises(ApplicationStateNotFoundError):
        preview_native_world(database, actor_subject="other", local=local, operation_id=operation)

    def review():
        return preview_world_batch(actor_subject=actor, world_ids=[world], allowed=frozenset({world}),
                                   operations={world:operation}, preview=partial(preview_native_world, database))

    assert review().unavailable == (world,)
    with database.transaction() as conn:
        assert not conn.execute("SELECT FROM dungeonmind.knowledge_spaces WHERE space_id=%s", (space,)).fetchone()
    initialize(repo, space)
    original = repo.get_head(space)
    batch = review()
    assert not batch.unavailable
    assert batch.eligible[0].native["request"]["expected_revision_id"] == original.head_revision_id
    summary = batch.display(actor)
    assert summary["eligible"]["totals"]["revisions"] == 1
    assert summary == review().display(actor)
    assert repo.get_head(space) == original
    with psycopg.connect(stamp_dsn) as conn:
        assert not conn.execute("SELECT FROM workspace.purge_operation").fetchone()
    size = retain_pdf(repo, space)
    updated = review().display(actor)
    assert updated["eligible"]["totals"]["source_bytes"] == size
    assert updated["eligible"]["totals"]["source_records"] == 1
    assert updated["eligible"]["confirmation"] != summary["eligible"]["confirmation"]
    assert _expire_unclaimed(actor, world, operation) == "not_started"
    assert review().unavailable == (world,)


def retain_pdf(repo, space):
    from hashlib import sha256
    from io import BytesIO

    from dungeonmind.contracts.vnext.pdf_region import NativePdfSourceAdmissionV1
    from pypdf import PdfWriter

    stream = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    writer.write(stream)
    data = stream.getvalue()
    repo.retain_native_pdf_source(NativePdfSourceAdmissionV1(
        space_id=space, admission_id="fixture:pdf", created_at=datetime.now(UTC),
        content_sha256=sha256(data).hexdigest(), source_classification="test:pdf",
        authority="primary", visibility={"kind": "public"},
    ), data)
    return len(data)


def test_preview_rechecks_binding_and_conflicting_claim_before_native_access(owned, monkeypatch):
    from apps.live_control_server.services.world_purge_consent import claim_world_purge

    record, database, repo = owned
    actor, world = record.owner_subject, record.world_id
    stale = review_local_world(actor_subject=actor, world_id=world)
    new_binding = record.native_graph_binding.model_copy(update={"native_world_id": "native:replacement",
                                                                 "binding_version": 8})
    save_world(record.model_copy(update={"native_graph_binding": new_binding}),
               expected_revision=stale.binding.catalog_revision)
    current = review_local_world(actor_subject=actor, world_id=world)
    initialize(repo, new_binding.native_world_id)

    def unexpected(*args, **kwargs):
        pytest.fail("native head read before verifying exclusive ownership")

    with monkeypatch.context() as patch:
        patch.setattr(PostgresNativeSourceEvidenceRepository, "get_head", unexpected)
        assert preview_native_world(database, actor_subject=actor, local=stale, operation_id=uuid4()) is None
    operation = uuid4()
    native, provider = preview_native_world(database, actor_subject=actor, local=current, operation_id=operation)
    claim_world_purge(actor_subject=actor, world_id=world, operation_id=operation, expected=current,
                      native_preview=native, provider_preview=provider, confirmation=provider["confirmation"])
    monkeypatch.setattr(PostgresNativeSourceEvidenceRepository, "get_head", unexpected)
    assert preview_native_world(database, actor_subject=actor, local=current, operation_id=uuid4()) is None
