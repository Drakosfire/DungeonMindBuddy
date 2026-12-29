"""Read immutable feature blocks in the supported three-column character layout.

One-based locators identify the source. Action summaries and equipment never
establish grants. No stored reading or availability is changed here.
"""
from dataclasses import dataclass
from hashlib import sha256
import re
import unicodedata


def clean(text):
    return " ".join(unicodedata.normalize("NFKC", text).split())


def fingerprint(text):
    return sha256(clean(text).encode()).hexdigest()


@dataclass(frozen=True)
class Feature:
    owner: str
    name: str
    reference: str
    parent: str
    start: tuple[int, int, int]
    body: str


def _lines(pages):
    for page, text in enumerate(pages[1:], 2):
        lines = text.splitlines()
        footer = ("ADDITIONAL " if page > 2 else "") + "FEATURES & TRAITS"
        ends = [i for i, line in enumerate(lines) if clean(line) == footer]
        # pdftotext omits unused lines on short additional feature pages.
        minimum = 48 if page == 2 else 9
        if len(ends) != 1 or not minimum <= ends[0] <= 55:
            if ends or "FEATURES & TRAITS" in text:
                raise ValueError("Malformed continuation")
            break
        if page > 2:
            after = next((clean(s) for s in lines[ends[0] + 1:] if s.strip()), "")
            if after and after != "NAME QTY WEIGHT NAME QTY WEIGHT":
                raise ValueError("Unverified end of features")
        # Reader order is down each column, including continuations at its top.
        bounds = (0, 68, 145, None) if page == 2 else (0, 64, 140, None)
        for col, (left, right) in enumerate(zip(bounds, bounds[1:]), 1):
            for i in range(9, ends[0]):
                line = clean(lines[i][left:right])
                if line:
                    yield (page, col, i + 1), line


def occurrences(pages):
    owner = parent = reference = ""
    current = None
    body = []
    try:
        lines = list(_lines(pages))
    except ValueError:
        return
    for loc, line in lines:
        section = re.fullmatch(r"=== (.+?) ===", line)
        if line.startswith("==") and not section:
            owner = parent = reference = ""
            current, body = None, []
            continue
        title = re.fullmatch(r"([*|]) (.+?) •(?: (.+))?", line)
        if section or title or line.startswith("* "):
            if current:
                yield Feature(*current, " ".join(body))
            current, body = None, []
        if section:
            label = section[1]
            owner = label.removesuffix(" FEATURES").casefold() if label.endswith(" FEATURES") else ""
            parent = reference = ""
        elif title and title[1] == "*":
            parent, reference = title[2], title[3] or ""
            current = owner, parent, reference, "", loc
        elif title and parent:
            current = owner, title[2], title[3] or reference, parent, loc
        elif line.startswith("* "):
            parent = reference = ""
        elif current:
            body.append(line)
    if current:
        yield Feature(*current, " ".join(body))


def resolve(entries, ranks, bindings):
    """Return proof keys only. A user-supplied label cannot mint a capability."""
    index = {}
    for e in entries:
        index.setdefault((e.owner, e.name.casefold()), []).append(e)
    for key, b in bindings.items():
        owner = b["class"]
        level = ranks.get(owner, 0)
        if not b["minimum"] <= level <= b.get("maximum", 20):
            continue
        matches = index.get((owner, b["title"].casefold()), [])
        if len(matches) != 1:
            continue
        e = matches[0]
        if (e.reference and e.reference == b["reference"] and e.parent == b.get("parent", "")
                and e.body and fingerprint(e.body) in b["bodies"]):
            yield key
