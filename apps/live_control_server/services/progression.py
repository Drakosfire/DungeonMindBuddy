"""Enrich authorized saved revisions for comparison only. Never a grant source."""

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
        except _Unsupported:
            continue
        except ApplicationStateConflictError:
            # Avoid repeated startup timeouts on the rest of this roster.
            available = False
            continue
    return result
