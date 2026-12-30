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


def _query(ranks, total, training, selections, *, exchange=None):
    reply = attack_worker.ask(
        {
            "rank_lookup": {
                "ranks": ranks,
                "total": total,
                "ranked_selection": {
                    "training": training, "selections": selections,
                    **({"exchange": exchange} if exchange is not None else {}),
                },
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


def earned_tracks(tracks):
    return {g["track"] for g in _earned(tracks).values()}


def _checked(ranks, total, bonus, training, trained, picks):
    tracks = dict(ranks)
    port = definition()
    earned = _earned(tracks)
    if not picks.keys() <= earned.keys():
        raise Unverified
    selections = sorted((k, sorted(v)) for k, v in picks.items())
    answer = _query(ranks, total, training, selections)
    if answer.bonus != bonus or answer.groups.keys() != earned.keys() or answer.changed:
        raise Unverified
    owners = defaultdict(list)
    for key, grant in sorted(earned.items()):
        row = answer.groups[key]
        ix = tracks[grant["track"]] - 1
        if not _matches(row, grant, ix, trained):
            raise Unverified
        selected = sorted(picks[key]) if key in picks else None
        if row.selected != selected:
            raise Unverified
        if selected is None:
            continue
        if (
            len(selected) != row.limit
            or len(set(selected)) != row.limit
            or not set(selected) <= set(row.eligible)
        ):
            raise Unverified
        for item in selected:
            owners[item].append(key)
    if answer.grants.keys() != owners.keys() or any(
        grant.sources != owners[item] or grant.definition != port["options"][item]
        for item, grant in answer.grants.items()
    ):
        raise Unverified
    return answer


def compare(ranks, current, training, trained, event, before, after):
    """Verify an exchange without recording a rest or mutating the choices."""
    if (
        before.program != PROGRAM
        or after.program != PROGRAM
        or before.picks.keys() != after.picks.keys()
    ):
        raise Unverified
    total, bonus = current["total"], current["bonus"]
    old = _checked(ranks, total, bonus, training, trained, before.picks)
    new = _checked(ranks, total, bonus, training, trained, after.picks)
    changed = []
    for key in sorted(before.picks):
        start, proposed = old.groups[key], new.groups[key]
        additions = set(proposed.selected) - set(start.selected)
        if not additions:
            continue
        if start.event != event or len(additions) > start.maximum:
            raise Unverified
        changed.append(key)
    if not changed:
        raise Unverified
    result = _query(
        ranks, total, training, sorted(before.picks.items()),
        exchange=dict(event=event, after=sorted(after.picks.items())),
    )
    if result != new.model_copy(update={"changed": changed}):
        raise Unverified
    return dict(event=event, changed=changed)


def qualify(tracks, total, selected, bonus):
    source = single_source(tracks)
    if source is None or not selected or len(set(selected)) != len(selected):
        return {}
    track = definition()["groups"][source]["track"]
    answer = _checked(
        tuple(tracks.items()),
        total,
        bonus,
        dict(first=track, branches=[], picks=[]),
        equipment_training.initial(track),
        {source: selected},
    )
    return {key: item.definition for key, item in answer.grants.items()}


def project(ranks, current, training, trained, record=None, *, editor=False):
    port = definition()
    tracks = dict(ranks)
    earned = _earned(tracks)
    if record is not None and (not earned or record.program != PROGRAM):
        raise Unverified
    if not earned:
        return []
    answer = _checked(
        ranks, current["total"], current["bonus"], training, trained,
        record.picks if record is not None else {},
    )

    menus = []
    for key, grant in sorted(earned.items()):
        row = answer.groups[key]
        track = grant["track"]
        titles = [
            e["title"]
            for e in current["milestones"][track]["entries"]
            if e["_owner"] == track
            and e["_anchor"] == grant["anchor"]
            and e["level"] == grant["rank"]
        ]
        restricted = grant["requires_training"]
        if len(titles) != 1:
            raise Unverified
        properties = defaultdict(list)
        for item in row.eligible:
            option = port["options"][item]
            properties[option["property"]].append(option["name"])
        coverage = current["equipment_training"]
        if editor:
            menus.append(dict(
                title=titles[0], track=track, key=key, limit=row.limit, program=PROGRAM,
                event=row.event, after=row.source, maximum=row.maximum,
                options={
                    k: port["options"][k]["name"] + " · " + port["options"][k]["property"]
                    for k in row.eligible
                },
            ))
            continue
        menus.append(
            dict(
                **({"selected": sorted(port["options"][k]["name"] for k in row.selected)}
                   if row.selected else {}),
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
