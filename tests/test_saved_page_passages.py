"""A saved Page can supply exact Core evidence without semantic processing."""
from hashlib import sha256

import pytest
from dungeonmind.application.vnext.native_source_access import (
    open_admitted_native_span, search_admitted_native_spans,
)

from apps.live_control_server import config
from apps.live_control_server.integrations.dungeonmind.native_corpus_source import prepare_native_source_context
from apps.live_control_server.services.agent_graph_auth import NativeGraphPrincipal
from apps.live_control_server.services.saved_page_passages import publish_page_passages, support_spans
from tests.test_demo_j1_native_world_source_admission import _committed_source, native
from tests.test_native_recap_source_admission import native_core_dsn as native_core_dsn
from tests.test_native_recap_source_admission import record_core_dsn as record_core_dsn


@pytest.mark.parametrize("text", ["", "a", "🌍", "ab", "á🌍", "north\r\n\r\nsouth", "絵" * 100000])
def test_proper_utf8_support(text):
    raw = text.encode()
    spans = list(support_spans(raw))
    if len(text) < 2:
        assert not spans
        return
    chunks = []
    for span in spans:
        chunk = raw[span.start_byte:span.end_byte]
        assert chunk and chunk != raw
        assert sha256(chunk).hexdigest() == span.expected_slice_sha256
        chunks.append(chunk.decode())
    assert "".join(chunks) == text


@pytest.mark.parametrize("existing", [True, False])
@pytest.mark.parametrize(("markdown", "term"), [
    ("# Night crossing\n\nThe ferryman answers to Indigo.\n\nRain falls on the path.\n\nThe morning is bright.\n", "Indigo"),
    ("The lantern is on the table. The inscription reads Opalglimmeralder.", "Opalglimmeralder"),
], ids=("paragraphs", "word-at-byte-boundary"))
def test_current_passages_without_graph(
    tmp_path, monkeypatch, application_state_dsn, record_core_dsn, existing, markdown, term,
):
    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    world, page = _committed_source(tmp_path, provisioned=True, markdown=markdown)
    saved = native.get_committed_page_snapshot(tmp_path, page.document_id)
    pins = dict(expected_revision=saved.loaded_revision, expected_body_sha256=saved.content_sha256,
                expected_campaign_id=world.world_id)
    if existing:
        original = native.admit_native_world_source(tmp_path, page.document_id, **pins)

    def authorize(selected):
        assert selected == world.world_id

    def publish(revision=saved.loaded_revision, check=authorize):
        return publish_page_passages(
            tmp_path, page.document_id, world_id=world.world_id, revision=revision,
            digest=saved.content_sha256, campaign=world.world_id, authorize_world=check,
        )

    def deny(_):
        raise PermissionError()

    with pytest.raises(PermissionError):
        publish(check=deny)
    with pytest.raises(native.NativeWorldSourceAdmissionError, match="changed"):
        publish(revision=saved.loaded_revision + 1)
    result = publish()
    assert result.complete and result.evidence
    if existing:
        assert result.admission == original
    assert publish() == result
    principal = NativeGraphPrincipal(role="gm", subject="local_operator", auth_method="local_operator")
    context = prepare_native_source_context(managed_world_id=world.world_id, principal=principal)
    assert len(context.admitted_source_metadata) == 1
    # Core currently applies its whole-body transfer guard to term batches too.
    # Prove index availability independently from the order of the opaque refs.
    searches = [search_admitted_native_spans(context.access, [ref], (term.casefold(),))
                for ref in result.evidence]
    assert all(search.complete and search.scanned_spans == 1 for search in searches)
    match, = [match for search in searches for match in search.matches]
    passage = open_admitted_native_span(context.access, match.pin)
    assert term in passage.text and passage.text != saved.markdown
    from pydantic import TypeAdapter
    from application_state.agent_conversation import native_corpus as records
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as owner

    item, = context.admitted_source_metadata
    pin = passage.pin
    member = owner._captured_member(context, item.source_artifact, item.source_revision,
        evidence_ref_id=pin.evidence_ref_id, span_id=pin.span_id, start=pin.start_byte,
        end=pin.end_byte, digest=pin.slice_sha256, epoch=passage.source_authority_epoch)
    catalog, excerpt = records.build_published_page_passage(context.authority, member, passage)
    retained = TypeAdapter(records.NativeBodyCatalog).validate_json(catalog.model_dump_json())
    assert retained == catalog and retained.span_pin == pin
    assert retained.planning == "unknown" and excerpt.planning_ranges is None
    from types import SimpleNamespace
    frame = records.model_body_frame_rows(context.authority, [(SimpleNamespace(excerpt=excerpt), retained)],
                                          lambda _: "page")
    row, = frame["excerpts"]
    assert row["text"] == passage.text and "recap_planning_status" not in row
    assert owner.reopen_published_recap_passage(context, authority=context.authority,
        catalog=retained, principal=principal) == excerpt.text == passage.text
    with pytest.raises(ValueError, match="Published recap coverage"):
        records.build_published_recap_passage(context.authority, member, passage, planning="unknown")
    with pytest.raises(ValueError, match="ordinary document authority"):
        records.build_published_page_passage(context.authority, member.model_copy(update={"session_scope": 3}), passage)
    with pytest.raises(ValueError):
        records.build_published_page_passage(context.authority, member.model_copy(
            update={"access_slice_sha256": "0" * 64}), passage)
    assert passage.text.encode() == saved.markdown.encode()[match.pin.start_byte:match.pin.end_byte]


@pytest.mark.parametrize("classification,session", [("recap", None), ("lore", 31)])
def test_recap_cannot_enter_ordinary_publication(monkeypatch, tmp_path, classification, session):
    from types import SimpleNamespace

    record = SimpleNamespace(world_id="world", document_class=classification, recap_session=session)
    snapshot = SimpleNamespace(record=record)
    monkeypatch.setattr(native, "_load_exact_snapshot", lambda *a, **kw: (snapshot, b"text", "", "", None))
    monkeypatch.setattr(native, "admit_native_world_source", lambda *a, **kw: pytest.fail("ordinary write"))
    with pytest.raises(ValueError, match="ordinary Page"):
        publish_page_passages(tmp_path, "page", world_id="world", revision=1, digest="digest",
                              campaign="campaign", authorize_world=lambda _: None)


def test_resume_after_first_extension(application_state_dsn, record_core_dsn, tmp_path, monkeypatch):
    from apps.live_control_server.services import saved_page_passages as publisher
    from dungeonmind.contracts.vnext.native_source import MAX_NATIVE_TEXT_SPANS

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    world, page = _committed_source(tmp_path, provisioned=True,
                                    markdown=("night " * 150 + "\n\n") * (MAX_NATIVE_TEXT_SPANS + 2))
    saved = native.get_committed_page_snapshot(tmp_path, page.document_id)
    original = publisher.register_intervals
    first = set()

    def interrupted(*args, **kwargs):
        _, refs = original(*args, **kwargs)
        first.update(refs)
        raise TimeoutError("lost extension acknowledgement")

    def publish():
        return publish_page_passages(tmp_path, page.document_id, world_id=world.world_id,
                                     revision=saved.loaded_revision, digest=saved.content_sha256,
                                     campaign=world.world_id, authorize_world=lambda _: None)

    with monkeypatch.context() as patch:
        patch.setattr(publisher, "register_intervals", interrupted)
        with pytest.raises(TimeoutError):
            publish()
    assert len(first) == MAX_NATIVE_TEXT_SPANS
    result = publish()
    assert result.complete and first < result.evidence
    assert publish() == result


def test_search_recovers_after_core_commit(tmp_path, monkeypatch, application_state_dsn, record_core_dsn):
    from dataclasses import replace

    from application_state.ingest.document_search_work import pending_document_search_work
    from apps.live_control_server.services import document_search_publication as worker

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    world, page = _committed_source(tmp_path, provisioned=True, markdown=(
        "# South crossing\n\nThe ferryman answers to Violet.\n\nRain falls on the path.\n"
    ))
    work, = pending_document_search_work(world_id=world.world_id)
    assert str(work.source_id) == page.document_id

    def authorize(selected):
        assert selected == world.world_id

    with pytest.raises(PermissionError, match="binding changed"):
        worker.publish_pending_page(tmp_path, replace(work, binding_version=work.binding_version + 1),
                                    authorize_world=authorize)

    publications = []

    def record(*args, **kwargs):
        result = publish_page_passages(*args, **kwargs)
        publications.append(result)
        return result

    monkeypatch.setattr(worker, "publish_page_passages", record)

    def interrupt(_):
        raise RuntimeError("lost acknowledgement")

    with monkeypatch.context() as patch:
        patch.setattr(worker, "complete_document_search_work", interrupt)
        with pytest.raises(RuntimeError, match="lost acknowledgement"):
            worker.publish_pending_page(tmp_path, work, authorize_world=authorize)
    assert pending_document_search_work(world_id=world.world_id) == [work]
    assert worker.publish_pending_page(tmp_path, work, authorize_world=authorize)
    assert not pending_document_search_work(world_id=world.world_id)
    principal = NativeGraphPrincipal(role="gm", subject="local_operator", auth_method="local_operator")
    context = prepare_native_source_context(managed_world_id=world.world_id, principal=principal)
    assert len(context.admitted_source_metadata) == 1
    saved = native.get_committed_page_snapshot(tmp_path, page.document_id)
    assert saved.content_sha256 == work.content_sha256
    first, retry = publications
    assert first == retry
    matches = [
        match for ref in retry.evidence
        for match in search_admitted_native_spans(context.access, [ref], ("violet",)).matches
    ]
    match, = matches
    passage = open_admitted_native_span(context.access, match.pin)
    assert "Violet" in passage.text and passage.text != saved.markdown


@pytest.mark.parametrize("empty", [True, False])
def test_search_requires_coverage_and_current_access(tmp_path, monkeypatch, application_state_dsn, record_core_dsn, empty):
    from application_state.ingest.document_search_work import pending_document_search_work
    from apps.live_control_server.services import document_search_publication as worker

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    world, _ = _committed_source(tmp_path, provisioned=True, markdown="x" if empty else "River.\n\nTower.")
    work, = pending_document_search_work(world_id=world.world_id)
    published = False

    def record(*args, **kwargs):
        nonlocal published
        result = publish_page_passages(*args, **kwargs)
        published = True
        assert result.complete != empty
        return result

    def authorize(selected):
        if published:
            raise PermissionError("access revoked")

    monkeypatch.setattr(worker, "publish_page_passages", record)
    if empty:
        assert not worker.publish_pending_page(tmp_path, work, authorize_world=authorize)
    else:
        with pytest.raises(PermissionError, match="access revoked"):
            worker.publish_pending_page(tmp_path, work, authorize_world=authorize)
    assert published and pending_document_search_work(world_id=world.world_id) == [work]


def test_recap_first_save_without_graph(tmp_path, monkeypatch, application_state_dsn, record_core_dsn):
    from dataclasses import replace

    from application_state.content import pages
    from application_state.ingest.document_search_work import pending_document_search_work
    from apps.live_control_server.services import saved_recap_passages as publisher

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    world, page = _committed_source(tmp_path, provisioned=True, markdown=(
        "# Session 31\n\nThe ferryman carried Iris across the river.\n\nWe left before sunrise.\n"
    ))
    pages.update_page(page.document_id, world_id=world.world_id, expected_revision=page.revision,
                      recap_session=31, recap_campaign_id="river-campaign")
    work, = pending_document_search_work(world_id=world.world_id)

    def authorize(selected):
        assert selected == world.world_id

    def publish(task):
        return publisher.publish_pending_recap(tmp_path, task, authorize_world=authorize)

    assert not publish(replace(work, recap_session=32))
    assert not publish(replace(work, recap_campaign_id="elsewhere"))
    original = publisher.admission._settle
    committed = []

    def lose_ack(run, record, receipt):
        committed.append(receipt)
        raise RuntimeError("lost receipt")

    with monkeypatch.context() as patch:
        patch.setattr(publisher.admission, "_settle", lose_ack)
        with pytest.raises(RuntimeError, match="lost receipt"):
            publish(work)
    assert pending_document_search_work(world_id=world.world_id) == [work]

    def recover(run, record, receipt):
        assert committed == [receipt]
        assert record.created_authority_basis == "committed_page"
        assert len(record.command.deliveries) == 1
        return original(run, record, receipt)

    monkeypatch.setattr(publisher.admission, "_settle", recover)
    assert publish(work)
    assert not pending_document_search_work(world_id=world.world_id)
    principal = NativeGraphPrincipal(role="gm", subject="local_operator", auth_method="local_operator")
    context = prepare_native_source_context(managed_world_id=world.world_id, principal=principal)
    item, = context.admitted_source_metadata
    assert item.source_artifact.source_classification == "dungeonbuddy.source:session_recap"
    assert item.origin.object_id.startswith(f"artifact:recap:build:{page.document_id}:")
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import _direct_recap_refs

    refs, _, _ = _direct_recap_refs(context, item)
    matches = [hit for ref in refs for hit in search_admitted_native_spans(context.access, [ref], ("iris",)).matches]
    match, = matches
    passage = open_admitted_native_span(context.access, match.pin)
    assert "Iris" in passage.text and "sunrise" not in passage.text


def test_stale_recap_binding_defers_before_publication(tmp_path, monkeypatch, application_state_dsn, record_core_dsn):
    from dataclasses import replace

    from application_state.content import pages
    from application_state.ingest.document_search_work import pending_document_search_work
    from application_state.unit_of_work import unit_of_work
    from apps.live_control_server.services import page_search_backfill as search
    from apps.live_control_server.services import saved_recap_passages as publisher

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    world, page = _committed_source(
        tmp_path, provisioned=True, markdown="The ferry reached the river tower.\n\nWe crossed at sunset.",
    )
    registered = pages.update_page(
        page.document_id, world_id=world.world_id, expected_revision=page.revision,
        recap_session=31, recap_campaign_id="river-campaign",
    )

    def pending():
        return pending_document_search_work(world_id=world.world_id)

    def authorize(selected):
        assert selected == world.world_id

    def publish(work, authorize_world=authorize):
        return publisher.publish_pending_recap(tmp_path, work, authorize_world=authorize_world)

    first, = pending()
    assert publish(first)
    assert not pending()
    with unit_of_work() as conn:
        conn.execute(
            """UPDATE workspace.world_native_binding
               SET binding_version = binding_version + 1, status = 'active',
                   validated_at = '2026-12-11T00:00:00Z', validated_head_revision_id = 'fixture',
                   initialization_revision_id = 'fixture'
               WHERE world_id = %s""",
            (world.world_id,),
        )
    stale, = pending()
    assert stale.binding_recheck and stale.binding_version != first.binding_version

    def deny(_):
        raise PermissionError("access revoked")

    background = search._BackgroundPublisher(tmp_path, authorize, 15)

    def sweep(worker):
        return search._sweep(tmp_path, None, authorize, lambda: False,
                             publish_work=worker, prepare_batch=worker.prepare_batch)

    with monkeypatch.context() as patch:
        class ReachedSnapshot(Exception):
            pass

        def snapshot(*args, **kwargs):
            raise ReachedSnapshot

        patch.setattr(publisher.pages, "_load_exact_snapshot", snapshot)
        with pytest.raises(PermissionError, match="access revoked"):
            publish(stale, deny)
        with pytest.raises(publisher.admission.RetainedRecapBindingMismatch):
            publish(stale)
        unrelated = [
            replace(stale, object_revision=stale.object_revision + 1),
            replace(stale, recap_session=32),
            replace(stale, native_world_id="foreign-native-world"),
            replace(stale, binding_version=first.binding_version),
            replace(stale, binding_recheck=False),
        ]
        for other in unrelated:
            with pytest.raises(ReachedSnapshot):
                publish(other)
        assert publisher.stale_recap_bindings([stale, *unrelated]) == [stale]

        attempted = []
        ordinary = search._publish

        def record_attempt(root, world_id, authorize_world, work):
            attempted.append(work)
            return ordinary(root, world_id, authorize_world, work)

        patch.setattr(search, "_publish", record_attempt)
        assert sweep(background) == (0, 1)
        assert sweep(background) == (0, 1)
        assert attempted == []

        def unavailable(_):
            raise TimeoutError("synthetic batch failure")

        patch.setattr(search, "stale_recap_bindings", unavailable)
        assert sweep(search._BackgroundPublisher(tmp_path, authorize, 15)) == (0, 1)
        assert attempted == [stale]

    assert pending() == [stale]
    snapshot = pages.snapshot_page(page.document_id, world_id=world.world_id)
    pages.commit_page(
        page.document_id, "The ferry reached the lantern tower.\n\nWe crossed at sunset.",
        world_id=world.world_id, expected_revision=registered.page.object_revision,
        expected_working_copy_revision=snapshot.working_copy_revision,
    )
    fresh, = pending()
    assert not fresh.binding_recheck
    assert fresh.generation > stale.generation
    assert sweep(background) == (1, 0)
    assert not pending()


@pytest.mark.parametrize("boundary", ["incomplete", "manual", "revoked"])
def test_recap_save_requires_complete_authorized_delivery(
    tmp_path, monkeypatch, application_state_dsn, record_core_dsn, boundary,
):
    from application_state.content import pages
    from application_state.ingest.document_search_work import pending_document_search_work
    from apps.live_control_server.services import saved_recap_passages as publisher

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    world, page = _committed_source(tmp_path, provisioned=True, markdown=(
        "x" if boundary == "incomplete" else "A bridge over the river.\n\nWe crossed at sunset."
    ))
    pages.update_page(page.document_id, world_id=world.world_id, expected_revision=page.revision,
                      recap_session=31, recap_campaign_id="river-campaign")
    work, = pending_document_search_work(world_id=world.world_id)
    revoked = False
    deliveries = []
    statuses = []
    authority = publisher.admission.NativeRecapAuthority
    prepare = authority.prepare
    dispatch = authority.dispatch
    admit = publisher.admission.admit

    def freeze(self, record, markdown):
        nonlocal revoked
        command = prepare(self, record, markdown)
        revoked = boundary == "revoked"
        return command

    def send(self, record, markdown):
        deliveries.append(record.created_authority_basis)
        if boundary == "manual":
            raise RuntimeError("unresolved manual admission")
        return dispatch(self, record, markdown)

    def observe(*args, **kwargs):
        if boundary == "manual" and not statuses:
            kwargs.update(actor="local_operator", authority_basis="local_gm")
        status = admit(*args, **kwargs)
        statuses.append(status)
        return status

    def authorize(selected):
        if revoked:
            raise PermissionError("access revoked")

    monkeypatch.setattr(authority, "prepare", freeze)
    monkeypatch.setattr(authority, "dispatch", send)
    monkeypatch.setattr(publisher.admission, "admit", observe)
    assert not publisher.publish_pending_recap(tmp_path, work, authorize_world=authorize)
    if boundary == "manual":
        assert not publisher.publish_pending_recap(tmp_path, work, authorize_world=authorize)
        assert deliveries == ["local_gm"]
    elif boundary == "revoked":
        assert revoked
        assert not native._repository().get_native_source_admission_receipt(
            work.native_world_id, statuses[0].admission_id,
        )
    else:
        assert statuses[0].state == "admitted"
    assert pending_document_search_work(world_id=world.world_id) == [work]


def test_world_search_sweep_preserves_gaps_and_later_saves(tmp_path, monkeypatch, application_state_dsn, record_core_dsn):
    from application_state.content import pages
    from application_state.ingest.document_search_work import pending_document_search_work
    from apps.live_control_server.services import page_search_backfill as search
    from tests.page_fixtures import save_page

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    world, tiny = _committed_source(tmp_path, provisioned=True, markdown="x")
    _, page = _committed_source(tmp_path, world=world, provisioned=True, markdown="North.\n\nSouth.")
    _, recap = _committed_source(tmp_path, world=world, provisioned=True, markdown="Arrival.\n\nDeparture.")
    pages.update_page(recap.document_id, world_id=world.world_id, expected_revision=recap.revision,
                      recap_session=2, recap_campaign_id="river-campaign")

    def sweep():
        return search.reconcile_page_search(tmp_path, world_id=world.world_id, authorize_world=lambda w: None)

    with pytest.raises(PermissionError):
        search.reconcile_page_search(tmp_path, world_id=world.world_id, authorize_world=lambda w: False)
    assert len(pending_document_search_work()) == 3
    assert sweep() == search.SearchProgress(2, 1, True)
    pending, = pending_document_search_work()
    assert str(pending.source_id) == tiny.document_id
    save_page(tmp_path, tiny.document_id, "Two passages.\n\nNow searchable.")
    original = search.publish_pending_page

    def save_during_publication(*args, **kwargs):
        save_page(tmp_path, page.document_id, "Edited during the sweep.\n\nNorth.")
        return original(*args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(search, "publish_pending_page", save_during_publication)
        assert sweep() == search.SearchProgress(1, 0, True)
    assert sweep() == search.SearchProgress(1, 0, False)
    assert sweep() == search.SearchProgress(0, 0, False)


def test_background_search_continues_past_failure_and_stops(tmp_path, monkeypatch):
    import asyncio
    from types import SimpleNamespace
    from apps.live_control_server.services import page_search_backfill as search

    rows = [SimpleNamespace(generation=n, document_class="lore", recap_session=None, binding_recheck=False) for n in (1, 2, 3)]
    calls = []

    def pending(*, world_id, newest_first=False, after_generation=0, through_generation=None, **kwargs):
        assert world_id is None
        if newest_first:
            return rows[-1:]
        assert through_generation == 3
        return rows[after_generation:after_generation + 1]

    async def run():
        loop = asyncio.get_running_loop()
        stop = asyncio.Event()

        def publish(root, work, *, authorize_world):
            authorize_world("w")
            calls.append(work.generation)
            if calls == [1]:
                raise TimeoutError("Core unavailable")
            if calls == [1, 2, 3, 1]:
                loop.call_soon_threadsafe(stop.set)
                return True
            return True

        monkeypatch.setattr(search, "pending_document_search_work", pending)
        monkeypatch.setattr(search, "publish_pending_page", publish)
        await asyncio.wait_for(search.reconcile_page_search_until_stopped(tmp_path, stop, retry_seconds=.01), 5)

    asyncio.run(run())
    assert calls[:4] == [1, 2, 3, 1]


def test_background_search_backs_off_unchanged_work_and_accepts_changed_binding(tmp_path, monkeypatch):
    from dataclasses import replace
    from uuid import UUID
    from application_state.ingest.document_search_work import DocumentSearchWork
    from apps.live_control_server.services import page_search_backfill as search

    now = 0.0
    calls = []
    old = DocumentSearchWork(
        world_id="test", source_id=UUID(int=1), generation=11,
        revision_id=UUID(int=2), object_revision=3, native_world_id="native-test",
        binding_version=6, content_sha256="a" * 64, campaign_id="campaign",
        document_class="recap", recap_session=4, recap_campaign_id="campaign",
        visibility="internal", authority_state="asserted", binding_recheck=True,
    )
    changed = replace(old, binding_version=7)
    fresh = replace(old, generation=12, binding_recheck=False)

    def publish(root, world_id, authorize, work):
        calls.append((now, work))
        return work == changed or (work == fresh and now >= 30)

    monkeypatch.setattr(search, "_publish", publish)
    monkeypatch.setattr(search, "monotonic", lambda: now)
    attempt = search._BackgroundPublisher(tmp_path, lambda _: None, 15)

    for now in range(0, 301, 15):
        assert not attempt(old)
        if now <= 30:
            assert attempt(fresh) == (now == 30)
    assert [t for t, work in calls if work == old] == [0, 15, 45, 105, 225]
    assert [t for t, work in calls if work == fresh] == [0, 15, 30]
    assert attempt(changed)
    assert calls[-1] == (300, changed)



def test_admit_load_rejects_stale_retained_binding_before_opening_source(monkeypatch):
    from datetime import UTC, datetime
    from types import SimpleNamespace
    from graph_memory.ingestion.native_recap_source import KEY, Record
    from apps.live_control_server.services import native_recap_source_admission as service

    created = datetime(2026, 10, 30, tzinfo=UTC)
    record = Record(
        managed_world_id="recap-world", native_world_id="recap-native",
        binding_version=1, campaign_id="recap-campaign", session_id="session-8",
        app_source_artifact_id="artifact:recap:v2:" + "a" * 64,
        app_source_revision_id="00000000-0000-0000-0000-000000000001",
        app_body_sha256="b" * 64, created_by="test",
        created_authority_basis="committed_page", created_at=created,
    )
    run = SimpleNamespace(
        run_id=record.run_id, profile_id=service.PROFILE, components=[],
        source_artifact_id=record.app_source_artifact_id, campaign_id=record.campaign_id,
        session_id=record.session_id, lineage={KEY: record.model_dump(mode="json")},
    )
    opened = []

    def selected_source(selection, _context, _session):
        opened.append(selection)
        return SimpleNamespace(created_at=created)

    monkeypatch.setattr(service.ingest, "get_extraction_run", lambda _: run)
    monkeypatch.setattr(service, "_selected_source", selected_source)
    args = (run.run_id, record.managed_world_id, record.campaign_id, 8)
    with pytest.raises(service.RetainedRecapBindingMismatch) as error:
        service._load(*args, expected_binding_version=2)
    assert error.value.code == "native_recap_source_input_changed"
    assert not opened

    _, current, _ = service._load(*args, expected_binding_version=1)
    assert current == record
    assert len(opened) == 1

def test_background_search_slow_retries_for_proven_stale_recap_only(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from apps.live_control_server.services import page_search_backfill as search

    now = 0
    old = SimpleNamespace(generation=1, version=1, recap_session=8, binding_recheck=True)
    changed = SimpleNamespace(generation=1, version=2, recap_session=8, binding_recheck=True)
    fresh = SimpleNamespace(generation=2, version=2, recap_session=8, binding_recheck=False)
    calls = []

    def publish(_root, work, *, authorize_world):
        calls.append((now, work))
        if work == old or (work == fresh and now == 0):
            raise search.RetainedRecapBindingMismatch()
        return True

    monkeypatch.setattr(search, "publish_pending_recap", publish)
    monkeypatch.setattr(search, "monotonic", lambda: now)
    attempt = search._BackgroundPublisher(tmp_path, lambda _: None, 15)
    assert not attempt(old)
    assert not attempt(fresh)
    now = 15
    assert attempt(fresh)
    now = 599
    assert not attempt(old)
    assert [t for t, work in calls if work == old] == [0]
    now = 600
    assert not attempt(old)
    assert [t for t, work in calls if work == old] == [0, 600]
    assert attempt(changed)


def test_background_search_wakes_after_commit(tmp_path, monkeypatch):
    import asyncio
    from contextlib import nullcontext
    from types import SimpleNamespace
    from uuid import UUID

    from application_state import unit_of_work as transactions
    from application_state.ingest.document_search_work import wake_search_after_page_save
    from apps.live_control_server.services import page_search_backfill as search

    conn = SimpleNamespace(transaction=nullcontext, close=lambda: None)
    monkeypatch.setattr(transactions, "connect", lambda _: conn)
    source_id = UUID(int=1)

    async def run():
        waiting = asyncio.Event()
        stop = asyncio.Event()
        publications = []
        sweeps = []
        wait = search._wait_for_next_sweep

        async def observe_wait(*args):
            waiting.set()
            await wait(*args)

        def sweep(*args):
            sweeps.append(1)

        def pending(*, world_id, source_id, limit):
            assert (world_id, source_id, limit) == ("guest-house", UUID(int=1), 1)
            return [SimpleNamespace(generation=1, document_class=None, recap_session=None, binding_recheck=False)]

        def publish(root, work, *, authorize_world):
            authorize_world("guest-house")
            publications.append(work.generation)
            return True

        monkeypatch.setattr(search, "_wait_for_next_sweep", observe_wait)
        monkeypatch.setattr(search, "_sweep", sweep)
        monkeypatch.setattr(search, "pending_document_search_work", pending)
        monkeypatch.setattr(search, "publish_pending_page", publish)
        worker = asyncio.create_task(search.reconcile_page_search_until_stopped(tmp_path, stop))
        try:
            await waiting.wait()
            waiting.clear()
            with pytest.raises(RuntimeError, match="rollback"):
                with transactions.unit_of_work() as active:
                    wake_search_after_page_save(active, world_id="guest-house", source_id=source_id)
                    raise RuntimeError("rollback")
            with transactions.unit_of_work() as active:
                wake_search_after_page_save(active, world_id="guest-" + "a" * 32, source_id=source_id)
            for _ in range(3):
                await asyncio.sleep(0)
            assert not publications

            with transactions.unit_of_work() as active:
                wake_search_after_page_save(active, world_id="guest-house", source_id=source_id)
                wake_search_after_page_save(active, world_id="guest-house", source_id=source_id)
                for _ in range(3):
                    await asyncio.sleep(0)
                assert not publications
            await waiting.wait()
            assert sweeps == [1]
            assert publications == [1]
        finally:
            stop.set()
            await worker

    asyncio.run(asyncio.wait_for(run(), timeout=5))


@pytest.mark.parametrize("pause_in_batch", [False, True])
def test_background_search_publishes_committed_recap_between_recovery_jobs(tmp_path, monkeypatch, pause_in_batch):
    import asyncio
    import threading
    from contextlib import nullcontext
    from types import SimpleNamespace
    from uuid import UUID

    from application_state import unit_of_work as transactions
    from application_state.ingest.document_search_work import wake_search_after_page_save
    from apps.live_control_server.services import page_search_backfill as search

    conn = SimpleNamespace(transaction=nullcontext, close=lambda: None)
    monkeypatch.setattr(transactions, "connect", lambda _: conn)
    older = [SimpleNamespace(generation=n, document_class=None, recap_session=None, binding_recheck=False) for n in (1, 2)]
    if pause_in_batch:
        older[0] = SimpleNamespace(generation=1, document_class="recap", recap_session=8,
                                   recap_campaign_id="campaign", binding_recheck=True, world_id="previous")
    saved = [SimpleNamespace(generation=3, document_class="recap", recap_session=104, binding_recheck=False)]
    source_id = UUID(int=3)
    started, release = threading.Event(), threading.Event()
    seen = []

    def pending(*, world_id, source_id=None, newest_first=False, after_generation=0, **kwargs):
        if source_id is not None:
            assert (world_id, source_id) == ("recent", UUID(int=3))
            return saved
        assert world_id is None and after_generation == 0
        return older[-1:] if newest_first else older

    async def run():
        loop = asyncio.get_running_loop()
        stop = asyncio.Event()

        def publish(root, work, *, authorize_world):
            seen.append(work.generation)
            if work.generation == 1 and not pause_in_batch:
                started.set()
                assert release.wait(5)
                raise TimeoutError("Older recovery work failed")
            if work.generation == 2:
                loop.call_soon_threadsafe(stop.set)
            return True

        def preflight(work_items):
            assert pause_in_batch and work_items == older[:1]
            started.set()
            assert release.wait(5)
            raise TimeoutError("Recovery batch could not verify the retained records")

        monkeypatch.setattr(search, "stale_recap_bindings", preflight)
        monkeypatch.setattr(search, "pending_document_search_work", pending)
        monkeypatch.setattr(search, "publish_pending_page", publish)
        monkeypatch.setattr(search, "publish_pending_recap", publish)
        worker = asyncio.create_task(search.reconcile_page_search_until_stopped(tmp_path, stop))
        try:
            assert await asyncio.to_thread(started.wait, 5)
            with transactions.unit_of_work() as active:
                wake_search_after_page_save(active, world_id="recent", source_id=source_id)
                assert seen == ([] if pause_in_batch else [1])
            release.set()
            await asyncio.wait_for(worker, 5)
        finally:
            release.set()
            stop.set()
            await worker

    asyncio.run(run())
    assert seen == ([3, 1, 2] if pause_in_batch else [1, 3, 2])


def test_search_stops_on_translated_auth_failure(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from fastapi import HTTPException
    from apps.live_control_server.services import page_search_backfill as search

    rows = [SimpleNamespace(generation=n, document_class="lore", recap_session=None, binding_recheck=False) for n in (1, 2)]
    calls = []

    def authorize(world):
        if calls == [1]:
            raise HTTPException(status_code=403)

    def publish(root, work, *, authorize_world):
        calls.append(work.generation)
        try:
            authorize_world("w")
        except HTTPException:
            return False

    monkeypatch.setattr(search, "pending_document_search_work", lambda **kw: rows[-1:] if kw.get("newest_first") else rows)
    monkeypatch.setattr(search, "publish_pending_page", publish)
    with pytest.raises(HTTPException) as error:
        search.reconcile_page_search(tmp_path, world_id="w", authorize_world=authorize)
    assert error.value.status_code == 403 and calls == [1]


def test_cancelled_search_does_not_start_next_page(tmp_path, monkeypatch):
    import asyncio
    import threading
    from types import SimpleNamespace
    from apps.live_control_server.services import page_search_backfill as search

    rows = [SimpleNamespace(generation=n, document_class="lore", recap_session=None, binding_recheck=False) for n in (1, 2)]
    started, release = threading.Event(), threading.Event()
    calls = []

    def publish(root, work, *, authorize_world):
        calls.append(work.generation)
        started.set()
        assert release.wait(5)
        return True

    async def run():
        task = asyncio.create_task(search.reconcile_page_search_until_stopped(tmp_path, asyncio.Event()))
        try:
            assert await asyncio.to_thread(started.wait, 5)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        finally:
            release.set()

    monkeypatch.setattr(search, "pending_document_search_work", lambda **kw: rows[-1:] if kw.get("newest_first") else rows)
    monkeypatch.setattr(search, "publish_pending_page", publish)
    asyncio.run(run())
    assert calls == [1]


@pytest.mark.parametrize(("databases", "edited"), [
    ("app", False), ("core", False), ("both", False), ("both", True),
])
def test_server_backfills_without_graph_or_question(
    tmp_path, monkeypatch, application_state_dsn, record_core_dsn, databases, edited,
):
    import asyncio
    from types import SimpleNamespace

    from application_state.content import pages
    from application_state.ingest.document_search_work import pending_document_search_work
    from application_state.ingest.document_support_work import pending_document_support_work
    from apps.live_control_server import main
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import _direct_recap_refs
    from apps.live_control_server.integrations.dungeonmind.native_source_coverage import current_page_passages
    from apps.live_control_server.services import page_search_backfill
    from tests.page_fixtures import save_page

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    text = "Indigo arrived.\n\nThe lantern flickered."
    world, page = _committed_source(tmp_path, provisioned=True,
                                    markdown="Violet arrived.\n\nThe fire dimmed." if edited else text)
    if edited:
        assert not page_search_backfill.reconcile_page_search(
            tmp_path, world_id=world.world_id, authorize_world=lambda _: None).pending
        save_page(tmp_path, page.document_id, text)
        assert pending_document_support_work()
    _, recap = _committed_source(tmp_path, world=world, provisioned=True,
                                 markdown="# Session 31\n\nIris crossed the river.\n\nWe left before sunrise.")
    pages.update_page(recap.document_id, world_id=world.world_id, expected_revision=recap.revision,
                      recap_session=31, recap_campaign_id="river-campaign")
    queued = pending_document_search_work(world_id=world.world_id)
    assert {str(row.source_id) for row in queued} == {page.document_id, recap.document_id}
    monkeypatch.setattr(config, "repo_root", lambda: tmp_path)
    monkeypatch.setattr(main, "deployment_environment", lambda: "local")
    monkeypatch.setattr("apps.live_control_server.services.build_jev_runtime.prepare_default_build_runtime", lambda: None)
    if databases == "app":
        monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: None)

    async def idle(*args, **kwargs):
        pass

    for name in ("automatic_markdown_reader.run_markdown_import_reader", "automatic_visual_reader.run_visual_reader",
                 "loose_end_recap_reader.run_recap_review"):
        monkeypatch.setattr("apps.live_control_server.services." + name, idle)
    monkeypatch.setattr("application_state.ingest.document_work.reconcile_document_work_on_startup", idle)
    worker = page_search_backfill.reconcile_page_search_until_stopped
    phases = []

    async def observe(root, stop):
        phases.append("start")
        await worker(root, stop)
        assert stop.is_set()
        phases.append("stop")

    monkeypatch.setattr(page_search_backfill, "reconcile_page_search_until_stopped", observe)

    async def run():
        async with main.lifespan(SimpleNamespace(state=SimpleNamespace())):
            await asyncio.sleep(0)
            if databases == "both":
                async with asyncio.timeout(10):
                    while (await asyncio.to_thread(pending_document_search_work, world_id=world.world_id)
                           or await asyncio.to_thread(pending_document_support_work)):
                        await asyncio.sleep(.02)

    with monkeypatch.context() as environment:
        if databases == "core":
            from application_state.config import APPLICATION_STATE_DSN_ENV
            environment.delenv(APPLICATION_STATE_DSN_ENV)
        asyncio.run(run())
    if databases != "both":
        assert not phases and pending_document_search_work(world_id=world.world_id) == queued
        return
    assert phases == ["start", "stop"]
    principal = NativeGraphPrincipal(role="gm", subject="local_operator", auth_method="local_operator")
    context = prepare_native_source_context(managed_world_id=world.world_id, principal=principal)
    assert len(context.admitted_source_metadata) == 2
    record, = [item for item in context.admitted_source_metadata
               if item.source_artifact.source_classification == "dungeonbuddy.source:session_recap"]
    assert record.origin.object_id.startswith(f"artifact:recap:build:{recap.document_id}:")
    recap_refs, _, _ = _direct_recap_refs(context, record)
    match, = [hit for ref in recap_refs for hit in search_admitted_native_spans(context.access, [ref], ("iris",)).matches]
    assert open_admitted_native_span(context.access, match.pin).text.strip() == "Iris crossed the river."
    sources, complete = current_page_passages(context)
    assert complete
    (_, refs, _), = sources.values()
    hits = search_admitted_native_spans(context.access, refs, ("indigo",))
    hit, = hits.matches
    assert open_admitted_native_span(context.access, hit.pin).text.strip() == "Indigo arrived."


def test_page_catalog_waits_for_publication(tmp_path, monkeypatch, application_state_dsn, record_core_dsn):
    from application_state.content import pages
    from apps.live_control_server.services import core_page_catalog as catalog

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    world, page = _committed_source(tmp_path, provisioned=True)
    from application_state.ingest.document_search_work import pending_document_search_work, watch_document_search_work
    from tests.page_fixtures import save_page
    notifications = []

    def wake(saved):
        assert saved.world_id == world.world_id
        notifications.append(tuple(pending_document_search_work(world_id=world.world_id)))

    with watch_document_search_work(wake):
        _, recap = _committed_source(tmp_path, world=world, provisioned=True, markdown="Arrival.\n\nDeparture.")
        recap = pages.update_page(recap.document_id, world_id=world.world_id, expected_revision=recap.revision,
                                  title="Arrival", recap_session=2, recap_campaign_id="river-campaign")
        save_page(tmp_path, str(recap.page.work_object_id), "Arrival.\n\nSafe passage.\n\nDeparture.")
        page = save_page(tmp_path, page.document_id, "The ferry arrived.\n\nThe gate opened.")
    assert [len(rows) for rows in notifications] == [2, 2, 2, 2]
    for rows in notifications[1:3]:
        assert any(row.recap_session == 2 and row.recap_campaign_id == "river-campaign" for row in rows)
    assert notifications[-1] == tuple(pending_document_search_work(world_id=world.world_id))
    principal = NativeGraphPrincipal(role="gm", subject="local_operator", auth_method="local_operator")

    def titles():
        return catalog.current_titles(tmp_path, world.world_id, principal, lambda w: None)

    from apps.live_control_server.services.page_search_backfill import reconcile_page_search

    def publish_pending():
        assert not reconcile_page_search(
            tmp_path, world_id=world.world_id, authorize_world=lambda _: None,
        ).pending

    pending = pending_document_search_work(world_id=world.world_id)
    assert len(pending) == 2
    assert titles() is None
    assert pending_document_search_work(world_id=world.world_id) == pending
    publish_pending()
    assert sorted(titles()) == ["Arrival", "Test Source"]

    pages.update_page(page.document_id, world_id=world.world_id, expected_revision=page.revision, title="River")
    assert titles() is None
    publish_pending()
    assert sorted(titles()) == ["Arrival", "River"]
    monkeypatch.setattr(catalog, "membership", lambda _: dict(sources=[], catalog_complete=True))
    assert titles() is None


def test_brand_new_catalog_without_head(tmp_path, monkeypatch, application_state_dsn, record_core_dsn):
    from apps.live_control_server.services.world_container_registry import create_world_container
    from apps.live_control_server.services import core_page_catalog as catalog

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    world = create_world_container(name="Empty")
    principal = NativeGraphPrincipal(role="gm", subject="local_operator", auth_method="local_operator")
    assert catalog.current_titles(tmp_path, world.world_id, principal, lambda w: None) == ()


def test_exact_current_page_ranges(tmp_path, monkeypatch, application_state_dsn, record_core_dsn):
    from application_state.content import pages
    from apps.live_control_server.integrations.dungeonmind.native_source_coverage import current_page_passages
    from apps.live_control_server.services.page_search_backfill import reconcile_page_search
    from tests.page_fixtures import save_page

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    world, page = _committed_source(tmp_path, provisioned=True, markdown="North.\n\nIndigo arrived.")
    principal = NativeGraphPrincipal(role="gm", subject="local_operator", auth_method="local_operator")

    def refresh():
        assert not reconcile_page_search(tmp_path, world_id=world.world_id, authorize_world=lambda _: None).pending
        return prepare_native_source_context(managed_world_id=world.world_id, principal=principal)

    def lookup(context):
        sources, complete = current_page_passages(context)
        assert complete
        (pair, (_, refs, size)), = sources.items()
        assert len(refs) > 1
        return pair, refs

    original = refresh()
    first, original_refs = lookup(original)
    old_source = current_page_passages(original)[0][first][0]
    pages.update_page(page.document_id, world_id=world.world_id, expected_revision=page.revision, title="Arrival")
    assert current_page_passages(original, offered_pairs={first}) == ({}, False)
    assert current_page_passages(original) == ({}, False)
    second, _ = lookup(refresh())
    assert first != second
    save_page(tmp_path, page.document_id, "South.\n\nViolet arrived.")
    current = refresh()
    third, current_refs = lookup(current)
    assert third not in (first, second) and set(current_refs).isdisjoint(original_refs)
    _committed_source(tmp_path, world=world, provisioned=True, markdown="x")
    remaining, complete = current_page_passages(current)
    assert not complete and set(remaining) == {third}
    assert remaining[third][1] == current_refs
    selected = remaining[third][0]
    assert current_page_passages(current, selected_source=selected) == (remaining, True)
    assert current_page_passages(current, selected_source=old_source) == ({}, False)
    with pytest.raises(ValueError, match="Selected source authority changed"):
        current_page_passages(original, selected_source=selected)


@pytest.mark.parametrize(("during_fact_read", "unrelated"), [(True, True), (False, True), (False, False)])
def test_connections_release_during_source_publication(
    tmp_path, monkeypatch, application_state_dsn, record_core_dsn, during_fact_read, unrelated,
):
    from unittest.mock import Mock

    from application_state.unit_of_work import unit_of_work
    from dungeonmind.infrastructure.postgres import PostgresDatabase, PostgresNativeSourceEvidenceRepository
    from apps.live_control_server.models.native_graph_explorer import (
        NativeGraphExplorerWorldRequest, NativeGraphPathsRequest,
    )
    from apps.live_control_server.services import native_graph_paths as paths
    from apps.live_control_server.services.page_search_backfill import reconcile_page_search
    from apps.live_control_server.services.world_container_registry import create_world_container

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    selected, _ = _committed_source(tmp_path, provisioned=True)
    other, _ = _committed_source(
        tmp_path, world=create_world_container(name="Separate Connections Test World"),
        provisioned=True, markdown="A separate ledger awaits indexing.",
    )
    assert selected.world_id != other.world_id
    principal = NativeGraphPrincipal(role="gm", subject="local_operator", auth_method="local_operator")

    def reconcile(world):
        assert not reconcile_page_search(
            tmp_path, world_id=world.world_id, authorize_world=lambda _: None,
        ).pending

    reconcile(selected)
    source = prepare_native_source_context(managed_world_id=selected.world_id, principal=principal)
    revision = source.access.revision_id
    with unit_of_work() as conn:
        conn.execute(
            """UPDATE workspace.world_native_binding
               SET binding_version = binding_version + 1, status = 'active',
                   validated_at = clock_timestamp(), validated_head_revision_id = %s,
                   initialization_revision_id = %s
               WHERE world_id = %s""",
            (revision, revision, selected.world_id),
        )
    bound, _ = paths.explorer._authorized_binding(selected.world_id, principal)
    pinned = paths.admission.record_name_scope(bound, principal).head
    request = NativeGraphPathsRequest(
        managed_world_id=selected.world_id, native_world_id=bound["native_world_id"],
        binding_version=bound["binding_version"], revision_id=pinned.revision_id,
    )
    control = paths.read_paths(request, principal)
    if unrelated:
        changed = other
    else:
        changed, _ = _committed_source(
            tmp_path, world=selected, provisioned=True, markdown="A new source in the selected World.",
        )

    entered = False
    attribute = "read_visible_record_facts" if during_fact_read else "_roles"
    original = getattr(paths, attribute)

    def publish_during_read(*args, **kwargs):
        nonlocal entered
        if not entered:
            entered = True
            reconcile(changed)
        return original(*args, **kwargs)

    monkeypatch.setattr(paths, "_retained", paths._LastIndex())
    monkeypatch.setattr(paths, attribute, publish_during_read)
    if unrelated:
        assert paths.read_paths(request, principal) == control
    else:
        with pytest.raises(paths.explorer.NativeGraphExplorerError, match="Refresh the graph") as error:
            paths.read_paths(request, principal)
        assert error.value.status == 409
    assert entered
    latest = paths.admission.record_name_scope(bound, principal).head
    assert latest.source_epoch > pinned.source_epoch
    assert (latest.revision_id == pinned.revision_id) is unrelated

    if unrelated:
        read = Mock(wraps=paths.read_visible_record_facts)
        monkeypatch.setattr(paths, "read_visible_record_facts", read)
        assert paths.read_paths(request, principal) == control
        sessions = paths.read_sessions(
            NativeGraphExplorerWorldRequest(managed_world_id=selected.world_id), principal,
        ).body
        assert {key: value for key, value in sessions.items() if key not in {"schema", "labels"}} == {
            key: value for key, value in control.items() if key != "schema"
        }
        read.assert_not_called()

    if unrelated and during_fact_read:
        current = prepare_native_source_context(managed_world_id=selected.world_id, principal=principal)
        item, = paths.list_admitted_native_text_sources(current.access).sources
        repository = PostgresNativeSourceEvidenceRepository(PostgresDatabase(record_core_dsn))
        repository.withdraw_native_source(
            space_id=latest.space_id, source_artifact_id=item.source_artifact.source_artifact_id,
            source_revision_id=item.source_revision.source_revision_id,
        )
        withdrawn = paths.admission.record_name_scope(bound, principal).head
        assert withdrawn.revision_id == latest.revision_id and withdrawn.source_epoch > latest.source_epoch
        assert paths.read_paths(request, principal) == control
        read.assert_called_once()


def test_conversation_recap_before_graph(tmp_path, monkeypatch, application_state_dsn, record_core_dsn):
    from application_state.agent_conversation import document_creation, document_destination
    from application_state.errors import ApplicationStateConflictError
    from application_state.unit_of_work import unit_of_work
    from apps.live_control_server.services import conversation_document, recap_ingest_context as context
    from apps.live_control_server.services.page_search_backfill import reconcile_page_search
    from tests.application_state.test_document_journal import prepare

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    world, _ = _committed_source(tmp_path, provisioned=True, markdown="Start.\n\nOther.")
    scope = world.world_id
    assert not reconcile_page_search(tmp_path, world_id=scope, authorize_world=lambda _: None).pending
    binding = context.resolve_managed_source_identity(scope)
    assert binding.provisioning_id
    context.register_recap_campaign(binding, "river-campaign")
    token, campaigns = conversation_document.list_recap_campaigns(scope)
    assert "river-campaign" in campaigns
    with pytest.raises(context.RecapIngestContextError, match="active Graph"):
        context.resolve_verified_recap_campaign(managed_world_id=scope, campaign_id="river-campaign")
    with unit_of_work() as conn:
        with pytest.raises(ApplicationStateConflictError, match="membership unavailable"):
            document_destination.locked_campaign_token(conn, scope, "other-campaign")
    with monkeypatch.context() as stale:
        from dataclasses import replace
        stale.setattr(context, "resolve_document_campaign", lambda **_: replace(
            binding, provisioning_id="provision:" + "0" * 32))
        with unit_of_work() as conn, pytest.raises(ApplicationStateConflictError, match="binding changed"):
            document_destination.locked_campaign_token(conn, scope, "river-campaign")
    target = document_creation.NewPage(world_id=scope, title="Account", document_class="recap",
        recap_campaign_id="river-campaign", recap_session=31, binding_token=token)
    creation = prepare(monkeypatch, scope, target, "First version")
    creation.commit()
    assert creation.current().metadata == target.metadata()
    edit = prepare(monkeypatch, scope, document_creation.document_id(creation.turn), "Second version", previous=creation)
    edit.commit()
    assert edit.current().markdown == "Second version"
    edit.undo()
    assert edit.current().markdown == "First version"
    assert context.resolve_managed_source_identity(scope) == binding


def test_selected_page_metadata_isolated(tmp_path, monkeypatch, application_state_dsn, record_core_dsn):
    from dataclasses import replace
    from apps.live_control_server.integrations.dungeonmind.native_source_coverage import (
        current_page_passages,
    )
    from apps.live_control_server.services.page_search_backfill import (
        reconcile_page_search,
    )

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    world, _ = _committed_source(tmp_path, provisioned=True, markdown="North.\n\nIndigo arrived.")
    _committed_source(tmp_path, world=world, provisioned=True, markdown="South.\n\nViolet arrived.")
    principal = NativeGraphPrincipal(role="gm", subject="local_operator", auth_method="local_operator")
    assert not reconcile_page_search(tmp_path, world_id=world.world_id, authorize_world=lambda _: None).pending
    prepared = prepare_native_source_context(managed_world_id=world.world_id, principal=principal)
    sources, complete = current_page_passages(prepared)
    assert complete and len(sources) == 2
    view = type(prepared.access.source_view)
    original = view.get_native_span_metadata
    snapshot = view.get_native_metadata_snapshot
    fetches = []
    requested = set()

    def track_snapshot(self, *, artifact_ids, revision_ids):
        fetches.append((set(artifact_ids), set(revision_ids)))
        return snapshot(self, artifact_ids=artifact_ids, revision_ids=revision_ids)

    monkeypatch.setattr(view, "get_native_metadata_snapshot", track_snapshot)

    def track(self, keys):
        requested.update(key[:2] for key in keys)
        return original(self, keys)

    monkeypatch.setattr(view, "get_native_span_metadata", track)
    for pair, source in sources.items():
        requested.clear()
        assert current_page_passages(prepared, selected_source=source[0]) == ({pair: source}, True)
        assert requested == {pair}
        assert fetches.pop() == ({pair[0]}, {pair[1]})
        assert current_page_passages(prepared, offered_pairs={pair}) == ({pair: source}, False)
        assert fetches.pop() == ({pair[0]}, {pair[1]})
        # A caller cannot make a partial proof appear complete by omitting references.
        partial = replace(source[0], evidence_ref_ids=source[0].evidence_ref_ids[:-1])
        assert current_page_passages(prepared, selected_source=partial) == ({}, False)
        assert fetches.pop() == ({pair[0]}, {pair[1]})

    assert current_page_passages(prepared, offered_pairs=set()) == ({}, False)
    assert fetches.pop() == (set(), set())
    assert current_page_passages(prepared) == (sources, True)
    assert fetches == [({pair[0] for pair in sources}, {pair[1] for pair in sources})]


def test_page_offers_revalidate_only_page_revisions(tmp_path, monkeypatch, application_state_dsn, record_core_dsn):
    from dataclasses import replace
    from types import SimpleNamespace

    import psycopg
    from dungeonmind.domain.errors import PersistenceUnavailableError
    from application_state.content import pages
    from application_state.agent_conversation.jev_retrieval_contract import (
        DIRECT_PAGE_PASSAGE_KIND, DIRECT_RECAP_PASSAGE_KIND,
    )
    from apps.live_control_server.integrations.dungeonmind import native_source_coverage as coverage
    from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation
    from apps.live_control_server.services.page_search_backfill import reconcile_page_search

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    world, page = _committed_source(tmp_path, provisioned=True, markdown="North.\n\nIndigo arrived.")
    _, recap = _committed_source(tmp_path, world=world, provisioned=True, markdown="South.\n\nViolet arrived.")
    pages.update_page(recap.document_id, world_id=world.world_id, expected_revision=recap.revision,
                      recap_session=31, recap_campaign_id="river-campaign")
    assert not reconcile_page_search(tmp_path, world_id=world.world_id, authorize_world=lambda _: None).pending
    principal = NativeGraphPrincipal(role="gm", subject="local_operator", auth_method="local_operator")
    context = prepare_native_source_context(managed_world_id=world.world_id, principal=principal)
    adapter = SimpleNamespace(fence=None, native_source_authority=context.authority,
                              native_corpus_context=context, request=SimpleNamespace(message="Find Indigo"))
    view = type(context.access.source_view)
    snapshot = view.get_native_metadata_snapshot
    fetches = []

    def track(self, *, artifact_ids, revision_ids):
        fetches.append(set(revision_ids))
        return snapshot(self, artifact_ids=artifact_ids, revision_ids=revision_ids)

    connect = psycopg.connect
    connections = []

    def count_core_connections(conninfo="", **options):
        connection = connect(conninfo, **options)
        if conninfo == record_core_dsn:
            connections.append(connection)
        return connection

    monkeypatch.setattr(view, "get_native_metadata_snapshot", track)
    monkeypatch.setattr(psycopg, "connect", count_core_connections)
    complete_offers = NativeBodyNavigation(adapter).offered()
    kinds = {choice.kind for choice in complete_offers}
    assert {DIRECT_PAGE_PASSAGE_KIND, DIRECT_RECAP_PASSAGE_KIND} <= kinds
    assert len(connections) == 2 and all(connection.closed for connection in connections)
    page_id, = [item.source_revision.source_revision_id for item in context.admitted_source_metadata
                if item.origin.object_id == page.document_id]
    assert len(fetches) == 1 and len(fetches[0]) == 2

    fresh = prepare_native_source_context(managed_world_id=world.world_id, principal=principal)
    original_catalog = coverage._catalog

    def incomplete(access, *, pairs=None):
        catalog = original_catalog(access, pairs=pairs)
        return replace(catalog, complete=False) if pairs is None else catalog

    with monkeypatch.context() as partial:
        partial.setattr(coverage, "_catalog", incomplete)
        offers = NativeBodyNavigation(SimpleNamespace(**(vars(adapter) | {
            "native_corpus_context": fresh, "native_source_authority": fresh.authority,
        }))).offered()
        assert offers == complete_offers
        assert fetches[1:] == [fetches[0], {page_id}]

    pages.update_page(page.document_id, world_id=world.world_id, expected_revision=page.revision, title="Moved")
    kinds = {choice.kind for choice in NativeBodyNavigation(adapter).offered()}
    assert DIRECT_PAGE_PASSAGE_KIND not in kinds and DIRECT_RECAP_PASSAGE_KIND in kinds
    assert fetches[1:] == [fetches[0], {page_id}, {page_id}]

    def unavailable(_repo):
        raise PersistenceUnavailableError("optional offer connection unavailable")

    monkeypatch.setattr(type(context.repository), "reuse_native_source_read_connection", unavailable)
    recovered = {choice.kind for choice in NativeBodyNavigation(adapter).offered()}
    assert recovered == kinds


def test_direct_page_cannot_use_whole_body_group(tmp_path, monkeypatch, application_state_dsn, record_core_dsn):
    from contextlib import ExitStack
    from application_state.content import pages
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as reader
    from apps.live_control_server.services.page_search_backfill import reconcile_page_search

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    world, page = _committed_source(tmp_path, provisioned=True, markdown="North.\n\nIndigo arrived.")
    _committed_source(tmp_path, world=world, provisioned=True, markdown="South.\n\nViolet arrived.")
    principal = NativeGraphPrincipal(role="gm", subject="local_operator", auth_method="local_operator")
    assert not reconcile_page_search(tmp_path, world_id=world.world_id, authorize_world=lambda _: None).pending
    context = prepare_native_source_context(managed_world_id=world.world_id, principal=principal)

    def forbidden(*args, **kwargs):
        pytest.fail("Whole Page acquisition")

    monkeypatch.setattr(reader, "open_native_corpus_member", forbidden)
    monkeypatch.setattr(reader, "open_admitted_native_text_batch", forbidden)
    from types import SimpleNamespace
    from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation
    from application_state.agent_conversation.jev_retrieval_contract import DIRECT_PAGE_PASSAGE_KIND

    def navigation():
        adapter = SimpleNamespace(fence=None, native_source_authority=context.authority,
            native_corpus_context=context, request=SimpleNamespace(message="Find Indigo"))
        return NativeBodyNavigation(adapter)

    choices = navigation().offered()
    assert len([row for row in choices if row.kind == DIRECT_PAGE_PASSAGE_KIND]) == 2
    assert all("full document" not in row.label.lower() for row in choices)

    budget = reader.NativeRecapTransferBudget(lambda: context.access)
    with ExitStack() as scope:
        batch = reader.DirectNativeSourceBatch(context, context.authority, scope, reserve_transfer=budget,
                                               transfer_budget=budget)
        keys = tuple(context.direct_source_index)
        assert len(keys) == 2 and all(batch.group_kind(key) is None for key in keys)
        assert batch.read_worldbuilding_group(keys) is None
        key, = [key for key, item in context.direct_source_index.items() if item.origin.object_id == page.document_id]
        from application_state.agent_conversation.native_corpus import native_direct_source_handle
        legacy = native_direct_source_handle(context.authority, *key)
        marked = native_direct_source_handle(context.authority, *key, passage_only=True)
        selected = SimpleNamespace(selected_handles=(legacy,))
        eligible = {row.handle for row in choices}
        assert marked in eligible and legacy not in eligible
        assert not navigation().legacy_passage_sources(selected, eligible=set())
        recovered = navigation().legacy_passage_sources(selected, eligible=eligible)
        assert recovered[legacy][:2] == (key[:2], key[2])

        def lookup(text):
            return batch.read(source_artifact_id=key[0], source_revision_id=key[1],
                              content_sha256=key[2], user_text=text)
        assert lookup("Violet") is None
        catalog, excerpt = lookup("Indigo")
        assert excerpt.text == "Indigo arrived." and budget.covers_pin(catalog.span_pin)
        pages.update_page(page.document_id, world_id=world.world_id, expected_revision=page.revision, title="Moved")
        assert lookup("Indigo") is None
        assert not navigation().legacy_passage_sources(selected, eligible=eligible)
        assert len([row for row in navigation().offered() if row.kind == DIRECT_PAGE_PASSAGE_KIND]) == 1



def test_direct_page_context_only_fills_a_confirmed_no_match(
    tmp_path, monkeypatch, application_state_dsn, record_core_dsn,
):
    from contextlib import ExitStack
    from dataclasses import replace
    from application_state.agent_conversation.hybrid_action import EvidenceTarget
    from application_state.content import pages
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as reader
    from apps.live_control_server.services.page_search_backfill import reconcile_page_search

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    world, page = _committed_source(tmp_path, provisioned=True, markdown=(
        "Indigo heard the bell at dusk.\n\nViolet crossed the river at dawn.\n\nNo other reports."
    ))
    assert not reconcile_page_search(tmp_path, world_id=world.world_id, authorize_world=lambda _: None).pending
    principal = NativeGraphPrincipal(role="gm", subject="local_operator", auth_method="local_operator")
    context = prepare_native_source_context(managed_world_id=world.world_id, principal=principal)
    key, = context.direct_source_index
    target = EvidenceTarget(document_title="Test Source", subject="Indigo", question="When did Indigo hear the bell?")
    followup = "When was that? Cite the passage."
    original_search = reader.search_admitted_native_spans
    calls = []

    def search(access, refs, terms, **params):
        calls.append(terms)
        return original_search(access, refs, terms, **params)

    monkeypatch.setattr(reader, "search_admitted_native_spans", search)

    def read(text, page_target):
        budget = reader.NativeRecapTransferBudget(lambda: context.access)
        with ExitStack() as scope:
            batch = reader.DirectNativeSourceBatch(context, context.authority, scope, reserve_transfer=budget,
                                                   page_target=page_target)
            return batch.read(source_artifact_id=key[0], source_revision_id=key[1], content_sha256=key[2],
                              user_text=text)

    assert read(followup, None) is None
    original_terms = list(calls)
    assert original_terms and not any("indigo" in group for group in original_terms)
    calls.clear()
    catalog, excerpt = read(followup, target)
    assert excerpt.text.strip() == "Indigo heard the bell at dusk."
    assert catalog.source.revision.content_sha256 == key[2]
    assert calls[:len(original_terms)] == original_terms
    assert any("indigo" in group for group in calls[len(original_terms):])
    assert reader.reopen_published_recap_passage(
        context, authority=context.authority, catalog=catalog, principal=principal,
    ) == excerpt.text

    calls.clear()
    _, literal = read("Where did Violet cross the river?", target)
    assert literal.text.strip() == "Violet crossed the river at dawn."
    assert calls and not any("indigo" in group for group in calls)
    calls.clear()
    assert read(followup, target.model_copy(update={"document_title": "Another Page"})) is None
    assert calls == original_terms

    for incomplete_result in ({"complete": False}, {"scanned_spans": 0}):
        with monkeypatch.context() as incomplete:
            incomplete.setattr(reader, "search_admitted_native_spans",
                                lambda *args, **kwargs: replace(search(*args, **kwargs), **incomplete_result))
            calls.clear()
            assert read(followup, target) is None
            assert calls == original_terms

    pages.update_page(page.document_id, world_id=world.world_id, expected_revision=page.revision, title="Moved")
    calls.clear()
    assert read(followup, target) is None
    assert not calls


def test_searches_last_saved_passage_without_whole_page(tmp_path, monkeypatch, application_state_dsn, record_core_dsn):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as reader
    from apps.live_control_server.services.page_search_backfill import reconcile_page_search

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    world, page = _committed_source(tmp_path, provisioned=True, markdown="North.\n\nIndigo arrived.")
    principal = NativeGraphPrincipal(role="gm", subject="local_operator", auth_method="local_operator")

    def forbidden(*args, **kwargs):
        pytest.fail("Opened whole Page during factual discovery")

    monkeypatch.setattr(reader, "open_admitted_native_text_batch", forbidden)
    monkeypatch.setattr(reader, "open_admitted_native_text", forbidden)

    def lookup(query, *, catalog_enabled=True, graph_first=False):
        assert not reconcile_page_search(tmp_path, world_id=world.world_id, authorize_world=lambda _: None).pending
        context = prepare_native_source_context(managed_world_id=world.world_id, principal=principal)
        assert context.record_catalog
        if not catalog_enabled:
            from dataclasses import replace
            context = replace(context, record_catalog=False)
        budget = reader.NativeRecapTransferBudget(lambda: context.access)
        if graph_first:
            from contextlib import nullcontext
            from apps.live_control_server.integrations.dungeonmind.native_source_coverage import current_page_passages
            from apps.live_control_server.services.native_graph_reads import _bounded_assertion_passages

            (_, refs, _), = current_page_passages(context)[0].values()
            ref = refs[-1]
            prior = _bounded_assertion_passages(context.access, (ref,), nullcontext, reserve_transfer=budget)
            assert prior[ref].text == "Indigo arrived."
            assert not budget.allows_pin(prior[ref].pin)
            # A full shortlist must retain the strong match even when a narrower
            # adjacent range would fit the unused transfer allowance.
            from types import SimpleNamespace
            pin = prior[ref].pin
            sibling = SimpleNamespace(source_artifact_id=pin.source_artifact_id,
                source_revision_id=pin.source_revision_id, content_sha256=pin.content_sha256,
                evidence_ref_id="neighbor", start_byte=pin.start_byte - 1, end_byte=pin.start_byte)
            assert budget.allows_pin(sibling)
            assert budget.refill_shortlist((pin,), (sibling,)) == (pin,)
            monkeypatch.setattr(budget, "_reserve", forbidden)
            from contextlib import ExitStack
            with ExitStack() as stack:
                batch = reader.DirectNativeSourceBatch(context, context.authority, stack,
                    reserve_transfer=budget, transfer_budget=budget)
                _, selected = batch.read(source_artifact_id=pin.source_artifact_id,
                    source_revision_id=pin.source_revision_id, content_sha256=pin.content_sha256,
                    user_text=query)
                assert selected.text == prior[ref].text
        result = reader.capture_native_sources(managed_world_id=world.world_id, principal=principal,
                                               prepared=context, user_text=query, reserve_transfer=budget)
        assert not result.bodies
        if not catalog_enabled:
            assert result.published_recaps_incomplete
        for catalog, excerpt in result.published_recaps:
            assert reader.reopen_published_recap_passage(context, authority=context.authority,
                catalog=catalog, principal=principal) == excerpt.text
        return [excerpt.text for _, excerpt in result.published_recaps]

    assert lookup("Indigo") == ["Indigo arrived."]
    assert lookup("Indigo", graph_first=True) == ["Indigo arrived."]
    assert lookup("Absent") == []
    assert lookup("Indigo", catalog_enabled=False) == []


@pytest.mark.parametrize("recap", [False, True])
def test_search_tracks_conversation_edit_and_undo(tmp_path, monkeypatch, application_state_dsn, record_core_dsn, recap):
    from application_state.content import pages
    from uuid import UUID
    from application_state.ingest.document_search_work import pending_document_search_work
    from application_state.world_catalog import service as world_catalog
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as reader
    from apps.live_control_server.services.page_search_backfill import reconcile_page_search
    from tests.application_state.test_document_journal import prepare

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    before = "Unrelated note.\n\nIndigo arrived."
    after = "Unrelated note.\n\nViolet arrived."
    world, page = _committed_source(tmp_path, provisioned=True, markdown=before)
    if recap:
        pages.update_page(page.document_id, world_id=world.world_id, expected_revision=page.revision,
                          recap_session=31, recap_campaign_id="river-campaign")
    principal = NativeGraphPrincipal(role="gm", subject="local_operator", auth_method="local_operator")

    def forbidden(*args, **kwargs):
        pytest.fail("Whole document opened during passage lookup")

    monkeypatch.setattr(reader, "open_admitted_native_text_batch", forbidden)
    monkeypatch.setattr(reader, "open_admitted_native_text", forbidden)

    def check(expected, absent):
        pending, = pending_document_search_work()
        assert str(pending.source_id) == page.document_id
        wid = world.world_id
        reads = []
        read_binding = world_catalog._read_world_binding

        def observe_binding(conn, *args, **kwargs):
            reads.append(conn)
            return read_binding(conn, *args, **kwargs)

        with monkeypatch.context() as check_reads:
            check_reads.setattr(world_catalog, "_read_world_binding", observe_binding)
            progress = reconcile_page_search(tmp_path, world_id=wid, authorize_world=lambda _: None)
        assert progress.acknowledged == 1 and not progress.pending
        assert len(reads) > 1
        assert all(conn is reads[0] for conn in reads)
        assert reads[0].closed
        assert not pending_document_search_work()
        context = prepare_native_source_context(managed_world_id=world.world_id, principal=principal)

        def find(term):
            result = reader.capture_native_sources(managed_world_id=world.world_id, principal=principal,
                                                   prepared=context, user_text=term)
            assert not result.bodies
            return result.published_recaps

        assert not find(absent)
        (catalog, excerpt), = find(expected)
        assert excerpt.text == expected + " arrived."
        assert reader.reopen_published_recap_passage(context, authority=context.authority,
            catalog=catalog, principal=principal) == excerpt.text
        assert not pending_document_search_work()
        return context, catalog

    def check_stale(snapshot, query):
        context, catalog = snapshot
        assert reader.reopen_published_recap_passages(context, authority=context.authority,
            catalogs=(catalog,), principal=principal) == (None,)
        result = reader.capture_native_sources(managed_world_id=world.world_id, principal=principal,
                                               prepared=context, user_text=query)
        assert not result.bodies and not result.published_recaps
        assert result.published_recaps_incomplete

    original = check("Indigo", "Violet")
    if recap:
        from apps.live_control_server.services import recap_ingest_context as context
        binding = context.resolve_managed_source_identity(world.world_id)
        context.register_recap_campaign(binding, "river-campaign")
    edit = prepare(monkeypatch, world.world_id, UUID(page.document_id), after)
    edit.commit()
    assert edit.current().markdown == after
    check_stale(original, "Indigo")
    changed = check("Violet", "Indigo")
    edit.undo()
    assert edit.current().markdown == before
    check_stale(changed, "Violet")
    check("Indigo", "Violet")


@pytest.mark.parametrize(("surface", "recap", "lexical", "memory"), [
    *((surface, recap, lexical, False) for lexical in (True, False) for surface, recap in (
        ("workspace", False), ("plan", False), ("play", False), ("build", False), ("workspace", True))),
    pytest.param("workspace", True, True, True, id="memory"),
])
def test_world_question_reads_core_page(lexical, surface, recap, memory, tmp_path, monkeypatch,
                                        application_state_dsn, record_core_dsn, request):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as reader
    from application_state.ingest.document_search_work import pending_document_search_work
    from apps.live_control_server.services import build_related_pages, page_search_backfill
    from tests.test_plan_jev_harness import _world_discussion

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    if memory:
        import httpx
        from apps.live_control_server.services import flash_transport
        from tests.test_typed_remember import stream
        monkeypatch.setenv("DMB_REMEMBER_FLASH", "1")
        monkeypatch.setenv("OPENROUTER_API_KEY", "synthetic")
        decide = flash_transport.decide

        async def isolated(controller, action, *, live_transport):
            return await decide(controller, action, live_transport=True)

        async def arguments(self, req):
            assert req.url.host == "openrouter.ai" and b"recap_memory" in req.content
            selection = dict(action="read_source", document_title="", subject="Éphanna",
                question="What did Éphanna hear?", recap_memory=dict(
                    campaign_id="river-campaign", boundary="before", session=32))
            return httpx.Response(200, request=req, headers={"content-type": "text/event-stream"},
                                  text=stream(selection))

        monkeypatch.setattr(flash_transport, "decide", isolated)
        monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", arguments)
    passage = "Éphanna heard the guard."
    world, page = _committed_source(tmp_path, provisioned=True,
        markdown=passage + "\n\nThe bell is cracked.")
    if recap:
        from application_state.content import pages
        pages.update_page(page.document_id, world_id=world.world_id, expected_revision=page.revision,
                          recap_session=31, recap_campaign_id="river-campaign")

    def forbidden(*args, **kwargs):
        pytest.fail("World read bypassed Core passages")

    def authorize(world_id):
        assert world_id == world.world_id

    assert not page_search_backfill.reconcile_page_search(
        tmp_path, world_id=world.world_id, authorize_world=authorize,
    ).pending
    if lexical:
        _committed_source(tmp_path, world=world, provisioned=True,
                          markdown="The bell is cracked.\n\nNo witnesses.")
    else:
        _committed_source(tmp_path, world=world, provisioned=True, markdown="A new note awaits indexing.")
    pending, = pending_document_search_work(world_id=world.world_id)
    monkeypatch.setattr(page_search_backfill, "_sweep", forbidden)
    monkeypatch.setattr(build_related_pages, "discover", forbidden)
    monkeypatch.setattr(reader, "open_admitted_native_text_batch", forbidden)
    monkeypatch.setattr(reader, "open_admitted_native_text", forbidden)
    turn = _world_discussion(application_state_dsn, monkeypatch, tmp_path, surface, "source", request,
                      core_world=world.world_id, lexical=lexical,
                      message_override="Before session 32 in river-campaign, what did Éphanna hear?" if memory else "What did Éphanna hear?", recap=recap, memory=memory,
                      review_move="clarify" if surface == "workspace" and not memory else None)
    assert pending_document_search_work(world_id=world.world_id) == [pending]

    from apps.live_control_server.services.agent_native_source_sections import open_native_body_excerpt

    principal = NativeGraphPrincipal(role="gm", subject="local_operator", auth_method="local_operator")
    citation, = turn.completion.native_body_citations
    opened = open_native_body_excerpt(world_id=world.world_id, turn_id=turn.turn_id,
                                      citation_index=0, principal=principal)
    assert opened.content.strip() == passage
    assert opened.citation.excerpt_sha256 == citation.excerpt_sha256
    assert sha256(opened.content.encode()).hexdigest() == citation.excerpt_sha256


@pytest.mark.parametrize("records", [False, True])
def test_nonregistry_search_reopens_only_matched_support(
    tmp_path, monkeypatch, application_state_dsn, native_core_dsn, records,
):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as reader
    from tests.test_native_plan_statements import bound
    from tests.test_source_statements import BODY, GM, convert_statement_lane, make_lane, service

    monkeypatch.setattr(config, 'world_graph_authority_database_url', lambda: native_core_dsn)
    repo = service.native.repository()
    lane = make_lane(tmp_path, monkeypatch, repo=repo, narrow=True, historical_page_writer=False)
    if records:
        convert_statement_lane(lane)
    world = lane.world.world_id
    identity = bound(lane)
    identity.provisioning_id = "provisioned:source"
    context = prepare_native_source_context(managed_world_id=world, principal=GM, repository=lane.repo,
                                           resolve_identity=lambda _: identity)
    assert context.record_catalog is records

    def forbidden(*args, **kwargs):
        pytest.fail("Ordinary discovery opened whole non-registry text")

    monkeypatch.setattr(reader, "open_admitted_native_text_batch", forbidden)
    monkeypatch.setattr(reader, "open_admitted_native_text", forbidden)
    opened = []
    original = reader.open_admitted_native_evidence_spans

    def open_spans(access, refs, **kwargs):
        opened.extend(refs)
        return original(access, refs, **kwargs)

    monkeypatch.setattr(reader, "open_admitted_native_evidence_spans", open_spans)
    for query in (None, "episode", "fled"):
        capture = reader.capture_native_sources(managed_world_id=world, principal=GM, prepared=context,
                                                user_text=query)
        assert not capture.bodies and not capture.members
        if query != "fled":
            assert not capture.published_recaps and not opened
            continue
        assert capture.published_recaps_incomplete
        (catalog, excerpt), = capture.published_recaps
        assert opened == [lane.selection.evidence_ref_id]
        assert excerpt.text == BODY.splitlines(keepends=True)[0]
        assert catalog.source.session_scope == "unestablished"
        assert reader.reopen_published_recap_passage(context, authority=context.authority, catalog=catalog,
                                                    principal=GM) == excerpt.text

    from contextlib import ExitStack

    (key,) = context.direct_source_index
    with ExitStack() as stack:
        budget = reader.NativeRecapTransferBudget(lambda: context.access)
        batch = reader.DirectNativeSourceBatch(context, context.authority, stack,
            reserve_transfer=budget, transfer_budget=budget)
        options = dict(source_artifact_id=key[0], source_revision_id=key[1], content_sha256=key[2])
        assert batch.read(**options, user_text="episode") is None
        assert len(opened) == 1
        selected, evidence = batch.read(**options, user_text="fled")
        assert evidence.text == excerpt.text and selected.source.session_scope == "unestablished"
        assert opened == [lane.selection.evidence_ref_id] * 2


@pytest.mark.parametrize("recap", [False, True])
@pytest.mark.parametrize("compare,attach,explicit", [
    (False, False, False), (True, False, False), (False, True, False), (False, False, True),
])
def test_world_open_build_page_uses_only_pinned_core_passages(
        tmp_path, monkeypatch, application_state_dsn, record_core_dsn, request, recap, compare, attach, explicit):
    from application_state.content import pages
    from apps.live_control_server.services import discussion_origin_read
    from apps.live_control_server.services.agent_native_source_sections import open_native_body_excerpt
    from tests.test_plan_jev_harness import _world_discussion

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    passage = ("Éphanna heard the [guard](/build?documentId=22222222-2222-4222-8222-222222222222)."
               if compare else "Éphanna heard the guard.")
    world, page = _committed_source(tmp_path, provisioned=True, markdown=passage + "\n\nThe bell is cracked.")
    if recap:
        pages.update_page(page.document_id, world_id=world.world_id, expected_revision=page.revision,
                          recap_session=31, recap_campaign_id="river-campaign")
    _, other = _committed_source(tmp_path, world=world, provisioned=True, markdown="Éphanna heard the bell.\n\nSecond Page.")
    replay_checks = []
    if compare:
        import json
        from application_state.agent_conversation import native_writer
        verify = native_writer._verify_bound_input_records

        def check_replay(receipt, execution, authorization, raw, **kwargs):
            result = verify(receipt, execution, authorization, raw, **kwargs)
            if not replay_checks and "current_build_page" in raw:
                body = json.loads(raw)
                message, = [m for m in body["input"] if "current_build_page" in m["content"]]
                frame = json.loads(message["content"])
                row, = [e for e in frame["native_body_evidence"]["excerpts"] if e.get("current_build_page")]
                assert row["text"].strip() == "Éphanna heard the guard."
                from application_state.agent_conversation.native_evidence_view import semantic_frame
                prefix = execution.model_copy(update={"events": execution.events[:authorization.sequence]})
                host = native_writer._model_frame_from_validated_prefix(receipt, prefix)
                original = semantic_frame(host)
                pinned, = [e for e in original["native_body_evidence"]["excerpts"] if e.get("current_build_page")]
                assert pinned["text"].strip() == passage
                assert native_writer.expected_provider_evidence(host, original, prefix, retained=True) == original
                with pytest.raises(ValueError, match="Comparison evidence"):
                    native_writer.expected_provider_evidence(host, original, prefix, retained=False)
                del row["current_build_page"]
                message["content"] = json.dumps(frame, ensure_ascii=False, separators=(",", ":"))
                with pytest.raises(ValueError, match="Comparison evidence"):
                    verify(receipt, execution, authorization, json.dumps(body),
                           **dict(kwargs, retained_build_proof=True))
                replay_checks.append(True)
            return result

        monkeypatch.setattr(native_writer, "_verify_bound_input_records", check_replay)
    attached = None
    if attach:
        from apps.live_control_server.services import native_authored_references
        other_saved = native.get_committed_page_snapshot(tmp_path, other.document_id)
        native.admit_native_world_source(tmp_path, other.document_id, expected_revision=other_saved.loaded_revision,
            expected_body_sha256=other_saved.content_sha256, expected_campaign_id=world.world_id)
        ctx = prepare_native_source_context(managed_world_id=world.world_id,
            principal=NativeGraphPrincipal(role="gm", subject="local_operator", auth_method="local_operator"))
        item, = ctx.admitted_source_metadata
        attached = dict(schema="dmb_authored_references_v2", references=[dict(
            schema="dmb_authored_source_reference_v1", managed_world_id=world.world_id,
            native_world_id=ctx.authority.native_world_id, binding_version=ctx.authority.binding_version,
            knowledge_revision=ctx.authority.revision_id, source_artifact_id=item.source_artifact.source_artifact_id,
            source_revision_id=item.source_revision.source_revision_id, evidence_ref_id=item.evidence_ref_ids[0],
            content_sha256=other_saved.content_sha256, selection_kind="full_document", section_id=None, label="Other")])
        monkeypatch.setattr(native_authored_references, "acquire", lambda *_: pytest.fail("Out-of-scope read"))

    from apps.live_control_server.services.page_search_backfill import reconcile_page_search

    assert not reconcile_page_search(tmp_path, world_id=world.world_id, authorize_world=lambda _: None).pending
    current = pages.committed_page(page.document_id, world_id=world.world_id)
    origin = dict(work=dict(kind="build", object_id=page.document_id,
        expected_revision=current.page.object_revision, expected_content_sha256=current.revision.content_sha256))
    monkeypatch.setattr(discussion_origin_read, "saved_context", lambda *_: pytest.fail("Direct App text read"))
    from application_state.agent_conversation import native_retrieval
    verify_read = native_retrieval.verify_selection
    checked = []

    def check_read(turn, event, *args, **kwargs):
        if getattr(event, "selected_read", None) == "read_saved_work_and_source":
            swapped = event.model_copy(update={"selected_read": "read_source"})
            with pytest.raises(ValueError, match="Writer read differs"):
                verify_read(turn, swapped, *args, **kwargs)
            checked.append(True)
        return verify_read(turn, event, *args, **kwargs)

    if compare:
        monkeypatch.setattr(native_retrieval, "verify_selection", check_read)
    turn = _world_discussion(application_state_dsn, monkeypatch, tmp_path, "build", "source", request,
        core_world=world.world_id, lexical=not compare, attached=attached,
        message_override=("Compare what Éphanna heard on this page and the other page."
                          if compare else "What did Éphanna hear on this page?"),
        writer_limitations=("partial_retrieval",) if explicit else (),
        recap=recap, saved_origin=origin, read_choice="read_saved_work_and_source" if compare else "read_saved_work")
    if compare:
        assert checked
    selected, = [e for e in turn.graph_context_execution.events if getattr(e, "core_focus", None)]
    notices = [s.code for s in turn.completion.answer_segments if s.kind == "limitation"]
    assert ("partial_retrieval" in notices) == (compare or explicit)
    if not compare:
        from application_state.agent_conversation.native_completion import _complete_page_reads
        from application_state.agent_conversation.native_corpus import NativeBodyReadObservedV1
        from uuid import uuid4

        execution = turn.graph_context_execution
        cites = turn.completion.native_body_citations
        assert _complete_page_reads(execution, cites)
        prior = cites[0].model_copy(update={"read_event_id": uuid4()})
        assert not _complete_page_reads(execution, [*cites, prior])
        read = next(e for e in execution.events if isinstance(e, NativeBodyReadObservedV1))
        failed = read.model_copy(update={"event_id": uuid4(), "excerpt": None})
        mixed = execution.model_copy(update={"events": [*execution.events, failed]})
        assert not _complete_page_reads(mixed, cites)
    assert bool(replay_checks) == compare
    assert selected.core_focus == ("comparison" if compare else "page") and selected.saved_origin is None
    citation, = turn.completion.native_body_citations
    opened = open_native_body_excerpt(world_id=world.world_id, turn_id=turn.turn_id, citation_index=0,
        principal=NativeGraphPrincipal(role="gm", subject="local_operator", auth_method="local_operator"))
    assert opened.content.strip() == passage
    assert sha256(opened.content.encode()).hexdigest() == citation.excerpt_sha256


@pytest.mark.parametrize("disconnect", [False, True], ids=["reuse", "open-failure"])
def test_direct_record_checks_observe_new_publication(
    tmp_path, monkeypatch, application_state_dsn, record_core_dsn, disconnect,
):
    from contextlib import ExitStack, contextmanager
    from dungeonmind.domain.errors import PersistenceUnavailableError
    from psycopg.pq import TransactionStatus
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import DirectNativeSourceBatch
    from apps.live_control_server.services.page_search_backfill import reconcile_page_search

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    world, _ = _committed_source(tmp_path, provisioned=True, markdown="An indexed page.")
    principal = NativeGraphPrincipal(role="gm", subject="local_operator", auth_method="local_operator")

    def publish():
        result = reconcile_page_search(tmp_path, world_id=world.world_id, authorize_world=lambda _: None)
        assert result.acknowledged == 1 and not result.pending

    publish()
    context = prepare_native_source_context(managed_world_id=world.world_id, principal=principal)
    assert context.record_catalog
    epoch = context.authority.acquisition_epoch
    database = context.repository.record_database
    snapshot = database._retained_record_snapshot
    checks = []

    @contextmanager
    def observe():
        with snapshot() as connection:
            checks.append(connection)
            yield connection

    monkeypatch.setattr(database, "_retained_record_snapshot", observe)
    attempts = []
    if disconnect:
        reuse = database.reuse_record_read_connection

        @contextmanager
        def interrupt_open():
            attempts.append(True)
            if len(attempts) == 1:
                raise PersistenceUnavailableError("record connection unavailable")
            with reuse():
                yield

        monkeypatch.setattr(database, "reuse_record_read_connection", interrupt_open)

    with ExitStack() as scope:
        batch = DirectNativeSourceBatch(context, context.authority, scope)
        for _ in range(2):
            assert batch.group_is_current(epoch)
            if disconnect:
                assert checks[-1].closed
            else:
                assert checks[-1].info.transaction_status == TransactionStatus.IDLE
        assert len(checks) == 2
        if disconnect:
            assert attempts == [True] and checks[0] is not checks[1]
        else:
            assert checks[0] is checks[1]
        _committed_source(tmp_path, world=world, provisioned=True, markdown="A newly saved page.")
        publish()
        assert not batch.group_is_current(epoch)
    assert checks[0].closed


def test_background_publication_fences_an_existing_read(
    tmp_path, monkeypatch, application_state_dsn, record_core_dsn,
):
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import check_record_source_release
    from apps.live_control_server.services.page_search_backfill import reconcile_page_search

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    world, _ = _committed_source(tmp_path, provisioned=True, markdown="The first page is indexed.")
    principal = NativeGraphPrincipal(role="gm", subject="local_operator", auth_method="local_operator")

    def publish_pending():
        result = reconcile_page_search(tmp_path, world_id=world.world_id, authorize_world=lambda _: None)
        assert result.acknowledged == 1 and not result.pending

    publish_pending()
    prior = prepare_native_source_context(managed_world_id=world.world_id, principal=principal)
    check_record_source_release(prior)

    _committed_source(tmp_path, world=world, provisioned=True, markdown="An unrelated page is saved.")
    publish_pending()
    with pytest.raises(ValueError, match="Selected source authority changed"):
        check_record_source_release(prior)

    current = prepare_native_source_context(managed_world_id=world.world_id, principal=principal)
    assert current.authority.acquisition_epoch > prior.authority.acquisition_epoch
    check_record_source_release(current)


def test_search_metadata_borrows_transport_only(tmp_path, monkeypatch, application_state_dsn, record_core_dsn):
    from psycopg.pq import TransactionStatus
    from application_state.content import pages
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as reader
    from apps.live_control_server.services.page_search_backfill import reconcile_page_search

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    world, page = _committed_source(tmp_path, provisioned=True, markdown="North.\n\nIndigo arrived.")
    assert not reconcile_page_search(tmp_path, world_id=world.world_id, authorize_world=lambda _: None).pending
    scope = dict(managed_world_id=world.world_id,
                 principal=NativeGraphPrincipal(role="gm", subject="local_operator", auth_method="local_operator"))
    context = prepare_native_source_context(**scope)
    assert context.record_catalog and context.source_presentation
    database = context.access.source_view._database
    connect = database.connect
    opened = []

    def observe():
        conn = connect()
        opened.append(conn)
        return conn

    monkeypatch.setattr(database, "connect", observe)
    with context.repository.reuse_native_source_read_connection(), context.repository.record_database.reuse_record_read_connection():
        assert len(opened) == 2
        for expected in (["Indigo arrived."], []):
            result = reader.capture_native_sources(**scope, prepared=context, user_text="Indigo")
            assert [excerpt.text for _, excerpt in result.published_recaps] == expected
            assert len(opened) == 2
            assert all(conn.info.transaction_status == TransactionStatus.IDLE for conn in opened)
            if expected:
                pages.update_page(page.document_id, world_id=world.world_id,
                                  expected_revision=page.revision, status="discarded")
    assert all(conn.closed for conn in opened)
    assert not reader.capture_native_sources(**scope, prepared=context, user_text="Indigo").published_recaps


def test_search_drops_removed_page_even_with_open_context(tmp_path, monkeypatch, application_state_dsn, record_core_dsn):
    from uuid import UUID

    from application_state.content import pages
    from application_state.content.deletion import document_deletion
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as reader
    from apps.live_control_server.services.page_search_backfill import reconcile_page_search

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    world, page = _committed_source(tmp_path, provisioned=True, markdown="North.\n\nIndigo arrived.")
    scope = dict(managed_world_id=world.world_id,
                 principal=NativeGraphPrincipal(role="gm", subject="local_operator", auth_method="local_operator"))

    def refresh():
        assert not reconcile_page_search(tmp_path, world_id=world.world_id, authorize_world=lambda _: None).pending
        return prepare_native_source_context(**scope)

    def search(context):
        result = reader.capture_native_sources(**scope, prepared=context, user_text="Indigo")
        assert not result.bodies
        return [excerpt.text for _, excerpt in result.published_recaps]

    original = refresh()
    assert search(original) == ["Indigo arrived."]
    hidden = pages.update_page(page.document_id, world_id=world.world_id,
                               expected_revision=page.revision, status="discarded")
    assert search(original) == []
    assert search(refresh()) == []
    pages.update_page(page.document_id, world_id=world.world_id,
                      expected_revision=hidden.page.object_revision, status="active")
    restored = refresh()
    assert search(restored) == ["Indigo arrived."]

    target = dict(page=True, world_id=world.world_id, document_id=UUID(page.document_id), authorize=lambda: None)
    preview = document_deletion(**target)
    assert document_deletion(**target, confirmation=preview["confirmation"])["deleted"]
    assert search(restored) == []
    assert search(refresh()) == []


def test_recap_refresh_preserves_original_after_extension_loss(
    tmp_path, monkeypatch, application_state_dsn, record_core_dsn,
):
    from application_state.content import pages
    from application_state.ingest.document_search_work import pending_document_search_work
    from apps.live_control_server.integrations.dungeonmind import native_recap_source_admission as geometry
    from apps.live_control_server.services import saved_recap_passages as publisher
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import _direct_recap_refs

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    markdown = "# Arrivals\n" + "x" * 1800 + "\n\n# Crossing\nIris boarded. " + "River water rose. " * 170
    world, page = _committed_source(tmp_path, provisioned=True, markdown=markdown)
    pages.update_page(page.document_id, world_id=world.world_id, expected_revision=page.revision,
                      recap_session=31, recap_campaign_id="river-campaign")
    work, = pending_document_search_work(world_id=world.world_id)

    def authorize(selected):
        assert selected == world.world_id

    def publish():
        return publisher.publish_pending_recap(tmp_path, work, authorize_world=authorize)

    with monkeypatch.context() as old:
        old.setattr(geometry, "_sentence_groups", lambda body, span, allowance: (span,))
        old.setattr(publisher, "complete_document_search_work", lambda _: False)
        assert not publish()

    def read():
        principal = NativeGraphPrincipal(role="gm", subject="local_operator", auth_method="local_operator")
        context = prepare_native_source_context(managed_world_id=world.world_id, principal=principal)
        item, = context.admitted_source_metadata
        refs, _, _ = _direct_recap_refs(context, item)
        return {ref: open_admitted_native_span(context.access, hit.pin).text for ref in refs
                for hit in search_admitted_native_spans(context.access, [ref], ("iris",)).matches}

    before = read()
    assert len(before) == 1
    with monkeypatch.context() as lost:
        def interrupt(*args, **kwargs):
            raise RuntimeError("lost readback")

        lost.setattr(publisher, "open_record_source_catalog_if_active", interrupt)
        with pytest.raises(RuntimeError, match="lost readback"):
            publish()
    assert pending_document_search_work(world_id=world.world_id) == [work]
    after = read()
    assert before.items() < after.items()
    assert min(map(len, after.values())) < len(next(iter(before.values())))

    open_catalog = publisher.open_record_source_catalog_if_active
    with monkeypatch.context() as conflict:
        from types import SimpleNamespace

        def conflicting_catalog(*args, **kwargs):
            access = open_catalog(*args, **kwargs)

            def wrong_planning(ref):
                from dataclasses import replace

                evidence = access.parsed.get_evidence(ref)
                tag, = evidence.domain_metadata
                changed = replace(tag, payload={**tag.payload, "planned": True})
                return replace(evidence, domain_metadata=(changed,))

            return SimpleNamespace(parsed=SimpleNamespace(get_evidence=wrong_planning))

        conflict.setattr(publisher, "open_record_source_catalog_if_active", conflicting_catalog)
        with pytest.raises(ValueError, match="authority differs"):
            publish()
    assert pending_document_search_work(world_id=world.world_id) == [work]
    revoked = False

    def check_access(selected):
        authorize(selected)
        if revoked:
            raise PermissionError("access revoked")

    with monkeypatch.context() as withdrawal:
        def revoke(*args, **kwargs):
            nonlocal revoked
            result = open_catalog(*args, **kwargs)
            revoked = True
            return result

        withdrawal.setattr(publisher, "open_record_source_catalog_if_active", revoke)
        with pytest.raises(PermissionError, match="access revoked"):
            publisher.publish_pending_recap(tmp_path, work, authorize_world=check_access)
    assert pending_document_search_work(world_id=world.world_id) == [work]
    assert publish()
    assert read() == after
    assert not pending_document_search_work(world_id=world.world_id)


@pytest.mark.parametrize("legacy", ["incomplete", "no_extent", "changed_extent"])
def test_incompatible_recap_does_not_extend(
    tmp_path, monkeypatch, application_state_dsn, record_core_dsn, legacy,
):
    from application_state.content import pages
    from application_state.ingest.document_search_work import pending_document_search_work
    from apps.live_control_server.integrations.dungeonmind import native_recap_source_admission as geometry
    from apps.live_control_server.services import saved_recap_passages as publisher

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    world, page = _committed_source(tmp_path, provisioned=True, markdown=(
        "---\ntitle: Arrival\n---\n\n# Arrival\nIris boarded.\n\nWe saw a beacon."
    ))
    pages.update_page(page.document_id, world_id=world.world_id, expected_revision=page.revision,
                      recap_session=31, recap_campaign_id="river-campaign")
    work, = pending_document_search_work(world_id=world.world_id)
    original = geometry._recap_source_spans

    def previous(*args):
        whole, *parts = original(*args)
        coverage, extent = whole.domain_metadata
        if legacy == "incomplete":
            coverage.payload["complete"] = False
        elif legacy == "no_extent":
            whole.domain_metadata.pop()
        else:
            extent.payload["substantive_start_byte"] = 1
        return [whole, *parts]

    def publish():
        return publisher.publish_pending_recap(tmp_path, work, authorize_world=lambda _: None)

    monkeypatch.setattr(publisher, "_register_intervals", lambda *a, **kw: pytest.fail("unexpected extension"))
    with monkeypatch.context() as old:
        old.setattr(geometry, "_recap_source_spans", previous)
        old.setattr(publisher, "_recap_source_spans", previous)
        old.setattr(publisher, "complete_document_search_work", lambda _: False)
        assert not publish()
    if legacy == "incomplete":
        assert not publish()
    else:
        with pytest.raises(ValueError, match="extent changed"):
            publish()
    assert pending_document_search_work(world_id=world.world_id) == [work]


@pytest.mark.parametrize("final", [True, False])
def test_adjacent_search_reuses_idle_connections(tmp_path, monkeypatch, application_state_dsn, record_core_dsn, final):
    from threading import RLock
    from types import SimpleNamespace
    from uuid import uuid4
    from psycopg.pq import TransactionStatus
    from application_state.content import pages
    from application_state.agent_conversation.native_corpus import native_corpus_search_handle, native_direct_source_handle
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import NativeRecapTransferBudget
    from apps.live_control_server.services import corpus_source_navigation as navigation
    from apps.live_control_server.services.page_search_backfill import reconcile_page_search

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    world, page = _committed_source(tmp_path, provisioned=True, markdown="North.\n\nIndigo arrived.")
    assert not reconcile_page_search(tmp_path, world_id=world.world_id, authorize_world=lambda _: None).pending
    principal = NativeGraphPrincipal(role="gm", subject="local_operator", auth_method="local_operator")
    context = prepare_native_source_context(managed_world_id=world.world_id, principal=principal)
    key, = context.direct_source_index
    database = context.repository.record_database
    opened = []
    connect = database.connect

    def observe():
        conn = connect()
        opened.append(conn)
        return conn

    monkeypatch.setattr(database, "connect", observe)
    turn = SimpleNamespace(user_text="Indigo", graph_context_execution=None, graph_context_receipt=None)
    turn.world_id = world.world_id
    view = SimpleNamespace(turn=turn, authority=context.authority)
    monkeypatch.setattr(navigation, "_navigation_view", lambda *args, **kw: view)
    renewer = SimpleNamespace(_lock=RLock(), _turn=turn, _session=None)
    budget = NativeRecapTransferBudget(lambda: context.access)
    adapter = SimpleNamespace(fence=SimpleNamespace(turn=turn, renewer=renewer),
                              native_corpus_context=context, reserve_recap_transfer=budget,
                              recap_transfer_budget=budget)
    nav = navigation.NativeBodyNavigation(adapter, view=view)
    direct = native_direct_source_handle(context.authority, *key, passage_only=True)
    digest = sha256(b"Indigo").hexdigest()
    handles = [direct, native_corpus_search_handle(digest)]
    if not final:
        handles.append("native-body:later")
    monkeypatch.setattr(nav, "offered", lambda **kw: [SimpleNamespace(handle=h) for h in handles])
    monkeypatch.setattr(nav, "_source_choices", lambda: {direct: (key[:2], key[2], None)})
    captured = []

    def commit(method, **fields):
        if method == "authorize_native_direct_sources":
            return [SimpleNamespace(authority=context.authority, **fields["grants"][0])]
        if method == "observe_native_direct_sources":
            assert fields["authorize_following_search"] and fields["reads"][0]["result"] is not None
            assert len(opened) == 2
            if not final:
                assert all(c.closed for c in opened)
                raise RuntimeError("grant refused")
            assert all(c.info.transaction_status == TransactionStatus.IDLE for c in opened)
            pages.update_page(page.document_id, world_id=world.world_id,
                              expected_revision=page.revision, status="discarded")
            return [SimpleNamespace(event_id=uuid4(), query_sha256=digest)]
        assert method == "observe_native_body_search"
        captured.append(fields["capture"])

    monkeypatch.setattr(nav, "_commit", commit)
    if final:
        nav.select(handles)
        assert len(captured) == 1 and not captured[0].published_recaps
    else:
        with pytest.raises(RuntimeError, match="grant refused"):
            nav.select(handles)
        assert not captured
    assert len(opened) == 2 and all(c.closed for c in opened)


def test_memory_lens_filters_before_core_ranking(tmp_path, monkeypatch, application_state_dsn, record_core_dsn):
    from application_state.agent_conversation.recap_memory import RecapMemory
    from application_state.content import pages
    from application_state.ingest.document_search_work import pending_document_search_work
    from apps.live_control_server.services.saved_recap_passages import publish_pending_recap
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import capture_native_sources

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    monkeypatch.setenv("DMB_EVENT_PASSAGE_OFFERS_ENABLED", "1")
    world = None

    def authorize(selected):
        assert selected == world.world_id

    for campaign, session, detail in [("north", 3, "bridge"), ("north", 4, "crown"), ("south", 3, "tower")]:
        world, page = _committed_source(tmp_path, world=world, provisioned=True,
            markdown=f"The captain found the {detail}.\n\nRain fell at dawn.")
        pages.update_page(page.document_id, world_id=world.world_id, expected_revision=page.revision,
                          recap_session=session, recap_campaign_id=campaign)
        work, = pending_document_search_work(world_id=world.world_id)
        assert publish_pending_recap(tmp_path, work, authorize_world=authorize)

    gm = NativeGraphPrincipal(role="gm", subject="local_operator", auth_method="local_operator")
    context = prepare_native_source_context(managed_world_id=world.world_id, principal=gm)
    for boundary, session, expected in [("before", 3, set()), ("before", 4, {3}), ("through", 4, {3, 4})]:
        lens = RecapMemory(campaign_id="north", boundary=boundary, session=session)
        capture = capture_native_sources(managed_world_id=world.world_id, principal=gm, prepared=context,
                                         user_text="captain", recap_memory=lens)
        assert not capture.event_passages
        assert {catalog.source.session_scope for catalog, _ in capture.published_recaps} == expected
        assert all(lens.admits_catalog(catalog) for catalog, _ in capture.published_recaps)
        assert capture.unavailable_source_count == 0

    from application_state.source import service as sources
    from psycopg import OperationalError

    def unavailable(**kwargs):
        raise OperationalError("placement lookup failed")

    monkeypatch.setattr(sources, "get_source_revision_metadata", unavailable)
    fresh = prepare_native_source_context(managed_world_id=world.world_id, principal=gm)
    partial = capture_native_sources(managed_world_id=world.world_id, principal=gm, prepared=fresh,
                                     user_text="captain", recap_memory=lens)
    assert partial.unavailable_source_count == 3 and not partial.published_recaps
