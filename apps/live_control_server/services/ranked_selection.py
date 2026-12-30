"""Project the earned equipment menus separately from possession and use."""

from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
import json

from pydantic import BaseModel, ValidationError

from . import attack_worker, equipment_training
from .feature_choices import Unverified


PROGRAM = "a963ac1b389908828bee0640a618fea9370a08a3dd4556d537cc9019a4b606bd"


@lru_cache(maxsize=1)
def definition():
    try:
        raw = (attack_worker.BUNDLE / "ranked_selection.json").read_bytes()
    except OSError as exc:
        raise Unverified from exc
    if sha256(raw).hexdigest() != PROGRAM:
        raise Unverified
    return json.loads(raw)["ports"]["ranked_selection"]


class _Group(BaseModel, strict=True, extra="forbid"):
    track: str
    limit: int
    maximum: int
    event: str
    source: str
    eligible: list[str]
    selected: list[str] | None


class _Grant(BaseModel, strict=True, extra="forbid"):
    sources: list[str]
    definition: dict[str, str]


class _Result(BaseModel, strict=True, extra="forbid"):
    bonus: int
    groups: dict[str, _Group]
    grants: dict[str, _Grant]
    changed: list


def _earned(tracks):
    return {
        k: g
        for k, g in definition()["groups"].items()
        if tracks.get(g["track"], 0) >= g["rank"]
    }


def single_source(tracks):
    # Current PDF widgets carry no grant owner, starting order or branch.
    # Never assign a mixed sheet by field order.
    if len(tracks) == 1:
        earned = _earned(tracks)
        if len(earned) == 1:
            return next(iter(earned))
    return None


def _query(ranks, total, training, selections):
    reply = attack_worker.ask(
        {
            "rank_lookup": {
                "ranks": ranks,
                "total": total,
                "ranked_selection": {"training": training, "selections": selections},
            }
        }
    )
    try:
        return _Result.model_validate(reply)
    except ValidationError as exc:
        raise Unverified from exc


def _matches(row, grant, ix, trained):
    return (
        row.track == grant["track"]
        and row.limit == grant["limits"][ix]
        and row.maximum == grant["changes"][ix]
        and row.source == grant["source"]
        and row.event == grant["event"]
        and row.eligible
        == [k for k in grant["items"] if not grant["requires_training"] or k in trained]
    )


def qualify(tracks, total, selected, bonus):
    source = single_source(tracks)
    if source is None:
        return {}
    port = definition()
    grant = port["groups"][source]
    track = grant["track"]
    ix = tracks[track] - 1
    items = sorted(selected)
    if len(items) != len(set(items)) or not items:
        return {}
    answer = _query(
        tuple(tracks.items()),
        total,
        dict(first=track, branches=[], picks=[]),
        [(source, items)],
    )
    row = answer.groups.get(source)
    if (
        answer.changed
        or answer.bonus != bonus
        or answer.groups.keys() != {source}
        or not _matches(row, grant, ix, equipment_training.initial(track))
        or len(items) != row.limit
        or row.selected != items
        or not set(items) <= set(row.eligible)
        or answer.grants.keys() != set(items)
        or any(
            item.sources != [source] or item.definition != port["options"][key]
            for key, item in answer.grants.items()
        )
    ):
        raise Unverified
    return {key: item.definition for key, item in answer.grants.items()}


def project(ranks, current, training, trained):
    port = definition()
    tracks = dict(ranks)
    earned = _earned(tracks)
    if not earned:
        return []
    answer = _query(ranks, current["total"], training, [])
    if (
        answer.bonus != current["bonus"]
        or answer.groups.keys() != earned.keys()
        or answer.grants
        or answer.changed
    ):
        raise Unverified

    menus = []
    for key, grant in sorted(earned.items()):
        row = answer.groups[key]
        track = grant["track"]
        rank = tracks[track] - 1
        titles = [
            e["title"]
            for e in current["milestones"][track]["entries"]
            if e["_owner"] == track
            and e["_anchor"] == grant["anchor"]
            and e["level"] == grant["rank"]
        ]
        restricted = grant["requires_training"]
        if (
            len(titles) != 1
            or row.selected is not None
            or not _matches(row, grant, rank, trained)
        ):
            raise Unverified
        properties = defaultdict(list)
        for item in row.eligible:
            option = port["options"][item]
            properties[option["property"]].append(option["name"])
        coverage = current["equipment_training"]
        menus.append(
            dict(
                title=titles[0],
                track=track,
                limit=row.limit,
                maximum=row.maximum,
                after=row.source,
                incomplete=restricted
                and len(row.eligible) < len(grant["items"])
                and (coverage["missing_first"] or bool(coverage["pending"])),
                properties={k: sorted(v) for k, v in sorted(properties.items())},
            )
        )
    return menus
