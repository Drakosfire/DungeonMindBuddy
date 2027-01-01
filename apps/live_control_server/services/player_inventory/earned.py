"""Positive, revision-local evidence for the installed recipient roles."""

from functools import cache
from hashlib import sha256
import json
from types import SimpleNamespace

from fastapi import HTTPException

from .. import attack_worker, progression
from . import references


@cache
def _routes():
    raw = (attack_worker.BUNDLE / "recipient_requirements.json").read_bytes()
    if (
        sha256(raw).hexdigest()
        != "1129488cd8e76c446f98a2e05bb9c2f2012c83fb2947bca952074b60ef34a701"
    ):
        raise HTTPException(503, "Check the installed item requirements.")
    return json.loads(raw)["ports"]["recipient_requirements"]["routes"]


def branches(sheet):
    # A printed class is not a subclass observation. Use only explicit
    # saved choices for the manual path. Keep PDF evidence to printed ranks.
    return (
        getattr(sheet, "subclasses", None)
        if getattr(sheet, "extraction", None) == "manual"
        else None
    )


def _grant(ranks, sheet):
    observed = SimpleNamespace(subclasses=branches(sheet), starting_class=None)
    keys = tuple(sorted(ranks.items()))
    try:
        milestones = progression._observed(keys, sheet.level, observed)
        groups = progression._fixed_lists(keys, sheet.level, observed, milestones)
    except progression._Unsupported:
        return None
    for rows in groups.values():
        for row in rows:
            if row["spells"]:
                return dict(feature=row["title"], spell=row["spells"][0])
    return None


def collect(choice, ranks, sheet, active=()):
    facts = []
    labels = {}
    if not ranks:
        return facts, labels
    facts.append(dict(role="membership", values=sorted(ranks), complete=False))
    if choice["requirement"] != "restricted":
        return facts, labels
    roles = {s["kind"] for s in _routes()[choice["source"]]["selectors"]}
    if "spell_source" in roles:
        grant = _grant(ranks, sheet)
        if grant:
            facts.append(dict(role="spell_source", values=["feature"], complete=False))
            labels[("spell_source", "feature")] = grant
    if "active_bond" in roles:
        sources = sorted({row["source"] for row in active})
        if sources:
            facts.append(dict(role="active_bond", values=sources, complete=False))
            for item in sources:
                labels[("active_bond", item)] = dict(
                    bond=references.choices()[item]["title"]
                )
    return facts, labels


def witness(answer, labels, ranks):
    """Explain only a worker match backed by the evidence sent on this read."""
    error = HTTPException(503, "Couldn’t verify the item prerequisite.")
    matches = answer.get("matches")
    if not isinstance(matches, list):
        raise error
    if not matches:
        if answer.get("decision") != "unknown":
            raise error
        return {}
    if answer.get("decision") != "applies" or answer.get("missing", []) != []:
        raise error
    selectors = _routes()[answer["source"]]["selectors"]
    for m in matches:
        if not isinstance(m, dict) or not all(
            isinstance(m.get(k), str) for k in ("role", "value")
        ):
            raise error
        key = m["role"], m["value"]
        if not any(
            s["kind"] == key[0]
            and s["tests"] == [["eq", "value", key[1]]]
            and (
                key[0] == "membership"
                or (s["provider"] == m.get("provider") and s["rule"] == m.get("rule"))
            )
            for s in selectors
        ):
            raise error
        if key[0] == "membership":
            if key[1] not in ranks:
                raise error
        elif key in labels and len(matches) == 1:
            return dict(witness=labels[key])
        else:
            raise error
    return {}
