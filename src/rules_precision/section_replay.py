"""Replay section-local discovery against saved, unchanged retrieval packets."""

import re
from collections import defaultdict


def terms(value):
    return tuple(re.findall(r"\w+", value.casefold()))


def discover(chunks, row, question):
    packet = set(row["ids"])
    shortlist = set(row["shortlist"])
    question_terms = terms(question)

    def mentions(section):
        heading = terms(section)
        if not heading:
            return False
        for start in range(len(question_terms) - len(heading) + 1):
            phrase = question_terms[start : start + len(heading)]
            if phrase[:-1] == heading[:-1] and phrase[-1] in (
                heading[-1],
                heading[-1] + "s",
                heading[-1] + "es",
            ):
                return True
        return False

    by_section_page = defaultdict(set)
    for passage in packet:
        chunk = chunks[passage]
        if chunk["section"].strip():
            for page in chunk["pages"]:
                by_section_page[chunk["section"], page].add(passage)
    routes = {"shortlisted_sibling": {}, "named_section_sibling": {}}
    for passage, chunk in chunks.items():
        if passage in packet:
            continue
        section = chunk["section"]
        anchors = set()
        for page in chunk["pages"]:
            anchors.update(by_section_page.get((section, page), ()))
        if not anchors:
            continue
        if passage in shortlist:
            routes["shortlisted_sibling"][passage] = sorted(anchors)
        elif mentions(section):
            routes["named_section_sibling"][passage] = sorted(anchors)
    return routes
