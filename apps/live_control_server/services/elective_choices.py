"""Present eligible selections for a private sheet. Rust evaluates each window."""

from hashlib import sha256
import json

from application_state.errors import ApplicationStateConflictError
from . import attack_worker, training_grants, score_history
from . import starting_skills
from .action_economy import ranks_for
from .progression import _ATTRIBUTES, compare_path

_PROGRAM = "e49fcd25b4f98c9573ed1cef3ca575ec9fcd7eee673756396fbd79c07003b472"
_REVIEW = "Review feats for this class, level, subclass, species and background."
_UNAVAILABLE = "Feat choices unavailable. Retry or keep the printed sheet."


def _profile():
    try:
        raw = (attack_worker.BUNDLE / "elections.json").read_bytes()
    except OSError:
        raise ValueError(_UNAVAILABLE) from None
    if sha256(raw).hexdigest() != _PROGRAM:
        raise ValueError(_UNAVAILABLE)
    port = json.loads(raw)["ports"]["elections"]
    if port["grants"] != training_grants._PROGRAM:
        raise ValueError(_UNAVAILABLE)
    return port


def _context(sheet):
    path = getattr(sheet, "class_path", None)
    ranks = ranks_for(dict(classes=sheet.classes, level=sheet.level))
    if path is None:
        if len(ranks) > 1:
            raise ValueError(
                "Record the level order in Class choices before choosing feats."
            )
        return training_grants.menu(sheet), None, None
    if path.order[0] != sheet.starting_class:
        raise ValueError("Review the starting class and level order.")
    if sheet.starting_scores is not None:
        raise ValueError(
            "Mixed-class increases cannot yet be derived from starting scores."
        )
    timeline = compare_path(sheet.classes, sheet.level, path)
    owner = sheet.starting_class
    _, _, domain = starting_skills.context_for(owner, sheet.background)
    # Skills and HP have separate qualification paths. Do not feed
    # these mixed selections into their single-track projections.
    menu = dict(owner=owner, domain=domain, electives={})
    route = dict(
        ranks=sorted(ranks.items()),
        order=path.order,
        branches=sorted(sheet.subclasses.items()),
    )
    return menu, route, timeline["steps"]


def _label(award, rank, steps):
    if type(rank) is not int or rank < 0:
        raise ValueError(_UNAVAILABLE)
    if not steps or not rank:
        if rank not in award.get("ranks", [0]):
            raise ValueError(_UNAVAILABLE)
        return award["label"]
    if rank > len(steps):
        raise ValueError(_UNAVAILABLE)
    _, track, local, _ = steps[rank - 1]
    if track != award.get("track") or local not in award.get("ranks", []):
        raise ValueError(_UNAVAILABLE)
    return f"{track.title()} {local} · {award['label']}"


def _decision(port, row, known, steps=None):
    if type(row) is not dict or set(row) != {
        "id",
        "label",
        "allowed",
        "unresolved",
        "alternative",
    }:
        raise ValueError(_UNAVAILABLE)
    source, rank = row["id"]
    award = port["awards"][source]
    if (
        type(rank) is not int
        or award["label"] != row["label"]
        or award.get("alternative") != row["alternative"]
    ):
        raise ValueError(_UNAVAILABLE)
    if known and rank != known.rank:
        raise ValueError(_REVIEW)
    choices = []
    for key, item in row["allowed"].items():
        candidate = port["options"][key]
        if (
            candidate["label"] != item["label"]
            or not isinstance(item["variants"], list)
            or bool(candidate["variants"]) != bool(item["variants"])
            or not set(item["variants"]) <= set(candidate["variants"])
        ):
            raise ValueError(_UNAVAILABLE)
        choices.append(
            dict(key=key, label=candidate["label"], variants=item["variants"])
        )
    if alt := row["alternative"]:
        choices.append(dict(key=alt, label=_alternative(award, alt), variants=[]))
    missing = []
    for key, gate in row["unresolved"].items():
        option = port["options"][key]
        if (
            gate["minimum"] != option["minimum"]
            or not gate["missing"]
            or not set(gate["missing"]) <= set(option["any_axis"])
            or key in row["allowed"]
        ):
            raise ValueError(_UNAVAILABLE)
        missing.append(
            dict(
                label=option["label"],
                minimum=gate["minimum"],
                axes=[k for k, v in _ATTRIBUTES.items() if v in gate["missing"]],
            )
        )
    return dict(
        source=source,
        rank=rank,
        label=_label(award, rank, steps),
        allowed=choices,
        missing=missing,
    )


def _alternative(award, key):
    return key.removeprefix(award["owner"] + "_").replace("_", " ").title()


def _present(port, menu, domain, chosen, result, checking, steps=None):
    if type(result) is not dict or "obtained" not in result:
        raise ValueError(_UNAVAILABLE)
    fixed = port["awards"][domain]
    expected = [[domain, 0, fixed["choice"], fixed.get("variant")], *chosen]
    if json.dumps(expected) != json.dumps(result["obtained"]):
        raise ValueError(_UNAVAILABLE)
    rows = []
    training = []
    for source, rank, key, variant in expected:
        award = port["awards"][source]
        label = (
            _alternative(award, key)
            if key == award.get("alternative")
            else port["options"][key]["label"]
        )
        rows.append(
            dict(
                source=_label(award, rank, steps),
                rank=rank,
                label=label,
                variant=variant,
            )
        )
        if key in menu["electives"]:
            training.append([key, rank, f"{source}@{rank}"])
    view = dict(feats=rows, electives=training)
    if set(result) == {"obtained", "next"}:
        view["next"] = _decision(port, result["next"], checking, steps)
    elif checking:
        raise ValueError(_REVIEW)
    elif (
        set(result) == {"obtained", "pending_branch"}
        and type(result["pending_branch"]) is int
    ):
        view["pending_branch"] = result["pending_branch"]
    elif set(result) != {"obtained", "complete"} or result["complete"] is not True:
        raise ValueError(_UNAVAILABLE)
    return view


def inspect(sheet, checking=None):
    if not sheet.species.strip():
        raise ValueError("Enter the species before choosing feats.")
    menu, path, steps = _context(sheet)
    owner, domain = menu["owner"], menu["domain"]
    port = _profile()
    species = sheet.species.strip()
    identity = dict(program=_PROGRAM, owner=owner, domain=domain, species=species)
    historical = score_history.active(sheet)
    if historical:
        identity["advances"] = score_history._PROGRAM
    record = sheet.elective_choices
    if (path is None and set(sheet.subclasses) - {owner}) or (
        record and record.model_dump(exclude={"choices", "gains"}) != identity
    ):
        raise ValueError(_REVIEW)
    origins = {
        v["owner"]
        for v in port["awards"].values()
        if v["kind"] == "origin" and v["label"].casefold() == species.casefold()
    }
    if len(origins) > 1:
        raise ValueError(_REVIEW)
    picks = record.choices if record else []
    chosen = [[p.source, p.rank, p.choice, p.variant] for p in picks]
    observations = [
        [p.rank, {_ATTRIBUTES[k]: v for k, v in p.scores.items()}]
        for p in [*picks, *([checking] if checking else [])]
        if p.scores
    ]
    query = dict(
        owner=owner,
        level=sheet.level,
        background=domain,
        branch=sheet.subclasses.get(owner),
        lineage=next(iter(origins), None),
        observations=observations,
        chosen=chosen,
    )
    if path:
        query.pop("branch")
        query["path"] = path
    if historical:
        if checking:
            raise ValueError(_REVIEW)
        result, allocations, history = score_history.replay(
            sheet, query, picks, _PROGRAM
        )
    else:
        if (record and record.gains is not None) or any(p.increase for p in picks):
            raise ValueError(_REVIEW)
        result = attack_worker.ask({"elective_choices": query})
    if result == {"status": "invalid"}:
        raise ValueError(_REVIEW)
    try:
        view = _present(port, menu, domain, chosen, result, checking, steps)
    except (TypeError, KeyError, AttributeError, IndexError, ValueError) as exc:
        if str(exc) == _REVIEW:
            raise
        raise ValueError(_UNAVAILABLE) from None
    if historical:
        for option in view.get("next", {}).get("allowed", []):
            option.update(allocations.get(option["key"], {}))
        labels = {row["rank"]: row["label"] for row in view["feats"]}
        for event in history["changes"]:
            if event["label"] is None:
                event["label"] = labels[event["rank"]]
        view["advancement"] = history
    return dict(identity=identity, origin=bool(origins), **view)


def begin(sheet, checking):
    view = inspect(sheet, checking)
    # Warn before the UI locks class choices. The worker still verifies
    # the exact award, branch and all prior selections on every request.
    if sheet.elective_choices is None:
        path = getattr(sheet, "class_path", None)
        order = path.order if path else [view["identity"]["owner"]] * sheet.level
        pending = {
            (a["track"], rank)
            for a in _profile()["awards"].values()
            if a["kind"] == "rank" and a["track"] != a["owner"]
            for rank in a["ranks"]
        }
        levels = {}
        for i, track in enumerate(order, 1):
            levels[track] = levels.get(track, 0) + 1
            if track not in sheet.subclasses and (track, levels[track]) in pending:
                raise ValueError(
                    f"Select a subclass in Class choices first. Level {i} depends on it."
                )
    return view


def comparison(sheet):
    view = inspect(sheet)
    if "next" in view or "pending_branch" in view:
        raise ValueError(_REVIEW)
    if sheet.starting_skills:
        grants = sheet.starting_skills.grants
        selected = [
            [a.source, a.rank, a.witness]
            for a in (grants.awards if grants else [])
            if a.witness
        ]
        if sorted(selected) != sorted(view["electives"]):
            raise ValueError("Choose training again to match these feats.")
    return {k: view[k] for k in ("feats", "advancement") if k in view}


def validate(sheet):
    if sheet.elective_choices is not None:
        try:
            comparison(sheet)
        except ApplicationStateConflictError:
            raise ValueError(_UNAVAILABLE) from None
