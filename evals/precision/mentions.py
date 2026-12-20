"""Source-only mention lookup. No inferred predicates or reviewed inputs."""

from collections import Counter, defaultdict
import re


def normalize(value):
    return " ".join(value.split()).casefold()


def phrases(value, index):
    value = normalize(value)
    consumed = 0
    for word in re.finditer(r"\b\w+", value):
        if word.start() < consumed:
            continue
        for name in index.get(word[0], ()):
            end = word.start() + len(name)
            if value.startswith(name, word.start()) and (
                end == len(value) or not re.match(r"\w", value[end])
            ):
                yield name
                consumed = end
                break


def construct(snapshot, records, passages):
    chunks = snapshot["chunks"]
    names = defaultdict(list)
    for unit, chunk in chunks.items():
        name = normalize(chunk["section"] or "")
        if name and name[0].isalnum() and name[-1].isalnum():
            names[name].append(unit)
    targets = {name: ids[0] for name, ids in names.items() if len(ids) == 1}
    index = defaultdict(list)
    for name in sorted(names, key=len, reverse=True):
        index[re.match(r"\w+", name)[0]].append(name)

    links = defaultdict(dict)
    counts = Counter()
    for unit, owners in snapshot["owners"].items():
        physical = passages[unit]
        text = set(phrases(physical["text"], index))
        for key in owners:
            record = records[key]
            if (
                record["rejection"]
                or not record["binding"]
                or not any(
                    c["key"] in physical["refs"] and c["physical"] == physical["page"]
                    for c in record["binding"]["citations"]
                )
            ):
                raise ValueError("Missing physical binding")
            for field in ("conditions", "exceptions", "timing", "scope"):
                for name in phrases(record[field], index):
                    if name not in targets:
                        continue
                    target = targets[name]
                    if name in text and target != unit:
                        links[unit].setdefault(target, (key, field, name))
                        counts[field] += 1
    return links, dict(
        unique_headings=len(targets),
        condition_links=counts["conditions"],
        exception_links=counts["exceptions"],
    )


def extend(ids, links):
    seen = set(ids)
    trace = {}
    for source in ids:
        for target, reason in links.get(source, {}).items():
            if target not in seen:
                trace.setdefault(target, (source, *reason))
    return trace
