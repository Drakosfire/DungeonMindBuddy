"""A saved Graph lookup must keep its exact pin through assertion admission."""

from dataclasses import replace
from types import SimpleNamespace

import pytest
from dungeonmind.domain.errors import PersistenceIntegrityError
from fastapi import HTTPException

from apps.live_control_server.services import (
    native_graph_inspection as inspection_service,
    native_graph_record_assertion as records,
)
from apps.live_control_server.services.agent_graph_auth import NativeGraphPrincipal
from tests.test_native_graph_inspection import catalog, inspection, recap_lane

__all__ = ["inspection", "recap_lane"]
native = records.native
gm = NativeGraphPrincipal("editor", "gm", "local_operator")


@pytest.fixture
def lookup(inspection, monkeypatch):
    scope = catalog(
        inspection, scope_mode="campaign", campaign_id=inspection.lane.run.campaign_id
    )
    pin = inspection_service.InspectionPin(**scope["scope"])
    aid = inspection.assertions["name:0"]
    expected = inspection_service.read_assertion(pin, gm, aid)
    repo = native.read_repository()
    context, access, _, _ = native.read_context(
        repo,
        pin.native_world_id,
        pin.revision_id,
        pin.campaign_id,
        scope_mode="campaign",
    )
    result = records.EvidenceReadService().get_assertion_evidence(context, aid)
    revision = access.parsed

    def no_export(*args, **options):
        pytest.fail("unexpected full graph read")

    db = object()
    reader = native.GraphReadRepository(
        db, source_read_projection=records.project_current_document_sources
    )
    monkeypatch.setattr(native, "read_repository", lambda: reader)
    monkeypatch.setattr(native, "read_context", no_export)
    monkeypatch.setattr(records, "read_record_assertion_if_active", no_export)
    return SimpleNamespace(**locals())


def test_campaign_projection_and_exact_authorization(lookup, monkeypatch):
    pin, aid = lookup.pin, lookup.aid

    def read(
        database,
        *,
        space_id,
        revision_id,
        assertion_id,
        authorize,
        project,
        source_projection,
    ):
        assert database is lookup.db
        assert source_projection is records.project_current_document_sources
        ids = (space_id, revision_id, assertion_id)
        assert ids == (pin.native_world_id, pin.revision_id, aid)
        assert authorize(None, *ids)
        for i in range(3):
            assert not authorize(None, *ids[:i], "other", *ids[i + 1 :])
        scoped = project(lookup.revision)
        assert scoped.request == lookup.context.request
        assert scoped.domain_contract == lookup.context.domain_contract
        assert scoped.semantic_profile == lookup.context.semantic_profile
        assert scoped.domain_policy == lookup.context.domain_policy
        return lookup.result

    monkeypatch.setattr(records, "read_record_assertion_if_active", read)
    assert inspection_service.read_assertion(pin, gm, aid) == lookup.expected


def test_snapshot_keeps_the_same_repository_and_scope(lookup, monkeypatch):
    monkeypatch.setattr(
        records, "read_record_assertion_if_active", lambda *a, **kw: None
    )

    def context(repo, space, revision, campaign, role, *, scope_mode):
        pin = lookup.pin
        assert repo is lookup.reader
        assert (space, revision, campaign, role, scope_mode) == (
            pin.native_world_id,
            pin.revision_id,
            pin.campaign_id,
            "gm",
            "campaign",
        )
        return lookup.context, lookup.access, None, None

    monkeypatch.setattr(native, "read_context", context)
    assert (
        inspection_service.read_assertion(lookup.pin, gm, lookup.aid) == lookup.expected
    )


@pytest.mark.parametrize("when", ["before", "inside", "after"])
def test_binding_change_fails_closed(lookup, monkeypatch, when):
    def change():
        lookup.inspection.bound["binding_version"] += 1

    def read(database, *, authorize, space_id, revision_id, assertion_id, **options):
        assert when != "before"
        if when == "inside":
            change()
        assert authorize(None, space_id, revision_id, assertion_id)
        change()
        return lookup.result

    if when == "before":
        change()
    monkeypatch.setattr(records, "read_record_assertion_if_active", read)
    with pytest.raises(
        inspection_service.InspectionUnavailable, match="binding_changed"
    ):
        inspection_service.read_assertion(lookup.pin, gm, lookup.aid)


@pytest.mark.parametrize("fault", ["retired", "hidden", "revision", "space", "claim"])
def test_no_fallback_or_disclosure(lookup, monkeypatch, fault):
    def read(database, **options):
        result = lookup.result
        if fault == "retired":
            raise PersistenceIntegrityError("retired")
        if fault == "hidden":
            return replace(result, available=False)
        if fault == "claim":
            return replace(
                result, assertion=replace(result.assertion, assertion_id="other")
            )
        return replace(
            result, identity=replace(result.identity, **{fault + "_id": "other"})
        )

    monkeypatch.setattr(records, "read_record_assertion_if_active", read)
    with pytest.raises(
        inspection_service.InspectionUnavailable, match="assertion_unavailable"
    ):
        inspection_service.read_assertion(lookup.pin, gm, lookup.aid)


def test_player_and_unscoped_hosted_owner_denied(lookup, monkeypatch):
    with pytest.raises(HTTPException) as player:
        inspection_service.read_assertion(
            lookup.pin, replace(gm, role="player"), lookup.aid
        )
    assert player.value.status_code == 403

    def read(database, *, authorize, space_id, revision_id, assertion_id, **options):
        authorize(None, space_id, revision_id, assertion_id)
        pytest.fail("unscoped hosted owner reached evidence")

    monkeypatch.setattr(records, "read_record_assertion_if_active", read)
    with pytest.raises(HTTPException) as owner:
        inspection_service.read_assertion(
            lookup.pin, replace(gm, auth_method="hosted_owner"), lookup.aid
        )
    assert owner.value.status_code in (403, 404)


@pytest.fixture
def citation(lookup, monkeypatch):
    from contextlib import contextmanager
    from apps.live_control_server.models.native_graph_inspection import InspectionRead

    ref = lookup.inspection.lane.support_ids["first"]
    request = InspectionRead(
        scope=lookup.pin,
        selection=dict(kind="source", assertion_id=lookup.aid, evidence_ref_id=ref),
    )
    selected = SimpleNamespace(result=lookup.result, support=lookup.access)
    states = []

    @contextmanager
    def open_support(
        database, *, space_id, revision_id, assertion_id, authorize, **options
    ):
        assert database is lookup.db
        assert authorize(None, space_id, revision_id, assertion_id)
        states.append("opened")
        try:
            yield selected
        finally:
            states.append("closed")

    monkeypatch.setattr(records, "open_record_assertion_if_active", open_support)
    return SimpleNamespace(**locals())


def test_open_verified_citation_inside_authorized_scope(citation, monkeypatch):
    x = citation.lookup
    original = inspection_service.open_admitted_native_text

    def open_text(access, ref):
        assert citation.states[-1] == "opened"
        assert access is x.access and ref == citation.ref
        return original(access, ref)

    monkeypatch.setattr(inspection_service, "open_admitted_native_text", open_text)
    packet = inspection_service.inspect(citation.request, gm, include_source_span=True)
    assert citation.states == ["opened", "closed"]
    assert packet["scope"] == x.pin.model_dump(mode="json")
    assert (
        packet["source"]["text"] == x.inspection.lane.text.splitlines(keepends=True)[0]
    )
    assert (
        packet["source"]["source_span_ref_id"]
        == x.access.parsed.get_evidence(citation.ref).source_span_ref_id
    )
    assert "body_text" not in packet["source"]
    targets = inspection_service.related_recaps(x.pin, gm, x.aid)
    assert citation.states == ["opened", "closed"] * 2
    assert targets["scope"] == packet["scope"]


def test_record_excerpt_keeps_the_source_wire_proof_without_a_body_open(citation, monkeypatch):
    from dungeonmind.contracts.vnext.native_source import NativeUtf8SpanProofV1
    from dungeonmind.infrastructure.postgres.record_source_catalog import RecordEvidenceExcerpt

    access = citation.lookup.access
    ref = citation.ref
    expected = inspection_service.inspect(citation.request, gm, include_source_span=True)
    source = expected["source"]
    excerpt = RecordEvidenceExcerpt(
        text=source["text"],
        role="support",
        source_artifact_id=source["source_artifact_id"],
        body_sha256=source["body_sha256"],
        proof=NativeUtf8SpanProofV1(
            span_id=source["source_span_ref_id"],
            evidence_ref_id=ref,
            source_revision_id=source["source_revision_id"],
            start_byte=source["span_start_byte"],
            end_byte=source["span_end_byte"],
            slice_sha256=source["span_sha256"],
        ),
        source_authority_epoch=source["source_authority_epoch"],
    )

    def read(scoped, references, *, max_bytes):
        assert citation.states[-1] == "opened"
        assert scoped is access and references == (ref,)
        assert max_bytes >= excerpt.byte_count
        return {ref: excerpt}

    def no_body(*args):
        pytest.fail("A record source preview should open only its admitted excerpt")

    monkeypatch.setattr(inspection_service, "read_admitted_record_excerpts", read)
    monkeypatch.setattr(inspection_service, "open_admitted_native_text", no_body)
    assert inspection_service.inspect(citation.request, gm, include_source_span=True) == expected

    monkeypatch.setattr(inspection_service, "read_admitted_record_excerpts", lambda *args, **kwargs: {})
    with pytest.raises(inspection_service.InspectionUnavailable, match="native_inspection_source_unavailable"):
        inspection_service.inspect(citation.request, gm)


@pytest.mark.parametrize(
    "fault", ["missing", "withdrawn", "wrong_pin", "other_claim", "binding"]
)
def test_citation_failure_closes_scope_without_disclosure(citation, monkeypatch, fault):
    x = citation.lookup
    if fault == "missing":
        citation.request = citation.request.model_copy(
            update={
                "selection": citation.request.selection.model_copy(
                    update={"evidence_ref_id": "other"}
                )
            }
        )
    elif fault == "withdrawn":
        citation.selected.result = replace(x.result, available=False)
    elif fault == "wrong_pin":
        citation.selected.support = replace(x.access, revision_id="other")
    elif fault == "other_claim":
        citation.selected.result = replace(
            x.result, assertion=replace(x.result.assertion, assertion_id="other")
        )

    def guarded(access, ref):
        assert fault == "binding"
        x.inspection.bound["binding_version"] += 1
        return original(access, ref)

    original = inspection_service.open_admitted_native_text
    monkeypatch.setattr(inspection_service, "open_admitted_native_text", guarded)
    with pytest.raises(inspection_service.InspectionUnavailable):
        inspection_service.inspect(citation.request, gm)
    assert citation.states == ["opened", "closed"]


@pytest.mark.parametrize(
    ("kind", "key"),
    [
        ("attribute", "name:0"),
        ("relationship", "relationship"),
        ("relationship", "name:0"),
        ("attribute", "relationship"),
        ("attribute", "elsewhere"),
        ("relationship", "missing"),
    ],
)
def test_shared_evidence_preserves_packet_without_reopening_graph(
    inspection, monkeypatch, kind, key
):
    from contextlib import contextmanager

    from graph_memory.retrieval.models import WorldGraphEvidenceRequest

    scope = catalog(
        inspection, scope_mode="campaign", campaign_id=inspection.lane.run.campaign_id
    )
    pin = inspection_service.InspectionPin(**scope["scope"])
    aid = inspection.assertions.get(key, key)
    request = WorldGraphEvidenceRequest.model_validate(
        dict(
            schema="dmb_world_graph_evidence_request_v1",
            worldId=pin.managed_world_id,
            campaignId=pin.campaign_id,
            revisionPin=pin.revision_id,
            target=dict(kind=kind, id=aid),
        )
    )
    expected = inspection_service.shared_evidence(request, gm)
    repo = native.read_repository()
    read, access, _, _ = native.read_context(
        repo,
        pin.native_world_id,
        pin.revision_id,
        pin.campaign_id,
        scope_mode="campaign",
    )
    result = records.EvidenceReadService().get_assertion_evidence(read, aid)
    reader = native.GraphReadRepository(
        object(), source_read_projection=records.project_current_document_sources
    )
    monkeypatch.setattr(reader, "get_head", repo.get_head)
    monkeypatch.setattr(native, "read_repository", lambda **kw: reader)

    def reject(*a, **kw):
        pytest.fail("unexpected full graph load")

    seen = []

    @contextmanager
    def select(
        database, *, space_id, revision_id, assertion_id, authorize, project, **options
    ):
        assert authorize(None, space_id, revision_id, assertion_id)
        assert (space_id, revision_id, assertion_id) == (
            pin.native_world_id,
            pin.revision_id,
            aid,
        )
        assert project(access.parsed).request == read.request
        seen.append(assertion_id)
        yield SimpleNamespace(result=result, support=access)

    monkeypatch.setattr(native, "read_context", reject)
    monkeypatch.setattr(records, "open_record_assertion_if_active", select)
    actual = inspection_service.shared_evidence(request, gm)
    assert seen == [aid] and actual == expected
    if key in ("elsewhere", "missing"):
        assert actual.outcome == "empty" and not actual.source_anchors


@pytest.mark.parametrize("complete", [False, True])
@pytest.mark.parametrize("fault", ["none", "revision", "entity", "binding"])
def test_record_entity_uses_exact_selection_without_snapshot(
    inspection, monkeypatch, complete, fault
):
    from graph_memory.retrieval.models import WorldGraphEvidenceRequest

    from apps.live_control_server.models.native_graph_inspection import InspectionRead

    scope = catalog(
        inspection, scope_mode="campaign", campaign_id=inspection.lane.run.campaign_id
    )
    pin = inspection_service.InspectionPin(**scope["scope"])
    key = inspection.objects["object:0"]
    repo = native.read_repository()
    read, _, _, _ = native.read_context(
        repo,
        pin.native_world_id,
        pin.revision_id,
        pin.campaign_id,
        scope_mode="campaign",
    )
    service = records.EntityReadService()
    selected = (service.get_complete_entity if complete else service.get_entity)(
        read, key
    )

    def retrieve():
        if complete:
            return inspection_service.inspect(
                InspectionRead(scope=pin, selection=dict(kind="entity", entity_id=key)),
                gm,
            )
        return inspection_service.shared_evidence(
            WorldGraphEvidenceRequest.model_validate(
                dict(
                    schema="dmb_world_graph_evidence_request_v1",
                    worldId=pin.managed_world_id,
                    campaignId=pin.campaign_id,
                    revisionPin=pin.revision_id,
                    target=dict(kind="node", id=key),
                )
            ),
            gm,
        )

    expected = retrieve()
    reader = native.GraphReadRepository(
        object(), source_read_projection=records.project_current_document_sources
    )
    monkeypatch.setattr(reader, "get_head", repo.get_head)
    monkeypatch.setattr(native, "read_repository", lambda **kw: reader)
    monkeypatch.setattr(
        native, "read_context", lambda *a, **kw: pytest.fail("full read")
    )
    calls = []

    def select(
        database, *, space_id, revision_id, entity_id, authorize, project, **options
    ):
        assert database is reader.record_database
        assert options["complete"] is complete
        assert (space_id, revision_id, entity_id) == (
            pin.native_world_id,
            pin.revision_id,
            key,
        )
        assert not authorize(None, space_id, revision_id, "other")
        assert authorize(None, space_id, revision_id, entity_id)
        assert project(read.parsed).request == read.request
        calls.append(entity_id)
        if fault == "binding":
            inspection.bound["binding_version"] += 1
        if fault == "revision":
            return replace(
                selected, identity=replace(selected.identity, revision_id="other")
            )
        if fault == "entity":
            return replace(selected, entity=replace(selected.entity, entity_id="other"))
        return selected

    monkeypatch.setattr(records, "read_record_entity_if_active", select)
    if fault == "none":
        assert retrieve() == expected
    else:
        with pytest.raises(inspection_service.InspectionUnavailable):
            retrieve()
    assert calls == [key]


@pytest.mark.parametrize("scope_mode", ["campaign", "world"])
def test_complete_object_keeps_existing_absence_contract(inspection, monkeypatch, scope_mode):
    from contextlib import contextmanager

    campaign = inspection.lane.run.campaign_id if scope_mode == "campaign" else None
    pin = catalog(inspection, scope_mode=scope_mode, campaign_id=campaign)["scope"]
    repo = native.read_repository()
    read, access, _, _ = native.read_context(
        repo, pin["native_world_id"], pin["revision_id"], campaign, scope_mode=scope_mode
    )

    def post(key):
        return inspection.client.post(
            "/api/live/native-graph-inspection/complete-object",
            json=dict(scope=pin, request=dict(
                schema="dmb_world_graph_object_projection_request_v1",
                worldId=pin["managed_world_id"], scopeMode=scope_mode,
                campaignId=campaign or "", revisionPin=pin["revision_id"], nodeId=key,
            )),
        )

    isolated = inspection.objects["isolated"]
    expected = {key: post(key) for key in (isolated, "unknown")}
    assert expected["unknown"].status_code == 200 and not expected["unknown"].json()["found"]
    if campaign:
        assert expected[isolated].status_code == 409
    else:
        assert expected[isolated].status_code == 200 and expected[isolated].json()["found"]

    @contextmanager
    def select(database, *, space_id, revision_id, entity_id, authorize, **kwargs):
        assert authorize(None, space_id, revision_id, entity_id)
        result = records.EntityReadService().get_complete_entity(read, entity_id)
        yield SimpleNamespace(complete=result, related=(), support=access)

    reader = native.GraphReadRepository(object(), source_read_projection=records.project_current_document_sources)
    monkeypatch.setattr(reader, "get_head", repo.get_head)
    monkeypatch.setattr(native, "read_repository", lambda: reader)
    monkeypatch.setattr(records, "open_record_object_if_active", select)
    for key, before in expected.items():
        after = post(key)
        assert (after.status_code, after.json()) == (before.status_code, before.json())


def test_node_evidence_hides_unadmitted_ids_but_retains_incoming_endpoints(inspection):
    from graph_memory.retrieval.models import WorldGraphEvidenceRequest

    def retrieve(key):
        request = WorldGraphEvidenceRequest.model_validate(
            dict(
                schema="dmb_world_graph_evidence_request_v1",
                worldId="managed",
                campaignId=inspection.lane.run.campaign_id,
                target=dict(kind="node", id=key),
            )
        )
        result = inspection_service.shared_evidence(request, gm)
        assert result.request_summary["target_id"] == key
        return result.model_dump(exclude={"request_summary"})

    missing = retrieve("unknown")
    assert missing["outcome"] == "empty" and not missing["nodes"]
    assert retrieve(inspection.objects["other-campaign"]) == missing
    assert retrieve(inspection.objects["isolated"]) == missing
    visible = retrieve(inspection.objects["endpoint"])
    assert [node["node_id"] for node in visible["nodes"]] == [
        inspection.objects["endpoint"]
    ]
    assert not visible["nodes"][0]["evidence_ref_ids"]
    assert not visible["nodes"][0]["source_artifact_ids"]
    assert not visible["source_anchors"]


@pytest.mark.parametrize(
    "fault", ["none", "binding", "support", "revision", "neighbor", "missing", "denied"]
)
def test_complete_object_preserves_focus_and_checks_all_results(
    inspection, monkeypatch, fault
):
    from contextlib import contextmanager

    campaign = inspection.lane.run.campaign_id
    pin = inspection_service.InspectionPin(
        **catalog(inspection, scope_mode="campaign", campaign_id=campaign)["scope"]
    )
    key = inspection.objects["object:0"]
    request = inspection_service.NativeCompleteObjectRead.model_validate(
        dict(
            scope=pin,
            request=dict(
                schema="dmb_world_graph_object_projection_request_v1",
                worldId=pin.managed_world_id,
                campaignId=campaign,
                revisionPin=pin.revision_id,
                nodeId=key,
                focus=dict(kind="session", sessionId="test-focus", campaignId=campaign),
            ),
        )
    )
    expected = inspection_service.complete_object(request, gm)
    assert expected["relatedNodes"] and expected["sourceBindings"][0]["excerpt"]
    repo = native.read_repository()
    read, access, _, _ = native.read_context(
        repo, pin.native_world_id, pin.revision_id, campaign
    )
    service = records.EntityReadService()
    complete = service.get_complete_entity(read, key)
    related = tuple(
        service.get_entity(read, row.entity_id) for row in complete.related_entities
    )
    reader = native.GraphReadRepository(
        object(), source_read_projection=records.project_current_document_sources
    )
    monkeypatch.setattr(reader, "get_head", repo.get_head)
    monkeypatch.setattr(native, "read_repository", lambda: reader)
    monkeypatch.setattr(
        inspection_service,
        "open_native_text_source_access_context",
        lambda **kw: pytest.fail("full object read"),
    )
    inside = []
    opened = inspection_service.open_admitted_native_text

    def excerpt(view, ref):
        assert inside == [key] and view is access
        return opened(view, ref)

    @contextmanager
    def select(
        database,
        *,
        space_id,
        revision_id,
        entity_id,
        authorize,
        project,
        source_projection,
    ):
        assert database is reader.record_database
        assert source_projection is records.project_current_document_sources
        assert entity_id == key and authorize(None, space_id, revision_id, key)
        assert not authorize(None, space_id, revision_id, "other")
        inputs = records.DungeonBuddyVNextProjectionInput(
            world_id=pin.native_world_id,
            revision_id=pin.revision_id,
            scope_mode="campaign",
            role="gm",
            campaign_id=campaign,
            session_id="test-focus",
        )
        assert project(
            read.parsed
        ).request == records.build_dungeonbuddy_projection_request(
            inputs, graph_schema=read.parsed.graph_schema
        )
        selected = SimpleNamespace(complete=complete, related=related, support=access)
        if fault == "binding":
            inspection.bound["binding_version"] += 1
        if fault == "support":
            selected.support = replace(access, space_id="other")
        if fault == "revision":
            selected.complete = replace(
                complete, identity=replace(complete.identity, revision_id="other")
            )
        if fault == "neighbor":
            selected.related = (
                replace(
                    related[0], identity=replace(related[0].identity, entity_id="other")
                ),
                *related[1:],
            )
        if fault == "missing":
            selected.related = ()
        if fault == "denied":
            raise PersistenceIntegrityError("access denied")
        inside.append(key)
        try:
            yield selected
        finally:
            inside.pop()

    monkeypatch.setattr(inspection_service, "open_admitted_native_text", excerpt)
    monkeypatch.setattr(records, "open_record_object_if_active", select)
    if fault == "none":
        assert inspection_service.complete_object(request, gm) == expected
    else:
        error = (
            PersistenceIntegrityError
            if fault == "denied"
            else inspection_service.InspectionUnavailable
        )
        with pytest.raises(error):
            inspection_service.complete_object(request, gm)
    assert not inside


@pytest.mark.parametrize("fault", ["none", "subject", "support", "binding", "missing"])
def test_compact_read_keeps_incoming_links_separate_from_subject(
    inspection, monkeypatch, fault
):
    from contextlib import contextmanager

    from graph_memory.retrieval.models import WorldGraphObjectRequest

    campaign = inspection.lane.run.campaign_id
    target = inspection.objects["endpoint"]
    pin = inspection_service.InspectionPin(
        **catalog(inspection, scope_mode="campaign", campaign_id=campaign)["scope"]
    )
    request = WorldGraphObjectRequest.model_validate(
        dict(
            schema="dmb_world_graph_object_request_v1",
            worldId=pin.managed_world_id,
            campaignId=campaign,
            nodeId=target,
            revisionPin=pin.revision_id,
            bounds=dict(maxRelationships=1, maxSourceAnchors=1),
        )
    )
    expected = inspection_service.shared_exact_object(request, gm)
    assert not expected.nodes[0].evidence_ref_ids and expected.source_anchors
    repo = native.read_repository()
    read, access, _, _ = native.read_context(
        repo, pin.native_world_id, pin.revision_id, campaign
    )
    service = records.EntityReadService()
    complete = service.get_complete_entity(read, target)
    subject = service.get_entity(read, target)
    reader = native.GraphReadRepository(
        object(), source_read_projection=records.project_current_document_sources
    )
    monkeypatch.setattr(reader, "get_head", repo.get_head)
    monkeypatch.setattr(native, "read_repository", lambda: reader)
    monkeypatch.setattr(
        native, "read_context", lambda *a, **k: pytest.fail("full read")
    )

    @contextmanager
    def select(
        database,
        *,
        space_id,
        revision_id,
        entity_id,
        authorize,
        project,
        source_projection,
        expand_related,
    ):
        assert database is reader.record_database
        assert source_projection is records.project_current_document_sources
        assert entity_id == target and authorize(None, space_id, revision_id, target)
        assert not authorize(None, space_id, revision_id, "other")
        assert project(read.parsed).request == read.request
        assert expand_related is False
        selected = SimpleNamespace(
            complete=complete, related=(), subject=subject, support=access
        )
        if fault == "subject":
            selected.subject = replace(
                subject, identity=replace(subject.identity, entity_id="other")
            )
        if fault == "support":
            selected.support = replace(access, revision_id="other")
        if fault == "binding":
            inspection.bound["binding_version"] += 1
        if fault == "missing":
            selected.subject = None
        yield selected

    monkeypatch.setattr(records, "open_record_object_if_active", select)
    if fault == "none":
        assert inspection_service.shared_exact_object(request, gm) == expected
    else:
        with pytest.raises(inspection_service.InspectionUnavailable):
            inspection_service.shared_exact_object(request, gm)


@pytest.mark.parametrize("route", ["inspection", "retrieval"])
@pytest.mark.parametrize("fault", ["none", "pin", "node", "binding", "depth", "seeds"])
def test_neighborhood_admits_only_checked_seeds_and_display(
    inspection, monkeypatch, route, fault
):
    from contextlib import contextmanager

    from dungeonmind.application.vnext.neighborhood import NeighborhoodReadService
    from graph_memory.retrieval.models import WorldGraphNeighborhoodRequest

    from apps.live_control_server.models.native_graph_inspection import InspectionRead
    from apps.live_control_server.services import (
        native_graph_record_neighborhood as traversal,
    )

    campaign = inspection.lane.run.campaign_id
    pin = inspection_service.InspectionPin(
        **catalog(inspection, scope_mode="campaign", campaign_id=campaign)["scope"]
    )
    seeds = [inspection.objects["object:0"], inspection.objects["other-campaign"]]

    def retrieve():
        if route == "inspection":
            return inspection_service.inspect(
                InspectionRead(
                    scope=pin,
                    selection=dict(
                        kind="neighborhood", seed_node_ids=seeds, max_depth=2
                    ),
                ),
                gm,
            )
        request = WorldGraphNeighborhoodRequest.model_validate(
            dict(
                schema="dmb_world_graph_neighborhood_request_v1",
                worldId=pin.managed_world_id,
                campaignId=campaign,
                revisionPin=pin.revision_id,
                seedNodeIds=seeds,
                maxDepth=2,
            )
        )
        return inspection_service.shared_neighborhood(request, gm)

    expected = retrieve()
    repo = native.read_repository()
    read, access, _, _ = native.read_context(
        repo, pin.native_world_id, pin.revision_id, campaign
    )
    result = NeighborhoodReadService().get_neighborhood(
        read, seeds, 2, require_admitted_seeds=True
    )
    assert result.missing_seed_entity_ids == (seeds[1],)
    reader = native.GraphReadRepository(
        object(), source_read_projection=records.project_current_document_sources
    )
    monkeypatch.setattr(reader, "get_head", repo.get_head)
    monkeypatch.setattr(native, "read_repository", lambda: reader)
    monkeypatch.setattr(
        native, "read_context", lambda *a, **k: pytest.fail("full read")
    )

    @contextmanager
    def select(
        database,
        *,
        space_id,
        revision_id,
        seed_ids,
        depth,
        authorize,
        project,
        source_projection,
        select_display,
    ):
        assert database is reader.record_database
        assert seed_ids == tuple(seeds) and depth == 2
        assert authorize(None, space_id, revision_id, seed_ids, 2)
        assert not authorize(None, space_id, revision_id, seed_ids, 1)
        assert not authorize(None, space_id, revision_id, ("other",), 2)
        assert not authorize(None, space_id, "other", seed_ids, 2)
        assert source_projection is records.project_current_document_sources
        assert project(read.parsed).request == read.request
        ids = select_display(result)
        assert ids == (seeds[0], inspection.objects["endpoint"])
        display = records.EntityReadService().get_entities(read, ids)
        selected = SimpleNamespace(
            result=result, display=display, source_reader=access.source_view
        )
        if fault == "binding":
            inspection.bound["binding_version"] += 1
        if fault == "pin":
            selected.result = replace(
                result, identity=replace(result.identity, revision_id="other")
            )
        if fault == "node":
            selected.display = tuple(reversed(display))
        if fault == "depth":
            selected.result = replace(result, requested_depth=1)
        if fault == "seeds":
            selected.result = replace(result, requested_seed_entity_ids=("other",))
        yield selected

    monkeypatch.setattr(traversal, "open_record_neighborhood_if_active", select)
    if fault == "none":
        assert retrieve() == expected
    else:
        with pytest.raises(inspection_service.InspectionUnavailable):
            retrieve()


@pytest.mark.parametrize(
    "fault",
    [
        "none",
        "binding",
        "pin",
        "query",
        "limit",
        "seeds",
        "subject",
        "complete",
        "access",
    ],
)
def test_search_visible_seeds_and_source_pins(inspection, monkeypatch, fault):
    from contextlib import contextmanager

    from dungeonmind.application.vnext import SearchReadService
    from dungeonmind.infrastructure.postgres.record_search_display import (
        RecordSearchDisplay,
        RecordSearchMatches,
    )
    from graph_memory.retrieval.models import WorldGraphSearchRequest

    from apps.live_control_server.services import native_graph_record_search as search

    campaign = inspection.lane.run.campaign_id
    pin = inspection_service.InspectionPin(
        **catalog(inspection, scope_mode="campaign", campaign_id=campaign)["scope"]
    )
    endpoint = inspection.objects["endpoint"]
    hidden = inspection.objects["other-campaign"]
    request = WorldGraphSearchRequest.model_validate(
        dict(
            schema="dmb_world_graph_search_request_v1",
            worldId=pin.managed_world_id,
            campaignId=campaign,
            revisionPin=pin.revision_id,
            queryText="Object",
            seedNodeIds=[endpoint, hidden, "missing"],
            bounds=dict(maxNodes=4),
        )
    )

    def retrieve():
        return inspection_service.shared_search(request, gm, include_source_pins=True)

    expected = retrieve()
    assert expected.result.matched_node_ids[0] == endpoint
    assert expected.result.coverage.missing_seed_node_ids == sorted([hidden, "missing"])
    assert expected.source_pins and "nodes" in expected.result.coverage.truncated_fields
    repo = native.read_repository()
    read, access, _, _ = native.read_context(
        repo, pin.native_world_id, pin.revision_id, campaign
    )
    ranked = SearchReadService().search_entities(read, request.query_text, limit=20)
    matches = RecordSearchMatches(
        ranked.identity,
        ranked.normalized_query,
        ranked.limit,
        ranked.hits,
        ranked.completeness,
        (endpoint,),
    )
    reader = native.GraphReadRepository(
        object(), source_read_projection=records.project_current_document_sources
    )
    monkeypatch.setattr(reader, "get_head", repo.get_head)
    monkeypatch.setattr(native, "read_repository", lambda: reader)
    monkeypatch.setattr(
        native, "read_context", lambda *a, **k: pytest.fail("full read")
    )

    @contextmanager
    def select(
        database,
        *,
        space_id,
        revision_id,
        query,
        limit,
        seed_ids,
        authorize,
        project,
        source_projection,
        select_display,
    ):
        assert database is reader.record_database
        assert (query, limit, seed_ids) == ("Object", 20, tuple(request.seed_node_ids))
        assert authorize(None, space_id, revision_id, query, limit, seed_ids)
        assert not authorize(None, space_id, revision_id, "other", limit, seed_ids)
        assert not authorize(None, space_id, revision_id, query, limit + 1, seed_ids)
        assert not authorize(None, space_id, revision_id, query, limit, ())
        assert not authorize(None, space_id, "other", query, limit, seed_ids)
        assert source_projection is records.project_current_document_sources
        assert project(read.parsed).request == read.request
        ids = select_display(matches)
        assert list(ids) == expected.result.matched_node_ids
        entities = records.EntityReadService()
        complete = entities.get_complete_entities(read, ids)
        subjects = entities.get_entities(read, ids)
        result = RecordSearchDisplay(
            matches,
            complete,
            subjects,
            access.source_view,
            lambda *_: pytest.fail("unexpected publication"),
        )
        if fault == "binding":
            inspection.bound["binding_version"] += 1
        if fault == "pin":
            result = replace(
                result,
                matches=replace(
                    matches, identity=replace(matches.identity, revision_id="other")
                ),
            )
        if fault == "query":
            result = replace(result, matches=replace(matches, normalized_query="other"))
        if fault == "limit":
            result = replace(result, matches=replace(matches, limit=10))
        if fault == "seeds":
            result = replace(result, matches=replace(matches, visible_seeds=("other",)))
        if fault == "subject":
            result = replace(result, subjects=tuple(reversed(subjects)))
        if fault == "complete":
            result = replace(result, complete=complete[:-1])
        yield result

    monkeypatch.setattr(search, "open_record_search_if_active", select)
    if fault == "access":

        def deny(*_):
            raise PermissionError("denied")

        monkeypatch.setattr(records, "require_explorer_access", deny)
        with pytest.raises(PermissionError):
            retrieve()
    elif fault == "none":
        assert retrieve() == expected
    else:
        with pytest.raises(inspection_service.InspectionUnavailable):
            retrieve()


@pytest.mark.parametrize("revision", [None, "", "  "])
def test_navigation_requires_a_revision_before_lookup(monkeypatch, revision):
    from graph_memory.retrieval.models import WorldGraphSearchRequest

    request = WorldGraphSearchRequest.model_validate(
        dict(
            schema="dmb_world_graph_search_request_v1",
            worldId="world",
            scopeMode="world",
            campaignId="",
            revisionPin=revision,
            queryText="Object",
        )
    )
    monkeypatch.setattr(
        inspection_service,
        "_shared_retrieval_pin",
        lambda *_: pytest.fail("must not default to head"),
    )
    with pytest.raises(ValueError, match="requires a pinned query"):
        inspection_service.plan_subject_search(request, gm)


@pytest.mark.parametrize(
    "fault", ["none", "revision", "unproven", "missing", "binding"]
)
def test_navigation_uses_only_admitted_search_subjects(inspection, monkeypatch, fault):
    from dungeonmind.application.vnext import SearchReadService
    from dungeonmind.infrastructure.postgres.record_search_display import (
        RecordSearchSubjects,
        RecordSearchMatches,
    )
    from graph_memory.retrieval.models import WorldGraphSearchRequest

    from apps.live_control_server.services import native_graph_record_search as search

    campaign = inspection.lane.run.campaign_id
    pin = inspection_service.InspectionPin(
        **catalog(inspection, scope_mode="campaign", campaign_id=campaign)["scope"]
    )
    request = WorldGraphSearchRequest.model_validate(
        dict(
            schema="dmb_world_graph_search_request_v1",
            worldId=pin.managed_world_id,
            campaignId=campaign,
            revisionPin=pin.revision_id,
            queryText="Object",
            bounds=dict(maxNodes=2),
        )
    )

    def retrieve():
        return inspection_service.plan_subject_search(request, gm)

    expected = retrieve()
    assert len(expected.nodes) == 2 and expected.coverage.truncated_fields == ["nodes"]
    assert not expected.source_anchors and not expected.relationships
    repo = native.read_repository()
    read, _, _, _ = native.read_context(
        repo, pin.native_world_id, pin.revision_id, campaign
    )
    ranked = SearchReadService().search_entities(read, request.query_text, limit=20)
    hits = tuple(hit for hit in ranked.hits if hit.admitted_match_assertions)
    matches = RecordSearchMatches(
        ranked.identity,
        ranked.normalized_query,
        ranked.limit,
        hits,
        ranked.completeness,
        (),
    )
    subjects = records.EntityReadService().get_entities(read, expected.matched_node_ids)
    reader = native.GraphReadRepository(
        object(), source_read_projection=records.project_current_document_sources
    )
    monkeypatch.setattr(reader, "get_head", repo.get_head)
    monkeypatch.setattr(native, "read_repository", lambda: reader)
    monkeypatch.setattr(
        native, "read_context", lambda *a, **k: pytest.fail("full read")
    )
    monkeypatch.setattr(
        search,
        "open_record_search_if_active",
        lambda *a, **k: pytest.fail("complete display"),
    )

    def select(
        database,
        *,
        space_id,
        revision_id,
        query,
        limit,
        subject_limit,
        authorize,
        project,
        source_projection,
    ):
        assert database is reader.record_database
        assert (query, limit, subject_limit) == ("Object", 20, 2)
        assert authorize(None, space_id, revision_id, query, limit, subject_limit)
        assert not authorize(None, space_id, revision_id, query, limit, 3)
        assert not authorize(None, space_id, "other", query, limit, 2)
        assert project(read.parsed).request == read.request
        assert source_projection is records.project_current_document_sources
        result = RecordSearchSubjects(matches, subjects)
        if fault == "revision":
            result = replace(
                result,
                matches=replace(
                    matches, identity=replace(matches.identity, revision_id="other")
                ),
            )
        if fault == "unproven":
            result = replace(
                result,
                matches=replace(
                    matches,
                    hits=(replace(hits[0], admitted_match_assertions=()), *hits[1:]),
                ),
            )
        if fault == "missing":
            result = replace(result, subjects=subjects[:1])
        if fault == "binding":
            inspection.bound["binding_version"] += 1
        return result

    monkeypatch.setattr(search, "read_record_search_subjects_if_active", select)
    if fault == "none":
        assert retrieve() == expected
    else:
        with pytest.raises(inspection_service.InspectionUnavailable):
            retrieve()
