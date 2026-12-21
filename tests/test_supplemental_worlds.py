"""Use an empty disposable migrated App template for fixture readback."""

from copy import deepcopy
import json
import os
from urllib.parse import urlsplit

import pytest

from evals.buddy_benchmark.cohort_capture import APP_DSN
from evals.buddy_benchmark.disposable_database import disposable_benchmark_database
from evals.think_with_me import supplemental_worlds as worlds


def test_inventory():
    groups, fixtures = worlds.schedule("node")
    assert len(groups) == 25
    assert sum(map(len, groups.values())) == 59
    assert len([k for k in groups if k.startswith("cold:")]) == 9
    assert [r["page"] for r in groups["cross"]] == [
        "Home",
        "Build",
        "Graph",
        "Adventure Prep",
    ]
    assert groups["cross"][-1]["reload"] and groups["memory"][-1]["reload"]
    assert [r["id"] for r in groups["bridge:A"] + groups["bridge:B"]] == [
        "I01",
        "I02",
        "I03",
    ]
    assert set(fixtures) == {"standard", "missing", "ambiguous", "inaccessible"}


def test_requires_disposable_app(monkeypatch):
    monkeypatch.setenv(APP_DSN, "postgresql://127.0.0.1/ordinary")
    with pytest.raises(ValueError, match="disposable"):
        worlds.seed(dict(database="ordinary"), "memory", {})


@pytest.mark.parametrize(
    "variant", ["standard", "missing", "inaccessible", "ambiguous", "bridge", "memory"]
)
def test_campaign_records(variant, monkeypatch):
    admin = os.getenv("TWM_TEST_ADMIN")
    if not admin or not os.getenv("TWM_EMPTY_TEMPLATE"):
        pytest.skip(
            "Set TWM_TEST_ADMIN and TWM_EMPTY_TEMPLATE for a disposable App clone"
        )
    _, fixtures = worlds.schedule("node")
    with disposable_benchmark_database(
        admin, json.loads(os.environ["TWM_EMPTY_TEMPLATE"])
    ) as clone:
        monkeypatch.setenv(
            APP_DSN, urlsplit(admin)._replace(path="/" + clone["database"]).geturl()
        )
        record = worlds.seed(clone, variant, fixtures)
        worlds.verify(clone, record)
        review = record["session"]["review"]
        if variant in fixtures:
            assert (record["other"]["review"]["ended_at"] == review["ended_at"]) == (
                variant == "ambiguous"
            )
            assert bool(review["sources"]) == (variant != "missing")
            assert record["foreign"]["review"]["world_id"] != record["world"]
        else:
            assert len(review["sources"]) == 1
        if variant == "standard":
            from application_state.errors import ApplicationStateNotFoundError
            from uuid import uuid4

            for keys, replacement in [
                (("foreign", "review", "run_id"), str(uuid4())),
                (("build", "revision"), 0),
                (("active",), record["other"]["review"]["run_id"]),
                (("plan", "work_revision_id"), str(uuid4())),
            ]:
                changed = deepcopy(record)
                current = changed
                for key in keys[:-1]:
                    current = current[key]
                current[keys[-1]] = replacement
                with pytest.raises((ApplicationStateNotFoundError, ValueError)):
                    worlds.verify(clone, changed)
        damaged = deepcopy(record)
        damaged["session"]["review"]["sha256"] = "0" * 64
        with pytest.raises(ValueError, match="inventory drift"):
            worlds.verify(clone, damaged)
        with pytest.raises(ValueError, match="empty disposable"):
            worlds.seed(clone, variant, fixtures)


def test_page_inventory_and_original_binding():
    from evals.think_with_me.journey import Journey, PAGES

    groups, _ = worlds.schedule("node")
    assert {
        steps[0]["page"] for key, steps in groups.items() if key.startswith("cold:")
    } == set(PAGES)
    record = dict(
        world="test",
        active="session",
        other=dict(review=dict(title="Locks"), template=dict(encounter_id="other")),
    )
    steps = groups["cross"]
    journey = Journey(record, steps)
    assert journey.target("Adventure Run")["params"] == dict(
        world="test", mode="run", run="session"
    )
    assert journey.target("Combat Tracker")["params"]["encounter"] == "other"
    assert journey.initial["params"] == dict(world="test")
    assert journey.target("Adventure Prep", direct=False)["link"] == "Adventure"
    assert [s["reload"] for s in steps] == [False, False, False, True]


def test_reject_unrelated_origin():
    from evals.think_with_me.journey import Journey

    groups, _ = worlds.schedule("node")
    record = dict(world="test", build=dict(document_id="b", revision=2, sha256="c"))
    journey = Journey(record, groups["bridge:A"])
    saved = dict(
        work=dict(
            object_id="b",
            kind="build",
            expected_revision=2,
            expected_content_sha256="c",
        )
    )
    journey.check_origin("Build", saved)
    for invalid in (
        None,
        dict(saved, text_selection=True),
        dict(work=dict(saved["work"], expected_revision=1)),
    ):
        with pytest.raises(ValueError):
            journey.check_origin("Build", invalid)
    unbound = Journey(record, groups["cross"])
    unbound.check_origin("Build", None)
