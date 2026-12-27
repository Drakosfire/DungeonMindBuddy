"""Ordinary proposal routes, real disposable APP and actual Core/WK fixtures."""

import json
from copy import deepcopy
from dataclasses import replace
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.live_control_server.models.source_statement_proposals import ProposalRequest
from apps.live_control_server.services import source_statement_proposals as service
from apps.live_control_server.services import source_statements
from tests.application_state.database_fixture import (
    application_state_dsn as application_state_dsn,
)
from tests.test_source_statements import BODY, GM, NOW, _advance_record, advance, convert_statement_lane
from tests.test_source_statements import extension_lane as extension_lane
from tests.test_source_statements import lane as lane
from tests.test_source_statements import native_core_dsn as native_core_dsn
from tests.test_source_statements import postgres_lane as postgres_lane
from tests.test_source_statements import record_lane as record_lane

BATCH = {
    "contract": "qualified_source_handles_v3",
    "catalog_sha256": "TEST_CATALOG",
    "mentions": [
        {"mention_id": "a", "label": "A", "source_unit_ids": ["u1"]},
        {"mention_id": "b", "label": "B", "source_unit_ids": ["u1"]},
    ],
    "proposals": [
        {
            "proposal_id": "p1",
            "source_unit_ids": ["u1"],
            "context_unit_ids": [],
            "meaning": "B fled",
            "mode": "reported",
            "reporter_mention": "a",
            "referent_mentions": ["b"],
            "uncertainty": ["uncertain"],
            "qualifications": [{"key": "source_local", "value": "report only"}],
            "episode": "episode-1",
            "unresolved": ["native identities need review"],
        }
    ],
    "dispositions": [
        {
            "unit_id": "u1",
            "status": "proposed",
            "proposal_ids": ["p1"],
            "reason": "report",
        }
    ],
    "limitations": ["Extraction coverage is not established"],
}


def sent_body(packet):
    return "".join(unit["text"] for unit in packet["source_catalog"]["units"])


def retained_text(record):
    """Failed structured validation may retain the complete actual SDK response."""
    try:
        value = json.loads(record["raw_output"])
    except ValueError:
        return record["raw_output"]
    if isinstance(value, dict) and value.get("object") == "response":
        return "".join(
            part["text"]
            for item in value["output"]
            for part in item.get("content", [])
            if part["type"] == "output_text"
        )
    return record["raw_output"]


class Wire:
    def __init__(
        self,
        raw=None,
        failure=False,
        *,
        incomplete=False,
        output_tokens=100,
        refusal=False,
    ):
        self.requests = []
        self.raw = json.dumps(BATCH) if raw is None else raw
        outer = self

        class Transport(httpx.AsyncBaseTransport):
            async def handle_async_request(self, request):
                outer.requests.append(json.loads(request.content))
                if "TEST_CATALOG" in outer.raw:
                    packet = json.loads(outer.requests[-1]["input"][0]["content"])
                    outer.raw = outer.raw.replace(
                        "TEST_CATALOG", packet["source_catalog"]["catalog_sha256"]
                    )
                if failure:
                    raise httpx.ReadTimeout("synthetic unknown", request=request)
                return httpx.Response(
                    200,
                    request=request,
                    json={
                        "id": "resp_proposal",
                        "object": "response",
                        "created_at": 1,
                        "status": "incomplete" if incomplete else "completed",
                        "model": "gpt-6-luna",
                        "incomplete_details": {"reason": "max_output_tokens"}
                        if incomplete
                        else None,
                        "output": [
                            {
                                "type": "message",
                                "id": "msg_proposal",
                                "role": "assistant",
                                "status": "completed",
                                "content": [
                                    {"type": "refusal", "refusal": "synthetic refusal"}
                                ]
                                if refusal
                                else [
                                    {
                                        "type": "output_text",
                                        "text": outer.raw,
                                        "annotations": [],
                                    }
                                ],
                            }
                        ],
                        "usage": {
                            "input_tokens": 200,
                            "output_tokens": output_tokens,
                            "total_tokens": 200 + output_tokens,
                        },
                    },
                )

            async def aclose(self):
                pass

        self.transport = Transport()


def request_for(lane):
    s = lane.selection
    return ProposalRequest(
        operation_id=uuid4(),
        managed_world_id=s.managed_world_id,
        campaign_id=s.campaign_id,
        read_revision_id=s.expected_parent_revision_id,
        source_admission_id=s.source_admission_id,
        evidence_ref_id=s.evidence_ref_id,
        source_sha256=s.source_sha256,
    )


def client(monkeypatch, wire):
    from apps.live_control_server.routes import source_statements as routes
    from apps.live_control_server.services.agent_graph_auth import (
        native_graph_gm_dependency,
    )

    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-not-a-provider-key")
    original = service.produce

    async def produce(request, principal):
        return await original(request, principal, transport=wire.transport)

    monkeypatch.setattr(service, "produce", produce)
    app = FastAPI()
    app.include_router(routes.router)
    app.dependency_overrides[native_graph_gm_dependency] = lambda: GM
    from apps.live_control_server.services.hosted_native_graph_access import native_graph_explorer_dependency
    app.dependency_overrides[native_graph_explorer_dependency] = lambda: GM
    return TestClient(app)


def produce(c, lane):
    req = request_for(lane)
    response = c.post(
        "/api/live/source-statements/proposals", json=req.model_dump(mode="json")
    )
    assert response.status_code == 200, response.text
    return req, response.json()


def url(req):
    return f"/api/live/source-statements/proposals/{req.operation_id}?managed_world_id={req.managed_world_id}"


def review_body(lane, record):
    return {
        "decision_id": str(uuid4()),
        "expected_revision": record["revision"],
        "proposal_id": "p1",
        "selection": lane.selection.model_dump(mode="json"),
    }


def review_url(req):
    return f"/api/live/source-statements/proposals/{req.operation_id}/review?managed_world_id={req.managed_world_id}"


def test_routes_produce_reload_review_publish_and_replay(
    record_lane, application_state_dsn, monkeypatch
):
    lane = record_lane
    wire = Wire()
    with client(monkeypatch, wire) as c:
        req, record = produce(c, lane)
        assert record["state"] == "completed", record
        assert len(wire.requests) == 1
        assert [e["outcome"] for e in record["lifecycle"]] == [
            "sending",
            "response_received",
        ]
        assert retained_text(record) == wire.raw
        assert json.loads(record["wire"]) == wire.requests[0]
        sent = json.loads(wire.requests[0]["input"][0]["content"])
        assert sent_body(sent) == BODY
        assert {
            row["entity"]["entity_id"]
            for row in sent["world_identity_context"]["entities"]
        } == set(lane.ids.values())
        assert sent["authority"]["binding"]["native_world_id"] == req.managed_world_id
        assert c.get(url(req)).json() == record
        assert (
            c.post(
                "/api/live/source-statements/proposals",
                json=req.model_dump(mode="json"),
            ).json()
            == record
        )
        assert len(wire.requests) == 1
        body = review_body(lane, record)
        reviewed = c.post(review_url(req), json=body)
        assert reviewed.status_code == 200, reviewed.text
        decision = reviewed.json()
        packet = decision["prepared_packet"]
        from apps.live_control_server.models.source_statements import ConfirmStatement

        published = source_statements.confirm(
            ConfirmStatement(
                **{k: packet[k] for k in ("envelope", "prepared", "token")}
            ),
            GM,
        )
        _advance_record(lane)
        # Lost review acknowledgment returns exact packet after a native descendant.
        assert c.post(review_url(req), json=body).json() == decision
        read = source_statements.read_subject(
            managed_world_id=req.managed_world_id,
            campaign_id="c1",
            revision_id=published["result"]["receipt"]["published_revision_id"],
            entity_id=lane.ids["B"],
            principal=GM,
        )
        assert len(read["statements"]) == 1
        assert read["statements"][0]["payload"]["embedded_content_factive"] is False
        body["selection"]["meaning"] = "different interpretation"
        assert c.post(review_url(req), json=body).status_code == 409


@pytest.mark.parametrize(
    "raw",
    [
        "not JSON",
        '{"mentions":[],"mentions":[],"proposals":[],"limitations":[]}',
        json.dumps(
            {
                **BATCH,
                "proposals": [
                    {**BATCH["proposals"][0], "source_unit_ids": ["unknown"]}
                ],
            }
        ),
    ],
)
def test_original_bad_output_preserved_no_redispatch(
    lane, application_state_dsn, monkeypatch, raw
):
    wire = Wire(raw)
    with client(monkeypatch, wire) as c:
        req, record = produce(c, lane)
        assert record["state"] == "failed"
        assert retained_text(record) == wire.raw
        assert (
            c.post(
                "/api/live/source-statements/proposals",
                json=req.model_dump(mode="json"),
            ).json()
            == record
        )
        assert len(wire.requests) == 1
        assert (
            c.post(review_url(req), json=review_body(lane, record)).status_code == 409
        )


def test_undeclared_referent_and_reporter_retain_exact_failure_without_repair(
    lane, application_state_dsn, monkeypatch
):
    batch = deepcopy(BATCH)
    batch["proposals"][0]["referent_mentions"] = ["undeclared-item"]
    other = deepcopy(batch["proposals"][0])
    other.update(
        proposal_id="p2", referent_mentions=["b"], reporter_mention="undeclared-speaker"
    )
    batch["proposals"].append(other)
    batch["dispositions"][0]["proposal_ids"].append("p2")
    wire = Wire(json.dumps(batch))
    with client(monkeypatch, wire) as c:
        req, row = produce(c, lane)
        assert row["state"] == "failed" and row["result"] is None
        assert row["reviews"] == [] and row["review_eligibility"] == {}
        assert retained_text(row) == wire.raw
        prefix, details = row["failure"].split(": ", 1)
        assert prefix == "proposal_output_invalid"
        errors = json.loads(details)
        assert len(errors) == 1
        assert set(errors[0]) == {"type", "loc", "msg"}
        assert errors[0]["type"] == "value_error"
        assert json.loads(errors[0]["msg"].split("Unknown local mention: ", 1)[1]) == {
            "p1": ["undeclared-item"],
            "p2": ["undeclared-speaker"],
        }
        assert c.get(url(req)).json() == row
        assert (
            c.post(
                "/api/live/source-statements/proposals",
                json=req.model_dump(mode="json"),
            ).json()
            == row
        )
        assert c.post(review_url(req), json=review_body(lane, row)).status_code == 409
        assert len(wire.requests) == 1


def test_unknown_io_remains_nonretryable(lane, application_state_dsn, monkeypatch):
    wire = Wire(failure=True)
    with client(monkeypatch, wire) as c:
        req, record = produce(c, lane)
        assert record["state"] == "failed"
        assert "after_entry" in record["failure"]
        assert (
            c.post(
                "/api/live/source-statements/proposals",
                json=req.model_dump(mode="json"),
            ).json()
            == record
        )
        assert len(wire.requests) == 1


@pytest.mark.parametrize(
    "field,value",
    [
        ("campaign_id", "different"),
        ("source_sha256", "0" * 64),
        ("source_admission_id", "missing"),
    ],
)
def test_review_cannot_change_scope_or_source(
    lane, application_state_dsn, monkeypatch, field, value
):
    with client(monkeypatch, Wire()) as c:
        req, record = produce(c, lane)
        body = review_body(lane, record)
        body["selection"][field] = value
        assert c.post(review_url(req), json=body).status_code == 409


def test_stale_parent_and_explicit_descendant(record_lane, application_state_dsn, monkeypatch):
    lane = record_lane
    with client(monkeypatch, Wire()) as c:
        req, record = produce(c, lane)
        child = _advance_record(lane)
        body = review_body(lane, record)
        assert c.post(review_url(req), json=body).status_code == 409
        body["selection"]["expected_parent_revision_id"] = child
        response = c.post(review_url(req), json=body)
        assert response.status_code == 200, response.text


def test_owner_source_and_operation_conflicts(lane, application_state_dsn, monkeypatch):
    with client(monkeypatch, Wire()) as c:
        req, record = produce(c, lane)
        with pytest.raises(Exception, match="owner/World"):
            service.get(
                req.operation_id, req.managed_world_id, replace(GM, subject="other")
            )
        assert (
            c.get(url(req).replace(req.managed_world_id, "foreign")).status_code == 409
        )
        changed = req.model_dump(mode="json") | {"campaign_id": "other"}
        assert (
            c.post("/api/live/source-statements/proposals", json=changed).status_code
            == 409
        )
        bad = request_for(lane).model_dump(mode="json") | {"source_sha256": "0" * 64}
        assert (
            c.post("/api/live/source-statements/proposals", json=bad).status_code == 409
        )
        with pytest.raises(Exception):
            service.get(
                req.operation_id, req.managed_world_id, replace(GM, role="player")
            )
        assert record["reviews"] == []


def test_review_authorization_loss_before_persistence_keeps_operation_unchanged(
    record_lane, application_state_dsn, monkeypatch
):
    from fastapi import HTTPException

    from application_state.unit_of_work import unit_of_work
    from apps.live_control_server.services import hosted_native_graph_access as access

    lane = record_lane

    def stored_row(operation_id):
        with unit_of_work(application_state_dsn) as connection:
            return connection.execute(
                "SELECT to_jsonb(operation) FROM ingest.statement_proposal_operation "
                "AS operation WHERE operation_id=%s",
                (operation_id,),
            ).fetchone()[0]

    def native_authority():
        space = lane.world.world_id
        with lane.repo.record_database.transaction() as conn:
            return conn.execute(
                """SELECT (SELECT count(*) FROM dungeonmind.knowledge_revisions WHERE space_id=%s) AS revisions,
                          (SELECT count(*) FROM dungeonmind.knowledge_head_events WHERE space_id=%s) AS events,
                          (SELECT count(*) FROM dungeonmind.knowledge_publication_receipts WHERE space_id=%s) AS receipts""",
                (space, space, space),
            ).fetchone()

    with client(monkeypatch, Wire()) as c:
        req, record = produce(c, lane)
        assert record["state"] == "completed" and record["reviews"] == []
        before = stored_row(req.operation_id)
        native_before = native_authority()
        body = review_body(lane, record)
        allowed = access.require_explorer_access
        checks = []
        writing = False
        change = service.store.change

        def revoked(principal, world):
            if not writing:
                return allowed(principal, world)
            assert principal == GM and world == req.managed_world_id
            checks.append((principal.subject, world))
            raise HTTPException(403, detail={"code": "world_access_revoked"})

        def revoke_before_save(*args, **kwargs):
            nonlocal writing
            writing = True
            try:
                return change(*args, **kwargs)
            finally:
                writing = False

        with monkeypatch.context() as patch:
            patch.setattr(access, "require_explorer_access", revoked)
            patch.setattr(service.store, "change", revoke_before_save)
            denied = c.post(review_url(req), json=body)
        assert denied.status_code == 403, denied.text
        assert denied.json()["detail"]["code"] == "world_access_revoked"
        assert checks == [(GM.subject, req.managed_world_id)]
        assert stored_row(req.operation_id) == before
        assert service.store.read(req.operation_id, GM.subject, req.managed_world_id) == before["payload"]
        assert native_authority() == native_before

        accepted = c.post(review_url(req), json=body)
        assert accepted.status_code == 200, accepted.text
        after = stored_row(req.operation_id)
        assert after["payload"]["revision"] == record["revision"] + 1
        assert after["payload"]["reviews"] == [accepted.json()]
        assert accepted.json()["decision_id"] == body["decision_id"]
        assert native_authority() == native_before


def test_reviews_cas_does_not_return_losing_packet(
    record_lane, application_state_dsn, monkeypatch
):
    lane = record_lane
    with client(monkeypatch, Wire()) as c:
        req, record = produce(c, lane)
        first = review_body(lane, record)
        assert c.post(review_url(req), json=first).status_code == 200
        assert (
            c.post(review_url(req), json=review_body(lane, record)).status_code == 409
        )
        assert len(c.get(url(req)).json()["reviews"]) == 1


def test_review_rejects_wrong_clause_digest_and_foreign_endpoint(
    lane, application_state_dsn, monkeypatch
):
    with client(monkeypatch, Wire()) as c:
        req, record = produce(c, lane)
        body = review_body(lane, record)
        body["selection"]["end_byte"] -= 1
        assert c.post(review_url(req), json=body).status_code == 409
        body = review_body(lane, record)
        body["selection"]["referents"] = ["ent:missing"]
        assert c.post(review_url(req), json=body).status_code == 409
        assert c.get(url(req)).json()["reviews"] == []


def test_real_route_requires_authentication(monkeypatch):
    from apps.live_control_server.routes.source_statements import router

    monkeypatch.delenv("DMB_AGENT_GRAPH_AUTH_MODE", raising=False)
    app = FastAPI()
    app.include_router(router)
    with TestClient(app) as c:
        response = c.get(
            f"/api/live/source-statements/proposals/{uuid4()}?managed_world_id=private"
        )
        assert response.status_code == 503


@pytest.mark.parametrize(
    "change",
    [
        {"mode": "reported", "reporter_mention": None},
        {"referent_mentions": ["unknown"]},
        {"embedded_content_factive": True},
        {"qualifications": {}},
    ],
)
def test_proposal_cannot_erase_qualifications(change):
    from graph_memory.extraction.qualified_statement_proposals import parse
    from graph_memory.extraction.statement_source_catalog import catalog

    source = catalog(BODY, {})
    batch = deepcopy(BATCH)
    batch["catalog_sha256"] = source["catalog_sha256"]
    batch["proposals"][0].update(change)
    with pytest.raises(ValueError):
        parse(json.dumps(batch), source)


def source_lane(lane, body, *, partial=True):
    """An actual new synthetic source whose registered evidence is one clause."""
    from datetime import UTC, datetime
    from hashlib import sha256
    from types import SimpleNamespace

    from dungeonmind.application.vnext import publish_native_text_source_evidence
    from dungeonmind.contracts.vnext.native_source import NativeTextSourceAdmissionV1

    repo = lane.repo
    selected = lane.selection
    _, access, domain, profile = source_statements._context(
        repo, lane.world.world_id, selected.expected_parent_revision_id, "c1"
    )
    old = repo.get_native_source_admission_receipt(
        lane.world.world_id, selected.source_admission_id
    )
    material = access.source_view.get_native_text_source(
        source_artifact_id=old.source_artifact_id,
        source_revision_id=old.source_revision_id,
        span_id=old.bindings[0].span_id,
    )
    artifact = material.source_artifact
    admission = publish_native_text_source_evidence(
        repository=repo,
        domain_contract=domain,
        semantic_profile=profile,
        request=NativeTextSourceAdmissionV1(
            space_id=lane.world.world_id,
            admission_id="synthetic-partial-span-source",
            expected_parent_revision_id=selected.expected_parent_revision_id,
            created_at=datetime(2026, 10, 29, tzinfo=UTC),
            body_text=body,
            expected_body_sha256=sha256(body.encode()).hexdigest(),
            source_classification=artifact.source_classification,
            authority=artifact.authority,
            visibility=artifact.visibility,
            domain_metadata=list(artifact.domain_metadata),
            origin={
                "namespace": "synthetic-test",
                "object_id": "partial-source",
                "revision_id": sha256(body.encode()).hexdigest(),
            },
            spans=[
                {
                    "client_ref": "first-clause",
                    "evidence_role": "support",
                    "start_byte": 0,
                    "end_byte": selected.end_byte if partial else len(body.encode()),
                    "expected_slice_sha256": selected.clause_sha256
                    if partial
                    else sha256(body.encode()).hexdigest(),
                }
            ],
        ),
    )
    changed = selected.model_copy(
        update={
            "expected_parent_revision_id": admission.published_revision_id,
            "source_admission_id": admission.admission_id,
            "source_sha256": sha256(body.encode()).hexdigest(),
            "evidence_ref_id": admission.bindings[0].evidence_ref_id,
        }
    )
    return SimpleNamespace(
        repo=repo, world=lane.world, selection=changed, ids=lane.ids, meta=lane.meta
    )


@pytest.fixture
def partial_span_lane(lane):
    return source_lane(lane, BODY)


@pytest.mark.parametrize("kind", ["context", "cross_unit", "valid_narrowing"])
def test_review_requires_one_primary_unit(
    postgres_lane, application_state_dsn, monkeypatch, kind
):
    from hashlib import sha256

    body = BODY.splitlines(keepends=True)[0] + "\nContext only.\n"
    lane = convert_statement_lane(source_lane(postgres_lane, body, partial=False))
    batch = deepcopy(BATCH)
    batch["proposals"][0]["context_unit_ids"] = ["u2"]
    batch["dispositions"].append(
        {
            "unit_id": "u2",
            "status": "skipped",
            "proposal_ids": [],
            "reason": "context only",
        }
    )
    with client(monkeypatch, Wire(json.dumps(batch))) as c:
        req, row = produce(c, lane)
        assert row["state"] == "completed"
        review = review_body(lane, row)
        if kind != "valid_narrowing":
            start = (
                row["result"]["passages"]["p1"]["context"][0]["start_byte"]
                if kind == "context"
                else 0
            )
            review["selection"].update(
                start_byte=start,
                end_byte=len(body.encode()),
                clause_sha256=sha256(body.encode()[start:]).hexdigest(),
            )
        response = c.post(review_url(req), json=review)
        assert response.status_code == (200 if kind == "valid_narrowing" else 409), (
            response.text
        )
        if kind != "valid_narrowing":
            assert "one primary source unit" in response.text


def test_partial_evidence_allows_inspection_without_publication_widening(
    postgres_lane, application_state_dsn, monkeypatch
):
    from hashlib import sha256

    from application_state.statement_proposals import service as store

    lane = convert_statement_lane(source_lane(postgres_lane, BODY))
    second = BODY.splitlines(keepends=True)[1]
    batch = deepcopy(BATCH)
    batch["proposals"].append(
        {
            **batch["proposals"][0],
            "proposal_id": "p2",
            "meaning": "Another episode is described",
            "mode": "narrator",
            "reporter_mention": None,
            "episode": "episode-2",
        }
    )
    batch["dispositions"][0]["proposal_ids"].append("p2")
    wire = Wire(json.dumps(batch))
    before_head = lane.repo.get_head(lane.world.world_id)
    before_epoch = lane.repo.open_native_source_view(lane.world.world_id).epoch
    with client(monkeypatch, wire) as c:
        req, record = produce(c, lane)
        assert record["state"] == "completed", record
        sent = json.loads(wire.requests[0]["input"][0]["content"])
        assert sent_body(sent) == BODY
        assert "registered_evidence_extent" not in sent
        assert (
            record["review_eligibility"]["p1"]["status"]
            == "requires_explicit_clause_selection"
        )
        assert (
            record["review_eligibility"]["p2"]["status"]
            == "requires_explicit_clause_selection"
        )
        assert all(
            row["semantic_acceptance"] == "not_established"
            for row in record["review_eligibility"].values()
        )
        persisted = store.read(req.operation_id, GM.subject, req.managed_world_id)
        assert "review_eligibility" not in persisted
        assert c.get(url(req)).json() == record
        assert (
            c.post(
                "/api/live/source-statements/proposals",
                json=req.model_dump(mode="json"),
            ).json()
            == record
        )
        assert len(wire.requests) == 1
        assert (
            store.read(req.operation_id, GM.subject, req.managed_world_id) == persisted
        )
        outside = review_body(lane, record)
        outside["proposal_id"] = "p2"
        outside["selection"].update(
            start_byte=lane.selection.end_byte,
            end_byte=len(BODY.encode()),
            clause_sha256=sha256(second.encode()).hexdigest(),
        )
        refused = c.post(review_url(req), json=outside)
        assert refused.status_code == 409, refused.text
        assert "outside its admitted evidence span" in refused.text
        assert c.get(url(req)).json()["reviews"] == []
        inside = c.post(review_url(req), json=review_body(lane, record))
        assert inside.status_code == 200, inside.text
    assert lane.repo.get_head(lane.world.world_id) == before_head
    assert lane.repo.open_native_source_view(lane.world.world_id).epoch == before_epoch


@pytest.mark.parametrize(
    "bad_field,bad_value",
    [
        ("source_admission_id", "missing"),
        ("source_sha256", "0" * 64),
        ("managed_world_id", "foreign"),
    ],
)
def test_partial_source_bad_proof_refuses_before_claim_or_provider(
    partial_span_lane, application_state_dsn, monkeypatch, bad_field, bad_value
):
    from application_state.statement_proposals import service as store

    wire = Wire()
    lane = partial_span_lane
    req = request_for(lane)
    bad = req.model_dump(mode="json") | {bad_field: bad_value}
    with client(monkeypatch, wire) as c:
        assert (
            c.post("/api/live/source-statements/proposals", json=bad).status_code == 409
        )
    assert wire.requests == []
    assert store.read(req.operation_id, GM.subject, bad["managed_world_id"]) is None


def test_partial_source_visibility_denial_precedes_claim(
    partial_span_lane, application_state_dsn, monkeypatch
):
    from application_state.statement_proposals import service as store

    lane = partial_span_lane
    original = source_statements._context

    def no_audience(*args, **kwargs):
        read, access, domain, profile = original(*args, **kwargs)
        return read, replace(access, audience_labels=frozenset()), domain, profile

    monkeypatch.setattr(source_statements, "_context", no_audience)
    wire = Wire()
    req = request_for(lane)
    with client(monkeypatch, wire) as c:
        assert (
            c.post(
                "/api/live/source-statements/proposals",
                json=req.model_dump(mode="json"),
            ).status_code
            == 409
        )
    assert wire.requests == []
    assert store.read(req.operation_id, GM.subject, req.managed_world_id) is None


def test_corrupt_native_body_never_becomes_proposal_input(
    partial_span_lane, application_state_dsn, monkeypatch
):
    from application_state.statement_proposals import service as store

    lane = partial_span_lane
    receipt = lane.repo.get_native_source_admission_receipt(
        lane.world.world_id, lane.selection.source_admission_id
    )
    key = (lane.world.world_id, receipt.source_artifact_id)
    # Fault injection into actual repository: Core must reject its stale fingerprint.
    lane.repo._native_records[key] = replace(
        lane.repo._native_records[key], body=b"corrupt"
    )
    req, wire = request_for(lane), Wire()
    with client(monkeypatch, wire) as c:
        response = c.post(
            "/api/live/source-statements/proposals", json=req.model_dump(mode="json")
        )
        assert response.status_code == 409, response.text
    assert wire.requests == []
    assert store.read(req.operation_id, GM.subject, req.managed_world_id) is None


def test_unit_eligibility_is_a_derived_view_not_clause_acceptance():
    from graph_memory.extraction.qualified_statement_proposals import parse
    from graph_memory.extraction.statement_source_catalog import catalog

    source = catalog(BODY, {})
    batch = deepcopy(BATCH) | {"catalog_sha256": source["catalog_sha256"]}
    original = {"result": parse(json.dumps(batch), source)}
    before = deepcopy(original)
    view = service._view(original, [{"evidence_ref_id": "ev:unit", "start_byte": 0, "end_byte": 5}])
    assert original == before
    offered = view["review_eligibility"]["p1"]
    assert offered["status"] == "requires_explicit_clause_selection"
    assert offered["candidate_extents"] == [
        {"unit_id": "u1", "evidence_ref_id": "ev:unit", "start_byte": 0, "end_byte": 5}
    ]
    assert offered["semantic_acceptance"] == "not_established"


def test_producer_budget_does_not_mutate_answer_policy(monkeypatch):
    from apps.live_control_server.services import agent_turn_service

    original = agent_turn_service._policy_request_budget()
    monkeypatch.setattr(agent_turn_service, "_policy_request_budget", lambda: original)
    assert service._producer_budget() == original
    assert original["outputReserveTokens"] == 0
    assert original["contextLimitTokens"] is None


def test_completed_output_beyond_old_limit_persists_exactly(
    lane, application_state_dsn, monkeypatch
):
    batch = deepcopy(BATCH)
    # SDK fixture usage represents output above the old ceiling, not a live-model measurement.
    batch["limitations"] = ["synthetic coverage caveat " * 9000]
    wire = Wire(json.dumps(batch), output_tokens=9000)
    with client(monkeypatch, wire) as c:
        req, record = produce(c, lane)
        assert record["state"] == "completed", record
        assert "max_output_tokens" not in wire.requests[0]
        assert sent_body(json.loads(wire.requests[0]["input"][0]["content"])) == BODY
        assert retained_text(record) == wire.raw
        expected = json.loads(wire.raw)
        expected["proposals"][0]["qualifications"] = {
            pair["key"]: pair["value"]
            for pair in expected["proposals"][0]["qualifications"]
        }
        assert record["result"]["batch"] == expected
        assert c.get(url(req)).json() == record
        assert len(wire.requests) == 1


def test_old_incomplete_operation_replay_after_budget_change(
    lane, application_state_dsn, monkeypatch
):
    current = service._producer_budget
    monkeypatch.setattr(
        service, "_producer_budget", lambda: current() | {"outputReserveTokens": 8192}
    )
    wire = Wire('{"mentions":[', incomplete=True, output_tokens=8192)
    with client(monkeypatch, wire) as c:
        req, record = produce(c, lane)
        assert record["state"] == "failed"
        raw = json.loads(record["raw_output"])
        assert raw["status"] == "incomplete"
        assert raw["incomplete_details"]["reason"] == "max_output_tokens"
        assert raw["usage"]["output_tokens"] == 8192
        assert json.loads(record["wire"])["max_output_tokens"] == 8192
        assert record["result"] is None
        monkeypatch.setattr(service, "_producer_budget", current)
        assert service._producer_budget()["outputReserveTokens"] == 0
        assert (
            c.post(
                "/api/live/source-statements/proposals",
                json=req.model_dump(mode="json"),
            ).json()
            == record
        )
        assert c.get(url(req)).json() == record
        assert len(wire.requests) == 1


@pytest.mark.parametrize(
    "change",
    [
        {"model": "unverified"},
        {"provider": "unverified"},
        {"contextLimitTokens": 1},
        {"maxProviderRequestBytes": 1},
    ],
)
def test_unverified_or_oversized_producer_refuses_before_transport(
    lane, application_state_dsn, monkeypatch, change
):
    from apps.live_control_server.services import agent_turn_service

    original = agent_turn_service._policy_request_budget()
    monkeypatch.setattr(
        agent_turn_service, "_policy_request_budget", lambda: original | change
    )
    wire = Wire()
    with client(monkeypatch, wire) as c:
        _, record = produce(c, lane)
        assert record["state"] == "failed"
        assert record["failure"] == "proposal_generation_not_dispatched"
        assert record["wire"] is None
        assert record["result"] is None
        assert wire.requests == []


def test_prepared_output_budget_drift_refuses_before_transport(
    lane, application_state_dsn, monkeypatch
):
    import generationengine

    original = generationengine.TextRequest
    monkeypatch.setattr(
        generationengine,
        "TextRequest",
        lambda **kwargs: original(**(kwargs | {"max_output_tokens": 8192})),
    )
    wire = Wire()
    with client(monkeypatch, wire) as c:
        _, record = produce(c, lane)
        assert record["state"] == "failed"
        assert record["failure"] == "proposal_generation_not_dispatched"
        assert record["wire"] is None
        assert wire.requests == []


def test_forged_catalog_commitment_fails_without_repair(
    lane, application_state_dsn, monkeypatch
):
    batch = deepcopy(BATCH) | {"catalog_sha256": "0" * 64}
    wire = Wire(json.dumps(batch))
    with client(monkeypatch, wire) as c:
        _, record = produce(c, lane)
        assert record["state"] == "failed"
        assert record["result"] is None
        assert retained_text(record) == wire.raw


@pytest.mark.parametrize("entered", [True, False])
@pytest.mark.parametrize("history", ["literal_v1", "handles_v2"])
def test_historical_failed_contract_replays_without_current_rendering(
    lane, application_state_dsn, monkeypatch, entered, history
):
    from application_state.statement_proposals import service as store
    from graph_memory.extraction.qualified_statement_proposals import canonical

    req = request_for(lane)
    _, _, old_input, _ = service._acquire(req, GM)
    if history == "handles_v2":
        old_input = service._render(old_input) | {
            "contract": "qualified_source_handles_v2"
        }
    old_input["output_schema"] = {"title": "Original frozen output schema"}
    row, _ = store.claim(
        req.operation_id, GM.subject, req.model_dump(mode="json"), old_input
    )
    if entered:
        wire = canonical(
            {
                "input": [{"role": "user", "content": canonical(old_input)}],
                "instructions": "original literal-copy prompt",
                "max_output_tokens": 8192,
            }
        )
        row = store.change(row, state="entered", wire=wire)
    failed = store.change(
        row,
        state="failed",
        raw_output="original nonliteral output",
        failure="original_failure",
    )

    def no_render(*args):
        raise AssertionError("Historical failure must not use current rendering")

    monkeypatch.setattr(service, "_render", no_render)
    transport = Wire()
    with client(monkeypatch, transport) as c:
        assert c.get(url(req)).json() == failed | {"review_eligibility": {}}
        assert c.post(
            "/api/live/source-statements/proposals", json=req.model_dump(mode="json")
        ).json() == failed | {"review_eligibility": {}}
    assert transport.requests == []
    assert store.read(req.operation_id, GM.subject, req.managed_world_id) == failed


@pytest.mark.parametrize("tamper", ["result", "input", "wire"])
def test_stored_result_and_wire_input_tampering_refuse(
    lane, application_state_dsn, monkeypatch, tamper
):
    from psycopg.types.json import Jsonb

    from application_state.unit_of_work import unit_of_work

    with client(monkeypatch, Wire()) as c:
        req, row = produce(c, lane)
        with unit_of_work(application_state_dsn) as conn:
            if tamper == "result":
                changed = deepcopy(row["result"])
                changed["passages"]["p1"]["primary"][0]["text"] = "altered"
                conn.execute(
                    "UPDATE ingest.statement_proposal_operation SET payload=jsonb_set(payload,'{result}',%s) WHERE operation_id=%s",
                    (Jsonb(changed), req.operation_id),
                )
            elif tamper == "input":
                changed = deepcopy(row["input"])
                changed["source_catalog"]["units"][0]["text"] = "altered"
                conn.execute(
                    "UPDATE ingest.statement_proposal_operation SET payload=jsonb_set(payload,'{input}',%s) WHERE operation_id=%s",
                    (Jsonb(changed), req.operation_id),
                )
            else:
                from hashlib import sha256

                changed = json.loads(row["wire"])
                changed["input"] = []
                raw = json.dumps(changed)
                conn.execute(
                    "UPDATE ingest.statement_proposal_operation SET payload=jsonb_set(jsonb_set(payload,'{wire}',%s),'{wire_digest}',%s) WHERE operation_id=%s",
                    (
                        Jsonb(raw),
                        Jsonb(sha256(raw.encode()).hexdigest()),
                        req.operation_id,
                    ),
                )
        assert c.get(url(req)).status_code == 409


def test_review_narrows_same_unit_but_conflicting_clause_meaning_refuses(
    record_lane, application_state_dsn, monkeypatch
):
    lane = record_lane
    batch = deepcopy(BATCH)
    batch["proposals"].append(
        batch["proposals"][0]
        | {"proposal_id": "p2", "meaning": "another interpretation"}
    )
    batch["dispositions"][0]["proposal_ids"].append("p2")
    with client(monkeypatch, Wire(json.dumps(batch))) as c:
        req, row = produce(c, lane)
        # The host passage includes BOTH lines, while explicit review narrows to line one.
        assert row["result"]["passages"]["p1"]["primary"][0]["text"] == BODY
        body = review_body(lane, row)
        first = c.post(review_url(req), json=body)
        assert first.status_code == 200, first.text
        packet = first.json()["prepared_packet"]
        from apps.live_control_server.models.source_statements import ConfirmStatement

        source_statements.confirm(
            ConfirmStatement(
                **{k: packet[k] for k in ("envelope", "prepared", "token")}
            ),
            GM,
        )
        updated = c.get(url(req)).json()
        other = review_body(lane, updated)
        other["proposal_id"] = "p2"
        other["selection"]["meaning"] = "conflicting interpretation"
        other["selection"]["expected_parent_revision_id"] = lane.repo.get_head(
            lane.world.world_id
        ).head_revision_id
        response = c.post(review_url(req), json=other)
        assert response.status_code == 409, response.text


def test_actual_prepared_native_schema_expresses_reporter_dependency(
    lane, application_state_dsn, monkeypatch
):
    from generationengine.utils.schema_utils import make_schema_strict
    from jsonschema import Draft202012Validator

    wire = Wire()
    with client(monkeypatch, wire) as c:
        _, row = produce(c, lane)
        assert row["state"] == "completed"
    native = wire.requests[0]["text"]["format"]
    assert native == {
        "type": "json_schema",
        "name": service.SCHEMA_NAME,
        "schema": make_schema_strict(
            service._provider_schema(row["input"]["output_schema"])
        ),
        "strict": True,
    }
    schema = native["schema"]
    assert schema["type"] == "object" and "anyOf" not in schema
    assert len(schema["properties"]["proposals"]["items"]["anyOf"]) == 2

    def closed(value):
        if isinstance(value, dict):
            if value.get("type") == "object":
                assert value["additionalProperties"] is False
                assert set(value["required"]) == set(value["properties"])
            for child in value.values():
                closed(child)
        elif isinstance(value, list):
            for child in value:
                closed(child)

    closed(schema)
    original = json.loads(wire.raw)
    validator = Draft202012Validator(schema)
    assert not list(validator.iter_errors(original))
    original["proposals"][0]["reporter_mention"] = None
    assert list(validator.iter_errors(original))
    for mode in ("narrator", "uncertain"):
        original["proposals"][0]["mode"] = mode
        assert not list(validator.iter_errors(original))


def test_reported_null_refuses_before_host_parser_without_repair(
    lane, application_state_dsn, monkeypatch
):
    batch = deepcopy(BATCH)
    batch["proposals"][0]["reporter_mention"] = None
    wire = Wire(json.dumps(batch))

    from unittest.mock import Mock

    forbidden = Mock(
        side_effect=AssertionError("GE schema must reject this before host parsing")
    )
    monkeypatch.setattr(service, "parse", forbidden)
    with client(monkeypatch, wire) as c:
        req, row = produce(c, lane)
        assert row["state"] == "failed" and row["result"] is None
        assert retained_text(row) == wire.raw
        assert c.get(url(req)).json() == row
        assert (
            c.post(
                "/api/live/source-statements/proposals",
                json=req.model_dump(mode="json"),
            ).json()
            == row
        )
        assert len(wire.requests) == 1
        forbidden.assert_not_called()


@pytest.mark.parametrize(
    "change",
    [
        "duplicate",
        "blank_key",
        "blank_value",
        "unknown_reporter",
        "empty_reporter",
        "blank_reporter",
    ],
)
def test_structurally_valid_output_still_requires_host_qualification_and_identity_checks(
    lane, application_state_dsn, monkeypatch, change
):
    batch = deepcopy(BATCH)
    proposal = batch["proposals"][0]
    if change == "duplicate":
        proposal["qualifications"].append({"key": "source_local", "value": "different"})
    elif change == "blank_key":
        proposal["qualifications"][0]["key"] = " "
    elif change == "blank_value":
        proposal["qualifications"][0]["value"] = " "
    elif change in {"empty_reporter", "blank_reporter"}:
        proposal.update(
            mode="narrator", reporter_mention="" if change == "empty_reporter" else " "
        )
    else:
        proposal["reporter_mention"] = "unknown"
    wire = Wire(json.dumps(batch))
    with client(monkeypatch, wire) as c:
        _, row = produce(c, lane)
        assert row["state"] == "failed" and row["result"] is None
        assert retained_text(row) == wire.raw and len(wire.requests) == 1


@pytest.mark.parametrize(
    "mode,reporter",
    [("reported", "a"), ("narrator", None), ("uncertain", None), ("narrator", "a")],
)
def test_lossless_qualification_materialization_and_attribution_shapes(
    lane, application_state_dsn, monkeypatch, mode, reporter
):
    batch = deepcopy(BATCH)
    pairs = [
        {"key": "source_local", "value": "report only"},
        {"key": "wording é", "value": "exact qualifier\nwith line break"},
    ]
    batch["proposals"][0].update(
        mode=mode, reporter_mention=reporter, qualifications=pairs
    )
    wire = Wire(json.dumps(batch, ensure_ascii=False))
    with client(monkeypatch, wire) as c:
        req, row = produce(c, lane)
        assert row["state"] == "completed", row
        assert json.loads(row["raw_output"])["proposals"][0]["qualifications"] == pairs
        assert row["result"]["batch"]["proposals"][0]["qualifications"] == {
            pair["key"]: pair["value"] for pair in pairs
        }
        assert c.get(url(req)).json() == row
        assert len(wire.requests) == 1


@pytest.mark.parametrize("change", ["missing", "schema", "name", "not_strict"])
def test_prepared_native_format_drift_refuses_before_transport(
    lane, application_state_dsn, monkeypatch, change
):
    import generationengine

    original = generationengine.TextRequest

    def changed(**kwargs):
        if change == "missing":
            kwargs["json_schema"] = None
        elif change == "schema":
            kwargs["json_schema"] = {
                "type": "object",
                "properties": {},
                "required": [],
                "additionalProperties": False,
            }
        elif change == "name":
            kwargs["schema_name"] = "other"
        else:
            kwargs["json_object"] = True
        return original(**kwargs)

    monkeypatch.setattr(generationengine, "TextRequest", changed)
    wire = Wire()
    with client(monkeypatch, wire) as c:
        _, row = produce(c, lane)
        assert row["state"] == "failed" and row["wire"] is None
        assert row["failure"] == "proposal_generation_not_dispatched"
        assert not wire.requests


def test_refusal_retains_actual_sdk_response_and_never_retries(
    lane, application_state_dsn, monkeypatch
):
    wire = Wire(refusal=True)
    with client(monkeypatch, wire) as c:
        req, row = produce(c, lane)
        assert row["state"] == "failed" and row["result"] is None
        sdk = json.loads(row["raw_output"])
        assert sdk["output"][0]["content"][0] == {
            "type": "refusal",
            "refusal": "synthetic refusal",
        }
        assert (
            c.post(
                "/api/live/source-statements/proposals",
                json=req.model_dump(mode="json"),
            ).json()
            == row
        )
        assert len(wire.requests) == 1


ROOT_ORDER = [
    "contract", "catalog_sha256", "mentions", "proposals", "dispositions", "limitations"
]


def test_actual_wire_preserves_dependency_order_after_jsonb_reload(
    lane, application_state_dsn, monkeypatch
):
    from generationengine.utils.schema_utils import make_schema_strict

    from application_state.statement_proposals import service as store

    original_claim = store.claim

    def reloaded_claim(key, owner, intent, packet):
        record, fresh = original_claim(key, owner, intent, packet)
        reloaded = store.read(key, owner, intent["managed_world_id"])
        assert list(reloaded["input"]["output_schema"]["properties"]) != ROOT_ORDER
        # Exercise actual dispatch with the schema mapping order read from JSONB.
        packet["output_schema"] = deepcopy(reloaded["input"]["output_schema"])
        return record, fresh

    monkeypatch.setattr(store, "claim", reloaded_claim)
    wire = Wire()
    with client(monkeypatch, wire) as c:
        req, row = produce(c, lane)
        assert row["state"] == "completed"
        stored = store.read(req.operation_id, GM.subject, req.managed_world_id)
        assert stored["input"] == row["input"]
        schema = wire.requests[0]["text"]["format"]["schema"]
        assert list(schema["properties"]) == ROOT_ORDER
        assert schema["required"] == ROOT_ORDER
        assert json.loads(stored["wire"])["text"]["format"]["schema"]["required"] == ROOT_ORDER
        assert list(json.loads(stored["wire"])["text"]["format"]["schema"]["properties"]) == ROOT_ORDER
        original = stored["input"]["output_schema"]
        reversed_mapping = deepcopy(original)
        reversed_mapping["properties"] = dict(reversed(list(original["properties"].items())))
        for frozen in (original, reversed_mapping, json.loads(service.canonical(original))):
            projected = service._provider_schema(frozen)
            assert list(projected["properties"]) == ROOT_ORDER
            # Only root key order changes; nested schema and all constraints are identical.
            assert projected == original
            previous = make_schema_strict(json.loads(service.canonical(original)))
            assert {k: v for k, v in schema.items() if k != "required"} == {
                k: v for k, v in previous.items() if k != "required"
            }
            assert set(schema["required"]) == set(previous["required"])
            for name, definition in schema["$defs"].items():
                prior = previous["$defs"][name]
                assert list(definition.get("properties", {})) == list(prior.get("properties", {}))
                assert definition.get("required") == prior.get("required")
        assert c.get(url(req)).json() == row
        assert c.post("/api/live/source-statements/proposals",json=req.model_dump(mode="json")).json() == row
        assert len(wire.requests) == 1


@pytest.mark.parametrize("change", ["duplicate", "missing", "unknown", "reordered"])
def test_malformed_declared_schema_order_refuses(change):
    schema = service.ProposalBatch.model_json_schema()
    if change == "duplicate":
        schema["required"].append(schema["required"][0])
    elif change == "missing":
        schema["required"].pop()
    elif change == "unknown":
        schema["properties"]["extra"] = {"type":"string"}
    else:
        schema["required"].reverse()
    with pytest.raises(ValueError, match="root schema order"):
        service._provider_schema(schema)


def test_property_only_wire_reordering_refuses_before_transport(
    lane, application_state_dsn, monkeypatch
):
    from apps.live_control_server.services.plan_jev_writer import PlanWriterProvider

    original = PlanWriterProvider._request_kwargs
    seen = []
    def reordered(self, call, *, streaming=False):
        options = original(self, call, streaming=streaming)
        schema = options["text"]["format"]["schema"]
        before = deepcopy(schema)
        schema["properties"] = dict(sorted(schema["properties"].items()))
        assert schema == before  # Schema/dict equality alone misses this fault.
        assert list(schema["properties"]) != ROOT_ORDER
        assert schema["required"] == ROOT_ORDER
        seen.append(True)
        return options

    monkeypatch.setattr(PlanWriterProvider, "_request_kwargs", reordered)
    wire = Wire()
    with client(monkeypatch, wire) as c:
        req, row = produce(c, lane)
        assert seen and not wire.requests
        assert row["state"] == "failed" and row["wire"] is None
        assert row["failure"] == "proposal_generation_not_dispatched"
        assert row["raw_output"] is None and row["result"] is None
        assert c.get(url(req)).json() == row


def test_changed_schema_sequence_retains_failure_without_dispatch(
    lane, application_state_dsn, monkeypatch
):
    original = service._render
    def changed(material):
        packet = original(material)
        packet["output_schema"]["required"].reverse()
        return packet
    monkeypatch.setattr(service, "_render", changed)
    wire = Wire()
    with client(monkeypatch, wire) as c:
        req, row = produce(c, lane)
        assert row["state"] == "failed" and row["wire"] is None
        assert row["failure"] == "proposal_generation_not_dispatched"
        assert not wire.requests
        assert c.get(url(req)).json() == row


@pytest.mark.parametrize("postgres_lane", [{"narrow": True}], indirect=True)
@pytest.mark.parametrize("wrong_root", [False, True])
def test_original_proposal_review_with_extension_proof(
    postgres_lane, application_state_dsn, monkeypatch, wrong_root,
):
    lane = postgres_lane
    from hashlib import sha256

    from dungeonmind.application.vnext import publish_native_text_source_evidence
    from dungeonmind.contracts.vnext.native_source import NativeTextSourceAdmissionV1

    from apps.live_control_server.models.source_statements import ConfirmStatement
    from graph_memory.vnext.domain_runtime import (
        GM_LABEL,
        dungeonbuddy_dnd5e_custom_predicate_profile,
        dungeonbuddy_world_domain_contract,
    )
    from tests.test_source_statements import extension_request, extension_selection

    # Extraction is retained on its ORIGINAL admission and read revision. It is
    # never regenerated from the extension, and the private wire is synthetic.
    wire = Wire()
    with client(monkeypatch, wire) as c:
        req, record = produce(c, lane)
        original_intent = deepcopy(record["intent"])
        original_raw = record["raw_output"]
        request = extension_request(lane)
        if wrong_root:
            # Same World AND same body, but a different immutable source root.
            root = publish_native_text_source_evidence(
                repository=lane.repo,
                domain_contract=dungeonbuddy_world_domain_contract(),
                semantic_profile=dungeonbuddy_dnd5e_custom_predicate_profile(),
                request=NativeTextSourceAdmissionV1(
                    space_id=lane.world.world_id, admission_id="another-root",
                    expected_parent_revision_id=lane.repo.get_head(lane.world.world_id).head_revision_id,
                    created_at=NOW,
                    body_text=BODY, expected_body_sha256=sha256(BODY.encode()).hexdigest(),
                    source_classification="dungeonbuddy.source:worldbuilding",
                    authority="primary", visibility={"kind": "labels_any", "labels": [GM_LABEL]},
                    origin={"namespace": "test.document", "object_id": "different", "revision_id": "1"},
                    spans=[{"client_ref": "first", "evidence_role": "support", "start_byte": 0,
                            "end_byte": 1, "expected_slice_sha256": sha256(BODY.encode()[:1]).hexdigest()}],
                ),
            )
            request = request.model_copy(update={
                "original_admission_id": root.admission_id,
                "source_artifact_id": root.source_artifact_id, "source_revision_id": root.source_revision_id,
                "expected_parent_revision_id": root.published_revision_id,
                "expected_source_authority_epoch": lane.repo.open_native_source_view(lane.world.world_id).epoch,
            })
        receipt = source_statements.extend_source_evidence(request, GM)["receipt"]
        lane.selection = extension_selection(lane, receipt)
        convert_statement_lane(lane)
        body = review_body(lane, record)
        head = lane.repo.get_head(lane.world.world_id)
        reviewed = c.post(review_url(req), json=body)
        if wrong_root:
            assert reviewed.status_code == 409, reviewed.text
            assert "another original source" in reviewed.text
            assert lane.repo.get_head(lane.world.world_id) == head
            assert c.get(url(req)).json()["reviews"] == []
            return
        assert reviewed.status_code == 200, reviewed.text
        decision = reviewed.json()
        packet = ConfirmStatement(**{k: decision["prepared_packet"][k] for k in ("envelope", "prepared", "token")})
        assert packet.envelope["payload"]["proof"]["source_evidence_extension_id"] == request.extension_id
        published = source_statements.confirm(packet, GM)
        assert published["status"] == "committed"
        _advance_record(lane)
        assert c.post(review_url(req), json=body).json() == decision
        assert source_statements.confirm(packet, GM)["recovered"]
        read = source_statements.read_subject(
            managed_world_id=req.managed_world_id, campaign_id=req.campaign_id,
            revision_id=lane.repo.get_head(lane.world.world_id).head_revision_id,
            entity_id=lane.ids["B"], principal=GM,
        )
        assert len(read["statements"]) == 1
        assert read["statements"][0]["payload"] == packet.envelope["payload"]
        retained = c.get(url(req)).json()
        assert retained["intent"] == original_intent
        assert retained["raw_output"] == original_raw and len(wire.requests) == 1


@pytest.mark.parametrize("postgres_lane", [{"narrow": True}], indirect=True)
def test_recovered_review_requires_exact_proof_on_replay(postgres_lane, monkeypatch):
    from tests.test_source_statements import commit, extension_request, extension_selection

    lane = postgres_lane
    wire = Wire()
    with client(monkeypatch, wire) as api:
        req, record = produce(api, lane)
        extra = source_statements.extend_source_evidence(extension_request(lane), GM)["receipt"]
        lane.selection = extension_selection(lane, extra)
        _, saved = commit(lane)
        convert_statement_lane(lane)
        body = review_body(lane, record)
        response = api.post(review_url(req), json=body)
        assert response.status_code == 200, response.text
        assert response.json()["prepared_packet"] == {**saved, "recovered": True}
        assert api.post(review_url(req), json=body).json() == response.json()

        # A decision from a prior implementation may have valid individual
        # digests but disagree about which evidence was actually confirmed.
        stored = service.store.read(req.operation_id, GM.subject, req.managed_world_id)
        review, = stored["reviews"]
        packet = review["prepared_packet"]
        packet["result"]["bundle"]["payload"]["proof"]["evidence_ref_id"] = "other"
        review["packet_digest"] = service.digest(packet)
        monkeypatch.setattr(service.store, "read", lambda *_: stored)
        for refused in (api.get(url(req)), api.post(review_url(req), json=body)):
            assert refused.status_code == 409 and "another evidence proof" in refused.text
            assert lane.selection.meaning not in refused.text
        assert len(wire.requests) == 1


@pytest.mark.parametrize("competing_save", ["before_review", "before_confirmation"])
@pytest.mark.parametrize("postgres_lane", [{"narrow": True}], indirect=True)
def test_recovery_cannot_store_another_admission_for_the_same_document(
    postgres_lane, application_state_dsn, monkeypatch, competing_save
):
    from dungeonmind.application.vnext import publish_native_text_source_evidence
    from dungeonmind.contracts.vnext.native_source import NativeTextSourceAdmissionV1
    from graph_memory.vnext.domain_runtime import (
        GM_LABEL, dungeonbuddy_dnd5e_custom_predicate_profile, dungeonbuddy_world_domain_contract,
    )
    from tests.test_source_statements import _commit_record, commit, extension_request, extension_selection

    lane = postgres_lane
    space = lane.world.world_id
    first = lane.selection
    root = lane.repo.get_native_source_admission_receipt(space, first.source_admission_id)
    extra = source_statements.extend_source_evidence(extension_request(lane), GM)["receipt"]
    competing = extension_selection(lane, extra)
    if competing_save == "before_review":
        lane.selection = competing
        commit(lane)

    # A second admission preserves the document identity, bytes and meaning.
    # A different source revision and span still require their own proof.
    other = publish_native_text_source_evidence(
        repository=lane.repo, domain_contract=dungeonbuddy_world_domain_contract(),
        semantic_profile=dungeonbuddy_dnd5e_custom_predicate_profile(),
        request=NativeTextSourceAdmissionV1(
            space_id=space, admission_id="other-root",
            expected_parent_revision_id=lane.repo.get_head(space).head_revision_id,
            created_at=NOW, body_text=BODY, expected_body_sha256=first.source_sha256,
            source_classification="dungeonbuddy.source:worldbuilding",
            authority="primary", visibility={"kind": "labels_any", "labels": [GM_LABEL]},
            origin=root.origin.model_copy(update={"revision_id": "2"}),
            spans=[{"client_ref": "first", "evidence_role": "support", "start_byte": 0,
                    "end_byte": first.end_byte, "expected_slice_sha256": first.clause_sha256}],
        ),
    )
    lane.selection = first.model_copy(update={
        "expected_parent_revision_id": other.published_revision_id,
        "source_admission_id": other.admission_id, "evidence_ref_id": other.bindings[0].evidence_ref_id,
    })
    wire = Wire()
    with client(monkeypatch, wire) as api:
        req, record = produce(api, lane)
        request = extension_request(lane).model_copy(update={"extension_id": "extension:other"})
        added = source_statements.extend_source_evidence(request, GM)["receipt"]
        lane.selection = extension_selection(lane, added)
        convert_statement_lane(lane)
        head = lane.repo.get_head(space)
        response = api.post(review_url(req), json=review_body(lane, record))
        if competing_save == "before_confirmation":
            assert response.status_code == 200, response.text
            decision = response.json()
            packet = decision["prepared_packet"]
            assert packet["status"] == "prepared"
            lane.selection = competing.model_copy(update={"expected_parent_revision_id": head.head_revision_id})
            _, winner = _commit_record(lane)
            head = lane.repo.get_head(space)
            assert head.head_revision_id == winner["result"]["receipt"]["published_revision_id"]
            response = api.post("/api/live/source-statements/confirm", json={
                key: packet[key] for key in ("envelope", "prepared", "token")
            })
            assert api.get(url(req)).json()["reviews"] == [decision]
        else:
            assert api.get(url(req)).json()["reviews"] == []
        assert response.status_code == 409, response.text
        assert response.json()["detail"]["code"] == "statement_receipt_invalid"
        assert extra["extension_id"] not in response.text
        assert lane.repo.get_head(space) == head and len(wire.requests) == 1


def test_original_review_identity_omits_absent_extension_field(record_lane, application_state_dsn, monkeypatch):
    lane = record_lane
    with client(monkeypatch, Wire()) as c:
        req, record = produce(c, lane)
        body = review_body(lane, record)
        body["selection"].pop("source_evidence_extension_id")
        response = c.post(review_url(req), json=body)
        assert response.status_code == 200, response.text
        decision = response.json()
        assert decision["intent"]["selection"] == body["selection"]
        body["selection"]["source_evidence_extension_id"] = None
        assert c.post(review_url(req), json=body).json() == decision


@pytest.fixture
def sibling_span_lane(application_state_dsn, tmp_path, monkeypatch, native_core_dsn):
    from tests.test_source_statements import make_lane

    monkeypatch.setattr(source_statements.native.config, "world_graph_authority_database_url", lambda: native_core_dsn)
    repo = source_statements.native.repository()
    return convert_statement_lane(make_lane(tmp_path, monkeypatch, repo=repo, multiple=True))


def test_review_sibling_admitted_span_routes_publish_and_replay(
    sibling_span_lane, application_state_dsn, monkeypatch
):
    from hashlib import sha256
    from apps.live_control_server.models.source_statements import ConfirmStatement
    from application_state.statement_proposals import service as store

    lane = sibling_span_lane
    receipt = lane.repo.get_native_source_admission_receipt(
        lane.world.world_id, lane.selection.source_admission_id
    )
    assert len(receipt.bindings) == 2
    sibling = next(b.evidence_ref_id for b in receipt.bindings
                   if b.evidence_ref_id != lane.selection.evidence_ref_id)
    wire = Wire()
    with client(monkeypatch, wire) as c:
        req, record = produce(c, lane)
        original = store.read(req.operation_id, GM.subject, req.managed_world_id)
        extents = record["review_eligibility"]["p1"]["candidate_extents"]
        assert {e["evidence_ref_id"] for e in extents} == {
            lane.selection.evidence_ref_id, sibling
        }
        body = review_body(lane, record)
        start = len(BODY.splitlines(keepends=True)[0].encode())
        body["selection"].update(evidence_ref_id=sibling, start_byte=start,
            end_byte=len(BODY.encode()), clause_sha256=sha256(BODY.encode()[start:]).hexdigest(),
            meaning="Another source-local episode is described", mode="narrator", reporter=None)
        reviewed = c.post(review_url(req), json=body)
        assert reviewed.status_code == 200, reviewed.text
        packet = reviewed.json()["prepared_packet"]
        published = source_statements.confirm(ConfirmStatement(
            **{k: packet[k] for k in ("envelope", "prepared", "token")}), GM)
        assert published["status"] == "committed"
        _advance_record(lane)
        assert c.post(review_url(req), json=body).json() == reviewed.json()
        read = source_statements.read_subject(managed_world_id=req.managed_world_id,
            campaign_id="c1", revision_id=published["result"]["receipt"]["published_revision_id"],
            entity_id=lane.ids["B"], principal=GM)
        assert read["statements"][0]["payload"]["proof"]["evidence_ref_id"] == sibling
        saved = store.read(req.operation_id, GM.subject, req.managed_world_id)
        for key in ("input", "intent", "wire", "raw_output", "result", "lifecycle"):
            assert saved[key] == original[key]
        assert len(wire.requests) == 1


@pytest.mark.parametrize("bad", ["foreign_admission", "unregistered_evidence", "outside_span", "digest", "source", "parent"])
def test_sibling_review_bad_proof_does_not_save_or_publish(
    sibling_span_lane, application_state_dsn, monkeypatch, bad
):
    from hashlib import sha256
    from application_state.statement_proposals import service as store

    lane = sibling_span_lane
    receipt = lane.repo.get_native_source_admission_receipt(lane.world.world_id, lane.selection.source_admission_id)
    sibling = next(b.evidence_ref_id for b in receipt.bindings if b.evidence_ref_id != lane.selection.evidence_ref_id)
    with client(monkeypatch, Wire()) as c:
        req, record = produce(c, lane)
        before = store.read(req.operation_id, GM.subject, req.managed_world_id)
        head = lane.repo.get_head(lane.world.world_id)
        epoch = lane.repo.open_native_source_view(lane.world.world_id).epoch
        body = review_body(lane, record)
        start = len(BODY.splitlines(keepends=True)[0].encode())
        selected = body["selection"]
        selected.update(evidence_ref_id=sibling, start_byte=start, end_byte=len(BODY.encode()),
            clause_sha256=sha256(BODY.encode()[start:]).hexdigest())
        if bad == "foreign_admission":
            selected["source_admission_id"] = "different-admission"
        elif bad == "unregistered_evidence":
            selected["evidence_ref_id"] = "ev:missing"
        elif bad == "outside_span":
            selected.update(start_byte=0, clause_sha256=sha256(BODY.encode()).hexdigest())
        elif bad == "digest":
            selected["clause_sha256"] = "0" * 64
        elif bad == "source":
            selected["source_sha256"] = "0" * 64
        else:
            selected["expected_parent_revision_id"] = "rev:missing"
        response = c.post(review_url(req), json=body)
        assert response.status_code == 409, response.text
        assert store.read(req.operation_id, GM.subject, req.managed_world_id) == before
        assert lane.repo.get_head(lane.world.world_id) == head
        assert lane.repo.open_native_source_view(lane.world.world_id).epoch == epoch



def test_unavailable_sibling_refuses_before_provider_or_claim(
    sibling_span_lane, application_state_dsn, monkeypatch
):
    from dungeonmind.contracts.vnext.native_source import NativeTextSourceAccessV1
    from application_state.statement_proposals import service as store

    lane = sibling_span_lane
    receipt = lane.repo.get_native_source_admission_receipt(lane.world.world_id, lane.selection.source_admission_id)
    sibling = next(b for b in receipt.bindings if b.evidence_ref_id != lane.selection.evidence_ref_id)
    open_batch = service.open_admitted_native_text_batch

    def missing_sibling(access, evidence_ids):
        opened = open_batch(access, evidence_ids)
        return tuple(
            NativeTextSourceAccessV1(status="unavailable") if evidence_id == sibling.evidence_ref_id else passage
            for evidence_id, passage in zip(evidence_ids, opened, strict=True)
        )

    monkeypatch.setattr(service, "open_admitted_native_text_batch", missing_sibling)
    req, wire = request_for(lane), Wire()
    with client(monkeypatch, wire) as c:
        response = c.post("/api/live/source-statements/proposals", json=req.model_dump(mode="json"))
        assert response.status_code == 409, response.text
    assert not wire.requests
    assert store.read(req.operation_id, GM.subject, req.managed_world_id) is None


def test_proposal_authority_uses_exact_admitted_revision(lane, monkeypatch):
    req = request_for(lane)
    revision = lane.repo.get_revision(
        req.managed_world_id, req.read_revision_id
    ).revision
    context = source_statements._context

    def admitted(*args, **kwargs):
        pinned = context(*args, **kwargs)
        monkeypatch.setattr(lane.repo, "get_revision", lambda *_: pytest.fail("second snapshot"))
        return pinned

    monkeypatch.setattr(source_statements, "_context", admitted)
    _, _, packet = service.source(req, GM)
    assert packet["authority"]["domain"] == revision.domain_contract_ref.model_dump(mode="json")
    assert packet["authority"]["profile"] == revision.semantic_profile_ref.model_dump(mode="json")


@pytest.mark.parametrize("failure", ["pin", "binding"])
def test_proposal_mixed_authority_refused_before_claim(lane, monkeypatch, failure):
    req, wire = request_for(lane), Wire()
    context = source_statements._context
    native = source_statements.native
    bound = native.binding(req.managed_world_id)

    def changed(*args, **kwargs):
        read, access, domain, profile = context(*args, **kwargs)
        if failure == "pin":
            access = replace(access, revision_id="other")
        else:
            monkeypatch.setattr(native, "binding", lambda _: bound | {"binding_version": 2})
        return read, access, domain, profile

    monkeypatch.setattr(source_statements, "_context", changed)
    with client(monkeypatch, wire) as c:
        response = c.post("/api/live/source-statements/proposals", json=req.model_dump(mode="json"))
    assert response.status_code == 409, response.text
    assert not wire.requests
    assert service.store.read(req.operation_id, GM.subject, req.managed_world_id) is None


@pytest.mark.parametrize("fault", [None, "world", "missing", "parent", "denied"])
def test_proposal_review_uses_only_the_verified_publication_path(lane, monkeypatch, fault):
    from dungeonmind.application.vnext.record_revision import record_revision_id
    from dungeonmind.infrastructure.postgres.record_lineage import PublicationLink

    req = request_for(lane)
    space = req.managed_world_id
    revision = lane.repo.get_revision(space, req.read_revision_id).revision
    ancestor = PublicationLink(
        space, revision.revision_id, revision.parent_revision_id, revision.domain_contract_ref,
        revision.semantic_profile_ref, revision.graph_payload_sha256, None,
    )
    digest = "a" * 64
    selected = record_revision_id(digest)
    link = replace(ancestor, revision_id=selected, parent_revision_id=ancestor.revision_id,
                   record_header_sha256=digest, graph_payload_sha256=None)
    if fault == "world":
        link = replace(link, space_id="foreign")
    if fault == "parent":
        link = replace(link, parent_revision_id="foreign")

    def retained(repo, world, tip, root):
        assert (repo, world, tip, root) == (lane.repo, space, selected, revision.revision_id)
        if fault == "denied":
            raise PermissionError
        return (link,) if fault == "missing" else (link, ancestor)

    monkeypatch.setattr(source_statements.native, "retained_lineage", retained)
    monkeypatch.setattr(lane.repo, "get_revision", lambda *_: pytest.fail("snapshot walk"))
    if fault:
        with pytest.raises(ValueError):
            service._ancestry(lane.repo, space, req.read_revision_id, selected)
    else:
        service._ancestry(lane.repo, space, req.read_revision_id, selected)


@pytest.mark.parametrize("change", [None, "packet", "binding", "boolean", "float"])
def test_review_reuses_one_extraction_and_rechecks_binding_at_save(record_lane, monkeypatch, change):
    lane = record_lane
    wire = Wire()
    with client(monkeypatch, wire) as c:
        req, record = produce(c, lane)
        body = review_body(lane, record)
        reads = []
        acquire = service._acquire
        prepare = source_statements.prepare
        native = source_statements.native

        def counted(request, principal):
            reads.append(request.read_revision_id)
            return acquire(request, principal)

        def prepared(*args):
            result = prepare(*args)
            bad_versions = {"packet": 2, "boolean": True, "float": 1.0}
            if change in bad_versions:
                result["envelope"]["binding"]["binding_version"] = bad_versions[change]
            if change == "binding":
                bound = native.binding(req.managed_world_id)
                monkeypatch.setattr(native, "binding", lambda _: bound | {"binding_version": 2})
            return result

        monkeypatch.setattr(service, "_acquire", counted)
        monkeypatch.setattr(source_statements, "prepare", prepared)
        response = c.post(review_url(req), json=body)
        assert reads == [req.read_revision_id]
        assert len(wire.requests) == 1
        stored = service.store.read(req.operation_id, GM.subject, req.managed_world_id)
        if change:
            assert response.status_code == 409, response.text
            assert stored["reviews"] == []
            assert stored["revision"] == record["revision"]
        else:
            assert response.status_code == 200, response.text
            assert stored["reviews"] == [response.json()]
