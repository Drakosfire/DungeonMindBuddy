"""Cross-check the worker's observed decisions against its sealed menu and schedule."""

from functools import lru_cache
from hashlib import sha256
import json

from pydantic import BaseModel, PositiveInt, ValidationError

from . import attack_worker


PROGRAM = "b9c00f26b6e3ef78370a5e8e38a76fe7d57ae979d7c8798c7bd73c8901c3bc2f"
PREVIOUS = "cf5cd818124bcef72c0fbfcc3f3cf61b8b734413b7f9f86f7ceac247555d0f75"
# The old four groups have identical owners, picks, anchors and consequences.
_FIXED = "c1c5f5cc5be3a1f29c36734fafad2b7e9f744f6396c19ad02fa1d943c46129c8"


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
    replace: dict[str, str] | None = None


@lru_cache(maxsize=1)
def _groups():
    # Only the released definitions are public. Never cache a character's answer.
    try:
        raw = (attack_worker.BUNDLE / "alternatives.json").read_bytes()
    except OSError as exc:
        raise Unverified from exc
    if sha256(raw).hexdigest() != PROGRAM:
        raise Unverified
    groups = json.loads(raw)["ports"]["alternatives"]["groups"]
    fixed = {k: v for k, v in groups.items() if "replace" not in v}
    if (
        sha256(
            json.dumps(fixed, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        != _FIXED
    ):
        raise Unverified
    return groups


def branch_menus(ranks):
    levels = dict(ranks)
    return sorted(
        {
            (g["track"], g["owner"])
            for g in _groups().values()
            if g["track"] != g["owner"] and levels.get(g["track"], 0) >= g["rank"]
        }
    )


def verify_program(record):
    """Allow earlier observations only for the unchanged, sealed groups."""
    picks = record.picks
    if record.program != PROGRAM:
        if record.program != PREVIOUS or any(
            k not in _groups() or "replace" in _groups()[k] for k in picks
        ):
            raise Unverified


def resolve(ranks, total, branches, milestones, record=None):
    """Require a complete and consistent answer before displaying any part of it."""
    picks = record.picks if record is not None else {}
    if record is not None:
        verify_program(record)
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
            or row.replace != rule.get("replace")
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
        if row.replace:
            entries[rule["anchor"]]["change_after"] = list(row.replace.values())
        for k, q in row.qualified.items():
            entries[rule["consequences"][k]["anchor"]].setdefault(
                "improvements", []
            ).append(row.options[q.option])
    return decisions


def compare(ranks, total, branches, milestones, event, before, after):
    """A hypothetical event is not a rest record or authority to edit a sheet."""
    if before.program != PROGRAM or after.program != PROGRAM:
        raise Unverified
    old = resolve(ranks, total, branches, milestones, before)
    new = resolve(ranks, total, branches, milestones, after)
    changed = {}
    for key, choice in new.items():
        a, b = old[key].selected, choice.selected
        if a == b:
            continue
        if not a or not b or event not in (choice.replace or {}):
            raise Unverified
        changed[key] = dict(before=a, after=b, source=choice.replace[event])
    if not changed:
        raise Unverified
    result = attack_worker.ask(
        {
            "rank_lookup": dict(
                ranks=ranks,
                total=total,
                alternatives=dict(
                    branches=sorted(branches.items()),
                    event=event,
                    before=sorted(before.picks.items()),
                    after=sorted(after.picks.items()),
                ),
            )
        }
    )
    # Python compares True equal to 1. Check types again on the comparison reply.
    if not isinstance(result, dict) or not isinstance(result.get("decisions"), dict):
        raise Unverified
    try:
        for row in result["decisions"].values():
            _Decision.model_validate(row)
    except ValidationError as exc:
        raise Unverified from exc
    expected = {k: v.model_dump(exclude_unset=True) for k, v in new.items()}
    if result != dict(event=event, changed=changed, decisions=expected):
        raise Unverified
    return dict(event=event, changed=sorted(changed))
