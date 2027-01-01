"""Enrich authorized saved revisions for comparison only. Never a grant source."""

from copy import deepcopy
from functools import lru_cache
from hashlib import sha256
import json
from typing import Literal

from pydantic import BaseModel, Field, PositiveInt, ValidationError

from application_state.errors import ApplicationStateConflictError
from . import option_benefits

from . import attack_worker, equipment_training, feature_choices, ranked_selection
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
    result = {k: _selection_block(v) for k, v in data["sources"].items()}
    for key, row in result.items():
        row["identified"] = data["sources"][key]["options"]
    return result


@lru_cache(maxsize=512)
def _windows(ranks, total, owners, field="windows"):
    data = attack_worker.ask(
        {"rank_lookup": {"ranks": ranks, "total": total, field: True}}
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


def _project_windows(ranks, total, choices):
    """Attach public rules to a fresh projection, never mutate cached menus."""
    groups = (
        ("windows", "change", frozenset(choices)),
        ("free_windows", "cantrip_change", frozenset(k for k, menu in choices.items() if menu["cantrips"])),
    )
    for field, label, owners in groups:
        if not owners:
            continue
        try:
            for key, rule in _windows(ranks, total, owners, field).items():
                choices[key][label] = rule.copy()
        except _Unsupported:
            continue


class _Occurrence(BaseModel, extra="forbid", strict=True):
    rank: PositiveInt
    index: int = Field(ge=0)
    anchor: str = Field(min_length=1)
    owner: str
    title: str = Field(min_length=1)
    repeat: bool


class _Schedule(BaseModel, extra="forbid", strict=True):
    at: PositiveInt
    pending: bool
    selected: str | None
    occurrences: list[_Occurrence]


@lru_cache(maxsize=512)
def _milestones(ranks, total):
    return _schedule(ranks, total, {}, {})


@lru_cache(maxsize=512)
def _domains(ranks, total):
    # Only public rank coordinates are cached, never a revision's selections.
    data = attack_worker.ask(
        {"rank_lookup": {"ranks": ranks, "total": total, "branch_options": True}}
    )
    due = {k for k, row in _milestones(ranks, total).items() if row["pending"]}
    if not isinstance(data, dict) or data.keys() != due:
        raise _Unsupported
    used = set(dict(ranks))
    for options in data.values():
        if not isinstance(options, dict) or not options:
            raise _Unsupported
        for option, label in options.items():
            if (
                type(option) is not str
                or not option.strip()
                or option in used
                or type(label) is not str
                or not label.strip()
            ):
                raise _Unsupported
            used.add(option)
    return data


def _schedule(ranks, total, selected, domains):
    if any(option not in domains.get(k, {}) for k, option in selected.items()):
        raise _Unsupported
    raw = attack_worker.ask(
        {
            "rank_lookup": {
                "ranks": ranks,
                "total": total,
                "branches": sorted(selected.items()),
            }
        }
    )
    if not isinstance(raw, dict) or raw.keys() != dict(ranks).keys():
        raise _Unsupported
    schedules = {}
    for key, level in ranks:
        try:
            row = _Schedule.model_validate(raw[key])
        except ValidationError as exc:
            raise _Unsupported from exc
        pick = selected.get(key)
        due = level >= row.at
        if (
            row.selected != pick
            or row.pending != (due and pick is None)
            or (pick is not None and not due)
        ):
            raise _Unsupported
        seen = {}
        previous = (0, 0)
        entries = []
        found = False
        for item in row.occurrences:
            position = (item.rank, item.index)
            prior = seen.get(item.anchor)
            conditional = item.owner != key
            if (
                item.rank > level
                or position < previous
                or not item.title.strip()
                or (
                    conditional
                    and (item.owner != pick or item.rank < row.at or item.repeat)
                )
                or (position == previous and not conditional)
                or item.repeat != (prior is not None)
                or (
                    prior
                    and (prior[0] >= item.rank or prior[1:] != (item.owner, item.title))
                )
            ):
                raise _Unsupported
            previous = position
            found |= conditional
            seen[item.anchor] = (item.rank, item.owner, item.title)
            entries.append(dict(level=item.rank, title=item.title, repeat=item.repeat,
                                _owner=item.owner, _anchor=item.anchor))
        if found != (pick is not None):
            raise _Unsupported
        schedules[key] = dict(level=level, pending=row.pending, entries=entries)
        if pick is not None:
            schedules[key]["selected"] = domains[key][pick]
    return schedules


class _Gain(BaseModel, extra="forbid", strict=True):
    rank: PositiveInt
    source: str
    collection: str
    owner: str
    title: str
    ceiling: PositiveInt
    count: PositiveInt
    optional: bool
    unresolved: bool
    eligible: list[str]
    chosen: None


class _Gains(BaseModel, extra="forbid", strict=True):
    pending: bool
    windows: list[_Gain] = Field(min_length=1)


def _book_gains(ranks, total, key, sheet, scope, menu):
    selected = sheet.subclasses or {}
    raw = attack_worker.ask({"rank_lookup": {
        "ranks": ranks, "total": total,
        "collection": {"source": key, "branches": sorted(selected.items())},
    }})
    try:
        row = _Gains.model_validate(raw)
    except ValidationError as exc:
        raise _Unsupported from exc
    if row.pending != scope["pending"]:
        raise _Unsupported
    # Intern repeated lists per tier. The worker decides eligibility.
    groups = {}
    gains = []
    seen = set()
    identities = {}
    for gain in row.windows:
        occurrence = (gain.rank, gain.source, gain.unresolved)
        identity = (gain.owner, gain.title, gain.collection)
        if (
            occurrence in seen
            or gain.rank > scope["level"]
            or gain.ceiling > menu["ceiling"]
            or gain.owner not in (key, selected.get(key))
            or not all(s.strip() for s in (*identity, gain.source))
            or identities.setdefault(gain.source, identity) != identity
            or not any(e["level"] <= gain.rank and e["title"] == gain.title for e in scope["entries"])
            or len(gain.eligible) != len(set(gain.eligible))
            or (gain.unresolved and (gain.eligible or not gain.optional))
            or (not gain.unresolved and len(gain.eligible) < gain.count)
        ):
            raise _Unsupported
        seen.add(occurrence)
        by_tier = {}
        for uid in gain.eligible:
            if uid not in menu["identified"]:
                raise _Unsupported
            name, tier, status = menu["identified"][uid]
            if status != "collection" or tier > gain.ceiling:
                raise _Unsupported
            by_tier.setdefault(tier, []).append(name)
        indices = [
            groups.setdefault((tier, tuple(sorted(names))), len(groups))
            for tier, names in sorted(by_tier.items())
        ]
        gains.append(dict(level=gain.rank, title=gain.title, count=gain.count,
                          optional=gain.optional, unresolved=gain.unresolved, groups=indices))
    return dict(level=scope["level"], pending=row.pending, gains=gains,
                groups=[dict(tier=tier, names=list(names)) for tier, names in groups])


class _Addition(BaseModel, extra="forbid", strict=True):
    source: str = Field(min_length=1)
    title: str = Field(min_length=1)
    owner: str = Field(min_length=1)
    rank: PositiveInt
    choice: str = Field(min_length=1)
    label: str = Field(min_length=1)


class _Additions(BaseModel, extra="forbid", strict=True):
    pending: bool
    entries: list[_Addition]


def _fixed_lists(ranks, total, sheet, milestones):
    # The worker owns eligibility. Cross-check the response against the
    # same revision's earned features before discarding internal keys.
    selected = sheet.subclasses or {}
    raw = attack_worker.ask(
        {"rank_lookup": {"ranks": ranks, "total": total, "fixed_choices": sorted(selected.items())}}
    )
    if not isinstance(raw, dict) or raw.keys() != dict(ranks).keys():
        raise _Unsupported
    result = {}
    seen = set()
    sources = {}
    for key, level in ranks:
        try:
            row = _Additions.model_validate(raw[key])
        except ValidationError as exc:
            raise _Unsupported from exc
        scope = milestones[key]
        if row.pending != scope["pending"]:
            raise _Unsupported
        groups = {}
        for item in sorted(row.entries, key=lambda entry: (entry.rank, entry.label)):
            pair = (item.source, item.choice)
            identity = (key, item.owner, item.title)
            if (
                item.rank > level
                or item.owner not in (key, selected.get(key))
                or pair in seen
                or sources.setdefault(item.source, identity) != identity
                or not all(v.strip() for v in (item.source, item.choice, item.title, item.label))
                or not any(
                    e["level"] <= item.rank and e["title"] == item.title
                    for e in scope["entries"]
                )
            ):
                raise _Unsupported
            seen.add(pair)
            groups.setdefault(item.source, dict(title=item.title, spells=[]))["spells"].append(item.label)
        if groups:
            result[key] = list(groups.values())
    return result


def _observed(ranks, total, sheet, *, saving=False):
    if sheet.starting_class is not None and sheet.starting_class not in dict(ranks):
        raise _Unsupported
    if saving or sheet.subclasses:
        # A cached public menu alone cannot validate a new revision.
        result = _schedule(ranks, total, sheet.subclasses or {}, _domains(ranks, total))
    else:
        result = deepcopy(_milestones(ranks, total))
    if sheet.starting_class is not None:
        result[sheet.starting_class]["starting"] = True
    return result


def _growth(ranks, total, abilities, first=None):
    # Lists may be sorted for display. They do not establish starting order.
    if first is not None and first not in dict(ranks):
        raise _Unsupported
    if len(ranks) == 1:
        first = ranks[0][0]
    score = abilities.get("con")
    if type(score) is not int or not 1 <= score <= 30:
        score = None
    data = attack_worker.ask(
        {
            "rank_lookup": {
                "ranks": ranks,
                "total": total,
                "growth": {"first": first, "score": score},
            }
        }
    )
    if not isinstance(data, dict) or not isinstance(data.get("pools"), dict):
        raise _Unsupported
    pools = data["pools"]
    if any(
        not isinstance(k, str)
        or not 1 <= len(k) <= 5
        or not k.isascii()
        or not k.isdecimal()
        or k.startswith("0")
        or int(k) > 65535
        or type(n) is not int
        or n <= 0
        for k, n in pools.items()
    ):
        raise _Unsupported
    # This release awards one die per level. Do not use the earned pool
    # as a recovery balance or substitute a comparison for the sheet max.
    if sum(pools.values()) != total:
        raise _Unsupported
    expected = "initial_source" if first is None else "score" if score is None else None
    if data.keys() == {"pools", "base", "hold"} and data["base"] is None:
        if data["hold"] != (expected or "fixed_below_minimum"):
            raise _Unsupported
    elif (
        expected
        or data.keys() != {"pools", "base"}
        or type(data["base"]) is not int
        or data["base"] < 1
    ):
        raise _Unsupported
    return data


class _AtEntry(BaseModel, strict=True, extra="forbid"):
    level: int
    met: bool | None
    checks: dict[str, _Group]


class _Timeline(BaseModel, strict=True, extra="forbid"):
    minimum: int
    steps: list[list[str | int]]
    entries: list[_AtEntry]


def _timeline(ranks, total, path):
    from collections import Counter

    if len(ranks) < 2 or Counter(path.order) != dict(ranks) or len(path.order) != total:
        raise _Unsupported
    facts = [
        [o.rank, {_ATTRIBUTES[k]: v for k, v in o.scores.items()}]
        for o in path.observations
    ]
    response = attack_worker.ask(
        {
            "rank_lookup": {
                "ranks": ranks,
                "total": total,
                "path": {"order": path.order, "observations": facts},
            }
        }
    )
    try:
        reply = _Timeline.model_validate(response)
    except ValidationError as exc:
        raise _Unsupported from exc
    if len(reply.steps) != total or len(reply.entries) != len(ranks) - 1:
        raise _Unsupported
    # Check the returned level and owner bindings. Never calculate permission here.
    encountered = Counter()
    for rank, (owner, step) in enumerate(zip(path.order, reply.steps, strict=True), 1):
        encountered[owner] += 1
        if (
            len(step) != 4
            or step[:3] != [rank, owner, encountered[owner]]
            or type(step[3]) is not int
        ):
            raise _Unsupported
        if rank > 1 and encountered[owner] == 1:
            at = reply.entries[len(encountered) - 2]
            if at.level != rank or at.checks.keys() != encountered.keys():
                raise _Unsupported
            for rule in at.checks.values():
                if not set(rule.fields) <= set(_ATTRIBUTES.values()) or len(
                    set(rule.fields)
                ) != len(rule.fields):
                    raise _Unsupported
    return reply.model_dump()


def class_options(classes, level):
    """Load the draft menu once, keeping each decision on its own track."""
    rows = _class_rows(classes, level)
    ranks = tuple((r["key"], r["level"]) for r in rows)
    try:
        schedule = _milestones(ranks, level)
        decisions = feature_choices.resolve(ranks, level, {}, schedule)
        # Expose conditional menus on the original request without choosing a branch.
        for track, branch in feature_choices.branch_menus(ranks):
            selected = {track: branch}
            hypothetical = _schedule(ranks, level, selected, _domains(ranks, level))
            offers = feature_choices.resolve(ranks, level, selected, hypothetical)
            decisions.update({k:d for k,d in offers.items() if d.owner == branch})
        try:
            equipment = ranked_selection.earned_tracks(dict(ranks))
        except feature_choices.Unverified:
            # Keep unrelated class menus available. A saved observation
            # still requires full validation at the save boundary.
            equipment = set()
        for row in rows:
            if row["key"] in equipment:
                row["equipment"] = True
            groups = sorted(
                ((key, d) for key, d in decisions.items() if d.track == row["key"]),
                key=lambda item: (item[1].rank, item[1].title),
            )
            if groups:
                row["features"] = [
                    dict(program=feature_choices.PROGRAM, key=key, rank=d.rank,
                         title=d.title, count=d.count, options=d.options,
                         **({"branch":d.owner} if d.track != d.owner else {}),
                         **({"replace":d.replace} if d.replace else {"previous":feature_choices.PREVIOUS}))
                    for key, d in groups
                ]
    except (_Unsupported, feature_choices.Unverified) as exc:
        raise ValueError("Couldn’t verify class features. Try again.") from exc
    return rows


def _class_rows(classes, level):
    ranks = ranks_for({"classes": classes, "level": level})
    if not ranks or level is None:
        raise ValueError(
            "Enter each class and its level. The levels must add up to the character level."
        )
    keys = tuple(sorted(ranks.items()))
    try:
        options = _domains(keys, level)
    except _Unsupported as exc:
        raise ValueError(
            "Class choices unavailable for these ranks. Check the class names and levels."
        ) from exc
    return [dict(key=k, level=n, options=options.get(k, {}).copy()) for k, n in keys]


def compare_features(body):
    rows = _class_rows(body.classes, body.level)
    ranks = tuple((r["key"], r["level"]) for r in rows)
    try:
        schedule = _schedule(ranks, body.level, body.branches, _domains(ranks,body.level))
        return feature_choices.compare(ranks,body.level,body.branches,schedule,body.event,body.before,body.after)
    except (_Unsupported, feature_choices.Unverified) as exc:
        raise ValueError("Couldn’t verify this change. Check the selected features and timing.") from exc


def compare_path(classes, level, path):
    ranks = ranks_for({"classes": classes, "level": level})
    if not ranks or level is None:
        raise ValueError("Check the classes and their levels.")
    try:
        return _timeline(tuple(sorted(ranks.items())), level, path)
    except _Unsupported as exc:
        raise ValueError(
            "Check level order and scores. Only enter relevant scores before a new class."
        ) from exc


def _equipment_context(ranks, sheet, milestones):
    decisions = feature_choices.resolve(
        ranks, sheet.level, sheet.subclasses, milestones, sheet.feature_choices
    )
    view, observation, trained = equipment_training.project(
        ranks, sheet.level, sheet, decisions
    )
    current = dict(
        milestones=milestones, equipment_training=view, total=sheet.level,
        bonus=_bonus(ranks, sheet.level),
    )
    return current, observation, trained


def recorded_equipment(sheet):
    """Resolve explicit observations again on the exact sheet being used."""
    record = sheet.equipment_choices
    if record is None:
        return {}
    try:
        rows = _class_rows(sheet.classes, sheet.level)
        ranks = tuple((row["key"], row["level"]) for row in rows)
        if sheet.starting_class is not None and len(rows) < 2:
            return {}
        milestones = _observed(ranks, sheet.level, sheet, saving=True)
        current, observation, trained = _equipment_context(ranks, sheet, milestones)
        if current["bonus"] != sheet.proficiency:
            return {}
        ranked_selection.project(ranks, current, observation, trained, record)
        options = ranked_selection.definition()["options"]
        return {
            key: options[key]
            for values in record.picks.values()
            for key in values
            if key in trained
        }
    except (_Unsupported, ValueError):
        return {}


def _equipment(ranks, sheet, milestones, *, editor=False):
    current, observation, trained = _equipment_context(ranks, sheet, milestones)
    return ranked_selection.project(
        ranks, current, observation, trained,
        None if editor else sheet.equipment_choices, editor=editor,
    )


def compare_equipment(body):
    rows = _class_rows(body.classes, body.level)
    ranks = tuple((r["key"], r["level"]) for r in rows)
    if body.starting_class is not None and len(rows) < 2:
        raise ValueError("Only multiclass sheets need a starting class.")
    try:
        milestones = _observed(ranks, body.level, body, saving=True)
        current, observation, trained = _equipment_context(ranks, body, milestones)
        return ranked_selection.compare(
            ranks, current, observation, trained, body.event, body.before, body.after
        )
    except (_Unsupported, feature_choices.Unverified) as exc:
        raise ValueError(
            "Couldn’t verify this swap. Check each class’s limit, training and rest."
        ) from exc


def equipment_options(body):
    rows = _class_rows(body.classes, body.level)
    ranks = tuple((r["key"], r["level"]) for r in rows)
    if body.starting_class is not None and len(rows) < 2:
        raise ValueError("Only multiclass sheets need a starting class.")
    try:
        milestones = _observed(ranks, body.level, body, saving=True)
        return _equipment(ranks, body, milestones, editor=True)
    except (_Unsupported, feature_choices.Unverified) as exc:
        raise ValueError("Check the class levels and training choices first.") from exc


def validate_choices(sheet):
    if (sheet.starting_class is None and not sheet.subclasses
            and sheet.class_path is None and sheet.feature_choices is None
            and sheet.equipment_choices is None):
        return
    if sheet.class_path is not None and sheet.class_path.order[0] != sheet.starting_class:
        raise ValueError("Level order must begin with the starting class.")
    try:
        rows = _class_rows(sheet.classes, sheet.level)
        ranks = tuple((row["key"], row["level"]) for row in rows)
        if sheet.starting_class is not None and len(rows) < 2:
            raise ValueError("Only multiclass sheets need a starting class.")
        milestones = _observed(ranks, sheet.level, sheet, saving=True)
        if sheet.equipment_choices is not None:
            try:
                _equipment(ranks, sheet, milestones)
            except feature_choices.Unverified as exc:
                raise ValueError("Check the number and eligibility of choices under Equipment.") from exc
        elif sheet.feature_choices is not None:
            try:
                feature_choices.resolve(ranks, sheet.level, sheet.subclasses, milestones, sheet.feature_choices)
            except feature_choices.Unverified as exc:
                raise ValueError("Review the feature choices for these classes and levels.") from exc
        if sheet.class_path is not None:
            compare_path(sheet.classes, sheet.level, sheet.class_path)
    except ApplicationStateConflictError as exc:
        raise ValueError(
            "Couldn’t verify class choices. Try again or clear them to save without them."
        ) from exc
    except _Unsupported as exc:
        raise ValueError(
            "Review Class choices. A selection does not apply to these classes or levels."
        ) from exc


class _SaveAxis(BaseModel, strict=True, extra="forbid"):
    value: int | None
    sources: dict[str, str]


class _Training(BaseModel, strict=True, extra="forbid"):
    values: dict[str, _SaveAxis]


def _training(ranks, total, sheet):
    first = ranks[0][0] if len(ranks) == 1 else sheet.starting_class
    scores = {
        _ATTRIBUTES[k]: v
        for k, v in sheet.abilities.items()
        if type(v) is int and 1 <= v <= 30
    }
    data = attack_worker.ask(
        {
            "rank_lookup": {
                "ranks": ranks,
                "total": total,
                "training": {"first": first, "scores": scores},
            }
        }
    )
    if first is None:
        if data != {"hold": "initial_source"}:
            raise _Unsupported
        return data
    if first not in dict(ranks):
        raise _Unsupported
    try:
        axes = _Training.model_validate(data).values
    except ValidationError as exc:
        raise _Unsupported from exc
    if axes.keys() != set(_ATTRIBUTES.values()):
        raise _Unsupported
    owners = {}
    result = {}
    for short, key in _ATTRIBUTES.items():
        row = axes[key]
        if (key in scores) != (row.value is not None):
            raise _Unsupported
        for source, owner in row.sources.items():
            if (
                not source.strip()
                or owner not in dict(ranks)
                or owners.setdefault(source, owner) != owner
            ):
                raise _Unsupported
        result[short] = row.model_dump()
    return {"values": result}


class _Limit(BaseModel, strict=True, extra="forbid", frozen=True):
    owner: str
    column: str = Field(min_length=1)
    capacity: PositiveInt = Field(le=65535)


@lru_cache(maxsize=512)
def _limits(ranks, total):
    # Cache only the public result for these coordinates. A remaining
    # balance is private, mutable and bound to another observation.
    raw = attack_worker.ask(
        {"rank_lookup": {"ranks": ranks, "total": total, "allowances": True}}
    )
    if not isinstance(raw, dict):
        raise _Unsupported
    result = []
    used = set()
    for key, payload in raw.items():
        try:
            row = _Limit.model_validate(payload)
        except ValidationError as exc:
            raise _Unsupported from exc
        pair = (row.owner, row.column)
        if (
            type(key) is not str
            or not key.strip()
            or row.owner not in dict(ranks)
            or not row.column.strip()
            or pair in used
        ):
            raise _Unsupported
        used.add(pair)
        result.append((key, row))
    return tuple(result)


class _CastingValues(BaseModel, strict=True, extra="forbid"):
    attack: int
    difficulty: int


class _CastingSource(BaseModel, strict=True, extra="forbid"):
    axis: str
    values: _CastingValues | None


@lru_cache(maxsize=1)
def _casting_inputs(bundle):
    try:
        raw = (bundle / "ranked_offsets.json").read_bytes()
    except OSError as exc:
        raise _Unsupported from exc
    if sha256(raw).hexdigest() != "a3496797be7cdf73d4e707dc1d60b191e79eefd76dfd73570d4f277d10a0ab41":
        raise _Unsupported
    return json.loads(raw)["ports"]["ranked_offsets"]["inputs"]


def _casting_values(keys, total, abilities, visible):
    # Compare only the source rows already present on this revision. Never
    # annotate cached choices or derive cast authority from a comparison.
    inputs = _casting_inputs(attack_worker.BUNDLE)
    scores = {_ATTRIBUTES[k]: v for k, v in abilities.items() if v is not None}
    raw = attack_worker.ask(
        {"rank_lookup": {"ranks": keys, "total": total, "offsets": scores}}
    )
    expected = inputs.keys() & dict(keys).keys()
    if not isinstance(raw, dict) or raw.keys() != visible.keys() or raw.keys() != expected:
        raise _Unsupported
    try:
        sources = {k: _CastingSource.model_validate(row) for k, row in raw.items()}
    except ValidationError as exc:
        raise _Unsupported from exc
    for key, source in sources.items():
        if source.axis != inputs[key] or (source.values is not None) != (source.axis in scores):
            raise _Unsupported
    for key, source in sources.items():
        visible[key]["casting"] = source.model_dump()


def compare_progression(snapshots):
    from .spell_rosters import comparison as rosters
    from .starting_skills import comparison
    from .elective_choices import comparison as feats

    result = []
    snapshots_with_lists = []
    comparisons = []
    elections = []
    histories = []
    additions = []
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
            try:
                view["progression"]["milestones"] = _observed(keys, level, record.sheet)
                additions.append((view["progression"], keys, record.sheet))
            except _Unsupported:
                pass
            try:
                capacity = _capacity(keys, level)
                if capacity.shared or capacity.independent:
                    view["progression"]["capacity"] = capacity.model_dump()
                    owners = (
                        set(capacity.shared.owners if capacity.shared else [])
                        | capacity.independent.keys()
                    )
                    choices = _selection(keys, level, frozenset(owners))
                    visible = {
                        owner: deepcopy({k: v for k, v in row.items() if k != "identified"})
                        for owner, row in choices.items()
                    }
                    view["progression"]["selection"] = visible
                    _project_windows(keys, level, visible)
            except _Unsupported:
                pass
            try:
                view["progression"]["growth"] = _growth(
                    keys, level, record.sheet.abilities, record.sheet.starting_class
                )
            except _Unsupported:
                pass
            try:
                view["progression"]["training"] = _training(keys, level, record.sheet)
            except _Unsupported:
                pass
            if record.sheet.spell_rosters:
                snapshots_with_lists.append((view["progression"], record.sheet))
            path = record.sheet.class_path
            if path is not None and path.order[0] == record.sheet.starting_class:
                histories.append((view["progression"], keys, path))
            if record.sheet.elective_choices is not None:
                elections.append((view["progression"], record.sheet))
            if record.sheet.starting_skills is not None:
                comparisons.append((view["progression"], record.sheet))
            if "milestones" in view["progression"]:
                try:
                    limits = _limits(keys, level)
                except _Unsupported:
                    limits = ()
                for key, row in limits:
                    source = view["progression"]["milestones"][row.owner]
                    source.setdefault("limits", {})[key] = dict(
                        column=row.column, capacity=row.capacity
                    )
        except _Unsupported:
            continue
        except ApplicationStateConflictError:
            # Avoid repeated startup timeouts on the rest of this roster.
            available = False
            continue
    # Optional comparisons must never starve other sheets of their progression.
    if available:
        try:
            for check, wanted in ((comparison, comparisons), (feats, elections), (rosters, snapshots_with_lists)):
                for current, sheet in wanted:
                    try:
                        current.update(check(sheet))
                    except ValueError:
                        continue
            for current, keys, path in histories:
                try:
                    current["class_path"] = _timeline(keys, current["total"], path)
                except _Unsupported:
                    continue
            for current, keys, sheet in additions:
                try:
                    groups = _fixed_lists(keys, current["total"], sheet, current["milestones"])
                    if groups:
                        current["fixed_lists"] = groups
                except _Unsupported:
                    continue
            for current, keys, sheet in additions:
                visible = current.get("selection", {})
                for key, source in visible.items():
                    if not any(g["state"] == "collection" for g in source["options"]):
                        continue
                    try:
                        menu = _selection(keys, current["total"], frozenset(visible))[key]
                        source["book"] = _book_gains(
                            keys, current["total"], key, sheet, current["milestones"][key], menu
                        )
                    except _Unsupported:
                        continue
            verified = []
            for current, keys, sheet in additions:
                try:
                    decisions = feature_choices.annotate(
                        keys, current["total"], sheet, current["milestones"]
                    )
                    verified.append((current, keys, sheet, decisions))
                    if sheet.feature_choices and "selection" in current:
                        scores = {_ATTRIBUTES[k]: v for k, v in sheet.abilities.items() if v is not None}
                        try:
                            option_benefits.apply(
                                keys, current["total"], sheet.subclasses, sheet.feature_choices,
                                scores, decisions, current["selection"],
                            )
                        except option_benefits.Unavailable:
                            current["benefits_unverified"] = True
                except feature_choices.Unverified:
                    if sheet.feature_choices and "selection" in current:
                        current["benefits_unverified"] = True
                    continue
            for current, keys, sheet in additions:
                if current.get("selection"):
                    try:
                        _casting_values(keys, current["total"], sheet.abilities, current["selection"])
                    except _Unsupported:
                        continue
                    except ApplicationStateConflictError:
                        # Don't retry a failed comparison for the whole roster.
                        break
            # Complete every schedule before a timeout can interrupt optional equipment.
            menus = []
            for current, keys, sheet, decisions in verified:
                try:
                    view, observation, trained = equipment_training.project(
                        keys, current["total"], sheet, decisions
                    )
                    current["equipment_training"] = view
                    menus.append((current, keys, observation, trained, sheet.equipment_choices))
                except feature_choices.Unverified:
                    continue
            for current, keys, observation, trained, record in menus:
                try:
                    choices = ranked_selection.project(keys, current, observation, trained, record)
                    if choices:
                        current["equipment_choices"] = choices
                except feature_choices.Unverified:
                    continue
        except ApplicationStateConflictError:
            pass
    for current, _, _ in additions:
        for scope in current["milestones"].values():
            for item in scope["entries"]:
                item.pop("_owner")
                item.pop("_anchor")
    return result
