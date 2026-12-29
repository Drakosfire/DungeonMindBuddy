"""Owner-reviewed bindings to the installed Gold release. Never match by label."""

import json
from functools import cache
from hashlib import sha256
from typing import Literal
from pydantic import Field, model_validator, StrictBool
from application_state.player_sheets import Record
from ..attack_worker import BUNDLE

PIN = "52f99c9b684a6582f3d8fa8a8c8590ea71869bdea6cac0c5cb3320cc4bf4e3ff"


@cache
def bundle():
    raw = (BUNDLE / "items.json").read_bytes()
    if sha256(raw).hexdigest() != PIN:
        raise ValueError("Check the installed equipment release.")
    return json.loads(raw)


@cache
def options():
    data = bundle()
    result = {}
    for k, b in data["bindings"].items():
        ports = data["programs"][b["program"]]["ports"]
        base = dict(name=b["name"])
        if "weapon" in b:
            w = ports["offer"]["weapons"][b["weapon"]]
            ability = ports["offer"]["rules"]["bonus"]["default_ability"][
                w["delivery"].lower()
            ]
            if ammo := w.get("ammo"):
                result["ammo/" + k] = dict(
                    kind="ammo", name=ammo + " · " + b["name"], unit=ammo, weapon=k
                )
            modes = (
                ["ranged"]
                if w.get("ammo")
                else (["melee"] if w["delivery"] == "Melee" else [])
                + (["thrown"] if "Thrown" in w["traits"] else [])
            )
            result[k] = dict(
                **base,
                kind="attack",
                damage=w["kind"],
                ammo=w.get("ammo"),
                modes=modes,
                grip=2 if "Two-Handed" in w["traits"] else 1,
                abilities=ports["offer"]["rules"]["finesse"]["choices"]
                if "Finesse" in w["traits"]
                else [ability],
            )
        elif r := ports["item"].get("recovery"):
            result[k] = dict(
                **base, kind="restore", feet=r["feet"], amounts=r["amounts"]
            )
        elif light := ports["item"].get("light"):
            result[k] = dict(**base, kind="light", light=light)
    return result


def normal_distance(definition, mode):
    """A worker input for the ordinary band, never a measured position."""
    data = bundle()
    binding = data["bindings"][definition]
    offer = data["programs"][binding["program"]]["ports"]["offer"]
    weapon = offer["weapons"][binding["weapon"]]
    if mode != "melee":
        return weapon["range"]
    reach = offer["unarmed"]["range"]
    if "Reach" in weapon["traits"]:
        reach += offer["rules"]["reach"]["added_feet"]
    return reach


class Binding(Record):
    definition: str = Field(max_length=120)
    ready: StrictBool
    ability: Literal["Strength", "Dexterity"] | None = None
    trained: StrictBool | None = None
    grade: str | None = Field(default=None, max_length=40)
    rider: Literal["d4", "d6", "d8", "d10", "d12"] | None = None

    @model_validator(mode="after")
    def compatible(self):
        rule = options().get(self.definition)
        if not rule:
            raise ValueError("Unknown item definition.")
        if rule["kind"] == "attack":
            if self.trained is None or self.ability not in rule["abilities"]:
                raise ValueError("Review training and ability.")
        elif any(x is not None for x in [self.trained, self.ability, self.rider]):
            raise ValueError("No attack grant.")
        if (
            self.grade not in rule["amounts"]
            if rule["kind"] == "restore"
            else self.grade is not None
        ):
            raise ValueError("Check recovery grade.")
        return self


def prepared(item, revision):
    if (
        not item.get("available")
        or item.get("stale")
        or item.get("uncertain")
        or item["state"] != "carried"
        or not item["reviews"]
        or not item.get("quantity")
    ):
        return None
    review = item["reviews"][-1]
    value = review["observation"].get("binding")
    if (
        not value
        or review["basis"] != item["basis"]
        or review["sheet_revision"] != revision
    ):
        return None
    binding = Binding.model_validate(value)
    if binding.ready:
        return binding
