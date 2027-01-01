"""Reviewed citations for individual World entities. These never grant an action."""

from functools import cache
from hashlib import sha256
import json
from pathlib import Path

from fastapi import HTTPException
from pydantic import Field

from application_state.player_sheets import Record
from .projection import infer, digest

PIN = "5cb6e10bb8faeea37885a32bde86387deb74e075d0cb238cab90bbe4b63805db"


class Reference(Record):
    source: str = Field(min_length=1, max_length=180)
    evidence: str = Field(pattern=r"^[0-9a-f]{64}$")


@cache
def choices():
    raw = Path(__file__).with_name("item_references.json").read_bytes()
    if sha256(raw).hexdigest() != PIN:
        raise HTTPException(
            503, "Item references changed. Check the installed edition."
        )
    return json.loads(raw)["choices"]


def held(item, pc, session):
    history = item["history"]
    return (
        item["available"]
        and item["source"] == "graph"
        and bool(history)
        and all(e["session"] and e["session"] <= session for e in history)
        and infer(history, pc, session)[0] in {"carried", "possessed"}
    )


def record(correction, item, sheet):
    ref = correction.reference
    if ref is None:
        return {}
    choice = choices().get(ref.source)
    if not choice or choice["evidence"] != ref.evidence:
        raise HTTPException(409, "The item reference changed. Select its source again.")
    obs = correction.observation
    if (
        obs.quantity != 1
        or obs.state not in {"possessed", "carried"}
        or not held(item, sheet.pc_id, obs.session)
    ):
        raise HTTPException(
            422,
            "Choose one held World item with dated, consistent custody. A stack needs separate records.",
        )
    return dict(reference=dict(**ref.model_dump(), sheet=sheet.digest))


def project(items, scope, version, sheet):
    for item in items:
        review = item["reviews"][-1] if item["reviews"] else None
        if not review or not (ref := review.get("reference")):
            continue
        obs = review["observation"]
        choice = choices().get(ref["source"])
        if (
            not choice
            or choice["evidence"] != ref["evidence"]
            or review["sheet_revision"] != sheet.revision
            or ref["sheet"] != sheet.digest
            or item["stale"]
            or item.get("uncertain")
            or review["basis"] != item["basis"]
            or obs["quantity"] != 1
            or item["quantity"] != 1
            or item["state"] not in {"possessed", "carried"}
            or not held(item, sheet.pc_id, obs["session"])
        ):
            item["reference_changed"] = True
            continue
        item["reference"] = dict(
            **choice,
            source=ref["source"],
            instance=digest([*scope.params(), version, item["key"]]),
        )
