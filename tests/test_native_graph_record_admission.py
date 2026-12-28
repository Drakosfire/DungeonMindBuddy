"""Standalone record Add checks use scoped metadata before reservation."""

from types import SimpleNamespace
from uuid import uuid4

import pytest
from dungeonmind.application.vnext.errors import KnowledgeStaleParentRevisionError
from graph_memory.vnext import domain_runtime as domain

from apps.live_control_server.services import (
    native_graph_explorer as graph,
    native_graph_record_admission as admission,
)


@pytest.fixture
def create(monkeypatch):
    bound = dict(
        managed_world_id="example", native_world_id="space:A", binding_version=7
    )
    request = graph.NativeGraphExplorerCreateRequest(
        **bound,
        expected_revision_id="rev:1",
        operation_id=str(uuid4()),
        name="Ada",
        object_kind="person",
        kind="create_object",
    )
    principal = graph.NativeGraphPrincipal("editor", "gm", "local_operator")
    head = SimpleNamespace(
        space_id=request.native_world_id,
        revision_id=request.expected_revision_id,
        graph_schema="dm_vnext_graph_v1",
        source_epoch=4,
        domain_contract_ref=SimpleNamespace(
            domain_id=domain.DUNGEONBUDDY_DOMAIN_ID,
            domain_revision=domain.DUNGEONBUDDY_DOMAIN_REVISION,
            descriptor_sha256=domain.DUNGEONBUDDY_DOMAIN_DIGEST,
        ),
        semantic_profile_ref=SimpleNamespace(
            profile_id=domain.DUNGEONBUDDY_PROFILE_ID,
            profile_revision=domain.DUNGEONBUDDY_MANUAL_PROFILE_REVISION,
            descriptor_sha256=domain.DUNGEONBUDDY_MANUAL_PROFILE_DIGEST,
        ),
    )
    current = dict(bound)
    seen = []

    def access(actor, world):
        assert actor == principal and world == request.managed_world_id
        seen.append("access")

    def read(db, *, space_id, expected_revision_id, authorize):
        assert db == "database"
        assert (space_id, expected_revision_id) == ("space:A", "rev:1")
        assert not authorize(None, "other", "rev:1")
        assert not authorize(None, "space:A", None)
        assert not authorize(None, "space:A", "other")
        seen.append("enter")
        assert authorize(None, space_id, expected_revision_id) is True
        seen.append("leave")
        return head

    def forbidden(*args, **kwargs):
        pytest.fail("metadata check attempted full projection or reservation")

    monkeypatch.setattr(graph, "_require_access", access)
    monkeypatch.setattr(graph, "_resolve_binding", lambda world: dict(current))
    monkeypatch.setattr(graph, "_graph_envelope", forbidden)
    monkeypatch.setattr(graph, "_open_store", forbidden)
    monkeypatch.setattr(admission, "_read_head", read)

    def inspect(actor=principal, **changes):
        return admission.inspect_record_create(
            request.model_copy(update=changes),
            principal=actor,
            bound=bound,
            database="database",
        )

    return inspect, head, current, seen


@pytest.mark.parametrize(
    "schema", ["dm_vnext_graph_v1", graph.NATIVE_AUDIENCE_GRAPH_SCHEMA]
)
@pytest.mark.parametrize("kind", ["person", "location"])
def test_record_create_checks_exact_pin_and_profile(create, schema, kind):
    inspect, head, _, seen = create
    head.graph_schema = schema
    context = inspect(object_kind=kind)
    assert context.head is head
    assert context.domain == domain.dungeonbuddy_world_domain_contract()
    assert context.profile == domain.dungeonbuddy_dnd5e_manual_profile()
    assert seen == ["access", "enter", "access", "leave", "access"]


def test_denied_or_displaced_request_does_not_read(create):
    inspect, _, current, seen = create
    with pytest.raises(graph.NativeGraphExplorerError):
        inspect(actor=graph.NativeGraphPrincipal("reader", "player", "local_session"))
    for edit in (
        dict(native_world_id="other"),
        dict(binding_version=8),
        dict(name="   "),
    ):
        with pytest.raises(graph.NativeGraphExplorerError):
            inspect(**edit)
    current["binding_version"] += 1
    with pytest.raises(graph.NativeGraphExplorerError) as error:
        inspect()
    assert error.value.code == "binding_changed"
    assert "enter" not in seen


@pytest.mark.parametrize("field", ["space_id", "revision_id", "graph_schema"])
def test_unexpected_head_is_rejected(create, field):
    inspect, head, *_ = create
    setattr(head, field, "unexpected")
    with pytest.raises(ValueError, match="metadata"):
        inspect()


def test_mismatched_profile_and_missing_capability(create, monkeypatch):
    inspect, head, *_ = create
    ref = head.semantic_profile_ref
    ref.descriptor_sha256 = "0" * 64
    with pytest.raises(domain.DungeonBuddyDescriptorError):
        inspect()
    ref.descriptor_sha256 = domain.DUNGEONBUDDY_MANUAL_PROFILE_DIGEST
    monkeypatch.setattr(
        graph, "_profile_capabilities", lambda profile: {"create": False}
    )
    with pytest.raises(graph.NativeGraphExplorerError) as error:
        inspect()
    assert error.value.code == "write_capability_unavailable"


@pytest.mark.parametrize("after", ["revoked", "changed", "stable"])
def test_stale_revision_preserves_access_and_binding_precedence(
    create, monkeypatch, after
):
    inspect, _, current, _ = create

    def denied(*args):
        raise graph.NativeGraphExplorerError("access_denied", "Denied", 403)

    def stale(*args, **kwargs):
        if after == "revoked":
            monkeypatch.setattr(graph, "_require_access", denied)
        if after == "changed":
            current["binding_version"] += 1
        raise KnowledgeStaleParentRevisionError(
            space_id="space:A",
            expected_parent_revision_id="rev:1",
            actual_head_revision_id="rev:2",
        )

    monkeypatch.setattr(admission, "_read_head", stale)
    with pytest.raises(graph.NativeGraphExplorerError) as error:
        inspect()
    assert (
        error.value.code
        == {
            "revoked": "access_denied",
            "changed": "binding_changed",
            "stable": "stale_revision",
        }[after]
    )


def test_displaced_binding_inside_transaction_blocks_lookup(create, monkeypatch):
    inspect, _, current, _ = create

    def changed(db, *, authorize, **kwargs):
        current["binding_version"] += 1
        try:
            authorize(None, "space:A", "rev:1")
        finally:
            current["binding_version"] -= 1
        pytest.fail("authorized changed binding")

    monkeypatch.setattr(admission, "_read_head", changed)
    with pytest.raises(graph.NativeGraphExplorerError) as error:
        inspect()
    assert error.value.code == "binding_changed"


def test_record_head_dependency_is_explicit(monkeypatch):
    import sys

    monkeypatch.setitem(
        sys.modules, "dungeonmind.infrastructure.postgres.record_head", None
    )
    with pytest.raises(ValueError, match="record head support required"):
        admission._read_head(None)


@pytest.fixture
def check_link(create, monkeypatch):
    _, head, current, seen = create
    principal = graph.NativeGraphPrincipal("editor", "gm", "local_operator")
    ids = frozenset(("entity:A", "entity:B"))
    result = SimpleNamespace(head=head, entity_ids=ids, links=())
    bound = dict(current)
    request = graph.NativeGraphExplorerConnectRequest(
        **bound,
        expected_revision_id="rev:1",
        operation_id=str(uuid4()),
        kind="connect",
        source_id="entity:A",
        target_id="entity:B",
        predicate=" visited ",
    )

    def read(
        db,
        *,
        entity_ids,
        request,
        authorize,
        domain_policy,
        source_projection,
        visibility_witness_predicate,
        **kwargs,
    ):
        assert db == "database"
        assert entity_ids == ids
        assert visibility_witness_predicate == "dnd5e:name"
        assert request == domain.build_dungeonbuddy_projection_request(
            domain.DungeonBuddyVNextProjectionInput(
                world_id=head.space_id,
                revision_id="rev:1",
                scope_mode="world",
                role="gm",
            ),
            graph_schema=head.graph_schema,
        )
        assert source_projection is admission.project_current_document_sources
        assert domain_policy.policy_id == domain.DUNGEONBUDDY_POLICY_ID
        assert not authorize(None, ids | {"other"}, request)
        assert not authorize(
            None, ids, request.model_copy(update={"revision_id": "other"})
        )
        seen.append("endpoints")
        assert authorize(None, ids, request.model_copy(deep=True))
        seen.append("return")
        return result

    monkeypatch.setattr(admission, "_read_endpoints", read)

    def inspect():
        return admission.inspect_record_link(
            request, principal=principal, bound=bound, database="database"
        )

    return inspect, result, seen


@pytest.mark.parametrize(
    "schema", ["dm_vnext_graph_v1", graph.NATIVE_AUDIENCE_GRAPH_SCHEMA]
)
@pytest.mark.parametrize(
    "label,reverse,duplicate",
    [
        ("dungeonbuddy.custom:visited", False, True),
        ("registered:visited", False, True),
        ("dungeonbuddy.custom:visited", True, False),
        ("dungeonbuddy.custom:met", False, False),
    ],
)
def test_exact_visible_directed_duplicate(
    check_link, schema, label, reverse, duplicate
):
    inspect, result, seen = check_link
    result.head.graph_schema = schema
    result.links = (
        SimpleNamespace(
            assertion_id="edge:one",
            source_id="entity:B" if reverse else "entity:A",
            target_id="entity:A" if reverse else "entity:B",
            predicate=label,
        ),
    )
    assert inspect().already_connected is duplicate
    assert seen[-4:] == ["endpoints", "access", "return", "access"]


@pytest.mark.parametrize("ids", [(), ("entity:A",), ("entity:B",)])
def test_hidden_endpoint_is_unavailable(check_link, ids):
    inspect, result, _ = check_link
    result.entity_ids = frozenset(ids)
    with pytest.raises(graph.NativeGraphExplorerError) as error:
        inspect()
    assert error.value.code == "unknown_endpoint"


def test_unexpected_selection_or_epoch_fails_closed(check_link):
    inspect, result, _ = check_link
    result.entity_ids |= {"entity:extra"}
    with pytest.raises(ValueError, match="selection changed"):
        inspect()
    result.entity_ids -= {"entity:extra"}
    result.head = SimpleNamespace(**dict(vars(result.head), source_epoch=5))
    with pytest.raises(ValueError, match="selection changed"):
        inspect()


@pytest.mark.parametrize("revoked", [False, True])
def test_changed_head_between_link_reads(check_link, monkeypatch, revoked):
    inspect, _, _ = check_link

    def denied(*args):
        raise graph.NativeGraphExplorerError("access_denied", "Denied", 403)

    def stale(*args, **kwargs):
        if revoked:
            monkeypatch.setattr(graph, "_require_access", denied)
        raise KnowledgeStaleParentRevisionError(
            space_id="space:A",
            expected_parent_revision_id="rev:1",
            actual_head_revision_id="rev:2",
        )

    monkeypatch.setattr(admission, "_read_endpoints", stale)
    with pytest.raises(graph.NativeGraphExplorerError) as error:
        inspect()
    assert error.value.code == ("access_denied" if revoked else "stale_revision")


@pytest.fixture
def name_offer(create, monkeypatch):
    from apps.live_control_server.services import pi_graph_connect as actions

    _, head, current, seen = create
    principal = graph.NativeGraphPrincipal("editor", "gm", "local_operator")
    identity = graph.NativeGraphExplorerOperationRequest(
        managed_world_id="example", operation_id=str(uuid4())
    )
    command = actions.AddRequest("Add Straße", "Straße", "person", resolved=True)
    repo = graph.native.GraphReadRepository("database")
    result = SimpleNamespace(head=head, matched=False)

    def inspect(database, *, space_id, expected_revision_id, authorize):
        assert database == "database" and (space_id, expected_revision_id) == (
            "space:A",
            None,
        )
        assert not authorize(None, "space:B", None)
        assert not authorize(None, space_id, "other")
        assert authorize(None, space_id, None) is True
        seen.append("head")
        return head

    def lookup(
        database, *, predicate, value, request, authorize, source_projection, **kwargs
    ):
        assert database == "database"
        assert (predicate, value) == ("dnd5e:name", "Straße")
        assert source_projection is admission.project_current_document_sources
        assert request == domain.build_dungeonbuddy_projection_request(
            domain.DungeonBuddyVNextProjectionInput(
                world_id="space:A",
                revision_id="rev:1",
                scope_mode="world",
                role="gm",
            ),
            graph_schema=head.graph_schema,
        )
        assert not authorize(None, "other", value, request)
        assert not authorize(None, predicate, "other", request)
        assert not authorize(
            None, predicate, value, request.model_copy(update={"revision_id": "other"})
        )
        assert authorize(None, predicate, value, request)
        seen.append("literal")
        return result

    def missing(*args, **kwargs):
        seen.append("journal")
        return {"status": "not_found"}

    def forbidden(*args, **kwargs):
        pytest.fail("unexpected general lookup or write")

    async def offer(action):
        seen.append("offer")
        return action

    monkeypatch.setattr(graph, "operation", missing)
    monkeypatch.setattr(graph, "prepare", forbidden)
    monkeypatch.setattr(graph, "action_candidates", forbidden)
    monkeypatch.setattr(graph.native, "read_repository", lambda: repo)
    monkeypatch.setattr(admission, "read_record_head_if_active", inspect)
    monkeypatch.setattr(admission, "read_visible_record_literal", lookup)

    def execute(request=command):
        return actions.execute(
            request,
            identity,
            principal,
            renew=lambda: None,
            calls=[],
            trace=None,
            transport=None,
            run_action=offer,
        )

    return SimpleNamespace(
        execute=execute,
        result=result,
        command=command,
        seen=seen,
        current=current,
        actions=actions,
    )


@pytest.mark.parametrize(
    "schema", ["dm_vnext_graph_v1", graph.NATIVE_AUDIENCE_GRAPH_SCHEMA]
)
def test_resolved_add_reconciles_first_then_binds_exact_revision(name_offer, schema):
    case = name_offer
    case.result.head.graph_schema = schema
    action = case.execute()
    assert action.binding is case.command
    assert action.envelope["native_world_id"] == "space:A"
    assert action.envelope["binding_version"] == 7
    assert action.envelope["graph"]["revision_id"] == "rev:1"
    assert action.offer["choices"]["kind"] == ["person"]
    assert [x for x in case.seen if x != "access"] == [
        "journal",
        "head",
        "literal",
        "offer",
    ]
    case.seen.clear()
    case.result.matched = True
    assert "already exists" in case.execute()
    assert "offer" not in case.seen


def test_resolved_location_preserves_scope_and_input_at_prepare(name_offer, monkeypatch):
    import asyncio
    from dataclasses import replace

    action = name_offer.execute(replace(name_offer.command, object_kind="location"))

    class ReachedPrepare(Exception):
        pass

    def capture(request, principal, *, receipt_only):
        assert receipt_only is True
        assert principal == action.principal
        assert request == graph.NativeGraphExplorerCreateRequest(
            **action.identity.model_dump(),
            kind="create_object",
            object_kind="location",
            name="Straße",
            native_world_id="space:A",
            binding_version=7,
            expected_revision_id="rev:1",
        )
        raise ReachedPrepare

    async def invoke():
        await action.invoke(await action.choose(action.command.message))

    monkeypatch.setattr(graph, "prepare", capture)
    with pytest.raises(ReachedPrepare):
        asyncio.run(invoke())


def test_resolved_add_receipt_wins_before_any_lookup(name_offer, monkeypatch):
    receipt = object()
    monkeypatch.setattr(
        name_offer.actions, "reconcile", lambda *args: ("committed", receipt)
    )
    assert name_offer.execute() is receipt
    assert not name_offer.seen


@pytest.mark.parametrize(
    "condition", ["revoked", "binding", "stale", "epoch", "error", "invalid"]
)
def test_resolved_add_fails_closed_without_wider_lookup(
    name_offer, monkeypatch, condition
):
    def denied(*args):
        raise graph.NativeGraphExplorerError("access_denied", "Denied", 403)

    def read(*args, **kwargs):
        if condition == "revoked":
            monkeypatch.setattr(graph, "_require_access", denied)
        elif condition == "binding":
            name_offer.current["binding_version"] += 1
        elif condition == "stale":
            raise KnowledgeStaleParentRevisionError(
                space_id="space:A",
                expected_parent_revision_id="rev:1",
                actual_head_revision_id="rev:2",
            )
        elif condition == "epoch":
            name_offer.result.head = SimpleNamespace(
                **dict(vars(name_offer.result.head), source_epoch=9)
            )
        elif condition == "invalid":
            name_offer.result.matched = 0
        else:
            raise TimeoutError
        return name_offer.result

    monkeypatch.setattr(admission, "read_visible_record_literal", read)
    with pytest.raises(graph.NativeGraphExplorerError) as error:
        name_offer.execute()
    assert error.value.code == {
        "revoked": "access_denied",
        "binding": "binding_changed",
        "stale": "stale_revision",
    }.get(condition, "native_graph_unavailable")
    assert "offer" not in name_offer.seen


@pytest.mark.parametrize("snapshot", [True, False])
def test_general_lookup_retained_for_snapshot_and_untyped_add(
    name_offer, monkeypatch, snapshot
):
    case = name_offer
    seen = []

    def current(*args, **kwargs):
        assert snapshot
        return None

    def candidates(world, principal, text):
        seen.append(text)
        return {
            "graph": {
                "nodes": [
                    {"kind": "person", "presentation": {"recorded_names": ["Straße"]}}
                ],
                "capabilities": {"create": True, "object_kinds": ["person"]},
                "completeness": {"status": "complete"},
            }
        }

    monkeypatch.setattr(admission, "read_record_head_if_active", current)
    monkeypatch.setattr(graph, "action_candidates", candidates)
    request = (
        case.command
        if snapshot
        else case.actions.AddRequest("Add Straße", "Straße", None)
    )
    assert "already exists" in case.execute(request)
    assert seen == ["Straße" if snapshot else "Add Straße"]
    assert "literal" not in case.seen and "offer" not in case.seen


@pytest.fixture
def action_lookup(create, monkeypatch):
    _, head, current, seen = create
    principal = graph.NativeGraphPrincipal("editor", "gm", "local_operator")
    repo = graph.native.GraphReadRepository("database")
    case = SimpleNamespace(
        change=None, seen=seen, head=head, message="Who knows Ada and Eve?"
    )

    def inspect(database, *, space_id, expected_revision_id, authorize):
        assert database == "database" and (space_id, expected_revision_id) == (
            "space:A",
            None,
        )
        assert authorize(None, space_id, None)
        seen.append("head")
        return SimpleNamespace(**vars(head)) if case.change != "inactive" else None

    def lookup(
        database,
        *,
        query,
        request,
        authorize,
        source_projection,
        detail_subjects,
        **kwargs,
    ):
        assert database == "database"
        assert query == admission.RecordMatchQuery(
            case.message,
            "dnd5e:name",
            "dnd5e:classification",
            "dnd5e:summary",
        )
        assert source_projection is admission.project_current_document_sources
        assert request == domain.build_dungeonbuddy_projection_request(
            domain.DungeonBuddyVNextProjectionInput(
                world_id="space:A",
                revision_id="rev:1",
                scope_mode="world",
                role="gm",
            ),
            graph_schema=head.graph_schema,
        )
        assert not authorize(None, None, request)
        assert not authorize(
            None, query, request.model_copy(update={"revision_id": "other"})
        )
        assert authorize(None, query, request)
        seen.append("matches")
        names = (("a", "Ada"), ("a", "ADA"), ("b", "The Ada"), ("c", "Eve"))
        assert detail_subjects(names) == {"a", "b"}
        result = SimpleNamespace(
            head=SimpleNamespace(**vars(head)),
            names=names,
            terms=(("a", "dnd5e:npc"), ("b", "dnd5e:location")),
            details=(("a", " a  pilot "), ("b", ' {"source": "private"}')),
        )
        if case.change == "withdrawn":
            result.names = ()
            result.terms = ()
            result.details = ()
        elif case.change == "stale":
            raise KnowledgeStaleParentRevisionError(
                space_id="space:A",
                expected_parent_revision_id="rev:1",
                actual_head_revision_id="rev:2",
            )
        elif case.change == "epoch":
            head.source_epoch += 1
        elif case.change == "revision":
            result.head.revision_id = "rev:2"
        elif case.change == "binding":
            current["binding_version"] += 1
        elif case.change == "error":
            raise ValueError("private")
        elif case.change == "access":

            def revoked(*args):
                raise graph.NativeGraphExplorerError("revoked", "Access denied", 403)

            monkeypatch.setattr(graph, "_require_access", revoked)
        elif case.change == "deactivate":
            case.change = "inactive"
        return result

    def forbidden(*args, **kwargs):
        pytest.fail("record lookup attempted a snapshot read")

    monkeypatch.setattr(graph.native, "read_repository", lambda: repo)
    monkeypatch.setattr(graph.native_graph_inspection, "_pinned", forbidden)
    monkeypatch.setattr(admission, "read_record_head_if_active", inspect)
    monkeypatch.setattr(admission, "read_visible_record_matches", lookup)
    case.read = lambda **kw: graph.action_candidates(
        "example", principal, "Who knows Ada and Eve?", **kw
    )
    return case


def test_action_candidates_use_scoped_matches_and_recheck_head(action_lookup):
    view = action_lookup.read()
    assert (view["native_world_id"], view["binding_version"]) == ("space:A", 7)
    assert view["graph"]["revision_id"] == "rev:1"
    assert view["graph"]["nodes"] == [
        dict(
            id="a",
            kind="person",
            presentation=dict(recorded_names=["ADA", "Ada"], detail="a pilot"),
        ),
        dict(id="b", kind="location", presentation=dict(recorded_names=["The Ada"])),
        dict(id="c", kind="object", presentation=dict(recorded_names=["Eve"])),
    ]
    assert action_lookup.seen.count("head") == 2
    assert action_lookup.seen.count("matches") == 1
    assert action_lookup.seen[-1] == "access"


@pytest.mark.parametrize(
    "change,code",
    [
        ("epoch", "stale_revision"),
        ("revision", "stale_revision"),
        ("stale", "stale_revision"),
        ("deactivate", "stale_revision"),
        ("binding", "binding_changed"),
        ("access", "revoked"),
        ("error", "native_graph_unavailable"),
    ],
)
def test_action_candidates_never_fall_back_or_disclose_stale_names(
    action_lookup, change, code
):
    action_lookup.change = change
    with pytest.raises(graph.NativeGraphExplorerError) as error:
        action_lookup.read()
    assert error.value.code == code
    if code == "stale_revision":
        assert error.value.status == 409
    assert "Ada" not in str(error.value) and "private" not in str(error.value)


def test_repeated_hint_rechecks_fixed_name_after_withdrawal(action_lookup):
    import asyncio

    from application_state.agent_conversation.connect_objective import (
        Continuation,
        Participant,
        PendingIdentity,
    )
    from apps.live_control_server.services import pi_graph_connect as actions

    pending = PendingIdentity(
        origin_turn=uuid4(),
        question_turn=uuid4(),
        native_world_id="space:A",
        binding_version=7,
        revision_id="rev:1",
        missing="target",
        fixed=Participant(object_id="a", name="Ada"),
        predicate="protects",
        alternatives=(),
        rejected=("old",),
    ).searched(uuid4(), "Westbridge", (), "rev:1")
    action_lookup.message = "Westbridge\nAda"

    def repeat(question):
        turn = uuid4()
        action = actions.GraphConnect(
            {},
            None,
            graph.NativeGraphExplorerOperationRequest(
                managed_world_id="example", operation_id=str(uuid4())
            ),
            graph.NativeGraphPrincipal("editor", "gm", "local_operator"),
            lambda: None,
            None,
            [],
        )
        action.command = actions.ConnectRequest(
            "Westbridge",
            pending=question,
            turn_id=turn,
            continuation=Continuation(
                question_turn=question.question_turn, turn_id=turn, change="search"
            ),
        )
        result = asyncio.run(action.invoke(action.bound_call()))
        assert action.query is None
        return action.question, result

    question, _ = repeat(pending)
    assert question.pending.no_match and "Ada" in question.text
    action_lookup.head.source_epoch += 1
    action_lookup.change = "withdrawn"
    question, (status, reply) = repeat(question.pending)
    assert status == "unbound" and question is None and "Ada" not in reply
    assert action_lookup.seen.count("matches") == 2
