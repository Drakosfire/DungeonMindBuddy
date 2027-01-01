"""A disposable Old Bath House shaped encounter. No campaign data required."""

from contextlib import contextmanager
from types import SimpleNamespace as Row
from uuid import uuid4

import pytest

from application_state.combat_encounters.placement import Position
from apps.live_control_server.services import combat_inventory as port
from apps.live_control_server.services.player_inventory.display import _select as _record_select
from tests.test_combat_placement import BASE, WHEN, graph
from tests.test_player_inventory import assertion, linked
from tests.test_live_combat_encounters import client  # noqa: F401


@pytest.fixture
def bath():
    rows = graph() + [assertion("pc", "pc", "classification", "player_character")]
    for campaign in ("first", "second"):
        person = assertion(
            campaign, "recap", "classification", "character", 5, campaign
        )
        person.value.term = "dungeonbuddy:character"
        rows += [person, linked(campaign=campaign)]
    rows += [
        assertion("item", "i", "classification", "item", 5, "first"),
        assertion("name", "i", "name", "glowing mushrooms", 5, "first"),
        assertion("report", "recap", "possesses", "i", 5, "first"),
    ]
    choice = Position(**{**WHEN, "session": 32, "relation": "session", "event": None})
    p = port.combat_placement.resolve(
        choice, {**BASE, **port.combat_placement.catalog(rows)}
    )
    token = uuid4()
    sheet = Row(
        pc_id="pc",
        revision=2,
        operation_id=token,
        digest="sheet",
        sheet=Row(inventory="Dagger\nDagger"),
    )
    return p, rows, sheet


def test_continuity_is_explicit_and_limited(bath):
    p, rows, sheet = bath

    def at(**change):
        return port.items_at(rows, "pc", p.model_copy(update=change), ([], []))

    assert not at(prior=None)
    assert not at(prior=p.prior.model_copy(update={"through": 4}))
    (item,) = at()
    assert item["name"] == "glowing mushrooms" and item["state"] == "possessed"
    assert not item["light"] and item["history"][0]["session"] == 5
    rows.append(assertion("transfer", "x", "holds", "i", 33, "second"))
    assert at() == [item]
    rows.append(assertion("handoff", "x", "holds", "i", 32, "second"))
    assert at()[0]["uncertain"]
    assert at(relation="start") == [item]
    rows.append(linked(who="other", campaign="second"))
    assert not at()


def test_current_review_and_boundary_take_priority(bath):
    p, rows, sheet = bath
    decision = dict(
        key="graph:i",
        name="mushrooms",
        version=1,
        basis="old",
        observation=dict(session=32, state="consumed"),
    )

    def view(relation):
        return port.items_at(
            rows, "pc", p.model_copy(update={"relation": relation}), ([decision], [])
        )[0]

    assert view("session")["uncertain"]
    assert view("start")["state"] == "possessed"
    assert view("end")["stale"] and not view("end").get("continued_from")


def test_scoped_read_rechecks_the_played_encounter(client, monkeypatch, bath):
    from apps.live_control_server.routes import combat_encounters as route, players

    p, rows, sheet = bath
    scope = Row(world_id="elderwyld", native_world_id=BASE["native_world_id"])

    @contextmanager
    def owner(*args):
        yield None, scope, 3

    pin = Row(
        pc_id="pc",
        revision=2,
        operation_id=sheet.operation_id,
        native_world_id=scope.native_world_id,
    )
    draft = Row(
        title="Old Bath House",
        round=8,
        entities=[Row(player_sheet=pin)] + [Row(player_sheet=None) for _ in range(24)],
    )
    saved = Row(
        encounter_id=uuid4(),
        world_id="elderwyld",
        revision=289,
        draft=draft,
        placement=p,
    )
    monkeypatch.setattr(players, "authorized", owner)
    monkeypatch.setattr(
        route.combat_encounters, "get_world_combat_encounter", lambda **kw: saved
    )
    monkeypatch.setattr(port.service, "admitted", lambda *_: ("rev:2", rows, []))
    monkeypatch.setattr(port.service.sheets, "history", lambda *_: [sheet])
    monkeypatch.setattr(port.service.db, "history", lambda *_: [])
    http, _ = client
    url = (
        f"/api/live/combat/encounters/{saved.encounter_id}/inventory?world_id=elderwyld"
    )
    body = dict(
        expected_revision=289,
        pc_id="pc",
        revision=2,
        operation_id=str(sheet.operation_id),
    )

    def read(**change):
        return http.post(url, json={**body, **change})

    result = read()
    assert result.status_code == 200, result.text
    assert [item["name"] for item in result.json()["items"]] == [
        "Dagger",
        "Dagger",
        "glowing mushrooms",
    ]
    assert result.json()["session"] == 32 and not result.json()["can_review"]
    assert read(pc_id="other").status_code == 409
    assert read(operation_id=str(uuid4())).status_code == 409
    assert read(expected_revision=288).status_code == 409
    assert read(campaign="first").status_code == 422
    saved.placement = None
    assert read().status_code == 409
    saved.placement = p
    rows.pop(0)
    assert read().status_code == 409


@pytest.fixture
def hosted_inventory(bath, monkeypatch):
    from apps.live_control_server.services.hosted_native_graph_access import HostedOwnerGraphPrincipal
    from apps.live_control_server.services.player_inventory import display

    placement, rows, sheet = bath
    graph_api = display.graph
    scope = port.service.sheets.Scope(world_id="elderwyld", native_world_id=BASE["native_world_id"])
    principal = HostedOwnerGraphPrincipal("hosted_dms:one", "gm", "hosted_owner", "elderwyld", "one")
    state = Row(
        owner=principal, support="policy", calls=0, scope=scope, placement=placement, sheet=sheet,
        head=Row(graph_schema=graph_api.NATIVE_VNEXT_GRAPH_SCHEMA, source_epoch=4,
                 revision_id="r1", domain_contract_ref="domain", semantic_profile_ref="profile"),
        binding=dict(managed_world_id=scope.world_id, native_world_id=scope.native_world_id, binding_version=3),
    )
    monkeypatch.setattr(display, "_last", None)
    monkeypatch.setattr(display, "_loads", display.WeakValueDictionary())
    monkeypatch.setattr(graph_api, "_authorized_binding",
                        lambda *a, **kw: (state.binding, state.support))
    monkeypatch.setattr(graph_api.native, "read_repository", lambda: Row(record_database="records"))
    monkeypatch.setattr(graph_api.native, "allows_direct_record_metadata", lambda repo: True)
    monkeypatch.setattr(graph_api.native, "resolve_dungeonbuddy_descriptors", lambda **kw: None)

    def current(db, *, space_id, expected_revision_id, authorize):
        assert authorize(None, space_id, expected_revision_id)
        assert not authorize(None, "elsewhere", expected_revision_id)
        return state.head

    def listing(*args):
        state.calls += 1
        return state.head.revision_id, rows, ["first", "second"]

    monkeypatch.setattr(graph_api, "read_record_head_if_active", current)
    monkeypatch.setattr(port.service, "admitted", listing)
    monkeypatch.setattr(display, "_select", lambda *_: port.service.admitted(scope, 3, state.owner))
    state.read = lambda: port.sheet_facts(scope, 3, state.owner)
    return state


def test_sheet_reuse_tracks_authority_and_reprojects_custody(hosted_inventory):
    from dataclasses import replace
    from fastapi import HTTPException

    s = hosted_inventory
    rows = s.read()[1]
    assert s.read()[1] is rows and s.calls == 1
    for prior, count in [(s.placement.prior, 1), (None, 0)]:
        p = s.placement.model_copy(update={"prior": prior})
        result = port.items_at(rows, "pc", p, ([], []), s.sheet)
        assert sum(i["name"] == "glowing mushrooms" for i in result) == count
    for change in ({"source_epoch": 5}, {"revision_id": "r2"}, {"semantic_profile_ref": "updated"}):
        s.head = Row(**{**vars(s.head), **change})
        s.read()
    assert s.calls == 4
    s.owner = replace(s.owner, subject="hosted_dms:two", dms_subject="two")
    s.read()
    s.support = "revised"
    s.read()
    assert s.calls == 6
    s.support = None
    s.read()
    s.read()
    assert s.calls == 8
    s.binding["binding_version"] = 4
    with pytest.raises(HTTPException) as failure:
        s.read()
    assert failure.value.status_code == 409


def test_changed_policy_during_cold_read_cannot_seed_recovery(hosted_inventory, monkeypatch):
    from fastapi import HTTPException

    s = hosted_inventory
    load = port.service.admitted

    def changed(*args):
        result = load(*args)
        s.support = "changed"
        return result

    monkeypatch.setattr(port.service, "admitted", changed)
    with pytest.raises(HTTPException) as failure:
        s.read()
    assert failure.value.status_code == 409
    s.read()
    assert s.calls == 2


def test_dropped_response_reconnect_shares_one_slow_listing(hosted_inventory, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event, Lock
    from apps.live_control_server.services.player_inventory import display

    waiting = Event()

    class ObservedLock:
        def __init__(self):
            self.lock = Lock()

        def __enter__(self):
            if not self.lock.acquire(blocking=False):
                waiting.set()
                self.lock.acquire()

        def __exit__(self, *args):
            self.lock.release()

    monkeypatch.setattr(display, "Lock", ObservedLock)
    s = hosted_inventory
    load = port.service.admitted
    started, release = Event(), Event()

    def slow(*args):
        started.set()
        assert release.wait(5)
        return load(*args)

    monkeypatch.setattr(port.service, "admitted", slow)
    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(s.read)
        assert started.wait(5)
        second = executor.submit(s.read)
        try:
            assert waiting.wait(3), "the reconnect did not join the in-flight lookup"
        finally:
            release.set()
        assert first.result()[1] is second.result()[1]
    assert s.calls == 1


def test_warm_sheet_still_requires_world_access(hosted_inventory, monkeypatch):
    from fastapi import HTTPException
    from apps.live_control_server.services.player_inventory import display

    s = hosted_inventory
    s.read()

    def denied(*args, **kwargs):
        raise HTTPException(403)

    monkeypatch.setattr(display.graph, "_authorized_binding", denied)
    with pytest.raises(HTTPException) as failure:
        s.read()
    assert failure.value.status_code == 403 and s.calls == 1


def test_possessed_card_facts_continue_without_granting_sight(bath):
    from apps.live_control_server.services.player_inventory.projection import Observation

    position, rows, sheet = bath
    original = port.items_at(rows, "pc", position, ([], []))[0]
    note = Observation(
        session=5, state="possessed", note="Tingling when eaten.",
        light={"feet": 5, "band": "unknown", "exposure": "unknown"},
    )
    with pytest.raises(ValueError, match="Empty stack"):
        Observation(**{**note.model_dump(), "quantity": 0})
    review = dict(
        version=1, name=original["name"], key=original["key"],
        basis=original["basis"], observation=note.model_dump(),
    )
    items = port.items_at(rows, "pc", position, ([], [review]), sheet)
    item, = [entry for entry in items if entry["key"] == original["key"]]
    assert item["state"] == "possessed" and item["continued_from"] == "first"
    assert item["light"] is None and item["quantity"] is None
    assert item["reviews"][0]["observation"]["light"]["feet"] == 5
    assert item["history"] == original["history"]


def test_start_inventory_deducts_spent_stock(bath):
    position,rows,sheet=bath
    start=position.model_copy(update=dict(relation="start"))
    original=port.items_at(rows,"pc",start,([],[]))[0]
    review=dict(version=1,name=original["name"],key=original["key"],basis=original["basis"],
        observation=dict(session=5,state="carried",quantity=1,place="",light=None))
    debit=dict(version=1,key=original["key"],basis=original["basis"],observation=dict(session=32),
        stock_event=dict(origin=1,units=1))
    item=next(i for i in port.items_at(rows,"pc",start,([debit],[review]),sheet) if i["key"]==original["key"])
    assert item["quantity"]==0 and item["state"]=="consumed"


def test_scan_once_per_distinct_campaign_and_cutoff(bath):
    p, rows, sheet = bath

    class Measured(list):
        reads = 0

        def __iter__(self):
            self.reads += 1
            return super().__iter__()

    observed = Measured(rows)
    result, valid = port._placed(observed, "pc", p, ([], []), sheet, None)
    assert valid and any(i["name"] == "glowing mushrooms" for i in result)
    # One changes scan plus one each for current and continued campaign.
    assert observed.reads == 3


def test_record_sheet_selection_matches_complete_inventory(
    bath, hosted_inventory, monkeypatch
):
    from dataclasses import replace

    from fastapi import HTTPException

    from apps.live_control_server.services.player_inventory import display

    p, rows, sheet = bath
    rows.extend(
        [
            assertion("transfer", "rival", "holds", "i", 32, "second"),
            assertion("rival", "rival", "name", "Other", 32, "second"),
            assertion("scoped", "elsewhere", "name", "Unrelated", 4, "third"),
            assertion("conflict", "i", "classification", "location", 33, "second"),
        ]
    )
    state = hosted_inventory
    state.head.space_id = state.scope.native_world_id
    api = display.graph.native
    monkeypatch.setattr(
        api,
        "resolve_dungeonbuddy_descriptors",
        lambda **kw: (
            Row(admission_policy_id=display.DUNGEONBUDDY_POLICY_ID),
            "profile",
        ),
    )
    monkeypatch.setattr(api, "assertion_contract", lambda a: a)
    base = display._base(state.scope, 3, state.owner)
    event = port.combat_placement.resolve(
        Position(**WHEN), {**BASE, **port.combat_placement.catalog(rows)}
    )
    subjects = frozenset({p.location, event.event})
    selected_head = Row(**vars(state.head))

    def select(db, *, query, request, authorize, **kwargs):
        assert (
            request.space_id == state.scope.native_world_id
            and request.revision_id == "r1"
        )
        assert query.subjects == subjects and authorize(None, query, request)
        assert not authorize(None, replace(query, subjects=frozenset()), request)
        roots = [
            a
            for a in rows
            if a.predicate in query.predicates
            or (a.predicate == query.term_predicate and a.value.term in query.terms)
        ]
        endpoints = set(subjects)
        for a in roots:
            endpoints.add(a.subject_entity_id)
            if a.value.kind == "entity_ref":
                endpoints.add(a.value.entity_id)
        selected = [
            a
            for a in rows
            if a in roots
            or (a.subject_entity_id in endpoints and a.predicate in query.details)
        ]
        assert len(selected) < len(rows)
        assert query.scope_axis == "dungeonbuddy.scope:campaign"
        predicates = query.predicates | query.details | {query.term_predicate}
        scopes = {
            port.campaign_of(a)
            for a in rows
            if a.predicate in predicates and port.active(a) and port.campaign_of(a)
        }
        return Row(head=selected_head, assertions=selected, scopes=scopes)

    monkeypatch.setattr(display, "read_visible_record_facts", select)
    revision, chosen, scopes = _record_select(base, subjects)
    assert scopes == ("first", "second", "third")
    port.verify(p, state.scope, 3, revision, chosen)
    for at in (p, p.model_copy(update={"relation": "start"})):
        assert port.items_at(chosen, "pc", at, ([], []), sheet) == port.items_at(
            rows, "pc", at, ([], []), sheet
        )
    for campaign in ("", "first", "second"):
        assert port.project(chosen, "pc", campaign, None, sheet, []) == port.project(
            rows, "pc", campaign, None, sheet, []
        )
    port.verify(event, state.scope, 3, revision, chosen)
    witness = next(a for a in rows if a.assertion_id == event.witness)
    rows.append(witness.model_copy(update={"assertion_id": "duplicate"}))
    for ambiguous in (rows, _record_select(base, subjects)[1]):
        with pytest.raises(HTTPException) as failure:
            port.verify(event, state.scope, 3, revision, ambiguous)
        assert failure.value.status_code == 409
    selected_head.source_epoch += 1
    with pytest.raises(HTTPException) as failure:
        _record_select(base, subjects)
    assert failure.value.status_code == 409


def test_placement_requires_its_own_endpoint_details(hosted_inventory):
    s = hosted_inventory
    s.read()
    for choice in (s.placement, s.placement, None):
        port.sheet_facts(s.scope, 3, s.owner, choice)
    assert s.calls == 2
    port.sheet_facts(
        s.scope, 3, s.owner, s.placement.model_copy(update={"event": "another"})
    )
    assert s.calls == 3


def test_editor_catalog_matches_graph_and_rechecks_read(hosted_inventory, monkeypatch):
    from dataclasses import replace
    from fastapi import HTTPException
    from apps.live_control_server.services.player_inventory import display
    from apps.live_control_server.routes import players

    s = hosted_inventory
    g = display.graph
    s.head.space_id = s.scope.native_world_id
    profile = Row(
        predicates=[
            Row(term="dnd5e:name", allowed_value_kinds=("literal",)),
            Row(term="dnd5e:classification", allowed_value_kinds=("term_ref",)),
        ],
        classification_terms=["dnd5e:player_character"],
    )
    monkeypatch.setattr(
        g.native,
        "resolve_dungeonbuddy_descriptors",
        lambda **kwargs: (
            Row(admission_policy_id=display.DUNGEONBUDDY_POLICY_ID),
            profile,
        ),
    )
    monkeypatch.setattr(g.native, "assertion_contract", lambda row: row)
    rows = [
        assertion("p" + k, k, "classification", "player_character")
        for k in ("a", "b", "c", "d", "e")
    ]
    rows.extend(
        [
            assertion("n1", "a", "name", "Anne"),
            assertion("n2", "b", "name", "Anne"),
            assertion("n3", "c", "name", "Carol"),
            assertion("n4", "c", "name", "Cara"),
            assertion("n5", "d", "classification", "location"),
            assertion("n6", "f", "classification", "item"),
            assertion("n7", "f", "name", "Other"),
        ]
    )
    listing = Row(
        identity=Row(
            space_id=s.scope.native_world_id,
            revision_id="r1",
            graph_payload_sha256="a" * 64,
        ),
        completeness=Row(status="complete"),
        entities=[Row(entity_id=k) for k in "abcdef"],
    )
    expected = g._project_graph(
        s.binding, Row(**s.binding, revision_id="r1"), listing, rows, profile
    )
    monkeypatch.setattr(g, "graph", lambda *a, **kw: dict(**s.binding, graph=expected))
    reference = players.catalog(s.scope, 3, s.owner)
    assert reference["can_create"] and [
        n["id"] for n in reference["characters"]
    ] == list("abce")
    head = Row(**vars(s.head))

    def select(db, *, query, request, authorize, **kwargs):
        assert query.predicates == query.subjects == frozenset()
        assert query.terms == {"dnd5e:player_character"}
        assert query.details == {"dnd5e:name", "dnd5e:classification"}
        assert (
            request.space_id == s.scope.native_world_id and request.revision_id == "r1"
        )
        assert authorize(None, query, request)
        assert not authorize(None, replace(query, terms=frozenset()), request)
        return Row(
            head=head,
            assertions=[r for r in rows if r.subject_entity_id != "f"],
            scopes=(),
        )

    monkeypatch.setattr(display, "read_visible_record_facts", select)
    monkeypatch.setattr(
        g, "graph", lambda *a, **kw: pytest.fail("unexpected full graph")
    )
    assert players.catalog(s.scope, 3, s.owner, for_display=True) == reference
    assert display.editor_catalog(s.scope, 3, object()) is None
    s.support = None
    assert display.editor_catalog(s.scope, 3, s.owner) is None
    s.support = "policy"
    head.source_epoch += 1
    with pytest.raises(HTTPException) as stale:
        display.editor_catalog(s.scope, 3, s.owner)
    assert stale.value.status_code == 409
    assert stale.value.detail == "World changed. Reopen Players."
    head.source_epoch -= 1

    def changed(*args, **kwargs):
        s.support = "changed"
        return select(*args, **kwargs)

    monkeypatch.setattr(display, "read_visible_record_facts", changed)
    with pytest.raises(HTTPException) as stale:
        display.editor_catalog(s.scope, 3, s.owner)
    assert stale.value.status_code == 409


@pytest.mark.parametrize("created", [False, True])
def test_save_checks_only_current_pc_facts(hosted_inventory, monkeypatch, created):
    from contextlib import nullcontext
    from dataclasses import replace
    import json
    from fastapi import HTTPException
    from apps.live_control_server.routes import players
    from apps.live_control_server.services.player_inventory import display

    s = hosted_inventory
    g = display.graph
    s.head.space_id = s.scope.native_world_id
    monkeypatch.setattr(
        g.native,
        "resolve_dungeonbuddy_descriptors",
        lambda **kwargs: (
            Row(admission_policy_id=display.DUNGEONBUDDY_POLICY_ID),
            Row(),
        ),
    )
    monkeypatch.setattr(g.native, "assertion_contract", lambda row: row)
    monkeypatch.setattr(
        players, "authorized", lambda *_: nullcontext((s.owner, s.scope, 3))
    )
    monkeypatch.setattr(players, "validate_pdf", lambda *_: None)
    monkeypatch.setattr(players.store, "reserve", lambda *_: nullcontext())
    monkeypatch.setattr(players, "catalog", lambda *_: pytest.fail("full graph read"))
    monkeypatch.setattr(
        display, "editor_catalog", lambda *_: pytest.fail("used picker for write")
    )
    calls = []

    def create(*a):
        calls.append("created")
        return "pilot"

    monkeypatch.setattr(players, "create", create)
    monkeypatch.setattr(players, "check", lambda *_: calls.append("recheck"))
    monkeypatch.setattr(
        players.store, "append", lambda _, **kw: calls.append(kw["pc_id"])
    )
    data = dict(
        native_world_id=s.scope.native_world_id,
        binding_version=3,
        graph_revision="r1",
        operation_id=str(uuid4()),
        expected=0,
        pc_id=None if created else "pilot",
        sheet=dict(name="Pilot", extraction="manual", level=1),
        pdf="JVBERg==",
    )

    def save():
        players.save(None, s.scope.world_id, json.dumps(data).encode())

    rows = [assertion("p", "pilot", "classification", "player_character")]

    def select(db, *, query, request, authorize, **kwargs):
        calls.append("selected")
        assert not query.predicates and not query.terms
        assert query.details == {"dnd5e:classification"} and query.subjects == {"pilot"}
        assert (
            request.space_id == s.scope.native_world_id and request.revision_id == "r1"
        )
        assert authorize(None, query, request)
        assert not authorize(
            None, replace(query, subjects=frozenset({"elsewhere"})), request
        )
        return Row(head=Row(**vars(s.head)), assertions=list(rows), scopes=())

    monkeypatch.setattr(display, "read_visible_record_facts", select)
    save()
    assert calls == (["created"] if created else []) + ["selected", "recheck", "pilot"]
    calls.clear()
    rows.append(assertion("i", "pilot", "classification", "item"))
    with pytest.raises(HTTPException) as conflict:
        save()
    assert conflict.value.status_code == 409
    rows[:] = [assertion("o", "other", "classification", "player_character")]
    with pytest.raises(HTTPException) as missing:
        save()
    assert missing.value.status_code == 409 and "pilot" not in calls
    rows[:] = [assertion("p", "pilot", "classification", "player_character")]

    def changed(*a, **kw):
        result = select(*a, **kw)
        s.head.source_epoch += 1
        return result

    monkeypatch.setattr(display, "read_visible_record_facts", changed)
    with pytest.raises(HTTPException) as stale:
        save()
    assert stale.value.status_code == 409 and "pilot" not in calls

    def unavailable(*a, **kw):
        raise RuntimeError("private reader details")

    monkeypatch.setattr(display, "read_visible_record_facts", unavailable)
    with pytest.raises(HTTPException) as outage:
        save()
    assert outage.value.status_code == 503
    assert "private" not in outage.value.detail and "pilot" not in calls

    def revoked(*a, **kw):
        result = select(*a, **kw)

        def deny(*a, **kw):
            raise g.NativeGraphExplorerError("graph_gm_required", "Revoked", 403)

        monkeypatch.setattr(g, "_authorized_binding", deny)
        return result

    monkeypatch.setattr(display, "read_visible_record_facts", revoked)
    with pytest.raises(g.NativeGraphExplorerError) as denied:
        save()
    assert denied.value.status == 403 and "pilot" not in calls


def test_current_character_agrees_with_projected_catalog(hosted_inventory, monkeypatch):
    from apps.live_control_server.services.player_inventory import display
    from apps.live_control_server.routes import players

    s = hosted_inventory
    g = display.graph
    s.head.space_id = s.scope.native_world_id
    profile = Row(
        predicates=[
            Row(term="dnd5e:name", allowed_value_kinds=("literal",)),
            Row(term="dnd5e:classification", allowed_value_kinds=("term_ref",)),
        ],
        classification_terms=["dnd5e:player_character"],
    )
    monkeypatch.setattr(
        g.native,
        "resolve_dungeonbuddy_descriptors",
        lambda **kwargs: (
            Row(admission_policy_id=display.DUNGEONBUDDY_POLICY_ID),
            profile,
        ),
    )
    monkeypatch.setattr(g.native, "assertion_contract", lambda row: row)
    rows = [
        assertion("pc1", "a", "classification", "player_character"),
        assertion("pc2", "a", "classification", "player_character"),
        assertion("pc3", "b", "classification", "player_character"),
        assertion("item", "b", "classification", "item"),
        assertion("name", "c", "name", "Pilot"),
    ]
    rows.extend(
        assertion(str(i), str(i), "classification", "item") for i in range(1000)
    )
    by_id = {}
    for row in rows:
        by_id.setdefault(row.subject_entity_id, []).append(row)
    listing = Row(
        identity=Row(
            space_id=s.scope.native_world_id,
            revision_id="r1",
            graph_payload_sha256="a" * 64,
        ),
        completeness=Row(status="complete"),
        entities=[Row(entity_id=k) for k in by_id],
    )

    def full(*a, **kw):
        return dict(
            **s.binding,
            graph=g._project_graph(
                s.binding, Row(**s.binding, revision_id="r1"), listing, rows, profile
            ),
        )

    monkeypatch.setattr(g, "graph", full)

    def previous(k):
        return any(
            p["id"] == k for p in players.catalog(s.scope, 3, s.owner)["characters"]
        )

    counts = []

    def select(db, *, query, **kw):
        (key,) = query.subjects
        selected = [r for r in by_id.get(key, []) if r.predicate in query.details]
        counts.append(len(selected))
        return Row(head=s.head, assertions=selected, scopes=())

    monkeypatch.setattr(display, "read_visible_record_facts", select)

    def narrowed(k):
        return players.current_character(s.scope, 3, s.owner, k)

    for k in ("a", "b", "c", "0", "absent"):
        assert narrowed(k) == previous(k) == (k == "a")
    assert counts == [2, 2, 0, 1, 0]
    s.support = None
    assert narrowed("a") and not narrowed("b") and len(counts) == 5


def test_placement_reads_fresh_complete_candidate_facts(hosted_inventory, monkeypatch):
    from fastapi import HTTPException
    from apps.live_control_server.services.player_inventory import display

    placement = port.combat_placement
    state = hosted_inventory
    rows = graph() + [
        assertion("other", "stranger", "name", "Unrelated", scope="second"),
        assertion("global", "location", "name", "World label", scope=""),
    ]
    visits = []

    def select(base, query, *, stale):
        assert base[0].revision == "r1"
        assert query.term_predicate == "dnd5e:classification"
        assert not query.predicates and not query.subjects
        subjects = {
            row.subject_entity_id for row in rows
            if row.predicate == query.term_predicate and row.value.term in query.terms
        }
        assert "stranger" not in subjects
        visits.append(subjects)
        selected = tuple(
            row for row in rows
            if row.subject_entity_id in subjects and row.predicate in query.details
        )
        return "profile", selected, ()

    monkeypatch.setattr(display, "_read_facts", select)

    def options():
        return placement.options(state.scope, 3, state.owner)

    current = options()
    assert current == {**BASE, "graph_revision": "r1", **placement.catalog(rows)}
    assert state.calls == 0
    review = Position(**{**WHEN, "graph_revision": "r1"})
    placed = placement.resolve(review, current)
    old = placed.model_copy(update={"binding_version": 2})
    with pytest.raises(HTTPException) as changed:
        placement.resolve(old, current, reread=True)
    assert changed.value.status_code == 409
    assert "Event and fictional time" in changed.value.detail

    witness = next(r for r in rows if r.assertion_id == "edge")
    rows.extend([
        witness.model_copy(update={"assertion_id": "competing"}),
        assertion("second-kind", "location", "classification", "item", scope="second"),
    ])
    changed = options()
    assert len(visits) == 2 and not state.calls
    assert changed == {**BASE, "graph_revision": "r1", **placement.catalog(rows)}
    assert not changed["events"] and not changed["locations"]
    with pytest.raises(HTTPException):
        placement.resolve(review, changed)

    def revoke(*args, **kwargs):
        state.binding["binding_version"] += 1
        return "profile", (), ()

    monkeypatch.setattr(display, "_read_facts", revoke)
    with pytest.raises(HTTPException) as stale:
        options()
    assert stale.value.status_code == 409 and not state.calls


def test_placement_submission_stops_on_failed_selection(hosted_inventory, monkeypatch):
    from fastapi import HTTPException
    from apps.live_control_server.routes import combat_encounters as route, players
    from apps.live_control_server.services.player_inventory import display

    state = hosted_inventory

    @contextmanager
    def authorized(*args):
        yield state.owner, state.scope, 3

    def unavailable(*args, **kwargs):
        raise ValueError("projection failed")

    def unexpected_write(**kwargs):
        pytest.fail("placement write after selection failure")

    monkeypatch.setattr(route, "require_combat_encounter_access", lambda *_: None)
    monkeypatch.setattr(route, "_verified_world", lambda world: world)
    monkeypatch.setattr(players, "authorized", authorized)
    monkeypatch.setattr(display, "_read_facts", unavailable)
    monkeypatch.setattr(route.encounter_state, "assign_placement", unexpected_write)
    with pytest.raises(HTTPException) as error:
        route.assign_position(
            uuid4(), route.Assign(expected_revision=1, position=WHEN),
            None, state.scope.world_id,
        )
    assert error.value.status_code == 503
    assert state.calls == 0
