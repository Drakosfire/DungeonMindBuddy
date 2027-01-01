"""Equipment checks are advisory and keep copy identities scoped to this view."""

from types import SimpleNamespace
import os
import pytest
from pydantic import ValidationError
from fastapi import HTTPException
from apps.live_control_server.services import attack_worker
from apps.live_control_server.services.player_inventory import (
    active_items,
    benefits,
    capabilities,
)

COPY = "a" * 64
OTHER = "b" * 64
key = "magic_cloak_protection"


def request():
    return dict(
        actor="d" * 64,
        complete=True,
        active=[dict(instance=COPY, source=key)],
        ranks=[["fighter", 1]],
        total=1,
        branches=[],
    )


def check(observed, included):
    return benefits.compare(
        request(),
        SimpleNamespace(ac=13),
        benefits.Observed(observed=observed, included=included),
    )


def test_old_requests_preserve_representation_and_never_persist_use():
    args = dict(view=COPY, instance=COPY, active=[COPY], complete=True, check=None)
    assert active_items.Observation(**args).model_dump() == args
    for bad in [
        dict(complete=False),
        dict(active=[]),
        dict(check=dict(intent="observe")),
    ]:
        with pytest.raises(ValidationError):
            active_items.Observation(
                **(args | bad), benefits=dict(observed={}, included={})
            )
    with pytest.raises(ValidationError):
        benefits.Observed(observed={COPY: {"worn": 1}}, included={})


def test_inputs_cannot_select_unrelated_copy_or_provide_bonus(monkeypatch):
    monkeypatch.setattr(
        attack_worker, "ask", lambda _: pytest.fail("unexpected worker call")
    )
    assert benefits.options(request()["active"]) == {
        COPY: dict(observations=["worn"], properties=["armor_class", "saving_throw"])
    }
    assert key not in capabilities.options()
    for facts, included in [
        ({OTHER: {}}, {}),
        ({COPY: {"always": True}}, {}),
        ({}, {"armor_class": [OTHER]}),
        ({}, {"armor_class": [COPY, COPY]}),
        ({}, {"speed": []}),
    ]:
        with pytest.raises(HTTPException) as e:
            check(facts, included)
        assert e.value.status_code == 422


def test_wrong_worker_identity_and_incomplete_result_withheld(monkeypatch):
    for bad in [
        None,
        {"actor": OTHER, "hold": "capacity"},
        {"actor": "d" * 64, "hold": None, "copies": {}, "properties": {}},
    ]:
        monkeypatch.setattr(attack_worker, "ask", lambda _: bad)
        with pytest.raises(HTTPException) as e:
            check({COPY: {"worn": True}}, {"armor_class": []})
        assert e.value.status_code == 503


@pytest.mark.skipif(
    not os.environ.get("BUDDY_ATTACK_WORKER"), reason="installed worker"
)
def test_existing_totals_and_unknown_basis_with_installed_worker():
    observed = {COPY: {"worn": True}}
    result = check(observed, {"armor_class": [], "saving_throw": [COPY]})
    assert result["properties"]["armor_class"]["value"] == 14
    assert result["properties"]["saving_throw"]["value"] == 0
    assert result["copies"][COPY] == dict(decision="applies", missing=[])
    assert (
        check({}, {"armor_class": []})["properties"]["armor_class"]["reason"]
        == "observation"
    )
    assert check(observed, {})["properties"]["armor_class"]["reason"] == "basis"
    assert (
        check({COPY: {"worn": False}}, {"armor_class": []})["properties"][
            "armor_class"
        ]["value"]
        == 13
    )


@pytest.mark.parametrize(
    "facts,amount,total",
    [
        ({}, 1, 14),
        ({"worn": False}, 1, 14),
        ({"worn": True}, 2, 15),
        ({"worn": True}, 1, 15),
    ],
)
def test_bad_worker_support_never_supplies_a_total(monkeypatch, facts, amount, total):
    witness = dict(
        decision="applies",
        source=key,
        proof=capabilities.bundle()["proof"][key],
        missing=[],
    )
    row = dict(
        decision="resolved", sources={COPY: amount}, included=[], base=13, value=total
    )
    monkeypatch.setattr(
        attack_worker,
        "ask",
        lambda _: dict(
            actor="d" * 64,
            hold=None,
            copies={COPY: witness},
            properties=dict(
                armor_class=row, saving_throw=dict(decision="held", reason="basis")
            ),
        ),
    )
    with pytest.raises(HTTPException) as exc:
        check({COPY: facts}, {"armor_class": []})
    assert exc.value.status_code == 503
