"""Non-mutating term census over an already admitted graph projection.

The result is a diagnostic, never a migration input. It includes neither
literal values nor object IDs. A migration must separately check every row
(including hidden history) against a pinned, complete source.
"""

from collections import Counter, defaultdict
from dataclasses import dataclass, field

from .domain_runtime import CAMPAIGN_SCOPE_AXIS
from .world_vocabulary import (
    BUDDY_RELATIONS,
    ReviewRequired,
    classification,
    qualify,
    relationship,
)


def _kind(term: str) -> str:
    prefix, _, local = term.partition(":")
    canonical = classification(local)
    if prefix == "dungeonbuddy" or term == canonical:
        return canonical
    raise ReviewRequired("foreign_kind")


def _label(term: str) -> str:
    namespace, _, label = term.partition(":")
    if namespace == "dungeonbuddy.custom" or term == "dungeonbuddy:allied_with":
        return label
    if term.startswith("dnd5e:") and relationship(label).term == term:
        return label
    raise ReviewRequired("foreign_predicate")


@dataclass
class Census:
    # Group by both the observed term and the disposition. A single predicate
    # can have conforming endpoints in one assertion and ambiguous ones elsewhere.
    item_subjects: int = 0
    kinds: Counter = field(default_factory=Counter)
    edges: Counter = field(default_factory=Counter)
    attributes: Counter = field(default_factory=Counter)

    def count_kind(self, term: str, count: int = 1):
        try:
            after = _kind(term)
        except ReviewRequired as exc:
            self.kinds[term, "review", str(exc)] += count
            return None
        self.kinds[term, "keep" if term == after else "replace", after] += count
        return after

    def count_edge(self, term: str, subjects, objects, count: int = 1):
        try:
            label = _label(term)
            if label in BUDDY_RELATIONS:
                self.edges[term, "extension", term] += count
                return
            if any(len(v) != 1 or None in v for v in (subjects, objects)):
                raise ReviewRequired("unresolved_endpoint")
            result = qualify(label, *subjects, *objects)
            action = (
                "keep"
                if term == result.term
                else "reverse"
                if result.reverse
                else "replace"
            )
            self.edges[term, action, result.term] += count
        except ReviewRequired as exc:
            self.edges[term, "review", str(exc)] += count

    def report(self):
        return {
            "item_subjects": self.item_subjects,
            "classifications": sorted((*key, n) for key, n in self.kinds.items()),
            "relationships": sorted((*key, n) for key, n in self.edges.items()),
            "attributes": sorted(self.attributes.items()),
        }


def audit(assertions) -> Census:
    result = Census()
    kinds = defaultdict(set)
    edges = []
    items = set()
    for row in assertions:
        value = row.value
        scope = row.metadata.scope
        campaign = None
        if not scope:
            campaign = ""
        elif (
            len(scope) == 1 and scope[0].axis == CAMPAIGN_SCOPE_AXIS and scope[0].value
        ):
            campaign = scope[0].value
        if row.predicate == "dnd5e:classification" and value.kind == "term_ref":
            kind = result.count_kind(value.term)
            if kind == "dnd5e:item":
                items.add(row.subject_entity_id)
            if campaign is not None:
                kinds[campaign, row.subject_entity_id].add(kind)
        elif value.kind == "entity_ref":
            edges.append(
                (campaign, row.predicate, row.subject_entity_id, value.entity_id)
            )
        else:
            result.attributes[row.predicate, value.kind] += 1
    result.item_subjects = len(items)
    for campaign, term, source, target in edges:
        if campaign is None:
            result.edges[term, "review", "unsupported_scope"] += 1
            continue
        result.count_edge(
            term,
            kinds["", source] | kinds[campaign, source],
            kinds["", target] | kinds[campaign, target],
        )
    return result
