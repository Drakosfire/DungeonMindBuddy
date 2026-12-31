"""Preserve the complete model record. Qualify evidence and links independently."""

from collections import Counter
from dataclasses import dataclass
import json
import re

from jsonschema import Draft202012Validator

from .profiles import QUESTION_SCHEMA, RECAP_SCHEMA, REFERENCE_SCHEMA


@dataclass(frozen=True)
class Finding:
    local_id: str
    record: dict
    current: tuple[str, ...]
    earlier: tuple[str, ...]
    related: tuple[str, ...] = ()
    editorial: dict | None = None


@dataclass(frozen=True)
class Hold:
    position: int
    reason: str
    link_index: int | None = None


@dataclass(frozen=True)
class Admission:
    findings: tuple[Finding, ...]
    holds: tuple[Hold, ...]


def _unique(items):
    if len(dict(items)) != len(items):
        raise ValueError("Ambiguous response member")
    return dict(items)


def decode(response: dict, model: str) -> dict:
    if (
        response.get("status") != "completed"
        or response.get("model") != model
        or response.get("store") is not False
        or response.get("error")
        or response.get("incomplete_details")
    ):
        raise ValueError("Unexpected corpus response")
    messages = [item for item in response["output"] if item["type"] == "message"]
    if len(messages) != 1 or messages[0].get("status") != "completed":
        raise ValueError("Expected one completed message")
    content = messages[0]["content"]
    if len(content) != 1 or content[0]["type"] != "output_text":
        raise ValueError("Expected one structured output")
    result = json.loads(content[0]["text"], object_pairs_hook=_unique)
    if not isinstance(result, dict):
        raise ValueError("Expected a response object")
    return result


def cues(answer, current):
    if not Draft202012Validator(QUESTION_SCHEMA).is_valid(answer):
        raise ValueError("Invalid recap questions")
    return {
        str(i): q
        for i, q in enumerate(answer["needs"])
        if q["line"] in current and q["question"].strip()
    }


def _valid(label):
    return label.strip().lower() not in {"", "?", "unknown", "none"}


def _items(value, schema, field):
    # Envelope failures invalidate the result. A malformed item cannot remove valid siblings.
    if (
        not isinstance(value, dict)
        or not isinstance(value.get(field), list)
        or not Draft202012Validator(schema).is_valid({**value, field: []})
    ):
        raise ValueError("Invalid extraction envelope")
    validate = Draft202012Validator(schema["properties"][field]["items"])
    return [
        (i, r if validate.is_valid(r) else None) for i, r in enumerate(value[field])
    ]


def recap(answer, current, earlier):
    accepted, held = [], []
    for index, r in _items(answer, RECAP_SCHEMA, "records"):
        if r is None:
            reason = "record schema"
        elif not all(
            r[k].strip() for k in ("actor", "target", "audience")
        ) or not _valid(r["predicate"]):
            reason = "incomplete arguments"
        elif not r["now"] or not set(r["now"]) <= current.keys():
            reason = "current evidence"
        elif not set(r["past"]) <= earlier.keys():
            reason = "past evidence"
        elif bool(r["past"]) != (r["kind"] == "link"):
            reason = "link mismatch"
        else:
            accepted.append(Finding(str(index), r, tuple(r["now"]), tuple(r["past"])))
            continue
        held.append(Hold(index, reason))
    return Admission(tuple(accepted), tuple(held))


def reference(answer, current, earlier):
    items = _items(answer, REFERENCE_SCHEMA, "assertions")
    counts = Counter(
        x["id"]
        for x in answer["assertions"]
        if isinstance(x, dict) and isinstance(x.get("id"), str)
    )
    ready, held = {}, []
    for i, r in items:
        if r is None:
            reason = "assertion schema"
        elif not re.fullmatch(r"A[1-9][0-9]*", r["id"]) or counts[r["id"]] != 1:
            reason = "ambiguous id"
        elif not any(map(_valid, r["entities"])) or not all(
            _valid(r[k]) for k in ("category", "proposition")
        ):
            reason = "empty assertion"
        elif not set(r["evidence"]) & current.keys() or any(
            t not in current and t not in earlier for t in r["evidence"]
        ):
            reason = "citation"
        else:
            ready[r["id"]] = (i, r)
            continue
        held.append(Hold(i, reason))
    accepted = []
    for key, (i, r) in ready.items():
        links = []
        for n, target in enumerate(r["links"]):
            if target not in ready or target == key:
                held.append(Hold(i, "link endpoint", n))
            else:
                links.append(target)
        accepted.append(
            Finding(
                key,
                r,
                tuple(t for t in r["evidence"] if t in current),
                tuple(t for t in r["evidence"] if t in earlier),
                tuple(links),
            )
        )
    return Admission(tuple(accepted), tuple(held))
