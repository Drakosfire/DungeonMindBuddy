"""Offline projection of reviewed, full-page fixed-layout sheet regions.

No rules lookup, available inventory or live acceptance. Reviewers can replace
a region and accept that draft. Never reinterpret a corrected entry as raw text.
"""

import re
from apps.live_control_server.services.character_review import History, replay
from contracts.character_interpretation import Source

ROW = re.compile(
    r"(.+?)\s{2,}([+-]\d+)\s+(\d+(?:d\d+)?(?:[+-]\d+)?) (\w+)(?:\s{2,}(.+))?$"
)


def occurrences(page):
    rows = []
    for line_no, line in enumerate(page.splitlines(), 1):
        # Other columns can share a line with the attack table.
        fields = re.split(r"\s{2,}", line.strip())
        for index, field in enumerate(fields):
            if not index or not re.fullmatch(r"[+-]\d+", field):
                continue
            if index + 1 >= len(fields) or not re.match(
                r"\d+(?:d\d+| )", fields[index + 1]
            ):
                continue
            match = ROW.fullmatch("  ".join(fields[index - 1 :]))
            if not match:
                raise ValueError("Unresolved attack row")
            label, bonus, damage, kind, notes = match.groups()
            rows.append(
                dict(
                    line=line_no,
                    label=label,
                    bonus=int(bonus),
                    damage=damage,
                    kind=kind,
                    notes=notes or "",
                )
            )
    if not rows:
        raise ValueError("No printed attacks")
    return rows


def project(history: History, source: Source, version: str):
    reading = replay(history)
    r = reading.interpretation
    if (
        not source.revision
        or reading.evidence.source != source
        or r.review != "accepted"
        or r.version != version
        or any(d.changes for d in history.decisions)
    ):
        raise ValueError("Need matching accepted page regions")
    spans = reading.evidence.spans
    if not spans or any(
        s.page != i or s.path != ("Layout",) for i, s in enumerate(spans, 1)
    ):
        raise ValueError("Expected one reviewed region per page")
    page = spans[0].text

    def one(pat):
        hits = re.findall(pat, page, re.M)
        if len(hits) != 1:
            raise ValueError("Missing or conflicting statistic")
        return hits[0]

    owner, level = one(r"^[ \t]*([A-Za-z]+) (\d+)[ \t]{2,}")
    scores = {}
    for name in ("Strength", "Dexterity"):
        scores[name] = int(
            one(
                r"^[ \t]*"
                + name.upper()
                + r"\b[^\n]*\n(?:[^\n]*\n){0,4}?[ \t]*(\d{1,2})[ \t]+"
            )
        )
    block = one(r"=== WEAPONS ===([\s\S]*?)=== TOOLS ===")
    prof = [
        line.strip()
        for line in block.splitlines()
        if re.fullmatch(r"[A-Za-z][A-Za-z, '\-]*", line.strip()) and "," in line
    ]
    if not prof:
        raise ValueError("Need proficiency review")
    training = []
    for s in spans:
        for weapon, trait in re.findall(r"\| ([^|\n()]+?) \((\w+)\) •", s.text):
            training.append(dict(label=weapon, property=trait, span=s.id))
    return dict(
        revision=source.revision,
        source=source.sha256,
        version=version,
        span=spans[0].id,
        owner=owner,
        level=int(level),
        scores=scores,
        proficiency=int(
            "".join(
                one(
                    r"\+(\d+)[ \t]+PROFICIENCY BONUS|PROFICIENCY BONUS[^\n]*\n(?:[^\n]*\n){0,2}?[ \t]*\+(\d+)[ \t]*$"
                )
            )
        ),
        training=training,
        proficiencies=" ".join(prof),
        rows=occurrences(page),
    )
