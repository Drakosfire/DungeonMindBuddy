"""Read a recipient witness for one sheet and source. Never grants an item."""

from fastapi import HTTPException
from . import references
from .. import attack_worker, character_binding, character_storage, progression


def _printed(scope, principal, saved):
    sheet = saved.sheet
    ranks = progression.ranks_for(vars(sheet))
    if not ranks or type(sheet.level) is not int:
        return {}
    if sheet.extraction != "manual":
        pin = character_storage.Pin(
            **scope.model_dump(),
            owner_id=principal.subject,
            pc_id=saved.pc_id,
            revision=saved.revision,
        )
        pair = character_storage.load(pin)
        if not pair or pair[1].interpretation.review != "accepted":
            return {}
        try:
            printed = (
                character_binding._Fields(*pair).field("CLASS  LEVEL").text.strip()
            )
        except character_binding.Gap:
            return {}
        if printed != sheet.classes.strip():
            return {}
    try:
        progression._bonus(tuple(sorted(ranks.items())), sheet.level)
    except progression._Unsupported:
        return {}
    return ranks


def compare(scope, principal, saved, source, evidence):
    choice = references.choices().get(source)
    if (
        not choice
        or choice["evidence"] != evidence
        or choice["requirement"] != "restricted"
    ):
        raise HTTPException(409, "Reopen this item to check its requirements.")
    ranks = _printed(scope, principal, saved)
    # The sheet is positive evidence only. Missing features and additional
    # sources stay unknown even if every printed rank was read successfully.
    facts = (
        [dict(role="membership", values=sorted(ranks), complete=False)] if ranks else []
    )
    actor = references.digest(
        [*scope.params(), saved.pc_id, saved.revision, saved.digest]
    )
    answer = attack_worker.ask(
        dict(recipient_requirements=dict(actor=actor, source=source, facts=facts))
    )

    def invalid():
        raise HTTPException(503, "The item requirement could not be checked.")

    if (
        not isinstance(answer, dict)
        or (answer.get("source"), answer.get("actor"), answer.get("evidence"))
        != (source, actor, evidence)
        or not isinstance(answer.get("matches"), list)
    ):
        invalid()
    matches = answer["matches"]
    if answer.get("decision") == "unknown" and not matches:
        missing = answer.get("missing")
        if (
            not isinstance(missing, list)
            or not missing
            or not all(isinstance(role, str) for role in missing)
        ):
            invalid()
        return dict(classes=[], missing=missing)
    if (
        answer.get("decision") != "applies"
        or not matches
        or answer.get("missing") != []
    ):
        invalid()
    if not all(
        isinstance(m, dict)
        and m.get("role") == "membership"
        and isinstance(m.get("value"), str)
        and m["value"] in ranks
        for m in matches
    ):
        invalid()
    return dict(classes=sorted({m["value"] for m in matches}), missing=[])
