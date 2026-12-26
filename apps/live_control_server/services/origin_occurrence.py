"""Source-specific sheet evidence. Game choices are qualified by the worker."""

from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re

from .character_binding import Gap


@lru_cache(maxsize=1)
def _book():
    raw = (
        Path(__file__).resolve().parents[2] / "live-control-ui/src/spells/index.json"
    ).read_bytes()
    if (
        sha256(raw).hexdigest()
        != "6886e124325e3769e1070b0c417bc69568b107d829c92b5332e8b97a2484db07"
    ):
        raise Gap("Source index changed")
    return json.loads(raw)


def evidence(fields, sheet, span, source, attack, selected, catalog):
    # Do not borrow the class ability or attack bonus for an origin.
    species = fields.field("RACE").text.strip()
    if species != sheet["species"]:
        raise Gap("Species mismatch")

    for item in fields.spans:
        index = re.fullmatch(r"spellSource([0-9]+)", item.locator.field or "")
        if not index or item.text.strip() != source:
            continue

        def read(prefix):
            return fields.field("spell" + prefix + index[1], item.page)

        read("Source")
        title = read("Name")
        if title.id == span.id:
            continue
        name = title.text.strip()
        reference = read("Page").text.strip()
        known = [
            r for r in catalog if r["name"] == name and reference in r["references"]
        ]
        if known:
            (other,) = known
            if "slots" not in other:
                raise Gap("Competing cantrip")
            continue
        # Higher-level entries from the same feature are not competing cantrips.
        book = _book()
        phb = book["anchors"].get(sha256(name.lower().encode()).hexdigest())
        if phb and reference == f"PHB-2024 {phb['page']}" and phb["level"] > 0:
            continue
        raise Gap("Check competing source")
    return dict(
        species=species.lower(),
        scores={k: v for k, v in sheet["abilities"].items() if type(v) is int},
        attack=attack,
        proficiency=int(fields.field("ProfBonus").text),
        selected=selected,
        sibling_actions=[],
    )
