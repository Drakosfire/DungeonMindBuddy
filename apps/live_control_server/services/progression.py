"""Enrich authorized saved revisions for comparison only. Never a grant source."""

from copy import deepcopy
from functools import lru_cache
from typing import Literal

from pydantic import BaseModel, Field, PositiveInt, ValidationError

from application_state.errors import ApplicationStateConflictError

from . import attack_worker
from .action_economy import ranks_for


class _Unsupported(Exception):
    pass


@lru_cache(maxsize=512)
def _bonus(ranks, total):
    # Cache only verified public table results in the immutable release process.
    row = attack_worker.ask({"rank_lookup": {"ranks": ranks, "total": total}})
    if (
        not isinstance(row, dict)
        or type(row.get("total")) is not int
        or row["total"] != total
        or type(row.get("bonus")) is not int
        or "status" in row
    ):
        raise _Unsupported
    return row["bonus"]


# Only translate the sheet's attribute identifiers here. All qualification
# decisions, including missing observations, come from the sealed program.
_ATTRIBUTES = {
    name[:3]: name
    for name in (
        "strength",
        "dexterity",
        "constitution",
        "intelligence",
        "wisdom",
        "charisma",
    )
}


class _Group(BaseModel, strict=True, extra="forbid"):
    mode: Literal["all", "any"]
    fields: list[str] = Field(min_length=1)
    met: bool | None


class _Entry(BaseModel, strict=True, extra="forbid"):
    minimum: int
    checks: dict[str, _Group]
    candidates: dict[str, bool | None]
    at_cap: bool


def _entry(ranks, total, abilities):
    scores = {_ATTRIBUTES[k]: v for k, v in abilities.items() if v is not None}
    if not scores:
        return None
    data = attack_worker.ask(
        {"rank_lookup": {"ranks": ranks, "total": total, "scores": scores}}
    )
    try:
        row = _Entry.model_validate(data)
    except ValidationError:
        return None
    held = dict(ranks)
    if (
        row.at_cap
        or not row.candidates
        or not held.keys() <= row.checks.keys()
        or row.candidates.keys() != row.checks.keys() - held.keys()
        or any(
            not key or not set(group.fields) <= set(_ATTRIBUTES.values())
            for key, group in row.checks.items()
        )
    ):
        return None
    return row.model_dump(exclude={"at_cap"})


class _Shared(BaseModel, strict=True, extra="forbid"):
    owners: list[str] = Field(min_length=1)
    rank: PositiveInt
    counts: list[PositiveInt | None] = Field(min_length=1)


class _Held(BaseModel, strict=True, extra="forbid"):
    owners: list[str] = Field(min_length=2)
    held: bool


class _Capacity(BaseModel, strict=True, extra="forbid"):
    shared: _Shared | _Held | None
    independent: dict[str, list[PositiveInt]]


@lru_cache(maxsize=512)
def _capacity(ranks, total):
    # Only rank coordinates are cache keys. A remaining balance is never an input.
    data = attack_worker.ask(
        {"rank_lookup": {"ranks": ranks, "total": total, "pools": True}}
    )
    try:
        row = _Capacity.model_validate(data)
    except ValidationError as exc:
        raise _Unsupported from exc
    owners = row.shared.owners if row.shared else []
    if (
        len(set(owners)) != len(owners)
        or set(owners) & row.independent.keys()
        or not (set(owners) | row.independent.keys()) <= dict(ranks).keys()
        or any(len(pair) != 2 for pair in row.independent.values())
        or isinstance(row.shared, _Held)
        and not row.shared.held
        or isinstance(row.shared, _Shared)
        and (not any(row.shared.counts) or row.shared.rank > total)
    ):
        raise _Unsupported
    return row


def _selection_block(source):
    if not isinstance(source, dict) or set(source) != {
        "ceiling",
        "cantrips",
        "prepared",
        "options",
    }:
        raise _Unsupported
    if any(
        type(source[f]) is not int or source[f] < int(f != "cantrips")
        for f in ("ceiling", "cantrips", "prepared")
    ):
        raise _Unsupported
    options = source["options"]
    if not isinstance(options, dict) or not options:
        raise _Unsupported
    seen = set()
    groups = {}
    for key, choice in options.items():
        if (
            not isinstance(key, str)
            or not key
            or not isinstance(choice, list)
            or len(choice) != 3
        ):
            raise _Unsupported
        label, tier, state = choice
        if not isinstance(label, str) or not label.strip() or label in seen:
            raise _Unsupported
        seen.add(label)
        if state in ("conflicting_classification", "missing_row"):
            if tier is not None:
                raise _Unsupported
        elif (
            state not in ("ordinary", "collection", "higher", "cantrip")
            or type(tier) is not int
            or tier < 0
            or (state == "cantrip") != (tier == 0)
            or (state == "higher") != (tier > source["ceiling"])
        ):
            raise _Unsupported
        groups.setdefault((state, tier), []).append(label)
    # Send names for inspection only. A class option cannot feed a cast request.
    return {
        **source,
        "options": [
            {"state": status, "tier": level, "names": sorted(names)}
            for (status, level), names in sorted(
                groups.items(), key=lambda i: (i[0][1] is None, i[0][1], i[0][0])
            )
        ],
    }


@lru_cache(maxsize=512)
def _selection(ranks, total, owners):
    data = attack_worker.ask(
        {"rank_lookup": {"ranks": ranks, "total": total, "selection": True}}
    )
    if (
        not isinstance(data, dict)
        or set(data) != {"sources", "otherwise"}
        or data["otherwise"] != "outside"
        or not isinstance(data["sources"], dict)
        or data["sources"].keys() != owners
    ):
        raise _Unsupported
    return {k: _selection_block(v) for k, v in data["sources"].items()}


@lru_cache(maxsize=512)
def _windows(ranks, total, owners):
    data = attack_worker.ask(
        {"rank_lookup": {"ranks": ranks, "total": total, "windows": True}}
    )
    if not isinstance(data, dict) or data.keys() != owners:
        raise _Unsupported
    if any(
        not isinstance(row, dict)
        or set(row) != {"event", "limit"}
        or row["event"] not in ("advance", "refresh")
        or row["limit"] not in ("one", "all")
        for row in data.values()
    ):
        raise _Unsupported
    return data


def compare_progression(snapshots):
    result = []
    available = True
    for record in snapshots:
        view = record.model_dump(mode="json")
        result.append(view)
        level = record.sheet.level
        if not available or level is None:
            continue
        ranks = ranks_for(view["sheet"])
        if not ranks:
            continue
        try:
            keys = tuple(sorted(ranks.items()))
            bonus = _bonus(keys, level)
            view["progression"] = {"bonus": bonus, "total": level}
            entry = _entry(keys, level, record.sheet.abilities)
            if entry:
                view["progression"]["entry"] = entry
            capacity = _capacity(keys, level)
            if capacity.shared or capacity.independent:
                view["progression"]["capacity"] = capacity.model_dump()
                owners = (
                    set(capacity.shared.owners if capacity.shared else [])
                    | capacity.independent.keys()
                )
                choices = _selection(keys, level, frozenset(owners))
                visible = deepcopy(choices)
                view["progression"]["selection"] = visible
                for key, rule in _windows(keys, level, frozenset(owners)).items():
                    visible[key]["change"] = rule.copy()
        except _Unsupported:
            continue
        except ApplicationStateConflictError:
            # Avoid repeated startup timeouts on the rest of this roster.
            available = False
            continue
    return result
