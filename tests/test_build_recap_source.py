"""Build Recap source identity through actual document/source/run owners."""
from tests.page_fixtures import create_page_fixture, save_page, page_text
from apps.live_control_server.services.workspace_document_registry import get_workspace_document
import hashlib
import json

import pytest

from apps.live_control_server.services import graph_preview_runner as runner
from apps.live_control_server.services.build_recap_source import register_build_recap_source, frozen_build_recap_configuration
from graph_memory.ingestion.native_recap_source import SourceScope
from apps.live_control_server.services.source_artifact_registry import SourceArtifactRegistryError, load_registered_source_artifact_text, load_source_span_index

pytestmark = pytest.mark.usefixtures("application_state_dsn")

@pytest.fixture
def context():
    return SourceScope(managed_world_id='managed-a', native_world_id='native-a', binding_version=1, campaign_id='longmont-c2')

@pytest.fixture
def source(tmp_path,monkeypatch):
    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT",str(tmp_path))
    from tests.test_recap_managed_standing_context import seed_binding
    seed_binding(tmp_path)
    record=create_page_fixture(tmp_path,title="External recap",campaign_id="workspace-campaign",world_id="managed-a",kind="worldbuilding_source",
        source_domain="worldbuilding",document_class="lore",authority_state="draft",visibility_state="internal")
    text="Mirathorn’s party crossed the boardwalk.\n\nThey camped north of Mireward Reach.\n"
    record = save_page(tmp_path, record.document_id, text)
    record=get_workspace_document(tmp_path, record.document_id)
    return record,None,text,hashlib.sha256(text.encode()).hexdigest()

def register(tmp_path,source,context,**changes):
    record,_,_,digest=source
    args=dict(document_id=record.document_id,expected_revision=record.revision,expected_content_sha256=digest,session_id="session-30",ingest_context=context)
    args.update(changes)
    return register_build_recap_source(tmp_path,**args)


def test_freezes_exact_document_bytes_without_reinterpreting_document(tmp_path,source,context):
    record,target,text,digest=source;artifact=register(tmp_path,source,context)
    assert artifact.source_domain=="recap" and artifact.session_id=="session-30"
    assert artifact.campaign_id=="longmont-c2" and artifact.world_id=="native-a"
    assert artifact.workspace_document_id==record.document_id and artifact.workspace_document_revision==record.revision
    assert artifact.content_sha256==digest
    assert load_registered_source_artifact_text(tmp_path,artifact.source_artifact_id)[1]==text
    index=load_source_span_index(tmp_path,artifact.source_artifact_id)
    assert index.content_sha256==digest
    assert get_workspace_document(tmp_path,record.document_id).campaign_id=="workspace-campaign"
    assert get_workspace_document(tmp_path,record.document_id).source_domain=="worldbuilding"
    assert page_text(tmp_path, record.document_id)==text
    # Registry source remains immutable even when the editor later saves different text.
    save_page(tmp_path, record.document_id, "Newer editor text.\n")
    assert load_registered_source_artifact_text(tmp_path,artifact.source_artifact_id)[1]==text
    with pytest.raises(SourceArtifactRegistryError,match="revision changed"):
        register(tmp_path,source,context)


@pytest.mark.parametrize("change",[{"expected_revision":99},{"expected_content_sha256":"b"*64},{"session_id":"session-0"},{"session_id":"../session-30"},{"expected_revision":True},{"expected_content_sha256":"bad"}])
def test_rejects_bad_source_identity_before_registration(tmp_path,source,context,change):
    with pytest.raises(SourceArtifactRegistryError):register(tmp_path,source,context,**change)
    assert not (tmp_path/"out/registries/source_content/recap/build").exists()


def test_rejects_other_world_and_missing_verified_context(tmp_path,source,context):
    with pytest.raises(SourceArtifactRegistryError,match="another managed World"):
        register(tmp_path,source,context.model_copy(update={'managed_world_id': 'managed-b'}))
    with pytest.raises(SourceArtifactRegistryError,match="verified World/campaign"):
        register(tmp_path,source,None)
    assert not (tmp_path/"out/registries/source_content/recap/build").exists()


def test_same_document_is_idempotent_but_other_session_has_distinct_source(tmp_path,source,context):
    first=register(tmp_path,source,context)
    assert register(tmp_path,source,context).source_artifact_id==first.source_artifact_id
    second=register(tmp_path,source,context,session_id="session-31")
    assert second.source_artifact_id!=first.source_artifact_id
    assert second.content_sha256==first.content_sha256


def config(tmp_path,artifact,snapshot,**changes):
    args=dict(source_artifact_id=artifact.source_artifact_id,campaign_id="longmont-c2",session_id="session-30",context=snapshot.model_dump(),
        profile_id="recap_category_v1",profile_version="1.0",supplemental_evidence=None)
    args.update(changes)
    return frozen_build_recap_configuration(tmp_path,**args)


def test_configuration_binds_document_source_session_profile_and_destination(tmp_path,source,context):
    artifact=register(tmp_path,source,context);frozen=config(tmp_path,artifact,context)
    canonical=json.dumps(frozen["configuration"],sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
    assert frozen["configuration_sha256"]==hashlib.sha256(canonical).hexdigest()
    assert frozen["configuration"]["source"]["document_id"]==source[0].document_id
    assert config(tmp_path,artifact,context,profile_version="2.0")["configuration_sha256"]!=frozen["configuration_sha256"]
    for changes in ({"campaign_id":"other"},{"session_id":"session-31"},{"context":context.model_copy(update={'native_world_id': 'native-b'}).model_dump()},
                    {"context":context.model_copy(update={'managed_world_id': 'managed-b'}).model_dump()}):
        with pytest.raises(SourceArtifactRegistryError,match="does not match"):config(tmp_path,artifact,context,**changes)


def test_runner_uses_registered_build_source_and_retains_exact_lineage(tmp_path,source,context,monkeypatch):
    artifact=register(tmp_path,source,context)
    # Actual registered production run/validators, using the existing deterministic client.
    from tests.test_graph_preview_runner import FixtureClient, _first_paragraph_span_id
    from apps.live_control_server.services.graph_run_registry import get_extraction_run
    client=FixtureClient(span_ref=_first_paragraph_span_id(runner._normalized_from_registered(tmp_path,artifact.source_artifact_id)))
    result=runner.run_recap_production_extraction(repo_root=tmp_path,campaign_id="longmont-c2",session_id="session-30",
        source_artifact_id=artifact.source_artifact_id,allow_llm=True,category_client=client,profile="category_baseline",ingest_context=context)
    assert result.failure_kind is None
    assert result.run.status.value=="reviewable"
    assert get_extraction_run(result.run.run_id).lineage==result.run.lineage
    assert result.run.source_artifact_id==artifact.source_artifact_id
    # Build configuration belongs to Build launch, not the generic source runner.
    assert "build_document_ingest" not in result.run.lineage


def test_runner_rejects_retired_file_option_or_foreign_source_before_execution(tmp_path,source,context,monkeypatch):
    artifact=register(tmp_path,source,context)
    monkeypatch.setattr(runner,"run_production_extraction",lambda *a,**k:pytest.fail("must not execute"))
    args=dict(repo_root=tmp_path,campaign_id="longmont-c2",session_id="session-30",source_artifact_id=artifact.source_artifact_id,ingest_context=context)
    with pytest.raises(TypeError,match="recap_path"):
        runner.run_recap_production_extraction(**args,recap_path=tmp_path/"ambiguous-recap.md")
    with pytest.raises(SourceArtifactRegistryError,match="does not match"):
        runner.run_recap_production_extraction(**{**args,"session_id":"session-31"})


def test_equal_bytes_in_another_document_do_not_erase_provenance(tmp_path,source,context):
    original=register(tmp_path,source,context)
    other=create_page_fixture(tmp_path,title="Another recap",campaign_id="workspace-campaign",world_id="managed-a",kind="worldbuilding_source",
        source_domain="worldbuilding",document_class="lore",authority_state="draft",visibility_state="internal")
    pass;None;other = save_page(tmp_path, other.document_id, source[2])
    other=get_workspace_document(tmp_path, other.document_id)
    artifact=register(tmp_path,(other,None,source[2],source[3]),context)
    assert artifact.content_sha256==original.content_sha256
    assert artifact.source_artifact_id!=original.source_artifact_id
    assert artifact.workspace_document_id==other.document_id


@pytest.mark.parametrize("state",["draft","discarded"])
def test_rejects_unusable_document_before_registration(tmp_path,source,context,state):
    from apps.live_control_server.services.workspace_document_registry import discard_workspace_document
    record,target,_,_=source
    if state=="discarded":discard_workspace_document(tmp_path,record.document_id)
    else:
        draft=create_page_fixture(tmp_path,title="Draft",campaign_id="workspace-campaign",world_id="managed-a",kind="worldbuilding_source",
            source_domain="worldbuilding",document_class="lore",authority_state="draft",visibility_state="internal")
        source=(draft,target,source[2],source[3])
    with pytest.raises(SourceArtifactRegistryError):register(tmp_path,source,context)
    assert not (tmp_path/"out/registries/source_content/recap/build").exists()


def test_supplement_pins_are_frozen_separately_from_external_recap_source(tmp_path,source,context):
    artifact=register(tmp_path,source,context)
    bundle={"sha256":"b"*64,"sessions":[{"run_id":"run-1","review_revision":2,"sha256":"c"*64}]}
    first=config(tmp_path,artifact,context,supplemental_evidence=bundle)
    second=config(tmp_path,artifact,context,supplemental_evidence={"sha256":"d"*64,"sessions":[{"run_id":"run-1","review_revision":3,"sha256":"e"*64}]})
    assert first["configuration_sha256"]!=second["configuration_sha256"]
    assert first["configuration"]["source"]==second["configuration"]["source"]
    assert load_registered_source_artifact_text(tmp_path,artifact.source_artifact_id)[1]==source[2]


def test_build_sources_freeze_document_names_across_later_renames(tmp_path, source, context):
    from apps.live_control_server.services.source_artifact_registry import (
        create_source_artifact_from_workspace_document, get_source_artifact,
    )
    from apps.live_control_server.services.workspace_document_registry import update_workspace_document_metadata
    record, target, text, digest = source
    recap = register(tmp_path, source, context)
    worldbuilding = create_source_artifact_from_workspace_document(tmp_path,
        document_id=record.document_id, expected_revision=record.revision)
    for artifact in (recap, worldbuilding):
        assert artifact.lineage['source_name'] == record.title
    assert register(tmp_path, source, context) == recap
    renamed = update_workspace_document_metadata(tmp_path, record.document_id,
        title='The party reaches Willow Park', expected_revision=record.revision)
    for artifact in (recap, worldbuilding):
        assert get_source_artifact(artifact.source_artifact_id).lineage['source_name'] == record.title
    new_recap = register(tmp_path, (renamed, target, text, digest), context)
    new_worldbuilding = create_source_artifact_from_workspace_document(tmp_path,
        document_id=renamed.document_id, expected_revision=renamed.revision)
    assert new_recap.lineage['source_name'] == new_worldbuilding.lineage['source_name'] == renamed.title
    assert new_recap.source_artifact_id != recap.source_artifact_id
    assert new_worldbuilding.source_artifact_id != worldbuilding.source_artifact_id
    assert page_text(tmp_path, record.document_id) == text


def test_build_recap_support_follows_page_access(tmp_path, source, context):
    from dungeonmind.contracts.vnext.native_source import NativeTextSourceOriginV1
    from application_state.content import pages
    from application_state.source.service import get_source_revision_metadata
    from dungeonmind.contracts.vnext.common import LabelsAllVisibility
    from dungeonmind.contracts.vnext.source import SourceArtifactV3, SourceRevisionV2
    from apps.live_control_server.integrations.dungeonmind.native_document_support import (
        document_support_restrictions, project_current_document_sources,
    )
    from graph_memory.vnext.domain_runtime import GM_LABEL

    record, _, _, digest = source
    artifact = register(tmp_path, source, context)
    key = artifact.source_artifact_id
    revision, = get_source_revision_metadata(bindings=[(key, digest)], world_id="native-a")
    origin = NativeTextSourceOriginV1(namespace="dungeonbuddy.app-recap-source.v1",
                                      object_id=key, revision_id=str(revision.source_revision_id))

    def access():
        restriction, = document_support_restrictions("native-a", [(origin, digest)])
        return restriction

    assert access().labels == [GM_LABEL]
    assert document_support_restrictions("native-a", [(origin, "0" * 64)]) == (False,)
    assert document_support_restrictions("another", [(origin, digest)]) == (False,)
    save_page(tmp_path, record.document_id, "Replacement.\n")
    assert access().labels == [GM_LABEL]  # Historical access to the immutable revision.
    original = SourceArtifactV3.model_construct(status="active", visibility=LabelsAllVisibility(labels=[GM_LABEL]))
    pinned = SourceRevisionV2.model_construct(content_sha256=digest)

    def project():
        projected, = project_current_document_sources("native-a", [(original, pinned, origin)])
        return projected

    current = pages.get_page(record.document_id, world_id="managed-a")
    visible = pages.update_page(
        record.document_id, world_id="managed-a", expected_revision=current.page.object_revision,
        metadata=current.metadata.model_copy(update={"visibility_state": "player_safe"}),
    )
    assert access() is None
    assert project() is original
    pages.update_page(record.document_id, world_id="managed-a",
                      expected_revision=visible.page.object_revision, status="discarded")
    assert access() is False
    assert project().status == "retracted"


def test_fresh_recap_selection_rechecks_page_even_without_core_epoch_change(tmp_path, source, context, monkeypatch):
    from contextlib import ExitStack
    from types import SimpleNamespace

    from application_state.source.service import get_source_revision_metadata
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as core
    from apps.live_control_server.integrations.dungeonmind.build_recap_origin import unavailable_pairs

    record, _, _, digest = source
    artifact = register(tmp_path, source, context)
    key = artifact.source_artifact_id
    revision, = get_source_revision_metadata(bindings=[(key, digest)], world_id="native-a")
    item = SimpleNamespace(
        origin=SimpleNamespace(namespace="dungeonbuddy.app-recap-source.v1", object_id=key,
                               revision_id=str(revision.source_revision_id)),
        source_artifact=SimpleNamespace(source_artifact_id="core-doc"),
        source_revision=SimpleNamespace(source_revision_id="core-rev", content_sha256=digest),
    )
    from apps.live_control_server.integrations.dungeonmind import build_recap_origin

    reads = []
    app_reads = []
    original = build_recap_origin.active_build_recap_links
    other = SimpleNamespace(origin=item.origin, source_revision=item.source_revision,
                            source_artifact=SimpleNamespace(source_artifact_id="second"))

    def links(world, artifacts):
        app_reads.append(artifacts)
        return original(world, artifacts)

    monkeypatch.setattr(build_recap_origin, "active_build_recap_links", links)

    def metadata(_):
        reads.append("catalog")
        return SimpleNamespace(sources=(item, other))

    monkeypatch.setattr(core, "list_admitted_native_text_sources", metadata)

    def prepare():
        return core.NativeCorpusContext(SimpleNamespace(native_world_id="native-a"), None,
            SimpleNamespace(source_view=SimpleNamespace(epoch=7)), None, None, None)

    prepared = prepare()
    selection = ("core-doc", "core-rev", digest)
    with ExitStack() as scope:
        batch = core.DirectNativeSourceBatch(prepared, prepared.authority, scope)
        assert batch._eligible_source(prepare(), selection) is item
        app_reads.clear()
        assert batch._eligible_sources(prepare(), (selection, ("second", "core-rev", digest))) == (item, other)
        assert app_reads == [{key}]
        save_page(tmp_path, record.document_id, "Replacement.\n")
        assert batch._eligible_source(prepare(), selection) is None
        assert reads == ["catalog"]
        assert prepare().admitted_source_metadata == ()
        assert unavailable_pairs("native-a", [item], historical=True) == set()


def test_recap_reopen_checks_each_origin_even_with_cached_passages(tmp_path, source, context, monkeypatch):
    from types import SimpleNamespace as Row

    from application_state.content import pages
    from application_state.source.service import get_source_revision_metadata
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as core

    record, _, _, digest = source
    artifact = register(tmp_path, source, context)
    key = artifact.source_artifact_id
    revision, = get_source_revision_metadata(bindings=[(key, digest)], world_id="native-a")
    first = Row(origin=Row(namespace="dungeonbuddy.app-recap-source.v1", object_id=key,
                           revision_id=str(revision.source_revision_id)),
                source_artifact=Row(source_artifact_id="core-doc"),
                source_revision=Row(source_revision_id="core-rev", content_sha256=digest),
                evidence_ref_ids=("old",))
    other = Row(origin=None, source_artifact=Row(source_artifact_id="other"),
                source_revision=Row(source_revision_id="other-rev"), evidence_ref_ids=("valid",))
    authority = Row(managed_world_id="managed-a", native_world_id="native-a")
    fresh = Row(authority=authority, binding=context, resolve_identity=lambda _: context, access=None)
    monkeypatch.setattr(core, "_refresh_native_context", lambda *a, **kw: fresh)
    monkeypatch.setattr(core, "_guest_access", lambda *a: None)
    monkeypatch.setattr(core, "list_admitted_native_text_sources",
                        lambda _, evidence_ref_ids: Row(sources=(first, other)))
    monkeypatch.setattr(core, "open_admitted_native_span", lambda *_: Row(source_body_size=40, text="Original"))

    def catalog(ref):
        pin = Row(evidence_ref_id=ref)
        return Row(authority=authority, source=pin, span_pin=pin, body_bytes=40)

    old, valid = catalog("old"), catalog("valid")
    save_page(tmp_path, record.document_id, "Replacement.\n")
    assert core.reopen_published_recap_passages(
        fresh, authority=authority, catalogs=(old, valid), principal=None,
        captured_passages={"old": (old, "Original"), "valid": (valid, "Available")},
    ) == (None, "Available")
    assert core.reopen_published_recap_passage(fresh, authority=authority, catalog=old, principal=None) == "Original"
    page = pages.get_page(record.document_id, world_id="managed-a")
    pages.update_page(record.document_id, world_id="managed-a",
                      expected_revision=page.page.object_revision, status="discarded")
    assert core.reopen_published_recap_passage(fresh, authority=authority, catalog=old, principal=None) is None


def test_recap_labels_use_fresh_checked_read_transactions(tmp_path, source, context, application_state_dsn, monkeypatch):
    from contextlib import contextmanager

    import psycopg

    from application_state import cli
    from application_state.errors import ApplicationStateMigrationError
    from application_state.source.service import get_source_revision_metadata
    from application_state.world_catalog.service import use_world_read_transaction

    key = register(tmp_path, source, context).source_artifact_id
    bindings = [(key, source[3])]
    starts = []
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        @contextmanager
        def borrow():
            assert conn.info.transaction_status == psycopg.pq.TransactionStatus.IDLE
            with conn.transaction():
                starts.append(True)
                yield conn
                assert conn.execute("SHOW transaction_read_only").fetchone() == ("on",)

        with use_world_read_transaction(borrow):
            assert get_source_revision_metadata(bindings=bindings, world_id="native-a")[0].source_artifact_id == key
            assert get_source_revision_metadata(bindings=bindings, world_id="native-b") == []
            assert get_source_revision_metadata(bindings=[(key, "0" * 64)], world_id="native-a") == []
            monkeypatch.setattr(cli, "_alembic_head", lambda: "newer-schema")
            with pytest.raises(ApplicationStateMigrationError):
                get_source_revision_metadata(bindings=bindings, world_id="native-a")
        assert len(starts) == 4
        assert conn.info.transaction_status == psycopg.pq.TransactionStatus.IDLE
