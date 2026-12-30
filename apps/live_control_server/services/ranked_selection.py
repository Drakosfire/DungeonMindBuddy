"""Project the earned equipment menus separately from possession and use."""

from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
import json

from pydantic import BaseModel, ValidationError

from . import attack_worker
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
    selected: None


class _Result(BaseModel, strict=True, extra="forbid"):
    bonus: int
    groups: dict[str, _Group]
    grants: dict
    changed: list


def project(ranks, current, training, trained):
    port = definition()
    tracks = dict(ranks)
    earned = {
        k: g
        for k, g in port["groups"].items()
        if tracks.get(g["track"], 0) >= g["rank"]
    }
    if not earned:
        return []
    reply = attack_worker.ask(
        {
            "rank_lookup": {
                "ranks": ranks,
                "total": current["total"],
                "ranked_selection": {"training": training, "selections": []},
            }
        }
    )
    try:
        answer = _Result.model_validate(reply)
    except ValidationError as exc:
        raise Unverified from exc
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
            or row.track != track
            or row.limit != grant["limits"][rank]
            or row.maximum != grant["changes"][rank]
            or row.source != grant["source"]
            or row.event != grant["event"]
            or row.eligible
            != [item for item in grant["items"] if not restricted or item in trained]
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
