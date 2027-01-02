"""Managed native graph explorer contracts against a synthetic Core repository."""

from __future__ import annotations

import copy
import hashlib
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Literal, cast
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.requests import Request
from worldkeeper.application import contracts as wk

from apps.live_control_server.integrations.worldkeeper import (
    registry_standing_consumer as transport,
)
from apps.live_control_server.routes.native_graph_explorer import router
from apps.live_control_server.services import native_graph_explorer as service
from apps.live_control_server.services.agent_graph_auth import (
    NativeGraphPrincipal,
)
from apps.live_control_server.services.graph_writer import (
    CreateNamedObject,
    GraphWriteBinding,
    compile_graph_write,
)


from apps.live_control_server.services.hosted_native_graph_access import (
    native_graph_explorer_dependency,
)
from graph_memory.vnext.domain_runtime import (
    GM_LABEL,
    dungeonbuddy_dnd5e_custom_predicate_profile,
    dungeonbuddy_dnd5e_semantic_profile,
)
from tests.test_native_recap_preparation import lane as recap_lane, TOKEN  # noqa: F401

from tests.test_native_recap_source_admission import native_core_dsn as native_core_dsn

_NATIVE_GRAPH_READER = service.native.read_repository
_NATIVE_GRAPH_WRITER = service.native.repository


class InMemoryExplorerStore:
    """Test journal with the same operation scope and integrity checks as APP-STATE."""

    rows: dict[tuple[str, str, str], dict] = {}
    locks_guard = threading.Lock()
    locks: dict[tuple[str, str], threading.RLock] = {}

    def __init__(self, principal_subject, managed_world_id, *, max_operations=512):
        self.principal_subject = principal_subject
        self.managed_world_id = managed_world_id
        self.max_operations = max_operations
        self.scope = principal_subject, managed_world_id
        with self.locks_guard:
            self.lock = self.locks.setdefault(self.scope, threading.RLock())

    @contextmanager
    def atomic(self):
        with self.lock:
            yield self

    def close(self):
        return None

    def checkpoint(self):
        return None

    def operation_count(self):
        return sum(1 for key in self.rows if key[:2] == self.scope)

    def _key(self, operation_id):
        return (*self.scope, operation_id)

    def get_operation(self, operation_id):
        row = self.rows.get(self._key(operation_id))
        return self._decode_operation(row) if row is not None else None

    @staticmethod
    def _decode_operation(row):
        result = copy.deepcopy(row)
        request_json = result["request_json"]
        if (
            hashlib.sha256(request_json.encode()).hexdigest()
            != result["request_sha256"]
        ):
            raise ValueError("operation request journal integrity check failed")
        result["request"] = json.loads(request_json)
        for field in ("source_receipt", "prepared", "committed", "rejected"):
            raw = result.get(field + "_json")
            digest = result.get(field + "_sha256")
            if raw is None:
                result[field] = None
            else:
                if hashlib.sha256(raw.encode()).hexdigest() != digest:
                    raise ValueError(
                        f"{field} operation journal integrity check failed"
                    )
                result[field] = json.loads(raw)
        return result

    def reserve_operation(
        self,
        *,
        operation_id,
        native_world_id,
        binding_version,
        expected_revision_id,
        request_json,
        updated_at,
    ):
        if self.operation_count() >= self.max_operations:
            raise OverflowError("operation journal full")
        digest = hashlib.sha256(request_json.encode()).hexdigest()
        row = {
            "principal_subject": self.principal_subject,
            "managed_world_id": self.managed_world_id,
            "operation_id": operation_id,
            "native_world_id": native_world_id,
            "binding_version": binding_version,
            "expected_revision_id": expected_revision_id,
            "parent_revision_id": None,
            "request_json": request_json,
            "request_sha256": digest,
            "source_admission_id": None,
            "source_receipt_json": None,
            "source_receipt_sha256": None,
            "prepared_json": None,
            "prepared_sha256": None,
            "committed_json": None,
            "committed_sha256": None,
            "rejected_json": None,
            "rejected_sha256": None,
            "status": "reserved",
            "created_at": updated_at,
            "updated_at": updated_at,
        }
        self.rows[self._key(operation_id)] = row
        return self._decode_operation(row)

    def mark_unknown(self, operation_id, *, updated_at):
        self.rows[self._key(operation_id)]["status"] = "unknown"
        self.rows[self._key(operation_id)]["updated_at"] = updated_at

    def mark_prepared(
        self,
        operation_id,
        *,
        source_admission_id,
        source_receipt_json,
        parent_revision_id,
        prepared_json,
        updated_at,
    ):
        row = self.rows[self._key(operation_id)]
        row.update(
            status="prepared",
            source_admission_id=source_admission_id,
            source_receipt_json=source_receipt_json,
            source_receipt_sha256=hashlib.sha256(
                source_receipt_json.encode()
            ).hexdigest(),
            parent_revision_id=parent_revision_id,
            prepared_json=prepared_json,
            prepared_sha256=hashlib.sha256(prepared_json.encode()).hexdigest(),
            updated_at=updated_at,
        )

    def mark_committed(self, operation_id, *, committed_json, updated_at):
        row = self.rows[self._key(operation_id)]
        row.update(
            status="committed",
            committed_json=committed_json,
            committed_sha256=hashlib.sha256(committed_json.encode()).hexdigest(),
            rejected_json=None,
            rejected_sha256=None,
            updated_at=updated_at,
        )

    def mark_rejected(self, operation_id, *, code, error, updated_at):
        payload = json.dumps(
            {"code": code, "error": error}, sort_keys=True, separators=(",", ":")
        )
        row = self.rows[self._key(operation_id)]
        row.update(
            status="rejected",
            rejected_json=payload,
            rejected_sha256=hashlib.sha256(payload.encode()).hexdigest(),
            committed_json=None,
            committed_sha256=None,
            updated_at=updated_at,
        )


@pytest.fixture
def explorer(monkeypatch, request):
    monkeypatch.setattr(service.native_graph_inspection, "_last_overview", None)
    lane = request.getfixturevalue("recap_lane")
    InMemoryExplorerStore.rows.clear()
    InMemoryExplorerStore.locks.clear()
    bound = {"managed_world_id": "managed", **lane.bound}

    def binding(managed_world_id):
        if managed_world_id != bound["managed_world_id"]:
            raise service.WorldGraphProjectionServiceError(
                "not found", code="managed_world_not_found", status_code=404
            )
        return copy.deepcopy(bound)

    def binding_with_support(world):
        bound = service.native.binding(world)
        return bound, service.display._support(world, bound["native_world_id"], bound["binding_version"])

    monkeypatch.setattr(service.native, "binding", binding)
    monkeypatch.setattr(service.native, "binding_with_support", binding_with_support)
    monkeypatch.setattr(service.native, "repository", lambda: lane.repo)
    monkeypatch.setattr(service.native, "read_repository", lambda **_: lane.repo)
    monkeypatch.setattr(service, "NativeGraphExplorerStore", InMemoryExplorerStore)
    app = FastAPI()
    app.include_router(router)
    principal = NativeGraphPrincipal("local_operator", "gm", "local_operator")
    app.dependency_overrides[native_graph_explorer_dependency] = lambda: principal
    client = TestClient(app, client=("127.0.0.1", 50000))
    return SimpleNamespace(**locals())


def _snapshot(repo):
    return copy.deepcopy(
        {key: value for key, value in repo.__dict__.items() if key != "_lock"}
    )


def _read(x, managed_world_id="managed"):
    return x.client.post(
        "/api/live/native-graph-explorer/graph",
        json={"managed_world_id": managed_world_id},
    )


def _prepare(x, kind, **extra):
    response = x.client.post(
        "/api/live/native-graph-explorer/prepare",
        json={
            "managed_world_id": "managed",
            "native_world_id": x.bound["native_world_id"],
            "binding_version": x.bound["binding_version"],
            "expected_revision_id": _read(x).json()["graph"]["revision_id"],
            "operation_id": str(uuid4()),
            "kind": kind,
            **extra,
        },
    )
    return response


def _seed_objects(x, *, person="Alice", location=None):
    repo = x.lane.repo
    space = x.bound["native_world_id"]
    head = repo.get_head(space).head_revision_id
    domain, profile = service.native.descriptors(repo, space, head)
    metadata = wk.AssertionMetadata(
        scope=(),
        visibility=wk.Visibility("labels_any", (GM_LABEL,)),
        epistemic_basis="asserted",
        claim_mode="dungeonbuddy.claim:fact",
        standing="established",
        temporal_scope=wk.TemporalScope(kind="unknown"),
        evidence_ref_ids=(x.lane.support_ids["first"],),
    )
    operations = (
        wk.CreateObject(
            "alice",
            (
                wk.CreateFact(
                    "alice-name",
                    "dnd5e:name",
                    wk.LiteralFactValue.from_json(person),
                    metadata,
                ),
                wk.CreateFact(
                    "alice-kind",
                    "dnd5e:classification",
                    wk.TermRefFactValue("dnd5e:npc"),
                    metadata,
                ),
            ),
        ),
        wk.CreateObject(
            "tower",
            (
                *((wk.CreateFact("tower-name", "dnd5e:name", wk.LiteralFactValue.from_json(location),
                                 metadata),) if location else ()),
                wk.CreateFact(
                    "tower-kind",
                    "dnd5e:classification",
                    wk.TermRefFactValue("dnd5e:location"),
                    metadata,
                ),
            ),
        ),
    )
    now = datetime.now(UTC)
    runtime = transport.runtime(
        repo, domain, profile, now=now, operation_id="synthetic-explorer-seed"
    )
    result = runtime.commit_prepared_change(
        runtime.prepare_change(
            wk.WorldChangeIntent(space, "test:native-graph-explorer", operations)
        ),
        confirmed_by="local_operator",
    )
    return {item.client_op_id: item.durable_object_id for item in result.object_results}


def test_read_is_exact_native_projection_without_any_writes(explorer):
    x = explorer
    before = _snapshot(x.lane.repo)
    response = _read(x)
    assert response.status_code == 200, response.text
    envelope = response.json()
    assert envelope["schema"] == "dmb_native_graph_explorer_v1"
    assert envelope["managed_world_id"] == "managed"
    assert envelope["native_world_id"] == x.bound["native_world_id"]
    assert envelope["binding_version"] == x.bound["binding_version"]
    graph = envelope["graph"]
    assert graph["world_id"] == x.bound["native_world_id"]
    assert (
        graph["revision_id"]
        == x.lane.repo.get_head(x.bound["native_world_id"]).head_revision_id
    )
    assert graph["nodes"] == [] and graph["edges"] == []
    assert graph["capabilities"]["object_kinds"] == ["person", "location"]
    assert graph["capabilities"]["allowed_predicates"] == ["located_in"]
    assert graph["capabilities"]["allows_custom_predicates"] is True
    assert graph["completeness"] == {
        "status": "complete",
        "listed_entities": 0,
        "omitted_entities": 0,
        "unexamined_entities": 0,
        "listed_assertions": 0,
        "omitted_assertions": 0,
        "unexamined_assertions": 0,
        "reasons": [],
    }
    assert _snapshot(x.lane.repo) == before


def _postgres_explorer_repo(explorer, monkeypatch, native_core_dsn):
    from dungeonmind.application.vnext import initialize_empty_knowledge_space
    from dungeonmind.application.vnext.builder import NATIVE_AUDIENCE_GRAPH_SCHEMA

    monkeypatch.setenv("DUNGEONMIND_WORLD_GRAPH_AUTHORITY_DATABASE_URL", native_core_dsn)
    repo = _NATIVE_GRAPH_WRITER()
    space = explorer.bound["native_world_id"]
    root = initialize_empty_knowledge_space(
        repository=repo, space_id=space, initialization_id="record-explorer-fixture",
        created_at=datetime(2026, 10, 31, tzinfo=UTC),
        domain_contract=explorer.lane.domain, semantic_profile=explorer.lane.profile,
        graph_schema=NATIVE_AUDIENCE_GRAPH_SCHEMA,
    )
    monkeypatch.setattr(service.native, "repository", lambda **_: repo)
    monkeypatch.setattr(service.native, "read_repository", _NATIVE_GRAPH_READER)
    return repo, root.published_revision_id


def _converted_explorer_repo(explorer, monkeypatch, native_core_dsn):
    from tests.test_record_statement_write import convert_lane

    repo, revision_id = _postgres_explorer_repo(explorer, monkeypatch, native_core_dsn)
    convert_lane(repo.record_database, explorer.bound["native_world_id"], revision_id)
    return repo


def test_recent_connections_reads_only_admitted_links_at_the_current_head(
    explorer, monkeypatch, native_core_dsn,
):
    from application_state.graph_support import GraphSupportGeneration
    from dungeonmind.infrastructure.postgres.vnext_knowledge import PostgresKnowledgeRevisionRepository
    from apps.live_control_server.integrations.dungeonmind.record_document_source import receipt as read_receipt

    repo = _converted_explorer_repo(explorer, monkeypatch, native_core_dsn)
    source = _create_test_object(explorer, "Fixture Scout", "person")
    target = _create_test_object(explorer, "Fixture Crossing", "location")
    ready = _prepare(explorer, "connect", source_id=source, target_id=target, predicate="located_in")
    assert ready.status_code == 200 and ready.json()["status"] == "prepared", ready.text
    operation = ready.json()["operation_id"]
    save = explorer.client.post("/api/live/native-graph-explorer/confirm", json={
        "managed_world_id": "managed", "operation_id": operation,
    })
    assert save.status_code == 200 and save.json()["status"] == "committed", save.text
    world, space = explorer.bound["managed_world_id"], explorer.bound["native_world_id"]
    revision = repo.get_head(space).head_revision_id
    support = GraphSupportGeneration(world, space, explorer.bound["binding_version"], uuid4(), uuid4())
    monkeypatch.setattr(service.display, "_support", lambda *_: support)
    export = Mock(side_effect=AssertionError("recent connections must not reconstruct the Graph"))
    monkeypatch.setattr(PostgresKnowledgeRevisionRepository, "_read_record_graph", export)

    route = "/api/live/native-graph-explorer/recent-connections"
    response = explorer.client.post(route, json={"managed_world_id": world})
    assert response.status_code == 200 and response.headers["cache-control"] == "private, no-store"
    data = response.json()
    assert data["scope"]["native_world_id"] == space
    assert data["scope"]["revision_id"] == revision
    assert len(data["connections"]) == 1
    connection = data["connections"][0]
    assert connection["source"] == {"id": source, "label": "Fixture Scout"}
    assert connection["target"] == {"id": target, "label": "Fixture Crossing"}
    assert connection["predicate"] == "located_in"

    source_id = service._source_admission_id(operation, explorer.principal.subject, explorer.bound)
    receipt = read_receipt(repo, space, source_id, lambda: None)
    assert receipt is not None
    repo.withdraw_native_source(
        space_id=space, source_artifact_id=receipt.source_artifact_id,
        source_revision_id=receipt.source_revision_id,
    )
    withdrawn = explorer.client.post(route, json={"managed_world_id": world})
    assert withdrawn.status_code == 204 and not withdrawn.content
    export.assert_not_called()


def test_find_returns_current_admitted_record_without_export(explorer, monkeypatch, native_core_dsn):
    from dungeonmind.application.vnext.errors import KnowledgeStaleParentRevisionError
    from dungeonmind.infrastructure.postgres import record_identity

    from apps.live_control_server.integrations.dungeonmind.record_document_source import receipt as read_receipt

    repo = _converted_explorer_repo(explorer, monkeypatch, native_core_dsn)
    ready = _prepare(explorer, "create_object", name="Fixture Witness", object_kind="person")
    assert ready.status_code == 200 and ready.json()["status"] == "prepared", ready.text
    operation = ready.json()["operation_id"]
    saved = explorer.client.post("/api/live/native-graph-explorer/confirm", json={
        "managed_world_id": "managed", "operation_id": operation,
    })
    assert saved.status_code == 200 and saved.json()["status"] == "committed", saved.text
    space = explorer.bound["native_world_id"]
    revision = repo.get_head(space).head_revision_id
    admission = service._source_admission_id(operation, explorer.principal.subject, explorer.bound)
    source = read_receipt(repo, space, admission, lambda: None)
    assert source is not None

    export = Mock(side_effect=AssertionError("Find must not open the full graph"))
    monkeypatch.setattr(service, "_graph_envelope", export)
    monkeypatch.setattr(service.native, "read_context", export)
    request = {"managed_world_id": "managed", "query": "  fixture witness  "}
    route = "/api/live/native-graph-explorer/find"
    response = explorer.client.post(route, json=request)
    assert response.status_code == 200, response.text
    assert response.json() == {
        "scope": {
            "managed_world_id": "managed", "native_world_id": space,
            "binding_version": explorer.bound["binding_version"], "revision_id": revision,
            "scope_mode": "world", "campaign_id": None,
        },
        "matches": [{"node_id": saved.json()["created_node_id"], "label": "Fixture Witness"}],
    }

    partial = explorer.client.post(route, json={**request, "query": "Fixture"})
    assert partial.status_code == 200, partial.text
    assert partial.json()["matches"] == []

    repo.withdraw_native_source(
        space_id=space, source_artifact_id=source.source_artifact_id,
        source_revision_id=source.source_revision_id,
    )
    withdrawn = explorer.client.post(route, json=request)
    assert withdrawn.status_code == 200, withdrawn.text
    assert withdrawn.json()["scope"]["revision_id"] == revision
    assert withdrawn.json()["matches"] == []

    monkeypatch.setattr(record_identity, "read_record_identities", Mock(
        side_effect=KnowledgeStaleParentRevisionError(
            space_id=space, expected_parent_revision_id=revision, actual_head_revision_id="new-revision",
        ),
    ))
    stale = explorer.client.post(route, json=request)
    assert stale.status_code == 409, stale.text
    assert stale.json()["detail"]["code"] == "stale_revision"
    export.assert_not_called()


@pytest.mark.parametrize("rebound", [False, True])
def test_graph_reuses_request_binding_and_rechecks_at_egress(
    explorer, monkeypatch, native_core_dsn, rebound,
):
    _converted_explorer_repo(explorer, monkeypatch, native_core_dsn)
    resolve = service.native.binding
    calls = []

    def binding(managed_world_id):
        calls.append(managed_world_id)
        bound = resolve(managed_world_id)
        if rebound and len(calls) == 2:
            bound["binding_version"] += 1
        return bound

    monkeypatch.setattr(service.native, "binding", binding)
    response = _read(explorer)
    assert calls == [explorer.bound["managed_world_id"]] * 2
    if rebound:
        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "binding_changed"
    else:
        assert response.status_code == 200
        assert response.json()["binding_version"] == explorer.bound["binding_version"]


def _create_test_object(explorer, name, kind):
    ready = _prepare(explorer, "create_object", name=name, object_kind=kind)
    assert ready.status_code == 200 and ready.json()["status"] == "prepared", ready.text
    result = explorer.client.post("/api/live/native-graph-explorer/confirm", json={
        "managed_world_id": "managed", "operation_id": ready.json()["operation_id"],
    })
    assert result.status_code == 200 and result.json()["status"] == "committed", result.text
    return result.json()["created_node_id"]


def test_hosted_create_shares_owner_and_binding_reads_across_record_guards(
    explorer, monkeypatch, native_core_dsn, application_state_dsn,
):
    from dataclasses import asdict

    import psycopg

    from application_state.native_graph_explorer import NativeGraphExplorerStore
    from application_state.world_catalog import service as catalog
    from application_state.world_catalog.types import NativeGraphBindingRecord
    from apps.live_control_server.services.hosted_auth import (
        AUTH_MODE_ENV, DEPLOYMENT_ENVIRONMENT_ENV, HOSTED_WORLD_ACCESS_ENV,
    )
    from apps.live_control_server.services import native_graph_record_admission as admission
    from apps.live_control_server.services.hosted_native_graph_access import HostedOwnerGraphPrincipal
    from apps.live_control_server.services.managed_world_graph_projection import resolve_managed_world_binding
    from tests.application_state.test_world_catalog_postgres import _world

    repo = _converted_explorer_repo(explorer, monkeypatch, native_core_dsn)
    world = explorer.bound["managed_world_id"]
    space = explorer.bound["native_world_id"]
    owner = "subject:owner"
    parent = repo.get_head(space).head_revision_id
    binding = NativeGraphBindingRecord(
        native_world_id=space, binding_version=explorer.bound["binding_version"], status="active",
        validated_at="2026-10-20T04:05:06Z", validated_head_revision_id=parent,
    )
    catalog.save_world(_world(world, binding=binding, owner=owner), expected_revision=0)
    monkeypatch.setenv(DEPLOYMENT_ENVIRONMENT_ENV, "production")
    monkeypatch.setenv(AUTH_MODE_ENV, "hosted_dms")
    monkeypatch.setenv(HOSTED_WORLD_ACCESS_ENV, json.dumps({world: [owner]}))
    principal = HostedOwnerGraphPrincipal(f"hosted_dms:{owner}", "gm", "hosted_owner", world, owner)
    explorer.app.dependency_overrides[native_graph_explorer_dependency] = lambda: principal
    monkeypatch.setattr(service.native, "binding", lambda world: asdict(resolve_managed_world_binding(world)))
    def scoped_store(subject, world_id):
        return NativeGraphExplorerStore(subject, world_id, max_operations=1)

    monkeypatch.setattr(service, "NativeGraphExplorerStore", scoped_store)
    route = "/api/live/native-graph-explorer/"

    with monkeypatch.context() as cold:
        full_graph_read = Mock(side_effect=AssertionError("Add context must not load the Graph"))
        cold.setattr(service, "_graph_envelope", full_graph_read)
        cold.setattr(service.native, "read_context", full_graph_read)
        context = explorer.client.post(route + "create-context", json={"managed_world_id": world})
        assert context.status_code == 200, context.text
        context = context.json()
        assert context["schema"] == "dmb_native_graph_create_context_v1"
        assert context["managed_world_id"] == world
        assert context["native_world_id"] == space
        assert context["binding_version"] == binding.binding_version
        assert context["revision_id"] == parent
        assert context["capabilities"]["create"] and "person" in context["capabilities"]["object_kinds"]
        assert "graph" not in context
        full_graph_read.assert_not_called()

    execute = psycopg.Cursor.execute
    app_reads = []
    catalog_connections = []
    journal_statements = []
    disconnect_after_readback = False

    def capture(cursor, query, *args, **kwargs):
        nonlocal disconnect_after_readback
        if isinstance(query, str):
            if "application_state.native_graph_explorer_operations" in query:
                if query.startswith("INSERT "):
                    journal_statements.append("insert returning" if "RETURNING" in query else "insert")
                elif query.startswith("SELECT count("):
                    journal_statements.append("count")
                elif query.startswith("SELECT "):
                    journal_statements.append("read")
            catalog_read = None
            if "SELECT owner_subject FROM workspace.managed_world" in query:
                catalog_read = "owner"
            elif "workspace.world_native_binding" in query:
                catalog_read = "owner and binding" if "world.owner_subject" in query else "binding"
            if catalog_read:
                app_reads.append(catalog_read)
                catalog_connections.append(cursor.connection)
                if disconnect_after_readback:
                    disconnect_after_readback = False
                    cursor.connection.close()
        return execute(cursor, query, *args, **kwargs)

    monkeypatch.setattr(psycopg.Cursor, "execute", capture)
    body = {
        "managed_world_id": world,
        "native_world_id": context["native_world_id"],
        "binding_version": context["binding_version"],
        "expected_revision_id": context["revision_id"],
        "operation_id": str(uuid4()),
        "kind": "create_object",
        "name": "Fixture Witness",
        "object_kind": "person",
    }
    review = explorer.client.post(route + "prepare", json=body)
    assert review.status_code == 200 and review.json()["status"] == "prepared", review.text
    review_reads = app_reads.copy()
    assert len({id(conn) for conn in catalog_connections}) == 1
    review_connection = catalog_connections[0]
    assert review_connection.autocommit and review_connection.closed
    review_journal_statements = journal_statements.copy()
    confirmation = {"managed_world_id": world, "operation_id": body["operation_id"]}
    compact = {"X-Buddy-Graph-Response": "change-v1"}

    def set_owner(subject):
        with psycopg.connect(application_state_dsn) as conn:
            conn.execute("UPDATE workspace.managed_world SET owner_subject=%s WHERE world_id=%s", (subject, world))

    active_head = admission._active_head

    def revoke_after_head(*args, **kwargs):
        result = active_head(*args, **kwargs)
        set_owner("subject:replacement")
        return result

    with monkeypatch.context() as add_context_revocation:
        add_context_revocation.setattr(admission, "_active_head", revoke_after_head)
        denied = explorer.client.post(route + "create-context", json={"managed_world_id": world})
        assert denied.status_code == 403, denied.text
        assert "revision_id" not in denied.json()
    set_owner(owner)

    prepare = service.prepare

    def revoke_after_prepare(*args, **kwargs):
        result = prepare(*args, **kwargs)
        set_owner("subject:replacement")
        return result

    catalog_connections.clear()
    with monkeypatch.context() as late_preparation_revocation:
        late_preparation_revocation.setattr(service, "prepare", revoke_after_prepare)
        denied = explorer.client.post(route + "prepare", json=body)
        assert denied.status_code == 403, denied.text
        assert "review" not in denied.json()
        assert len({id(conn) for conn in catalog_connections}) == 1
        assert catalog_connections[0] is not review_connection and catalog_connections[0].closed
    set_owner(owner)

    authorize_binding = service.native.binding_for_owner
    owner_binding_reads = 0

    def revoke_at_confirmation_entry(*args, **kwargs):
        nonlocal owner_binding_reads
        owner_binding_reads += 1
        if owner_binding_reads == 2:
            set_owner("subject:replacement")
        return authorize_binding(*args, **kwargs)

    head_before_confirmation = repo.get_head(space).head_revision_id
    journal_statements.clear()
    with monkeypatch.context() as entry_revocation:
        entry_revocation.setattr(service.native, "binding_for_owner", revoke_at_confirmation_entry)
        denied = explorer.client.post(route + "confirm", json=confirmation, headers=compact)
        assert denied.status_code == 403, denied.text
        assert owner_binding_reads == 2
        assert not journal_statements
        assert repo.get_head(space).head_revision_id == head_before_confirmation
    set_owner(owner)

    inspect_head = admission._inspect_head
    read_head = Mock(wraps=admission._read_head)
    transferred = False

    def revoke_before_catalog_binding(cursor, query, *args, **kwargs):
        nonlocal transferred
        if not transferred and isinstance(query, str) and "workspace.world_native_binding" in query:
            transferred = True
            set_owner("subject:replacement")
        return capture(cursor, query, *args, **kwargs)

    def inspect_with_transfer(*args, **kwargs):
        with monkeypatch.context() as during_inspection:
            during_inspection.setattr(psycopg.Cursor, "execute", revoke_before_catalog_binding)
            return inspect_head(*args, **kwargs)

    with monkeypatch.context() as at_inspection:
        at_inspection.setattr(admission, "_inspect_head", inspect_with_transfer)
        at_inspection.setattr(admission, "_read_head", read_head)
        denied = explorer.client.post(route + "confirm", json=confirmation, headers=compact)
        assert denied.status_code == 403, denied.text
        assert transferred
        read_head.assert_not_called()
        assert repo.get_head(space).head_revision_id == head_before_confirmation
    set_owner(owner)

    app_reads.clear()
    catalog_connections.clear()
    saved = explorer.client.post(route + "confirm", json=confirmation, headers=compact)
    assert saved.status_code == 200 and saved.json()["status"] == "committed", saved.text
    assert saved.json()["change"]["created_node_id"]
    assert "owner and binding" in review_reads and "owner and binding" in app_reads
    assert len(review_reads) <= 16
    assert len(app_reads) == 19, app_reads
    assert len({id(conn) for conn in catalog_connections}) == 1
    saved_connection = catalog_connections[0]
    assert saved_connection.autocommit and saved_connection.closed

    head = repo.get_head(space).head_revision_id
    app_reads.clear()
    catalog_connections.clear()
    repeated = explorer.client.post(route + "confirm", json=confirmation, headers=compact)
    assert repeated.status_code == 200
    assert repeated.json()["change"] == saved.json()["change"]
    assert repo.get_head(space).head_revision_id == head
    assert len(app_reads) == 16, app_reads
    assert len({id(conn) for conn in catalog_connections}) == 1
    repeated_connection = catalog_connections[0]
    assert repeated_connection is not saved_connection and repeated_connection.closed

    from apps.live_control_server.services import native_graph_record_commit

    read_committed = native_graph_record_commit._committed

    def revoke_after_readback(*args, **kwargs):
        result = read_committed(*args, **kwargs)
        set_owner("subject:replacement")
        return result

    with monkeypatch.context() as late_revocation:
        late_revocation.setattr(native_graph_record_commit, "_committed", revoke_after_readback)
        denied = explorer.client.post(route + "operations/read", json=confirmation, headers=compact)
        assert denied.status_code == 403, denied.text
        assert "change" not in denied.json()
        assert repo.get_head(space).head_revision_id == head

    set_owner(owner)

    def disconnect_catalog_after_readback(*args, **kwargs):
        nonlocal disconnect_after_readback
        result = read_committed(*args, **kwargs)
        disconnect_after_readback = True
        return result

    with monkeypatch.context() as interrupted:
        interrupted.setattr(native_graph_record_commit, "_committed", disconnect_catalog_after_readback)
        unavailable = explorer.client.post(route + "operations/read", json=confirmation, headers=compact)
        assert unavailable.status_code == 503, unavailable.text
        assert not disconnect_after_readback
        assert repo.get_head(space).head_revision_id == head

    def revoke_and_disconnect_after_readback(*args, **kwargs):
        result = disconnect_catalog_after_readback(*args, **kwargs)
        set_owner("subject:replacement")
        return result

    with monkeypatch.context() as interrupted:
        interrupted.setattr(native_graph_record_commit, "_committed", revoke_and_disconnect_after_readback)
        denied = explorer.client.post(route + "operations/read", json=confirmation, headers=compact)
        assert denied.status_code == 403, denied.text
        assert not disconnect_after_readback
        assert repo.get_head(space).head_revision_id == head
    set_owner(owner)

    recovered = explorer.client.post(route + "operations/read", json=confirmation, headers=compact)
    assert recovered.status_code == 200, recovered.text
    assert recovered.json()["change"] == saved.json()["change"]

    blocked = explorer.client.post(route + "prepare", json={
        **body,
        "name": "Second Fixture Witness",
        "expected_revision_id": head,
        "operation_id": str(uuid4()),
    })
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["code"] == "operation_limit_reached"
    assert repo.get_head(space).head_revision_id == head
    assert review_journal_statements == ["read", "insert returning", "read"]


def test_create_review_confirm_replay_and_created_id_come_from_native_receipt(
    explorer, monkeypatch, native_core_dsn,
):
    x = explorer
    repo = _converted_explorer_repo(x, monkeypatch, native_core_dsn)
    graph = _read(x).json()["graph"]
    request = {
        "managed_world_id": "managed",
        "native_world_id": x.bound["native_world_id"],
        "binding_version": x.bound["binding_version"],
        "expected_revision_id": graph["revision_id"],
        "operation_id": str(uuid4()),
        "kind": "create_object",
        "name": "Ariadne",
        "object_kind": "person",
    }
    prepared = x.client.post("/api/live/native-graph-explorer/prepare", json=request)
    assert prepared.status_code == 200, prepared.text
    p = prepared.json()
    assert p["status"] == "prepared" and p["operation_id"] == request["operation_id"]
    assert p["schema"] == "dmb_native_graph_explorer_v1"
    assert p["managed_world_id"] == "managed"
    assert p["native_world_id"] == x.bound["native_world_id"]
    assert p["binding_version"] == x.bound["binding_version"]
    assert p["review"]["summary"] == "Create person “Ariadne” in the selected World."
    source_id = service._source_admission_id(
        request["operation_id"], x.principal.subject, x.bound
    )
    from apps.live_control_server.integrations.dungeonmind.record_document_source import receipt as read_receipt

    receipt = read_receipt(repo, x.bound["native_world_id"], source_id, lambda: None)
    assert (
        receipt is not None
        and receipt.publication_receipt.expected_parent_revision_id
        == graph["revision_id"]
    )
    assert _read(x).json()["graph"]["nodes"] == []

    body = {"managed_world_id": "managed", "operation_id": request["operation_id"]}
    from apps.live_control_server.services import native_graph_record_commit
    from worldkeeper.integrations.dungeonmind import record_commit as keeper_commit

    compile_plan = Mock(wraps=keeper_commit.compile_prepared_change_to_dungeonmind)
    monkeypatch.setattr(keeper_commit, "compile_prepared_change_to_dungeonmind", compile_plan)
    monkeypatch.setattr(native_graph_record_commit, "compile_prepared_change_to_dungeonmind", compile_plan, raising=False)
    confirmed = x.client.post("/api/live/native-graph-explorer/confirm", json=body)
    assert confirmed.status_code == 200, confirmed.text
    compile_plan.assert_called_once()
    first = confirmed.json()
    assert first["status"] == "committed"
    created_id = first["created_node_id"]
    assert created_id.startswith("ent:")
    assert created_id in {node["id"] for node in first["graph"]["graph"]["nodes"]}
    journal = InMemoryExplorerStore(x.principal.subject, "managed").get_operation(request["operation_id"])
    assert journal["committed"]["object_results"][0]["durable_object_id"] == created_id

    replay = x.client.post("/api/live/native-graph-explorer/confirm", json=body)
    assert replay.status_code == 200, replay.text
    assert replay.json()["created_node_id"] == created_id
    operation = x.client.post(
        "/api/live/native-graph-explorer/operations/read", json=body
    )
    assert operation.status_code == 200, operation.text
    assert operation.json()["status"] == "committed"
    assert operation.json()["schema"] == "dmb_native_graph_explorer_v1"
    assert operation.json()["created_node_id"] == created_id
    assert (
        len(
            [
                node
                for node in operation.json()["graph"]["graph"]["nodes"]
                if node["id"] == created_id
            ]
        )
        == 1
    )
    assert (
        repo.get_head(x.bound["native_world_id"]).head_revision_id
        == first["graph"]["graph"]["revision_id"]
    )

    target = _create_test_object(x, "Tower", "location")
    ready = _prepare(x, "connect", source_id=created_id, target_id=target, predicate="located_in")
    assert ready.status_code == 200 and ready.json()["status"] == "prepared", ready.text
    link = x.client.post("/api/live/native-graph-explorer/confirm", json={
        "managed_world_id": "managed", "operation_id": ready.json()["operation_id"],
    })
    assert link.status_code == 200 and link.json()["status"] == "committed", link.text
    assert {
        "id": link.json()["assertion_id"],
        "source_id": created_id,
        "target_id": target,
        "predicate": "located_in",
    } in link.json()["graph"]["graph"]["edges"]
    duplicate = _prepare(x, "connect", source_id=created_id, target_id=target, predicate="located_in")
    assert duplicate.status_code == 200, duplicate.text
    response = duplicate.json()
    assert response["status"] == "already_exists"
    assert response["schema"] == "dmb_native_graph_explorer_v1"
    assert response["managed_world_id"] == "managed"
    assert response["native_world_id"] == x.bound["native_world_id"]
    assert response["binding_version"] == x.bound["binding_version"]


@pytest.mark.parametrize("change", ["hidden", "reversed", "other_predicate", "different_assertion"])
def test_connection_receipt_requires_the_same_visible_directed_assertion(explorer, monkeypatch, change):
    request, _, committed = _publish_custom_connection(explorer)
    body = {"managed_world_id": "managed", "operation_id": request["operation_id"]}
    assertion_id = committed["assertion_id"]
    original = service._graph_envelope

    def changed_view(bound, principal, **kwargs):
        envelope = original(bound, principal, **kwargs)
        edges = envelope["graph"]["edges"]
        edge = next(item for item in edges if item["id"] == assertion_id)
        if change == "hidden":
            edges.remove(edge)
        elif change == "reversed":
            edge["source_id"], edge["target_id"] = edge["target_id"], edge["source_id"]
        elif change == "other_predicate":
            edge["predicate"] = "located_in"
        else:
            edge["id"] = "other"
        return envelope

    monkeypatch.setattr(service, "_graph_envelope", changed_view)
    replay = explorer.client.post("/api/live/native-graph-explorer/operations/read", json=body)
    assert replay.status_code == 200, replay.text
    assert replay.json()["status"] == "committed"
    assert "assertion_id" not in replay.json()
    assert "created_node_id" not in replay.json()


def test_recovered_connection_uses_visible_commit_labels_after_a_head_change(explorer, monkeypatch):
    from apps.live_control_server.services.conversation_graph_write import committed_reply

    request, ids, committed = _publish_custom_connection(explorer)
    original = service._graph_envelope
    seen = []

    def renamed(bound, principal, **kwargs):
        envelope = original(bound, principal, **kwargs)
        seen.append(kwargs.get("revision_id"))
        if not kwargs.get("revision_id"):
            envelope["graph"]["revision_id"] = "later"
            next(n for n in envelope["graph"]["nodes"] if n["id"] == ids["alice"])["name"] = "Later name"
        return envelope

    monkeypatch.setattr(service, "_graph_envelope", renamed)
    response = explorer.client.post("/api/live/native-graph-explorer/operations/read",
                                    json={"managed_world_id": "managed", "operation_id": request["operation_id"]})
    assert response.status_code == 200, response.text
    assert seen == [None, committed["graph"]["graph"]["revision_id"]]
    original_reply = committed_reply(committed, "graph_connect")
    assert "Alice" in original_reply.receipt.change.after
    assert committed_reply(response.json(), "graph_connect") == original_reply


def _publish_custom_connection(x):
    ids = _seed_objects(x)
    graph = _read(x).json()["graph"]
    request = {
        "managed_world_id": "managed",
        "native_world_id": x.bound["native_world_id"],
        "binding_version": x.bound["binding_version"],
        "expected_revision_id": graph["revision_id"],
        "operation_id": str(uuid4()),
        "kind": "connect",
        "source_id": ids["alice"],
        "target_id": ids["tower"],
        "predicate": "works_at",
    }
    _seed_snapshot_review(x, x.lane.repo, request, committed=True)
    body = {"managed_world_id": "managed", "operation_id": request["operation_id"]}
    committed = x.client.post("/api/live/native-graph-explorer/confirm", json=body)
    assert committed.status_code == 200, committed.text
    assert committed.json()["status"] == "committed"
    return request, ids, committed.json()


def test_opted_in_custom_connection_uses_only_actual_open_namespace(explorer):
    x = explorer
    request, ids, committed = _publish_custom_connection(x)
    edge = next(
        item
        for item in committed["graph"]["graph"]["edges"]
        if item["source_id"] == ids["alice"] and item["target_id"] == ids["tower"]
    )
    assert edge["predicate"] == "works_at"
    publication = x.lane.repo.get_prospective_publication(
        x.bound["native_world_id"],
        service._publication_id(request["operation_id"], x.principal.subject, x.bound),
    )
    native_result = next(
        row
        for row in publication.prospective_result.results
        if row.client_op_id == "new-relationship"
    )
    revision = x.lane.repo.get_revision(
        x.bound["native_world_id"], publication.prospective_result.published_revision_id
    )
    assertion = next(
        row
        for row in revision.graph_payload["assertions"]
        if row["assertion_id"] == native_result.durable_id
    )
    assert assertion["predicate"] == "dungeonbuddy.custom:works_at"


def test_custom_connection_rejects_caller_namespace_prefix(explorer):
    x = explorer
    ids = _seed_objects(x)
    graph = _read(x).json()["graph"]
    response = x.client.post(
        "/api/live/native-graph-explorer/prepare",
        json={
            "managed_world_id": "managed",
            "native_world_id": x.bound["native_world_id"],
            "binding_version": x.bound["binding_version"],
            "expected_revision_id": graph["revision_id"],
            "operation_id": str(uuid4()),
            "kind": "connect",
            "source_id": ids["alice"],
            "target_id": ids["tower"],
            "predicate": "story:knows",
        },
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_predicate"


def test_operation_id_reuse_and_cross_principal_read_fail_closed(explorer, monkeypatch, native_core_dsn):
    from apps.live_control_server.integrations.dungeonmind.record_document_source import receipt as read_receipt

    x = explorer
    repo = _converted_explorer_repo(x, monkeypatch, native_core_dsn)
    graph = _read(x).json()["graph"]
    operation_id = str(uuid4())
    request = {
        "managed_world_id": "managed",
        "native_world_id": x.bound["native_world_id"],
        "binding_version": x.bound["binding_version"],
        "expected_revision_id": graph["revision_id"],
        "operation_id": operation_id,
        "kind": "create_object",
        "name": "One",
        "object_kind": "person",
    }
    first = x.client.post("/api/live/native-graph-explorer/prepare", json=request)
    assert first.status_code == 200 and first.json()["status"] == "prepared"
    changed = {**request, "name": "Two"}
    conflict = x.client.post("/api/live/native-graph-explorer/prepare", json=changed)
    assert (
        conflict.status_code == 409
        and conflict.json()["detail"]["code"] == "operation_id_conflict"
    )

    original_source_id = service._source_admission_id(
        operation_id, x.principal.subject, x.bound
    )
    other = NativeGraphPrincipal("other-gm", "gm", "local_operator")
    x.app.dependency_overrides[native_graph_explorer_dependency] = lambda: other
    not_found = x.client.post(
        "/api/live/native-graph-explorer/operations/read",
        json={"managed_world_id": "managed", "operation_id": operation_id},
    )
    assert not_found.status_code == 200 and not_found.json()["status"] == "not_found"
    assert not_found.json()["schema"] == "dmb_native_graph_explorer_v1"
    assert not_found.json()["native_world_id"] == x.bound["native_world_id"]
    current_revision = _read(x).json()["graph"]["revision_id"]
    other_prepare = x.client.post(
        "/api/live/native-graph-explorer/prepare",
        json={**request, "expected_revision_id": current_revision},
    )
    assert (
        other_prepare.status_code == 200
        and other_prepare.json()["status"] == "prepared"
    )
    other_source_id = service._source_admission_id(operation_id, other.subject, x.bound)
    assert other_source_id != original_source_id
    assert service._publication_id(
        operation_id, other.subject, x.bound
    ) != service._publication_id(operation_id, x.principal.subject, x.bound)
    assert (
        read_receipt(repo, x.bound["native_world_id"], original_source_id, lambda: None)
        is not None
    )
    assert (
        read_receipt(repo, x.bound["native_world_id"], other_source_id, lambda: None)
        is not None
    )


def test_forged_world_binding_and_unbound_world_do_not_select_native_authority(
    explorer,
):
    x = explorer
    graph = _read(x).json()["graph"]
    request = {
        "managed_world_id": "managed",
        "native_world_id": "another-native-world",
        "binding_version": x.bound["binding_version"],
        "expected_revision_id": graph["revision_id"],
        "operation_id": str(uuid4()),
        "kind": "create_object",
        "name": "Forged",
        "object_kind": "person",
    }
    forged = x.client.post("/api/live/native-graph-explorer/prepare", json=request)
    assert (
        forged.status_code == 409
        and forged.json()["detail"]["code"] == "binding_changed"
    )
    unbound = _read(x, "foreign")
    assert (
        unbound.status_code == 404
        and unbound.json()["detail"]["code"] == "managed_world_not_found"
    )


def test_binding_change_after_prepare_is_unknown_and_never_retargets(
    explorer, monkeypatch
):
    x = explorer
    graph = _read(x).json()["graph"]
    request = {
        "managed_world_id": "managed",
        "native_world_id": x.bound["native_world_id"],
        "binding_version": x.bound["binding_version"],
        "expected_revision_id": graph["revision_id"],
        "operation_id": str(uuid4()),
        "kind": "create_object",
        "name": "Never retarget",
        "object_kind": "location",
    }
    _seed_snapshot_review(x, x.lane.repo, request, committed=False)
    x.bound["native_world_id"] = "native-new-binding"
    x.bound["binding_version"] += 1
    body = {"managed_world_id": "managed", "operation_id": request["operation_id"]}
    result = x.client.post("/api/live/native-graph-explorer/confirm", json=body)
    assert result.status_code == 200 and result.json()["status"] == "unknown"
    assert "different World" in result.json()["message"]
    assert (
        x.lane.repo.get_prospective_publication(
            x.lane.bound["native_world_id"],
            service._publication_id(
                request["operation_id"], x.principal.subject, x.bound
            ),
        )
        is None
    )


@pytest.mark.parametrize(
    "status,partial",
    [
        ("reserved", {}),
        ("unknown", {}),
        ("prepared", {}),
        ("committed", {}),
        ("unknown", {"parent_revision_id": "saved-review-parent"}),
        ("unknown", {"source_admission_id": "saved-admission"}),
        ("unknown", {"source_receipt": {"saved": True}}),
        ("unknown", {"committed": {"saved": True}}),
    ],
)
def test_prepare_retry_action_requires_an_intact_pre_review_journal(status, partial):
    record = {
        "status": status,
        "prepared": None,
        "operation_id": "same-operation",
        "managed_world_id": "managed",
        "native_world_id": "native",
        "binding_version": 1,
        **partial,
    }
    result = service._operation_lookup(record, {}, None, None)
    expected = status in {"reserved", "unknown"} and not partial
    assert (result.get("recovery_action") == "retry_prepare") is expected


def test_unconverted_graph_owns_no_runtime_writer(explorer, monkeypatch, native_core_dsn):
    from dungeonmind.infrastructure.postgres import vnext_knowledge

    repo, revision_id = _postgres_explorer_repo(explorer, monkeypatch, native_core_dsn)
    space = explorer.bound["native_world_id"]
    before = repo.get_head(space)

    def no_writer(*args, **kwargs):
        pytest.fail("Graph preparation invoked the snapshot writer")

    monkeypatch.setattr(vnext_knowledge, "_insert_revision", no_writer)
    monkeypatch.setattr(service.transport, "runtime", no_writer)
    operation_id = str(uuid4())
    result = explorer.client.post("/api/live/native-graph-explorer/prepare", json={
        **explorer.bound, "expected_revision_id": revision_id,
        "operation_id": operation_id, "kind": "create_object",
        "name": "Unpublished Person", "object_kind": "person",
    })
    assert result.status_code == 503
    assert result.json()["detail"]["code"] == "native_preparation_unavailable"
    assert repo.get_head(space) == before
    assert (explorer.principal.subject, explorer.bound["managed_world_id"], operation_id) not in (
        InMemoryExplorerStore.rows
    )


def _seed_snapshot_review(explorer, repo, request, *, committed, store=None):
    from dungeonmind.application.vnext import publish_native_text_source_evidence
    from dungeonmind.application.vnext.builder import NATIVE_AUDIENCE_GRAPH_SCHEMA

    request_type = {
        "create_object": service.NativeGraphExplorerCreateRequest,
        "connect": service.NativeGraphExplorerConnectRequest,
        "create_and_connect": service.NativeGraphExplorerCreateAndConnectRequest,
    }[request["kind"]]
    payload = service._normalize_request(request_type.model_validate(request))
    operation_id = payload["operation_id"]
    space = payload["native_world_id"]
    principal, bound = explorer.principal, explorer.bound
    prior = payload["expected_revision_id"]
    now = service._now()
    domain, profile = service.native.descriptors(repo, space, prior)
    source_id = service._source_admission_id(operation_id, principal.subject, bound)
    source = publish_native_text_source_evidence(
        repository=repo, domain_contract=domain, semantic_profile=profile,
        request=service._source_request(payload, source_id, created_at=now),
    )
    context, access = service.native.access_context(repo, space)
    receipt = service._source_matches(repo, bound, payload, principal.subject, access, source)
    runtime = transport.runtime(
        repo, domain, profile, now=now, operation_id=service._publication_id(operation_id, principal.subject, bound),
    )
    plan = runtime.prepare_change(service._intent(
        payload, receipt["evidence_ref_id"], space, profile, principal_subject=principal.subject,
        audience_schema=access.parsed.graph_schema == NATIVE_AUDIENCE_GRAPH_SCHEMA,
    ))
    transport.verify_prepared_parent(plan, context)
    if store is None:
        store = InMemoryExplorerStore(principal.subject, payload["managed_world_id"])
    with store.atomic():
        service._reserve_operation(store, payload, service.canonical_json(payload), bound, None)
        store.mark_prepared(
            operation_id, source_admission_id=source_id, source_receipt_json=service.canonical_json(receipt),
            parent_revision_id=plan.expected_parent_revision_id,
            prepared_json=transport.canonical(transport.encode_prepared(plan)).decode(), updated_at=now,
        )
    if committed:
        result = runtime.commit_prepared_change(plan, confirmed_by=principal.subject)
        assert result.verification.exact_child_read_back
        return result


@pytest.mark.parametrize("committed", [True, False])
def test_converted_graph_recovery_uses_read_only_postgres(explorer, native_core_dsn, monkeypatch, committed):
    from dungeonmind.application.vnext import initialize_empty_knowledge_space
    from dungeonmind.application.vnext.builder import NATIVE_AUDIENCE_GRAPH_SCHEMA
    from tests.test_record_statement_write import convert_lane

    x = explorer
    space = x.bound["native_world_id"]
    monkeypatch.setenv("DUNGEONMIND_WORLD_GRAPH_AUTHORITY_DATABASE_URL", native_core_dsn)
    repo = _NATIVE_GRAPH_WRITER()
    monkeypatch.setattr(service.native, "repository", lambda **_: repo)
    monkeypatch.setattr(service.native, "read_repository", _NATIVE_GRAPH_READER)
    root = initialize_empty_knowledge_space(
        repository=repo, space_id=space, initialization_id="historical-graph-fixture",
        created_at=datetime(2026, 10, 31, tzinfo=UTC),
        domain_contract=x.lane.domain, semantic_profile=x.lane.profile,
        graph_schema=NATIVE_AUDIENCE_GRAPH_SCHEMA,
    )
    operation_id = str(uuid4())
    request = {
        **x.bound, "expected_revision_id": root.published_revision_id,
        "operation_id": operation_id, "kind": "create_object",
        "name": "Synthetic Person", "object_kind": "person",
    }
    prefix = "/api/live/native-graph-explorer"
    _seed_snapshot_review(x, repo, request, committed=committed)
    body = {"managed_world_id": "managed", "operation_id": operation_id}
    expected = None
    if committed:
        result = x.client.post(prefix + "/operations/read", json=body)
        assert result.status_code == 200 and result.json()["status"] == "committed", result.text
        expected = result.json()["created_node_id"]

    head = repo.get_head(space)
    convert_lane(repo.record_database, space, head.head_revision_id)
    reader = _NATIVE_GRAPH_READER()
    with reader.record_database.transaction() as conn:
        assert conn.execute("SHOW transaction_read_only").fetchone()["transaction_read_only"] == "on"

    def no_writer(*args, **kwargs):
        pytest.fail("Converted Graph recovery reopened the writable repository")

    monkeypatch.setattr(service.native, "repository", no_writer)
    row = InMemoryExplorerStore.rows[(x.principal.subject, "managed", operation_id)]
    row.update(status="unknown", committed_json=None, committed_sha256=None)
    recovered = x.client.post(prefix + "/confirm", json=body)
    assert recovered.status_code == 200, recovered.text
    if committed:
        assert recovered.json()["status"] == "committed"
        assert recovered.json()["created_node_id"] == expected
    else:
        assert recovered.json()["status"] == "rejected"
        assert recovered.json()["code"] == "stale_revision"
    assert repo.get_head(space) == head


@pytest.mark.parametrize("headers", [{}, {"X-Buddy-Graph-Response": "change-v1"}])
@pytest.mark.parametrize("journal_status", ["unknown", "committed"])
def test_mutated_native_aggregate_never_becomes_committed_on_recovery(
    explorer, journal_status, headers, monkeypatch,
):
    x = explorer
    graph = _read(x).json()["graph"]
    request = {
        "managed_world_id": "managed",
        "native_world_id": x.bound["native_world_id"],
        "binding_version": x.bound["binding_version"],
        "expected_revision_id": graph["revision_id"],
        "operation_id": str(uuid4()),
        "kind": "create_object",
        "name": "Aggregate integrity",
        "object_kind": "person",
    }
    _seed_snapshot_review(x, x.lane.repo, request, committed=True)
    body = {"managed_world_id": "managed", "operation_id": request["operation_id"]}
    committed = x.client.post(
        "/api/live/native-graph-explorer/confirm", json=body, headers=headers
    )
    assert committed.status_code == 200 and committed.json()["status"] == "committed"
    expected_head = committed.json()["graph"]["graph"]["revision_id"]
    row = InMemoryExplorerStore.rows[
        (x.principal.subject, "managed", request["operation_id"])
    ]
    if journal_status == "unknown":
        row["status"] = "unknown"

    from dungeonmind.domain.canonical import canonical_sha256

    publication_id = service._publication_id(
        request["operation_id"], x.principal.subject, x.bound
    )
    publication_key = (x.bound["native_world_id"], publication_id)
    original_result = x.lane.repo._prospective_results[publication_key]
    original_fingerprint = x.lane.repo._prospective_fingerprints[publication_key]
    saved_commit = row["committed_json"]
    assert saved_commit is not None
    changed_result = original_result.model_copy(
        update={"prospective_request_sha256": "f" * 64}
    )
    x.lane.repo._prospective_results[publication_key] = changed_result
    x.lane.repo._prospective_fingerprints[publication_key] = canonical_sha256(
        changed_result.model_dump(mode="json")
    )
    recovered = x.client.post(
        "/api/live/native-graph-explorer/operations/read", json=body, headers=headers
    )
    assert recovered.status_code == 200
    assert recovered.json()["status"] == "unknown"
    assert "created_node_id" not in recovered.json()
    assert (
        x.lane.repo.get_head(x.bound["native_world_id"]).head_revision_id
        == expected_head
    )
    assert row["status"] == "unknown"

    with monkeypatch.context() as patch:
        patch.setattr(x.lane.repo, "get_publication_receipt", lambda *_: None)
        patch.setattr(x.lane.repo, "get_prospective_publication", lambda *_: None)
        unresolved = x.client.post("/api/live/native-graph-explorer/operations/read", json=body, headers=headers)
        assert unresolved.status_code == 200 and unresolved.json()["status"] == "unknown"
        assert row["committed_json"] == saved_commit
    x.lane.repo._prospective_results[publication_key] = original_result
    x.lane.repo._prospective_fingerprints[publication_key] = original_fingerprint
    exact = x.client.post("/api/live/native-graph-explorer/operations/read", json=body, headers=headers)
    assert exact.status_code == 200 and exact.json()["status"] == "committed"
    assert exact.json()["created_node_id"] == committed.json()["created_node_id"]


def test_v2_and_v3_predicate_capabilities_follow_immutable_profiles():
    standard = dungeonbuddy_dnd5e_semantic_profile()
    opted_in = dungeonbuddy_dnd5e_custom_predicate_profile()
    standard_caps = service._profile_capabilities(standard)
    opted_in_caps = service._profile_capabilities(opted_in)
    assert standard_caps["object_kinds"] == ["person", "location"]
    assert standard_caps["allowed_predicates"] == ["located_in"]
    assert standard_caps["allows_custom_predicates"] is False
    assert service._native_predicate("located_in", standard) == "dnd5e:located_in"
    with pytest.raises(service.NativeGraphExplorerError) as error:
        service._native_predicate("arbitrary_label", standard)
    assert error.value.code == "unsupported_predicate"
    assert opted_in_caps["allows_custom_predicates"] is True
    assert (
        service._native_predicate("works_at", opted_in)
        == "dungeonbuddy.custom:works_at"
    )


def test_ambiguous_registered_predicate_suffix_is_not_selected():
    profile = dungeonbuddy_dnd5e_semantic_profile()
    original = next(
        item for item in profile.predicates if item.term == "dnd5e:located_in"
    )
    duplicate = original.model_copy(update={"term": "other:located_in"})
    ambiguous = profile.model_copy(
        update={"predicates": [*profile.predicates, duplicate]}
    )
    capabilities = service._profile_capabilities(ambiguous)
    assert "located_in" not in capabilities["allowed_predicates"]
    with pytest.raises(service.NativeGraphExplorerError) as error:
        service._native_predicate("located_in", ambiguous)
    assert error.value.code == "ambiguous_predicate"


def test_stale_expected_revision_is_rejected_before_operation_reservation(explorer, monkeypatch, native_core_dsn):
    x = explorer
    _converted_explorer_repo(x, monkeypatch, native_core_dsn)
    request = {
        "managed_world_id": "managed",
        "native_world_id": x.bound["native_world_id"],
        "binding_version": x.bound["binding_version"],
        "expected_revision_id": "rev:stale-forged",
        "operation_id": str(uuid4()),
        "kind": "create_object",
        "name": "Stale",
        "object_kind": "person",
    }
    response = x.client.post("/api/live/native-graph-explorer/prepare", json=request)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "stale_revision"
    assert InMemoryExplorerStore.rows == {}


def test_non_gm_and_unconfigured_auth_cannot_read_or_write(
    explorer, monkeypatch, tmp_path
):
    monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT", "local")
    monkeypatch.setenv("DMB_AUTH_MODE", "local_operator")
    x = explorer
    x.app.dependency_overrides[native_graph_explorer_dependency] = lambda: (
        NativeGraphPrincipal("player", "player", "local_operator")
    )
    denied = _read(x)
    assert denied.status_code == 403
    assert denied.json()["detail"]["code"] == "graph_gm_required"

    from apps.live_control_server.services import agent_graph_local_session as session

    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_MODE", "local_operator")
    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_ENVIRONMENT", "local")
    monkeypatch.setenv(
        "DMB_AGENT_GRAPH_LOCAL_OPERATOR_TOKEN",
        "synthetic-local-operator-token-0123456789",
    )
    monkeypatch.setenv(session.ORIGIN_ENV, "http://127.0.0.1:5202")
    monkeypatch.setenv(session.HOST_ENV, "127.0.0.1:8000")
    monkeypatch.setenv(session.STORE_ENV, str(tmp_path / "graph-sessions.json"))
    session_app = FastAPI()
    session_app.include_router(router)
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/api/live/native-graph-explorer/graph",
        "raw_path": b"/api/live/native-graph-explorer/graph",
        "query_string": b"",
        "headers": [
            (b"host", b"127.0.0.1:8000"),
            (b"origin", b"http://127.0.0.1:5202"),
            (b"sec-fetch-site", b"same-origin"),
        ],
        "client": ("127.0.0.1", 50000),
        "server": ("127.0.0.1", 8000),
        "app": session_app,
    }
    session_id, csrf = session.issue_session(Request(scope))
    headers = {
        "host": "127.0.0.1:8000",
        "origin": "http://127.0.0.1:5202",
        "sec-fetch-site": "same-origin",
    }
    client = TestClient(session_app, client=("127.0.0.1", 50000))
    client.cookies.set(session.session_cookie_name(), session_id)
    csrf_rejected = client.post(
        "/api/live/native-graph-explorer/graph",
        json={"managed_world_id": "managed"},
        headers=headers,
    )
    assert csrf_rejected.status_code == 403
    assert csrf_rejected.json()["detail"]["code"] == "graph_auth_csrf_rejected"
    csrf_accepted = client.post(
        "/api/live/native-graph-explorer/graph",
        json={"managed_world_id": "managed"},
        headers={**headers, "x-dmb-graph-csrf": csrf},
    )
    assert csrf_accepted.status_code == 200, csrf_accepted.text

    for name in (
        "DMB_AGENT_GRAPH_AUTH_MODE",
        "DMB_AGENT_GRAPH_AUTH_ENVIRONMENT",
        "DMB_AGENT_GRAPH_LOCAL_OPERATOR_TOKEN",
    ):
        monkeypatch.delenv(name, raising=False)
    unauthed = FastAPI()
    unauthed.include_router(router)
    response = TestClient(unauthed, client=("127.0.0.1", 50000)).post(
        "/api/live/native-graph-explorer/graph",
        json={"managed_world_id": "managed"},
    )
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "graph_auth_unavailable"


def _presentation_records():
    bound = {"managed_world_id": "managed", "native_world_id": "native", "binding_version": 1}
    scope = SimpleNamespace(**bound, revision_id="revision")
    listing = SimpleNamespace(
        identity=SimpleNamespace(space_id="native", revision_id="revision", graph_payload_sha256="digest"),
        entities=[SimpleNamespace(entity_id="one"), SimpleNamespace(entity_id="two")],
        completeness=SimpleNamespace(status="complete"),
    )
    assertions = []
    for index, (subject, predicate, value) in enumerate([
        ("one", "dnd5e:name", {"kind": "literal", "value": name})
        for name in ["Mira", " Ada ", "Mira", "ada"]
    ] + [
        ("two", "dnd5e:name", {"kind": "literal", "value": "Mira"}),
        ("one", "dnd5e:classification", {"kind": "term_ref", "term": "dungeonbuddy:character"}),
        ("one", "dnd5e:classification", {"kind": "term_ref", "term": "dnd5e:npc"}),
    ]):
        assertions.append(SimpleNamespace(assertion_id=str(index), subject_entity_id=subject,
                                         predicate=predicate, value=SimpleNamespace(**value)))
    return bound, scope, listing, assertions


def test_presentation_keeps_distinct_raw_values_and_identity_without_accounting_changes():
    bound, scope, listing, assertions = _presentation_records()
    before = copy.deepcopy((scope, listing, assertions))
    graph = service._project_graph(bound, scope, listing, assertions, dungeonbuddy_dnd5e_semantic_profile())
    nodes = {node["id"]: node for node in graph["nodes"]}
    assert nodes["one"]["presentation"] == {
        "recorded_names": [" Ada ", "Mira", "ada"],
        "classification_terms": ["dnd5e:npc", "dungeonbuddy:character"],
    }
    assert nodes["one"]["name"] == "Multiple recorded names · one"
    assert nodes["one"]["kind"] == "object"
    assert nodes["two"]["presentation"]["recorded_names"] == ["Mira"]
    assert nodes["two"]["id"] != nodes["one"]["id"]
    assert graph["completeness"]["listed_assertions"] == 1
    assert graph["completeness"]["omitted_assertions"] == 6
    assert (scope, listing, assertions) == before
    assertions.reverse()
    listing.entities.reverse()
    assert service._project_graph(bound, scope, listing, assertions, dungeonbuddy_dnd5e_semantic_profile()) == graph


def test_presentation_counts_each_agreeing_assertion_and_breaks_name_ties_by_id():
    bound, scope, listing, assertions = _presentation_records()
    rows = [row for row in assertions if row.predicate == "dnd5e:name" and row.value.value == "Mira"]
    rows.extend(
        SimpleNamespace(assertion_id=f"class-{i}", subject_entity_id="one",
                        predicate="dnd5e:classification", value=SimpleNamespace(kind="term_ref", term="dnd5e:npc"))
        for i in range(2)
    )
    graph = service._project_graph(bound, scope, listing, rows, dungeonbuddy_dnd5e_semantic_profile())
    assert [node["id"] for node in graph["nodes"]] == ["one", "two"]
    assert graph["nodes"][0]["presentation"] == {
        "recorded_names": ["Mira"], "classification_terms": ["dnd5e:npc"],
    }
    assert graph["completeness"]["listed_assertions"] == 5
    assert graph["completeness"]["omitted_assertions"] == 0


def test_presentation_is_included_in_existing_payload_limit(monkeypatch):
    bound, scope, listing, assertions = _presentation_records()
    assertions[0].value.value = 'Café 🧙 "北"\\\n' + "".join(map(chr, range(32)))
    profile = dungeonbuddy_dnd5e_semantic_profile()
    graph = service._project_graph(bound, scope, listing, assertions, profile)
    size = len(service.canonical_json(graph).encode("utf-8"))
    monkeypatch.setattr(service, "MAX_GRAPH_RESPONSE_BYTES", size)
    assert service._project_graph(bound, scope, listing, assertions, profile) == graph
    monkeypatch.setattr(service, "MAX_GRAPH_RESPONSE_BYTES", size - 1)
    with pytest.raises(service.NativeGraphExplorerError) as error:
        service._project_graph(bound, scope, listing, assertions, profile)
    assert error.value.code == "native_graph_response_limit"
    assert error.value.status == 413


@pytest.mark.parametrize("field,value", [("managed_world_id", "other"), ("native_world_id", "other"), ("binding_version", 2)])
def test_presentation_does_not_relax_catalogue_binding(field, value):
    bound, scope, listing, assertions = _presentation_records()
    setattr(scope, field, value)
    with pytest.raises(service.NativeGraphExplorerError) as error:
        service._project_graph(bound, scope, listing, assertions, dungeonbuddy_dnd5e_semantic_profile())
    assert error.value.code == "native_graph_integrity_failure"


def test_presentation_read_uses_one_listing_and_never_writes(explorer, monkeypatch):
    x = explorer
    ids = _seed_objects(x)
    before = _snapshot(x.lane.repo)
    original = service.native_graph_inspection.presentation_records
    calls = []

    def catalog(scope, principal, **kwargs):
        calls.append(scope)
        return original(scope, principal, **kwargs)

    repository_reads = []

    def read_repository(**_):
        repository_reads.append(True)
        return x.lane.repo

    monkeypatch.setattr(service.native, "read_repository", read_repository)
    monkeypatch.setattr(service.native_graph_inspection, "presentation_records", catalog)
    response = _read(x)
    assert response.status_code == 200, response.text
    graph = response.json()["graph"]
    nodes = {node["id"]: node for node in graph["nodes"]}
    assert nodes[ids["alice"]]["presentation"] == {
        "recorded_names": ["Alice"], "classification_terms": ["dnd5e:npc"],
    }
    assert nodes[ids["tower"]]["presentation"] == {
        "recorded_names": [], "classification_terms": ["dnd5e:location"],
    }
    assert len(calls) == 1
    assert len(repository_reads) == 1
    assert _snapshot(x.lane.repo) == before


def test_projection_server_timing_is_opt_in_and_preserves_the_response(explorer, monkeypatch):
    _seed_objects(explorer)
    measures = []

    def repository(*, verification_cache=None, measure=None):
        measures.append(measure is not None)
        if measure is not None:
            measure("core_db_connect", 0.001)
            measure("core_db_connect", 0.002)
        return explorer.lane.repo

    monkeypatch.setattr(service.native, "read_repository", repository)
    monkeypatch.setattr(
        service.native_graph_inspection, "_shared_overview_cache",
        service.native_graph_inspection.NativeGraphOverviewCache(),
    )
    timing_request = dict(
        json={"managed_world_id": "managed"},
        headers={"X-Buddy-Graph-Timing": "1"},
    )
    cold = explorer.client.post(
        "/api/live/native-graph-explorer/graph",
        **timing_request,
    )
    warm = explorer.client.post("/api/live/native-graph-explorer/graph", **timing_request)
    normal = _read(explorer)
    assert normal.status_code == cold.status_code == warm.status_code == 200
    assert normal.content == cold.content == warm.content
    assert "server-timing" not in normal.headers
    cold_metrics = dict(metric.split(";dur=") for metric in cold.headers["server-timing"].split(", "))
    warm_metrics = dict(metric.split(";dur=") for metric in warm.headers["server-timing"].split(", "))
    assert list(cold_metrics) == [
        "route_admission", "graph_binding", "core_context", "entity_listing",
        "projection_binding", "projection", "response_guard", "route_total",
        "core_db_connect", "core_revision", "core_materialize", "core_source_epoch", "core_provenance",
    ]
    assert warm_metrics.keys() == (cold_metrics.keys() - {"core_materialize", "entity_listing"}) | {"verified_listing_reuse"}
    assert cold_metrics["core_db_connect"] == warm_metrics["core_db_connect"] == "3.00"
    assert measures == [True, True, False]
    assert all(float(duration) >= 0 for duration in cold_metrics.values())


def test_graph_connection_timer_preserves_the_connection(monkeypatch):
    measure = Mock()
    database = service.native._TimedReadDatabase("postgresql://unused/test", measure)
    connection = object()
    monkeypatch.setattr(service.native.PostgresDatabase, "connect", lambda _database: connection)

    assert database.connect() is connection
    phase, seconds = measure.call_args.args
    assert phase == "core_db_connect"
    assert seconds >= 0


def test_presentation_read_skips_catalogue_serialization(explorer, monkeypatch):
    _seed_objects(explorer)

    def forbidden(*args, **kwargs):
        pytest.fail("Explorer serialized the inspection catalog")

    monkeypatch.setattr(service.native_graph_inspection, "jsonable_encoder", forbidden)
    monkeypatch.setattr(
        "dungeonmind.application.vnext.entity_reads.canonical_sha256", forbidden,
    )
    response = _read(explorer)
    assert response.status_code == 200, response.text


def test_compact_graph_retains_exact_projection(explorer, monkeypatch):
    ids = _seed_objects(explorer)
    _seed_snapshot_review(explorer, explorer.lane.repo, {
        **explorer.bound,
        "expected_revision_id": _read(explorer).json()["graph"]["revision_id"], "operation_id": str(uuid4()),
        "kind": "connect", "source_id": ids["alice"], "target_id": ids["tower"], "predicate": "located_in",
    }, committed=True)
    full = _read(explorer)
    indexed = service._graph_envelope(explorer.bound, explorer.principal)
    compact = explorer.client.post(
        "/api/live/native-graph-explorer/graph",
        json={"managed_world_id": "managed", "compact": True},
    )
    assert full.status_code == compact.status_code == 200
    assert full.json() == indexed
    expanded = compact.json()
    assert expanded["schema"] == "dmb_native_graph_explorer_compact_v1"
    graph = expanded["graph"]
    assert graph["edges"]
    graph["nodes"] = [
        {"id": identity, "name": name, "kind": kind, "presentation": {
            "recorded_names": [name] if names is None else names, "classification_terms": terms,
        }}
        for identity, name, kind, names, terms in graph["nodes"]
    ]
    graph["edges"] = [
        {"id": identity, "source_id": graph["nodes"][source]["id"],
         "target_id": graph["nodes"][target]["id"], "predicate": predicate}
        for identity, source, target, predicate in graph["edges"]
    ]
    expanded["schema"] = "dmb_native_graph_explorer_v1"
    assert expanded == full.json()
    assert len(compact.content) < len(full.content)
    full_size = len(service.canonical_json(indexed["graph"]).encode("utf-8"))
    monkeypatch.setattr(service, "MAX_GRAPH_RESPONSE_BYTES", full_size - 1)
    limited = explorer.client.post(
        "/api/live/native-graph-explorer/graph",
        json={"managed_world_id": "managed", "compact": True},
    )
    assert limited.status_code == 413
    assert limited.json()["detail"]["code"] == "native_graph_response_limit"


def test_compact_graph_keeps_exact_utf8_bytes_and_previous_validator(explorer):
    name = 'Café 🧙 "北"\\' + "".join(map(chr, range(32))) + "\u2028\u2029"
    _seed_objects(explorer, person=name)
    route = "/api/live/native-graph-explorer/graph"
    request = {"managed_world_id": "managed", "compact": True}
    header = "x-buddy-graph-projection"

    first = explorer.client.post(route, json=request, headers={header: "1"})
    assert first.status_code == 200, first.text
    payload = first.json()
    assert any(row[1] == name for row in payload["graph"]["nodes"])
    previous_bytes = json.dumps(
        payload, ensure_ascii=False, allow_nan=False, separators=(",", ":"),
    ).encode("utf-8")
    assert first.content == previous_bytes
    previous_validator = hashlib.sha256(previous_bytes).hexdigest()
    assert first.headers[header] == previous_validator
    assert first.headers["content-type"] == "application/json"
    assert first.headers["cache-control"] == "private, no-store"

    unchanged = explorer.client.post(route, json=request, headers={header: previous_validator})
    assert unchanged.status_code == 204
    assert unchanged.content == b""
    assert unchanged.headers[header] == previous_validator


def test_graph_return_can_recheck_provenance_without_listing_entities(explorer):
    from apps.live_control_server.models.native_graph_inspection import InspectionScope
    from apps.live_control_server.services.native_graph_inspection import _pinned

    _seed_objects(explorer)
    scope = InspectionScope(managed_world_id="managed")

    def open_read():
        _, read, _, _, _ = _pinned(scope, explorer.principal, reuse_graph_proof=True)
        return read

    original = open_read()
    _, snapshot = original.evaluate_candidates(tuple(original.parsed.assertions_by_id))

    def read_fingerprint():
        fresh = open_read()
        assert fresh.parsed.graph_payload_sha256 == original.parsed.graph_payload_sha256
        return fresh.source_reader.get_provenance_snapshot(
            artifact_ids=snapshot.requested_artifact_ids,
            revision_ids=snapshot.requested_revision_ids,
        ).fingerprint

    from dataclasses import replace
    from dungeonmind.application.vnext.errors import KnowledgeReadContextIntegrityError

    proof = service.native.GraphProvenanceProof(
        snapshot.requested_artifact_ids, snapshot.requested_revision_ids, snapshot.fingerprint,
    )
    malformed_reader = Mock()
    malformed_reader.get_provenance_snapshot.return_value = replace(
        snapshot, requested_artifact_ids=("unexpected-artifact",),
    )
    with pytest.raises(KnowledgeReadContextIntegrityError, match="requested_artifact_ids"):
        proof.matches(malformed_reader)

    assert read_fingerprint() == snapshot.fingerprint
    source = explorer.lane.receipt
    explorer.lane.repo.withdraw_native_source(
        space_id=explorer.bound["native_world_id"],
        source_artifact_id=source.source_artifact_id,
        source_revision_id=source.source_revision_id,
    )
    assert read_fingerprint() != snapshot.fingerprint


def test_compact_graph_changes_after_source_withdrawal_at_same_revision(explorer):
    ids = _seed_objects(explorer)
    repo = explorer.lane.repo
    space = explorer.bound["native_world_id"]
    source = explorer.lane.receipt
    request = {"managed_world_id": "managed", "compact": True}
    path = "/api/live/native-graph-explorer/graph"

    first = explorer.client.post(path, json=request, headers={"X-Buddy-Graph-Projection": "1"})
    assert first.status_code == 200, first.text
    before = first.json()["graph"]
    assert any(row[0] == ids["alice"] and row[1] == "Alice" for row in before["nodes"])
    validator = first.headers["X-Buddy-Graph-Projection"]
    assert validator == hashlib.sha256(first.content).hexdigest()
    headers = {"X-Buddy-Graph-Projection": validator, "X-Buddy-Graph-Timing": "1"}
    same = explorer.client.post(path, json=request, headers=headers)
    assert same.status_code == 204 and same.content == b""
    assert same.headers["X-Buddy-Graph-Projection"] == validator
    metrics = dict(metric.split(";dur=") for metric in same.headers["server-timing"].split(", "))
    assert "verified_projection_reuse" in metrics
    assert "projection" not in metrics and "entity_listing" not in metrics
    response_phases = ["response_guard", "conditional_encoding", "route_total"]
    assert [key for key in metrics if key in response_phases] == response_phases
    assert 0 <= float(metrics["conditional_encoding"]) <= float(metrics["route_total"])
    assert same.headers["cache-control"] == "private, no-store"
    assert explorer.client.post(path, json=request).content == first.content
    timed_full = explorer.client.post(
        path, json=request, headers={"X-Buddy-Graph-Projection": "1", "X-Buddy-Graph-Timing": "1"},
    )
    assert timed_full.status_code == 200 and timed_full.content == first.content
    assert timed_full.headers["X-Buddy-Graph-Projection"] == validator
    assert "conditional_encoding;dur=" in timed_full.headers["server-timing"]
    assert "server-timing" not in first.headers

    repo.withdraw_native_source(
        space_id=space,
        source_artifact_id=source.source_artifact_id,
        source_revision_id=source.source_revision_id,
    )

    refreshed = explorer.client.post(path, json=request, headers=headers)
    assert refreshed.status_code == 200, refreshed.text
    after = refreshed.json()["graph"]
    assert after["revision_id"] == before["revision_id"]
    assert after["graph_sha256"] == before["graph_sha256"]
    assert all(
        row[1] != "Alice" and "Alice" not in (row[3] or ())
        for row in after["nodes"]
    )
    assert after != before
    assert refreshed.headers["X-Buddy-Graph-Projection"] != validator
    next_headers = {**headers, "X-Buddy-Graph-Projection": refreshed.headers["X-Buddy-Graph-Projection"]}
    next_return = explorer.client.post(path, json=request, headers=next_headers)
    assert next_return.status_code == 204
    assert "verified_projection_reuse;" in next_return.headers["server-timing"]
    explorer.app.dependency_overrides[native_graph_explorer_dependency] = lambda: NativeGraphPrincipal(
        "local_operator", "player", "local_operator"
    )
    denied = explorer.client.post(path, json=request, headers=headers)
    assert denied.status_code == 403
    assert "X-Buddy-Graph-Projection" not in denied.headers


def test_repeat_graph_read_reuses_parsing_but_refetches_the_revision(explorer, monkeypatch):
    from dungeonmind.application.vnext import native_source_access

    x = explorer
    _seed_objects(x)
    repo = x.lane.repo
    cache = native_source_access.NativeGraphOverviewCache()
    monkeypatch.setattr(service.native_graph_inspection, "_shared_overview_cache", cache)
    parse_revision = native_source_access._build_graph_overview
    get_revision = repo.get_revision
    parsed = []
    loaded = []

    def count_parse(revision, content):
        parsed.append(revision)
        return parse_revision(revision, content)

    def count_revision_load(space_id, revision_id):
        loaded.append((space_id, revision_id))
        return get_revision(space_id, revision_id)

    monkeypatch.setattr(native_source_access, "_build_graph_overview", count_parse)
    monkeypatch.setattr(repo, "get_revision", count_revision_load)
    before = _snapshot(repo)
    first = _read(x)
    second = _read(x)

    assert first.status_code == second.status_code == 200
    assert first.content == second.content
    assert len(parsed) == 1
    revision = first.json()["graph"]["revision_id"]
    assert loaded == [(x.bound["native_world_id"], revision)] * 2
    assert _snapshot(repo) == before


def test_graph_and_object_indexes_share_one_parse_with_fresh_head_reads(explorer, monkeypatch):
    from apps.live_control_server.models.native_graph_inspection import ObjectIndexRequest

    _seed_objects(explorer)
    repo = explorer.lane.repo
    space = explorer.bound["native_world_id"]
    revision = repo.get_head(space).head_revision_id
    stored = repo.get_revision(space, revision)
    inspection = service.native_graph_inspection
    monkeypatch.setattr(inspection, "_shared_overview_cache", inspection.NativeGraphOverviewCache())
    combined = Mock(return_value=(stored, None))
    monkeypatch.setattr(repo, "get_head_revision_for_native_read", combined, raising=False)
    monkeypatch.setattr(repo, "get_head", lambda *_: pytest.fail("read head separately"))
    monkeypatch.setattr(repo, "get_revision", lambda *_: pytest.fail("read revision separately"))
    list_entities = Mock(wraps=inspection.EntityReadService().list_entity_rows)
    monkeypatch.setattr(inspection.EntityReadService, "list_entity_rows", list_entities)
    parsed = []
    original = service.native.read_context

    def capture(*args, **kwargs):
        result = original(*args, **kwargs)
        parsed.append(result[0].parsed)
        return result

    monkeypatch.setattr(service.native, "read_context", capture)
    assert _read(explorer).status_code == 200
    for view in ("objects", "named-classes"):
        index = inspection.catalog(ObjectIndexRequest(managed_world_id="managed", view=view), explorer.principal)
        assert index["scope"]["revision_id"] == revision
    assert combined.call_count == len(parsed) == 3
    assert parsed[0] is parsed[1] is parsed[2]
    assert list_entities.call_count == 1

    request = ObjectIndexRequest(managed_world_id="managed", view="objects")
    guest = NativeGraphPrincipal("guest", "gm", "hosted_guest")
    for _ in range(2):
        assert inspection.catalog(request, guest)["objects"]
    assert list_entities.call_count == 3
    assert inspection.catalog(request, explorer.principal)["objects"]
    assert list_entities.call_count == 3

    other = NativeGraphPrincipal("another-gm", "gm", "local_operator")
    assert inspection.catalog(request, other)["objects"]
    assert list_entities.call_count == 4
    assert _read(explorer).status_code == 200
    assert list_entities.call_count == 5


def test_graph_uses_combined_head_revision_read_when_available(explorer, monkeypatch):
    _seed_objects(explorer)
    repo = explorer.lane.repo
    space = explorer.bound["native_world_id"]
    revision = repo.get_head(space).head_revision_id
    stored = repo.get_revision(space, revision)
    combined_reads = []

    def read_current(space_id):
        combined_reads.append(space_id)
        return stored, None

    def forbidden(*_args):
        pytest.fail("Graph fetched its head or revision separately")

    monkeypatch.setattr(repo, "get_head_revision_for_native_read", read_current, raising=False)
    monkeypatch.setattr(repo, "get_head", forbidden)
    monkeypatch.setattr(repo, "get_revision", forbidden)
    response = _read(explorer)
    assert response.status_code == 200, response.text
    assert response.json()["graph"]["revision_id"] == revision
    assert combined_reads == [space]


def test_graph_proof_reuse_still_reads_current_head_revision_and_source_view(explorer, monkeypatch):
    _seed_objects(explorer)
    repo = explorer.lane.repo
    repository_proofs = []
    accesses = []
    original = service.native.read_context
    original_get_revision = repo.get_revision

    def repository(*, verification_cache=None):
        repository_proofs.append(verification_cache)
        return repo

    def read_context(*args, **kwargs):
        accesses.append((kwargs["prefer_verified_source_rows"], kwargs["overview_facts"]))
        return original(*args, **kwargs)

    monkeypatch.setattr(service.native, "read_repository", repository)
    monkeypatch.setattr(service.native, "read_context", read_context)
    first = _read(explorer)
    second = _read(explorer)
    assert first.status_code == second.status_code == 200
    assert first.content == second.content
    assert accesses == [(True, True), (True, True)]
    assert repository_proofs[0] is not None
    assert repository_proofs[0] is repository_proofs[1]

    current_rev = first.json()["graph"]["revision_id"]

    def unavailable(space, revision):
        if revision == current_rev:
            return None
        return original_get_revision(space, revision)

    monkeypatch.setattr(repo, "get_revision", unavailable)
    third = _read(explorer)
    assert third.status_code == 503
    assert "graph" not in third.json()


@pytest.mark.parametrize("migrated", [False, True])
def test_editor_prepared_objects_and_connections_replay_on_pinned_schema(migrated, monkeypatch):
    from dungeonmind.application.vnext.audience_migration import publish_audience_graph_migration
    from dungeonmind.application.vnext.native_source_access import NativeParsedRevisionCache
    from graph_memory.vnext.domain_runtime import GM_LABEL, PLAYER_LABEL

    from apps.live_control_server.services import native_graph_explorer as service
    from tests import test_governed_native_source_publication_adoption as fixture

    case = fixture.setup()
    if migrated:
        publish_audience_graph_migration(
            case.repo, space_id=case.space,
            expected_parent_revision_id=case.repo.get_head(case.space).head_revision_id,
            domain_contract=case.domain, publication_id="editor-migration",
            created_at=fixture.NOW, gm_label=GM_LABEL, player_label=PLAYER_LABEL,
        )
    monkeypatch.setattr(service.native, "read_repository", lambda **_: case.repo)
    bound = {"native_world_id": case.space, "managed_world_id": "editor-world", "binding_version": 1}
    evidence_id = case.root.bindings[0].evidence_ref_id

    def publish(operation_id, request):
        request = request | {
            "managed_world_id": bound["managed_world_id"],
            "expected_revision_id": case.repo.get_head(case.space).head_revision_id,
        }
        runtime = service.transport.runtime(
            case.repo, case.domain, case.profile, now=fixture.NOW,
            operation_id=service._publication_id(operation_id, "editor", bound),
        )
        intent = service._intent(
            request, evidence_id, case.space, case.profile, audience_schema=migrated,
            principal_subject="editor",
        )
        # Prepare the stored packet independently of the compiler under test.
        metadata_fields = dict(
            scope=(), visibility=wk.Visibility("labels_any", (GM_LABEL,)),
            epistemic_basis="asserted", claim_mode="dungeonbuddy.claim:fact",
            temporal_scope=wk.TemporalScope(kind="unknown"),
            evidence_ref_ids=(evidence_id,),
        )
        metadata = (
            wk.AudienceAssertionMetadata(**metadata_fields, lifecycle="active")
            if migrated else wk.AssertionMetadata(**metadata_fields, standing="established")
        )
        if request["kind"] == "create_object":
            kind = {"person": "dnd5e:npc", "location": "dnd5e:location"}[request["object_kind"]]
            operation = wk.CreateObject("new-object", (
                wk.CreateFact("new-object-name", "dnd5e:name",
                              wk.LiteralFactValue.from_json(request["name"]), metadata),
                wk.CreateFact("new-object-classification", "dnd5e:classification",
                              wk.TermRefFactValue(kind), metadata),
            ))
        else:
            operation = wk.CreateRelationship(
                "new-relationship", wk.DurableObjectRef(request["source_id"]),
                "dungeonbuddy.custom:visited", wk.DurableObjectRef(request["target_id"]), metadata,
            )
        legacy_intent = wk.WorldChangeIntent(
            space_id=case.space, producer="dungeonbuddy:native-graph-explorer-v1",
            operations=(operation,),
        )
        assert intent == legacy_intent
        prepared = runtime.prepare_change(legacy_intent)
        packet = service.transport.encode_prepared(prepared)
        # Signed bytes captured with WorldKeeper #27 before record proofs existed.
        original_digests = {
            "editor-person": (
                "80b2236f75b9bbab899448fe4de9d3bebf2de123c47d66170e4df41b7293c031",
                "e50084a2ffa7449e8021e5773ee6a1a9a0d254926981b6626613a7c4826480fd",
            ),
            "editor-place": (
                "e596c36c32cb9fd7d5f593f174c0353abd119cf55ff32687daba9ef62d04da24",
                "520ab3cbe1b0a630467899e98a0cf74fe72284e16f2bc6398ee78352c88500e7",
            ),
            "editor-connection": (
                "757ea7790eeb3756163a8ffd3bcdc7fc3ea4693f0c789835f4325acb977eca16",
                "4ea32ce9179c7d803393b63436b89ac18db06a88e0fedc028460f65b5c69a4eb",
            ),
        }
        assert transport.digest(packet) == original_digests[operation_id][int(migrated)]
        assert "record_parent" not in packet["value"]["fields"]
        for patch in ({"record_parent": None}, {"parent_graph_payload_sha256": None}):
            invalid = copy.deepcopy(packet)
            invalid["value"]["fields"].update(patch)
            with pytest.raises(ValueError):
                transport.decode_prepared(invalid)
        if hasattr(prepared, "record_parent"):
            from dataclasses import replace

            # The candidate must refuse a record proof even alongside a snapshot digest.
            proof = getattr(wk, "RecordParentProof")("a" * 64, "source", "b" * 64, "c" * 64)
            with pytest.raises(ValueError, match="snapshot preparation required"):
                transport.encode_prepared(replace(prepared, record_parent=proof))
        recovered = service._decode_prepared({
            **bound, "principal_subject": "editor", "operation_id": operation_id,
            "request": request, "prepared": packet, "source_receipt": {"evidence_ref_id": evidence_id},
            "parent_revision_id": prepared.expected_parent_revision_id,
        }, bound)
        result = runtime.commit_prepared_change(recovered, "editor")
        assert runtime.commit_prepared_change(recovered, "editor") == result
        return result

    first = publish("editor-person", {"kind": "create_object", "object_kind": "person", "name": "Witness"})
    second = publish("editor-place", {"kind": "create_object", "object_kind": "location", "name": "Landing"})
    connected = publish("editor-connection", {
        "kind": "create_relationship", "predicate": "visited",
        "source_id": first.object_results[0].durable_object_id,
        "target_id": second.object_results[0].durable_object_id,
    })
    stored = case.repo.get_revision(case.space, connected.child_revision_id)
    assertions = NativeParsedRevisionCache().parse(stored).assertions_by_id
    assert len(assertions) == 5
    for value in assertions.values():
        metadata = service.native.assertion_contract(value).metadata.model_dump(mode="json")
        assert metadata["visibility"]["labels"] == [GM_LABEL]
        assert metadata["evidence_ref_ids"] == [evidence_id]
        assert metadata.get("lifecycle" if migrated else "standing") == (
            "active" if migrated else "established"
        )


@pytest.mark.parametrize("name, kind", [("  ", "person"), ("Witness", "unsupported")])
def test_compile_rejects_invalid_object(name, kind):
    binding = GraphWriteBinding("gm", "world", "parent", "evidence", True)
    with pytest.raises(ValueError, match="supported kind"):
        compile_graph_write(
            CreateNamedObject(cast(Literal["person", "location"], kind), name),
            binding,
            producer="test",
        )


def _combined_request(x, existing_id, new_end, revision_id):
    return {
        "managed_world_id": "managed",
        "native_world_id": x.bound["native_world_id"],
        "binding_version": x.bound["binding_version"],
        "expected_revision_id": revision_id,
        "operation_id": str(uuid4()),
        "kind": "create_and_connect",
        "name": "New Witness",
        "object_kind": "person",
        "existing_id": existing_id,
        "new_object_end": new_end,
        "predicate": "located_in",
    }


@pytest.mark.parametrize("new_end", ["source", "target"])
def test_create_and_connect_commits_both_and_replays(explorer, new_end, monkeypatch, native_core_dsn):
    x = explorer
    _converted_explorer_repo(x, monkeypatch, native_core_dsn)
    ids = {"tower": _create_test_object(x, "Tower", "location")}
    graph = _read(x).json()["graph"]
    request = _combined_request(x, ids["tower"], new_end, graph["revision_id"])
    prepared = x.client.post("/api/live/native-graph-explorer/prepare", json=request)
    assert prepared.status_code == 200, prepared.text
    assert prepared.json()["status"] == "prepared"
    body = {"managed_world_id": "managed", "operation_id": request["operation_id"]}
    barrier = threading.Barrier(2)

    def confirm():
        barrier.wait(timeout=5)
        return x.client.post("/api/live/native-graph-explorer/confirm", json=body)

    with ThreadPoolExecutor(max_workers=2) as workers:
        calls = [workers.submit(confirm) for _ in range(2)]
        confirmed, concurrent = [call.result(timeout=10) for call in calls]
    assert confirmed.status_code == concurrent.status_code == 200
    result = confirmed.json()
    assert concurrent.json()["created_node_id"] == result["created_node_id"]
    assert concurrent.json()["assertion_id"] == result["assertion_id"]
    assert result["status"] == "committed", result
    after = _read(x).json()["graph"]
    assert sum(node["name"] == "New Witness" for node in after["nodes"]) == 1
    edge = next(edge for edge in after["edges"] if edge["id"] == result["assertion_id"])
    assert edge[f"{new_end}_id"] == result["created_node_id"]
    assert edge["target_id" if new_end == "source" else "source_id"] == ids["tower"]
    repeated = x.client.post("/api/live/native-graph-explorer/confirm", json=body)
    assert repeated.status_code == 200, repeated.text
    assert repeated.json()["created_node_id"] == result["created_node_id"]
    assert repeated.json()["assertion_id"] == result["assertion_id"]
    changed = x.client.post(
        "/api/live/native-graph-explorer/prepare", json=request | {"name": "Changed payload"},
    )
    assert changed.status_code == 409, changed.text
    assert _read(x).json()["graph"]["revision_id"] == after["revision_id"]

    graph_envelope = service._graph_envelope

    def hide_edge(bound, principal, **kwargs):
        envelope = graph_envelope(bound, principal, **kwargs)
        if kwargs.get("revision_id") is None:
            envelope["graph"]["edges"] = []
        return envelope

    monkeypatch.setattr(service, "_graph_envelope", hide_edge)
    limited = x.client.post("/api/live/native-graph-explorer/confirm", json=body)
    assert limited.status_code == 200 and limited.json()["status"] == "committed"
    assert "created_node_id" not in limited.json()
    assert "assertion_id" not in limited.json()



@pytest.mark.parametrize(("changes", "status", "code"), [
    ({"existing_id": "ent:missing"}, 409, "unknown_endpoint"),
    ({"predicate": "not an allowed label"}, 422, "invalid_predicate"),
    ({"expected_revision_id": "rev:old"}, 409, "stale_revision"),
])
def test_create_and_connect_invalid_request_changes_neither_record(explorer, changes, status, code, monkeypatch, native_core_dsn):
    x = explorer
    _converted_explorer_repo(x, monkeypatch, native_core_dsn)
    ids = {"tower": _create_test_object(x, "Tower", "location")}
    before = _read(x).json()["graph"]
    request = _combined_request(x, ids["tower"], "source", before["revision_id"]) | changes
    response = x.client.post("/api/live/native-graph-explorer/prepare", json=request)
    assert response.status_code == status, response.text
    assert response.json()["detail"]["code"] == code
    assert _read(x).json()["graph"] == before


def test_create_and_connect_stale_after_prepare_leaves_no_orphan(explorer, monkeypatch, native_core_dsn):
    x = explorer
    _converted_explorer_repo(x, monkeypatch, native_core_dsn)
    ids = {"tower": _create_test_object(x, "Tower", "location")}
    before = _read(x).json()["graph"]
    request = _combined_request(x, ids["tower"], "source", before["revision_id"])
    endpoint = "/api/live/native-graph-explorer"
    prepared = x.client.post(f"{endpoint}/prepare", json=request)
    assert prepared.status_code == 200 and prepared.json()["status"] == "prepared"
    intervening = {
        key: request[key]
        for key in ("managed_world_id", "native_world_id", "binding_version")
    } | {
        "expected_revision_id": prepared.json()["parent_revision_id"],
        "kind": "create_object",
        "object_kind": "location",
        "name": "Intervening location",
        "operation_id": str(uuid4()),
    }
    other = x.client.post(f"{endpoint}/prepare", json=intervening)
    assert other.status_code == 200 and other.json()["status"] == "prepared", other.text
    body = {"managed_world_id": "managed", "operation_id": intervening["operation_id"]}
    assert x.client.post(f"{endpoint}/confirm", json=body).json()["status"] == "committed"
    advanced = _read(x).json()["graph"]
    stale = x.client.post(f"{endpoint}/confirm", json=body | {"operation_id": request["operation_id"]})
    assert stale.status_code == 200 and stale.json()["status"] == "rejected", stale.text
    assert stale.json()["code"] == "stale_revision"
    assert _read(x).json()["graph"] == advanced


@pytest.mark.parametrize(("message", "direction"), [
    ("Create a person named New Witness and connect it to Tower as located in.", "source"),
    ('Create a person named "New Witness" and connect from "Tower" to it as located_in.', "target"),
    ('"Create a person named New Witness and connect it to Tower as located in."', None),
    ("What if we create a person named New Witness and connect it to Tower as located in?", None),
    ("Create a person named New Witness and connect it to Tower as located in?", None),
])
def test_conversation_graph_command_matches_explicit_whole_message(message, direction):
    from apps.live_control_server.services import conversation_graph_write as chat

    parsed = chat.pi_graph_connect.connected_offer(message)
    if direction is None:
        assert parsed is None
    else:
        assert isinstance(parsed, chat.pi_graph_connect.ConnectedRequest)
        assert parsed.new_object_end == direction
        assert parsed.predicate == "located_in"


def test_conversation_graph_write_commits_once_with_original_turn_id(explorer, monkeypatch, native_core_dsn):
    from apps.live_control_server.services import conversation_graph_write as chat
    from apps.live_control_server.models.native_graph_explorer import NativeGraphExplorerGraphRequest

    x = explorer
    _converted_explorer_repo(x, monkeypatch, native_core_dsn)
    _create_test_object(x, "Tower", "location")
    read = NativeGraphExplorerGraphRequest(managed_world_id="managed")
    before = service.graph(read, x.principal)["graph"]
    target = next(node for node in before["nodes"] if node["kind"] == "location")
    from tests.test_pi_graph_connect import Wire
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    command = chat.pi_graph_connect.connected_offer(
        f'Create a person named Chat Witness and connect it to "{target["name"]}" as located in.')
    context = dict(renew=lambda: None, transport=Wire(command.tool), calls=[], trace=None)
    turn = dict(principal=x.principal, world_id="managed", turn_id=str(uuid4()))
    with pytest.raises(chat.GraphWriteUnverified):
        chat.recover_committed(command, **turn)
    real_confirm = service.confirm
    lost = []

    def lose_commit_response(*args, **kwargs):
        assert real_confirm(*args, **kwargs)["status"] == "committed"
        lost.append(True)
        raise service.NativeGraphExplorerError("test_response_lost", "Response lost", 503)

    monkeypatch.setattr(service, "confirm", lose_commit_response)
    with pytest.raises(chat.GraphWriteUnverified) as interrupted:
        chat.execute(command, **turn, **context)
    assert lost == [True], interrupted.value.__cause__
    with monkeypatch.context() as patch:
        def unavailable(*args, **kwargs):
            raise service.NativeGraphExplorerError("receipt_unavailable", "Receipt unavailable.", 503)

        patch.setattr(service, "operation", unavailable)
        with pytest.raises(chat.GraphReceiptUnavailable):
            chat.recover_committed(command, **turn)
        patch.setattr(service, "operation", lambda *a, **kw: {"status":"unknown", "recovery_action":"retry_prepare"})
        with pytest.raises(chat.GraphWriteUnverified):
            chat.recover_committed(command, **turn)
    reply = chat.recover_committed(command, **turn)
    assert isinstance(reply, chat.CommittedGraphWrite)
    assert "in one Graph commit" in reply.text
    after = service.graph(read, x.principal)["graph"]
    added = [node for node in after["nodes"] if node["name"] == "Chat Witness"]
    assert len(added) == 1
    edges = [edge for edge in after["edges"]
             if edge["source_id"] == added[0]["id"] and edge["target_id"] == target["id"]]
    assert len(edges) == 1
    assert reply.receipt.node_id == added[0]["id"]
    assert reply.receipt.assertion_id == edges[0]["id"]
    assert reply.receipt.node_id not in reply.text and reply.receipt.assertion_id not in reply.text
    assert chat.execute(command, **turn, **context) == reply
    assert service.graph(read, x.principal)["graph"] == after


def test_conversation_graph_write_holds_ambiguous_existing_name(explorer, monkeypatch):
    from apps.live_control_server.services import conversation_graph_write as chat

    x = explorer
    _seed_objects(x)
    before = _read(x).json()["graph"]
    get_graph = service.action_candidates

    def ambiguous_graph(*args, **kwargs):
        envelope = get_graph(*args, **kwargs)
        envelope["graph"]["nodes"] = [
            node | {"presentation": {"recorded_names": ["Same Name"]}} for node in envelope["graph"]["nodes"]
        ]
        return envelope

    monkeypatch.setattr(service, "action_candidates", ambiguous_graph)
    command = chat.pi_graph_connect.connected_offer("Create a person Chat Witness and connect it to Same Name as located in.")
    reply = chat.execute(command, principal=x.principal, world_id="managed", turn_id=str(uuid4()),
                         trace=None, calls=[], transport=None, renew=lambda: pytest.fail("unexpected call"))
    assert "Which existing object" in reply
    monkeypatch.setattr(service, "action_candidates", get_graph)
    assert _read(x).json()["graph"] == before


def test_conversation_graph_command_asks_for_a_nonblank_name():
    from apps.live_control_server.services import conversation_graph_write as chat

    assert not chat.pi_graph_connect.connected_offer('Create a person named "   " and connect it to Tower as located in.').name


@pytest.mark.parametrize("recap_lane", ["source_order_manual"], indirect=True)
def test_players_recover_exact_graph_identity_after_interrupted_save(
    explorer, monkeypatch, recap_lane, native_core_dsn,
):
    import base64
    from io import BytesIO
    from pypdf import PdfWriter
    from apps.live_control_server.routes import players

    x = explorer
    _converted_explorer_repo(x, monkeypatch, native_core_dsn)

    x.app.include_router(players.router)
    monkeypatch.setattr(players, "require_build_pdf_access", lambda *_: x.principal)
    path = "/api/live/worlds/managed/players"
    start = service.graph(
        players.NativeGraphExplorerGraphRequest(managed_world_id="managed"), x.principal)
    buffer = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(100, 100)
    writer.write(buffer)
    payload = dict(native_world_id=start["native_world_id"], binding_version=start["binding_version"],
                   graph_revision=start["graph"]["revision_id"], operation_id=str(uuid4()), expected=0,
                   sheet=dict(name="Mira", level=5, player="Private label", extraction="manual"),
                   pdf=base64.b64encode(buffer.getvalue()).decode())
    generic = x.client.post("/api/live/native-graph-explorer/prepare", json={
        **x.bound, "expected_revision_id": start["graph"]["revision_id"],
        "operation_id": str(uuid4()), "kind": "create_object",
        "name": "Mira", "object_kind": "player_character",
    })
    assert generic.status_code == 422
    calls = []

    def append(scope, **kwargs):
        assert kwargs["pdf"] == buffer.getvalue()
        calls.append(kwargs["pc_id"])
        if len(calls) == 1:
            raise players.ApplicationStateError("Interrupted")
        return {"pc_id": calls[-1]}

    from application_state.errors import ApplicationStateConflictError
    reservations = {}

    from contextlib import contextmanager

    @contextmanager
    def reserve(scope, key, digest):
        if reservations.setdefault(key, digest) != digest:
            raise ApplicationStateConflictError("Conflict")
        yield

    monkeypatch.setattr(players.store, "reserve", reserve)
    monkeypatch.setattr(players.store, "append", append)
    bad = payload | {"sheet": payload["sheet"] | {"skills": {"bad\0key": 3}}}
    assert x.client.post(path, json=bad).status_code == 422
    assert not reservations
    invalid = x.client.post(path, json=payload | {"pdf": "JVBERi0="})
    assert invalid.status_code == 422 and not calls
    import json
    headers = {"Content-Type": players.SHEET_MEDIA_TYPE}
    metadata = json.dumps({k:v for k,v in payload.items() if k != "pdf"}).encode()
    assert x.client.post(path, content=metadata, headers=headers).status_code == 422
    for raw in (metadata + b"\n", metadata.ljust(1024 * 1024 + 1) + b"\n" + buffer.getvalue()):
        assert x.client.post(path, content=raw, headers=headers).status_code == 422
    assert not reservations
    interrupted = x.client.post(path, json=payload)
    assert interrupted.status_code == 500, interrupted.text
    replay = x.client.post(path, content=metadata + b"\n" + buffer.getvalue(), headers=headers)
    assert replay.status_code == 200, replay.text
    assert calls == [replay.json()["pc_id"]] * 2
    read = _read(x).json()["graph"]
    assert len(read["nodes"]) == 1 and "Private label" not in str(read)
    assert read["nodes"][0]["presentation"]["classification_terms"] == ["dnd5e:player_character"]
    linked = payload | {"pc_id": calls[0], "operation_id": str(uuid4())}
    assert x.client.post(path, json=linked).status_code == 200
    assert x.client.post(path, json=linked | {"pc_id": "foreign"}).status_code == 409
    assert x.client.post(path, json=linked | {"pc_id": None}).status_code == 409
    assert len(_read(x).json()["graph"]["nodes"]) == 1


def test_players_default_world_requires_explicit_adoption(explorer, monkeypatch, native_core_dsn):
    from apps.live_control_server.routes import players

    x = explorer
    repo = _converted_explorer_repo(x, monkeypatch, native_core_dsn)
    graph = _read(x).json()["graph"]
    assert graph["capabilities"]["create_pc"] is False
    before = repo.get_head(x.bound["native_world_id"])
    draft = players.CreatePC(
        managed_world_id="managed", native_world_id=x.bound["native_world_id"],
        binding_version=x.bound["binding_version"], expected_revision_id=graph["revision_id"],
        operation_id=str(uuid4()), kind="create_object", name="Mira",
    )
    with pytest.raises(service.NativeGraphExplorerError, match="cannot create player"):
        service.prepare(draft, x.principal)
    assert repo.get_head(x.bound["native_world_id"]) == before



@pytest.mark.parametrize("support_changes", [False, True])
def test_compact_revalidation_miss_reuses_support_and_checks_it_after_read(
    explorer, monkeypatch, native_core_dsn, support_changes,
):
    from application_state.graph_support import GraphSupportGeneration
    from apps.live_control_server.services import native_graph_display as display

    _converted_explorer_repo(explorer, monkeypatch, native_core_dsn)
    identity = (
        explorer.bound["managed_world_id"], explorer.bound["native_world_id"],
        explorer.bound["binding_version"],
    )
    support = GraphSupportGeneration(*identity, uuid4(), uuid4())
    advanced = GraphSupportGeneration(*identity, uuid4(), support.shared)
    calls = []
    monkeypatch.setattr(display, "_support", lambda *_: support)
    route = "/api/live/native-graph-explorer/graph"
    body = {"managed_world_id": identity[0], "compact": True}
    headers = {"X-Buddy-Graph-Projection": "1", "X-Buddy-Graph-Display": "1"}
    first = explorer.client.post(route, json=body, headers=headers)
    assert first.status_code == 200
    headers["X-Buddy-Graph-Projection"] = first.headers["X-Buddy-Graph-Projection"]
    headers["X-Buddy-Graph-Revalidation"] = "0" * 64

    def current_support(*binding):
        calls.append(binding)
        if support_changes and len(calls) == 2:
            return advanced
        return support

    monkeypatch.setattr(display, "_support", current_support)
    fallback = explorer.client.post(route, json=body, headers=headers)
    assert fallback.status_code == 204
    assert calls == [identity, identity]
    if support_changes:
        assert "X-Buddy-Graph-Revalidation" not in fallback.headers
    else:
        assert fallback.headers["X-Buddy-Graph-Revalidation"] == first.headers["X-Buddy-Graph-Revalidation"]


def test_compact_graph_reads_binding_and_display_support_together(
    explorer, monkeypatch, native_core_dsn, application_state_dsn,
):
    from dataclasses import asdict

    import psycopg

    from application_state.world_catalog import service as catalog
    from application_state.world_catalog.types import NativeGraphBindingRecord
    from apps.live_control_server.services.managed_world_graph_projection import (
        resolve_managed_world_binding, resolve_managed_world_binding_with_support,
    )
    from tests.application_state.test_world_catalog_postgres import _world

    repo = _converted_explorer_repo(explorer, monkeypatch, native_core_dsn)
    world_id = explorer.bound["managed_world_id"]
    space = explorer.bound["native_world_id"]
    row = NativeGraphBindingRecord(
        native_world_id=space,
        binding_version=explorer.bound["binding_version"],
        status="active",
        validated_at="2026-10-20T04:05:06Z",
        validated_head_revision_id=repo.get_head(space).head_revision_id,
    )
    catalog.save_world(_world(world_id, binding=row), expected_revision=0)
    monkeypatch.setattr(
        service.native, "binding", lambda world: asdict(resolve_managed_world_binding(world))
    )
    def stored_binding_with_support(world):
        bound, support = resolve_managed_world_binding_with_support(world)
        return asdict(bound), support

    monkeypatch.setattr(service.native, "binding_with_support", stored_binding_with_support)
    execute = psycopg.Connection.execute
    app_reads = []
    connections = []

    def capture(conn, query, *args, **kwargs):
        if isinstance(query, str):
            statement = None
            if "workspace.graph_support_generation" in query:
                combined = "workspace.world_native_binding" in query and "application_state.schema_migrations" in query
                statement = "combined" if combined else "support"
            elif "workspace.world_native_binding" in query:
                statement = "binding"
            elif "application_state.schema_migrations" in query:
                statement = "schema"
            if statement is not None:
                app_reads.append(statement)
                connections.append(conn)
        return execute(conn, query, *args, **kwargs)

    monkeypatch.setattr(psycopg.Connection, "execute", capture)
    route = "/api/live/native-graph-explorer/graph"
    payload = {"managed_world_id": world_id, "compact": True}
    headers = {"X-Buddy-Graph-Projection": "1", "X-Buddy-Graph-Display": "1"}
    first = explorer.client.post(route, json=payload, headers=headers)
    assert first.status_code == 200
    assert app_reads == ["combined", "combined"]
    initial_connection, egress_connection = connections
    assert initial_connection is egress_connection
    assert initial_connection.autocommit and initial_connection.closed

    for proof in (first.headers["X-Buddy-Graph-Revalidation"], "0" * 64):
        headers.update({
            "X-Buddy-Graph-Projection": first.headers["X-Buddy-Graph-Projection"],
            "X-Buddy-Graph-Revalidation": proof,
            "X-Buddy-Graph-Timing": "1",
        })
        app_reads.clear()
        connections.clear()
        unchanged = explorer.client.post(route, json=payload, headers=headers)
        assert unchanged.status_code == 204
        assert "route_admission" in unchanged.headers["Server-Timing"]
        assert app_reads == ["combined", "combined"]
        refresh_connection, egress_connection = connections
        assert refresh_connection is egress_connection
        assert refresh_connection is not initial_connection and refresh_connection.closed

    current_base = service.display.current_base

    def change_support_after_base(*args):
        base = current_base(*args)
        with psycopg.connect(application_state_dsn, autocommit=True) as writer:
            execute(
                writer, "UPDATE workspace.graph_support_generation SET generation=DEFAULT WHERE world_id=%s",
                (world_id,),
            )
        return base

    monkeypatch.setattr(service.display, "current_base", change_support_after_base)
    proof = "X-Buddy-Graph-Revalidation"
    headers[proof] = first.headers[proof]
    app_reads.clear()
    connections.clear()
    refreshed = explorer.client.post(route, json=payload, headers=headers)
    assert refreshed.status_code == 204
    assert refreshed.headers[proof] != first.headers[proof]
    assert app_reads == ["combined", "combined", "combined"]
    assert all(conn is connections[0] for conn in connections)
    assert connections[0].closed


def test_compact_revalidation_uses_record_head_before_export(explorer, monkeypatch, native_core_dsn):
    from collections import OrderedDict
    from dataclasses import replace

    from application_state.graph_support import GraphSupportGeneration
    from dungeonmind.domain.errors import PersistenceUnavailableError
    from dungeonmind.infrastructure.postgres.vnext_knowledge import PostgresKnowledgeRevisionRepository

    from apps.live_control_server.integrations.dungeonmind.record_document_source import receipt as read_receipt
    from apps.live_control_server.routes.native_graph_explorer import _ConditionalGraph
    from apps.live_control_server.services import native_graph_display as display

    repo = _converted_explorer_repo(explorer, monkeypatch, native_core_dsn)
    prepared = _prepare(explorer, "create_object", name="Synthetic fixture", object_kind="person")
    assert prepared.status_code == 200, prepared.text
    operation = prepared.json()["operation_id"]
    saved = explorer.client.post("/api/live/native-graph-explorer/confirm", json={
        "managed_world_id": "managed", "operation_id": operation,
    })
    assert saved.status_code == 200 and saved.json()["status"] == "committed", saved.text
    space = explorer.bound["native_world_id"]
    admission = service._source_admission_id(operation, explorer.principal.subject, explorer.bound)
    source = read_receipt(repo, space, admission, lambda: None)
    assert source is not None
    support = GraphSupportGeneration(
        "managed", explorer.bound["native_world_id"], explorer.bound["binding_version"],
        uuid4(), uuid4(),
    )
    monkeypatch.setattr(display, "_support", lambda *_: support)
    exports = Mock(side_effect=PostgresKnowledgeRevisionRepository._read_record_graph)
    monkeypatch.setattr(
        PostgresKnowledgeRevisionRepository, "_read_record_graph", lambda self, *args: exports(self, *args)
    )
    route = "/api/live/native-graph-explorer/graph"
    body = {"managed_world_id": "managed", "compact": True}
    headers = {"X-Buddy-Graph-Projection": "1", "X-Buddy-Graph-Display": "1"}
    projection = "X-Buddy-Graph-Projection"
    proof = "X-Buddy-Graph-Revalidation"

    first = explorer.client.post(route, json=body, headers=headers)
    assert first.status_code == 200, first.text
    assert first.headers[projection] == hashlib.sha256(first.content).hexdigest()
    headers.update({projection: first.headers[projection], proof: first.headers[proof]})
    monkeypatch.setattr(_ConditionalGraph, "_proofs", OrderedDict())
    exports.reset_mock()
    unchanged = explorer.client.post(route, json=body, headers=headers)
    assert unchanged.status_code == 204
    assert unchanged.headers[projection] == headers[projection]
    assert unchanged.headers[proof] == headers[proof]
    exports.assert_not_called()

    with monkeypatch.context() as changed_version:
        changed_version.setattr(display, "_COMPACT_DISPLAY_VERSION", display._COMPACT_DISPLAY_VERSION + 1)
        refreshed = explorer.client.post(route, json=body, headers=headers)
        assert refreshed.status_code == 204
        assert refreshed.headers[proof] != headers[proof]
        exports.assert_called_once()
    exports.reset_mock()

    with monkeypatch.context() as unavailable:
        probe = Mock(side_effect=PersistenceUnavailableError("synthetic metadata outage"))
        unavailable.setattr(service, "read_record_head_if_active", probe)
        assert explorer.client.post(route, json=body, headers=headers).status_code == 204
        probe.assert_called_once()
        exports.assert_called_once()
    exports.reset_mock()

    class CustomReader:
        def __init__(self, reader):
            self.reader = reader

        def __getattr__(self, name):
            return getattr(self.reader, name)

    with monkeypatch.context() as custom:
        open_reader = service.native.read_repository
        custom.setattr(service.native, "read_repository", lambda **kwargs: CustomReader(open_reader(**kwargs)))
        assert explorer.client.post(route, json=body, headers=headers).status_code == 204
        exports.assert_called_once()
    exports.reset_mock()

    other_digest = "0" * 64
    wrong_pair = explorer.client.post(route, json=body, headers={**headers, projection: other_digest})
    assert wrong_pair.status_code == 200
    assert wrong_pair.headers[projection] == first.headers[projection]
    exports.assert_called_once()

    support = replace(support, shared=uuid4())
    exports.reset_mock()
    rechecked = explorer.client.post(route, json=body, headers=headers)
    assert rechecked.status_code == 204
    assert rechecked.headers[proof] != headers[proof]
    exports.assert_called_once()
    headers[proof] = rechecked.headers[proof]

    _create_test_object(explorer, "Second fixture", "person")
    exports.reset_mock()
    changed = explorer.client.post(route, json=body, headers=headers)
    assert changed.status_code == 200, changed.text
    assert changed.headers[projection] != first.headers[projection]
    assert len(changed.json()["graph"]["nodes"]) == 2
    exports.assert_called_once()

    headers.update({projection: changed.headers[projection], proof: changed.headers[proof]})
    current_revision = changed.json()["graph"]["revision_id"]
    repo.withdraw_native_source(
        space_id=space, source_artifact_id=source.source_artifact_id,
        source_revision_id=source.source_revision_id,
    )
    exports.reset_mock()
    withdrawn = explorer.client.post(route, json=body, headers=headers)
    assert withdrawn.status_code == 200, withdrawn.text
    assert withdrawn.json()["graph"]["revision_id"] == current_revision
    assert withdrawn.headers[projection] != headers[projection]
    exports.assert_called_once()

    explorer.app.dependency_overrides[native_graph_explorer_dependency] = lambda: NativeGraphPrincipal(
        "local_operator", "player", "local_operator"
    )
    exports.reset_mock()
    denied = explorer.client.post(route, json=body, headers=headers)
    assert denied.status_code == 403 and proof not in denied.headers
    exports.assert_not_called()


def test_later_graph_read_retains_its_projection_in_either_completion_order(monkeypatch):
    from collections import OrderedDict

    from apps.live_control_server.routes.native_graph_explorer import _ConditionalGraph
    from apps.live_control_server.services.hosted_native_graph_access import HostedOwnerGraphPrincipal

    owner = HostedOwnerGraphPrincipal("hosted_dms:owner", "gm", "hosted_owner", "managed", "owner")
    retained = OrderedDict()
    monkeypatch.setattr(_ConditionalGraph, "_retained_projections", retained)
    for later_first in (False, True):
        retained.clear()
        earlier = _ConditionalGraph(owner, "managed", "1")
        later = _ConditionalGraph(owner, "managed", "1")
        reads = [(earlier, b"old"), (later, b"new")]
        for request, body in reversed(reads) if later_first else reads:
            request.remember_projection("validator", "proof", body)
        assert retained[later.scope].body == b"new"


@pytest.mark.parametrize(
    ("current_display", "withdraw_during_revalidation", "withdraw_during_persisted_lookup"),
    [(False, False, False), (False, True, False), (True, False, False), (True, True, False), (True, False, True)],
)
def test_fresh_hosted_browser_reuses_only_the_current_owner_projection(
    explorer, monkeypatch, native_core_dsn, application_state_dsn, withdraw_during_revalidation,
    current_display, withdraw_during_persisted_lookup,
):
    from collections import OrderedDict
    from dataclasses import asdict

    from application_state.native_graph_explorer import NativeGraphExplorerStore
    from application_state.world_catalog import service as catalog
    from application_state.world_catalog.types import NativeGraphBindingRecord
    from dungeonmind.application.vnext import initialize_empty_knowledge_space
    from dungeonmind.application.vnext.builder import NATIVE_AUDIENCE_GRAPH_SCHEMA
    from dungeonmind.contracts.vnext.native_source import NativeTextSourceAdmissionV1
    from dungeonmind.domain.errors import PersistenceUnavailableError
    from dungeonmind.infrastructure.postgres.record_source import RecordSourceCommand
    from dungeonmind.infrastructure.postgres.vnext_knowledge import PostgresKnowledgeRevisionRepository

    from apps.live_control_server.integrations.dungeonmind.native_registry_source import GraphProvenanceProof
    from apps.live_control_server.integrations.dungeonmind.record_document_source import receipt as read_receipt
    from apps.live_control_server.routes.native_graph_explorer import _ConditionalGraph
    from apps.live_control_server.services import retained_graph_display
    from apps.live_control_server.services.hosted_auth import (
        AUTH_MODE_ENV, DEPLOYMENT_ENVIRONMENT_ENV, HOSTED_WORLD_ACCESS_ENV,
    )
    from apps.live_control_server.services.hosted_native_graph_access import HostedOwnerGraphPrincipal
    from apps.live_control_server.services.managed_world_graph_projection import resolve_managed_world_binding
    from tests.application_state.test_world_catalog_postgres import _world
    from tests.test_record_statement_write import convert_lane

    repo = _converted_explorer_repo(explorer, monkeypatch, native_core_dsn)
    world, space = explorer.bound["managed_world_id"], explorer.bound["native_world_id"]
    ready = _prepare(explorer, "create_object", name="Withdrawable fixture", object_kind="person")
    assert ready.status_code == 200 and ready.json()["status"] == "prepared", ready.text
    operation = ready.json()["operation_id"]
    save = explorer.client.post("/api/live/native-graph-explorer/confirm", json={
        "managed_world_id": world, "operation_id": operation,
    })
    assert save.status_code == 200 and save.json()["status"] == "committed", save.text
    admission = service._source_admission_id(operation, explorer.principal.subject, explorer.bound)
    source = read_receipt(repo, space, admission, lambda: None)
    assert source is not None

    owner, successor = "subject:owner", "subject:successor"
    binding = NativeGraphBindingRecord(
        native_world_id=space, binding_version=explorer.bound["binding_version"], status="active",
        validated_at="2026-10-20T04:05:06Z", validated_head_revision_id=repo.get_head(space).head_revision_id,
    )
    stored = catalog.save_world(_world(world, binding=binding, owner=owner), expected_revision=0)
    monkeypatch.setenv(DEPLOYMENT_ENVIRONMENT_ENV, "production")
    monkeypatch.setenv(AUTH_MODE_ENV, "hosted_dms")
    monkeypatch.setenv(HOSTED_WORLD_ACCESS_ENV, json.dumps({world: [owner, successor]}))
    monkeypatch.setattr(service.native, "binding", lambda world: asdict(resolve_managed_world_binding(world)))
    monkeypatch.setattr(service, "NativeGraphExplorerStore", NativeGraphExplorerStore)
    monkeypatch.setattr(_ConditionalGraph, "_retained_projections", OrderedDict())
    monkeypatch.setattr(retained_graph_display, "_backend_stamp", lambda: "1" * 64)

    def set_principal(subject):
        actor = HostedOwnerGraphPrincipal(f"hosted_dms:{subject}", "gm", "hosted_owner", world, subject)
        explorer.app.dependency_overrides[native_graph_explorer_dependency] = lambda: actor
        return actor

    actor = set_principal(owner)
    exports = Mock(side_effect=PostgresKnowledgeRevisionRepository._read_record_graph)
    monkeypatch.setattr(
        PostgresKnowledgeRevisionRepository, "_read_record_graph", lambda self, *args: exports(self, *args)
    )
    route = "/api/live/native-graph-explorer/graph"
    headers = {
        "X-Buddy-Graph-Projection": "1", "X-Buddy-Graph-Display": "1", "X-Buddy-Graph-Timing": "1",
    }
    if current_display:
        headers["X-Buddy-Graph-Current"] = "1"
    body = {"managed_world_id": world, "compact": True}

    def assert_read_path():
        assert exports.call_count == (0 if current_display else 1)

    def open_tab():
        return explorer.client.post(route, json=body, headers=headers)

    def recover_tab():
        with monkeypatch.context() as recovery:
            for name in ("_current_record_display", "_graph_envelope"):
                recovery.setattr(service, name, Mock(side_effect=AssertionError("Recovery started a full read")))
            return explorer.client.post(route, json={**body, "retained_only": True}, headers=headers)

    cold_recovery = recover_tab()
    if current_display:
        assert cold_recovery.status_code == 202 and not cold_recovery.content
        assert cold_recovery.headers["cache-control"] == "private, no-store"
    else:
        assert cold_recovery.status_code == 400

    first = open_tab()
    assert "Withdrawable fixture" in first.text and first.status_code == 200
    assert_read_path()
    if current_display:
        exact = explorer.client.post(route, json=body, headers={"X-Buddy-Graph-Projection": "1"})
        assert exact.status_code == 200, exact.text
        exports.assert_called_once()
        current_data, exact_data = first.json(), exact.json()
        assert current_data["schema"] == "dmb_native_graph_current_display_v1"
        assert exact_data["schema"] == "dmb_native_graph_explorer_compact_v1"
        assert current_data["graph"].pop("display_revision") == exact_data["graph"]["revision_id"]
        assert current_data["graph"]["graph_sha256"] is None
        assert exact_data["graph"]["graph_sha256"]
        current_data["graph"]["graph_sha256"] = exact_data["graph"]["graph_sha256"]
        assert current_data["graph"] == exact_data["graph"]
        exact_client = explorer.client.post(route, json=body, headers={
            "X-Buddy-Graph-Projection": first.headers["x-buddy-graph-projection"],
            "X-Buddy-Graph-Revalidation": first.headers["x-buddy-graph-revalidation"],
            "X-Buddy-Graph-Display": "1",
        })
        assert exact_client.status_code == 200
        assert exact_client.json()["schema"] == "dmb_native_graph_explorer_compact_v1"
    exports.reset_mock()
    same = open_tab()
    assert same.status_code == 200 and same.content == first.content
    assert same.headers["cache-control"] == "private, no-store"
    assert same.headers["x-buddy-graph-projection"] == first.headers["x-buddy-graph-projection"]
    assert "verified_head_revalidation" in same.headers["server-timing"]
    exports.assert_not_called()
    if current_display:
        recovered = recover_tab()
        assert recovered.status_code == 200 and recovered.content == first.content
        assert "verified_head_revalidation" in recovered.headers["server-timing"]
        with monkeypatch.context() as cold:
            restored = OrderedDict()
            cold.setattr(_ConditionalGraph, "_retained_projections", restored)
            recovered = recover_tab()
            assert recovered.status_code == 200 and recovered.content == first.content
            assert "verified_head_revalidation" in recovered.headers["server-timing"]
            assert recovered.headers["cache-control"] == "private, no-store"
            assert len(restored) == 1

    other_space = "other-projection-world"
    domain, profile = explorer.lane.domain, explorer.lane.profile
    other_root = initialize_empty_knowledge_space(
        repository=repo, space_id=other_space, initialization_id="other-projection-root",
        created_at=datetime(2026, 10, 31, tzinfo=UTC), domain_contract=domain,
        semantic_profile=profile, graph_schema=NATIVE_AUDIENCE_GRAPH_SCHEMA,
    )
    db = repo.record_database
    convert_lane(db, other_space, other_root.published_revision_id)

    def publish_unrelated_source(key, selected_space=other_space):
        text = "An unrelated source for the graph fixture."
        digest = hashlib.sha256(text.encode()).hexdigest()
        admission = NativeTextSourceAdmissionV1(
            space_id=selected_space, admission_id=key,
            expected_parent_revision_id=repo.get_head(selected_space).head_revision_id,
            created_at=datetime(2026, 11, 1, tzinfo=UTC), body_text=text, expected_body_sha256=digest,
            source_classification=service.SOURCE_CLASSIFICATION, authority="primary", visibility={"kind": "public"},
            origin={"namespace": "test.document", "object_id": key, "revision_id": "1"},
            spans=[dict(client_ref="text", evidence_role="support", start_byte=0, end_byte=len(text.encode()),
                        expected_slice_sha256=digest)],
        )
        command = RecordSourceCommand(admission, domain, profile, lambda *_: True)
        command.dispatch(db, command.prepare(db))

    slow_before_source_change = _ConditionalGraph(actor, world, "1", current_display=current_display)
    publish_unrelated_source("unrelated-one")
    after_other_world = open_tab()
    assert after_other_world.status_code == 200 and after_other_world.content == first.content
    assert "verified_source_revalidation" in after_other_world.headers["server-timing"]
    assert after_other_world.headers["x-buddy-graph-revalidation"] != first.headers["x-buddy-graph-revalidation"]
    exports.assert_not_called()

    # A full read begun before the successful refresh cannot replace it.
    slow_before_source_change.remember_projection(
        first.headers["x-buddy-graph-projection"], first.headers["x-buddy-graph-revalidation"], first.content,
    )
    fresh = open_tab()
    assert fresh.content == first.content
    assert "verified_head_revalidation" in fresh.headers["server-timing"]
    exports.assert_not_called()

    publish_unrelated_source("unrelated-two")
    reopened = explorer.client.post(route, json=body, headers={
        **headers,
        "X-Buddy-Graph-Projection": after_other_world.headers["x-buddy-graph-projection"],
        "X-Buddy-Graph-Revalidation": after_other_world.headers["x-buddy-graph-revalidation"],
    })
    assert reopened.status_code == 204 and not reopened.content
    assert "verified_source_revalidation" in reopened.headers["server-timing"]
    assert reopened.headers["x-buddy-graph-revalidation"] != after_other_world.headers["x-buddy-graph-revalidation"]
    exports.assert_not_called()

    # A second tab can still carry the token from before both refreshes.
    staggered = explorer.client.post(route, json=body, headers={
        **headers,
        "X-Buddy-Graph-Projection": first.headers["x-buddy-graph-projection"],
        "X-Buddy-Graph-Revalidation": first.headers["x-buddy-graph-revalidation"],
    })
    assert staggered.status_code == 204 and not staggered.content
    assert "verified_head_revalidation" in staggered.headers["server-timing"]
    assert staggered.headers["x-buddy-graph-revalidation"] == reopened.headers["x-buddy-graph-revalidation"]
    exports.assert_not_called()

    repeated = open_tab()
    assert repeated.status_code == 200 and repeated.content == first.content
    assert "verified_head_revalidation" in repeated.headers["server-timing"]
    exports.assert_not_called()

    with monkeypatch.context() as no_head:
        unavailable = Mock(side_effect=PersistenceUnavailableError("synthetic metadata outage"))
        no_head.setattr(service, "read_record_head_if_active", unavailable)
        rebuilt = open_tab()
        assert rebuilt.status_code == 200 and rebuilt.content == first.content
        assert "verified_head_revalidation" not in rebuilt.headers["server-timing"]
        unavailable.assert_called_once()
        assert_read_path()

    slow_full_read = _ConditionalGraph(actor, world, "1", current_display=current_display)
    slow_retained_read = _ConditionalGraph(actor, world, "1", current_display=current_display)
    slow_retained_read.display_requested = True
    slow_retained_read.offer_retained_projection()
    assert slow_retained_read.retained is not None

    _create_test_object(explorer, "Second fixture", "person")
    exports.reset_mock()
    appended = open_tab()
    assert appended.status_code == 200, appended.text
    assert appended.json()["graph"]["revision_id"] != first.json()["graph"]["revision_id"]
    assert "Second fixture" in appended.text
    assert_read_path()

    # A delayed old read must not replace the freshly installed projection.
    earlier_receipt = (
        first.headers["x-buddy-graph-projection"], first.headers["x-buddy-graph-revalidation"], first.content,
    )
    slow_full_read.remember_projection(*earlier_receipt)
    slow_retained_read.matched = True
    slow_retained_read.remember_projection(*earlier_receipt)
    exports.reset_mock()
    latest = open_tab()
    assert latest.status_code == 200 and latest.content == appended.content
    exports.assert_not_called()

    if current_display:
        from psycopg import connect

        publish_unrelated_source("same-world-unreferenced", selected_space=space)
        # The generation can change while the exact requested source projection remains equal.
        with connect(application_state_dsn) as conn:
            assert conn.execute(
                "UPDATE workspace.graph_support_generation SET generation=DEFAULT WHERE world_id=%s",
                (world,),
            ).rowcount == 1
        with monkeypatch.context() as reuse:
            reuse.setattr(
                service, "_current_record_display", Mock(side_effect=AssertionError("Rebuilt Graph"))
            )
            advanced = explorer.client.post(route, json=body, headers={
                **headers,
                "X-Buddy-Graph-Projection": latest.headers["x-buddy-graph-projection"],
                "X-Buddy-Graph-Revalidation": latest.headers["x-buddy-graph-revalidation"],
            })
        assert advanced.status_code == 200, advanced.text
        assert "verified_evidence_display_advance" in advanced.headers["server-timing"]
        assert advanced.headers["x-buddy-graph-projection"] != latest.headers["x-buddy-graph-projection"]
        revision = repo.get_head(space).head_revision_id
        advanced_graph = advanced.json()["graph"]
        assert advanced_graph["revision_id"] == advanced_graph["display_revision"] == revision
        with monkeypatch.context() as cold:
            cold.setattr(_ConditionalGraph, "_retained_projections", OrderedDict())
            restored = recover_tab()
            assert restored.status_code == 200 and restored.content == advanced.content
            assert "verified_head_revalidation" in restored.headers["server-timing"]
        assert open_tab().content == advanced.content
        exports.assert_not_called()
        if not withdraw_during_persisted_lookup:
            publish_unrelated_source("same-world-before-withdrawal", selected_space=space)

    def withdraw():
        repo.withdraw_native_source(
            space_id=space, source_artifact_id=source.source_artifact_id,
            source_revision_id=source.source_revision_id,
        )

    if withdraw_during_revalidation:
        if not current_display:
            publish_unrelated_source("unrelated-three")
        matches = GraphProvenanceProof.matches

        def withdraw_after_matching(proof, reader):
            assert matches(proof, reader)
            race.setattr(GraphProvenanceProof, "matches", matches)
            withdraw()
            return True

    exports.reset_mock()
    with monkeypatch.context() as race:
        if withdraw_during_revalidation:
            race.setattr(GraphProvenanceProof, "matches", withdraw_after_matching)
        elif withdraw_during_persisted_lookup:
            race.setattr(_ConditionalGraph, "_retained_projections", OrderedDict())
            load = retained_graph_display.load

            def withdraw_after_lookup(*args):
                stored = load(*args)
                assert stored is not None and stored.body == advanced.content
                race.setattr(retained_graph_display, "load", load)
                withdraw()
                return stored

            race.setattr(retained_graph_display, "load", withdraw_after_lookup)
        else:
            withdraw()
        if current_display:
            withdrawn_recovery = recover_tab()
            assert withdrawn_recovery.status_code == 202 and not withdrawn_recovery.content
            if not withdraw_during_revalidation:
                race.setattr(_ConditionalGraph, "_retained_projections", OrderedDict())
                cold_recovery = recover_tab()
                assert cold_recovery.status_code == 202 and not cold_recovery.content
        withdrawn = open_tab()
    assert withdrawn.status_code == 200, withdrawn.text
    assert "verified_source_revalidation" not in withdrawn.headers["server-timing"]
    assert "verified_evidence_display_advance" not in withdrawn.headers["server-timing"]
    assert withdrawn.json()["graph"]["revision_id"] == repo.get_head(space).head_revision_id
    assert "Withdrawable fixture" not in withdrawn.text
    assert_read_path()

    binding = binding.model_copy(update={"binding_version": binding.binding_version + 1})
    stored = catalog.save_world(_world(world, binding=binding, owner=owner), expected_revision=stored.revision)
    exports.reset_mock()
    rebound = open_tab()
    assert rebound.status_code == 200, rebound.text
    assert rebound.json()["binding_version"] == binding.binding_version
    assert_read_path()

    catalog.save_world(_world(world, binding=binding, owner=successor), expected_revision=stored.revision)
    exports.reset_mock()
    denied = open_tab()
    assert denied.status_code == 403
    assert "Second fixture" not in denied.text
    if current_display:
        with monkeypatch.context() as unauthorized:
            unauthorized.setattr(_ConditionalGraph, "_retained_projections", OrderedDict())
            lookup = Mock(side_effect=AssertionError("unauthorized persisted Graph lookup"))
            unauthorized.setattr(retained_graph_display, "load", lookup)
            denied_recovery = recover_tab()
            assert denied_recovery.status_code == 403
            assert "Second fixture" not in denied_recovery.text
            lookup.assert_not_called()
    exports.assert_not_called()
    set_principal(successor)
    transferred = open_tab()
    assert transferred.status_code == 200 and "Second fixture" in transferred.text
    assert_read_path()


def test_incremental_display_requires_stable_support_even_on_reuse(explorer, monkeypatch):
    from application_state.graph_support import GraphSupportGeneration

    from apps.live_control_server.services import native_graph_display as display

    _seed_objects(explorer)
    identity = (
        explorer.bound["managed_world_id"], explorer.bound["native_world_id"],
        explorer.bound["binding_version"],
    )
    support = GraphSupportGeneration(*identity, uuid4(), uuid4())
    seen = []

    def observe(*args):
        seen.append(args)
        return support

    monkeypatch.setattr(display, "_support", observe)
    headers = {"X-Buddy-Graph-Projection": "1"}
    path = "/api/live/native-graph-explorer/graph"
    body = {"managed_world_id": "managed", "compact": True}
    original = explorer.client.post(path, json=body, headers=headers)
    assert original.status_code == 200 and not seen
    assert "x-buddy-graph-display" not in original.headers
    headers["X-Buddy-Graph-Display"] = "1"
    initial = explorer.client.post(path, json=body, headers=headers)
    assert initial.content == original.content
    assert len(initial.headers["x-buddy-graph-display"]) == 64
    assert len(seen) == 2 and seen[0] == seen[1]
    headers["X-Buddy-Graph-Projection"] = initial.headers["x-buddy-graph-projection"]
    unchanged = explorer.client.post(path, json=body, headers=headers)
    assert unchanged.status_code == 204 and "x-buddy-graph-display" in unchanged.headers
    changed_support = GraphSupportGeneration(*identity, uuid4(), support.shared)
    monkeypatch.setattr(display, "_support", Mock(side_effect=[support, changed_support]))
    changed = explorer.client.post(path, json=body, headers=headers)
    assert changed.status_code == 204 and "x-buddy-graph-display" not in changed.headers
    monkeypatch.setattr(display, "_support", lambda *_: None)
    missing = explorer.client.post(path, json=body, headers=headers)
    assert missing.status_code == 204 and "x-buddy-graph-display" not in missing.headers
