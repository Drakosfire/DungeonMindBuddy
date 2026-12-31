"""Required player records within an already authorized native snapshot."""

from dataclasses import dataclass
from dungeonmind.infrastructure.postgres.record_facts import RecordFactQuery
from .projection import AXIS, LINKS, SAME_CHARACTER, active


def inventory_query(subjects=frozenset()):
    # All holders and competing claims, including later transfers. Do not
    # narrow by actor or campaign before identity and cutoff resolution.
    return RecordFactQuery(
        predicates=frozenset((*LINKS, SAME_CHARACTER)),
        term_predicate="dnd5e:classification",
        terms=frozenset({"dnd5e:player_character", "dungeonbuddy:campaign"}),
        details=frozenset(
            {"dnd5e:name", "dnd5e:classification", "dungeonbuddy.custom:on_timeline"}
        ),
        subjects=subjects,
        scope_axis=AXIS,
    )


@dataclass(frozen=True)
class PlayerRecords:
    assertions: frozenset[str]
    entities: frozenset[str]
    evidence: frozenset[str]


def _index(rows):
    result = {}
    for row in rows:
        if row.assertion_id in result:
            raise ValueError("Duplicate assertion in player snapshot")
        result[row.assertion_id] = row
    return result


def _references(rows):
    for r in rows:
        yield r.subject_entity_id
        if r.value.kind == "entity_ref":
            yield r.value.entity_id


def player_records(rows):
    """Select exact owner-admitted active witnesses, without inferring links."""
    query = inventory_query()
    current = [r for r in _index(rows).values() if active(r)]
    roots = [
        r
        for r in current
        if r.predicate in query.predicates
        or (
            r.predicate == query.term_predicate
            and r.value.kind == "term_ref"
            and r.value.term in query.terms
        )
    ]
    subjects = set(_references(roots))
    selected = {r.assertion_id: r for r in roots}
    for r in current:
        if r.subject_entity_id in subjects and r.predicate in query.details:
            selected[r.assertion_id] = r
    return PlayerRecords(
        frozenset(selected),
        frozenset(_references(selected.values())),
        frozenset(
            ref for r in selected.values() for ref in r.metadata.evidence_ref_ids
        ),
    )


def require_player_records(previous, replacement):
    """Compare exact rows, including their active status and evidence IDs."""
    old, new = _index(previous), _index(replacement)
    required = player_records(old.values())
    if not required.assertions.issubset(player_records(new.values()).assertions):
        raise ValueError("Missing player graph dependencies")
    for key in required.assertions:
        if old[key].model_dump(mode="json") != new[key].model_dump(mode="json"):
            raise ValueError("Changed player graph dependency")
    return required
