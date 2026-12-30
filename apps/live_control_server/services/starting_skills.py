"""Starting training comparison only. This never overwrites printed skill values."""

from hashlib import sha256
import json
from application_state.errors import ApplicationStateConflictError
from . import attack_worker
from .action_economy import ranks_for
from .progression import _ATTRIBUTES
from .starting_scores import options as assignments

_PROGRAM = "ba0d2379e267f2e46a9df71ff6e82192f075adae0c690da09c94a62908a6e48f"
_UNAVAILABLE = "Starting skills unavailable. Retry or clear the choices."


def _context(classes, level, background, *, ranked=False):
    ranks = ranks_for(dict(classes=classes, level=level))
    if level is None or (level != 1 and not ranked) or len(ranks) != 1:
        raise ValueError("Enter one class with its level to choose skills.")
    (owner,) = ranks
    return context_for(owner, background)


def context_for(owner, background):
    try:
        raw = (attack_worker.BUNDLE / "starting_skills.json").read_bytes()
    except OSError:
        raise ValueError(_UNAVAILABLE) from None
    if sha256(raw).hexdigest() != _PROGRAM:
        raise ValueError(_UNAVAILABLE)
    port = json.loads(raw)["ports"]["skills"]
    profile = assignments()
    if port["allocation"] != profile["program"]:
        raise ValueError(_UNAVAILABLE)
    if owner not in port["choices"]:
        raise ValueError("Check the class name and level.")
    domains = [
        k
        for k, v in profile["domains"].items()
        if v["label"].casefold() == background.strip().casefold()
    ]
    if len(domains) != 1 or domains[0] not in port["fixed"]:
        raise ValueError(
            "Enter a supported starting background or use the printed skills."
        )
    return port, owner, domains[0]


def options(classes, level, background, *, ranked=False):
    port, owner, domain = _context(classes, level, background, ranked=ranked)
    return options_for(port, owner, domain)


def options_for(port, owner, domain):
    offer = port["choices"][owner]
    return dict(
        owner=owner,
        domain=domain,
        program=_PROGRAM,
        count=offer["count"],
        fixed=port["fixed"][domain],
        allowed=offer["allowed"],
        labels={k: v["label"] for k, v in port["skills"].items()},
    )


def baseline(sheet):
    picks = sheet.starting_skills
    if not picks:
        return None
    if picks.grants is not None:
        raise ValueError(_UNAVAILABLE)
    port, request = observations(sheet)
    result = attack_worker.ask({"starting_skills": request})
    if result == {"status": "invalid"}:
        raise ValueError(
            "Review the class skills and ability scores, or clear the choices."
        )
    if not isinstance(result, dict) or result.keys() != {"baseline"}:
        raise ValueError(_UNAVAILABLE)
    return project(sheet, port, result["baseline"])


def observations(sheet, *, ranked=False):
    port, owner, domain = _context(
        sheet.classes, sheet.level, sheet.background, ranked=ranked
    )
    return observations_for(sheet, port, owner, domain)


def observations_for(sheet, port, owner, domain):
    picks = sheet.starting_skills
    if (picks.program, picks.owner, picks.domain) != (_PROGRAM, owner, domain):
        raise ValueError("Choose starting skills again for this class and background.")
    if not all(sheet.abilities.get(k) is not None for k in _ATTRIBUTES):
        raise ValueError("Enter each ability score to compare starting skills.")
    request = dict(
        owner=owner,
        domain=domain,
        selected=picks.selected,
        scores={axis: sheet.abilities[k] for k, axis in _ATTRIBUTES.items()},
    )
    return port, request


def project(sheet, port, rows):
    owner = sheet.starting_skills.owner
    domain = sheet.starting_skills.domain
    if not isinstance(rows, dict) or rows.keys() != port["skills"].keys():
        raise ValueError(_UNAVAILABLE)
    sources = {
        port["choices"][owner]["source"]: owner.capitalize(),
        domain: sheet.background,
    }
    output = {}
    for key, item in port["skills"].items():
        row = rows[key]
        if (
            not isinstance(row, dict)
            or row.get("label") != item["label"]
            or row.get("axis") != item["axis"]
            or type(row.get("value")) is not int
            or type(row.get("sources")) is not list
            or not all(type(s) is str and s in sources for s in row["sources"])
            or len(set(row["sources"])) != len(row["sources"])
        ):
            raise ValueError(_UNAVAILABLE)
        output[item["label"]] = dict(
            value=row["value"], sources=[sources[s] for s in row["sources"]]
        )
    return output


def comparison(sheet):
    if sheet.starting_skills and sheet.starting_skills.grants is not None:
        from . import training_grants

        return training_grants.comparison(sheet)
    return dict(core_skills=baseline(sheet))


def validate(sheet):
    try:
        comparison(sheet)
    except ApplicationStateConflictError:
        raise ValueError(_UNAVAILABLE) from None
