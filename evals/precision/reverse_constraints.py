"""Recover clauses that apply a source-defined term along a new dependency."""

import re
from collections import Counter, defaultdict
from math import log

from .definition_specificity import chunks

TITLE_TERM = re.compile(r"\b(?:[A-Z][a-z-]+ ){1,3}[A-Z][a-z-]+(?= \()")
CONSTRAINT = re.compile(r"\b(?:can.t|cannot|must|only|unless|until)\b")
WORD = re.compile(r"[a-z]+")
SUFFIX = re.compile(r"(?:ing|ed|s)$")


def words(text):
    return tuple(
        SUFFIX.sub("", token) if len(token) > 5 else token
        for token in WORD.findall(text.casefold())
    )


def contains(text, phrase):
    return any(
        text[i : i + len(phrase)] == phrase for i in range(len(text) - len(phrase) + 1)
    )


class ReverseConstraints:
    def __init__(self):
        self.text = {key: words(row["content"]) for key, row in chunks.items()}
        counts = Counter(term for text in self.text.values() for term in set(text))
        self.idf = {
            term: log((len(self.text) + 1) / (count + 1))
            for term, count in counts.items()
        }
        self.definitions = defaultdict(set)
        spellings = defaultdict(set)
        for key, row in chunks.items():
            heading = words(row["section"])
            lead, sep, _ = row["content"].partition(" — ")
            if sep and 1 <= len(heading) <= 3 and words(lead) == heading:
                for label in TITLE_TERM.findall(row["content"]):
                    phrase = words(label)
                    self.definitions[key].add(phrase)
                    spellings[phrase].add(label)
        self.postings = defaultdict(list)
        if not spellings:
            return
        pattern = re.compile(
            r"\b(?:"
            + "|".join(
                re.escape(label)
                for label in sorted(
                    set().union(*spellings.values()), key=lambda s: (-len(s), s)
                )
            )
            + r")\b"
        )
        for key, row in chunks.items():
            content = row["content"]
            if not CONSTRAINT.search(content.casefold()):
                continue
            terms = set(self.text[key])
            title = set(words(re.split(r"(?<=[.!?]) ", content, maxsplit=1)[0]))
            linked = terms | set(words(row["section"]))
            for phrase in {words(label) for label in pattern.findall(content)}:
                self.postings[phrase].append((key, terms, linked, title))

    def follow(self, question, packet, limit=8):
        query = set(words(question))
        sources = defaultdict(set)
        for key in sorted(packet & self.definitions.keys()):
            for phrase in self.definitions[key]:
                sources[phrase].add(key)
        found = {}
        for phrase, definitions in sorted(sources.items()):
            anchor = next(
                (
                    key
                    for key in sorted(packet - definitions)
                    if contains(self.text[key], phrase)
                ),
                None,
            )
            if anchor is None:
                continue
            for key, terms, linked, title in self.postings[phrase]:
                if key in packet or len(terms & query) < 2:
                    continue
                distinct = query - set(phrase)
                score = (
                    sum(self.idf.get(w, 0) for w in sorted(linked & distinct))
                    / len(terms) ** 0.5
                )
                score += len(title & distinct)
                witness = (score, min(definitions), anchor, phrase)
                if score > 0 and (key not in found or witness > found[key]):
                    found[key] = witness
        ranked = sorted(found, key=lambda key: (-found[key][0], key))[:limit]
        return {key: found[key] for key in ranked}
