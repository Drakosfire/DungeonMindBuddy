from types import SimpleNamespace as Row
from contextlib import nullcontext
from uuid import uuid4

import pytest
from fastapi import HTTPException
from application_state.player_sheets import Scope
from apps.live_control_server.routes import players
from apps.live_control_server.services import combat_inventory
from apps.live_control_server.services.player_inventory import (
    references,
    projection,
    service,
)
from tests.test_player_inventory import assertion, world
from fastapi import FastAPI
from fastapi.testclient import TestClient

scope = Scope(world_id="w", native_world_id="native")
sheet = Row(pc_id="pc", digest="abc", revision=2, sheet=Row(inventory=""))
key = "graph:i"


def correction(source, **changes):
    return service.Correction.model_validate(
        dict(
            pc_id="pc",
            native_world_id="native",
            binding_version=3,
            revision=2,
            campaign="a",
            graph_revision="revision",
            expected=0,
            operation_id=uuid4(),
            key=key,
            reference=dict(
                source=source, evidence=references.choices()[source]["evidence"]
            ),
            observation=dict(
                quantity=1, state="carried", session=6, note="Reviewed one copy"
            ),
        )
        | changes
    )


def test_frozen_choice_population_and_fail_closed():
    item = projection.project(world(), "pc", "a", 6, sheet, [])[0]
    assert len(references.choices()) == 258
    for source, choice in references.choices().items():
        c = correction(source)
        result = references.record(c, item, sheet)
        assert result["reference"]["evidence"] == choice["evidence"]
        assert c.observation.binding is None
        c.reference.evidence = "0" * 64
        with pytest.raises(HTTPException, match="reference changed"):
            references.record(c, item, sheet)
    assert (
        references.record(c.model_copy(update=dict(reference=None)), item, sheet) == {}
    )


def test_refuse_uncertain_custody_and_nonindividual():
    c = correction("magic_amulet_health")
    item = projection.project(world(), "pc", "a", 6, sheet, [])[0]
    for other in (
        item | dict(available=False),
        item | dict(source="sheet"),
        item | dict(source="gm"),
        item | dict(history=[]),
    ):
        with pytest.raises(HTTPException, match="held World"):
            references.record(c, other, sheet)
    for when in (None, 5, 7):
        rows = world() + [assertion("give", "next", "holds", "i", when, "a")]
        with pytest.raises(HTTPException, match="held World"):
            references.record(
                c, projection.project(rows, "pc", "a", None, sheet, [])[0], sheet
            )
    for count in [None, 2]:
        c.observation.quantity = count
        with pytest.raises(HTTPException, match="held World"):
            references.record(c, item, sheet)


def test_route_and_placement(monkeypatch):
    rows = world()
    decisions = []

    def save(*args, payload, revision, **kwargs):
        decisions.append(dict(**payload, sheet_revision=revision, version=1))

    monkeypatch.setattr(players, "authorized", lambda *_: nullcontext((None, scope, 3)))
    monkeypatch.setattr(service, "admitted", lambda *_: ("revision", rows, ["a"]))
    monkeypatch.setattr(service.db, "campaigns", lambda *_: set())
    monkeypatch.setattr(service.db, "history", lambda *_: decisions)
    monkeypatch.setattr(service.db, "append", save)
    monkeypatch.setattr(service.sheets, "history", lambda *_: [sheet])
    app = FastAPI()
    app.include_router(players.router)
    http = TestClient(app)
    path = "/api/live/worlds/w/players/inventory"
    options = http.get(path + "/references")
    assert options.status_code == 200, options.text
    assert options.headers["cache-control"] == "no-store"
    assert options.json() == references.choices()
    c = correction("magic_amulet_health")
    result = http.post(path, json=c.model_dump(mode="json"))
    assert result.status_code == 200, result.text
    assert http.post(path, json=c.model_dump(mode="json")).status_code == 409
    assert len(decisions) == 1

    def at(at, relation="end", s=sheet):
        p = Row(campaign="a", relation=relation, session=at, prior=None)
        items = combat_inventory.items_at(rows, "pc", p, (decisions, []), s)
        references.project(items, scope, 3, s)
        return items[0]

    assert "reference" not in at(5)
    assert at(6, "session")["reference_changed"]
    current = at(6)
    assert current["reference"]["title"] == "Amulet of Health"
    assert at(6, s=Row(**(vars(sheet) | dict(digest="changed"))))["reference_changed"]
    assert at(6, s=Row(**(vars(sheet) | dict(revision=3))))["reference_changed"]
    items = projection.project(rows, "pc", "a", None, sheet, decisions)
    references.project(items, scope, 3, sheet)
    assert current["reference"] == items[0]["reference"]
    other = projection.project(rows, "pc", "a", None, sheet, decisions)
    references.project(other, scope, 4, sheet)
    assert current["reference"]["instance"] != other[0]["reference"]["instance"]
    rows.append(assertion("pass", "next", "holds", "i", 8, "a"))
    assert at(8)["reference_changed"]
    assert at(8, "start") == current
    decisions[-1]["reference"]["evidence"] = "0" * 64
    assert at(6)["reference_changed"]


def test_recipient_matches_pinned_actor_and_edition(monkeypatch):
    from apps.live_control_server.services.player_inventory import recipient

    op = uuid4()
    source = "magic_staff_healing"
    evidence = references.choices()[source]["evidence"]
    saved = Row(
        pc_id="pc",
        revision=2,
        operation_id=op,
        digest="pin",
        sheet=Row(level=1, classes="Cleric 1", extraction="manual"),
    )
    monkeypatch.setattr(
        players, "authorized", lambda *_: nullcontext((Row(subject="owner"), scope, 3))
    )
    monkeypatch.setattr(
        players.store,
        "history",
        lambda *_: [Row(pc_id="pc", revision=3, operation_id=uuid4()), saved],
    )
    monkeypatch.setattr(recipient.progression, "_bonus", lambda *_: 2)
    calls = []

    def ask(data):
        q = data["recipient_requirements"]
        calls.append(q)
        return dict(
            actor=q["actor"],
            source=q["source"],
            evidence=evidence,
            decision="applies",
            matches=[dict(role="membership", value="cleric")],
            missing=[],
        )

    monkeypatch.setattr(recipient.attack_worker, "ask", ask)
    app = FastAPI()
    app.include_router(players.router)
    http = TestClient(app)
    params = dict(
        pc_id="pc",
        revision=2,
        operation_id=str(op),
        source=source,
        evidence=evidence,
        native_world_id="native",
        binding_version=3,
    )

    def read(**kw):
        return http.get(
            "/api/live/worlds/w/players/inventory/recipient", params=params | kw
        )

    r = read()
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    assert r.json() == dict(classes=["cleric"], missing=[])
    assert calls[0]["facts"] == [
        dict(role="membership", values=["cleric"], complete=False)
    ]
    for change in [
        dict(native_world_id="wrong"),
        dict(pc_id="other"),
        dict(binding_version=4),
        dict(revision=3),
        dict(operation_id=str(uuid4())),
        dict(source="bad"),
        dict(evidence="0" * 64),
    ]:
        assert read(**change).status_code == 409
    assert len(calls) == 1
    for bad in [
        dict(source="bad"),
        dict(actor="bad"),
        dict(evidence="bad"),
        dict(matches=[]),
        dict(matches=[dict(role="membership", value="druid")]),
        dict(decision="excluded"),
    ]:
        monkeypatch.setattr(
            recipient.attack_worker, "ask", lambda data: ask(data) | bad
        )
        assert read().status_code == 503


def test_recipient_accepted_rank_only(monkeypatch):
    from contracts.character_interpretation import Widget
    from apps.live_control_server.services.player_inventory import recipient

    stats = Row(level=1, classes="Cleric 1", extraction="widgets")
    saved = Row(pc_id="pc", revision=2, digest="pin", sheet=stats)
    field = Row(
        id="id",
        text=stats.classes,
        page=1,
        locator=Widget(field="CLASS  LEVEL", occurrence=1),
    )
    r = Row(
        interpretation=Row(entries=[], unresolved=[], review="accepted"),
        evidence=Row(spans=[field]),
    )
    pair = (Row(original=Row(reading=r)), r)

    def load(pin):
        assert pin.params() == ("w", "native", "pc", 2, "owner")
        return pair

    monkeypatch.setattr(recipient.character_storage, "load", load)
    monkeypatch.setattr(recipient.progression, "_bonus", lambda *_: 2)

    def ranks():
        return recipient._printed(scope, Row(subject="owner"), saved)

    assert ranks() == {"cleric": 1}
    field.text = "Wizard 1"
    assert ranks() == {}
    field.text = stats.classes
    r.interpretation.unresolved = [Row(reason="Conflicting evidence", refs=[field.id])]
    assert ranks() == {}
    r.interpretation.unresolved = []
    r.interpretation.review = "draft"
    assert ranks() == {}
    monkeypatch.setattr(recipient.character_storage, "load", lambda pin: None)
    assert ranks() == {}


def test_recipient_all_restricted_sources_with_worker():
    import os
    from apps.live_control_server.services.player_inventory import recipient

    if not os.getenv("BUDDY_ATTACK_WORKER"):
        pytest.skip("installed release")
    profiles = "barbarian bard cleric druid fighter monk paladin ranger rogue sorcerer warlock wizard".split()

    def compare(source, classes, level=1):
        saved = Row(
            pc_id="pc",
            revision=2,
            digest="pin",
            sheet=Row(classes=classes, level=level, extraction="manual"),
        )
        return recipient.compare(
            scope, None, saved, source, references.choices()[source]["evidence"]
        )

    sources = [
        s for s, c in references.choices().items() if c["requirement"] == "restricted"
    ]
    assert len(sources) == 21
    results = {
        s: [k for k in profiles if compare(s, k.title() + " 1")["classes"] == [k]]
        for s in sources
    }
    assert sum(map(len, results.values())) == 40
    assert sum(bool(v) for v in results.values()) == 13
    staff = "magic_staff_healing"
    assert results[staff] == ["bard", "cleric", "druid"]
    assert compare(staff, "Cleric 1 / Druid 1", 2)["classes"] == ["cleric", "druid"]
    assert not compare(staff, "Cleric 1", 2)["classes"]
    assert not compare(staff, "Cleric 1 / Scout 1", 2)["classes"]
    assert compare("magic_pearl_power", "Cleric 1")["missing"] == ["spell_source"]


def _begin(**changes):
    return dict(
        intent="begin",
        dead=False,
        no_replacement=True,
        rest=dict(
            start_points=1,
            minutes=60,
            contact=True,
            used_for_inspection=False,
            qualifying_activity=True,
            interruptions=[],
        )
        | changes,
    )


def _active(intent="observe"):
    return dict(
        intent=intent,
        dead=False,
        no_replacement=True,
        separation=dict(min_feet=100, continuous_minutes=1440),
    )


def test_capacity_rechecks_actor_and_time_without_writes(monkeypatch):
    import os
    from apps.live_control_server.services import attack_worker

    saved = Row(
        **(
            vars(sheet)
            | dict(
                operation_id=uuid4(),
                sheet=Row(
                    inventory="",
                    extraction="manual",
                    subclasses=None,
                    classes="Cleric 1",
                    level=1,
                ),
            )
        )
    )
    rows = world()
    item = projection.project(rows, "pc", "a", 6, saved, [])[0]
    c = correction("magic_amulet_health")
    reviews = [
        dict(
            key=key,
            version=1,
            name=item["name"],
            basis=item["basis"],
            sheet_revision=2,
            observation=c.observation.model_dump(mode="json"),
            **references.record(c, item, saved),
        )
    ]
    monkeypatch.setattr(players, "authorized", lambda *_: nullcontext((None, scope, 3)))
    monkeypatch.setattr(service, "admitted", lambda *_: ("revision", rows, ["a"]))
    monkeypatch.setattr(service.db, "campaigns", lambda *_: set())
    monkeypatch.setattr(service.db, "history", lambda *_: reviews)
    monkeypatch.setattr(
        service.db, "append", lambda *_a, **_kw: pytest.fail("unexpected write")
    )
    monkeypatch.setattr(service.sheets, "history", lambda *_: [saved])
    app = FastAPI()
    app.include_router(players.router)
    http = TestClient(app)
    url = "/api/live/worlds/w/players/inventory"
    params = dict(
        pc_id="pc",
        revision=2,
        binding_version=3,
        native_world_id="native",
        campaign="a",
        through=7,
    )

    def query(body, **changes):
        return http.post(url + "/capacity", params=params | changes, json=body)

    with monkeypatch.context() as patch:
        patch.setattr(
            attack_worker,
            "ask",
            lambda *_: pytest.fail("worker on preload or stale input"),
        )
        result = http.get(url, params=params)
        assert result.status_code == 200, result.text
        inv = result.json()
        token = inv["items"][0]["reference"]["instance"]
        ask = dict(view=inv["active_view"], instance=token, active=[], complete=True)
        assert query(ask, through=8).status_code == 409
        assert query(ask, through=5).status_code == 409
        assert query(ask, binding_version=4).status_code == 409
        assert query(ask | dict(active=[token, token])).status_code == 409
        assert query(ask | dict(active=["0" * 64])).status_code == 409
        assert query(ask | dict(source="fake")).status_code == 422
        assert query(ask | dict(complete=1)).status_code == 422
        assert (
            query({k: v for k, v in ask.items() if k != "complete"}).status_code == 422
        )
    with monkeypatch.context() as patch:
        patch.setattr(service.active_items.recipient, "_printed", lambda *_: {})
        assert query(ask).json() == dict(decision="unverified")
        patch.setattr(
            service.active_items.recipient, "_printed", lambda *_: {"cleric": 1}
        )
        patch.setattr(attack_worker, "ask", lambda *_: {"instance": "wrong"})
        assert query(ask).status_code == 503
    if os.environ.get("BUDDY_ATTACK_WORKER"):
        for obs, decision in [
            (ask, "available"),
            (ask | dict(complete=False), "unknown"),
            (ask | dict(active=[token]), "already_active"),
        ]:
            answer = query(obs)
            assert answer.status_code == 200, answer.text
            assert answer.headers["cache-control"] == "no-store"
            assert answer.json() == dict(
                decision=decision,
                total=3,
                occupied=len(obs["active"]),
                complete=obs["complete"],
            )
        for check, expected in [
            (_begin(), ("begin", "begin")),
            (_begin(minutes=59), ("blocked", "interval")),
            (_begin(contact=None), ("unknown", "begin")),
            (_begin(interruptions=["takes_damage"]), ("blocked", "interrupt")),
            (_begin() | {"no_replacement": None}, ("unknown", "replace")),
            (dict(intent="observe"), ("unknown", "terminate")),
            (dict(intent="observe", dead=True), ("end", "death")),
            (
                dict(
                    intent="observe",
                    separation=dict(min_feet=101, continuous_minutes=1440),
                ),
                ("end", "separation"),
            ),
            (_active(), ("retain", "terminate")),
            (_active("release"), ("unknown", "block")),
            (_active("release") | dict(blocked=True), ("blocked", "block")),
            (
                _active("release") | dict(blocked=False, rest=_begin()["rest"]),
                ("end", "release"),
            ),
        ]:
            body = ask | dict(
                check=check, active=[] if check["intent"] == "begin" else [token]
            )
            response = query(body)
            assert response.status_code == 200, response.text
            assert response.json()["check"] == dict(
                outcome=expected[0], reason=expected[1]
            )
            assert response.headers["cache-control"] == "no-store"
    with monkeypatch.context() as patch:
        patch.setattr(
            service.active_items.recipient, "_printed", lambda *_: {"cleric": 1}
        )
        patch.setattr(
            attack_worker, "ask", lambda *_: pytest.fail("invalid check reached worker")
        )
        for check in (
            _begin(minutes=True),
            _begin(minutes=-1),
            _begin(actor="x"),
            _begin(clock="x"),
            _begin(focus=[]),
            _begin(id="x"),
            _begin(interruptions=["made_up"]),
            _begin() | dict(no_replacement=1),
            _begin() | dict(replacements=[]),
            _active(),
            _active() | dict(rest={}),
        ):
            assert query(ask | dict(check=check)).status_code == 422, check
        assert query(ask | dict(check=_begin()), through=8).status_code == 409
    rows.append(assertion("pass", "next", "holds", "i", 7, "a"))
    assert query(ask).status_code == 409


def test_capacity_combat_uses_placed_review_and_invalidates_moved_turn(monkeypatch):
    from apps.live_control_server.services import attack_worker

    rows = world()
    saved = Row(
        **(
            vars(sheet)
            | dict(
                operation_id=uuid4(), sheet=Row(inventory="", level=1, subclasses=None)
            )
        )
    )
    prior = projection.project(rows, "pc", "a", 6, saved, [])[0]
    c = correction("magic_amulet_health")
    record = dict(
        key=key,
        version=1,
        name=prior["name"],
        basis=prior["basis"],
        sheet_revision=2,
        observation=c.observation.model_dump(mode="json"),
        **references.record(c, prior, saved),
    )
    pin = Row(
        native_world_id="native",
        pc_id="pc",
        revision=2,
        operation_id=saved.operation_id,
    )
    request = combat_inventory.Request(
        expected_revision=3, pc_id="pc", revision=2, operation_id=pin.operation_id
    )
    encounter = Row(
        encounter_id=uuid4(),
        world_id="w",
        revision=3,
        placement=Row(campaign="a", session=7, relation="end", prior=None),
        draft=Row(entities=[Row(player_sheet=pin)], round=1),
    )
    monkeypatch.setattr(combat_inventory, "sheet_facts", lambda *_: ("r", rows, ["a"]))
    monkeypatch.setattr(combat_inventory, "verify", lambda *_: None)
    monkeypatch.setattr(service.sheets, "history", lambda *_: [saved])
    monkeypatch.setattr(service.db, "history", lambda *_: [record])
    monkeypatch.setattr(
        service.active_items.recipient, "_printed", lambda *_: {"wizard": 1}
    )

    worker = attack_worker.ask

    def ask(data):
        q = data["instance_limits"]
        return dict(
            instance=q["instance"],
            recipient=dict(
                actor=q["actor"],
                source=q["source"],
                evidence=c.reference.evidence,
                decision="unrestricted",
            ),
            capacity=dict(
                decision="available",
                total=5,
                per_definition=2,
                rule="example",
                domain="fleet",
                via=None,
                occupied=0,
                copies=0,
                complete=True,
            ),
        )

    def read():
        return combat_inventory.read(scope, 3, None, encounter, request)

    initial = read()
    ref = initial["items"][0]["reference"]
    check = service.active_items.Observation(
        view=initial["active_view"], instance=ref["instance"], active=[], complete=True
    )
    request = request.model_copy(update={"item_check": check})
    monkeypatch.setattr(attack_worker, "ask", ask)
    assert read() == dict(decision="available", total=5, occupied=0, complete=True)
    verified = check.model_copy(
        update=dict(check=service.active_items.intervals.Check.model_validate(_begin()))
    )
    request = request.model_copy(update=dict(item_check=verified))

    import os

    if os.environ.get("BUDDY_ATTACK_WORKER"):
        monkeypatch.setattr(attack_worker, "ask", worker)
        assert read()["check"] == dict(outcome="begin", reason="begin")

    def reply(data, **changes):
        q = data["instance_lifecycle"]
        assert q["rest"]["clock"] == "short_rest"
        assert q["rest"]["actor"] == q["snapshot"]["actor"]
        assert q["rest"]["focus"] == [ref["instance"]]
        return (
            dict(
                snapshot=ask(dict(instance_limits=q["snapshot"])),
                decision="begin",
                reason="begin",
                interval=q["rest"]["id"],
                rule="magic_item_attune_rest",
            )
            | changes
        )

    monkeypatch.setattr(attack_worker, "ask", reply)
    assert read()["check"] == dict(outcome="begin", reason="begin")
    for field, value in (
        ("capacity", "unknown"),
        ("recipient", "excluded"),
        ("recipient", None),
    ):

        def inconsistent(data):
            result = reply(data)
            result["snapshot"][field]["decision"] = value
            return result

        monkeypatch.setattr(attack_worker, "ask", inconsistent)
        with pytest.raises(HTTPException) as invalid:
            read()
        assert invalid.value.status_code == 503

    for bad in (
        dict(
            decision="blocked", reason="interrupt", rule="glossary_short_rest_interrupt"
        ),
        dict(decision="blocked", reason="capacity", rule=None),
        dict(interval="stale"),
        dict(snapshot={}),
        dict(decision="end"),
        dict(rule="other"),
        dict(reason="release"),
        dict(decision=[]),
    ):
        monkeypatch.setattr(attack_worker, "ask", lambda data: reply(data, **bad))
        with pytest.raises(HTTPException) as invalid:
            read()
        assert invalid.value.status_code == 503
    active = verified.model_copy(
        update=dict(
            active=[ref["instance"]],
            check=service.active_items.intervals.Check.model_validate(_active()),
        )
    )
    request = request.model_copy(update=dict(item_check=active))

    def false_death(data):
        response = ask(dict(instance_limits=data["instance_lifecycle"]["snapshot"]))
        response["capacity"].update(decision="already_active", occupied=1, copies=1)
        return dict(
            snapshot=response,
            decision="end",
            reason="death",
            interval=None,
            rule="magic_item_attunement_ending_partial",
        )

    monkeypatch.setattr(attack_worker, "ask", false_death)
    with pytest.raises(HTTPException) as invalid:
        read()
    assert invalid.value.status_code == 503
    unlocked = _active("release") | dict(blocked=False)
    release = active.model_copy(
        update=dict(check=service.active_items.intervals.Check.model_validate(unlocked))
    )
    request = request.model_copy(update=dict(item_check=release))
    monkeypatch.setattr(
        attack_worker,
        "ask",
        lambda data: (
            false_death(data)
            | dict(decision="blocked", reason="block", rule="magic_item_curse_unattune")
        ),
    )
    with pytest.raises(HTTPException) as invalid:
        read()
    assert invalid.value.status_code == 503
    monkeypatch.setattr(
        attack_worker, "ask", lambda *_: pytest.fail("stale turn reached worker")
    )
    encounter.revision = 4
    request = request.model_copy(update={"expected_revision": 4})
    with pytest.raises(HTTPException) as exc:
        read()
    assert exc.value.status_code == 409


@pytest.mark.parametrize(
    "decision,active",
    [
        ("copy_limit", []),
        ("total_limit", []),
        ("available", ["b", "c"]),
    ],
)
def test_capacity_refuses_an_impossible_worker_reply(monkeypatch, decision, active):
    from apps.live_control_server.services import attack_worker

    check = service.active_items
    saved = Row(
        **(
            vars(sheet)
            | dict(operation_id=uuid4(), sheet=Row(level=1, subclasses=None))
        )
    )
    items = [
        dict(
            reference=dict(
                instance=k * 64,
                source=source,
                evidence="e" * 64,
                requirement="required",
            ),
            basis=k,
            reviews=[dict(version=1)],
        )
        for k, source in zip("abc", ("boat", "sloop", "sloop"))
    ]
    args = dict(
        scope=scope,
        version=3,
        principal=None,
        saved=saved,
        items=items,
        campaign="a",
        session=4,
        position=["sheet", "r"],
    )
    view = check.compare(**args)["active_view"]
    obs = check.Observation(
        view=view, instance="a" * 64, active=[k * 64 for k in active], complete=True
    )
    monkeypatch.setattr(check.recipient, "_printed", lambda *_: {"navigator": 1})

    def ask(payload):
        q = payload["instance_limits"]
        return dict(
            instance=q["instance"],
            recipient=dict(actor=q["actor"], source=q["source"], evidence="e" * 64),
            capacity=dict(
                decision=decision,
                total=5,
                per_definition=1,
                rule="example",
                domain="fleet",
                via=None,
                occupied=len(active),
                copies=0,
                complete=True,
            ),
        )

    monkeypatch.setattr(attack_worker, "ask", ask)
    with pytest.raises(HTTPException) as exc:
        check.compare(**args, observation=obs)
    assert exc.value.status_code == 503
