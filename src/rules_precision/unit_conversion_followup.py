"""Find a source conversion table when cited quantities use another unit."""

import re
from collections import defaultdict

from .definition_specificity import chunks
from .table_structure import rows, term_sequence

ABBREVIATION = re.compile(r"^(.{2,80})\s+\(([A-Z]{1,8})\)$")
QUANTITY = re.compile(r"\b\d[\d,.]*\s+([A-Z]{1,8})\b")
NUMBER = re.compile(r"^(?:\d[\d,.]*(?:/\d+)?|\.\d+)$")


class UnitConversionFollowup:
    def __init__(self):
        self.cues = defaultdict(list)
        self.quantities = {
            key: set(QUANTITY.findall(row["content"])) for key, row in chunks.items()
        }
        self.tokens = {
            key: set(term_sequence(row["content"]))
            for key, row in chunks.items()
            if self.quantities[key]
        }
        for key, row in chunks.items():
            if row["unit_type"] != "table":
                continue
            parsed = rows(row["content"])
            if not parsed or len(parsed[0]["cells"]) != 2:
                continue
            column = parsed[0]["cells"][1]["text"]
            if " in " not in column:
                continue
            base = column.rsplit(" in ", 1)[1].strip()
            if not re.fullmatch(r"[A-Z]{1,8}", base):
                continue
            units = []
            for index, t in enumerate(parsed[1:], 2):
                values = [c["text"] for c in t["cells"]]
                if len(values) != 2 or not NUMBER.fullmatch(values[1]):
                    continue
                label = ABBREVIATION.fullmatch(values[0])
                if label:
                    units.append((index, term_sequence(label[1]), label[2]))
            if len(units) < 2 or base not in {code for _, _, code in units}:
                continue
            shared = set.intersection(*(set(label) for _, label, _ in units))
            for index, label, code in units:
                distinctive = tuple(word for word in label if word not in shared)
                for alias in {label, distinctive, (code.casefold(),)} - {()}:
                    self.cues[alias].append((key, index, base, code))

    def follow(self, question, packet, limit=2):
        terms = term_sequence(question)
        followed = {}
        query = set(terms)
        for start, term in enumerate(terms):
            if term not in {"in", "into", "using", "with"}:
                continue
            for end in range(min(start + 6, len(terms)), start + 1, -1):
                alias = terms[start + 1 : end]
                for key, index, base, code in self.cues.get(alias, ()):
                    if key in packet or base == code:
                        continue
                    anchors = sorted(
                        (p for p in packet if base in self.quantities[p]),
                        key=lambda p: (-len(query & self.tokens[p]), p),
                    )
                    if anchors:
                        followed.setdefault(
                            key,
                            dict(
                                row=index,
                                requested=code,
                                base=base,
                                q_alias=alias,
                                anchor=anchors[0],
                            ),
                        )
                        if len(followed) == limit:
                            return followed
        return followed
