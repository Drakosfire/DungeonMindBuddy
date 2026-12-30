"""Cross-check the worker's observed decisions against its sealed menu and schedule."""

from functools import lru_cache
from hashlib import sha256
import json

from pydantic import BaseModel, PositiveInt, ValidationError

from . import attack_worker


PROGRAM = "cf5cd818124bcef72c0fbfcc3f3cf61b8b734413b7f9f86f7ceac247555d0f75"


class Unverified(ValueError):
    pass


class _Qualification(BaseModel, strict=True, extra="forbid"):
    rank: PositiveInt
    option: str
    title: str


class _Decision(BaseModel, strict=True, extra="forbid"):
    track: str
    owner: str
    rank: PositiveInt
    title: str
    count: PositiveInt
    options: dict[str, str]
    selected: list[str] | None
    qualified: dict[str, _Qualification]


@lru_cache(maxsize=1)
def _groups():
    # Only the released definitions are public. Never cache a character's answer.
    try:
        raw = (attack_worker.BUNDLE / "alternatives.json").read_bytes()
    except OSError as exc:
        raise Unverified from exc
    if sha256(raw).hexdigest() != PROGRAM:
        raise Unverified
    return json.loads(raw)["ports"]["alternatives"]["groups"]


def resolve(ranks, total, branches, milestones, record=None):
    """Require a complete and consistent answer before displaying any part of it."""
    if record is not None and record.program != PROGRAM:
        raise Unverified
    picks = record.picks if record is not None else {}
    expected = {
        key: rule
        for key, rule in _groups().items()
        if rule["track"] in milestones
        and rule["rank"] <= milestones[rule["track"]]["level"]
        and rule["owner"] in (rule["track"], branches.get(rule["track"]))
    }
    if not expected and not picks:
        return {}
    data = attack_worker.ask(
        {
            "rank_lookup": {
                "ranks": ranks,
                "total": total,
                "alternatives": {
                    "branches": sorted(branches.items()),
                    "picks": sorted(picks.items()),
                },
            }
        }
    )
    if (
        not isinstance(data, dict)
        or data.keys() != expected.keys()
        or not picks.keys() <= data.keys()
    ):
        raise Unverified
    entries = {
        (track, entry["_owner"], entry["_anchor"], entry["level"]): entry
        for track, m in milestones.items()
        for entry in m["entries"]
        if not entry["repeat"]
    }
    checked = {}
    for key, rule in expected.items():
        try:
            row = _Decision.model_validate(data[key])
        except ValidationError as exc:
            raise Unverified from exc
        chosen = sorted(picks[key]) if key in picks else None
        if (
            any(
                getattr(row, k) != rule[k]
                for k in ("track", "owner", "rank", "count", "options")
            )
            or row.selected != chosen
            or (
                chosen is not None
                and (
                    len(chosen) != row.count
                    or len(set(chosen)) != row.count
                    or not set(chosen) <= row.options.keys()
                )
            )
        ):
            raise Unverified
        entry = entries.get((row.track, row.owner, rule["anchor"], row.rank))
        if not entry or entry["title"] != row.title:
            raise Unverified
        due = {
            k: q
            for k, q in rule["consequences"].items()
            if q["rank"] <= milestones[row.track]["level"]
            and q["option"] in (chosen or ())
        }
        if due.keys() != row.qualified.keys():
            raise Unverified
        for k, q in row.qualified.items():
            source = due[k]
            title = entries.get(
                (row.track, row.owner, source["anchor"], source["rank"]), {}
            ).get("title")
            if (
                q.title != title
                or q.rank != source["rank"]
                or q.option != source["option"]
            ):
                raise Unverified
        checked[key] = row
    return checked


def annotate(ranks, total, sheet, milestones):
    decisions = resolve(
        ranks, total, sheet.subclasses, milestones, sheet.feature_choices
    )
    for key, row in decisions.items():
        rule = _groups()[key]
        entries = {
            e["_anchor"]: e for e in milestones[row.track]["entries"] if not e["repeat"]
        }
        entries[rule["anchor"]]["choices"] = (
            [row.options[k] for k in row.selected] if row.selected else None
        )
        for k, q in row.qualified.items():
            entries[rule["consequences"][k]["anchor"]].setdefault(
                "improvements", []
            ).append(row.options[q.option])
