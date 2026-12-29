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
def test_current_passages_without_graph(tmp_path, monkeypatch, application_state_dsn, record_core_dsn, existing):
    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    world, page = _committed_source(tmp_path, provisioned=True, markdown=(
        "# Night crossing\n\nThe ferryman answers to Indigo.\n\nRain falls on the path.\n\nThe morning is bright.\n"
    ))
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
    searches = [search_admitted_native_spans(context.access, [ref], ("indigo",))
                for ref in result.evidence]
    assert all(search.complete and search.scanned_spans == 1 for search in searches)
    match, = [match for search in searches for match in search.matches]
    passage = open_admitted_native_span(context.access, match.pin)
    assert "Indigo" in passage.text and passage.text != saved.markdown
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

    rows = [SimpleNamespace(generation=n, document_class="lore", recap_session=None) for n in (1, 2, 3)]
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


def test_search_stops_on_translated_auth_failure(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from fastapi import HTTPException
    from apps.live_control_server.services import page_search_backfill as search

    rows = [SimpleNamespace(generation=n, document_class="lore", recap_session=None) for n in (1, 2)]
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

    rows = [SimpleNamespace(generation=n, document_class="lore", recap_session=None) for n in (1, 2)]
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


def test_immediate_page_catalog(tmp_path, monkeypatch, application_state_dsn, record_core_dsn):
    from application_state.content import pages
    from apps.live_control_server.services import core_page_catalog as catalog

    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    world, page = _committed_source(tmp_path, provisioned=True)
    _, recap = _committed_source(tmp_path, world=world, provisioned=True, markdown="Arrival.\n\nDeparture.")
    pages.update_page(recap.document_id, world_id=world.world_id, expected_revision=recap.revision,
                      title="Arrival", recap_session=2, recap_campaign_id="river-campaign")
    principal = NativeGraphPrincipal(role="gm", subject="local_operator", auth_method="local_operator")

    def titles():
        return catalog.current_titles(tmp_path, world.world_id, principal, lambda w: None)

    assert sorted(titles()) == ["Arrival", "Test Source"]
    pages.update_page(page.document_id, world_id=world.world_id, expected_revision=page.revision, title="River")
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
    requested = set()

    def track(self, keys):
        requested.update(key[:2] for key in keys)
        return original(self, keys)

    monkeypatch.setattr(view, "get_native_span_metadata", track)
    for pair, source in sources.items():
        requested.clear()
        assert current_page_passages(prepared, selected_source=source[0]) == ({pair: source}, True)
        assert requested == {pair}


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
