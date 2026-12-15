"""Read saved HTML tables while preserving source rows and cell spans."""

import re
from html.parser import HTMLParser


class TableParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows = []
        self.table = -1
        self.row = None
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.table += 1
        elif tag == "tr" and self.table >= 0:
            self.row = []
        elif tag in ("th", "td") and self.row is not None:
            attrs = dict(attrs)
            self.cell = {
                "header": tag == "th",
                "rowspan": int(attrs.get("rowspan", 1)),
                "colspan": int(attrs.get("colspan", 1)),
                "text": [],
            }
        elif tag == "br" and self.cell is not None:
            self.cell["text"].append(" ")

    def handle_data(self, data):
        if self.cell is not None:
            self.cell["text"].append(data)

    def handle_endtag(self, tag):
        if tag in ("th", "td") and self.cell is not None:
            self.cell["text"] = " ".join("".join(self.cell["text"]).split())
            self.row.append(self.cell)
            self.cell = None
        elif tag == "tr" and self.row is not None:
            self.rows.append({"table": self.table, "cells": self.row})
            self.row = None


def rows(html):
    parser = TableParser()
    parser.feed(html)
    parser.close()
    return parser.rows


def term_sequence(text):
    text = re.sub(r"(?<=[A-Za-z])[-\u00ad]\s+(?=[a-z])", "", text)
    return tuple(re.findall(r"[^\W_]+", text.casefold()))


def flat_roll_rows(text):
    """Parse the saved one-line-per-row representation of some roll tables."""
    heading, separator, body = text.partition(" — ")
    if not separator or not re.match(r"^\d+d\d+\s+\S", heading, re.I):
        return []
    return [
        line.strip()
        for line in body.splitlines()
        if re.match(r"^\d+(?:[-–]\d+)?\s", line.strip())
    ]
