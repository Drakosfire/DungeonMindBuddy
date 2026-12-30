"""Present earned decisions. The worker owns eligibility, ordering and contributions."""

from hashlib import sha256
import json

from application_state.errors import ApplicationStateConflictError
from . import attack_worker
from . import starting_skills as base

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


def menu(sheet):
    options = base.options(sheet.classes, sheet.level, sheet.background, ranked=True)
    port = _profile()
    options["grants"] = _PROGRAM
    options["labels"].update(port["tools"])
    options["electives"] = {
        k: dict(label=v["label"], repeatable=v["repeatable"])
        for k, v in port["offers"].items()
        if v["kind"] == "elective"
    }
    return options


def _proposal(sheet, extra):
    picks = sheet.starting_skills
    if not picks or not picks.grants or picks.grants.program != _PROGRAM:
        raise ValueError(_REVIEW)
    port = _profile()
    offers = port["offers"]
    core, request = base.observations(sheet, ranked=True)
    if set(sheet.subclasses) - {picks.owner}:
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
        if not offer or bool(a.witness) != (offer["kind"] == "elective"):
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
    response = attack_worker.ask({"training_grants": query})
    if response == {"status": "invalid"}:
        raise ValueError(_REVIEW)
    if type(response) is not dict:
        raise ValueError(_UNAVAILABLE)
    return core, port, chosen, response


def _complete(sheet, core, port, chosen, response):
    if (
        set(response) != {"baseline", "pending_branch", "awards"}
        or type(response["pending_branch"]) is not bool
        or json.dumps(chosen) != json.dumps(response["awards"])
    ):
        raise ValueError(_REVIEW)
    rows = base.project(sheet, core, response["baseline"])
    labels = []
    occurrences = {}
    for (key, rank, witness), values in chosen:
        offer = port["offers"][key]
        label = offer["label"]
        if sum(source == key for (source, _, _), _ in chosen) > 1:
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
        or option["label"] != offer["label"]
        or option["insufficient"] is not (len(allowed) < count)
    ):
        raise ValueError(_UNAVAILABLE)
    return response
