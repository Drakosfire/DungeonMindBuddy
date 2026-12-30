"""Read positive class training for the authorized revision. No inventory authority."""

from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
import json

from pydantic import BaseModel, ValidationError

from . import attack_worker
from .feature_choices import Unverified


PROGRAM = "9254d935f41fee0ed034ea889beb890f6df10cb8dbcf4223a483332875587877"


class _Grants(BaseModel, strict=True, extra="forbid"):
    first: str | None
    active: list[str]
    pending: list[str]
    contributors: dict[str, list[str]]


@lru_cache(maxsize=1)
def _definition():
    try:
        raw = (attack_worker.BUNDLE / "equipment_training.json").read_bytes()
    except OSError as exc:
        raise Unverified from exc
    if sha256(raw).hexdigest() != PROGRAM:
        raise Unverified
    return json.loads(raw)["ports"]["equipment_training"]


def initial(track):
    """Only unconditional starting grants for an unbranched single track."""
    return {
        item
        for scope in _definition()["scopes"].values()
        if scope["phase"] == "initial" and scope["track"] == track
        for item in scope["items"]
    }


def project(ranks, total, sheet, decisions):
    """Check the returned sources against the sealed program and validated decisions."""
    port = _definition()
    first = ranks[0][0] if len(ranks) == 1 else sheet.starting_class
    picks = sorted((k, d.selected) for k, d in decisions.items() if d.selected)
    observation = {
        "first": first,
        "branches": sorted(sheet.subclasses.items()),
        "picks": picks,
    }
    data = attack_worker.ask(
        {
            "rank_lookup": {
                "ranks": ranks,
                "total": total,
                "equipment_training": observation,
            }
        }
    )
    try:
        grants = _Grants.model_validate(data)
    except ValidationError as exc:
        raise Unverified from exc
    tracks = dict(ranks)
    names = {}
    pending = {}
    expected = defaultdict(list)
    for key, scope in sorted(port["scopes"].items()):
        track = scope["track"]
        if track not in tracks:
            continue
        label = track.capitalize()
        if scope["phase"] == "choice":
            group = scope["group"]
            row = decisions.get(group)
            if row is None:
                continue
            if row.selected is None:
                pending[group] = row.title
                continue
            if key not in row.selected:
                continue
            label += " · " + row.options[key]
        else:
            if first is None or (scope["phase"] == "initial") != (track == first):
                continue
            if len(tracks) > 1:
                label += " (first)" if track == first else " (later)"
        names[key] = label
        for item in scope["items"]:
            expected[item].append(key)
    if (
        grants.first != first
        or grants.active != sorted(names)
        or grants.pending != sorted(pending)
        or grants.contributors != expected
    ):
        raise Unverified

    # Collapse identical contributor sets so an overlapping grant still lists an item once.
    groups = defaultdict(list)
    for item, sources in grants.contributors.items():
        row = port["items"][item]
        groups[row["kind"], row["category"], tuple(names[s] for s in sources)].append(
            row["label"]
        )
    view = dict(
        missing_first=first is None,
        pending=[pending[g] for g in grants.pending],
        groups=[
            dict(
                kind=kind, category=category, sources=list(sources), items=sorted(items)
            )
            for (kind, category, sources), items in sorted(groups.items())
        ],
    )
    return view, observation, grants.contributors.keys()
