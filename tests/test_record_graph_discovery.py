"""Compare ordinary APP discovery with the full reader at exactly the same revision."""

from contextlib import contextmanager
from types import SimpleNamespace

import pytest
from dungeonmind.infrastructure.postgres.record_head import RecordHead
from psycopg import Connection

from application_state.agent_conversation.authored_graph_references import (
    AuthoredGraphReferenceV1,
    AuthoredReferencesV2,
)
from apps.live_control_server.services import native_graph_reads as graph
from apps.live_control_server.services import plan_source_turn, record_graph_discovery
from apps.live_control_server.services.retrieval_hop_names import read_retrieval_hop_names
from tests.test_native_plan_assertions import grant
from tests.test_native_plan_statements import GM, bound, selected
from tests.test_record_statement_read import (
    _save,
    converted as converted,
    native_core_dsn as native_core_dsn,
)


def _query(lane, revision, *, repository=None, source=None, question="What did B do?", **options):
    return graph.prepare_query(
        lane.world.world_id, question, GM, revision_id=revision,
        source_context=source, repository=repository or lane.repo,
        resolve_binding=lambda _: bound(lane), **options,
    )


def _forbid_export(monkeypatch, lane):
    def forbidden(*args, **kwargs):
        pytest.fail("record discovery requested a full revision")

    for name in ("get_revision", "get_revision_for_native_read", "_read_record_graph"):
        monkeypatch.setattr(lane.repo, name, forbidden)
    monkeypatch.setattr(graph.statements, "_context", forbidden)
    execute = Connection.execute

    def check(conn, statement, *args, **kwargs):
        sql = " ".join(str(statement).split())
        assert "SELECT kind, record_id, body FROM dungeonmind.knowledge_record_versions" not in sql
        assert "jsonb_agg" not in sql.lower()
        return execute(conn, statement, *args, **kwargs)

    monkeypatch.setattr(Connection, "execute", check)


@pytest.mark.parametrize("converted", ["saved", "native", "record-v2"], indirect=True)
@pytest.mark.parametrize("scope", ["world", "campaign"])
def test_discovery_keeps_query_support_and_hop_names(converted, monkeypatch, scope):
    lane, _, api, advance = converted
    _save(lane, api)
    revision = advance("discovery")
    advance("later")
    options = dict(scope_mode=scope, campaign_id="c1" if scope == "campaign" else None)
    lane.allow_catalog_reads()
    with monkeypatch.context() as oracle:
        oracle.setattr(record_graph_discovery, "discovery", lambda *args, **kwargs: None)
        full, expected = _query(lane, revision, **options)
        assert expected.matches and expected.assertion_matches
        _, exact = _query(lane, revision, question=lane.ids["B"], **options)
        assert lane.ids["B"] in exact.discovered_entity_ids
        names = read_retrieval_hop_names(full, [lane.ids["B"]])
        expected_reads = graph.read_selected(full, grant(full), GM)
        expected_statements = selected(lane, full)

    _forbid_export(monkeypatch, lane)
    owner = bound(lane)
    owner.provisioning_id = "test:provisioned"
    source, _ = plan_source_turn.prepare(
        lane.world.world_id, GM, revision_id=revision, repository=lane.repo, resolve_identity=lambda _: owner,
    )
    assert source.record_catalog
    for prepared in (None, source):
        context, actual = _query(lane, revision, source=prepared, **options)
        assert isinstance(context.pinned, RecordHead)
        _, by_id = _query(lane, revision, source=prepared, question=lane.ids["B"], **options)
        assert by_id == exact
        assert actual == expected and actual.sha256 == expected.sha256
        assert read_retrieval_hop_names(context, [lane.ids["B"]]) == names
        assert graph.read_selected(context, grant(context), GM) == expected_reads
        assert selected(lane, context) == expected_statements


def _references(lane, revision):
    return AuthoredReferencesV2(references=(AuthoredGraphReferenceV1(
        managed_world_id=lane.world.world_id, native_world_id=lane.world.world_id,
        binding_version=1, graph_revision=revision, node_id=lane.ids["B"], label="display only",
    ),))


@pytest.mark.parametrize("authored_only", [False, True])
def test_reference_revalidates_its_own_revision_and_current_facts(converted, monkeypatch, authored_only):
    lane, _, api, advance = converted
    original = lane.selection.expected_parent_revision_id
    _save(lane, api)
    revision = advance("current")
    _forbid_export(monkeypatch, lane)
    reads = []
    entity = record_graph_discovery.read_record_entity_claims_if_active

    def capture(database, **options):
        reads.extend((options["revision_id"], key) for key in options["entity_ids"])
        return entity(database, **options)

    monkeypatch.setattr(record_graph_discovery, "read_record_entity_claims_if_active", capture)
    _, query = _query(lane, revision, authored_references=_references(lane, original), authored_only=authored_only)
    assert reads[0] == (original, lane.ids["B"])
    assert (revision, lane.ids["B"]) in reads
    assert query.authored_targets[0].matches
    missing = _references(lane, "unknown")
    _, query = _query(lane, revision, authored_references=missing, world_attachments=True)
    assert query.authored_targets[0].status == "unavailable"
    with pytest.raises(ValueError):
        _query(lane, revision, authored_references=missing)


@pytest.mark.parametrize("change", ["epoch", "binding", "revision"])
def test_discovery_never_releases_mixed_authority(converted, monkeypatch, change):
    lane, _, api, advance = converted
    _save(lane, api)
    revision = advance("search")
    _forbid_export(monkeypatch, lane)
    search = record_graph_discovery.read_record_search_if_active
    database = lane.repo.record_database
    snapshot = database._retained_record_snapshot
    connections = []

    @contextmanager
    def record_snapshot():
        with snapshot() as conn:
            connections.append(conn)
            yield conn

    monkeypatch.setattr(database, "_retained_record_snapshot", record_snapshot)

    def changed(database, **options):
        assert isinstance(options["source_projection"], record_graph_discovery.SourceLocalReadProjection)
        result = search(database, **options)
        if change == "epoch":
            advance("during-query")
        elif change == "binding":
            original = record_graph_discovery.native.binding(lane.world.world_id)
            monkeypatch.setattr(record_graph_discovery.native, "binding", lambda _: dict(original, binding_version=2))
        else:
            return SimpleNamespace(identity=SimpleNamespace(space_id=lane.world.world_id, revision_id="wrong"))
        return result

    monkeypatch.setattr(record_graph_discovery, "read_record_search_if_active", changed)
    with pytest.raises(ValueError):
        _query(lane, revision)
    assert len(connections) >= 2
    assert all(conn is connections[0] for conn in connections)
    assert connections[0].closed


def _track_connections(lane, monkeypatch):
    opened = []
    connect = lane.repo.record_database.connect

    def track():
        conn = connect()
        opened.append(conn)
        return conn

    monkeypatch.setattr(lane.repo.record_database, "connect", track)
    return opened


def test_failed_turn_query_releases_connection(converted, monkeypatch):
    lane, _, api, advance = converted
    _save(lane, api)
    revision = advance("denied")
    owner = bound(lane)
    owner.provisioning_id = "test:turn"
    monkeypatch.setattr(plan_source_turn, "turn_source_repository", lambda: lane.repo)
    opened = _track_connections(lane, monkeypatch)

    def deny(source):
        assert source.authority.revision_id == revision
        assert len(opened) == 1 and not opened[0].closed
        raise PermissionError("query denied")

    with pytest.raises(PermissionError, match="query denied"):
        plan_source_turn.prepare_source_and_graph(
            lane.world.world_id, GM, resolve_identity=lambda _: owner, resolve_query=deny,
        )
    assert opened[0].closed
    assert lane.repo.get_head(lane.world.world_id).head_revision_id == revision
    assert len(opened) == 2 and opened[1].closed


@pytest.mark.parametrize("selective", [False, True])
@pytest.mark.parametrize("pinned", [False, True])
def test_turn_discovery_follows_incoming_statement_without_export(converted, monkeypatch, selective, pinned):
    from contextlib import nullcontext
    from dataclasses import replace

    lane, _, api, advance = converted
    saved = _save(lane, api)
    revision = advance("turn")
    _forbid_export(monkeypatch, lane)
    owner = bound(lane)
    owner.provisioning_id = "test:turn"
    monkeypatch.setattr(plan_source_turn, "turn_source_repository", lambda: lane.repo)
    monkeypatch.setenv("DMB_SELECTIVE_PREPARATION", "1" if selective else "0")
    search = record_graph_discovery.read_record_search_if_active

    def one_seed(database, **kwargs):
        result = search(database, **kwargs)
        return replace(result, hits=tuple(hit for hit in result.hits if hit.entity.entity_id == lane.ids["B"]))

    monkeypatch.setattr(record_graph_discovery, "read_record_search_if_active", one_seed)
    from apps.live_control_server.routes.agent import _plan_context_resolver

    monkeypatch.setattr(graph, "resolve_managed_world_binding", lambda _: bound(lane))
    body = SimpleNamespace(
        message="What did B do?", surface=SimpleNamespace(surface_id="plan"),
        world_question=False, authored_references=None,
    )

    def resolve(prepared):
        return _plan_context_resolver(
            body, {"kind": "world", "id": lane.world.world_id}, SimpleNamespace(world_id=lane.world.world_id),
            None, native_source_context=prepared, native_query_mode=True, native_principal=GM,
        )

    opened = _track_connections(lane, monkeypatch)

    context, query, source, authority = plan_source_turn.prepare_source_and_graph(
        lane.world.world_id, GM, revision_id=revision if pinned else None, resolve_identity=lambda _: owner,
        resolve_query=resolve,
        allow_selective=True, phase=nullcontext,
    )
    assert len(opened) == 1 and opened[0].closed
    assert source.authority == authority
    assert context.pinned.revision_id == authority.revision_id == revision
    assert query.discovered_entity_ids == (lane.ids["B"],)
    hop, = query.discovery_hops
    assert (hop.from_node_id, hop.to_node_id) == (lane.ids["B"], saved["bundle"]["statement_id"])
    labels = read_retrieval_hop_names(context, (hop.from_node_id, hop.to_node_id))
    assert labels["labels"][hop.from_node_id] == "B"
    assert selected(lane, context)[0]


def test_recap_and_episode_scopes_match_full_search_after_conversion(
    native_core_dsn, application_state_dsn, tmp_path, monkeypatch,
):
    from dataclasses import replace

    from tests.test_native_plan_assertions import NOW, transport, wk
    from tests.test_record_statement_write import (
        convert_lane, dungeonbuddy_dnd5e_custom_predicate_profile, dungeonbuddy_world_domain_contract,
    )
    from tests.test_source_statements import make_lane

    native = record_graph_discovery.native
    monkeypatch.setattr(native.config, "world_graph_authority_database_url", lambda: native_core_dsn)
    repo = native.repository()
    lane = make_lane(tmp_path, monkeypatch, repo=repo, narrow=True)
    world = lane.world.world_id
    runtime = transport.runtime(
        repo, dungeonbuddy_world_domain_contract(), dungeonbuddy_dnd5e_custom_predicate_profile(),
        now=NOW, operation_id="discovery-events",
    )
    meta = replace(lane.meta, claim_mode="dungeonbuddy.claim:observed_event", temporal_scope=wk.TemporalScope(
        kind="domain_ref", schema_term="dungeonbuddy.time:fictional_anchor_v1", payload={"episode": "session-8"},
    ))
    operations = (
        wk.UseExisting(lane.ids["A"], (
            wk.CreateFact("start", "dnd5e:name", wk.LiteralFactValue("Group hears fighting west"), meta),
        )),
        wk.UseExisting(lane.ids["B"], (
            wk.CreateFact("end", "dnd5e:name", wk.LiteralFactValue("Group reaches Old Ferry"), meta),
        )),
        wk.CreateRelationship("sequence", wk.DurableObjectRef(lane.ids["A"]), "dungeonbuddy.custom:precedes",
                              wk.DurableObjectRef(lane.ids["B"]), meta),
    )
    runtime.commit_prepared_change(
        runtime.prepare_change(wk.WorldChangeIntent(world, "fixture", operations)), confirmed_by=GM.subject,
    )
    revision = repo.get_head(world).head_revision_id

    def discover():
        return tuple(_query(lane, revision, question=question, resolve_event_source_scope=True)[1] for question in (
            "What happened by the end of the Old Ferry recap?",
            "What did the group hear fighting west before taking shelter, and what did they see when they reached Old Ferry?",
        ))

    expected = discover()
    assert expected[0].named_recap_bound.event_id == lane.ids["B"]
    assert expected[1].episode_campaign_focus.predecessor_id == lane.ids["A"]
    convert_lane(repo.record_database, world, revision)
    _forbid_export(monkeypatch, lane)
    assert discover() == expected

    from contextlib import contextmanager

    original = record_graph_discovery.open_record_assertions_if_active

    @contextmanager
    def substituted(*args, **kwargs):
        with original(*args, **kwargs) as opened:
            if target == "support":
                yield replace(opened, support=replace(opened.support, space_id="world:other"))
            else:
                first, *rest = opened.results
                identity = replace(first.identity, revision_id="revision:other")
                yield replace(opened, results=(replace(first, identity=identity), *rest))

    monkeypatch.setattr(record_graph_discovery, "open_record_assertions_if_active", substituted)
    for target in ("support", "result"):
        with pytest.raises(ValueError, match="evidence"):
            discover()


def test_source_pair_rejects_rollback_or_substituted_owner(converted, monkeypatch):
    from dataclasses import replace

    lane, _, _, advance = converted
    revision = advance("pinned")
    _forbid_export(monkeypatch, lane)
    owner = bound(lane)
    owner.provisioning_id = "test:original"
    source, authority = plan_source_turn.prepare(
        lane.world.world_id, GM, revision_id=revision, repository=lane.repo, resolve_identity=lambda _: owner,
    )
    substituted = replace(source, authority=authority.model_copy(update={"provisioning_id": "test:other"}))
    with pytest.raises(ValueError, match="source authority"):
        _query(lane, revision, source=substituted)
    monkeypatch.setattr(record_graph_discovery, "discovery", lambda *args, **kwargs: None)
    with pytest.raises(ValueError, match="storage changed"):
        _query(lane, revision, source=source)


def test_record_claims_use_one_authorized_ordered_batch(monkeypatch):
    head = SimpleNamespace(space_id="w", revision_id="rev")
    records = SimpleNamespace(repo=SimpleNamespace(record_database=object()), allowed=lambda: True,
                              _sources=None)
    discovery = record_graph_discovery.RecordDiscovery(records, head)
    calls = []

    def capture(database, *, entity_ids, authorize, **options):
        calls.append(entity_ids)
        assert authorize(None, "w", "rev", entity_ids)
        assert not authorize(None, "w", "rev", tuple(reversed(entity_ids)))
        return tuple(SimpleNamespace(identity=SimpleNamespace(
            space_id="w", revision_id="rev", entity_id=key)) for key in entity_ids)

    monkeypatch.setattr(record_graph_discovery, "read_record_entity_claims_if_active", capture)
    keys = ("b", "a", "missing")
    assert tuple(row.identity.entity_id for row in discovery.get_entity_claims(keys)) == keys
    assert calls == [keys]
