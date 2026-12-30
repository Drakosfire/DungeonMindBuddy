"""Present earned decisions. The worker owns eligibility, ordering and contributions."""

from hashlib import sha256
import json

from application_state.errors import ApplicationStateConflictError
from .action_economy import ranks_for
from .progression import compare_path
from . import attack_worker
from . import starting_skills as base

_JOINING = "49a13d8cd9237b6540b085f3d25d7b0678470e52a1deeb6c2223ab26280f72e0"
_PROGRAM = "17186cd32ad4308fcaeaf3a58850e07e6ff63a5f2301e345a0d55c751e73fff1"
_UNAVAILABLE = "Training choices unavailable. Retry or keep the recorded skills."
_REVIEW = "Review your training choices for this class, background and level."


def _profile():
    try:
        raw = (attack_worker.BUNDLE / "training_grants.json").read_bytes()
    except OSError:
        raise ValueError(_UNAVAILABLE) from None
    if sha256(raw).hexdigest() != _PROGRAM:
        raise ValueError(_UNAVAILABLE)
    profile = json.loads(raw)["ports"]["grants"]
    if profile["skills"] != base._PROGRAM:
        raise ValueError(_UNAVAILABLE)
    return profile


def context(sheet):
    path = getattr(sheet, "class_path", None)
    ranks = ranks_for(dict(classes=sheet.classes, level=sheet.level))
    if path is None:
        if len(ranks) > 1:
            raise ValueError(
                "Record the level order in Class choices before choosing skills or feats."
            )
        return (
            base._context(sheet.classes, sheet.level, sheet.background, ranked=True),
            None,
            None,
        )
    if path.order[0] != sheet.starting_class:
        raise ValueError("Review the starting class and level order.")
    timeline = compare_path(sheet.classes, sheet.level, path)
    owner = sheet.starting_class
    route = dict(
        ranks=sorted(ranks.items()),
        order=path.order,
        branches=sorted(sheet.subclasses.items()),
    )
    return base.context_for(owner, sheet.background), route, timeline


def electives(port=None):
    return {
        k: dict(label=v["label"], repeatable=v["repeatable"])
        for k, v in (port or _profile())["offers"].items()
        if v["kind"] == "elective"
    }


def _offers(path):
    port = _profile()
    if path is None:
        return port, _PROGRAM
    try:
        raw = (attack_worker.BUNDLE / "joining.json").read_bytes()
    except OSError:
        raise ValueError(_UNAVAILABLE) from None
    if sha256(raw).hexdigest() != _JOINING:
        raise ValueError(_UNAVAILABLE)
    entry = json.loads(raw)["ports"]["joining"]
    if entry["grants"] != _PROGRAM or entry["offers"].keys() & port["offers"].keys():
        raise ValueError(_UNAVAILABLE)
    port["offers"].update(entry["offers"])
    return port, _JOINING


def menu(sheet):
    initial, path, _ = context(sheet)
    options = base.options_for(*initial)
    port, options["grants"] = _offers(path)
    options["labels"].update(port["tools"])
    options["electives"] = electives(port)
    return options


def _proposal(sheet, extra):
    picks = sheet.starting_skills
    initial, path, _ = context(sheet)
    port, program = _offers(path)
    if not picks or not picks.grants or picks.grants.program != program:
        raise ValueError(_REVIEW)
    offers = port["offers"]
    core, request = base.observations_for(sheet, *initial)
    if path is None and set(sheet.subclasses) - {picks.owner}:
        raise ValueError(_REVIEW)
    matches = {
        v["owner"]
        for v in offers.values()
        if v["kind"] == "lineage"
        and v["label"].casefold() == sheet.species.strip().casefold()
    }
    if len(matches) > 1:
        raise ValueError(_REVIEW)
    chosen = []
    electives = []
    for a in picks.grants.awards:
        offer = offers.get(a.source)
        if (
            not offer
            or offer.get("fixed")
            or bool(a.witness) != (offer["kind"] == "elective")
        ):
            raise ValueError(_REVIEW)
        key = [a.source, a.rank, a.witness]
        if a.witness:
            electives.append(key)
        chosen.append([key, sorted(a.selected)])
    # The editor may request upcoming electives. Persisted ownership comes
    # only from the completed awards on this exact revision.
    if extra is not None:
        if not all(k in extra for k in electives):
            raise ValueError(_REVIEW)
        electives = extra
    query = dict(
        core=request,
        level=sheet.level,
        lineage=next(iter(matches), None),
        branch=sheet.subclasses.get(picks.owner),
        electives=electives,
        chosen=chosen,
    )
    if path:
        query.pop("branch")
        query["path"] = path
    response = attack_worker.ask({"training_grants": query})
    if response == {"status": "invalid"}:
        raise ValueError(_REVIEW)
    if type(response) is not dict:
        raise ValueError(_UNAVAILABLE)
    return core, port, chosen, response


def _label(sheet, offer, rank):
    label = offer["label"]
    if rank and getattr(sheet, "class_path", None) and offer.get("track"):
        return f"{offer['track'].capitalize()} · {label}"
    return label


def _recorded(sheet, port, chosen, awards):
    # The worker returns automatic awards too. Only decisions are persisted.
    if type(awards) is not list:
        raise ValueError(_UNAVAILABLE)
    decisions = []
    fixed = set()
    for row in awards:
        if (
            type(row) is not list
            or len(row) != 2
            or type(row[0]) is not list
            or len(row[0]) != 3
            or type(row[0][0]) is not str
        ):
            raise ValueError(_UNAVAILABLE)
        (source, rank, witness), items = row
        offer = port["offers"].get(source)
        if not offer or type(rank) is not int or type(witness) is not str:
            raise ValueError(_UNAVAILABLE)
        if offer.get("fixed"):
            if (
                source in fixed
                or witness
                or items != offer["allowed"]
                or not 1 < rank <= sheet.level
                or not sheet.class_path
                or rank > len(sheet.class_path.order)
                or sheet.class_path.order[rank - 1] != offer["track"]
                or offer["track"] in sheet.class_path.order[: rank - 1]
            ):
                raise ValueError(_UNAVAILABLE)
            fixed.add(source)
        else:
            decisions.append(row)
    if getattr(sheet, "class_path", None):
        later = set(sheet.class_path.order) - {sheet.starting_class}
        if fixed != {
            key
            for key, offer in port["offers"].items()
            if offer.get("fixed") and offer["track"] in later
        }:
            raise ValueError(_UNAVAILABLE)
    if json.dumps(decisions) != json.dumps(chosen):
        raise ValueError(_REVIEW)
    return awards


def _complete(sheet, core, port, chosen, response):
    if (
        set(response) != {"baseline", "pending_branch", "awards"}
        or type(response["pending_branch"]) is not bool
    ):
        raise ValueError(_REVIEW)
    awards = _recorded(sheet, port, chosen, response["awards"])
    rows = base.project(sheet, core, response["baseline"])
    labels = []
    occurrences = {}
    for (key, rank, witness), values in awards:
        offer = port["offers"][key]
        label = _label(sheet, offer, rank)
        if sum(source == key for (source, _, _), _ in awards) > 1:
            occurrences[key] = occurrences.get(key, 0) + 1
            label = f"{label} · {occurrences[key]}"
        items = []
        for k in values:
            if k not in offer["allowed"]:
                raise ValueError(_UNAVAILABLE)
            if k in core["skills"]:
                title = core["skills"][k]["label"]
                rows[title]["sources"].append(label)
            else:
                title = port["tools"][k]
            items.append(title)
        labels.append(dict(label=label, rank=rank, items=items))
    return dict(
        core_skills=rows,
        training_awards=labels,
        training_pending=response["pending_branch"],
    )


def comparison(sheet):
    return _complete(sheet, *_proposal(sheet, None))


def inspect(sheet, extra):
    if len(extra) > 80:
        raise ValueError(_REVIEW)
    try:
        core, port, chosen, response = _proposal(sheet, [list(v) for v in extra])
    except ApplicationStateConflictError:
        raise ValueError(_UNAVAILABLE) from None
    if "next" not in response:
        return dict(complete=_complete(sheet, core, port, chosen, response))
    option = response["next"]
    if (
        set(response) != {"next"}
        or type(option) is not dict
        or set(option) != {"id", "count", "allowed", "insufficient", "label"}
    ):
        raise ValueError(_UNAVAILABLE)
    ref = option["id"]
    if (
        type(ref) is not list
        or len(ref) != 3
        or type(ref[0]) is not str
        or ref[0] not in port["offers"]
        or type(ref[1]) is not int
        or not 0 <= ref[1] <= sheet.level
        or type(ref[2]) is not str
    ):
        raise ValueError(_UNAVAILABLE)
    offer = port["offers"][ref[0]]
    allowed = option["allowed"]
    count = option["count"]
    if (
        type(allowed) is not list
        or not all(isinstance(k, str) and k in offer["allowed"] for k in allowed)
        or len(set(allowed)) != len(allowed)
        or type(count) is not int
        or count <= 0
        or offer.get("fixed")
        or option["label"] != offer["label"]
        or option["insufficient"] is not (len(allowed) < count)
    ):
        raise ValueError(_UNAVAILABLE)
    return dict(next=dict(option, label=_label(sheet, offer, ref[1])))
