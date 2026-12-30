"""Present eligible selections for a private sheet. Rust evaluates each window."""

from hashlib import sha256
import json

from application_state.errors import ApplicationStateConflictError
from . import attack_worker, training_grants, score_history
from .progression import _ATTRIBUTES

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


def _decision(port, row, known):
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
        or rank not in award.get("ranks", [0])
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
        source=source, rank=rank, label=row["label"], allowed=choices, missing=missing
    )


def _alternative(award, key):
    return key.removeprefix(award["owner"] + "_").replace("_", " ").title()


def _present(port, menu, domain, chosen, result, checking):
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
            dict(source=award["label"], rank=rank, label=label, variant=variant)
        )
        if key in menu["electives"]:
            training.append([key, rank, f"{source}@{rank}"])
    view = dict(feats=rows, electives=training)
    if set(result) == {"obtained", "next"}:
        view["next"] = _decision(port, result["next"], checking)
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
    menu = training_grants.menu(sheet)
    owner, domain = menu["owner"], menu["domain"]
    port = _profile()
    species = sheet.species.strip()
    identity = dict(program=_PROGRAM, owner=owner, domain=domain, species=species)
    historical = score_history.active(sheet)
    if historical:
        identity["advances"] = score_history._PROGRAM
    record = sheet.elective_choices
    if set(sheet.subclasses) - {owner} or (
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
        view = _present(port, menu, domain, chosen, result, checking)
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
    # The worker asks in acquisition order. Surface any later branch dependency
    # before locking the class fields for that sequence of decisions.
    if sheet.elective_choices is None:
        owner = view["identity"]["owner"]
        if owner not in sheet.subclasses:
            dependent = [
                rank
                for award in _profile()["awards"].values()
                if award.get("track") == owner and award["owner"] != owner
                for rank in award["ranks"]
                if rank <= sheet.level
            ]
            if dependent:
                raise ValueError(
                    f"Select a subclass in Class choices first. Level {min(dependent)} depends on it."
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
