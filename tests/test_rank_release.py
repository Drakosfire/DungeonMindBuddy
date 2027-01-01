"""The reviewed progression graph and worker are an inseparable release."""

import os
from datetime import datetime, timezone
from hashlib import sha256
from uuid import uuid4

import pytest

from application_state.errors import ApplicationStateConflictError
from application_state.player_sheets import Sheet, Snapshot
from apps.live_control_server.services import attack_worker, progression


def test_reviewed_progression():
    artifact = (attack_worker.BUNDLE / "progression.json").read_bytes()
    assert (
        sha256(artifact).hexdigest()
        == "8b38556ef0b39b51baad100d73debb2b3ce9ff90009ee76b731c825bfedb680d"
    )


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_separate_class_and_total_ranks():
    row = attack_worker.ask(
        {"rank_lookup": {"ranks": [["bard", 4], ["fighter", 2]], "total": 6}}
    )
    assert row["bonus"] == 3 and row["threshold"] == 14000
    assert row["tracks"]["bard"]["Spell Slots Level 3"] is None
    assert row["tracks"]["fighter"]["Second Wind"] == "2"
    assert attack_worker.ask(
        {"rank_lookup": {"ranks": [["bard", 4], ["fighter", 2]], "total": 5}}
    ) == {"status": "invalid"}


def snapshot(classes="Bard 4 / Fighter 2", level=6, proficiency=2):
    return Snapshot(
        pc_id="local",
        revision=1,
        operation_id=uuid4(),
        digest="d" * 64,
        sheet=Sheet(
            name="Test",
            level=level,
            classes=classes,
            proficiency=proficiency,
            extraction="manual",
        ),
        created_at=datetime.now(timezone.utc),
    )


@pytest.fixture(autouse=True)
def release():
    progression._limits.cache_clear()
    progression._domains.cache_clear()
    progression._milestones.cache_clear()
    progression._bonus.cache_clear()
    progression._windows.cache_clear()
    progression._selection.cache_clear()
    progression._capacity.cache_clear()
    yield
    progression._limits.cache_clear()
    progression._domains.cache_clear()
    progression._windows.cache_clear()
    progression._milestones.cache_clear()
    progression._bonus.cache_clear()
    progression._capacity.cache_clear()
    progression._selection.cache_clear()


def test_project_only_public_bonus_and_preserve_each_source(monkeypatch):
    seen = []

    def lookup(data):
        if "training" in data["rank_lookup"]:
            return None
        seen.append(data)
        if data["rank_lookup"].get("pools"):
            return {"shared": None, "independent": {}}
        return {"total": 6, "bonus": 3, "tracks": {"bard": {}}}

    monkeypatch.setattr(attack_worker, "ask", lookup)
    sources = [snapshot(), snapshot("Fighter 2 + Bard 4", proficiency=None)]
    copies = [r.model_dump(mode="json") for r in sources]
    for view, source in zip(
        progression.compare_progression(sources), copies, strict=True
    ):
        assert view.pop("progression") == {"total": 6, "bonus": 3}
        assert view == source
    assert len(seen) == 6
    assert (
        seen[1]["rank_lookup"]["branches"] == seen[4]["rank_lookup"]["branches"] == []
    )
    assert seen[2]["rank_lookup"]["pools"] is True
    assert seen[0] == {
        "rank_lookup": {"ranks": (("bard", 4), ("fighter", 2)), "total": 6}
    }
    assert copies == [r.model_dump(mode="json") for r in sources]


def test_incomplete_never_looks_up(monkeypatch):
    monkeypatch.setattr(attack_worker, "ask", lambda _: pytest.fail("invalid input"))
    sources = [
        snapshot(level=None),
        snapshot(level=4),
        snapshot("Bard 3 / Bard 3"),
        snapshot("Bard"),
    ]
    assert progression.compare_progression(sources) == [
        r.model_dump(mode="json") for r in sources
    ]


@pytest.mark.parametrize(
    "bad",
    [
        {"status": "invalid"},
        None,
        {"total": 6, "bonus": True},
        {"total": 4, "bonus": 2},
    ],
)
def test_invalid_is_absent_and_not_cached(monkeypatch, bad):
    answers = iter([bad, {"total": 6, "bonus": 3}, *[{"status": "invalid"}] * 4])
    monkeypatch.setattr(attack_worker, "ask", lambda _: next(answers))
    first, second = progression.compare_progression([snapshot(), snapshot()])
    assert "progression" not in first
    assert second["progression"]["bonus"] == 3


def test_failure_leaves_roster_available_and_retries_on_next_read(monkeypatch):
    attempts = []

    def lookup(_):
        attempts.append(1)
        if len(attempts) == 1:
            raise ApplicationStateConflictError("unavailable")
        return {"total": 6, "bonus": 3}

    monkeypatch.setattr(attack_worker, "ask", lookup)
    sources = [snapshot(), snapshot("Fighter 6")]
    assert progression.compare_progression(sources) == [
        r.model_dump(mode="json") for r in sources
    ]
    assert progression.compare_progression(sources[:1])[0]["progression"]["bonus"] == 3


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_worker_comparison():
    a, b, c = progression.compare_progression(
        [snapshot(), snapshot("Other 6"), snapshot("Wizard 20", 20)]
    )
    assert a["progression"].pop("growth") == dict(
        pools={"8": 4, "10": 2}, base=None, hold="initial_source"
    )
    assert c["progression"].pop("growth") == dict(
        pools={"6": 20}, base=None, hold="score"
    )
    assert set(a["progression"].pop("milestones")) == {"bard", "fighter"}
    assert set(c["progression"].pop("milestones")) == {"wizard"}
    assert set(a["progression"].pop("selection")) == {"bard"}
    assert a["progression"].pop("capacity")["shared"]["counts"][:3] == [4, 3, None]
    assert a["progression"].pop("training") == {"hold": "initial_source"}
    training = c["progression"].pop("training")["values"]
    assert all(item["value"] is None for item in training.values())
    assert {k for k, item in training.items() if item["sources"]} == {"int", "wis"}
    assert a["progression"].pop("equipment_training") == dict(
        groups=[], pending=[], missing_first=True
    )
    equipment = c["progression"].pop("equipment_training")
    assert sum(len(g["items"]) for g in equipment["groups"]) == 14
    assert a["progression"].pop("equipment_choices")[0]["limit"] == 3
    assert a["progression"] == {"total": 6, "bonus": 3}
    assert "progression" not in b
    assert set(c["progression"].pop("selection")) == {"wizard"}
    assert c["progression"].pop("capacity")["shared"]["rank"] == 20
    assert c["progression"] == {"total": 20, "bonus": 6}


@pytest.mark.parametrize(
    "pc,view", [(None, None), (None, "sheets"), ("local", "sheets")]
)
def test_roster_rechecks_access_and_binding_after_comparison(monkeypatch, pc, view):
    from fastapi import HTTPException, Response
    from apps.live_control_server.routes import players

    calls = []
    bindings = iter([1, 1, 1, 2])

    def binding(world):
        return {"native_world_id": "sample", "binding_version": next(bindings)}

    def saved(scope, requested):
        assert requested == pc and (scope.world_id, scope.native_world_id) == (
            "test",
            "sample",
        )
        return [snapshot()]

    monkeypatch.setattr(
        players, "require_build_pdf_access", lambda req, w: calls.append(w)
    )
    monkeypatch.setattr(players.graph, "_resolve_binding", binding)
    monkeypatch.setattr(players.store, "history", saved)
    monkeypatch.setattr(players, "catalog", lambda *_: {})
    monkeypatch.setattr(attack_worker, "ask", lambda _: {"total": 6, "bonus": 3})
    response = Response()
    read = players.roster(None, response, "test", pc, view)
    assert response.headers["Cache-Control"] == "no-store"
    assert read["sheets"][0]["progression"] == {"total": 6, "bonus": 3}
    with pytest.raises(HTTPException) as denied:
        players.roster(None, Response(), "test", pc, view)
    assert denied.value.status_code == 409
    assert calls == ["test"] * 4


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_entry_is_revision_local_and_requires_every_held_group():
    records = [snapshot() for _ in range(3)]
    for i, (r, cha) in enumerate(zip(records, [12, None, 13], strict=True)):
        r.revision = i + 1
        r.sheet.abilities = dict(str=8, dex=13, cha=cha, wis=13)
    original = [r.model_dump(mode="json") for r in records]
    rows = progression.compare_progression(records)
    for row, expected in zip(rows, [False, None, True], strict=True):
        entry = row["progression"]["entry"]
        assert entry["checks"]["fighter"]["met"] is True
        assert entry["checks"]["monk"]["met"] is True
        assert entry["checks"]["bard"]["met"] is expected
        assert entry["candidates"]["monk"] is expected
        assert set(entry["candidates"]) == set(entry["checks"]) - {"bard", "fighter"}
    assert original == [r.model_dump(mode="json") for r in records]
    capped = snapshot("Wizard 20", 20)
    capped.sheet.abilities = {"int": 18}
    assert "entry" not in progression.compare_progression([capped])[0]["progression"]


def test_bad_entry_preserves_bonus(monkeypatch):
    item = snapshot()
    item.sheet.abilities = {"dex": 14}

    def ask(payload):
        if "scores" not in payload["rank_lookup"]:
            return {"bonus": 3, "total": 6}
        return {
            "minimum": 13,
            "checks": {},
            "candidates": {"extra": True},
            "at_cap": False,
        }

    monkeypatch.setattr(attack_worker, "ask", ask)
    assert progression.compare_progression([item])[0]["progression"] == dict(
        total=6, bonus=3
    )

    def down(_):
        raise ApplicationStateConflictError("test")

    monkeypatch.setattr(attack_worker, "ask", down)
    assert progression.compare_progression([item])[0]["progression"] == dict(
        total=6, bonus=3
    )


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_slot_projections_are_capacities_only():
    rows = progression.compare_progression(
        [
            snapshot("Sorcerer 3 / Ranger 4", 7),
            snapshot("Ranger 3 / Paladin 1 / Warlock 2"),
            snapshot("Fighter 6"),
        ]
    )
    assert rows[0]["progression"]["capacity"] == dict(
        independent={},
        shared=dict(
            rank=5, owners=["ranger", "sorcerer"], counts=[4, 3, 2] + [None] * 6
        ),
    )
    assert rows[1]["progression"]["capacity"] == dict(
        independent={"warlock": [1, 2]},
        shared=dict(owners=["paladin", "ranger"], held=True),
    )
    assert "capacity" not in rows[2]["progression"]


@pytest.mark.parametrize(
    "bad",
    [
        {"shared": None, "independent": {"bard": [1]}},
        {"shared": None, "independent": {"other": [1, 2]}},
        {
            "shared": {"rank": 1, "owners": ["bard"], "counts": [True]},
            "independent": {},
        },
        {"shared": {"owners": ["bard", "fighter"], "held": False}, "independent": {}},
    ],
)
def test_slot_refusal_retries_without_losing_other_fields(monkeypatch, bad):
    ok = {
        "shared": {"rank": 4, "owners": ["bard"], "counts": [4, 3]},
        "independent": {},
    }
    responses = iter(
        [{"total": 6, "bonus": 3}, None, bad, None, ok, {"status": "invalid"}]
    )
    monkeypatch.setattr(
        attack_worker,
        "ask",
        lambda payload: (
            None
            if {"training", "growth"} & payload["rank_lookup"].keys()
            else next(responses)
        ),
    )
    first, second = progression.compare_progression([snapshot(), snapshot()])
    assert first["progression"] == dict(total=6, bonus=3)
    assert second["progression"]["capacity"] == ok


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_choices_are_source_local_and_never_saved():
    records = [
        snapshot("Ranger 4 / Sorcerer 3", 7),
        snapshot("Wizard 1", 1),
        snapshot("Warlock 1", 1),
    ]
    first, second, third = progression.compare_progression(records)
    assert first["progression"]["capacity"]["shared"]["counts"][:3] == [4, 3, 2]
    rows = first["progression"]["selection"]
    assert (rows["ranger"]["ceiling"], rows["sorcerer"]["ceiling"]) == (1, 2)

    def names(group, state):
        return {n for o in group["options"] if o["state"] == state for n in o["names"]}

    assert "Fireball" in names(rows["sorcerer"], "higher")
    assert "Mind Spike" in names(rows["sorcerer"], "missing_row")
    wizard = second["progression"]["selection"]["wizard"]
    assert wizard["prepared"] == 4 and wizard["cantrips"] == 3
    assert "Sleep" in names(wizard, "collection")
    assert "Sleep" not in names(wizard, "ordinary")
    assert "Flaming Sphere" in names(wizard, "conflicting_classification")
    assert third["progression"]["selection"]["warlock"]["ceiling"] == 1
    assert all("progression" not in r.model_dump() for r in records)


@pytest.mark.parametrize("omit", [True, False])
def test_malformed_choices_preserve_capacity_and_retry(monkeypatch, omit):
    calls = []

    def lookup(data):
        if "selection" in data["rank_lookup"]:
            calls.append(data)
            if omit and len(calls) == 1:
                return {"otherwise": "outside", "sources": {}}
            state = "available" if len(calls) == 1 else "collection"
            return {
                "otherwise": "outside",
                "sources": {
                    "bard": {
                        "prepared": 2,
                        "cantrips": 0,
                        "ceiling": 2,
                        "options": {"x": ["A", 1, state]},
                    }
                },
            }
        if "pools" in data["rank_lookup"]:
            return {
                "shared": {"rank": 4, "owners": ["bard"], "counts": [4, 3]},
                "independent": {},
            }
        return {"total": 6, "bonus": 3}

    monkeypatch.setattr(attack_worker, "ask", lookup)
    a, b, c = progression.compare_progression([snapshot(), snapshot(), snapshot()])
    assert a["progression"]["capacity"] and "selection" not in a["progression"]
    assert b["progression"]["selection"] == c["progression"]["selection"]
    assert len(calls) == 2 and set(calls[0]["rank_lookup"]) == {
        "selection",
        "ranks",
        "total",
    }


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_change_windows_follow_exact_sources():
    handle = snapshot("Ranger 2 / Sorcerer 2 / Wizard 2", 6)
    view = progression.compare_progression([handle])[0]
    changes = {
        owner: group["change"]
        for owner, group in view["progression"]["selection"].items()
    }
    assert changes == {
        "ranger": {"event": "refresh", "limit": "one"},
        "sorcerer": {"event": "advance", "limit": "one"},
        "wizard": {"event": "refresh", "limit": "all"},
    }
    changes["wizard"]["event"] = "altered"
    assert (
        progression.compare_progression([handle])[0]["progression"]["selection"][
            "wizard"
        ]["change"]["event"]
        == "refresh"
    )
    assert "progression" not in handle.model_dump()


@pytest.mark.parametrize(
    "bad",
    [
        {},
        {"other": {"event": "refresh", "limit": "one"}},
        {"bard": {"event": "unknown", "limit": "all"}},
        {"bard": {"event": "advance", "limit": False}},
    ],
)
def test_window_failure_keeps_choices_and_retries(monkeypatch, bad):
    good = {"bard": {"event": "advance", "limit": "one"}}
    answers = iter([bad, good])

    def lookup(data):
        query = data["rank_lookup"]
        if "windows" in query:
            assert query == dict(
                ranks=(("bard", 4), ("fighter", 2)), total=6, windows=True
            )
            return next(answers)
        if "selection" in query:
            return dict(
                otherwise="outside",
                sources=dict(
                    bard=dict(
                        prepared=4,
                        cantrips=2,
                        ceiling=2,
                        options={"x": ["Example", 1, "ordinary"]},
                    )
                ),
            )
        if "pools" in query:
            return dict(
                shared=dict(rank=4, owners=["bard"], counts=[4, 3]), independent={}
            )
        return dict(total=6, bonus=3)

    monkeypatch.setattr(attack_worker, "ask", lookup)
    a, b, c = [
        x["progression"]["selection"]["bard"]
        for x in progression.compare_progression([snapshot() for _ in range(3)])
    ]
    assert "change" not in a and a["options"] == b["options"]
    assert b["change"] == good["bard"] == c["change"]


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_milestones_from_worker_never_guess_branch():
    sources = [
        snapshot("Fighter 17 / Wizard 2", 19),
        snapshot("Fighter 17 / Wizard 2", 19),
    ]
    first, second = progression.compare_progression(sources)
    a, b = [r["progression"]["milestones"] for r in (first, second)]
    assert a["fighter"]["pending"] and not b["wizard"]["pending"]
    entries = a["fighter"]["entries"]
    assert [
        (e["level"], e["repeat"]) for e in entries if e["title"] == "Action Surge"
    ] == [(2, False), (17, True)]
    assert "Improved Critical" not in [e["title"] for e in entries]
    entries.clear()
    assert b["fighter"]["entries"]
    assert "progression" not in sources[0].model_dump()


@pytest.mark.parametrize(
    "fault",
    [
        "wrong_source",
        "future",
        "selected",
        "wrong_owner",
        "unknown",
        "repeat",
        "bool",
        "pending",
    ],
)
def test_milestones_fail_locally_and_retry(monkeypatch, fault):
    calls = []

    def ask(data):
        query = data["rank_lookup"]
        if "branches" not in query:
            return (
                {"shared": None, "independent": {}}
                if "pools" in query
                else dict(total=6, bonus=3)
            )
        calls.append(query)
        assert query == dict(total=6, ranks=(("fighter", 6),), branches=[])
        item = dict(
            rank=1, index=0, anchor="a", owner="fighter", title="Example", repeat=False
        )
        row = dict(at=3, selected=None, pending=True, occurrences=[item])
        if len(calls) == 1:
            if fault == "wrong_source":
                return dict(other=row)
            if fault == "future":
                item["rank"] = 7
            if fault == "selected":
                row["selected"] = "x"
            if fault == "wrong_owner":
                item["owner"] = "x"
            if fault == "unknown":
                row["extra"] = True
            if fault == "repeat":
                item["repeat"] = True
            if fault == "bool":
                item["rank"] = True
            if fault == "pending":
                row["pending"] = False
        return dict(fighter=row)

    monkeypatch.setattr(attack_worker, "ask", ask)
    first, second, third = progression.compare_progression(
        [snapshot("Fighter 6") for _ in range(3)]
    )
    assert first["progression"] == dict(total=6, bonus=3)
    assert second["progression"]["milestones"] == third["progression"]["milestones"]
    assert len(calls) == 2


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_growth_has_no_assumed_order_history_or_balance():
    sources = [
        snapshot("Sorcerer 6"),
        snapshot("Sorcerer 6"),
        snapshot("Fighter 1 / Wizard 5"),
        snapshot("Wizard 5 / Fighter 1"),
        snapshot("Wizard 6"),
    ]
    for i, r in enumerate(sources):
        r.sheet.abilities = {"con": [16, 14, 14, 14, 1][i]}
    copies = [r.model_dump(mode="json") for r in sources]
    views = progression.compare_progression(sources)
    a, b, c, d, e = [v.pop("progression")["growth"] for v in views]
    assert views == copies
    assert a == dict(pools={"6": 6}, base=44)
    assert b == dict(pools={"6": 6}, base=38)
    assert c == d == dict(pools={"10": 1, "6": 5}, base=None, hold="initial_source")
    assert e == dict(pools={"6": 6}, base=None, hold="fixed_below_minimum")


@pytest.mark.parametrize(
    "bad",
    [
        None,
        {},
        dict(pools={"8": True}, base=6),
        dict(pools={"08": 1}, base=7),
        dict(pools={"8": 2}, base=6),
        dict(pools={"8": 1}, base=True),
        dict(pools={"8": 1}, base=6, hold="score"),
        dict(pools={"8": 1}, base=None, hold="initial_source"),
        dict(pools={"8": 1}, base=8, remaining=1),
    ],
)
def test_bad_growth_is_omitted_and_retried(monkeypatch, bad):
    answers = iter([bad, dict(pools={"8": 1}, base=8)])

    def lookup(data):
        q = data["rank_lookup"]
        if "growth" in q:
            assert q["growth"] == dict(first="bard", score=10)
            return next(answers)
        if q.get("pools"):
            return dict(shared=None, independent={})
        return dict(total=1, bonus=2)

    monkeypatch.setattr(attack_worker, "ask", lookup)
    source = snapshot("Bard 1", 1)
    source.sheet.abilities = dict(con=10)
    a, b = progression.compare_progression([source, source])
    assert a["progression"] == dict(total=1, bonus=2)
    assert b["progression"]["growth"] == dict(pools={"8": 1}, base=8)


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
@pytest.mark.parametrize("missing", ["pools", "selection", "windows"])
def test_growth_survives_unavailable_spell_data(monkeypatch, missing):
    ask = attack_worker.ask
    seen = []

    def lookup(payload):
        if missing in payload["rank_lookup"]:
            seen.append(missing)
            return {"status": "invalid"}
        return ask(payload)

    monkeypatch.setattr(attack_worker, "ask", lookup)
    source = snapshot("Wizard 1", 1)
    source.sheet.abilities = {"con": 14}
    (view,) = progression.compare_progression([source])
    assert seen == [missing]
    assert view["progression"]["growth"] == dict(pools={"6": 1}, base=8)


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_every_offered_branch_survives_shared_table_positions():
    import json

    port = json.loads((attack_worker.BUNDLE / "progression.json").read_bytes())[
        "ports"
    ]["progression"]
    submitted = 0
    for key, schedule in port["branches"].items():
        for n in range(1, 21):
            ranks = ((key, n),)
            options = progression._domains(ranks, n)
            if n < schedule["at"]:
                assert not options
                continue
            (option,) = options[key]
            sheet = snapshot(f"{key} {n}", n).sheet
            sheet.subclasses = {key: option}
            data = progression._observed(ranks, n, sheet)[key]
            assert (
                not data["pending"] and data["selected"] == schedule["branches"][option]
            )
            expected = [
                schedule["definitions"][ref]["title"]
                for cell in schedule["entries"]
                if cell["rank"] <= n
                for ref in cell["anchors"]
            ]
            assert [item["title"] for item in data["entries"]] == expected
            submitted += 1
    assert submitted == 216


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_distinct_sheet_orders_and_choices():
    records = [snapshot("Wizard 3 / Fighter 3") for _ in range(3)]
    for idx, r in enumerate(records):
        r.revision = idx + 1
        r.sheet.abilities = {"con": 14}
    records[0].sheet.starting_class = "fighter"
    records[0].sheet.subclasses = {"fighter": "champion"}
    records[1].sheet.starting_class = "wizard"
    records[1].sheet.subclasses = {"wizard": "evoker"}
    a, b, c = [x["progression"] for x in progression.compare_progression(records)]
    assert a["growth"]["base"] == 46 and b["growth"]["base"] == 44
    assert c["growth"]["hold"] == "initial_source"
    for data, first, other in [(a, "fighter", "wizard"), (b, "wizard", "fighter")]:
        assert data["milestones"][first]["starting"]
        assert data["milestones"][first]["selected"]
        assert data["milestones"][other]["pending"]
    assert all(
        "starting" not in row and row["pending"] for row in c["milestones"].values()
    )


@pytest.mark.parametrize(
    "extra",
    [
        dict(starting_class="fighter"),
        dict(subclasses={"fighter": "champion"}),
        dict(starting_class="fighter", subclasses={"fighter": "champion"}),
    ],
)
def test_legacy_sheet_omits_empty_observations_and_round_trips_explicit_choices(extra):
    import json
    from apps.live_control_server.routes import players

    data = snapshot("Fighter 6").sheet.model_dump(mode="json")
    assert not {"starting_class", "subclasses"} & data.keys()
    populated = dict(data, **extra)
    assert Sheet.model_validate(populated).model_dump(mode="json") == populated
    request = dict(
        native_world_id="test",
        binding_version=1,
        graph_revision="r",
        operation_id=str(uuid4()),
        expected=0,
        sheet=populated,
    )
    raw = json.dumps(request).encode() + b"\n%PDF"
    assert players.decode_sheet(raw, True)[0].sheet.model_dump(mode="json") == populated


@pytest.mark.parametrize(
    "fault", ["early", "missing", "wrong", "duplicate", "foreign", "title"]
)
def test_invalid_selected_occurrences(monkeypatch, fault):
    primary = dict(
        rank=3, index=0, anchor="first", title="Training", owner="pilot", repeat=False
    )
    secondary = dict(primary, anchor="second", owner="blue")
    row = dict(at=3, pending=False, selected="blue", occurrences=[primary, secondary])
    if fault == "early":
        row["at"] = 4
    if fault == "missing":
        row["occurrences"].pop()
    if fault == "wrong":
        row["selected"] = "red"
    if fault == "duplicate":
        secondary["anchor"] = "first"
    if fault == "foreign":
        secondary["owner"] = "red"
    if fault == "title":
        secondary["title"] = " "
    monkeypatch.setattr(attack_worker, "ask", lambda _: dict(pilot=row))
    with pytest.raises(progression._Unsupported):
        progression._schedule(
            (("pilot", 3),), 3, {"pilot": "blue"}, {"pilot": {"blue": "Blue"}}
        )


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_missing_due_domain_retries_while_legitimate_empty_is_cached(monkeypatch):
    seen = []
    ask = attack_worker.ask

    def fake(payload):
        q = payload["rank_lookup"]
        if "branch_options" in q:
            seen.append(q["total"])
            if seen == [3]:
                return {}
        return ask(payload)

    monkeypatch.setattr(attack_worker, "ask", fake)
    s = snapshot("Fighter 3", 3)
    s.sheet.subclasses = {"fighter": "champion"}
    a, b = progression.compare_progression([s, s])
    assert "milestones" not in a["progression"]
    assert b["progression"]["milestones"]["fighter"]["selected"].endswith("Champion")
    for _ in range(2):
        assert progression._domains((("fighter", 2),), 2) == {}
    assert seen == [3, 3, 2]


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_invalid_picks_never_reserve_or_create(monkeypatch):
    import json
    from contextlib import nullcontext
    from fastapi import HTTPException
    from apps.live_control_server.routes import players
    from application_state.player_sheets import Scope

    scope = Scope(world_id="example", native_world_id="test")
    monkeypatch.setattr(players, "authorized", lambda *_: nullcontext((None, scope, 1)))
    monkeypatch.setattr(
        players, "validate_pdf", lambda _: pytest.fail("late validation")
    )
    monkeypatch.setattr(
        players.store, "reserve", lambda *_: pytest.fail("unexpected reservation")
    )
    for classes, extra in [
        ("Cleric 6", dict(feature_choices=dict(
            program="cf5cd818124bcef72c0fbfcc3f3cf61b8b734413b7f9f86f7ceac247555d0f75",
            picks={"cleric_divine_order": ["druid_magician"]},
        ))),
        ("Fighter 6", dict(starting_class="fighter")),
        ("Fighter 6", dict(subclasses={"fighter": "evoker"})),
        ("Fighter 6", dict(subclasses={"wizard": "evoker"})),
        ("Fighter 2 / Wizard 4", dict(subclasses={"fighter": "champion"})),
        ("Fighter 2 / Wizard 4", dict(starting_class="rogue")),
        ("Fighter 2 / Wizard 3", dict(starting_class="fighter")),
        (
            "Fighter 3 / Wizard 3",
            dict(subclasses={"fighter": "champion", "wizard": "champion"}),
        ),
    ]:
        data = dict(snapshot(classes).sheet.model_dump(mode="json"), **extra)
        request = dict(
            native_world_id="test",
            binding_version=1,
            graph_revision="r",
            operation_id=str(uuid4()),
            expected=0,
            sheet=data,
        )
        with pytest.raises(HTTPException) as exc:
            players.save(
                None, "example", json.dumps(request).encode() + b"\n%PDF", True
            )
        assert exc.value.status_code == 422

    # Even a starting-class-only edit needs a fresh result after opening the menu.
    classes = "Fighter 3 / Wizard 3"
    assert len(progression.class_options(classes, 6)) == 2

    def unavailable(_):
        raise ApplicationStateConflictError("worker unavailable")

    monkeypatch.setattr(attack_worker, "ask", unavailable)
    for extra in [dict(starting_class="wizard"), dict(subclasses={"wizard": "evoker"})]:
        request["sheet"] = dict(
            snapshot(classes).sheet.model_dump(mode="json"), **extra
        )
        with pytest.raises(HTTPException) as exc:
            players.save(
                None, "example", json.dumps(request).encode() + b"\n%PDF", True
            )
        assert exc.value.status_code == 422
        assert "verify class choices" in exc.value.detail


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_training_keeps_source_membership_and_sheet_values():
    base = snapshot("Wizard 1 / Rogue 15", 16)
    base.sheet.abilities = {"wis": 14, "dex": 12, "str": 0}
    base.sheet.saves = {"wis": 9}
    before = base.model_dump(mode="json")
    a, b = base.model_copy(deep=True), base.model_copy(deep=True)
    a.sheet.starting_class = "wizard"
    b.sheet.starting_class = "rogue"
    mixed, reverse, unknown = [
        x["progression"]["training"]
        for x in progression.compare_progression([a, b, base])
    ]
    assert unknown == {"hold": "initial_source"}
    first, second = mixed["values"], reverse["values"]
    assert first["wis"]["value"] == second["wis"]["value"] == 7
    assert sorted(first["wis"]["sources"].values()) == ["rogue", "wizard"]
    assert list(second["wis"]["sources"].values()) == ["rogue"]
    assert first["dex"]["value"] == 1 and second["dex"]["value"] == 6
    assert first["str"]["value"] is None
    assert a.sheet.saves == {"wis": 9} and before == base.model_dump(mode="json")
    monk = snapshot("Monk 14", 14)
    monk.sheet.abilities = {"dex": 14}
    values = progression._training((("monk", 14),), 14, monk.sheet)["values"]
    assert len(values) == 6 and all(v["sources"] for v in values.values())
    assert values["dex"]["value"] == 7 and len(values["dex"]["sources"]) == 2


@pytest.mark.parametrize(
    "bad",
    [
        {"value": True, "sources": {}},
        {"value": 1, "sources": {"origin": "unknown"}},
        {"value": 1, "sources": {"": "bard"}},
        {"value": None, "sources": {}},
    ],
)
def test_training_rejects_malformed_axes(monkeypatch, bad):
    sheet = snapshot("Bard 1", 1).sheet
    sheet.abilities = {"str": 12}
    axes = {
        key: dict(value=None, sources={}) for key in progression._ATTRIBUTES.values()
    }
    axes["strength"] = bad
    monkeypatch.setattr(attack_worker, "ask", lambda _: {"values": axes})
    with pytest.raises(progression._Unsupported):
        progression._training((("bard", 1),), 1, sheet)


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_save_training_survives_unsupported_growth(monkeypatch):
    worker = attack_worker.ask
    monkeypatch.setattr(
        attack_worker,
        "ask",
        lambda data: None if "growth" in data["rank_lookup"] else worker(data),
    )
    snap = snapshot("Wizard 1", 1)
    snap.sheet.abilities = {"wis": 14}
    (view,) = progression.compare_progression([snap])
    assert "growth" not in view["progression"]
    assert view["progression"]["training"]["values"]["wis"]["value"] == 4


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_limits_preserve_owner_and_local_rank():
    records = [
        snapshot("Cleric 6 / Paladin 3", 9),
        snapshot("Cleric 1 / Paladin 2", 3),
        snapshot("Fighter 10 / Barbarian 2", 12),
    ]
    one, early, mixed = [
        r["progression"]["milestones"] for r in progression.compare_progression(records)
    ]
    assert one["cleric"]["limits"] == {
        "cleric_channel_uses": dict(column="Channel Divinity", capacity=3)
    }
    assert one["paladin"]["limits"] == {
        "paladin_channel_uses": dict(column="Channel Divinity", capacity=2)
    }
    assert all("limits" not in row for row in early.values())
    assert mixed["fighter"]["limits"] == {
        "fighter_second_wind_uses": dict(column="Second Wind", capacity=4)
    }
    assert mixed["barbarian"]["limits"] == {
        "rage_uses": dict(column="Rages", capacity=2)
    }
    mixed["fighter"]["limits"].clear()
    assert progression.compare_progression(records[2:])[0]["progression"]["milestones"][
        "fighter"
    ]["limits"]


@pytest.mark.parametrize(
    "change",
    [
        dict(owner="other"),
        dict(column=" "),
        dict(capacity=True),
        dict(capacity=0),
        dict(left=2),
    ],
)
def test_limits_never_cache_a_bad_reply(monkeypatch, change):
    valid = dict(owner="pilot", column="Fuel", capacity=2)
    answers = iter([{"cell": valid | change}, {"cell": valid}])
    monkeypatch.setattr(attack_worker, "ask", lambda _: next(answers))
    ranks = (("pilot", 2),)
    with pytest.raises(progression._Unsupported):
        progression._limits(ranks, 2)
    assert progression._limits(ranks, 2)[0][1].capacity == 2
    assert progression._limits(ranks, 2)[0][0] == "cell"


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_limit_outage_keeps_verified_saves(monkeypatch):
    worker = attack_worker.ask

    def ask(data):
        if "allowances" in data["rank_lookup"]:
            raise ApplicationStateConflictError("worker unavailable")
        return worker(data)

    monkeypatch.setattr(attack_worker, "ask", ask)
    item = snapshot("Fighter 6")
    item.sheet.abilities = {"str": 14}
    view = progression.compare_progression([item])[0]["progression"]
    assert view["training"]["values"]["str"]["value"] == 5
    assert "limits" not in view["milestones"]["fighter"]


def starting_assignment():
    return dict(
        program="4b2f46aa7e9de9463e34b7be0a52e77bf93f0fd06b44823206976fb56e660a90",
        method="array",
        domain="background_acolyte",
        base=dict(
            strength=8,
            dexterity=14,
            constitution=13,
            intelligence=15,
            wisdom=12,
            charisma=10,
        ),
        delta=dict(
            strength=0,
            dexterity=0,
            constitution=0,
            intelligence=2,
            wisdom=1,
            charisma=0,
        ),
    )


def test_score_observation_keeps_existing_records_identical():
    import json

    data = snapshot("Wizard 1", 1).model_dump(mode="json")
    assert "starting_scores" not in data["sheet"]
    assert Snapshot.model_validate(data).model_dump(mode="json") == data
    data["sheet"].update(
        starting_scores=starting_assignment(),
        background="Acolyte",
        abilities=dict(str=8, dex=14, con=13, int=17, wis=13, cha=10),
    )
    assert (
        Snapshot.model_validate_json(json.dumps(data)).model_dump(mode="json") == data
    )
    assert (
        sha256((attack_worker.BUNDLE / "starting_scores.json").read_bytes()).hexdigest()
        == starting_assignment()["program"]
    )
    for change in [
        dict(base={"test": True}),
        dict(method="random"),
        dict(program=""),
        dict(rolls=[[]]),
        dict(unknown=True),
    ]:
        with pytest.raises(ValueError):
            Sheet.model_validate(
                dict(
                    data["sheet"], starting_scores=dict(starting_assignment(), **change)
                )
            )


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_installed_starting_scores():
    assignment = starting_assignment()
    del assignment["program"]
    result = attack_worker.ask(dict(starting_scores=assignment))
    assert (
        result["scores"]["intelligence"] == 17
        and result["modifiers"]["intelligence"] == 3
    )
    assert result["scores"]["wisdom"] == 13 and result["remaining"] is None
    assignment["domain"] = "background_soldier"
    assert attack_worker.ask(dict(starting_scores=assignment)) == {"status": "invalid"}


def test_assignment_writer_refuses_before_reservation(monkeypatch):
    import json
    from contextlib import nullcontext
    from fastapi import HTTPException
    from apps.live_control_server.routes import players
    from application_state.player_sheets import Scope

    scope = Scope(world_id="example", native_world_id="test")
    monkeypatch.setattr(players, "authorized", lambda *_: nullcontext((None, scope, 1)))
    monkeypatch.setattr(
        players, "validate_pdf", lambda _: pytest.fail("late validation")
    )
    monkeypatch.setattr(players.store, "reserve", lambda *_: pytest.fail("reservation"))
    data = snapshot("Wizard 1", 1).sheet.model_dump(mode="json")
    data.update(
        starting_scores=starting_assignment(),
        background="Acolyte",
        abilities=dict(str=8, dex=14, con=13, int=17, wis=13, cha=10),
    )
    request = dict(
        native_world_id="test",
        binding_version=1,
        graph_revision="g",
        operation_id=str(uuid4()),
        expected=0,
        sheet=data,
    )
    for fields in [
        dict(starting_scores=dict(starting_assignment(), program="0" * 64)),
        dict(level=2),
        dict(level=2, classes="Wizard 1 / Fighter 1"),
        dict(level=2, classes="Pilot 2"),
        dict(background="Soldier"),
        dict(abilities=dict(data["abilities"], int=20)),
        dict(starting_scores=dict(starting_assignment(), method="roll")),
    ]:
        bad = dict(request, sheet=dict(data, **fields))
        with pytest.raises(HTTPException) as exc:
            players.save(None, "example", json.dumps(bad).encode() + b"\n%PDF", True)
        assert exc.value.status_code == 422
        if "classes" in fields:
            assert "Remove the starting assignment" in exc.value.detail
    for binary in (True, False):
        sheet = dict(snapshot("Fighter 1 / Wizard 1", 2).sheet.model_dump(mode="json"),
                     starting_class="fighter", class_path=dict(order=["wizard", "fighter"]))
        payload = dict(request, sheet=sheet)
        if not binary:
            payload["pdf"] = "JVBERg=="
        with pytest.raises(HTTPException) as exc:
            players.save(None, "example", json.dumps(payload).encode() + (b"\n%PDF" if binary else b""), binary)
        assert exc.value.status_code == 422 and "starting class" in exc.value.detail
        sheet = dict(data,spell_rosters=dict(wizard=dict(program="a"*64,rank=1,cantrips=[],prepared=["spell_sleep"])))
        with pytest.raises(HTTPException) as exc:
            players.save(None,"example",json.dumps(dict(payload,sheet=sheet)).encode() + (b"\n%PDF" if binary else b""), binary)
        assert exc.value.status_code == 422
        assert any(term in exc.value.detail.lower() for term in ("spell","class lists"))
    for timeline in (False, True):
        pick = dict(source="wizard_ability_feat", rank=4, choice="feat_ability_score_improvement")
        awards = dict(program=players.elective_choices._PROGRAM, owner="wizard",
                      domain="background_acolyte", species="Gnome", choices=[pick])
        if timeline:
            awards["advances"] = "d" * 64
        else:
            pick["increase"] = {"int": 2}
        wizard = dict(snapshot("Wizard 4", 4).sheet.model_dump(mode="json"),
                      background="Acolyte", species="Gnome", elective_choices=awards)
        with pytest.raises(HTTPException) as exc:
            players.save(None, "example", json.dumps(dict(request, sheet=wizard)).encode() + b"\n%PDF", True)
        assert exc.value.status_code == 422
    for answer in [None, {}, dict(scores=data["abilities"]), dict(status="invalid")]:
        monkeypatch.setattr(attack_worker, "ask", lambda _: answer)
        with pytest.raises(HTTPException) as exc:
            players.save(
                None, "example", json.dumps(request).encode() + b"\n%PDF", True
            )
        assert exc.value.status_code == 422


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_starting_editor_each_choice_and_method():
    from apps.live_control_server.routes.players import ScoreInput
    from apps.live_control_server.services import starting_scores as scores

    p = scores.options()
    assert len(p["domains"]) == 4
    for key, domain in p["domains"].items():
        assert len(domain["adjustments"]) == 7
        for delta in domain["adjustments"]:
            entry = ScoreInput(**dict(starting_assignment(), domain=key, delta=delta))
            assert scores.construct(entry)["background"] == domain["label"]
    entry = ScoreInput(
        **dict(starting_assignment(), method="budget", base=dict.fromkeys(p["axes"], 8))
    )
    assert scores.construct(entry)["remaining"] == 27
    with pytest.raises(ValueError):
        scores.construct(
            entry.model_copy(update={"base": dict.fromkeys(p["axes"], 15)})
        )
    entry = entry.model_copy(
        update={
            "method": "roll",
            "base": {},
            "rolls": [[1, 2, 3, n] for n in range(1, 7)],
        }
    )
    result = scores.construct(entry)
    assert result["abilities"] == dict(str=6, dex=7, con=8, int=11, wis=11, cha=11)
    assert scores.construct(result["starting_scores"]) == result
    for bad in (
        dict(rolls=[[0] * 4] * 6),
        dict(base=dict(reversed(list(zip(p["axes"], range(11, 5, -1)))))),
    ):
        with pytest.raises(ValueError):
            scores.construct(entry.model_copy(update=bad))


def skill_assignment():
    return dict(
        program="ba0d2379e267f2e46a9df71ff6e82192f075adae0c690da09c94a62908a6e48f",
        owner="wizard",
        domain="sage_origin",
        selected=["skill_arcana", "skill_insight"],
    )


def test_starting_skills_preserve_prior_digests():
    data = snapshot("Wizard 1", 1).model_dump(mode="json")
    assert "starting_skills" not in data["sheet"]
    assert Snapshot.model_validate(data).model_dump(mode="json") == data
    data["sheet"].update(starting_skills=skill_assignment(), background="Sage")
    assert Snapshot.model_validate(data).model_dump(mode="json") == data
    assert (
        sha256((attack_worker.BUNDLE / "starting_skills.json").read_bytes()).hexdigest()
        == skill_assignment()["program"]
    )
    for change in [
        dict(unknown=True),
        dict(program="broken"),
        dict(owner=""),
        dict(selected=[]),
        dict(selected=[True]),
    ]:
        with pytest.raises(ValueError):
            Sheet.model_validate(
                dict(data["sheet"], starting_skills=dict(skill_assignment(), **change))
            )


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_skill_program_shares_one_contribution():
    q = skill_assignment()
    del q["program"]
    q["scores"] = starting_assignment()["base"]
    rows = attack_worker.ask(dict(starting_skills=q))["baseline"]
    assert len(rows) == 18
    assert rows["skill_arcana"] == dict(
        axis="intelligence",
        label="Arcana",
        sources=["sage_origin", "wizard_traits"],
        value=4,
    )
    assert rows["skill_history"]["sources"] == ["sage_origin"]
    assert rows["skill_insight"]["sources"] == ["wizard_traits"]
    assert rows["skill_athletics"]["value"] == -1


def test_invalid_starting_skills_cannot_reserve(monkeypatch):
    from contextlib import nullcontext
    import json
    from fastapi import HTTPException
    from apps.live_control_server.routes import players
    from application_state.player_sheets import Scope

    scope = Scope(world_id="example", native_world_id="test")
    monkeypatch.setattr(players, "authorized", lambda *_: nullcontext((None, scope, 1)))
    monkeypatch.setattr(players.store, "reserve", lambda *_: pytest.fail("reservation"))
    monkeypatch.setattr(
        players, "validate_pdf", lambda _: pytest.fail("late validation")
    )
    data = snapshot("Wizard 1", 1).sheet.model_dump(mode="json")
    data.update(
        starting_skills=skill_assignment(),
        background="Sage",
        abilities=dict(str=8, dex=14, con=13, int=15, wis=12, cha=10),
    )
    request = dict(
        native_world_id="test",
        binding_version=1,
        graph_revision="g",
        operation_id=str(uuid4()),
        expected=0,
        sheet=data,
    )

    def refused(**fields):
        bad = dict(request, sheet=dict(data, **fields))
        with pytest.raises(HTTPException) as exc:
            players.save(None, "example", json.dumps(bad).encode() + b"\n%PDF", True)
        assert exc.value.status_code == 422

    refused(elective_choices=elective_record())
    refused(starting_skills=dict(skill_assignment(), grants=award_record()))
    for change in [
        dict(abilities={}),
        dict(classes="Wizard 2", level=2),
        dict(classes="Fighter 1"),
        dict(background="Soldier"),
        dict(background="Unknown"),
        dict(starting_skills=dict(skill_assignment(), program="0" * 64)),
    ]:
        refused(**change)
    for response in [None, {"baseline": {}}, {"status": "invalid"}]:
        monkeypatch.setattr(attack_worker, "ask", lambda _: response)
        refused()

    def outage(_):
        raise ApplicationStateConflictError("offline")

    monkeypatch.setattr(attack_worker, "ask", outage)
    refused()


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_skill_comparison_uses_only_valid_exact_observations():
    from apps.live_control_server.services import starting_skills
    import json

    program = json.loads((attack_worker.BUNDLE / "starting_skills.json").read_bytes())[
        "ports"
    ]["skills"]
    sample = snapshot("Wizard 1", 1)
    sheet = sample.sheet
    sheet.background = "Sage"
    sheet.abilities = dict(str=8, dex=14, con=13, int=15, wis=12, cha=10)
    sheet.skills = {"Arcana": 9}
    assert (
        "core_skills" not in progression.compare_progression([sample])[0]["progression"]
    )
    for owner in program["choices"]:
        cls = owner.title() + " 1"
        opts = starting_skills.options(cls, 1, "Sage")
        record = Sheet.model_validate(
            dict(
                sheet.model_dump(),
                classes=cls,
                starting_skills=dict(
                    program=opts["program"],
                    owner=owner,
                    domain=opts["domain"],
                    selected=opts["allowed"][: opts["count"]],
                ),
            )
        )
        assert len(starting_skills.baseline(record)) == 18
    sample.sheet = Sheet.model_validate(
        dict(sheet.model_dump(), starting_skills=skill_assignment())
    )
    current = progression.compare_progression([sample])[0]
    assert current["progression"]["core_skills"]["Arcana"] == dict(
        value=4, sources=["Sage", "Wizard"]
    )
    assert current["sheet"]["skills"] == {"Arcana": 9}
    sample.sheet.starting_skills.selected = ["skill_arcana"] * 2
    with pytest.raises(ValueError):
        starting_skills.validate(sample.sheet)
    assert (
        "core_skills" not in progression.compare_progression([sample])[0]["progression"]
    )


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_skill_outage_preserves_limits_and_later_sheets(monkeypatch):
    trained, other = (snapshot("Fighter 1", 1) for _ in range(2))
    trained.sheet = Sheet.model_validate(
        dict(
            trained.sheet.model_dump(),
            background="Sage",
            abilities=dict(str=15, dex=14, con=13, int=8, wis=12, cha=10),
            starting_skills=dict(
                skill_assignment(),
                owner="fighter",
                selected=["skill_athletics", "skill_insight"],
            ),
        )
    )
    records = [trained, other, trained]
    expected = progression.compare_progression(records)
    assert expected[0]["progression"].pop("core_skills")
    assert expected[2]["progression"].pop("core_skills")
    # The first outage stops retries for all later optional comparisons.
    for view in expected:
        assert view["progression"].pop("equipment_training")["groups"]
        assert view["progression"].pop("equipment_choices")
    assert expected[0]["progression"]["milestones"]["fighter"]["limits"]
    assert expected[1]["progression"]["bonus"] == 2
    calls = []
    ask = attack_worker.ask

    def fail_skills(data):
        if "starting_skills" in data:
            calls.append(data)
            raise ApplicationStateConflictError("worker unavailable")
        return ask(data)

    monkeypatch.setattr(attack_worker, "ask", fail_skills)
    assert progression.compare_progression(iter(records)) == expected
    assert len(calls) == 1


def award_record():
    return dict(
        program="17186cd32ad4308fcaeaf3a58850e07e6ff63a5f2301e345a0d55c751e73fff1",
        awards=[
            dict(
                source="human_skillful", rank=0, witness="", selected=["skill_history"]
            )
        ],
    )


def test_optional_awards_preserve_existing_skill_revisions():
    from application_state.player_sheets import StartingSkills

    prior = skill_assignment()
    assert StartingSkills.model_validate(prior).model_dump(mode="json") == prior
    value = dict(prior, grants=award_record())
    assert StartingSkills.model_validate(value).model_dump(mode="json") == value
    assert (
        sha256((attack_worker.BUNDLE / "training_grants.json").read_bytes()).hexdigest()
        == value["grants"]["program"]
    )
    first = value["grants"]["awards"][0]
    for fields in [
        dict(rank=True),
        dict(source=""),
        dict(rank=-1),
        dict(witness=None),
        dict(selected=[]),
        dict(extra=True),
        dict(selected=[True]),
    ]:
        with pytest.raises(ValueError):
            StartingSkills.model_validate(
                dict(prior, grants=dict(award_record(), awards=[dict(first, **fields)]))
            )


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_skill_upgrade_requires_earlier_training():
    core = skill_assignment()
    del core["program"]
    core["scores"] = starting_assignment()["base"]
    data = dict(core=core, level=2, lineage="human", electives=[], chosen=[])

    def ask():
        return attack_worker.ask(dict(training_grants=data))

    choice = ask()["next"]
    assert choice["id"] == ["human_skillful", 0, ""]
    data["chosen"].append([choice["id"], ["skill_nature"]])
    upgrade = ask()["next"]
    assert upgrade["id"] == ["wizard_scholar", 2, ""]
    assert (
        "skill_nature" in upgrade["allowed"]
        and "skill_insight" not in upgrade["allowed"]
    )
    data["chosen"].append([upgrade["id"], ["skill_nature"]])
    assert ask()["baseline"]["skill_nature"]["scale"] == 2
    data["level"] = 1
    assert ask() == {"status": "invalid"}


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_read_only_grant_domains_and_complete_values(monkeypatch):
    from apps.live_control_server.routes.players import SkillRequest
    from apps.live_control_server.services import training_grants as grants

    query = dict(
        native_world_id="test",
        binding_version=1,
        classes="Wizard 2",
        level=2,
        species="Human",
        background="Sage",
        abilities=dict(str=8, dex=14, con=13, int=15, wis=12, cha=10),
    )
    options = grants.menu(SkillRequest(**query))
    assert len(options["labels"]) == 55
    assert options["electives"]["feat_skilled"]["repeatable"]
    awards = []

    def draft(**fields):
        return SkillRequest(
            **dict(
                query,
                starting_skills=dict(
                    skill_assignment(),
                    grants=dict(program=options["grants"], awards=awards),
                ),
                **fields,
            )
        )

    def step(**fields):
        return grants.inspect(draft(**fields), [])

    assert step()["next"]["id"] == ["human_skillful", 0, ""]
    awards.extend(award_record()["awards"])
    assert step()["next"]["id"] == ["wizard_scholar", 2, ""]
    assert "skill_history" in step()["next"]["allowed"]
    with pytest.raises(ValueError):
        grants.comparison(draft())
    awards.append(
        dict(source="wizard_scholar", rank=2, witness="", selected=["skill_history"])
    )
    view = step()["complete"]
    assert view == grants.comparison(draft())
    assert view["core_skills"]["History"] == dict(
        value=6, sources=["Sage", "Human", "Scholar"]
    )
    assert not view["training_pending"]
    assert view["training_awards"][1] == dict(
        label="Scholar", rank=2, items=["History"]
    )
    for fields in [
        dict(classes="Wizard 1", level=1),
        dict(background="Soldier"),
        dict(species="Elf"),
        dict(subclasses={"wizard": "unknown"}),
        dict(abilities={}),
        dict(level=3),
    ]:
        with pytest.raises(ValueError):
            step(**fields)
    for result in [None, {"next": None}, {"baseline": {}}, {"next": {"id": []}}]:
        monkeypatch.setattr(attack_worker, "ask", lambda _: result)
        with pytest.raises(ValueError):
            step()


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_observed_mixed_elective_must_match_the_entire_revision():
    from apps.live_control_server.services import training_grants as grants

    data = snapshot("Wizard 1", 1).sheet.model_dump(mode="json")
    picks = skill_assignment()
    picks["grants"] = dict(award_record(), awards=[])
    data.update(
        abilities=dict(str=8, dex=14, con=13, int=15, wis=12, cha=10),
        background="Sage",
        starting_skills=picks,
    )
    extra = [["feat_skilled", 1, "course"]]
    assert grants.inspect(Sheet.model_validate(data), extra)["next"]["count"] == 3
    sel = ["equipment_tool_gaming_set/dice", "skill_athletics", "skill_nature"]
    picks["grants"]["awards"].append(
        dict(source="feat_skilled", rank=1, witness="course", selected=sel)
    )
    sheet = Sheet.model_validate(data)
    assert grants.inspect(sheet, extra)["complete"]["training_awards"][0]["items"] == [
        "Dice",
        "Athletics",
        "Nature",
    ]
    with pytest.raises(ValueError):
        grants.inspect(sheet, [])
    with pytest.raises(ValueError):
        grants.inspect(sheet, extra + extra)
    from apps.live_control_server.services import starting_skills

    first = sheet.starting_skills.grants.awards[0]
    sheet.starting_skills.grants.awards.append(first.model_copy(update={"witness": "second"}))
    repeated = starting_skills.comparison(sheet)
    assert repeated["core_skills"]["Nature"]["sources"][-2:] == ["Skilled · 1", "Skilled · 2"]
    assert repeated["core_skills"]["Nature"]["value"] == 4
    starting_skills.validate(sheet)
    sheet.starting_skills.grants.program = "0" * 64
    with pytest.raises(ValueError):
        starting_skills.validate(sheet)


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_training_requires_the_selected_subclass_at_this_revision():
    from apps.live_control_server.services import starting_skills

    data = snapshot("Bard 3", 3).sheet.model_dump(mode="json")
    choices = dict(
        skill_assignment(),
        owner="bard",
        selected=["skill_stealth", "skill_nature", "skill_survival"],
        grants=dict(award_record(), awards=[dict(
            source="bard_expertise", rank=2, witness="", selected=["skill_nature", "skill_survival"]
        )]),
    )
    data.update(
        abilities=dict(str=8, dex=14, con=13, int=15, wis=12, cha=10),
        background="Sage",
        starting_skills=choices,
    )
    assert starting_skills.comparison(Sheet.model_validate(data))["training_pending"]
    data["subclasses"] = {"bard": "college_of_lore"}
    with pytest.raises(ValueError):
        starting_skills.validate(Sheet.model_validate(data))
    choices["grants"]["awards"].append(dict(
        source="lore_bonus_proficiencies", rank=3, witness="",
        selected=["skill_perception", "skill_performance", "skill_persuasion"],
    ))
    sheet = Sheet.model_validate(data)
    starting_skills.validate(sheet)
    assert not starting_skills.comparison(sheet)["training_pending"]
    with pytest.raises(ValueError):
        starting_skills.validate(Sheet.model_validate(dict(data, subclasses={})))


def elective_record():
    return dict(
        program="e49fcd25b4f98c9573ed1cef3ca575ec9fcd7eee673756396fbd79c07003b472",
        owner="wizard",
        domain="sage_origin",
        species="Human",
        choices=[
            dict(
                source="human_versatile",
                rank=0,
                choice="magic_initiate",
                variant="Druid",
            ),
            dict(
                source="wizard_ability_feat",
                rank=4,
                choice="feat_grappler",
                scores={"str": 13},
            ),
        ],
    )


def test_optional_elective_round_trip():
    value = elective_record()
    sheet = snapshot("Wizard 4", 4).sheet.model_dump(mode="json")
    assert "elective_choices" not in sheet
    record = dict(sheet, elective_choices=value, species="Human", background="Sage")
    assert Sheet.model_validate(record).model_dump(mode="json") == record
    assert (
        sha256((attack_worker.BUNDLE / "elections.json").read_bytes()).hexdigest()
        == value["program"]
    )
    for fault in [
        dict(rank=True),
        dict(rank=-1),
        dict(variant=""),
        dict(scores={"str": True}),
        dict(scores={"other": 14}),
        dict(permitted=True),
    ]:
        bad = dict(value, choices=[dict(value["choices"][0], **fault)])
        with pytest.raises(ValueError):
            Sheet.model_validate(dict(record, elective_choices=bad))


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_earned_choice_port_is_installed():
    query = dict(
        owner="wizard",
        level=4,
        lineage="human",
        background="sage_origin",
        observations=[],
        chosen=[],
    )

    def ask():
        return attack_worker.ask(dict(elective_choices=query))

    assert ask()["next"]["allowed"]["magic_initiate"]["variants"] == ["Cleric", "Druid"]
    query["chosen"].append(["human_versatile", 0, "magic_initiate", "Druid"])
    assert ask()["next"]["unresolved"]["feat_grappler"]["minimum"] == 13
    query["chosen"].append(["wizard_ability_feat", 4, "feat_grappler", None])
    assert ask() == {"status": "invalid"}
    query["observations"] = [[4, dict(strength=13)]]
    assert ask()["complete"]


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_eligibility_uses_recorded_window_and_identity(monkeypatch):
    from apps.live_control_server.services import elective_choices as service
    from apps.live_control_server.routes.players import CheckRank

    sheet = Sheet(
        name="Test",
        extraction="manual",
        classes="Wizard 4",
        level=4,
        background="Sage",
        species="Human",
        abilities={"str": 19},
    )
    start = service.inspect(sheet)
    assert start["feats"] == [
        dict(source="Sage", rank=0, label="Magic Initiate", variant="Wizard")
    ]
    assert start["origin"] and start["next"]["source"] == "human_versatile"
    picks = [dict(source="human_versatile", rank=0, choice="feat_skilled")]

    def edited(**kw):
        return Sheet(
            **{
                **sheet.model_dump(),
                "elective_choices": dict(**start["identity"], choices=picks),
                **kw,
            }
        )

    second = service.inspect(edited())
    assert second["electives"] == [["feat_skilled", 0, "human_versatile@0"]]
    assert set(second["next"]["missing"][0]["axes"]) == {"dex", "str"}
    assert any(
        x["label"] == "Grappler"
        for x in service.inspect(edited(), CheckRank(rank=4, scores={"str": 13}))[
            "next"
        ]["allowed"]
    )
    with pytest.raises(ValueError):
        service.validate(edited())
    picks.append(dict(source="wizard_ability_feat", rank=4, choice="feat_grappler"))
    with pytest.raises(ValueError):
        service.validate(edited())
    picks[-1]["scores"] = {"dex": 13}
    service.validate(edited())
    for kw in [
        dict(species="Elf"),
        dict(background="Criminal"),
        dict(subclasses={"bard": "lore"}),
    ]:
        with pytest.raises(ValueError):
            service.validate(edited(**kw))
    skills = dict(
        owner="wizard", domain="sage_origin", program="0" * 64, selected=["history"]
    )
    with pytest.raises(ValueError, match="training"):
        service.validate(edited(starting_skills=skills))
    skills["grants"] = dict(
        program="0" * 64,
        awards=[
            dict(
                source="feat_skilled",
                rank=0,
                witness="human_versatile@0",
                selected=["x"],
            )
        ],
    )
    service.validate(edited(starting_skills=skills))
    with pytest.raises(ValueError):
        service.inspect(edited(), CheckRank(rank=4, scores={"str": 13}))
    monkeypatch.setattr(
        attack_worker, "ask", lambda _: {"complete": True, "obtained": []}
    )
    with pytest.raises(ValueError, match="unavailable"):
        service.validate(edited())


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_non_feat_alternative_is_a_selection():
    from apps.live_control_server.services import elective_choices as service

    sheet = Sheet(
        name="Test",
        extraction="manual",
        classes="Ranger 2",
        level=2,
        background="Soldier",
        species="Gnome",
    )
    start = service.inspect(sheet)
    assert not start["origin"]
    assert any(x["label"] == "Druidic Warrior" for x in start["next"]["allowed"])
    record = dict(
        **start["identity"],
        choices=[
            dict(
                source="ranger_fighting_style", rank=2, choice="ranger_druidic_warrior"
            )
        ],
    )
    result = service.comparison(
        Sheet(**{**sheet.model_dump(), "elective_choices": record})
    )
    assert result["feats"][-1]["label"] == "Druidic Warrior"


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_check_subclass_before_collecting_earlier_choices():
    from apps.live_control_server.services import elective_choices as service

    def fighter(level, **kw):
        return Sheet(
            name="Test", extraction="manual", classes=f"Fighter {level}",
            level=level, background="Soldier", species="Human", **kw
        )

    assert service.begin(fighter(6), None)["next"]["label"] == "Human"
    with pytest.raises(ValueError, match="Class choices first. Level 7"):
        service.begin(fighter(7), None)
    ready = fighter(7, subclasses={"fighter": "champion"})
    assert service.begin(ready, None)["next"]["label"] == "Human"


def test_advancement_reader_preserves_earlier_choices():
    record = dict(
        program="0" * 64,
        owner="wizard",
        species="Human",
        domain="sage_origin",
        choices=[
            dict(
                source="wizard_ability_feat",
                rank=4,
                choice="feat_ability_score_improvement",
            )
        ],
    )
    data = dict(
        snapshot("Wizard 4", 4).sheet.model_dump(mode="json"), elective_choices=record
    )
    assert Sheet.model_validate(data).model_dump(mode="json") == data
    record["advances"] = "c" * 64
    record["choices"][0]["increase"] = {"int": 2}
    assert Sheet.model_validate(data).model_dump(mode="json") == data
    record["gains"] = ["fixed", 1, 3]
    assert Sheet.model_validate(data).model_dump(mode="json") == data
    for bad in ([], [True], [0], [1.5], ["1"], ["roll"], [1]*20):
        record["gains"] = bad
        with pytest.raises(ValueError):
            Sheet.model_validate(data)
    del record["gains"]
    record["choices"][0]["increase"] = {"missing": 1}
    with pytest.raises(ValueError):
        Sheet.model_validate(data)


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_installed_timeline_respects_prior_allocations():
    entry = starting_assignment()
    entry.pop("program")
    query = dict(starting=entry, owner="wizard", level=4, steps=[])

    def ask():
        return attack_worker.ask({"score_history": query})

    row = ask()
    assert row["scores"]["intelligence"] == 17
    offer = row["eligibility"]["next"]
    option = "feat_ability_score_improvement"
    assert offer["allowed"][option]["allocation"]["patterns"] == [[1, 1], [2]]
    query["steps"].append([[*offer["id"], option, None], {"intelligence": 2}])
    result = ask()
    assert result["scores"]["intelligence"] == 19
    assert set(result["eligibility"]) == {"obtained", "complete"}
    query["observations"] = []
    assert ask() == {"status": "invalid"}


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_earned_increases_come_from_the_assignment():
    from apps.live_control_server.services import elective_choices as service
    from apps.live_control_server.routes.players import CheckRank

    base = starting_assignment()
    base["base"].update(strength=12, dexterity=8, wisdom=14)
    sheet = Sheet(
        name="Test",
        extraction="manual",
        classes="Wizard 8",
        level=8,
        species="Gnome",
        background="Acolyte",
        starting_scores=base,
        abilities=dict(str=19),
    )
    start = service.begin(sheet, None)
    assert start["identity"]["advances"]
    choices = {o["key"]: o for o in start["next"]["allowed"]}
    assert "feat_grappler" not in choices
    increase = "feat_ability_score_improvement"
    assert len(choices[increase]["increases"]) == 21
    assert choices[increase]["cap"] == 20
    with pytest.raises(ValueError):
        service.inspect(sheet, CheckRank(rank=4, scores={"str": 14}))
    picks = [
        dict(
            source="wizard_ability_feat",
            rank=4,
            choice=increase,
            increase={"str": 1, "wis": 1},
        )
    ]

    def record(**kw):
        return Sheet(
            **{
                **sheet.model_dump(),
                "elective_choices": {**start["identity"], "choices": picks, **kw},
            }
        )

    with pytest.raises(ValueError):
        service.inspect(record(gains=[1]*7))
    eligible = service.inspect(record())
    assert any(o["label"] == "Grappler" for o in eligible["next"]["allowed"])
    assert eligible["advancement"]["scores"]["str"] == 13
    picks.append(
        dict(
            source="wizard_ability_feat",
            rank=8,
            choice="feat_grappler",
            increase={"dex": 1},
        )
    )
    result = service.comparison(record())
    assert result["advancement"]["scores"]["dex"] == 9
    assert result["advancement"]["modifiers"]["dex"] == -1
    assert result["advancement"]["changes"][-1]["label"] == "Grappler"
    assert record().abilities == {"str": 19}
    assert "growth" not in result["advancement"]
    observed = service.comparison(record(gains=["fixed", 1, 6, 1, 2, 1, 1]))
    growth = observed["advancement"].pop("growth")
    assert observed == result
    assert growth["pools"] == {"6": 8}
    assert growth["history"][0] == [2, 5, 0, 12]
    assert growth["history"][-1] == [8, 2, 0, growth["base"]]
    for gains in ([1]*6, [7]*7, [1]*8):
        with pytest.raises(ValueError):
            service.validate(record(gains=gains))
    no_history = record(gains=[1]*7, advances=None)
    no_history.starting_scores = None
    no_history.elective_choices.choices = []
    with pytest.raises(ValueError):
        service.validate(no_history)
    with pytest.raises(ValueError):
        service.validate(record(advances="0" * 64))
    picks[0]["increase"] = {"dex": 2}
    with pytest.raises(ValueError):
        service.validate(record())
    picks[0]["scores"] = {"str": 14}
    with pytest.raises(ValueError):
        service.validate(record())
    mixed = record(advances=None)
    mixed.starting_scores = None
    with pytest.raises(ValueError):
        service.validate(mixed)


def test_gain_reply_boundary():
    from apps.live_control_server.services.score_history import _growth

    data = dict(pools={"6": 3}, base=12, history=[[2, 2, 0, 9], [3, 3, 0, 12]])
    held = dict(pools={"6": 3}, base=None, hold="fixed_below_minimum")
    assert _growth(held, ["fixed", 1]) == held
    assert _growth(data, [1, 2]) == data
    for bad in (
        held, dict(data, base=11), dict(data, pools={"6": True}),
        dict(data, pools={"1": 3}), dict(data, pools={"6": 2}), dict(data, extra=True),
        dict(data, history=[[2, 2, 0, 9]]),
        dict(data, history=[[2, 2, 0, 9], [3, 2, 0, 12]]),
        dict(data, history=[[2, 2, 0, 9], [4, 3, 0, 12]]),
    ):
        with pytest.raises(ValueError):
            _growth(bad, [1, 2])


def test_acquisition_order_is_optional_and_bounded():
    from application_state.player_sheets import ClassPath

    record = snapshot("Fighter 1 / Wizard 1", 2)
    original = record.sheet.model_dump(mode="json")
    assert "class_path" not in original
    assert Sheet.model_validate(original).model_dump(mode="json") == original
    value = dict(order=["wizard", "fighter"], observations=[dict(rank=2, scores={"int": 13})])
    assert ClassPath.model_validate(value).model_dump(mode="json") == value
    for invalid in (
        dict(order=["fighter"]), dict(order=["fighter"]*21),
        dict(value, observations=[dict(rank=2, scores={"int":True})]),
        dict(value, observations=[dict(rank=1, scores={"dex":12})]),
        dict(value, observations=[dict(rank=2, scores={"strength":15})]),
        dict(value, observations=[dict(rank=2, scores={})]),
        dict(value, permission=True),
    ):
        with pytest.raises(ValueError):
            ClassPath.model_validate(invalid)


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_chronology_uses_only_the_observations_before_each_entry(monkeypatch):
    from application_state.player_sheets import ClassPath

    record = snapshot("Fighter 2 / Wizard 1 / Monk 1", 4)
    record.sheet.starting_class = "fighter"
    record.sheet.abilities = {"int": 20, "wis": 18, "dex": 16}
    path = ["fighter", "wizard", "fighter", "monk"]

    def observe(order=path, rows=()):
        record.sheet.class_path = ClassPath(
            order=order, observations=[dict(rank=rank,scores=row) for rank,row in rows]
        )
        return progression.compare_progression([record])[0]["progression"]

    assert "class_path" not in progression.compare_progression([record])[0]["progression"]
    unknown = observe()["class_path"]
    assert [r["met"] for r in unknown["entries"]] == [None, None]
    assert unknown["steps"][2] == [3, "fighter", 2, 2]
    first = (2, dict(dex=13, int=12))
    second = (4, dict(dex=13, int=13, wis=13))
    now = observe(rows=[first,second])["class_path"]
    assert [r["met"] for r in now["entries"]] == [False,True]
    assert now["entries"][0]["checks"]["wizard"]["met"] is False
    assert record.sheet.abilities["int"] == 20
    for order, rows in (
        (path, [first,first]), (path, [(3,dict(int=12))]), (path, [(2,dict(cha=13))]),
        (path, [(2,dict(int=31))]), (path[:3], []), (list(reversed(path)), []),
    ):
        assert "class_path" not in observe(order, rows)
    record.sheet.class_path = ClassPath(order=path)
    original = attack_worker.ask
    def malformed(query):
        reply = original(query)
        if "path" in query.get("rank_lookup", {}):
            reply["entries"][0]["level"] = 3
        return reply
    monkeypatch.setattr(attack_worker,"ask",malformed)
    comparison = observe()
    assert "class_path" not in comparison and comparison["bonus"] == 2

@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_class_order_validation_matches_comparison():
    from application_state.player_sheets import ClassPath

    sheet = snapshot("Fighter 2 / Wizard 1", 3).sheet
    sheet.class_path = ClassPath(order=["fighter", "wizard", "fighter"])
    with pytest.raises(ValueError):
        progression.validate_choices(sheet)
    sheet.starting_class = "fighter"
    progression.validate_choices(sheet)
    for path in (
        ClassPath(order=["fighter","wizard","wizard"]),
        ClassPath(order=["fighter","wizard","fighter"], observations=[dict(rank=3,scores={"dex":13})]),
        ClassPath(order=["fighter","wizard","fighter"], observations=[dict(rank=2,scores={"int":0})]),
    ):
        sheet.class_path = path
        with pytest.raises(ValueError):
            progression.compare_path(sheet.classes, sheet.level, path)
        with pytest.raises(ValueError):
            progression.validate_choices(sheet)

@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_mixed_elections_use_earned_tracks_only():
    from apps.live_control_server.services import elective_choices as service
    from apps.live_control_server.routes.players import CheckRank

    facts = dict(name="Test", extraction="manual", classes="Wizard 4 / Fighter 1",
                 level=5, starting_class="wizard", species="Gnome", background="Criminal",
                 abilities={"str": 19})
    early = ["wizard","fighter","wizard","wizard","wizard"]
    late = ["wizard"] * 4 + ["fighter"]
    sheet = Sheet(**facts, class_path=dict(order=early, observations=[dict(rank=2,scores={"str":18})]))
    first = service.begin(sheet,None)
    assert first["next"]["rank"] == 2
    assert first["next"]["label"].startswith("Fighter 1 · ")
    choices = [dict(source="fighter_fighting_style",rank=2,choice="feat_archery")]

    def observed(**kw):
        return Sheet(**{**sheet.model_dump(), "elective_choices":dict(**first["identity"],choices=choices), **kw})

    def offered(s):
        return {x["key"] for x in service.inspect(s)["next"]["allowed"]}

    assert "feat_defense" in offered(observed())
    assert not {"feat_archery","feat_grappler"} & offered(observed())
    assert "feat_defense" not in offered(Sheet(**facts,class_path=dict(order=late)))
    verify = service.inspect(observed(),CheckRank(rank=5,scores={"dex":13}))
    assert verify["next"]["label"].startswith("Wizard 4 · ")
    assert any(x["key"]=="feat_grappler" for x in verify["next"]["allowed"])
    with pytest.raises(ValueError):
        service.inspect(observed(), CheckRank(rank=4,scores={"dex":13}))
    choices.append(dict(source="wizard_ability_feat",rank=5,choice="feat_defense"))
    result = service.comparison(observed())
    assert [r["rank"] for r in result["feats"]] == [0,2,5]
    assert "advancement" not in result
    for context in [
        dict(class_path=None),dict(class_path=dict(order=late)),dict(starting_class="fighter"),
        dict(subclasses={"fighter":"champion"}),dict(starting_scores=starting_assignment()),
        dict(level=6),dict(class_path=dict(order=early,observations=[dict(rank=4,scores={"dex":14})])),
    ]:
        with pytest.raises(ValueError):
            service.validate(observed(**context))
    with pytest.raises(ValueError,match="Level 8"):
        service.begin(Sheet(**{**facts, "classes":"Wizard 1 / Fighter 7","level":8,
                               "class_path":dict(order=["wizard"]+["fighter"]*7)}),None)


def test_mixed_labels_refuse_other_source_or_local_level():
    from apps.live_control_server.services import elective_choices as service

    rule = {"track":"pilot","ranks":[1],"label":"Seat"}
    steps = [[1,"scout",1,0],[2,"pilot",1,0],[3,"pilot",2,0]]
    assert service._label(rule,2,steps)=="Pilot 1 · Seat"
    for n in (0,1,3,4,True,-1):
        with pytest.raises(ValueError):
            service._label(rule,n,steps)


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_earned_history_uses_the_recorded_order_for_scores_and_gains():
    from apps.live_control_server.services import elective_choices as service, starting_scores

    assignment=starting_assignment()
    assignment.update(domain="background_criminal",
        base=dict(strength=12,dexterity=8,constitution=15,intelligence=14,wisdom=10,charisma=13),
        delta=dict(strength=0,dexterity=0,constitution=2,intelligence=1,wisdom=0,charisma=0))
    facts=dict(name="Test",extraction="manual",level=5,classes="Wizard 4 / Fighter 1",
        starting_class="wizard",starting_scores=assignment,background="Criminal",species="Gnome",abilities={"str":19})
    for level in (2,5):
        order=["wizard"]*4
        order.insert(level-1,"fighter")
        context=dict(**facts,class_path=dict(order=order,observations=[dict(rank=level,scores={"str":18})]))
        sheet=Sheet(**context)
        starting_scores.validate_starting(sheet)
        first=service.begin(sheet,None)
        assert "entries" not in first["advancement"]
        style=dict(source="fighter_fighting_style",rank=level,choice="feat_archery")
        increase=dict(source="wizard_ability_feat",rank=5 if level==2 else 4,
            choice="feat_ability_score_improvement",increase={"str":2})
        picks=sorted([style,increase],key=lambda p:p["rank"])
        def record(**kw):
            return Sheet(**context,elective_choices={**first["identity"],"choices":picks,**kw})
        result=service.comparison(record(gains=["fixed",1,2,3]))["advancement"]
        assert result["scores"]["str"]==14
        assert result["entries"][0]["level"]==level
        assert result["entries"][0]["met"] is (level==5)
        assert result["growth"]["pools"]=={"6":4,"10":1}
        assert result["growth"]["base"]==(33 if level==2 else 31)
        assert service.comparison(record())["advancement"]["entries"]==result["entries"]
        with pytest.raises(ValueError):
            service.validate(record(gains=[1,7,1,1]))
        with pytest.raises(ValueError):
            service.validate(record(choices=[dict(picks[0],scores={"str":18}),picks[1]]))


def test_mixed_history_rejects_wrong_binding_or_local_die():
    from apps.live_control_server.services.score_history import _entry_results, _growth

    row=dict(level=2,met=False,checks={"pilot":dict(fields=["focus"],mode="any",met=False)})
    timeline=dict(entries=[row])
    assert _entry_results([row],timeline)==[row]
    for rows in ([],[row,row],[dict(row,level=3)],[dict(row,met=None)],[dict(row,checks={})],
                 [dict(row,checks={"pilot":dict(fields=["heat"],mode="any",met=False)})]):
        with pytest.raises(ValueError):
            _entry_results(rows,timeline)
    data=dict(pools={"6":1,"10":1},base=21,history=[[2,10,0,21]])
    assert _growth(data,[10],["wizard","fighter"])==data
    with pytest.raises(ValueError):
        _growth(data,[10],["fighter","wizard"])
    with pytest.raises(ValueError):
        _growth(dict(data,pools={"6":2}),[4],["fighter","wizard"])


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_first_entry_training_follows_earned_order(monkeypatch, tmp_path):
    from apps.live_control_server.services import training_grants as grants
    from apps.live_control_server.routes.players import SkillRequest

    facts = dict(native_world_id="test", binding_version=1, classes="Wizard 2 / Rogue 1",
        starting_class="wizard", level=3, species="Gnome", background="Sage",
        abilities=dict(str=8,dex=14,con=13,int=15,wis=12,cha=10),
        class_path=dict(order=["wizard","rogue","wizard"]))
    menu = grants.menu(SkillRequest(**facts))
    assert menu["owner"]=="wizard" and menu["count"]==2 and menu["grants"]==grants._JOINING
    awards = []
    def request(**overrides):
        selection=dict(skill_assignment(), grants=dict(program=menu["grants"],awards=awards))
        return SkillRequest(**{**facts,"starting_skills":selection,**overrides})

    def pick(source,at,*items):
        awards.append(dict(source=source,rank=at,witness="",selected=items))

    first=grants.inspect(request(),[])["next"]
    assert first["label"]=="Rogue · Skill" and first["id"]==["rogue_multiclass/skill",2,""]
    assert "skill_stealth" in first["allowed"] and "skill_arcana" not in first["allowed"]
    pick("rogue_multiclass/skill",2,"skill_stealth")
    upgrade=grants.inspect(request(),[])["next"]
    assert upgrade["label"]=="Rogue · Expertise" and "skill_stealth" in upgrade["allowed"]
    pick("rogue_expertise",2,"skill_stealth","skill_insight")
    assert grants.inspect(request(),[])["next"]["id"]==["wizard_scholar",3,""]
    pick("wizard_scholar",3,"skill_arcana")
    view=grants.inspect(request(),[])["complete"]
    assert view==grants.comparison(request())
    assert [a["label"] for a in view["training_awards"]]==[
        "Rogue · Skill","Rogue · Tools","Rogue · Expertise","Wizard · Scholar"]
    assert view["training_awards"][1]["items"]==["Thieves' Tools"]
    assert view["core_skills"]["Stealth"]==dict(value=6,sources=["Rogue · Skill","Rogue · Expertise"])
    assert len(request().starting_skills.grants.awards)==3
    core, port, selected, result = grants._proposal(request(), None)
    fixed = result["awards"][1]
    mistimed = [[fixed[0][0], 3, ""], fixed[1]]
    for replacement in [[], [fixed, fixed], [mistimed]]:
        changed = [result["awards"][0], *replacement, *result["awards"][2:]]
        with pytest.raises(ValueError, match="unavailable"):
            grants._complete(request(), core, port, selected, dict(result, awards=changed))
    for fields in [dict(class_path=None),dict(starting_class="rogue"),
                   dict(class_path=dict(order=["wizard","wizard","rogue"])),
                   dict(subclasses={"rogue":"thief"}),
                   dict(starting_skills=dict(skill_assignment(), grants=dict(program=grants._PROGRAM,awards=awards)))]:
        with pytest.raises(ValueError):
            grants.comparison(request(**fields))
    pick("rogue_multiclass/tools",2,"equipment_tool_thieves_tools")
    with pytest.raises(ValueError):
        grants.inspect(request(),[])
    awards.clear()
    for track,key in [("bard","bard_multiclass/instrument"),("ranger","ranger_multiclass/skill")]:
        step=grants.inspect(request(classes=f"Wizard 2 / {track} 1",
            class_path=dict(order=["wizard",track,"wizard"])),[])["next"]
        assert step["id"]==[key,2,""]
    import shutil
    for filename in ["training_grants.json","starting_skills.json","starting_scores.json"]:
        shutil.copy(attack_worker.BUNDLE/filename,tmp_path)
    initial=grants.context(request())
    port=grants._profile()
    monkeypatch.setattr(grants,"context",lambda sheet:initial)
    monkeypatch.setattr(grants,"_profile",lambda:port)
    monkeypatch.setattr(attack_worker,"BUNDLE",tmp_path)
    for broken in [False,True]:
        if broken:
            (tmp_path/"joining.json").write_text("{}")
        with pytest.raises(ValueError,match="Training choices unavailable"):
            grants.menu(request())


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_mixed_origin_training_is_bound_to_election_witness():
    from apps.live_control_server.services import elective_choices as feats
    facts=dict(name="Test",extraction="manual",classes="Wizard 1 / Ranger 1",level=2,starting_class="wizard",
        class_path=dict(order=["wizard","ranger"]),background="Sage",species="Human")
    first=feats.begin(Sheet(**facts),None)
    source=first["next"]["source"]
    record=dict(**first["identity"],choices=[dict(source=source,rank=0,choice="feat_skilled")])
    sheet=Sheet(**facts,elective_choices=record)
    assert feats.inspect(sheet)["electives"]==[["feat_skilled",0,source+"@0"]]


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_mixed_training_timeout_stops_optional_roster_reads(monkeypatch):
    from application_state.errors import ApplicationStateConflictError
    from apps.live_control_server.services import training_grants
    record = snapshot("Wizard 1 / Fighter 1", 2)
    record.sheet = Sheet.model_validate(dict(record.sheet.model_dump(),
        abilities=dict(str=8,dex=14,con=13,int=15,wis=12,cha=10), skills={"Arcana": 9},
        background="Sage",species="Gnome",starting_class="wizard",
        class_path=dict(order=["wizard","fighter"]),
        starting_skills=dict(skill_assignment(),grants=dict(program=training_grants._JOINING,awards=[]))))
    revisions=[record.model_copy(update={"revision":2}),record]
    assert all("core_skills" in r["progression"] for r in progression.compare_progression(revisions))
    timeouts=[]
    real=attack_worker.ask
    def fail_first_path(query):
        assert not timeouts, "another lookup after timeout"
        if "path" in query.get("rank_lookup", {}):
            timeouts.append(query)
            raise ApplicationStateConflictError("worker unavailable")
        return real(query)
    monkeypatch.setattr(attack_worker,"ask",fail_first_path)
    views=progression.compare_progression(revisions)
    assert len(timeouts)==1 and len(views)==2
    for view in views:
        assert view["sheet"]["skills"]=={"Arcana":9}
        assert view["progression"]["bonus"]==2
        assert "core_skills" not in view["progression"]


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_roster_reader_is_scoped_and_fail_closed(monkeypatch):
    from apps.live_control_server.services import spell_rosters as rosters
    from application_state.player_sheets import SpellRoster
    record = snapshot("Wizard 1 / Sorcerer 2",3)
    sheet = record.sheet
    assert "spell_rosters" not in sheet.model_dump(mode="json")
    sheet.spellcasting = "Recorded text"
    _, sources = rosters.sources(sheet.classes,sheet.level)
    def pick(key, rank):
        m=sources[key]
        free=[k for k,v in m["identified"].items() if v[2]=="cantrip"][:m["cantrips"]]
        active=[k for k,v in m["identified"].items() if v[2] in ("collection","ordinary")][:m["prepared"]]
        return SpellRoster(program=rosters._PROGRAM,rank=rank,cantrips=free,
                           prepared=active,collection=active if key=="wizard" else None)

    a,b=pick("wizard",1),pick("sorcerer",2)
    sheet.spell_rosters={"wizard":a,"sorcerer":b}
    assert Sheet.model_validate_json(sheet.model_dump_json())==sheet
    def view():
        result=progression.compare_progression([record])[0]
        assert result["sheet"]["spellcasting"]=="Recorded text"
        assert "identified" not in result["progression"]["selection"]["wizard"]
        return result["progression"].get("spell_rosters")
    ok=view()
    assert progression._selection.cache_info().misses == 1
    assert len(ok["wizard"]["prepared"])==4 and len(ok["sorcerer"]["cantrips"])==4
    for change in (dict(rank=2),dict(program="0"*64),dict(collection=None),
                   dict(cantrips=a.cantrips[:-1]),dict(collection=a.collection[1:])):
        sheet.spell_rosters["wizard"]=a.model_copy(update=change)
        assert view() is None
    sheet.spell_rosters["wizard"]=a
    assert view()==ok
    for state in ("conflicting_classification", "missing_row", "higher"):
        withheld=next(k for k,v in sources["sorcerer"]["identified"].items() if v[2]==state)
        sheet.spell_rosters["sorcerer"]=b.model_copy(update={"prepared":[withheld,*b.prepared[1:]]})
        assert view() is None
    sheet.spell_rosters["sorcerer"]=b
    assert view()==ok
    original=attack_worker.ask
    def broken(data):
        result=original(data)
        if "roster" in data.get("rank_lookup",{}):
            result["prepared"][0]["label"]="Wrong"
        return result
    monkeypatch.setattr(attack_worker,"ask",broken)
    assert view() is None

@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_sheet_roster_transfer_at_every_source_rank():
    import json
    from apps.live_control_server.services import spell_rosters
    from application_state.player_sheets import SpellRoster
    prog=json.loads((attack_worker.BUNDLE / "progression.json").read_bytes())["ports"]["progression"]
    counts = []
    for owner,src in prog["selection"]["sources"].items():
        for rank in range(1,21):
            sheet=snapshot(f"{owner.title()} {rank}",rank).sheet
            choices=spell_rosters.menu(sheet.classes,rank)
            menu=choices["sources"][owner]
            assert menu["rank"]==rank and menu["book"]==src["requires_collection"]
            assert menu["change"]==prog["selection"]["changes"][owner]
            assert ("cantrip_change" in menu)==bool(menu["cantrips"])
            seen={o["id"] for o in menu["options"]}
            assert seen.isdisjoint(src["holds"])
            free=[o["id"] for o in menu["options"] if not o["tier"]]
            active=[o["id"] for o in menu["options"] if o["tier"]]
            counts.append((len(free),len(active)))
            ids=active[-menu["prepared"]:]
            pick=SpellRoster(program=choices["program"],rank=rank,cantrips=free[:menu["cantrips"]],
                prepared=ids,collection=ids if menu["book"] else None)
            sheet.spell_rosters={owner:pick}
            spell_rosters.validate(sheet)
            assert len(spell_rosters.comparison(sheet)["spell_rosters"][owner]["prepared"])==menu["prepared"]
    assert len(counts)==160 and tuple(map(sum,zip(*counts)))==(1320,11188)


def test_reviewed_choice_windows():
    artifact = (attack_worker.BUNDLE / "free_changes.json").read_bytes()
    assert (
        sha256(artifact).hexdigest()
        == "5ea98cc319d9ad4227d39f90714edcaebbb1e7c9bcc199c910bf0098355524bb"
    )


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_independent_windows_and_proposals(monkeypatch):
    from apps.live_control_server.routes.players import SpellChangeRequest
    from apps.live_control_server.services import spell_rosters
    from application_state.player_sheets import SpellRoster

    classes = "Wizard 4 / Cleric 4"

    def pick(owner, rank, skip):
        result = spell_rosters.menu(owner.title() + " " + str(rank), rank)
        menu = result["sources"][owner]

        def choices(tier, count):
            return [row["id"] for row in menu["options"] if row["tier"] == tier][
                skip : skip + count
            ]

        prepared = choices(1, menu["prepared"])
        return SpellRoster(
            program=result["program"],
            rank=rank,
            cantrips=choices(0, menu["cantrips"]),
            prepared=prepared,
            collection=prepared if menu["book"] else None,
        )

    def request(owner, moment, n=1):
        return SpellChangeRequest(
            native_world_id="test",
            binding_version=1,
            classes=classes,
            level=8,
            view="compare_spells",
            owner=owner,
            moment=moment,
            before=pick(owner, 4 - int(moment == "advance"), 0),
            after=pick(owner, 4, n),
        )

    view = progression.compare_progression([snapshot(classes, 8)])[0]["progression"][
        "selection"
    ]
    assert view["wizard"]["cantrip_change"] == {"event": "refresh", "limit": "one"}
    assert view["cleric"]["cantrip_change"] == {"event": "advance", "limit": "one"}
    view["cleric"]["cantrip_change"].clear()
    assert (
        spell_rosters.menu(classes, 8)["sources"]["cleric"]["cantrip_change"]["event"]
        == "advance"
    )
    for owner in ("wizard", "cleric"):
        for moment in ("refresh", "advance"):
            packet = request(owner, moment)
            answers = spell_rosters.compare_change(packet)
            assert answers["cantrips"]["growth"] == int(moment == "advance")
            assert answers["cantrips"]["within_limit"] == (
                (owner == "wizard") == (moment == "refresh")
            )
            assert answers["prepared"]["within_limit"] == (moment == "refresh")
            assert not spell_rosters.compare_change(request(owner, moment, 2))[
                "cantrips"
            ]["within_limit"]
    for change in (
        dict(rank=2),
        dict(program="0" * 64),
        dict(collection=None),
        dict(cantrips=["bogus"]),
    ):
        packet = request("wizard", "advance")
        packet.before = packet.before.model_copy(update=change)
        with pytest.raises(ValueError):
            spell_rosters.compare_change(packet)
    packet = request("wizard", "refresh")
    call = attack_worker.ask

    def altered(data):
        answer = call(data)
        if "free_proposal" in data.get("rank_lookup", {}):
            answer.update(malformed)
        return answer

    monkeypatch.setattr(attack_worker, "ask", altered)
    for malformed in (dict(removed=True), dict(allowance=99, within_limit=True)):
        with pytest.raises(ValueError):
            spell_rosters.compare_change(packet)


def test_fixed_companion_pin():
    artifact = (attack_worker.BUNDLE / "fixed_choices.json").read_bytes()
    assert sha256(artifact).hexdigest() == "a7d701c81e5c3e069b3bd62e0b5c0bbe39f6f06e885ca2b9503fdb93b718a95a"


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_earned_lists_are_revision_local_and_do_not_fund_a_cast():
    first = snapshot("Paladin 5 / Cleric 3", 8)
    second = snapshot("Paladin 5 / Cleric 3", 8)
    second.sheet.subclasses = {"cleric": "life_domain", "paladin": "devotion_oath"}
    third = snapshot("Paladin 4 / Cleric 4", 8)
    third.sheet.subclasses = dict(second.sheet.subclasses)
    a, b, c = [v["progression"] for v in progression.compare_progression([first, second, third])]
    assert a["selection"] == b["selection"]
    assert a["fixed_lists"] == {"paladin": [
        {"title": "Paladin’s Smite", "spells": ["Divine Smite"]},
        {"title": "Faithful Steed", "spells": ["Find Steed"]},
    ]}
    assert "spell_rosters" not in b
    assert "fixed_lists" not in second.model_dump()
    assert b["fixed_lists"]["cleric"] == [
        {"title": "Life Domain Spells", "spells": ["Aid", "Bless", "Cure Wounds", "Lesser Restoration"]}
    ]
    for key in ("cleric", "paladin"):
        assert any("Aid" in group["spells"] for group in b["fixed_lists"][key])
    assert not any("Aid" in group["spells"] for group in c["fixed_lists"]["paladin"])
    assert c["fixed_lists"]["cleric"] == b["fixed_lists"]["cleric"]


@pytest.mark.parametrize("fault", ["source", "rank", "owner", "title", "label", "duplicate", "pending", "shape"])
def test_fixed_grant_mismatches_do_not_project(fault, monkeypatch):
    item = dict(source="grant", choice="alpha", label="A", title="First", rank=1, owner="druid")
    raw = {"druid": dict(pending=False, entries=[item])}
    if fault == "duplicate":
        raw["druid"]["entries"].append(item)
    elif fault == "pending":
        raw["druid"]["pending"] = True
    elif fault == "shape":
        item["free"] = True
    else:
        item[fault] = dict(source=" ", rank=2, owner="other", title="Later", label=" ")[fault]
    monkeypatch.setattr(attack_worker, "ask", lambda _: raw)
    with pytest.raises(progression._Unsupported):
        progression._fixed_lists((("druid", 1),), 1, snapshot("Druid 1", 1).sheet,
                                 {"druid": dict(pending=False, entries=[dict(title="First", level=1)])})


def test_collection_companion_pin():
    artifact = (attack_worker.BUNDLE / "collections.json").read_bytes()
    assert sha256(artifact).hexdigest() == "573990fc4a8f7ce5448200075d695c5c02394f023359ec95b96257211a31db8d"


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_spellbook_gains_reuse_local_options_without_claiming_picks():
    plain = snapshot("Wizard 5 / Cleric 4", 9)
    observed = snapshot("Wizard 5 / Cleric 4", 9)
    observed.sheet.subclasses = {"wizard": "evoker"}
    a, b, c = [v["progression"] for v in progression.compare_progression([plain, observed, plain])]
    assert a == c and "spell_rosters" not in b
    assert "book" not in b["selection"]["cleric"]
    first, actual = [v["selection"]["wizard"]["book"] for v in (a, b)]
    assert first["pending"] and [g["count"] for g in first["gains"]] == [6, 2, 2, 2, 2]
    assert not actual["pending"] and actual["level"] == 5
    assert len(actual["groups"]) <= 6
    bonus = [g for g in actual["gains"] if g["title"] == "Evocation Savant"]
    assert [(g["level"], g["count"], g["unresolved"]) for g in bonus] == [
        (3, 2, False), (3, 1, True), (5, 1, False)
    ]
    assert not bonus[1]["groups"] and bonus[2]["optional"]
    def names(gain):
        return {name for i in gain["groups"] for name in actual["groups"][i]["names"]}
    assert "Fireball" in names(bonus[2]) - names(bonus[0])
    assert "Shield" not in names(bonus[2])
    assert max(group["tier"] for group in actual["groups"]) == 3


@pytest.mark.parametrize("fault", [
    dict(chosen=[]), dict(rank=4), dict(optional=1), dict(eligible=["missing"]),
    dict(owner="other"), dict(title="Earlier"), dict(ceiling=2), dict(unresolved=True),
    dict(eligible=["a", "a"]), dict(eligible=["b"]), dict(count=2), dict(source=" "),
])
def test_collection_errors_are_held(fault, monkeypatch):
    gain = dict(rank=1, source="first", collection="store", owner="pilot", title="Survey",
                count=1, ceiling=1, optional=False, unresolved=False, eligible=["a"], chosen=None)
    monkeypatch.setattr(attack_worker, "ask", lambda _: dict(pending=False, windows=[gain | fault]))
    with pytest.raises(progression._Unsupported):
        progression._book_gains((("pilot", 1),), 1, "pilot", snapshot("Wizard 1", 1).sheet,
            dict(pending=False, level=1, entries=[dict(level=1, title="Survey")]),
            dict(ceiling=1, identified={"a": ["A", 1, "collection"], "b": ["B", None, "missing_row"]}))


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_more_recorded_than_prepared(monkeypatch):
    from apps.live_control_server.services import spell_rosters
    from application_state.player_sheets import SpellRoster
    record = snapshot("Wizard 5 / Cleric 4", 9)
    sheet = record.sheet
    data = spell_rosters.menu(sheet.classes, sheet.level)
    menu = data["sources"]["wizard"]
    options = [o["id"] for o in menu["options"] if o["tier"]]
    free = [o["id"] for o in menu["options"] if not o["tier"]]
    pick = SpellRoster(program=data["program"], rank=5, cantrips=free[:menu["cantrips"]],
                       prepared=options[:menu["prepared"]], collection=options)
    sheet.spell_rosters = {"wizard": pick}
    assert len(options) > 64
    spell_rosters.validate(sheet)
    view = progression.compare_progression([record])[0]["progression"]["spell_rosters"]["wizard"]
    assert not set(view["unprepared"]) & set(view["prepared"])
    assert sorted(view["unprepared"] + view["prepared"]) == sorted(
        o["label"] for o in menu["options"] if o["tier"]
    )
    from apps.live_control_server.routes.players import SpellChangeRequest
    revised = pick.model_copy(update={"prepared": options[1:1+len(pick.prepared)]})
    request = SpellChangeRequest(
        native_world_id="test", binding_version=1, classes=sheet.classes, level=sheet.level,
        view="compare_spells", owner="wizard", moment="refresh", before=pick, after=revised,
    )
    result = spell_rosters.compare_change(request)["prepared"]
    assert result["removed"] == 1 and result["growth"] == 0 and result["within_limit"]
    for side in ("before", "after"):
        invalid = getattr(request, side).model_copy(update={"collection": options + ["unknown"]})
        with pytest.raises(ValueError, match="Check both spell lists"):
            spell_rosters.compare_change(request.model_copy(update={side: invalid}))
    # Even a worker falsely accepting an invalid set cannot supply membership.
    answer = attack_worker.ask(dict(rank_lookup=dict(ranks=[["wizard", 5], ["cleric", 4]], total=9,
        roster=dict(source="wizard", cantrips=pick.cantrips, prepared=dict(selected=pick.prepared, collection=options)))))
    monkeypatch.setattr(attack_worker, "ask", lambda _: answer)
    for bad in (options[1:], options + [options[0]], options + free, options + ["unknown"]):
        sheet.spell_rosters["wizard"] = pick.model_copy(update=dict(collection=bad))
        with pytest.raises(ValueError):
            spell_rosters.validate(sheet)


def test_earned_decisions_preserve_unobserved_retries():
    from apps.live_control_server.services import feature_choices as fc

    assert "feature_choices" not in snapshot().sheet.model_dump()
    assert (
        sha256((attack_worker.BUNDLE / "alternatives.json").read_bytes()).hexdigest()
        == fc.PROGRAM
    )
    for picks in [{}, {"a": []}, {"a": [""]}]:
        with pytest.raises(ValueError):
            Sheet.model_validate(
                dict(
                    snapshot().sheet.model_dump(),
                    feature_choices=dict(program=fc.PROGRAM, picks=picks),
                )
            )


def observed_features(classes, level, picks, program=None):
    from apps.live_control_server.services import feature_choices as fc
    from application_state.player_sheets import FeatureChoices

    record = snapshot(classes, level)
    record.sheet.feature_choices = FeatureChoices(
        program=program or fc.PROGRAM, picks=picks
    )
    return record


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_earned_decisions_and_local_upgrades():
    a = {"cleric_blessed_strikes": ["cleric_potent_spellcasting"]}
    b = {"druid_elemental_fury": ["druid_potent_spellcasting"]}
    for track, other, threshold, own, foreign in [
        ("Cleric", "Druid", 14, a, b),
        ("Druid", "Cleric", 15, b, a),
    ]:
        for rank in range(7, 21):
            classes = f"{track} {rank} / {other} 1" if rank < 20 else f"{track} 20"
            total = min(20, rank + 1)
            record = observed_features(classes, total, own)
            progression.validate_choices(record.sheet)
            saved, blank = progression.compare_progression(
                [record, snapshot(classes, total)]
            )
            for view in [saved, blank]:
                scopes = view["progression"]["milestones"]
                entries = scopes[track.lower()]["entries"]
                assert [e["choices"] for e in entries if "choices" in e] == [
                    None,
                    ["Potent Spellcasting"] if view is saved else None,
                ]
                assert [e["level"] for e in entries if "improvements" in e] == (
                    [threshold] if view is saved and rank >= threshold else []
                )
                assert all("_anchor" not in e and "_owner" not in e for e in entries)
            with pytest.raises(ValueError, match="feature choices"):
                progression.validate_choices(
                    observed_features(classes, total, foreign).sheet
                )
    mixed = observed_features("Druid 7 / Cleric 7", 14, {**a, **b})
    progression.validate_choices(mixed.sheet)
    for bad in [
        {"cleric_blessed_strikes": b["druid_elemental_fury"]},
        {"cleric_divine_order": ["cleric_protector"] * 2},
        {"other": ["other"]},
    ]:
        with pytest.raises(ValueError, match="feature choices"):
            progression.validate_choices(
                observed_features("Druid 7 / Cleric 7", 14, bad).sheet
            )
    with pytest.raises(ValueError, match="feature choices"):
        progression.validate_choices(
            observed_features("Cleric 7", 7, a, "0" * 64).sheet
        )


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
@pytest.mark.parametrize(
    "fault",
    ["cross", "choice", "extra", "missing", "omitted", "rank", "duplicate", "wrong"],
)
def test_malformed_earned_choices_fail_locally(monkeypatch, fault):
    record = observed_features(
        "Druid 15", 15, {"druid_elemental_fury": ["druid_primal_strike"]}
    )
    actual = attack_worker.ask

    def ask(query):
        data = actual(query)
        if "alternatives" in query["rank_lookup"]:
            target = data["druid_elemental_fury"]
            if fault == "cross":
                target["track"] = "cleric"
            if fault == "choice":
                target["selected"] = None
            if fault == "extra":
                target["options"]["other"] = "Other"
            if fault == "missing":
                target["qualified"].clear()
            if fault == "omitted":
                del data["druid_primal_order"]
            if fault == "rank":
                data["druid_primal_order"]["rank"] = True
            if fault == "duplicate":
                target["selected"] *= 2
            if fault == "wrong":
                next(iter(target["qualified"].values()))["option"] = (
                    "druid_potent_spellcasting"
                )
        return data

    monkeypatch.setattr(attack_worker, "ask", ask)
    with pytest.raises(ValueError, match="feature choices"):
        progression.validate_choices(record.sheet)
    view = progression.compare_progression([record])[0]["progression"]
    assert all(
        "choices" not in e and "improvements" not in e
        for e in view["milestones"]["druid"]["entries"]
    )


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_unavailable_features_preserve_every_schedule(monkeypatch):
    calls = []
    actual = attack_worker.ask

    def ask(query):
        if "alternatives" in query["rank_lookup"]:
            calls.append(query)
            raise ApplicationStateConflictError("timeout")
        return actual(query)

    monkeypatch.setattr(attack_worker, "ask", ask)
    views = progression.compare_progression([snapshot("Cleric 6"), snapshot("Druid 6")])
    assert len(calls) == 1
    for view, owner in zip(views, ("cleric", "druid"), strict=True):
        entries = view["progression"]["milestones"][owner]["entries"]
        assert entries and all(set(e) == {"level", "title", "repeat"} for e in entries)


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_earned_menus_cover_every_level_with_no_default():
    from apps.live_control_server.services.feature_choices import PROGRAM

    for level in range(1, 21):
        for name in ("Cleric", "Druid"):
            classes = f"{name} {level}"
            row, = progression.class_options(classes, level)
            groups = row["features"]
            assert [g["rank"] for g in groups] == ([1] if level < 7 else [1, 7])
            for group in groups:
                assert group["program"] == PROGRAM and group["count"] == 1
                assert len(group["options"]) == 2 and "selected" not in group
                for key in group["options"]:
                    record = observed_features(classes, level, {group["key"]: [key]})
                    progression.validate_choices(record.sheet)
    cleric, druid = progression.class_options("Druid 7 / Cleric 6", 13)
    assert len(cleric["features"]) == 1 and len(druid["features"]) == 2
    assert "features" not in progression.class_options("Fighter 20", 20)[0]


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_earned_menu_rechecks_schedule_after_independent_eviction(monkeypatch):
    assert progression.class_options("Druid 7", 7)[0]["features"]
    progression._milestones.cache_clear()
    calls = []

    def broken(query):
        calls.append(query["rank_lookup"])
        return {"status": "invalid"}

    with monkeypatch.context() as context:
        context.setattr(attack_worker, "ask", broken)
        with pytest.raises(ValueError, match="verify class features"):
            progression.class_options("Druid 7", 7)
    assert len(calls) == 1 and calls[0]["branches"] == []
    assert progression.class_options("Druid 7", 7)[0]["features"]


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_earned_branch_menus_and_revision_compatibility():
    from apps.live_control_server.services import feature_choices as fc

    for level in range(1, 21):
        rows = progression.class_options(f"Ranger {level}", level)
        features = rows[0].get("features", [])
        assert [g["rank"] for g in features] == [r for r in [3, 7] if r <= level]
        for g in features:
            assert g["branch"] == "hunter" and "previous" not in g
            assert g["replace"] == dict(finish_short_rest="short_rest", finish_long_rest="long_rest")
            for option in g["options"]:
                record = observed_features(f"Ranger {level}", level, {g["key"]: [option]})
                with pytest.raises(ValueError, match="feature choices"):
                    progression.validate_choices(record.sheet)
                record.sheet.subclasses = {"ranger": "hunter"}
                progression.validate_choices(record.sheet)
                view, = progression.compare_progression([record])
                entries = view["progression"]["milestones"]["ranger"]["entries"]
                entry, = [e for e in entries if e["title"] == g["title"]]
                assert entry["choices"] == [g["options"][option]]
                assert set(entry["change_after"]) == {"short_rest", "long_rest"}
                record.sheet.feature_choices.program = fc.PREVIOUS
                with pytest.raises(ValueError, match="feature choices"):
                    progression.validate_choices(record.sheet)

    for classes, picks in [
        ("Cleric 7", {"cleric_blessed_strikes": ["cleric_divine_strike"]}),
        ("Druid 7", {"druid_primal_order": ["druid_warden"]}),
    ]:
        old = observed_features(classes, 7, picks, fc.PREVIOUS)
        saved = old.sheet.model_dump()
        progression.validate_choices(old.sheet)
        view, = progression.compare_progression([old])
        assert any(e.get("choices") for track in view["progression"]["milestones"].values()
                   for e in track["entries"])
        assert old.sheet.model_dump() == saved


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
@pytest.mark.parametrize("fault", ["missing", "boolean"])
def test_compare_earned_options_is_a_read_only_proposal(monkeypatch, fault):
    from apps.live_control_server.routes.players import FeatureChangeRequest
    from apps.live_control_server.services import feature_choices as fc

    prior = dict(hunter_prey_choice=["hunter_colossus_slayer"],
                 hunter_defensive_tactics=["hunter_escape_horde"],
                 cleric_divine_order=["cleric_protector"])
    proposal = dict(prior, hunter_prey_choice=["hunter_horde_breaker"],
                    hunter_defensive_tactics=["hunter_multiattack_defense"])
    facts = dict(native_world_id="test", binding_version=1, classes="Ranger 7 / Cleric 1",
                 level=8, branches={"ranger":"hunter"}, view="compare_features",
                 event="finish_short_rest", before=dict(program=fc.PROGRAM, picks=prior),
                 after=dict(program=fc.PROGRAM, picks=proposal))

    def check(**override):
        body = FeatureChangeRequest.model_validate(dict(facts, **override))
        initial = body.model_dump()
        reply = progression.compare_features(body)
        assert body.model_dump() == initial
        return reply

    for event in ["finish_short_rest", "finish_long_rest"]:
        assert check(event=event) == dict(event=event, changed=["hunter_defensive_tactics", "hunter_prey_choice"])
    for change in [
        dict(branches={}), dict(event="refresh"), dict(event="short_rest"),
        dict(classes="Ranger 6 / Cleric 2"), dict(before=facts["after"]),
        dict(after=dict(program=fc.PREVIOUS, picks=proposal)),
        dict(after=dict(program=fc.PROGRAM, picks=dict(proposal, cleric_divine_order=["cleric_thaumaturge"]))),
        dict(after=dict(program=fc.PROGRAM, picks=dict(hunter_prey_choice=["hunter_horde_breaker"]))),
    ]:
        with pytest.raises(ValueError):
            check(**change)

    ask = attack_worker.ask
    def corrupt(data):
        result = ask(data)
        if "changed" in result:
            if fault == "missing":
                del result["changed"]["hunter_defensive_tactics"]
            else:
                result["decisions"]["hunter_prey_choice"]["count"] = True
        return result
    monkeypatch.setattr(attack_worker,"ask",corrupt)
    with pytest.raises(ValueError):
        check()


def test_equipment_release():
    from apps.live_control_server.services import equipment_training as eq

    raw = (attack_worker.BUNDLE / "equipment_training.json").read_bytes()
    assert sha256(raw).hexdigest() == eq.PROGRAM


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_training_on_one_revision_preserves_overlaps_and_missing_first():
    classes = "Cleric 1 / Fighter 1"

    def case(first, answer):
        r = (
            observed_features(classes, 2, {"cleric_divine_order": [answer]})
            if answer
            else snapshot(classes, 2)
        )
        r.sheet.starting_class = first
        return r

    records = [
        case(k, a)
        for k in [None, "cleric", "fighter"]
        for a in [None, "cleric_protector", "cleric_thaumaturge"]
    ]
    before = [r.model_dump() for r in records]
    results = progression.compare_progression(records)
    assert before == [r.model_dump() for r in records]
    for i, view in enumerate(results):
        item = view["progression"]["equipment_training"]
        assert item["missing_first"] == (i < 3)
        assert item["pending"] == (["Divine Order"] if i % 3 == 0 else [])
        grants = {s: g["sources"] for g in item["groups"] for s in g["items"]}
        assert len(grants) == sum(len(g["items"]) for g in item["groups"])
        assert grants.get("Plate Armor", []) == (
            (["Cleric · Protector"] if i % 3 == 1 else [])
            + (["Fighter (first)"] if i >= 6 else [])
        )
        if i in (0, 2):
            assert not grants
        if i == 3:
            assert "Fighter (later)" in grants["Longsword"]


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_training_isolated_from_other_revisions_and_bad_responses(monkeypatch):
    from apps.live_control_server.services import feature_choices as fc

    pick = {"druid_primal_order": ["druid_warden"]}
    row = observed_features("Druid 2", 2, pick, fc.PREVIOUS)
    stale = observed_features("Druid 2", 2, pick, "0" * 64)
    good, held = [
        v["progression"] for v in progression.compare_progression([row, stale])
    ]
    assert "equipment_training" not in held
    assert any(
        "Druid · Warden" in g["sources"] for g in good["equipment_training"]["groups"]
    )

    ask = attack_worker.ask
    for bad in [
        dict(active=[]),
        dict(first=None),
        dict(pending=["unknown"]),
        dict(contributors={}),
        dict(extra=True),
        dict(active=[1]),
    ]:

        def corrupt(data):
            result = ask(data)
            if "equipment_training" in data.get("rank_lookup", {}):
                result.update(bad)
            return result

        monkeypatch.setattr(attack_worker, "ask", corrupt)
        result = progression.compare_progression([row])[0]["progression"]
        assert "equipment_training" not in result
        assert result["milestones"] == good["milestones"]
    monkeypatch.setattr(attack_worker, "ask", ask)
    assert progression.compare_progression([row])[0]["progression"] == good


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_equipment_timeout_preserves_all_feature_decisions(monkeypatch):
    records = [
        observed_features("Cleric 14", 14, {"cleric_blessed_strikes": ["cleric_potent_spellcasting"]}),
        observed_features("Druid 15", 15, {"druid_elemental_fury": ["druid_potent_spellcasting"]}),
    ]
    expected = progression.compare_progression(records)
    for view in expected:
        assert view["progression"].pop("equipment_training")["groups"]
        for scope in view["progression"]["milestones"].values():
            assert any(e.get("choices") for e in scope["entries"])
            assert any(e.get("improvements") for e in scope["entries"])
            assert all("_owner" not in e and "_anchor" not in e for e in scope["entries"])
    calls = []
    ask = attack_worker.ask

    def timeout(data):
        if "equipment_training" in data.get("rank_lookup", {}):
            calls.append(data)
            raise ApplicationStateConflictError("timeout")
        return ask(data)

    monkeypatch.setattr(attack_worker, "ask", timeout)
    assert progression.compare_progression(records) == expected
    assert len(calls) == 1


def test_ranked_selection_release():
    from apps.live_control_server.services import ranked_selection as rs

    raw = (attack_worker.BUNDLE / "ranked_selection.json").read_bytes()
    assert sha256(raw).hexdigest() == rs.PROGRAM


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_ranked_options_use_local_rank_and_training():
    specs = {
        "Fighter": (38, 1, (4, 10, 16), 3),
        "Barbarian": (28, 1, (4, 10), 2),
        "Rogue": (19, 2, (), 2),
        "Paladin": (38, 2, (), 2),
        "Ranger": (38, 2, (), 2),
    }
    for track, (size, changes, gains, initial) in specs.items():
        rows = [snapshot(f"{track} {level}", level) for level in range(1, 21)]
        for level, view in enumerate(progression.compare_progression(rows), 1):
            (menu,) = view["progression"]["equipment_choices"]
            assert menu["title"] == "Weapon Mastery"
            assert menu["track"] == track.lower()
            assert menu["maximum"] == changes and menu["after"] == "long_rest"
            assert menu["limit"] == initial + sum(level >= gain for gain in gains)
            assert not menu["incomplete"]
            items = [v for group in menu["properties"].values() for v in group]
            assert len(set(items)) == len(items) == size
            assert "Dagger" in menu["properties"]["Nick"]

    missing = snapshot("Rogue 7 / Fighter 3", 10)
    first = missing.model_copy(deep=True)
    first.sheet.starting_class = "fighter"
    chosen = observed_features(
        "Cleric 1 / Rogue 2", 3, {"cleric_divine_order": ["cleric_protector"]}
    )
    party = [missing, first, chosen, snapshot("Wizard 20", 20)]
    before = [s.model_dump() for s in party]
    a, b, c, d = [v["progression"] for v in progression.compare_progression(party)]
    assert before == [s.model_dump() for s in party]
    fighter, rogue = a["equipment_choices"]
    assert fighter["limit"] == 3 and rogue["limit"] == 2
    assert not fighter["incomplete"] and rogue["incomplete"]
    assert not rogue["properties"]
    assert b["equipment_choices"][0] == fighter
    assert sum(map(len, b["equipment_choices"][1]["properties"].values())) == 38
    assert not b["equipment_choices"][1]["incomplete"]
    assert "Longsword" in c["equipment_choices"][0]["properties"]["Sap"]
    assert "equipment_choices" not in d

    full = snapshot("Paladin 1 / Cleric 1", 2)
    full.sheet.starting_class = "paladin"
    view = progression.compare_progression([full])[0]["progression"]
    assert view["equipment_training"]["pending"] == ["Divine Order"]
    (menu,) = view["equipment_choices"]
    assert sum(map(len, menu["properties"].values())) == 38
    assert not menu["incomplete"]


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_selection_refusals_preserve_training_and_other_revisions(monkeypatch):
    ask = attack_worker.ask
    records = [snapshot("Rogue 2", 2), snapshot("Fighter 8", 8)]
    clean = progression.compare_progression(records)
    for result in clean:
        assert result["progression"].pop("equipment_choices")
        assert result["progression"]["equipment_training"]["groups"]
    for fault in ("timeout", "group", "bonus", "grants", "selected", "maximum",
                  "limit", "eligible", "event", "source", "track"):
        def broken(data):
            if "ranked_selection" not in data.get("rank_lookup", {}):
                return ask(data)
            if fault == "timeout":
                raise ApplicationStateConflictError("timeout")
            result = ask(data)
            if fault == "group":
                result["groups"].clear()
            elif fault == "bonus":
                result["bonus"] += 1
            elif fault == "grants":
                result["grants"]["foreign"] = {}
            else:
                group = next(iter(result["groups"].values()))
                group[fault] = {
                    "eligible": [], "maximum": True, "limit": 42, "selected": []
                }.get(fault, "other")
            return result

        monkeypatch.setattr(attack_worker, "ask", broken)
        assert progression.compare_progression(records) == clean, fault


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_recorded_equipment_is_owned_by_source(monkeypatch):
    from application_state.player_sheets import FeatureChoices
    from apps.live_control_server.services import ranked_selection as rs

    source = snapshot("Rogue 7 / Fighter 3", 10)
    sheet = source.sheet
    sheet.starting_class = "fighter"
    assert all(r["equipment"] for r in progression.class_options(sheet.classes, 10))
    assert "equipment" not in progression.class_options("Wizard 4", 4)[0]
    left, right = progression.equipment_options(sheet)
    a, b = left["key"], right["key"]
    assert left["limit"] == 3 and right["limit"] == 2
    assert len(left["options"]) == len(right["options"]) == 38
    assert right["program"] == left["program"] == rs.PROGRAM
    dagger, axe, club = ("equipment_weapon_" + k for k in ("dagger", "battleaxe", "club"))
    assert "Dagger · Nick" == left["options"][dagger]
    good = {a: [dagger, axe, club], b: [axe, dagger]}

    def record(picks, program=rs.PROGRAM):
        sheet.equipment_choices = FeatureChoices(program=program, picks=picks)
        progression.validate_choices(sheet)

    record({b: good[b]})
    first, second = progression.compare_progression([source])[0]["progression"]["equipment_choices"]
    assert "selected" not in first and second["selected"] == ["Battleaxe", "Dagger"]
    record(good)
    first, second = progression.compare_progression([source])[0]["progression"]["equipment_choices"]
    assert first["selected"] == ["Battleaxe", "Club", "Dagger"]
    assert second["selected"] == ["Battleaxe", "Dagger"]
    for wrong in ({a: [axe]}, {b: [club, club]}, {b: [club, "extra"]}, {"missing": [axe]}):
        with pytest.raises(ValueError):
            record(wrong)
    with pytest.raises(ValueError):
        record(good, "f"*64)
    sheet.starting_class = None
    with pytest.raises(ValueError):
        record(good)
    sheet.starting_class = "fighter"
    record(good)
    ask = attack_worker.ask

    def disputed(query):
        response = ask(query)
        if "ranked_selection" in query["rank_lookup"] and response.get("grants"):
            response["grants"][axe]["sources"] = [b]
        return response

    monkeypatch.setattr(attack_worker, "ask", disputed)
    with pytest.raises(ValueError):
        record(good)
    view = progression.compare_progression([source])[0]["progression"]
    assert view.get("equipment_training") and "equipment_choices" not in view


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_unavailable_equipment_does_not_disable_other_choices(monkeypatch):
    from apps.live_control_server.services import ranked_selection as rs

    def unavailable():
        raise rs.Unverified

    monkeypatch.setattr(rs, "definition", unavailable)
    cleric, fighter = progression.class_options("Fighter 3 / Cleric 1", 4)
    assert cleric["features"] and fighter["options"]
    assert "equipment" not in fighter
    with pytest.raises(ValueError):
        progression.equipment_options(snapshot("Fighter 1", 1).sheet)


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_equipment_exchange_uses_one_context_and_each_local_limit(monkeypatch):
    from apps.live_control_server.routes.players import EquipmentChangeRequest
    from apps.live_control_server.services import ranked_selection as rs

    test = snapshot("Fighter 4 / Rogue 2", 6)
    test.sheet.starting_class = "fighter"
    left, right = progression.equipment_options(test.sheet)
    assert left["event"] == right["event"] == "finish_long_rest"
    a, b = left["key"], right["key"]
    assert (left["maximum"], right["maximum"]) == (1, 2)
    ids = sorted(set(left["options"]) & set(right["options"]))
    first = {a: ids[:4], b: ids[2:4]}
    changed = {a: ids[1:5], b: ids[:2]}

    def query(picks=changed, event=left["event"], program=rs.PROGRAM):
        return EquipmentChangeRequest(
            native_world_id="world", binding_version=1, classes=test.sheet.classes,
            level=6, starting_class="fighter", view="compare_equipment",
            event=event, before=dict(program=rs.PROGRAM, picks=first),
            after=dict(program=program, picks=picks),
        )

    body = query()
    original = body.model_dump()
    assert progression.compare_equipment(body) == dict(event=body.event, changed=[a, b])
    assert body.model_dump() == original
    for bad in [
        query(first), query({a: ids[2:6], b: ids[:2]}), query({b: ids[:2]}),
        query({a: ids[:3], b: ids[:2]}), query(event="finish_short_rest"),
        query(program="0"*64),
    ]:
        with pytest.raises(ValueError):
            progression.compare_equipment(bad)

    ask = attack_worker.ask

    def missing_owner(data):
        result = ask(data)
        if data["rank_lookup"].get("ranked_selection", {}).get("exchange"):
            result["grants"][ids[1]]["sources"] = [b]
        return result

    monkeypatch.setattr(attack_worker, "ask", missing_owner)
    with pytest.raises(ValueError):
        progression.compare_equipment(body)


def test_option_contributions_release():
    artifact = (attack_worker.BUNDLE / "option_contributions.json").read_bytes()
    assert sha256(artifact).hexdigest() == (
        "f742f39c5687650431546f82ff5da01be95a08885b80649a47a4b698c22b500b"
    )


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_qualified_grants_use_separate_owners():
    ranks = [["cleric", 1], ["druid", 1]]
    entries = [["cleric_divine_order", ["cleric_thaumaturge"]],
               ["druid_primal_order", ["druid_magician"]]]

    def ask(picks):
        return attack_worker.ask(dict(rank_lookup=dict(
            ranks=ranks, total=2, contributions=dict(
                branches=[], picks=picks, scores={"wisdom": 16},
            ),
        )))

    both = ask(entries)
    assert both["limits"] == {"cleric": 4, "druid": 3}
    for entry in entries:
        key = entry[1][0]
        effect = both["effects"][key]
        assert effect["check"]["bonus"] == 3
        assert ask([entry]) == dict(
            limits={effect["track"]: both["limits"][effect["track"]]},
            effects={key: effect},
        )
    assert ask(entries * 2) == {"status": "invalid"}
    assert ask([]) == {"limits": {}, "effects": {}}
