"""Authenticated human source-only HTTP; actual pinned Core, no APP/DB/providers."""

import copy
from dataclasses import replace
from hashlib import sha256
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from apps.live_control_server.routes.native_source_inspection import router
from apps.live_control_server.services import native_source_inspection as service
from apps.live_control_server.services import managed_world_graph_projection as owner
from apps.live_control_server.services.hosted_native_graph_access import (
    native_graph_explorer_dependency,
)
from tests.test_native_corpus_source_access import lane as source_lane, admit, BODY  # noqa: F401

TOKEN = "synthetic-source-inspection-operator-token"
PATH = "/api/live/native-source-inspection"
SCOPE = {"managed_world_id": "managed", "scope_mode": "world", "campaign_id": None}


@pytest.fixture
def inspection(request, monkeypatch):
    lane = request.getfixturevalue("source_lane")
    monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT", "local")
    monkeypatch.setenv("DMB_AUTH_MODE", "local_operator")
    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_MODE", "local_operator")
    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_ENVIRONMENT", "local")
    monkeypatch.setenv("DMB_AGENT_GRAPH_LOCAL_OPERATOR_TOKEN", TOKEN)

    def resolve(world, **kwargs):
        if world != "managed":
            raise ValueError("Foreign World")
        return copy.deepcopy(lane.bound)

    monkeypatch.setattr(owner, "resolve_managed_source_identity", resolve)
    monkeypatch.setattr(service.native, "read_repository", lambda **_kwargs: lane.repo)

    def graph_forbidden(*args, **kwargs):
        pytest.fail("Source inspection depended on active object Graph authority")

    monkeypatch.setattr(service.native, "binding", graph_forbidden)
    monkeypatch.setattr(service.native, "read_context", graph_forbidden)
    app = FastAPI()
    app.include_router(router)
    client = TestClient(
        app, client=("127.0.0.1", 50000), headers={"Authorization": "Bearer " + TOKEN}
    )
    return SimpleNamespace(lane=lane, client=client, app=app)


def selection(case):
    response = case.client.post(PATH + "/catalog", json=SCOPE)
    assert response.status_code == 200
    packet = response.json()
    item = packet["catalogue"]["sources"][0]
    return {
        "scope": packet["scope"],
        "source_artifact_id": item["source_artifact"]["source_artifact_id"],
        "source_revision_id": item["source_revision"]["source_revision_id"],
        "evidence_ref_id": item["evidence_ref_ids"][0],
    }


def test_metadata_http_uses_source_only_owner_without_body_reads(
    inspection, monkeypatch
):
    receipt = admit(inspection.lane, multiple=True)
    head = inspection.lane.repo.get_head("world:test")
    view = inspection.lane.repo.open_native_source_view("world:test")

    def forbidden(*args, **kwargs):
        pytest.fail("Metadata browsing read source body bytes")

    monkeypatch.setattr(type(view), "get_native_text_source", forbidden)
    response = inspection.client.post(PATH + "/catalog", json=SCOPE)
    assert (
        response.status_code == 200 and response.headers["cache-control"] == "no-store"
    )
    packet = response.json()
    catalog = packet["catalogue"]
    assert packet["schema"] == "dmb_native_source_catalog_v1"
    assert packet["scope"]["revision_id"] == receipt.published_revision_id
    assert packet["scope"]["native_world_id"] == catalog["space_id"] == "world:test"
    assert catalog["complete"] and len(catalog["sources"]) == 1
    assert len(catalog["sources"][0]["evidence_ref_ids"]) == 2
    assert "body_text" not in response.text and BODY not in response.text
    assert inspection.lane.repo.get_head("world:test") == head


def test_catalog_reuses_parse_but_opens_fresh_source_authority(inspection, monkeypatch):
    from dungeonmind.application.vnext import native_source_access

    admit(inspection.lane)
    calls = {"parse": 0, "view": 0}
    parse = native_source_access._parse_verified_revision
    open_view = inspection.lane.repo.open_native_source_view

    def count_parse(*args):
        calls["parse"] += 1
        return parse(*args)

    def count_view(*args):
        calls["view"] += 1
        return open_view(*args)

    monkeypatch.setattr(service, "turn_parsed_revision_cache", native_source_access.NativeParsedRevisionCache())
    monkeypatch.setattr(native_source_access, "_parse_verified_revision", count_parse)
    monkeypatch.setattr(inspection.lane.repo, "open_native_source_view", count_view)

    first = inspection.client.post(PATH + "/catalog", json=SCOPE)
    second = inspection.client.post(PATH + "/catalog", json=SCOPE)
    assert first.status_code == second.status_code == 200
    assert first.json() == second.json()
    assert calls == {"parse": 1, "view": 2}

    admit(inspection.lane, "later", body="A different source.\n")
    later = inspection.client.post(PATH + "/catalog", json=SCOPE)
    assert later.status_code == 200
    assert later.json()["scope"]["revision_id"] != first.json()["scope"]["revision_id"]
    assert calls["parse"] == 2


def test_exact_selected_source_http_preserves_native_body_and_span_proof(inspection):
    receipt = admit(inspection.lane)
    request = selection(inspection)
    response = inspection.client.post(PATH + "/read", json=request)
    assert (
        response.status_code == 200 and response.headers["cache-control"] == "no-store"
    )
    packet = response.json()
    source = packet["source"]
    assert packet["schema"] == "dmb_native_source_body_v1"
    assert packet["scope"] == request["scope"]
    assert source["source_artifact_id"] == receipt.source_artifact_id
    assert source["source_revision_id"] == receipt.source_revision_id
    assert (
        source["body_text"] == BODY
        and source["body_sha256"] == sha256(BODY.encode()).hexdigest()
    )
    assert source["span_start_byte"] == 0
    assert source["span_end_byte"] == len(BODY.splitlines(keepends=True)[0].encode())
    assert (
        source["span_sha256"]
        == sha256(BODY.encode()[: source["span_end_byte"]]).hexdigest()
    )


def test_selected_revision_survives_later_source_admission(inspection):
    first = admit(inspection.lane)
    request = selection(inspection)
    admit(inspection.lane, "later", body="A different source.\n")
    response = inspection.client.post(PATH + "/read", json=request)
    assert response.status_code == 200
    assert response.json()["scope"]["revision_id"] == first.published_revision_id
    assert response.json()["source"]["body_text"] == BODY


@pytest.mark.parametrize(
    "field", ["source_artifact_id", "source_revision_id", "evidence_ref_id"]
)
def test_foreign_selected_source_is_rejected_before_body_read(
    inspection, monkeypatch, field
):
    admit(inspection.lane)
    request = selection(inspection)
    request[field] = "foreign"
    monkeypatch.setattr(
        service,
        "open_admitted_native_text",
        lambda *args: pytest.fail("Foreign selection read a body"),
    )
    response = inspection.client.post(PATH + "/read", json=request)
    assert response.status_code == 409
    assert (
        response.json()["detail"]["code"]
        == "native_source_inspection_selection_unavailable"
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("native_world_id", "foreign"),
        ("binding_version", 99),
        ("revision_id", "missing"),
    ],
)
def test_foreign_pin_fails_before_body_read(inspection, monkeypatch, field, value):
    admit(inspection.lane)
    request = selection(inspection)
    request["scope"][field] = value
    monkeypatch.setattr(
        service,
        "open_admitted_native_text",
        lambda *args: pytest.fail("Foreign pin read a body"),
    )
    assert inspection.client.post(PATH + "/read", json=request).status_code == 409


def test_source_inspection_rejects_foreign_world_and_campaign_scope(inspection):
    assert (
        inspection.client.post(
            PATH + "/catalog", json={**SCOPE, "managed_world_id": "foreign"}
        ).status_code
        == 409
    )
    assert (
        inspection.client.post(
            PATH + "/catalog",
            json={**SCOPE, "scope_mode": "campaign", "campaign_id": "c1"},
        ).status_code
        == 409
    )


def test_unauthenticated_and_player_requests_cannot_browse_sources(inspection):
    response = inspection.client.post(
        PATH + "/catalog", json=SCOPE, headers={"Authorization": "Bearer wrong"}
    )
    assert response.status_code == 401
    inspection.app.dependency_overrides[native_graph_explorer_dependency] = lambda: (
        SimpleNamespace(role="player")
    )
    assert inspection.client.post(PATH + "/catalog", json=SCOPE).status_code == 409


def test_empty_metadata_is_complete_without_an_object_graph(inspection):
    response = inspection.client.post(PATH + "/catalog", json=SCOPE)
    assert response.status_code == 200
    assert (
        response.json()["catalogue"]["complete"]
        and response.json()["catalogue"]["sources"] == []
    )


def test_partial_core_metadata_is_preserved_without_inventing_success(
    inspection, monkeypatch
):
    admit(inspection.lane)
    actual = service.list_admitted_native_text_sources
    monkeypatch.setattr(
        service,
        "list_admitted_native_text_sources",
        lambda context: replace(actual(context), complete=False),
    )
    response = inspection.client.post(PATH + "/catalog", json=SCOPE)
    assert response.status_code == 200 and not response.json()["catalogue"]["complete"]


def test_source_owner_change_during_browsing_refuses_packet(inspection, monkeypatch):
    admit(inspection.lane)
    calls = 0

    def changed(world, **kwargs):
        nonlocal calls
        calls += 1
        return SimpleNamespace(
            **(
                vars(inspection.lane.bound)
                | ({"binding_version": 2} if calls >= 3 else {})
            )
        )

    monkeypatch.setattr(owner, "resolve_managed_source_identity", changed)
    response = inspection.client.post(PATH + "/catalog", json=SCOPE)
    assert response.status_code == 409
    assert (
        response.json()["detail"]["code"] == "native_source_inspection_binding_changed"
    )


def test_reader_refusal_stays_unavailable(inspection, monkeypatch):
    admit(inspection.lane)
    request = selection(inspection)
    monkeypatch.setattr(
        service,
        "open_admitted_native_text",
        lambda *args: SimpleNamespace(status="unavailable"),
    )
    response = inspection.client.post(PATH + "/read", json=request)
    assert response.status_code == 409
    assert (
        response.json()["detail"]["code"]
        == "native_source_inspection_source_unavailable"
    )


def test_unknown_fields_and_duplicate_json_are_rejected(inspection):
    assert (
        inspection.client.post(
            PATH + "/catalog", json={**SCOPE, "body_text": "invented"}
        ).status_code
        == 422
    )
    response = inspection.client.post(
        PATH + "/catalog",
        content='{"managed_world_id":"managed","managed_world_id":"foreign"}',
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 422


def test_core_integrity_failure_cannot_appear_as_empty_metadata(
    inspection, monkeypatch
):
    from dungeonmind.application.vnext.errors import (
        NativeTextSourceAccessIntegrityError,
    )

    def failed(context):
        raise NativeTextSourceAccessIntegrityError("Corrupt metadata")

    monkeypatch.setattr(service, "list_admitted_native_text_sources", failed)
    response = inspection.client.post(PATH + "/catalog", json=SCOPE)
    assert response.status_code == 409 and "catalogue" not in response.json()


def test_changed_source_owner_during_read_withholds_body(inspection, monkeypatch):
    admit(inspection.lane)
    request = selection(inspection)
    calls = 0

    def changed(world, **kwargs):
        nonlocal calls
        calls += 1
        return SimpleNamespace(
            **(
                vars(inspection.lane.bound)
                | ({"binding_version": 2} if calls >= 3 else {})
            )
        )

    monkeypatch.setattr(owner, "resolve_managed_source_identity", changed)
    response = inspection.client.post(PATH + "/read", json=request)
    assert response.status_code == 409 and BODY not in response.text


APP_REVISION = "11111111-1111-4111-8111-111111111111"


def registered(case, *, page=False):
    from dungeonmind.application.vnext import publish_native_text_source_evidence
    from dungeonmind.contracts.vnext.native_source import NativeTextSourceAdmissionV1
    from tests.test_native_corpus_source_access import NOW
    from graph_memory.vnext.domain_runtime import GM_LABEL
    lane = case.lane
    origin = dict(namespace="dungeonbuddy.workspace-document-registry" if page else
                  "dungeonbuddy.app-recap-source.v1", object_id=APP_REVISION if page else "recap",
                  revision_id="registry-revision:2" if page else APP_REVISION)
    return publish_native_text_source_evidence(
        repository=lane.repo, domain_contract=lane.domain, semantic_profile=lane.profile,
        request=NativeTextSourceAdmissionV1(
            space_id="world:test", admission_id="registered",
            expected_parent_revision_id=lane.repo.get_head("world:test").head_revision_id,
            created_at=NOW, body_text=BODY, expected_body_sha256=sha256(BODY.encode()).hexdigest(),
            source_classification="dungeonbuddy.source:worldbuilding" if page else
                                  "dungeonbuddy.source:session_recap",
            authority="primary", visibility={"kind":"labels_any","labels":[GM_LABEL]},
            origin=origin, spans=[dict(client_ref="all", evidence_role="context",start_byte=0,
                                     end_byte=len(BODY.encode()),expected_slice_sha256=sha256(BODY.encode()).hexdigest())],
        ),
    )


def recap_metadata(**changes):
    from application_state.source.types import SourceRevisionMetadata
    return SourceRevisionMetadata.model_validate(dict(
        source_revision_id=APP_REVISION,source_artifact_id="recap",source_domain="recap",
        campaign_id="c1",session_id="session-8",world_id="world:test",
        content_sha256=sha256(BODY.encode()).hexdigest(),media_type="text/markdown",encoding="utf-8",
        lineage={},created_at="2026-10-29T00:00:00Z",
    ) | changes)


def test_registered_recap_names_use_exact_metadata_without_opening_bodies(inspection, monkeypatch):
    from application_state.source import service as sources
    registered(inspection)
    seen=[]
    def metadata(**kwargs):
        seen.append(kwargs)
        return [recap_metadata()]
    monkeypatch.setattr(sources,"get_source_revision_metadata",metadata)
    monkeypatch.setattr(service,"open_admitted_native_text",lambda *a: pytest.fail("body read"))
    packet=inspection.client.post(PATH+"/catalog",json=SCOPE).json()
    assert packet["navigation_complete"] and packet["catalogue"]["complete"]
    nav=packet["catalogue"]["sources"][0]["navigation"]
    assert (nav["label"],nav["campaign_id"],nav["session_id"],nav["kind"]) == (
        "Session 8 recap","c1","session-8","recap")
    assert seen == [dict(bindings=[("recap",sha256(BODY.encode()).hexdigest())],world_id="world:test")]


@pytest.mark.parametrize("changes",[
    {"world_id":"foreign"},{"source_revision_id":"22222222-2222-4222-8222-222222222222"},
    {"source_artifact_id":"foreign"},{"content_sha256":"0"*64},
])
def test_foreign_navigation_metadata_does_not_name_or_hide_a_native_source(inspection,monkeypatch,changes):
    from application_state.source import service as sources
    registered(inspection)
    monkeypatch.setattr(sources,"get_source_revision_metadata",lambda **kw:[recap_metadata(**changes)])
    packet=inspection.client.post(PATH+"/catalog",json=SCOPE).json()
    assert packet["catalogue"]["complete"] and not packet["navigation_complete"]
    item=packet["catalogue"]["sources"][0]
    assert item["navigation"]["label"] is None
    assert inspection.client.post(PATH+"/read",json=selection(inspection)).status_code==200


def test_navigation_database_failure_does_not_disable_native_source_opening(inspection,monkeypatch):
    from application_state.source import service as sources
    from application_state.errors import ApplicationStateUnavailableError
    registered(inspection)
    def unavailable(**kwargs):
        raise ApplicationStateUnavailableError("metadata unavailable")
    monkeypatch.setattr(sources,"get_source_revision_metadata",unavailable)
    packet=inspection.client.post(PATH+"/catalog",json=SCOPE).json()
    assert packet["catalogue"]["complete"] and not packet["navigation_complete"]
    assert inspection.client.post(PATH+"/read",json=selection(inspection)).status_code==200


def test_current_page_name_does_not_replace_an_older_selected_source(inspection,monkeypatch):
    from application_state.content import pages
    registered(inspection,page=True)
    page=SimpleNamespace(work_object_id=APP_REVISION,world_id="managed",title="Current page name",
                         object_revision=3,campaign_id=None)
    monkeypatch.setattr(pages,"page_inventory",lambda **kw:[SimpleNamespace(page=page)])
    packet=inspection.client.post(PATH+"/catalog",json=SCOPE).json()
    item=packet["catalogue"]["sources"][0]
    assert item["navigation"]["label"]=="Current page name"
    assert not item["navigation"]["origin_matches_current_metadata"]
    assert item["origin"]["revision_id"]=="registry-revision:2"
    opened=inspection.client.post(PATH+"/read",json=selection(inspection)).json()
    assert opened["source"]["body_text"]==BODY
    assert opened["source"]["source_revision_id"]==item["source_revision"]["source_revision_id"]


@pytest.mark.parametrize("text", [
    "# Same\r\n🌿 Éphanna\r\n# Same\r\nSecond passage\r\n",
    "Introduction\n\n# First\nText.\n```md\n# Not a heading\n```\n# Second\nLast.",
    "No headings, only retained text.\n",
])
def test_exact_passages_adopt_the_native_retrieval_selector(inspection, text):
    from application_state.agent_conversation.native_source_catalog import section_catalog
    from application_state.agent_conversation.native_corpus import build_native_body_catalog
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import (
        prepare_native_source_context, capture_native_sources,
    )
    from apps.live_control_server.services.agent_graph_auth import NativeGraphPrincipal

    admit(inspection.lane, body=text)
    request = selection(inspection)
    response = inspection.client.post(PATH + "/read", json=request)
    assert response.status_code == 200
    packet = response.json()
    sections = packet["section_catalog"]
    assert sections["selector_policy"] == "markdown_sections_v1"
    expected = section_catalog(text, source_artifact_id=request["source_artifact_id"],
        native_source_revision_id=request["source_revision_id"], content_sha256=sha256(text.encode()).hexdigest())
    assert sections["sections"] == [row.model_dump(mode="json") for row in expected]
    assert "".join(text[row["char_start"]:row["char_end"]] for row in sections["sections"]) == text
    # Exercise the actual acquisition catalogue, not just a second HTTP serializer.
    principal = NativeGraphPrincipal(role="gm", subject="operator", auth_method="local_operator")
    context = prepare_native_source_context(managed_world_id="managed", principal=principal,
        repository=inspection.lane.repo)
    captured = capture_native_sources(managed_world_id="managed", principal=principal, prepared=context)
    catalog = build_native_body_catalog(context.authority, captured.members[0], text)
    assert [(row.section_id,row.line_start,row.line_end,row.char_start,row.char_end) for row in catalog.sections] == [
        (row.section_id,row.line_start,row.line_end,row.char_start,row.char_end) for row in expected]


def test_passage_identity_stays_on_selected_revision_after_later_admission(inspection):
    admit(inspection.lane)
    request = selection(inspection)
    original = inspection.client.post(PATH + "/read", json=request).json()
    admit(inspection.lane, "later", body="# Other\nNew text.\n")
    reopened = inspection.client.post(PATH + "/read", json=request).json()
    assert reopened["section_catalog"] == original["section_catalog"]
    assert reopened["scope"] == original["scope"]


@pytest.mark.parametrize("text", [" \r\n\t", "\x1c"])
def test_blank_native_source_remains_readable_without_section_selectors(inspection, text):
    admit(inspection.lane, body=text)
    response = inspection.client.post(PATH + "/read", json=selection(inspection))
    assert response.status_code == 200
    assert response.json()["source"]["body_text"] == text
    assert response.json()["section_catalog"] is None


@pytest.mark.parametrize(
    "copies,rebind,complete,expected",
    [(0, False, True, 409), (1, False, True, 200), (2, False, True, 409),
     (1, True, True, 409), (1, False, False, 409)],
)
def test_published_recap_requires_one_verified_match(
    inspection, monkeypatch, copies, rebind, complete, expected,
):
    receipt = admit(inspection.lane)
    binding = {
        "native_world_id": "world:test",
        "binding_version": inspection.lane.bound.binding_version,
    }
    bindings = iter([binding, {**binding, "binding_version": binding["binding_version"] + int(rebind)}])
    monkeypatch.setattr(service.native, "binding", lambda _: next(bindings))
    catalog = service.list_admitted_native_text_sources

    def catalog_with_matches(access):
        result = catalog(access)
        return replace(result, sources=result.sources * copies, complete=complete)

    monkeypatch.setattr(service, "list_admitted_native_text_sources", catalog_with_matches)
    monkeypatch.setattr(service, "source_display_metadata", lambda items, _: [{
        "kind": "recap", "status": "available", "origin_matches_current_metadata": True,
        "campaign_id": "campaign-a", "session_id": "session-1",
    } for item in items])
    body = {"managed_world_id": "managed", "campaign_id": "campaign-a", "session_id": "session-1"}
    response = inspection.client.post(PATH + "/published-recap", json=body)
    assert response.status_code == expected, response.text
    if expected == 200:
        packet = response.json()
        assert packet["scope"]["revision_id"] == receipt.published_revision_id
        assert packet["source"]["body_sha256"] == sha256(BODY.encode()).hexdigest()
    else:
        assert "body_text" not in response.text
    if rebind:
        assert response.json()["detail"]["code"] == "native_published_recap_binding_changed"
    if not complete:
        assert response.json()["detail"]["code"] == "native_published_recap_catalog_incomplete"


def test_body_only_skips_section_index_and_preserves_verified_source(inspection, monkeypatch):
    from application_state.agent_conversation import native_source_catalog

    admit(inspection.lane, body="# Scene\nLanterns.\n" * 100)
    request = selection(inspection)
    indexed = inspection.client.post(PATH + "/read", json=request)
    assert indexed.status_code == 200
    expected = indexed.json()
    assert expected["section_catalog"]["sections"]
    expected["section_catalog"] = None

    def unexpected(*args, **kwargs):
        pytest.fail("Build does not consume section offsets")

    monkeypatch.setattr(native_source_catalog, "section_catalog", unexpected)
    response = inspection.client.post(PATH + "/read", json={**request, "include_sections": False})
    assert response.status_code == 200
    assert response.json() == expected


@pytest.fixture
def span_inventory(inspection, monkeypatch):
    # Expose the PostgreSQL metadata contract over the memory fixture.
    view_type = type(inspection.lane.repo.open_native_source_view("world:test"))

    def metadata(view, keys):
        for artifact, revision, span in keys:
            stored = view.get_native_text_source(
                source_artifact_id=artifact, source_revision_id=revision, span_id=span)
            yield SimpleNamespace(artifact=stored.source_artifact, revision=stored.source_revision,
                                  proof=stored.span_proof, body_size=len(stored.body_bytes))

    monkeypatch.setattr(view_type, "get_native_span_metadata", metadata, raising=False)


@pytest.mark.usefixtures("span_inventory")
def test_coverage_distinguishes_history_whole_and_repeated_passages(inspection, monkeypatch):
    from apps.live_control_server.services import document_coverage as audit

    page = dict(document_id="page", revision=2, sha256=sha256(BODY.encode()).hexdigest(),
                document_class=None)
    origin = dict(namespace="dungeonbuddy.workspace-document-registry", object_id="page",
                  revision_id="registry-revision:2")
    admit(inspection.lane, "previous", origin=dict(origin, revision_id="registry-revision:1"))
    admit(inspection.lane, "current", origin=origin, spans=[dict(
        client_ref="whole", evidence_role="context", start_byte=0, end_byte=len(BODY.encode()),
        expected_slice_sha256=page["sha256"])])
    monkeypatch.setattr(audit, "saved_coordinates", lambda *args: ([page], []))
    response = inspection.client.post(PATH + "/coverage", json=SCOPE)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert "Éphanna" not in response.text
    row, = response.json()["documents"]
    assert len(row["current"]) == len(row["historical"]) == 1
    assert "whole_only" in row["issues"]
    admit(inspection.lane, "duplicate", origin=origin, multiple=True)
    result = inspection.client.post(PATH + "/coverage", json=SCOPE).json()
    assert "duplicate_current" in result["documents"][0]["issues"]
    complete, = [s for s in result["catalog"]["sources"] if s["passage_refs"] == 2]
    assert complete["covered_bytes"] == len(BODY.encode()) and complete["uncovered_bytes"] == 0


@pytest.mark.usefixtures("span_inventory")
def test_coverage_recap_requires_exact_producer_and_current_session(inspection, monkeypatch):
    from apps.live_control_server.integrations.dungeonmind.build_recap_origin import binding_digest
    from apps.live_control_server.services import document_coverage as audit

    page = dict(document_id="page", revision=4, sha256=sha256(BODY.encode()).hexdigest(),
                campaign="c", session=7, document_class="recap")
    links = []
    binding = dict(schema="dmb_build_recap_source_v1", mode="recap", document_id="page",
                   document_revision=4, content_sha256=page["sha256"], managed_world_id="managed",
                   native_world_id="world:test", campaign_id="c", session_id="session-7")
    artifact = f"artifact:recap:build:page:r4:{binding_digest(binding)}"
    admit(inspection.lane, "native", recap=True, multiple=True, origin=dict(
        namespace="dungeonbuddy.app-recap-source.v1", object_id=artifact, revision_id="saved"))
    monkeypatch.setattr(audit, "saved_coordinates", lambda *args: ([page], links))

    def read():
        return inspection.client.post(PATH + "/coverage", json=SCOPE).json()["documents"][0]

    assert read()["issues"] == ["no_verified_link"]
    links.append(dict(artifact=artifact, revision="saved", page_revision=4, campaign="c",
                      session="session-8", sha256=page["sha256"], document_id="page"))
    assert read()["issues"] == ["no_verified_link"]
    links[0]["session"] = "session-7"
    page["session"] = 8
    assert read()["issues"] == ["older_only"]
    page["session"] = 7
    assert read()["current"] == [0]
    page["document_class"] = "lore"
    packet = inspection.client.post(PATH + "/coverage", json=SCOPE).json()
    assert "classification_mismatch" not in packet["documents"][0]["issues"]
    catalog = packet["catalog"]
    verified = list(audit._verified_links("managed", "world:test", links))
    assert audit.current_page_refs([page], verified, catalog) == {"page": (0,)}
    assert audit.current_page_refs([page], [], catalog) is None
    for change in [dict(campaign="different"), dict(session=8)]:
        assert audit.current_page_refs([dict(page, **change)], verified, catalog) is None
    page["sha256"] = "0" * 64
    assert "digest_mismatch" in read()["issues"]


def test_coverage_excludes_guest_and_campaign(inspection):
    assert inspection.client.post(PATH + "/coverage", json=dict(
        SCOPE, scope_mode="campaign", campaign_id="c")).status_code == 409
    inspection.app.dependency_overrides[native_graph_explorer_dependency] = lambda: SimpleNamespace(
        role="gm", auth_method="hosted_guest")
    assert inspection.client.post(PATH + "/coverage", json=SCOPE).status_code == 403


@pytest.mark.parametrize("initial_owner", ["another", "owner"])
def test_coverage_static_grant_does_not_replace_ownership(inspection, monkeypatch, initial_owner):
    from apps.live_control_server.services import hosted_native_graph_access as access
    from apps.live_control_server.services import document_coverage as audit

    auth = access.hosted_auth
    monkeypatch.setattr(auth, "deployment_environment", lambda: auth.PRODUCTION_ENVIRONMENT)
    monkeypatch.setattr(auth, "auth_mode", lambda: auth.HOSTED_MODE)
    monkeypatch.setattr(auth, "hosted_world_access", lambda: {"managed": {"owner"}})
    monkeypatch.setattr(auth, "authorize_world_access", lambda *a, **kw: frozenset())
    inspected = []
    monkeypatch.setattr(access.catalog, "get_world_owner", lambda world: "another" if inspected else initial_owner)
    inspection.app.dependency_overrides[native_graph_explorer_dependency] = lambda: access.HostedOwnerGraphPrincipal(
        subject="hosted_dms:owner", dms_subject="owner", role="gm", auth_method="hosted_owner",
        managed_world_id="managed")

    def read(*args):
        inspected.append(True)
        return {"private": "withhold"}

    monkeypatch.setattr(audit, "coverage", read)
    response = inspection.client.post(PATH + "/coverage", json=SCOPE)
    assert response.status_code == 403 and "withhold" not in response.text
    assert bool(inspected) == (initial_owner == "owner")


@pytest.mark.usefixtures("span_inventory")
def test_page_membership_without_body_or_geometry(inspection, monkeypatch):
    from apps.live_control_server.integrations.dungeonmind import native_source_coverage
    from apps.live_control_server.services.document_coverage import current_page_refs
    from tests.test_native_corpus_source_access import GM

    registered(inspection, page=True)
    context, _ = service._pinned(SimpleNamespace(**SCOPE), GM)

    def forbidden(*args, **kwargs):
        pytest.fail("Membership opened source text or span geometry")

    view = type(context.access.source_view)
    monkeypatch.setattr(view, "get_native_text_source", forbidden, raising=False)
    monkeypatch.setattr(view, "get_native_span_metadata", forbidden)
    catalog = native_source_coverage.membership(context.access)
    page = dict(document_id=APP_REVISION, revision=2, sha256=sha256(BODY.encode()).hexdigest(),
                document_class="lore", session=None)
    assert current_page_refs([], [], catalog) == {}
    assert current_page_refs([page], [], catalog) == {APP_REVISION: (0,)}
    assert current_page_refs([page], [], dict(catalog, catalog_complete=False)) is None
    for change in [dict(revision=3), dict(sha256="0"*64), dict(session=3), dict(document_class="recap")]:
        assert current_page_refs([dict(page, **change)], [], catalog) is None
    source, = catalog["sources"]
    for change in [dict(authority="secondary"), dict(classification="other")]:
        assert current_page_refs([page], [], dict(catalog, sources=[dict(source, **change)])) is None
    assert current_page_refs([page], [], dict(catalog, sources=[source, source])) == {APP_REVISION: (0, 1)}
