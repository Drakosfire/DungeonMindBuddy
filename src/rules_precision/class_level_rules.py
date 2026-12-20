import re
from collections import defaultdict

from .core import dependency_index as graph
from .srd_dependency_index import words

roles = defaultdict(list)
for key, record in graph.claims.items():
    node = record["node"]
    owner = node.get("owner_class")
    level = node.get("class_level")
    trigger = node.get("trigger")
    if (
        isinstance(owner, str)
        and isinstance(level, int)
        and isinstance(trigger, str)
        and graph.refs[key]
    ):
        roles[owner.casefold()].append((level, trigger, key))
stop = {
    "a",
    "an",
    "on",
    "at",
    "in",
    "of",
    "the",
    "or",
    "and",
    "you",
    "your",
    "own",
    "for",
    "to",
    "with",
}


def additions(question, packet):
    normalized = " ".join(words(question))
    q = set(words(question))
    results = {}
    for owner, rules in sorted(roles.items()):
        label = re.escape(owner)
        matches = re.findall(
            rf"\b(?:level (\d+) {label}|{label} (\d+) levels|{label} level (\d+))\b",
            normalized,
        )
        levels = {int(v) for match in matches for v in match if v}
        if len(levels) != 1:
            continue
        level = next(iter(levels))
        eligible = defaultdict(list)
        for threshold, trigger, key in rules:
            if threshold <= level and (set(words(trigger)) - stop) & q:
                eligible[trigger].append((threshold, key))
        for trigger, options in sorted(eligible.items()):
            for threshold, key in sorted(options):
                for passage in sorted(graph.refs[key] - packet):
                    results[passage] = dict(
                        rule=key,
                        owner=owner,
                        class_level=level,
                        rule_level=threshold,
                        trigger=trigger,
                    )
    return results


def follow(question, packet):
    return additions(question, packet)
