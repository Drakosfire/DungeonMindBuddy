"""Offline integration control. Run with the pinned Gold artifact and composition-probe."""

from pathlib import Path
from argparse import ArgumentParser
from apps.live_control_server.services.player_inventory.lighting import sources
from apps.live_control_server.services.player_inventory.projection import (
    Observation,
    project,
)
import runpy

GOLD = "fab956d3ce17ed9890080eed09e57c6f37790e9d981878c092abd7f62031ebc5"


def verify(gold, probe, bundle):
    from semantic_lifting.gold_space import read_gold
    from semantic_lifting.common_program import compile_all
    from semantic_lifting.reviewed import require
    from scripts.common_replay import batch
    from evals.semantic_lifting.srd_effects.composition.areas.behavior import request
    from evals.semantic_lifting.srd_effects.composition.linked.light import (
        controls,
        sample,
    )

    fixtures = runpy.run_path(
        str(Path(__file__).resolve().parents[1] / "tests/test_player_inventory.py")
    )
    assertion, world = fixtures["assertion"], fixtures["world"]
    graph, units = read_gold(gold.read_bytes(), GOLD)
    programs, _ = compile_all(graph, units)
    control = "spell_light"
    spec = programs[control]["program"]
    require(not spec["held"], "control unavailable")
    owners = graph.links(control, "has_rule")
    roles = {
        e.get("role"): e["object"]
        for e in graph.edges
        if e["subject"] in owners and e["predicate"] == "uses_concept"
    }
    vision = spec["ports"]["subscriptions"]["light"]["vision"]
    checks = controls()[control][0]
    # Observe beyond the control lamp's reach so only an external item can illuminate.
    rows = world() + [
        assertion("b", "b", "classification", "item"),
        assertion("bottle", "pc", "holds", "b", 5, "a"),
        assertion("fey", "f", "classification", "creature"),
        assertion("in", "b", "contains", "f", 5, "a"),
    ]

    def items(reviews):
        return project(rows, "pc", "a", None, None, reviews)

    item = next(i for i in items([]) if i["key"] == "graph:i")

    def observe(distance, *, state="carried", darkvision=False, **kw):
        light = dict(band="dim", exposure="exposed", magical=False, feet=5) | kw
        decision = Observation(
            session=7, note="GM clarification", state=state, light=light
        )
        reviews = [
            dict(
                version=1,
                key=item["key"],
                name=item["name"],
                basis=item["basis"],
                observation=decision.model_dump(),
            )
        ]
        inventory = items(reviews)
        require(
            {i["key"] for i in inventory} == {"graph:i", "graph:b"},
            "unsupported creature grant",
        )
        other = sources(
            inventory,
            scope=["world", "native", 1, "a", "pc"],
            distances={item["key"]: distance},
            roles=roles,
            vision=vision,
        )
        return sample(feet=60, other=other, within_darkvision=darkvision)

    events = [
        observe(5, band="unknown"),
        observe(5),
        observe(6),
        observe(1, exposure="covered"),
        observe(1, state="stored"),
        observe(5, darkvision=True),
        observe(5, band="bright"),
        observe(1, state="consumed"),
    ]
    q = request(control, checks | dict(events=events), spec["level"])
    (result,) = batch(dict(probe=probe, bundle=bundle), {control: spec}, cases=[q])
    trace = result["result"]["trace"]
    require(
        [r["ambient"] for r in trace]
        == [
            "Darkness",
            "Dim Light",
            "Darkness",
            "Darkness",
            "Darkness",
            "Dim Light",
            "Bright Light",
            "Darkness",
        ],
        "ambient mismatch",
    )
    require(trace[5]["perceived"] == "Bright Light", "darkvision mismatch")
    print("8 illumination samples passed. One container, no creature grant.")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for arg in ("gold", "probe", "bundle"):
        parser.add_argument(arg, type=Path)
    verify(**vars(parser.parse_args()))
