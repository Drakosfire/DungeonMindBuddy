"""Reviewed projection into the common illumination observer's external sources.

Only call with a fresh server projection and host observations for its exact
scope. No item names, prose, casts, or grants are interpreted here.
"""

from .projection import Light, digest

# Roles on uses_concept in srd.gold/v1. The engine's light subscription
# exposes each concept as a band of its compiled vision map.
ROLES = {
    "inner_brightness": "bright_light",
    "outer_brightness": "dim_light",
    "observer_sense": "glossary_darkvision",
}


def bands(roles, vision):
    if any(roles.get(k) != v for k, v in ROLES.items()):
        raise ValueError("Unverified illumination roles")
    if vision != {"Darkness": "Dim Light", "Dim Light": "Bright Light"}:
        raise ValueError("Unsupported illumination vocabulary")
    return {"dim": vision["Darkness"], "bright": vision["Dim Light"]}


def sources(items, *, scope, distances, roles, vision):
    vocabulary = bands(roles, vision)
    result = []
    seen = set()
    for item in items:
        if (
            not item["available"]
            or item["stale"]
            or item["state"] != "carried"
            or not item["light"]
        ):
            continue
        # A line in an export can duplicate an item in the graph. Require
        # an actual item identity before emitting a persistent source.
        if item["source"] not in {"graph", "gm"} or not item["reviews"]:
            continue
        review = item["reviews"][-1]
        if (
            review["basis"] != item["basis"]
            or review["observation"]["light"] != item["light"]
        ):
            continue
        light = Light.model_validate(item["light"])
        if (
            light.band == "unknown"
            or light.magical is None
            or light.exposure != "exposed"
        ):
            continue
        key = item["key"]
        distance = distances.get(key)
        if type(distance) is not int or not 0 <= distance <= light.feet + light.additional_dim:
            continue
        if key in seen:
            raise ValueError("Duplicate item source")
        seen.add(key)
        result.append(
            dict(
                source="inventory:" + digest([scope, key]),
                kind=vocabulary[light.band if distance <= light.feet else "dim"],
                magical=light.magical,
            )
        )
    return result
