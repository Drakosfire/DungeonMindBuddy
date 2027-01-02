"""Claim-local readings over admitted whole roles. Never write identity or state.

Edges and facets inherit the parent statement, scope and evidence. A consumer
must keep them with that statement, including its qualifications. No surface
matching across statements, splitting participants or generating entity IDs.
"""

from collections import Counter
from dataclasses import dataclass
import re


@dataclass(frozen=True, order=True)
class Argument:
    identifier: str
    role: str
    surface: str


_BUSINESS = {
    "owns and operates": ("owns", "operates"),
    "owns": ("owns",),
    "operates": ("operates",),
    "leads": ("leads",),
}
_MAKING = frozenset({"makes", "creates", "crafts", "forges", "carves"})
_ITEMS = frozenset(
    {
        "amulet",
        "axe",
        "bow",
        "charm",
        "cloak",
        "dagger",
        "fiddle",
        "hammer",
        "key",
        "lollipop",
        "necklace",
        "potion",
        "ring",
        "scimitar",
        "scroll",
        "shield",
        "spear",
        "sword",
        "wand",
        "windchime",
    }
)


def _opening(text, arguments):
    # Consume entire admitted argument strings. Do not take the first
    # prefix of a longer label, guess a missing participant or parse a
    # quotation embedded elsewhere in the description.
    for actor in arguments:
        for phrase, predicates in _BUSINESS.items():
            prefix = f"{actor.surface} {phrase} "
            if not text.startswith(prefix):
                continue
            for target in arguments:
                if actor == target:
                    continue
                for article in ("", "the "):
                    clause = prefix + article + target.surface
                    if not text.startswith(clause):
                        continue
                    tail = text[len(clause) :]
                    edges = tuple(
                        (actor.identifier, p, target.identifier) for p in predicates
                    )
                    if tail == "." or tail.startswith(". "):
                        yield edges
                    if "operates" not in predicates:
                        continue
                    for place in arguments:
                        if place in (actor, target):
                            continue
                        suffix = " in " + place.surface
                        if tail.startswith(suffix) and (
                            tail[len(suffix) :] == "."
                            or tail[len(suffix) :].startswith((". ", ", "))
                        ):
                            yield (
                                *edges,
                                (target.identifier, "located in", place.identifier),
                            )


# Explicit descriptors only. An arbitrary adjective can reverse a title
# ("former", "alleged") or change which named person is being described.
_ANCESTRY = (
    r"(?i:human|elf|dwarf|halfling|gnome|orc|goblin|tiefling|dragonborn|"
    r"half-elf|half-orc|goliath|aasimar)"
)
_TITLE = re.compile(
    rf"^(?:is (?:an? {_ANCESTRY}, |the (?:{_ANCESTRY} )?)"
    r"(?P<title>leader|head|owner) of|(?P<verb>heads|leads)) (?:the )?"
)


def _person_opening(text, arguments):
    """Recognize titles only in an affirmative, complete opening sentence."""
    sentence, stop, rest = text.partition(".")
    if not stop or (rest and not rest.startswith(" ")):
        return
    for actor in arguments:
        prefix = re.match(rf"^(?:{_ANCESTRY} )?{re.escape(actor.surface)} ", sentence)
        if not prefix:
            continue
        body = sentence[prefix.end() :]
        match = _TITLE.match(body)
        if not match or (
            match["verb"] == "heads" and not body.startswith("heads the ")
        ):
            continue
        obj = body[match.end() :]
        for target in arguments:
            if target == actor or not obj.startswith(target.surface):
                continue
            tail = obj[len(target.surface) :]
            if tail and not re.fullmatch(
                r"(?: and (?:represents|representative of) |, usually )[\w ,'-]+",
                tail,
            ):
                continue
            if re.search(
                r"\b(?:not|unless|if|but|formerly|allegedly|until|only|according|rumors?|or|pretends?|claims?)\b",
                tail,
            ):
                continue
            if any(
                other != target
                and obj.startswith(other.surface)
                and len(other.surface) > len(target.surface)
                for other in arguments
            ):
                continue
            relation = "owns" if match["title"] == "owner" else "leads"
            yield ((actor.identifier, relation, target.identifier),)


def _artifact(text):
    parts = text.split()
    return (
        1 <= len(parts) <= 6
        and parts[-1].casefold() in _ITEMS
        and all(part.replace("-", "").isalpha() for part in parts)
        and not {part.casefold() for part in parts}
        & {
            "not",
            "no",
            "or",
            "and",
            "of",
            "like",
            "as",
            "without",
            "fake",
            "imaginary",
            "spell",
            "illusion",
            "illusory",
        }
    )


def _reading(reason, *, edges=(), facets=()):
    return dict(rule=reason, edges=sorted(edges), facets=sorted(facets))


def interpret(kind, record, arguments):
    """Return only pointers into this claim. The reason covers abstentions."""
    if kind == "link":
        return _reading("historical_arguments_only")
    if kind == "reference":
        about = [a for a in arguments if a.role == "about"]
        if Counter(a.surface for a in about) != Counter(record.get("entities", ())):
            return _reading("incomplete_reference")
        if len({a.surface.casefold() for a in about}) != len(about):
            return _reading("ambiguous_reference")
        readings = set(_opening(record.get("proposition") or "", about))
        if record.get("category") in {"person", "character"} and not readings:
            readings.update(_person_opening(record.get("proposition") or "", about))
        if len(readings) != 1:
            return _reading("no_unique_opening_clause")
        return _reading("explicit_opening_clause", edges=readings.pop())
    actors = [a for a in arguments if a.role == "actor"]
    targets = [a for a in arguments if a.role == "target"]
    if kind != "event" or len(actors) != 1 or len(targets) != 1:
        return _reading("incomplete_event")
    actor, target = actors[0], targets[0]
    predicate = record.get("predicate")
    # Preserve a beneficiary phrase verbatim. It does not establish transfer.
    verb, separator, beneficiary = (predicate or "").partition(" for ")
    if separator and not (
        1 <= len(beneficiary.split()) <= 3
        and all(
            part.isalpha() and part.casefold() not in {"and", "or", "but", "not", "if"}
            for part in beneficiary.split()
        )
    ):
        return _reading("preserve_event_roles")
    if verb not in _MAKING or not _artifact(target.surface):
        return _reading("preserve_event_roles")
    if (
        record.get("standing") not in ("observed", "reported")
        or record.get("modality") != "completed"
        or record.get("uncertainty") != "?"
    ):
        return _reading("qualified_making_only")
    return _reading(
        "completed_making",
        edges=[(actor.identifier, predicate, target.identifier)],
        facets=[(target.identifier, "item")],
    )
