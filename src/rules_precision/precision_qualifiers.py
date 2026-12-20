"""Find definitions named in a relevant row and guarded prose referring to a cited table."""

import re
from collections import defaultdict

from .definition_specificity import chunks
from .explicit_table_refs import ExplicitTableRefs
from .table_structure import rows, term_sequence


class PrecisionQualifiers:
    def __init__(self):
        self.refs = ExplicitTableRefs()
        self.inverse = defaultdict(set)
        for clause, tables in self.refs.links.items():
            if re.search(
                r"\b(?:if|unless|except|only|must|add)\b",
                chunks[clause]["content"],
                re.I,
            ):
                for table in tables:
                    self.inverse[table].add(clause)
        self.terms = defaultdict(set)
        self.rows = {}
        for identity, chunk in chunks.items():
            if chunk["unit_type"] == "table":
                self.rows[identity] = [
                    [c["text"] for c in source["cells"]]
                    for source in rows(chunk["content"])
                ]
                continue
            title, sep, _ = chunk["content"].partition(" — ")
            name = term_sequence(title)
            if sep and name == term_sequence(chunk["section"]) and 1 <= len(name) <= 5:
                self.terms[name].add(identity)

    def definitions(self, question, packet, limit=4):
        query = {t for t in term_sequence(question) if len(t) > 3}
        choices = {}
        for table in sorted(packet & self.rows.keys()):
            pages = chunks[table]["pages"]
            for index, row in enumerate(self.rows[table][1:], 2):
                if len(row) < 2 or not (set(term_sequence(row[0])) & query):
                    continue
                for cell in row[1:]:
                    for label in cell.split(","):
                        for identity in (
                            self.terms.get(term_sequence(label), set()) - packet
                        ):
                            distance = min(
                                abs(p - q)
                                for p in pages
                                for q in chunks[identity]["pages"]
                            )
                            if distance <= 2:
                                choices.setdefault(
                                    identity, (distance, table, index, label.strip())
                                )
        return {
            k: choices[k]
            for k in sorted(choices, key=lambda k: (choices[k], k))[:limit]
        }

    def prose(self, question, packet, limit=2):
        query = set(term_sequence(question)) & self.refs.specific
        choices = {}
        for table in sorted(packet & self.inverse.keys()):
            weight = 0
            row_index = None
            for index, cells in enumerate(self.rows[table][1:], 2):
                matched = [set(term_sequence(cell)) & query for cell in cells]
                terms = set().union(*matched)
                if len(terms) < 2 or sum(bool(m) for m in matched) < 2:
                    continue
                support = sum(self.refs.idf.get(term, 0) for term in sorted(terms))
                if support > weight:
                    weight, row_index = support, index
            if not weight:
                continue
            for target in self.inverse[table] - packet:
                cue = self.refs.words[target] & query
                if not cue:
                    continue
                distance = min(
                    abs(p - q)
                    for p in chunks[table]["pages"]
                    for q in chunks[target]["pages"]
                )
                rank = (-weight, distance, -len(cue), table, row_index)
                if target not in choices or rank < choices[target]:
                    choices[target] = rank
        return {
            k: choices[k]
            for k in sorted(choices, key=lambda k: (choices[k], k))[:limit]
        }
