"""Follow existing evidence graph edges to a table with a matching row cue."""

import re
from collections import Counter, defaultdict
from math import log

from .definition_specificity import bundle, chunks
from .table_structure import flat_roll_rows, rows, term_sequence

ROLL = re.compile(r"\b(?:roll(?:ed|s|ing)?|result)\s+(?:an?\s+|of\s+)?(\d+)\b", re.I)
NUMBER = re.compile(r"^([0-9]+)(?:\s*[-–—]\s*([0-9]+))?$")
DICE = re.compile(r"^\d+d(\d+)$", re.I)


def phrase_set(tokens, width=8):
    return {
        tokens[i:j]
        for i in range(len(tokens))
        for j in range(i + 1, min(i + width + 1, len(tokens) + 1))
    }


def numeric_match(value, cell, sides):
    match = NUMBER.fullmatch(cell.removesuffix("."))
    if not match:
        return False
    start, end = match.groups()
    low = int(start) or sides
    high = (int(end) or sides) if end is not None else low
    return low <= value <= high


class TableFollowup:
    def __init__(self):
        refs = defaultdict(set)
        for entry in bundle["source"]["claims"]:
            refs[entry["node"]["id"]].update(
                item["evidence_id"] for item in entry["support"]
            )
        edges = defaultdict(set)
        for item in bundle["source"]["relations"]:
            edge = item["edge"]
            if edge["predicate"] in {"has_rule", "uses_concept", "defines"}:
                edges[edge["subject"]].add(edge["object"])

        self.tables = {}
        cell_freq = Counter()
        for identity, passage in chunks.items():
            if passage["unit_type"] == "table":
                parsed = rows(passage["content"])
                data = [
                    c["text"] for r in parsed for c in r["cells"] if not c["header"]
                ]
                roll_columns = {}
                bounds = []
                for index, row in enumerate(parsed, 1):
                    cells = row["cells"]
                    markers = {
                        col: int(match.group(1))
                        for col, c in enumerate(cells)
                        if (match := DICE.fullmatch(c["text"]))
                    }
                    if markers:
                        roll_columns = markers
                        continue
                    for col, sides in roll_columns.items():
                        if col < len(cells) and NUMBER.fullmatch(cells[col]["text"]):
                            bounds.append((index, cells[col]["text"], sides))
            else:
                flat = flat_roll_rows(passage["content"])
                if not flat:
                    continue
                data = [line.split(maxsplit=1)[0] for line in flat]
                sides = (
                    int(passage["section"].lower().split("d", 1)[1].split()[0])
                    if re.match(r"^\d+d\d+\b", passage["section"], re.I)
                    else 0
                )
                bounds = [
                    (idx, cell, sides) for idx, cell in enumerate(data, 1) if sides
                ]
            labels = {
                t
                for value in data
                if 1 <= len(t := term_sequence(value)) <= 8
                and any(token.isalpha() and len(token) >= 3 for token in t)
            }
            self.tables[identity] = (labels, bounds)
            cell_freq.update(labels)
        self.idf = {
            label: log((1 + len(self.tables)) / (1 + n))
            for label, n in cell_freq.items()
        }

        self.index = defaultdict(dict)
        for node, passages in refs.items():
            if not passages:
                continue
            targets = {}
            for step in sorted(edges[node]):
                for target in refs.get(step, set()) & self.tables.keys():
                    targets.setdefault(target, (node, step))
                for second in sorted(edges[step]):
                    if second == node:
                        continue
                    for target in refs.get(second, set()) & self.tables.keys():
                        targets.setdefault(target, (node, step, second))
            for anchor in passages - self.tables.keys():
                if targets:
                    self.index[anchor].update(targets)

    def follow(self, question, packet, limit=4):
        query_tokens = term_sequence(question)
        phrases = phrase_set(query_tokens)
        roll_results = {int(n) for n in ROLL.findall(question)}
        found = {}
        for anchor in sorted(packet & self.index.keys()):
            source = chunks[anchor]
            label = term_sequence(source["content"].split(" — ", 1)[0])
            if not 2 <= len(label) <= 8:
                label = term_sequence(source["section"])
            if not 2 <= len(label) <= 8 or label not in phrases:
                continue
            for target, path in self.index[anchor].items():
                if target in packet:
                    continue
                labels, bounds = self.tables[target]
                hits = sorted((labels & phrases) - phrase_set(label))
                rolls = {
                    n: sorted(
                        {
                            idx
                            for idx, cell, sides in bounds
                            if 0 < n <= sides and numeric_match(n, cell, sides)
                        }
                    )
                    for n in sorted(roll_results)
                }
                rolls = {n: matches for n, matches in rolls.items() if matches}
                if not hits and not rolls:
                    continue
                score = max((self.idf[t] for t in hits), default=0) + bool(rolls)
                rank = (-score, len(path), target, anchor)
                if target not in found or rank < found[target][0]:
                    found[target] = (
                        rank,
                        dict(
                            anchor=anchor,
                            path=path,
                            cell_terms=hits,
                            matching_roll_rows=rolls,
                        ),
                    )
        return {
            target: found[target][1]
            for target in sorted(found, key=lambda k: found[k][0])[:limit]
        }
