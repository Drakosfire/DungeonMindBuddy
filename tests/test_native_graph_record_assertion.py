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
