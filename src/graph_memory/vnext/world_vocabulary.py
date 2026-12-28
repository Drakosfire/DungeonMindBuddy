"""Buddy input terms for DungeonMind's pinned World vocabulary.

This is a producer/migration boundary. Current reads use qualified terms.
A spelling match alone never admits an assertion or establishes identity.
"""

from dataclasses import dataclass
import re
from types import MappingProxyType

from dungeonmind_dnd.application.world_object_vocabulary import (
    load_builtin_world_object_v7_vocabulary,
)

_DOMAIN = load_builtin_world_object_v7_vocabulary()
KINDS = MappingProxyType(
    {x.term.removeprefix("dnd5e:"): x.term for x in _DOMAIN.object_kinds}
)
RELATIONS = MappingProxyType(
    {x.term.removeprefix("dnd5e:"): x for x in _DOMAIN.predicates}
)

# Input labels remain useful in source documents. They are not additional
# stored classes. In particular, a person without a known role isn't an NPC.
KIND_ALIASES = MappingProxyType(
    {
        "pc": "player_character",
        "object": "item",
        "place": "location",
        "landmark": "location",
        "combat_encounter": "encounter",
        "organization": "faction",
    }
)
BUDDY_KINDS = frozenset(
    {
        "campaign",
        "character",
        "clue",
        "debt",
        "job",
        "promise",
        "quest",
        "rumor",
        "session_beat",
        "unknown_important",
        "warning",
    }
)
# No blanket namespace substitution. A term with a different meaning
# (including a narrower claim) needs its own decision.
FORWARD = MappingProxyType(
    {
        "appeared_in": "present_at",
        "linked_to": "associated_with",
        "occurred_at": "occurs_at",
        "participated_in": "participates_in",
        "part_of_group": "member_of",
        "path_to": "leads_to",
        "results_in": "causes",
        "routes_to": "leads_to",
        "sublocation_of": "part_of",
        "within": "located_in",
    }
)
INVERSE = MappingProxyType(
    {
        "caused_by": "causes",
        "child_of": "parent_of",
        "north_of": "south_of",
    }
)
BUDDY_RELATIONS = frozenset(
    {
        "about",
        "among",
        "alias_of",
        "also_known_as",
        "attends",
        "besieges",
        "carries_report_to",
        "controls_comms_with",
        "defends_weakened_location",
        "distrusts",
        "east_of",
        "hires",
        "identified_as",
        "is_a",
        "married_to",
        "missing_contact",
        "mission_focus",
        "mission_targets",
        "objective_of",
        "on_timeline",
        "precedes",
        "refers_to",
        "replaced_contact",
        "reported_by",
        "reports_threat_in",
        "reports_to",
        "road_to",
        "rules",
        "same_as",
        "sibling_of",
        "spouse_of",
        "west_of",
    }
)


class ReviewRequired(ValueError):
    """Unresolved meaning or unsupported endpoints. Never default to a custom edge."""


def classification(label: str) -> str:
    if label in BUDDY_KINDS:
        return "dungeonbuddy:" + label
    key = KIND_ALIASES.get(label, label)
    if key not in KINDS:
        raise ReviewRequired("unknown_kind")
    return KINDS[key]


@dataclass(frozen=True)
class Relationship:
    term: str
    reverse: bool = False


def relationship(label: str) -> Relationship:
    if label == "belongs_to":
        # Can mean ownership OR membership, even when both kinds are known.
        raise ReviewRequired("ownership_or_membership")
    if label in BUDDY_RELATIONS:
        return Relationship("dungeonbuddy.custom:" + label)
    key = INVERSE.get(label, FORWARD.get(label, label))
    if key not in RELATIONS:
        raise ReviewRequired("unknown_relationship")
    return Relationship(RELATIONS[key].term, label in INVERSE)


def qualify(label: str, source: str, target: str) -> Relationship:
    """Check single qualified endpoint kinds, never name-based role guesses."""
    decision = relationship(label)
    if label in BUDDY_RELATIONS:
        # These still require the producer's own declaration and capability checks.
        return decision
    rule = RELATIONS[decision.term.removeprefix("dnd5e:")]
    if decision.reverse:
        source, target = target, source
    for kind, allowed in ((source, rule.subject_kinds), (target, rule.object_kinds)):
        if kind == "dungeonbuddy:character":
            # The role-neutral extension is safe only for role-independent facts.
            if {"dnd5e:npc", "dnd5e:player_character"}.issubset(allowed):
                continue
        if kind not in allowed:
            raise ReviewRequired("endpoint_kind")
    return decision


_LOCAL = re.compile(r"[a-z0-9]+(?:[._-][a-z0-9]+)*", re.ASCII)


def authored_relationship(label: str) -> Relationship:
    """Resolve source labels once. Reserve every known spelling before extension."""
    if label.startswith("dnd5e:") and label.removeprefix("dnd5e:") in RELATIONS:
        return Relationship(label)
    if not _LOCAL.fullmatch(label):
        raise ReviewRequired("invalid_relationship_type")
    try:
        return relationship(label)
    except ReviewRequired as exc:
        if str(exc) != "unknown_relationship":
            raise
        return Relationship("dungeonbuddy.custom:" + label)


def directed(label: str, source, target):
    rule = authored_relationship(label)
    if rule.reverse:
        source, target = target, source
    return source, rule.term, target


def validate_endpoints(predicate: str, subjects: set[str], targets: set[str]) -> None:
    """Check the directed, stored pair after resolving any source alias."""
    if predicate.startswith("dnd5e:"):
        if len(subjects) != 1 or len(targets) != 1:
            raise ReviewRequired("unresolved_endpoint")
        qualify(predicate.removeprefix("dnd5e:"), *subjects, *targets)
