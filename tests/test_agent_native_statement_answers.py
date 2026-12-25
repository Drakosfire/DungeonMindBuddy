"""Native context through actual Core/WK and the ordinary APP/provider boundary."""

import pytest
from tests.test_source_statements import lane as lane
from tests.test_source_statements import commit, GM
from apps.live_control_server.services.native_statement_answer_context import (
    build_frame,
    header,
)
from graph_memory.ingestion.selection_context import NativeStatementSelectionV1


def selection_for(lane):
    h = header(
        lane.repo.get_revision(
            lane.world.world_id,
            lane.repo.get_head(lane.world.world_id).head_revision_id,
        )
    )
    return NativeStatementSelectionV1(
        managed_world_id=lane.selection.managed_world_id,
        campaign_id="c1",
        revision_id=h["revision_id"],
        subject_id=lane.ids["B"],
        domain_ref=h["domain_ref"],
        profile_ref=h["profile_ref"],
    )


def test_native_frame_contains_actual_source_and_original_publication(lane):
    packet, publication = commit(lane)
    frame = build_frame(selection_for(lane), GM)
    assert frame.status == "complete"
    (support,) = frame.supports
    assert support.payload == packet.envelope["payload"]
    assert support.publication_receipt == publication["result"]["receipt"]
    assert support.source_revision_id != frame.revision_id
    assert support.clause_text == support.payload["quote"]
    assert support.ancestry[0]["revision_id"] == frame.revision_id


class Wire:
    def __init__(self, *, on_enter=None, failure=False, alter_output=None):
        import httpx

        outer = self

        class Transport(httpx.AsyncBaseTransport):
            async def handle_async_request(self, request):
                import json

                outer.requests.append(json.loads(request.content))
                if on_enter:
                    on_enter()
                if failure:
                    raise httpx.ReadTimeout(
                        "synthetic native outcome unknown", request=request
                    )
                frame = json.loads(outer.requests[-1]["input"][0]["content"])[
                    "native_statement_context"
                ]
                identity = frame["supports"][0]["statement_id"]
                raw = json.dumps(
                    {
                        "segments": [
                            {
                                "kind": "source_report",
                                "text": "A reports that B fled, but the account remains uncertain.",
                                "statement_ids": [identity],
                            }
                        ]
                    }
                )
                if alter_output:
                    raw = json.dumps(alter_output(json.loads(raw)))
                return httpx.Response(
                    200,
                    request=request,
                    json={
                        "id": "resp_native_test",
                        "object": "response",
                        "created_at": 1,
                        "status": "completed",
                        "model": "gpt-6-luna",
                        "service_tier": "fast",
                        "output": [
                            {
                                "type": "message",
                                "id": "msg_native_test",
                                "role": "assistant",
                                "status": "completed",
                                "content": [
                                    {
                                        "type": "output_text",
                                        "text": raw,
                                        "annotations": [],
                                    }
                                ],
                            }
                        ],
                        "usage": {
                            "input_tokens": 100,
                            "output_tokens": 80,
                            "total_tokens": 180,
                        },
                    },
                )

            async def aclose(self):
                pass

        self.requests = []
        self.transport = Transport()


def native_client(lane, monkeypatch, tmp_path, wire):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from apps.live_control_server.routes import agent

    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_MODE", "local_operator")
    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_ENVIRONMENT", "local")
    monkeypatch.setenv(
        "DMB_AGENT_GRAPH_LOCAL_OPERATOR_TOKEN", "synthetic-native-test-token-1234567890"
    )
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-no-network")
    monkeypatch.setattr(agent, "repo_root", lambda: tmp_path)
    monkeypatch.setattr(agent, "session_dir", lambda: tmp_path / "sessions")
    monkeypatch.setattr(
        agent,
        "_owner_resolver",
        lambda request: {
            "kind": "world",
            "id": lane.selection.managed_world_id,
            "name": "Synthetic World",
        },
    )
    monkeypatch.setattr(agent, "_verified_world_id", lambda world: world)
    monkeypatch.setattr(agent, "_work_resolver", lambda request, owner: None)
    monkeypatch.setattr(
        agent,
        "_graph_resolver",
        lambda *args: pytest.fail("Native context must not consult classic Graph"),
    )
    app = FastAPI()
    app.state.native_statement_writer_transport = wire.transport
    app.include_router(agent.router, prefix="/api/live")
    return TestClient(
        app,
        client=("127.0.0.1", 42000),
        headers={"Authorization": "Bearer synthetic-native-test-token-1234567890"},
    )


def request_for(lane):
    world = lane.selection.managed_world_id
    return {
        "schema": "dmb_agent_turn_request_v1",
        "client_thread_id": "native-test-thread",
        "turn_id": "native-test-turn",
        "surface": {"surface_id": "plan", "instance_id": "native-question"},
        "owner_scope": {"kind": "world", "world_id": world},
        "primary_work": None,
        "client_work_state": "none",
        "graph_request": {"mode": "none"},
        "graph_selection": None,
        "native_statement_selection": selection_for(lane).model_dump(
            mode="json", by_alias=True
        ),
        "message": "What did the report say happened to B?",
    }


def test_ordinary_post_persists_and_reopens_exact_native_clause(
    lane, application_state_dsn, monkeypatch, tmp_path
):
    from application_state.agent_conversation import AgentConversationService
    from tests.test_source_statements import advance

    commit(lane)
    wire = Wire()
    client = native_client(lane, monkeypatch, tmp_path, wire)
    world = lane.selection.managed_world_id
    request = request_for(lane)
    response = client.post("/api/live/agent/turn", json=request)
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["answer"]["graph_grounded"] is False
    assert data["answer"]["text"].startswith("Source reports:")
    assert len(wire.requests) == 1
    assert "max_output_tokens" not in wire.requests[0]
    service = AgentConversationService()
    (turn,) = service.list_turns(
        world, service.get_active_conversation(world).conversation_id
    )
    assert turn.status == "completed"
    assert turn.completion.schema_ == "dmb_native_statement_completion_v1"
    advance(lane)
    opened = client.get(
        f"/api/live/agent/worlds/{world}/conversation/turns/{turn.turn_id}/native-source-clauses/0"
    )
    assert opened.status_code == 200, opened.text
    assert (
        opened.json()["content"]
        == turn.graph_context_receipt.frame.supports[0].clause_text
    )
    from apps.live_control_server.services import native_statement_answer_runtime

    monkeypatch.setattr(
        native_statement_answer_runtime,
        "build_frame",
        lambda *args: pytest.fail("Completed replay must not reload current context"),
    )
    replay = client.post("/api/live/agent/turn", json=request)
    assert replay.status_code == 200, replay.text
    assert replay.json()["answer"]["text"] == data["answer"]["text"]
    assert len(wire.requests) == 1
    history = client.get(
        f"/api/live/agent/worlds/{world}/conversation?include_turn_correlation=true"
    )
    assert history.status_code == 200, history.text
    assert (
        history.json()["turns"][0]["native_statement_context"]["completion"]
        == data["native_statement_context"]["completion"]
    )


@pytest.mark.parametrize(
    "mutation",
    [
        "world",
        "revision",
        "campaign",
        "fullref",
        "classic_id",
        "classic_scope",
        "ingest",
        "build",
    ],
)
def test_native_request_scope_refuses_before_provider(
    lane, application_state_dsn, monkeypatch, tmp_path, mutation
):
    commit(lane)
    wire = Wire()
    client = native_client(lane, monkeypatch, tmp_path, wire)
    request = request_for(lane)
    selection = request["native_statement_selection"]
    if mutation == "world":
        selection["managedWorldId"] = "other-world"
    if mutation == "revision":
        selection["revisionId"] = "rev:unavailable"
    if mutation == "campaign":
        selection["campaignId"] = "other-campaign"
    if mutation == "fullref":
        selection["domainRef"]["descriptor_sha256"] = "0" * 64
    if mutation == "classic_id":
        selection["subjectId"] = "item:meat-sample"
    if mutation == "classic_scope":
        request["graph_request"] = {
            "mode": "world",
            "world_id": lane.selection.managed_world_id,
            "revision_pin": None,
            "focus": {"kind": "none", "session_id": None},
        }
    if mutation == "ingest":
        request["surface"]["surface_id"] = "ingest"
    if mutation == "build":
        request["surface"]["surface_id"] = "build"
    response = client.post("/api/live/agent/turn", json=request)
    assert response.status_code in {403, 409, 422}, response.text
    assert not wire.requests


def test_native_unknown_outcome_is_retained_without_redispatch(
    lane, application_state_dsn, monkeypatch, tmp_path
):
    from application_state.agent_conversation import AgentConversationService

    commit(lane)
    wire = Wire(failure=True)
    client = native_client(lane, monkeypatch, tmp_path, wire)
    request = request_for(lane)
    response = client.post("/api/live/agent/turn", json=request)
    assert response.status_code == 502, response.text
    service = AgentConversationService()
    world = lane.selection.managed_world_id
    (turn,) = service.list_turns(
        world, service.get_active_conversation(world).conversation_id
    )
    assert turn.status == "interrupted"
    assert turn.graph_context_execution.events[-1].outcome == "outcome_unknown"
    assert len(wire.requests) == 1
    # Missing/changed current source must not prompt a new call or replace this attempt.
    monkeypatch.setattr(
        lane.repo,
        "get_head",
        lambda *a: pytest.fail("Unknown outcome cannot consult current head"),
    )
    response = client.post("/api/live/agent/turn", json=request)
    assert response.status_code == 409, response.text
    assert len(wire.requests) == 1


def test_completion_policy_rejects_plain_result_even_without_completion(
    lane, application_state_dsn, monkeypatch, tmp_path
):
    from application_state.agent_conversation import AgentConversationService
    from application_state.agent_conversation.types import TurnResult
    from application_state.errors import ApplicationStateValidationError

    commit(lane)
    service = AgentConversationService()
    world = lane.selection.managed_world_id
    rejected = []

    def attack():
        (turn,) = service.list_turns(
            world, service.get_active_conversation(world).conversation_id
        )
        assert turn.status == "running"
        with pytest.raises(
            ApplicationStateValidationError, match="Frozen native policy"
        ):
            service.complete_turn(
                TurnResult(
                    world_id=world,
                    conversation_id=turn.conversation_id,
                    turn_id=turn.turn_id,
                    expected_revision=turn.revision,
                    assistant_text="Unsupported World fact",
                )
            )
        rejected.append(True)

    wire = Wire(on_enter=attack)
    client = native_client(lane, monkeypatch, tmp_path, wire)
    response = client.post("/api/live/agent/turn", json=request_for(lane))
    assert response.status_code == 200, response.text
    assert rejected == [True]


def test_unincluded_or_world_fact_output_cannot_complete(
    lane, application_state_dsn, monkeypatch, tmp_path
):
    from application_state.agent_conversation import AgentConversationService

    commit(lane)
    wire = Wire(
        alter_output=lambda output: {
            "segments": [
                {
                    "kind": "source_report",
                    "text": "Unsupported",
                    "statement_ids": ["ent:unincluded"],
                }
            ]
        }
    )
    client = native_client(lane, monkeypatch, tmp_path, wire)
    response = client.post("/api/live/agent/turn", json=request_for(lane))
    assert response.status_code == 502, response.text
    service = AgentConversationService()
    world = lane.selection.managed_world_id
    (turn,) = service.list_turns(
        world, service.get_active_conversation(world).conversation_id
    )
    assert turn.status == "interrupted" and turn.completion is None
    assert (
        turn.graph_context_execution.events[-1].kind
        == "native_statement_output_captured_v1"
    )
    assert len(wire.requests) == 1


@pytest.mark.parametrize("hidden_reporter", [False, True])
def test_multiple_publication_children_reach_one_writer_without_episode_loss(
    lane, application_state_dsn, monkeypatch, tmp_path, hidden_reporter
):
    import hashlib
    from tests.test_source_statements import BODY, service as statements
    from apps.live_control_server.models.source_statements import ConfirmStatement

    first_packet, first = commit(lane)
    start = len(BODY.splitlines(keepends=True)[0].encode())
    end = len(BODY.encode())
    second_selection = lane.selection.model_copy(
        update={
            "expected_parent_revision_id": first["result"]["receipt"][
                "published_revision_id"
            ],
            "start_byte": start,
            "end_byte": end,
            "clause_sha256": hashlib.sha256(BODY.encode()[start:end]).hexdigest(),
            "meaning": "Another source-local episode is recorded",
            "mode": "narrator",
            "reporter": None,
            "uncertainty": [],
            "qualifications": {"source_local": "separate episode"},
            "episode": "episode-2",
        }
    )
    prepared = statements.prepare(second_selection, GM)
    second = statements.confirm(
        ConfirmStatement(**{k: prepared[k] for k in ("envelope", "prepared", "token")}),
        GM,
    )

    if hidden_reporter:
        from dataclasses import replace
        from tests.test_source_statements import mapping

        original = statements.EntityReadService.get_complete_entity
        first_id = first["result"]["bundle"]["statement_id"]

        def scoped_read(self, context, entity_id):
            value = original(self, context, entity_id)
            if entity_id == first_id:
                value = replace(
                    value,
                    assertions=tuple(
                        a
                        for a in value.assertions
                        if a.predicate != mapping.REPORTED_BY
                    ),
                )
            return value

        monkeypatch.setattr(
            statements.EntityReadService, "get_complete_entity", scoped_read
        )

    def combined(output):
        # A fixture writer exercises cross-source synthesis; this is transport
        # proof, not a model-quality or Q13 score claim.
        frame = build_frame(selection_for(lane), GM)
        return {
            "segments": [
                {
                    "kind": "source_report",
                    "text": "One account reports B fled with uncertainty; another episode is separately recorded, without an established causal connection.",
                    "statement_ids": [s.statement_id for s in frame.supports],
                }
            ]
        }

    wire = Wire(alter_output=combined)
    client = native_client(lane, monkeypatch, tmp_path, wire)
    response = client.post("/api/live/agent/turn", json=request_for(lane))
    assert response.status_code == 200, response.text
    frame = response.json()["native_statement_context"]["receipt"]["frame"]
    if hidden_reporter:
        assert len(frame["supports"]) == 1
        assert frame["status"] == "partial"
        assert frame["gap_codes"] == ["statement_bundle_unavailable"]
        assert frame["universal_absence_claimed"] is False
        completion = response.json()["native_statement_context"]["completion"]
        assert completion["answer_context_status"] == "source_attributed_partial"
        assert len(completion["native_clause_citations"]) == 1
        assert frame["supports"][0]["payload"]["episode"] == "episode-2"
        assert len(wire.requests) == 1
        return
    assert len(frame["supports"]) == 2
    assert {s["payload"]["episode"] for s in frame["supports"]} == {
        "episode-1",
        "episode-2",
    }
    assert {
        s["publication_receipt"]["published_revision_id"] for s in frame["supports"]
    } == {
        first["result"]["receipt"]["published_revision_id"],
        second["result"]["receipt"]["published_revision_id"],
    }
    assert frame["revision_id"] == second["result"]["receipt"]["published_revision_id"]
    assert any(len(s["ancestry"]) == 2 for s in frame["supports"])
    citations = response.json()["native_statement_context"]["completion"][
        "native_clause_citations"
    ]
    assert len(citations) == 2
    assert first_packet.envelope["payload"]["reporter"] is not None


def _citation_policy(version=2):
    from application_state.agent_conversation.native_statement_input import (
        NativeStatementWriterPolicyV1,
        NativeStatementWriterPolicyV2,
    )

    cls = (
        NativeStatementWriterPolicyV2 if version == 2 else NativeStatementWriterPolicyV1
    )
    return cls(
        model="gpt-6-luna", output_token_reserve=8192, context_limit_tokens=1050000
    )


def _schema_receipt(identities):
    from types import SimpleNamespace

    return SimpleNamespace(
        frame=SimpleNamespace(
            supports=[SimpleNamespace(statement_id=i) for i in identities]
        )
    )


def test_writer_schema_selects_exact_sorted_statement_ids_not_subjects():
    from application_state.agent_conversation.native_statement_answer import (
        writer_contract,
        OUTPUT_SCHEMA,
    )
    from jsonschema import validate, ValidationError

    receipt = _schema_receipt(["ent:statement-z", "ent:statement-a"])
    instructions, schema = writer_contract(receipt, _citation_policy())
    props = schema["properties"]["segments"]["items"]["properties"]
    assert props["statement_ids"]["items"]["enum"] == [
        "ent:statement-a",
        "ent:statement-z",
    ]
    assert "subject_id" in instructions
    assert (
        "enum"
        not in OUTPUT_SCHEMA["properties"]["segments"]["items"]["properties"][
            "statement_ids"
        ]["items"]
    )
    body = {
        "segments": [
            {
                "kind": "source_report",
                "text": "Two qualified reports.",
                "statement_ids": ["ent:statement-a", "ent:statement-z"],
            }
        ]
    }
    validate(body, schema)
    for wrong in ["ent:subject", "ent:cross-turn", "ent:reporter"]:
        body["segments"][0]["statement_ids"] = [wrong]
        with pytest.raises(ValidationError):
            validate(body, schema)


@pytest.mark.parametrize(
    "identities",
    [["ent:s", "ent:s"], [""], ["ent:"], ["subject"], ["ent:bad id"], [None]],
)
def test_writer_schema_refuses_duplicate_or_malformed_supports(identities):
    from application_state.agent_conversation.native_statement_answer import (
        writer_contract,
    )

    with pytest.raises(ValueError, match="distinct valid statement IDs"):
        writer_contract(_schema_receipt(identities), _citation_policy())


def test_no_support_schema_allows_only_uncited_proposals_and_limitations():
    from application_state.agent_conversation.native_statement_answer import (
        writer_contract,
    )
    from jsonschema import validate, ValidationError

    _, schema = writer_contract(_schema_receipt([]), _citation_policy())
    assert '"enum": []' not in __import__("json").dumps(schema)
    for kind in ["proposal", "limitation"]:
        validate(
            {
                "segments": [
                    {"kind": kind, "text": "No visible support.", "statement_ids": []}
                ]
            },
            schema,
        )
    for kind, ids in [("source_report", []), ("limitation", ["ent:anything"])]:
        with pytest.raises(ValidationError):
            validate(
                {
                    "segments": [
                        {"kind": kind, "text": "No support.", "statement_ids": ids}
                    ]
                },
                schema,
            )


@pytest.mark.parametrize("attack", ["extra", "omitted", "reordered", "downgrade"])
def test_prepared_request_cannot_broaden_or_change_frozen_selector_schema(lane, attack):
    import json
    from copy import deepcopy
    from application_state.agent_conversation.native_statement_input import (
        canonical,
        validate_request,
    )
    from application_state.agent_conversation.native_statement_answer import (
        writer_contract,
    )

    commit(lane)
    frame = build_frame(selection_for(lane), GM)
    support = frame.supports[0]
    # Schema reconstruction is independent of context order, with a second handle
    # only in this isolated request-validation fixture.
    second = support.model_copy(update={"statement_id": "ent:synthetic-second"})
    frame = frame.model_copy(update={"supports": [support, second]})
    payload = {
        "schema": "dmb_native_statement_context_receipt_v1",
        "selection": selection_for(lane),
        "frame": frame,
        "user_text": "What do both accounts report?",
        "provenance_sha256": "a" * 64,
    }
    # This test concerns exact prepared contract membership; the ordinary POST
    # tests independently exercise actual governed support and source validation.
    from types import SimpleNamespace

    receipt = SimpleNamespace(user_text=payload["user_text"], frame=frame)
    policy = _citation_policy()
    instructions, schema = writer_contract(receipt, policy)
    body = {
        "model": policy.model,
        "input": [
            {
                "role": "user",
                "content": canonical(
                    {
                        "question": receipt.user_text,
                        "native_statement_context": frame.model_dump(
                            mode="json", by_alias=True
                        ),
                    }
                ),
            }
        ],
        "instructions": instructions,
        "max_output_tokens": policy.output_token_reserve,
        "text": {
            "format": {
                "type": "json_schema",
                "name": "native_statement_answer",
                "strict": True,
                "schema": schema,
            }
        },
        "tools": [],
        "stream": False,
        "reasoning": {"effort": "none"},
        "service_tier": "fast",
    }
    validate_request(receipt, policy, canonical(body))
    altered = deepcopy(body)
    enum = altered["text"]["format"]["schema"]["properties"]["segments"]["items"][
        "properties"
    ]["statement_ids"]["items"]["enum"]
    if attack == "extra":
        enum.append(frame.subject_id)
    elif attack == "omitted":
        enum.pop()
    elif attack == "reordered":
        enum.reverse()
    else:
        policy = _citation_policy(1)
    with pytest.raises(ValueError, match="Actual native writer request changed"):
        validate_request(receipt, policy, json.dumps(altered))


def test_ordinary_v2_wire_schema_does_not_accept_the_subject_as_citation(
    lane, application_state_dsn, monkeypatch, tmp_path
):
    from application_state.agent_conversation import AgentConversationService

    commit(lane)
    wire = Wire(
        alter_output=lambda raw: {
            "segments": [
                {
                    "kind": "source_report",
                    "text": "A reports B fled.",
                    "statement_ids": [lane.ids["B"]],
                }
            ]
        }
    )
    client = native_client(lane, monkeypatch, tmp_path, wire)
    request = request_for(lane)
    response = client.post("/api/live/agent/turn", json=request)
    assert response.status_code == 502
    assert len(wire.requests) == 1
    enum = wire.requests[0]["text"]["format"]["schema"]["properties"]["segments"][
        "items"
    ]["properties"]["statement_ids"]["items"]["enum"]
    assert lane.ids["B"] not in enum
    frame = __import__("json").loads(wire.requests[0]["input"][0]["content"])[
        "native_statement_context"
    ]
    assert enum == sorted(s["statement_id"] for s in frame["supports"])
    service = AgentConversationService()
    (turn,) = service.list_turns(
        lane.selection.managed_world_id,
        service.get_active_conversation(
            lane.selection.managed_world_id
        ).conversation_id,
    )
    assert turn.status == "interrupted" and turn.completion is None
    assert (
        turn.graph_context_execution.policy.policy_version
        == "native_statement_writer_v2"
    )
    assert client.post("/api/live/agent/turn", json=request).status_code == 409
    assert len(wire.requests) == 1


@pytest.mark.parametrize("window,reserve", [(None, 8192), (128000, 0)])
def test_native_statement_rejects_partial_allowance(window, reserve):
    from pydantic import ValidationError
    from application_state.agent_conversation.native_statement_input import NativeStatementWriterPolicyV2
    with pytest.raises(ValidationError, match="allowance must be complete"):
        NativeStatementWriterPolicyV2(model="gpt-6-luna", context_limit_tokens=window, output_token_reserve=reserve)


def test_converted_statement_reuses_admitted_subject_and_original_receipt(lane, monkeypatch):
    from apps.live_control_server.services import source_statements as statements

    _, saved = commit(lane)
    selected = selection_for(lane)
    expected = build_frame(selected, GM)
    support, = expected.supports
    receipt = saved["result"]["receipt"]
    world = lane.world.world_id
    result = lane.repo.get_prospective_publication(world, receipt["publication_id"])
    reads = []
    original = statements._context

    def read(*args, **options):
        reads.append(args[2])
        return original(*args, **options)

    def converted(repo, space, revision, publication, entity):
        assert (repo, space, revision, publication, entity) == (
            lane.repo, world, selected.revision_id, receipt["publication_id"], support.statement_id
        )
        return result

    monkeypatch.setattr(statements, "_context", read)
    monkeypatch.setattr(statements.native, "statement_publication", converted)
    monkeypatch.setattr(statements, "get_prospective_publication",
                        lambda *a, **kw: pytest.fail("legacy aggregate verification"))
    assert build_frame(selected, GM) == expected
    # Selected context, then an independent check at the original publication.
    assert reads == [selected.revision_id, receipt["published_revision_id"]]


@pytest.mark.parametrize("failure", [None, "world", "parent", "digest", "ancestor", "mixed"])
def test_record_correspondence_keeps_digest_types_and_exact_endpoints(lane, monkeypatch, failure):
    from dataclasses import replace
    from dungeonmind.application.vnext.record_revision import record_revision_id
    from dungeonmind.infrastructure.postgres.record_lineage import PublicationLink
    from apps.live_control_server.services import native_statement_answer_context as answers

    _, saved = commit(lane)
    receipt = saved["result"]["receipt"]
    world = lane.world.world_id
    original = lane.repo.get_revision(world, receipt["published_revision_id"]).revision
    root = PublicationLink(
        world, original.revision_id, original.parent_revision_id, original.domain_contract_ref,
        original.semantic_profile_ref, original.graph_payload_sha256, None,
    )
    digest = "c" * 64
    pin = record_revision_id(digest)
    tip = replace(root, revision_id=pin, parent_revision_id=root.revision_id,
                  graph_payload_sha256=None, record_header_sha256=digest)
    if failure == "world":
        tip = replace(tip, space_id="other")
    if failure == "parent":
        tip = replace(tip, parent_revision_id="other")
    if failure == "digest":
        root = replace(root, graph_payload_sha256="0" * 64)
    if failure == "mixed":
        tip = replace(tip, graph_payload_sha256=digest)

    def retained(database, *, space_id, revision_id, ancestor_revision_id, authorize):
        assert database is db
        args = (space_id, revision_id, ancestor_revision_id)
        assert args == (world, pin, original.revision_id)
        assert authorize(None, *args)
        for i in range(3):
            assert not authorize(None, *args[:i], "other", *args[i + 1:])
        return (tip,) if failure == "ancestor" else (tip, root)

    db = object()
    native = answers.statements.native
    monkeypatch.setattr(native, "read_retained_record_lineage_if_active", retained)
    repo = native.GraphReadRepository(db)
    monkeypatch.setattr(repo, "get_revision", lambda *_: pytest.fail("unexpected full graph"))
    if failure:
        with pytest.raises(ValueError):
            answers._ancestry(repo, world, pin, receipt)
        return
    child, published = answers._ancestry(repo, world, pin, receipt)
    assert child["record_header_sha256"] == digest and "graph_sha256" not in child
    assert published == header(lane.repo.get_revision(world, original.revision_id))


def test_converted_receipt_is_scoped_to_the_admitted_statement(monkeypatch):
    from apps.live_control_server.integrations.dungeonmind import native_registry_source as native

    repo = native.GraphReadRepository(object())

    def verify(database, *, selection, authorize):
        from dataclasses import replace

        assert database is repo.record_database
        assert selection == native.RecordAllocationSelection("world", "pin", "pub", "statement", "statement")
        assert authorize(None, selection)
        for field in ("space_id", "revision_id", "publication_id", "client_op_id", "entity_id"):
            assert not authorize(None, replace(selection, **{field: "other"}))
        raise PermissionError

    monkeypatch.setattr(native, "read_record_allocation_if_active", verify)
    with pytest.raises(PermissionError):
        native.statement_publication(repo, "world", "pin", "pub", "statement")


@pytest.mark.parametrize("failure", ["receipt", "lineage", "binding", "entity", "digest", "original_source"])
def test_statement_rejects_unverified_proof_before_dispatch(
    lane, application_state_dsn, monkeypatch, tmp_path, failure
):
    from dungeonmind.domain.errors import PersistenceIntegrityError
    from apps.live_control_server.services import source_statements as statements

    commit(lane)
    wire = Wire()
    client = native_client(lane, monkeypatch, tmp_path, wire)
    request = request_for(lane)
    request["conversation_baseline"] = {
        "expected_active_conversation_id": None,
        "expected_pointer_revision": 0,
        "observed_reply_id": None,
    }

    def unavailable(*args):
        if failure == "original_source":
            # The selected subject is readable. Only the original publication
            # has a corrupt source proof, which must stop provider dispatch.
            def corrupt(*args, **kwargs):
                raise PersistenceIntegrityError("private extension proof details")

            monkeypatch.setattr(statements.native, "statement_admission", corrupt)
            return None
        if failure == "receipt":
            raise PersistenceIntegrityError("invalid receipt")
        if failure == "lineage":
            raise PermissionError("denied")
        if failure in {"entity", "digest"}:
            _, space, _, publication, _ = args
            aggregate = lane.repo.get_prospective_publication(space, publication)
            if failure == "digest":
                receipt = aggregate.publication_receipt.model_copy(
                    update={"graph_payload_sha256": "0" * 64}
                )
                return aggregate.model_copy(update={"publication_receipt": receipt})
            result = aggregate.prospective_result
            bindings = [
                item.model_copy(update={"durable_id": lane.ids["B"]})
                if item.client_op_id == "statement" else item
                for item in result.results
            ]
            return aggregate.model_copy(update={
                "prospective_result": result.model_copy(update={"results": bindings})
            })
        original = statements.native.binding
        monkeypatch.setattr(statements.native, "binding",
                            lambda world: {**original(world), "binding_version": 2})
        return None

    lookup = "retained_lineage" if failure in {"lineage", "binding"} else "statement_publication"
    monkeypatch.setattr(statements.native, lookup, unavailable)
    response = client.post("/api/live/agent/turn", json=request)
    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "native_statement_context_unavailable"
    assert "private extension proof details" not in response.text
    assert wire.requests == []


@pytest.mark.parametrize("valid_receipt", [True, False])
def test_statement_unavailable_original_passage_requires_valid_receipt(lane, monkeypatch, valid_receipt):
    from types import SimpleNamespace
    from apps.live_control_server.services import source_statements as statements

    commit(lane)
    selected = selection_for(lane)
    opened = []

    def unavailable(access, evidence_id):
        opened.append(evidence_id)
        return SimpleNamespace(status="unavailable")

    def reopen_original(*args):
        # Leave the selected subject readable. Only the original read loses access.
        monkeypatch.setattr(statements, "open_admitted_native_text", unavailable)
        if not valid_receipt:
            monkeypatch.setattr(lane.repo, "get_native_source_admission_receipt", lambda *_: None)
        return None

    monkeypatch.setattr(statements.native, "statement_publication", reopen_original)
    if not valid_receipt:
        with pytest.raises(statements.StatementError) as exc:
            build_frame(selected, GM)
        assert exc.value.code == "statement_source_invalid"
        assert not opened
        return
    frame = build_frame(selected, GM)
    assert len(opened) == 1
    assert frame.status == "partial" and not frame.supports
    assert frame.gap_codes == ["statement_correspondence_unavailable"]


def test_native_receipt_requires_exact_typed_header_and_parent(monkeypatch):
    from dungeonmind.application.vnext.record_revision import record_revision_id
    from apps.live_control_server.services import native_statement_answer_context as answers

    digest = "f" * 64
    child = record_revision_id(digest)
    header = {"parent_revision_id": "parent", "revision_id": child, "record_header_sha256": digest}
    receipt = dict(
        schema_version="dm_knowledge_publication_receipt_v2", status="published",
        space_id="world", publication_id="pub", command_sha256="a" * 64,
        expected_parent_revision_id="parent", published_revision_id=child,
        header_sha256=digest, change_sha256="b" * 64,
    )
    monkeypatch.setattr(answers, "publication_path", lambda *_: [header])
    assert answers._ancestry(None, "world", child, receipt) == [header]
    for change in (
        {"graph_payload_sha256": digest}, {"header_sha256": "a" * 64},
        {"expected_parent_revision_id": "other"}, {"space_id": "other"},
        {"schema_version": "dm_knowledge_publication_receipt_v1"},
    ):
        with pytest.raises(ValueError):
            answers._ancestry(None, "world", child, {**receipt, **change})


@pytest.mark.parametrize("change", [
    None, "proof", "source_artifact_id", "source_revision_id", "span_id",
    "start_byte", "slice_sha256", "text", "source_epoch",
])
def test_correspondence_rechecks_proof_and_passage_before_return(lane, change):
    from copy import deepcopy
    from dataclasses import replace

    from apps.live_control_server.services import native_statement_answer_context as answers
    from apps.live_control_server.services import source_statements as statements

    _, saved = commit(lane)
    selection = selection_for(lane)
    world, tip = lane.world.world_id, selection.revision_id
    pinned = statements._context(lane.repo, world, tip, "c1")
    bundle = deepcopy(saved["result"]["bundle"])
    if change == "proof":
        bundle["payload"]["proof"]["evidence_ref_id"] = "other"
    count = 0

    def read(access, key):
        nonlocal count
        opened = statements._open_statement_passage(access, key)
        count += 1
        if access is not pinned[1] or change is None:
            return opened
        if change == "source_epoch":
            lane.repo.withdraw_native_source(
                space_id=world, source_artifact_id=opened.pin.source_artifact_id,
                source_revision_id=opened.pin.source_revision_id,
            )
            return opened
        if change == "text":
            return replace(opened, text="substituted")
        value = {"start_byte": 1, "slice_sha256": "f" * 64}.get(change, "other")
        return replace(opened, pin=opened.pin.model_copy(update={change: value}))

    if change is None:
        support = answers.build_support(lane.repo, world, tip, bundle, pinned, open_passage=read)
        assert support["clause_text"] == bundle["payload"]["quote"]
        assert count >= 2
    else:
        with pytest.raises(ValueError):
            answers.build_support(lane.repo, world, tip, bundle, pinned, open_passage=read)
