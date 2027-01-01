"""Display the source category on the local subject. No entity-wide inference."""

from dataclasses import dataclass
import re


CATEGORIES = {
    "person": "character",
    "character": "character",
    "place": "location",
    "location": "location",
    "faction": "faction",
    "organization": "organization",
    "item": "item",
    "magic item": "item",
    "cursed item": "item",
}


@dataclass(frozen=True)
class Subject:
    role: str
    document: str
    name: str
    facet: str
    refs: tuple[str, ...]

    def supported(self, passages):
        if not self.refs or not all(key in passages for key in self.refs):
            return False
        pattern = re.compile(r"(?<!\w)" + re.escape(self.name) + r"(?!\w)")
        return any(
            passages[key].document == self.document
            and pattern.search(passages[key].text)
            for key in self.refs
        )


def subject(record, roles, graph):
    """Only call after checking the admitted subject against the exact role."""
    category = record.get("category")
    text = record.get("proposition")
    if not isinstance(category, str) or category not in CATEGORIES or not isinstance(text, str):
        return None
    first = [rid for rid, field, index in roles if field == "about" and index == 0]
    if len(first) != 1 or first[0] in graph.components:
        return None
    rid = first[0]
    link = graph.roles[rid]
    o = link.endpoint.occurrence
    name = o.surface
    if (
        link.assignment.disposition not in {"assigned", "unresolved"}
        or not name.istitle()
        or record["entities"].count(name) != 1
        or not re.match(r"^(?:The )?" + re.escape(name) + r"(?: is | are |, | lies | stands )", text)
        or re.search(r"\b(?:option|possible|random|might|could|may|if|template|roll|table|hypothetical|would)\b", text, re.I)
        or re.match(r"^(?:The )?" + re.escape(name) + r" (?:is|are) (?:not|no|possibly)\b", text)
    ):
        return None
    return Subject(rid, o.key.document, name, CATEGORIES[category], link.endpoint.evidence)
