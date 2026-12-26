"""Subject discovery under the same no-snapshot guards as statement publication."""

from dataclasses import replace

import pytest

from apps.live_control_server.integrations.dungeonmind import native_document_support as documents
from apps.live_control_server.services import record_statement_read as reader
from tests.test_guest_build_access import guests as guests
from tests.test_native_recap_source_admission import native_core_dsn as native_core_dsn
from tests.test_record_statement_write import CONFIRM, _packet, converted as converted
from tests.test_source_statements import GM, extension_client


def _save(lane, api):
    if hasattr(lane, "saved"):
        return lane.saved["result"]
    saved = api.post(CONFIRM, json=_packet(api, lane.selection.model_dump()))
    assert saved.status_code == 200, saved.text
    return saved.json()["result"]


def _get(lane, api, revision, campaign="c1"):
    url = f"/api/live/source-statements/{lane.world.world_id}/subjects/{lane.ids['B']}"
    return api.get(url, params={"revision_id": revision, "campaign_id": campaign})


@pytest.mark.parametrize("converted", [
    "saved", "extension-saved", "native", "record-v1", "record-v2",
], indirect=True)
def test_subject_pins_the_exact_admitted_statement(converted, monkeypatch):
    lane, root, api, advance = converted
    result = _save(lane, api)
    revision = result["receipt"]["published_revision_id"]
    latest = advance("later")
    bundle = result["bundle"]
    seen = []
    original = reader.open_record_object_if_active

    def traced(db, **options):
        assert options["expand_related"] is False
        seen.append((options["entity_id"], options["revision_id"]))
        return original(db, **options)

    monkeypatch.setattr(reader, "open_record_object_if_active", traced)
    for pin in (latest, revision):
        seen.clear()
        response = _get(lane, api, pin)
        assert response.status_code == 200, response.text
        assert response.json() == {
            "status": "complete", "space_id": lane.world.world_id, "campaign_id": "c1",
            "revision_id": pin, "entity_id": lane.ids["B"], "gap_codes": [],
            "statements": [{**bundle, "revision_id": pin}], "universal_absence_claimed": False,
        }
        assert seen == [(lane.ids["B"], pin), (bundle["statement_id"], pin)]

    seen.clear()
    with extension_client(replace(GM, role="player")) as player:
        for hidden in (_get(lane, player, revision), _get(lane, api, revision, "c2")):
            assert hidden.status_code == 200, hidden.text
            assert hidden.json()["status"] == "no_visible_statements"
            assert hidden.json()["statements"] == []
            assert not hidden.json()["universal_absence_claimed"]
    assert seen == [(lane.ids["B"], revision)] * 2

    lane.repo.withdraw_native_source(space_id=lane.world.world_id, source_artifact_id=root.source_artifact_id,
                                     source_revision_id=root.source_revision_id)
    for pin in (revision, latest):
        withdrawn = _get(lane, api, pin)
        assert withdrawn.status_code == 200, withdrawn.text
        assert not withdrawn.json()["statements"]
        assert bundle["payload"]["quote"] not in withdrawn.text


@pytest.mark.parametrize("converted", ["record-v1"], indirect=True)
@pytest.mark.parametrize("change", ["binding", "source", "document", "outage"])
def test_subject_rechecks_authority_after_bundle_verification(converted, monkeypatch, change):
    from application_state.errors import ApplicationStateUnavailableError

    lane, root, api, _ = converted
    result = _save(lane, api)
    original = reader.RecordStatements.bundle
    checked = []

    def interrupt(records, key):
        verified = original(records, key)
        checked.append(key)
        if change == "binding":
            monkeypatch.setattr(reader.native, "binding", lambda _: {**records.bound, "binding_version": 2})
        elif change == "source":
            lane.repo.withdraw_native_source(space_id=lane.world.world_id, source_artifact_id=root.source_artifact_id,
                                             source_revision_id=root.source_revision_id)
        elif change == "document":
            monkeypatch.setattr(documents, "document_support_restrictions", lambda _, pairs: (False,) * len(pairs))
        else:
            def unavailable(*_):
                raise ApplicationStateUnavailableError("private document outage")

            monkeypatch.setattr(documents, "document_support_restrictions", unavailable)
        return verified

    monkeypatch.setattr(reader.RecordStatements, "bundle", interrupt)
    response = _get(lane, api, result["receipt"]["published_revision_id"])
    assert checked == [result["bundle"]["statement_id"]]
    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "statement_read_unavailable"
    assert "private" not in response.text and result["bundle"]["payload"]["quote"] not in response.text


@pytest.mark.parametrize("converted", ["record-v1"], indirect=True)
@pytest.mark.parametrize("broken", ["converted", "extension"])
def test_subject_keeps_verified_sibling_when_one_proof_fails(converted, monkeypatch, broken):
    from dungeonmind.domain.errors import PersistenceIntegrityError
    from dungeonmind.infrastructure.postgres import record_converted_passage, record_extension_passage

    lane, _, api, _ = converted
    extended = _save(lane, api)
    lane.selection = lane.original.model_copy(update={
        "expected_parent_revision_id": extended["receipt"]["published_revision_id"],
    })
    original = _save(lane, api)
    revision = original["receipt"]["published_revision_id"]
    monkeypatch.setattr(lane.repo, "get_publication_receipt", lambda *_: pytest.fail("legacy receipt fallback"))
    before = _get(lane, api, revision)
    assert before.status_code == 200 and len(before.json()["statements"]) == 2

    def unavailable(*_args, **_kwargs):
        raise PermissionError("private passage details")

    if broken == "converted":
        def damaged(*_args, **_kwargs):
            raise PersistenceIntegrityError("private receipt fingerprint")

        monkeypatch.setattr(record_converted_passage, "read_converted_passage", damaged)
        valid, omitted = extended, original
    else:
        monkeypatch.setattr(record_extension_passage, "read_record_extension_passage", unavailable)
        valid, omitted = original, extended
    after = _get(lane, api, revision)
    assert after.status_code == 200, after.text
    assert after.json()["status"] == "partial"
    assert after.json()["gap_codes"] == ["statement_bundle_unavailable"]
    assert after.json()["statements"] == [{**valid["bundle"], "revision_id": revision}]
    assert "private" not in after.text and omitted["bundle"]["payload"]["quote"] not in after.text


def _selection(lane, revision):
    from dungeonmind.infrastructure.postgres.record_head import read_retained_record_metadata_if_active
    from apps.live_control_server.services.native_statement_answer_context import authority
    from graph_memory.ingestion.selection_context import NativeStatementSelectionV1

    space = lane.world.world_id
    pin = read_retained_record_metadata_if_active(
        lane.repo.record_database, space_id=space, revision_id=revision,
        authorize=lambda _, world, key: (world, key) == (space, revision),
    )
    return NativeStatementSelectionV1(
        managed_world_id=space, campaign_id=lane.selection.campaign_id, revision_id=revision,
        subject_id=lane.ids["B"], domain_ref=authority(pin.domain_contract_ref, "domain"),
        profile_ref=authority(pin.semantic_profile_ref, "profile"),
    )


@pytest.mark.parametrize("converted", ["saved", "extension-saved", "native", "record-v1", "record-v2"], indirect=True)
def test_answer_reopens_the_verified_original_without_expanding_the_world(converted, monkeypatch, tmp_path):
    from application_state.agent_conversation import AgentConversationService
    from apps.live_control_server.services.native_statement_answer_context import build_frame
    from tests import test_agent_native_statement_answers as answers

    lane, root, api, advance = converted
    world = lane.world.world_id
    result = _save(lane, api)
    child = result["receipt"]["published_revision_id"]
    latest = advance("after-save")
    selection = _selection(lane, latest)
    seen = []
    original = reader.open_record_object_if_active

    def traced(db, **options):
        assert options["expand_related"] is False
        seen.append((options["entity_id"], options["revision_id"]))
        return original(db, **options)

    monkeypatch.setattr(reader, "open_record_object_if_active", traced)
    frame = build_frame(selection, GM)
    support, = frame.supports
    assert frame.status == "complete"
    assert support.payload == result["bundle"]["payload"]
    assert support.publication_receipt == result["receipt"]
    assert [row["revision_id"] for row in support.ancestry] == [latest, child]
    statement = support.statement_id
    assert seen == [(lane.ids["B"], latest), (statement, latest), (statement, child)]
    with pytest.raises(ValueError, match="Selected native subject is unavailable in this scope"):
        build_frame(selection, replace(GM, role="player"))
    with pytest.raises(ValueError, match="Selected native subject is unavailable in this scope"):
        build_frame(selection.model_copy(update={"campaign_id": "other"}), GM)

    # The test client normally constructs its selector from a snapshot.
    monkeypatch.setattr(answers, "selection_for", lambda _: selection)
    request = answers.request_for(lane)
    service = AgentConversationService()
    def baseline():
        pointer = service.get_world_pointer(world)
        return {
            "expected_active_conversation_id": (
                str(pointer.active_conversation_id) if pointer.active_conversation_id else None
            ),
            "expected_pointer_revision": pointer.revision, "observed_reply_id": None,
        }

    request["conversation_baseline"] = baseline()
    wire = answers.Wire()
    with answers.native_client(lane, monkeypatch, tmp_path, wire) as transport:
        with monkeypatch.context() as denied:
            denied.setattr(reader.native, "statement_publication", lambda *_: None)
            refused = transport.post("/api/live/agent/turn", json={**request, "turn_id": "missing-proof"})
            assert refused.status_code == 409, refused.text
            assert refused.json()["detail"]["code"] == "native_statement_context_unavailable"
            assert support.clause_text not in refused.text and not wire.requests

        from contextlib import contextmanager

        for label, revisions in (("selected", (latest,)), ("original", (child,)), ("both", (latest, child))):

            @contextmanager
            def swapped(db, **options):
                with original(db, **options) as selected:
                    if options["entity_id"] == statement and options["revision_id"] in revisions:
                        claims = selected.complete.assertions
                        ids = {a.predicate: a.assertion_id for a in claims}
                        first, second = ids["dnd5e:summary"], ids[reader.service.mapping.ABOUT]
                        swap = {first: second, second: first}
                        altered = tuple(replace(a, assertion_id=swap.get(a.assertion_id, a.assertion_id)) for a in claims)
                        selected = replace(selected, complete=replace(selected.complete, assertions=altered))
                    yield selected

            with monkeypatch.context() as patch:
                patch.setattr(reader, "open_record_object_if_active", swapped)
                invalid = dict(request, turn_id="swapped-" + label,
                               conversation_baseline=baseline())
                blocked = transport.post("/api/live/agent/turn", json=invalid)
                assert blocked.status_code == 409 and not wire.requests
                assert blocked.json()["detail"]["code"] == "native_statement_context_unavailable"

        # The first submission can open an empty World conversation.
        # A new question captures its current pointer. A retry keeps it.
        request["conversation_baseline"] = baseline()
        reply = transport.post("/api/live/agent/turn", json=request)
        assert reply.status_code == 200, reply.text
        turn, = service.list_turns(world, service.get_active_conversation(world).conversation_id)
        assert turn.status == "completed" and turn.graph_context_receipt.frame == frame
        url = f"/api/live/agent/worlds/{world}/conversation/turns/{turn.turn_id}/native-source-clauses/0"
        advance("after-answer")
        seen.clear()
        opened = transport.get(url)
        assert opened.status_code == 200 and opened.json()["content"] == support.clause_text
        assert seen == [(lane.ids["B"], latest), (statement, latest), (statement, child)]
        replay = transport.post("/api/live/agent/turn", json=request)
        assert replay.status_code == 200 and replay.json()["native_statement_context"]["delivery_replay"]
        assert len(wire.requests) == 1
        lane.repo.withdraw_native_source(space_id=world, source_artifact_id=root.source_artifact_id,
                                         source_revision_id=root.source_revision_id)
        refused = transport.get(url)
        assert refused.status_code == 409 and support.clause_text not in refused.text


@pytest.mark.parametrize("converted", ["record-v2"], indirect=True)
@pytest.mark.parametrize("failure", ["allocation", "lineage", "epoch", "proof"])
def test_answer_cannot_replace_missing_or_changed_original_proof(converted, monkeypatch, failure):
    from apps.live_control_server.services.native_statement_answer_context import build_frame
    from dungeonmind.domain.errors import PersistenceIntegrityError

    lane, _, api, advance = converted
    child = _save(lane, api)["receipt"]["published_revision_id"]
    selection = _selection(lane, advance("before-answer"))
    monkeypatch.setattr(reader.service, "get_prospective_publication", lambda *_a, **_k: pytest.fail("legacy proof"))
    if failure == "allocation":
        monkeypatch.setattr(reader.native, "statement_publication", lambda *_: None)
    elif failure == "lineage":
        monkeypatch.setattr(reader.native, "retained_lineage", lambda *_: None)
    elif failure == "epoch":
        original = reader.native.statement_publication

        def interrupt(*args):
            result = original(*args)
            advance("before-original")
            return result

        monkeypatch.setattr(reader.native, "statement_publication", interrupt)
    else:
        admission = reader.native.statement_admission

        def refuse_original(repo, space, access, *args, **kwargs):
            if access.revision_id == child:
                raise PersistenceIntegrityError("private original proof")
            return admission(repo, space, access, *args, **kwargs)

        monkeypatch.setattr(reader.native, "statement_admission", refuse_original)
    with pytest.raises(ValueError) as caught:
        build_frame(selection, GM)
    assert "private" not in str(caught.value)


def _prepared_plan_statement(converted, monkeypatch, *, scope="campaign"):
    result, ctx, _ = _prepared_plan_pair(converted, monkeypatch, scope=scope)
    return result, ctx


def _prepared_plan_pair(converted, monkeypatch, *, scope="world"):
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import prepare_native_source_context
    from tests.test_native_plan_statements import bound, query

    lane, _, api, advance = converted
    result = _save(lane, api)
    revision = advance("after-plan-save")
    # Discovery still builds a catalog. Guard the entire selection separately,
    # including verification at the original publication and the final release.
    lane.allow_catalog_reads()
    owner = bound(lane)
    owner.provisioning_id = "test:provisioned"
    source = prepare_native_source_context(
        managed_world_id=lane.world.world_id, principal=GM, revision_id=revision,
        repository=lane.repo, resolve_identity=lambda _: owner,
    )
    ctx, plan = query(lane, source_context=source, scope_mode=scope,
                      campaign_id="c1" if scope == "campaign" else None)
    assert {m.statement_id for m in plan.matches} == {result["bundle"]["statement_id"]}

    def forbidden(*args, **kwargs):
        pytest.fail("selected statement reopened the whole graph")

    monkeypatch.setattr(lane.repo, "_read_record_graph", forbidden)
    monkeypatch.setattr(lane.repo, "get_revision", forbidden)
    monkeypatch.setattr(reader.service, "_context", forbidden)
    return result, ctx, source


@pytest.mark.parametrize("converted", ["saved", "extension-saved", "native", "record-v1", "record-v2"], indirect=True)
def test_plan_reads_only_selected_statement_and_original(converted, monkeypatch):
    from tests.test_native_plan_statements import selected

    result, ctx = _prepared_plan_statement(converted, monkeypatch)
    seen = []
    original = reader.open_record_object_if_active

    def traced(db, **options):
        assert options["expand_related"] is False
        seen.append((options["entity_id"], options["revision_id"]))
        return original(db, **options)

    monkeypatch.setattr(reader, "open_record_object_if_active", traced)
    (read,), unavailable = selected(converted[0], ctx)
    assert not unavailable
    assert read.support.payload == result["bundle"]["payload"]
    assert read.support.publication_receipt == result["receipt"]
    statement = result["bundle"]["statement_id"]
    assert seen == [(statement, ctx.query.authority.revision_id),
                    (statement, result["receipt"]["published_revision_id"])]


@pytest.mark.parametrize("converted", ["record-v2"], indirect=True)
def test_plan_statement_charges_both_revisions_in_world_scope(converted, monkeypatch):
    from tests.test_native_plan_statements import selected

    result, ctx = _prepared_plan_statement(converted, monkeypatch, scope="world")
    reservations = []

    def reserve(artifact, revision, proof, body_size):
        reservations.append((artifact.source_artifact_id, revision.source_revision_id, proof.span_id, body_size))
        return True

    (read,), unavailable = selected(converted[0], ctx, reserve_transfer=reserve)
    assert not unavailable and read.support.payload == result["bundle"]["payload"]
    assert len(reservations) == 2 and reservations[0] == reservations[1]
    assert reservations[0][-1] == read.source_body_bytes

    from apps.live_control_server.services import native_graph_reads
    from application_state.agent_conversation.native_plan_statements import NativePlanStatementReadAuthorizedV1
    from uuid import uuid4

    # A different caller must never borrow the principal retained on ctx.
    grant = NativePlanStatementReadAuthorizedV1(
        event_id=uuid4(), sequence=0, provider_attempt_id=uuid4(), query_sha256=ctx.query.sha256,
        statement_ids=(read.support.statement_id,),
    )
    with pytest.raises(ValueError, match="GM authority"):
        native_graph_reads.read_selected(ctx, grant, replace(GM, role="player"))


@pytest.mark.parametrize("converted", ["record-v2"], indirect=True)
@pytest.mark.parametrize("change", ["binding", "epoch", "allocation", "release", "descriptor"])
def test_plan_refuses_changed_selected_statement_authority(converted, monkeypatch, change):
    from tests.test_native_plan_statements import selected

    lane, _, _, advance = converted
    _, ctx = _prepared_plan_statement(converted, monkeypatch)
    if change == "binding":
        original = reader.native.binding
        monkeypatch.setattr(reader.native, "binding", lambda w: original(w) | {"binding_version": 2})
    elif change == "epoch":
        advance("after-selection")
    elif change == "allocation":
        monkeypatch.setattr(reader.native, "statement_publication", lambda *_: None)
    elif change == "descriptor":
        authority = ctx.query.authority
        changed = authority.profile_ref.model_copy(update={"descriptor_sha256": "a" * 64})
        authority = authority.model_copy(update={"profile_ref": changed})
        ctx = replace(ctx, query=ctx.query.model_copy(update={"authority": authority}))
    else:
        release = reader.RecordStatements.check_release

        def revoked(records):
            advance("before-release")
            release(records)

        monkeypatch.setattr(reader.RecordStatements, "check_release", revoked)
    with pytest.raises(ValueError):
        selected(lane, ctx)


@pytest.mark.parametrize("converted", ["saved"], indirect=True)
@pytest.mark.parametrize("revoke", [False, True])
@pytest.mark.parametrize("reopen", [False, True])
def test_plan_authored_statement_rechecks_guest_after_assertions_with_session_locked(
    converted, guests, application_state_dsn, monkeypatch, revoke, reopen,
):
    from types import SimpleNamespace
    from uuid import UUID
    from application_state.agent_conversation.native_plan_assertions import NativeAuthoredTargetV1
    from application_state.engine import connect
    from apps.live_control_server.services import guest_build_access, native_graph_reads
    from apps.live_control_server.services.hosted_native_graph_access import HostedGuestGraphPrincipal
    from tests.test_surface_native_authored_references import human_grant, references

    lane, source, _, _ = converted
    _, ctx = _prepared_plan_statement(converted, monkeypatch, scope="world")
    (_, _, world), _ = guests[0]
    session_id = str(UUID(world.removeprefix("guest-")))
    request = SimpleNamespace(state=SimpleNamespace(guest_build_world=world, guest_build_session=session_id))
    principal = HostedGuestGraphPrincipal(subject="hosted_guest", role="gm", auth_method="hosted_guest",
        managed_world_id=world, session_id=session_id, request=request)
    owner = dict(managed_world_id=world, native_world_id=lane.world.world_id, binding_version=1)
    monkeypatch.setattr(reader.native, "binding", lambda _: owner.copy())
    # Build a human target from the actual catalog. Guest World IDs are
    # distinct from the native space. No second search is authorized here.
    node = lane.ids["B"]
    revision = ctx.query.authority.revision_id
    matches, assertions, gaps, _ = native_graph_reads._entity_catalog(
        (node,), ctx.pinned, space=lane.world.world_id, revision_id=revision, scope_mode="world", campaign_id=None,
        read_entity=lambda rev, key, pinned: native_graph_reads.EntityReadService().get_complete_entity(pinned[0], key),
        prefetch_entities=lambda *_: None, assertion_digest=native_graph_reads._wire_assertion_digest,
    )
    target = NativeAuthoredTargetV1(
        node_id=node, selection_revision_id=revision, matches=matches, assertion_matches=assertions,
        status="partial" if gaps else "complete", gap_codes=tuple(gaps),
    )
    assert target.matches and target.assertion_matches
    authority = ctx.query.authority.model_copy(update={"managed_world_id": world})
    query = ctx.query.model_copy(update={"authority": authority, "authored_targets": (target,)})
    binding = SimpleNamespace(**owner)
    ctx = replace(ctx, query=query, binding=binding, resolve_binding=lambda _: binding)
    grant = human_grant(ctx, references(lane))
    read = native_graph_reads._read_assertions
    checked = []

    def after_statements(*args, **options):
        result = read(*args, **options)
        checked.append(True)
        if revoke:
            lane.repo.withdraw_native_source(space_id=lane.world.world_id, source_artifact_id=source.source_artifact_id,
                                             source_revision_id=source.source_revision_id)
        return result

    monkeypatch.setattr(native_graph_reads, "_read_assertions", after_statements)
    monkeypatch.setattr(guest_build_access, "require_guest_build_world",
                        lambda *_: pytest.fail("guest read would relock the session"))
    with connect(application_state_dsn) as conn:
        row = conn.execute("SELECT 1 FROM application_state.index_graph_sessions WHERE session_id=%s FOR UPDATE",
                           (session_id,)).fetchone()
        assert row
        if reopen:
            monkeypatch.setattr(native_graph_reads, "resolve_managed_world_binding", lambda _: binding)
            ctx = native_graph_reads.reopen_context(query, principal, support_only=True)
        if revoke:
            with pytest.raises(ValueError, match="Selected statement access unavailable"):
                native_graph_reads.read_authored_reference(ctx, grant, principal)
        else:
            support = native_graph_reads.read_authored_reference(ctx, grant, principal)
            assert support.statement_reads and support.assertion_reads
    assert checked == [True]
