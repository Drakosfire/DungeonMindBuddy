"""Diagnostic: bind structured rule references to named source entities."""

import re
from collections import defaultdict

from .entity_paths import contains
from .section_replay import terms


def values(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from values(item)
    elif isinstance(value, list):
        for item in value:
            yield from values(item)


class ReferenceBinding:
    def __init__(self, source, chunks):
        self.chunks = chunks
        self.refs = defaultdict(set)
        self.requirements = defaultdict(set)
        self.definitions = defaultdict(set)
        self.labels = {}
        self.child_rules = defaultdict(set)
        self.table_fields = {}
        for record in source["claims"]:
            item = record["node"]
            node = item["id"]
            owner = terms(node.replace("_", " "))
            self.table_fields[node] = [
                set(terms(field))
                for field in item.get("columns", [])
                if isinstance(field, str)
            ]
            for support in record["support"]:
                passage = support["evidence_id"]
                self.refs[node].add(passage)
                for value in values(item.get("mechanics", {})):
                    phrase = terms(value.replace("_", " "))
                    if 2 <= len(phrase) <= 4:
                        self.requirements[passage].add(phrase)
                text = chunks[passage]["content"]
                if ". " in text:
                    heading = terms(text.split(". ", 1)[0])
                    if 2 <= len(heading) <= 4:
                        self.definitions[heading].add((owner, passage))
        for record in source["relations"]:
            edge = record["edge"]
            if edge["predicate"] == "has_rule":
                label = self.labels.setdefault(
                    edge["subject"], terms(edge["subject"].replace("_", " "))
                )
                self.child_rules[label].add(edge["object"])

    def follow(self, question, packet):
        query = terms(question)
        names = {label for label in self.labels.values() if contains(query, label)}
        clauses = [
            terms(part)
            for part in re.split(
                r"[.!?;]|\b(?:then|while|before|after)\b", question, flags=re.I
            )
        ]
        found = {}
        for anchor in sorted(packet):
            heading = terms(self.chunks[anchor]["section"])
            if not contains(query, heading):
                continue
            for phrase in sorted(self.requirements.get(anchor, ())):
                for owner, passage in sorted(self.definitions.get(phrase, ())):
                    for name in sorted(names):
                        if owner[: len(name)] != name or not any(
                            contains(clause, name) and contains(clause, heading)
                            for clause in clauses
                        ):
                            continue
                        if passage not in packet:
                            found.setdefault(passage, (anchor, phrase, owner))
                        context = set(query) & set(
                            terms(self.chunks[anchor]["content"])
                        )
                        for child in sorted(self.child_rules[name]):
                            if any(
                                len(fields & context) >= 2
                                for fields in self.table_fields.get(child, ())
                            ):
                                for table in sorted(self.refs[child] - packet):
                                    found.setdefault(table, (anchor, phrase, child))
        return found
