"""Freeze the current B04 mounted fixtures without sending a question."""

from hashlib import sha256
import json

from evals.buddy_benchmark import right_action_coverage as matrix
from evals.buddy_benchmark.build_page_edit import FIXTURE
from evals.buddy_benchmark.plan_cards import FIXTURE as PLAN
from .inventory import index

MATRIX_SHA = "5cc39b90da932666c03f888d4aad78852149f3a015a6e10241d0d22d30207240"
FILES = {
    "discussion": (
        FIXTURE.with_name("discussion.json"),
        "acd2309e48afc3570a6793c53f8429e32bee2cc225e73126669a775999a2927c",
    ),
    "clarification": (
        FIXTURE.with_name("clarification.json"),
        "310b70eafd3031c431242ea6ddcfa5457bac465cade415e92ff9d780e3baba6f",
    ),
    "build_page_edit": (
        FIXTURE,
        "bf965e5ca1fe6839a7ad384a7a5f6b6ebad51cba944cc3b0dbcde8bf339e1d81",
    ),
    "plan_cards": (
        PLAN,
        "23747e0ab3d68b837aed4dd2ef25150f269888dc3e95138be65fb0e072334189",
    ),
}


def pinned(path, digest):
    body = path.read_bytes()
    if sha256(body).hexdigest() != digest:
        raise ValueError("B04 fixture drift")
    return body


def inventory():
    tiers = matrix.matrix_cases(pinned(matrix.MATRIX, MATRIX_SHA))
    ids = index("cases")["mounted"]["ids"]
    history = index("controls")["evals/right-action-baseline.md#historical"]["ids"]
    if list(tiers) != ids or not set(history) <= set(ids):
        raise ValueError("B04 matrix changed")
    contracts = matrix.mounted_case_contracts()
    records = {}
    for kind, (path, digest) in FILES.items():
        data = json.loads(pinned(path, digest))
        for fixture in data.get("cases", [data]):
            key = fixture["id"]
            if (
                key in records
                or contracts[key][:2] != (kind, fixture["surface"])
                or tiers[key] != fixture["tier"]
            ):
                raise ValueError("B04 mounted contract drift")
            records[key] = dict(
                kind=kind,
                source_sha256=digest,
                variants=sorted(contracts[key][2]),
                fixture=fixture,
            )
    if set(records) != set(contracts):
        raise ValueError("B04 fixture coverage changed")
    return [
        dict(
            id=key,
            tier=tiers[key],
            historical_id=key in history,
            registration=records.get(key),
        )
        for key in ids
    ]


def schedule():
    """Preserve single-worker capture order. The smoke doubles as its own result."""
    rows = inventory()
    page = next(r["registration"]["fixture"] for r in rows if r["id"] == "PAGE-EDIT-3")
    jobs = []
    for r in sorted(rows, key=lambda r: r["id"] != "CLARIFY-1"):
        entry = r["registration"]
        if entry is None:
            continue
        fixture = entry["fixture"]
        for variant in entry["variants"]:
            jobs.append(
                dict(
                    id=r["id"],
                    variant=variant,
                    smoke=r["id"] == "CLARIFY-1",
                    kind=entry["kind"],
                    source_sha256=entry["source_sha256"],
                    fixture=fixture,
                    starter=fixture.get("starting_markdown", page["starting_markdown"]),
                )
            )
    return jobs


def coverage(verdicts):
    """Project already audited variant verdicts, never infer quality from delivery."""
    if not isinstance(verdicts, dict):
        raise ValueError("Require unique audited B04 variant keys")
    remaining = dict(verdicts)
    result = []
    for r in inventory():
        key, entry = r["id"], r["registration"]
        status = "unregistered"
        variants = {}
        if entry:
            for name in entry["variants"]:
                pair = (key, name)
                if pair in remaining:
                    verdict = remaining.pop(pair)
                    if verdict not in matrix.VERDICTS:
                        raise ValueError("Invalid B04 verdict")
                    variants[name] = verdict
            status = "registered_unrun"
            if "fail" in variants.values():
                status = "fail"
            elif variants:
                status = (
                    "pass"
                    if len(variants) == len(entry["variants"])
                    and set(variants.values()) == {"pass"}
                    else "unproven"
                )
        result.append(dict(id=key, tier=r["tier"], status=status, variants=variants))
    if remaining:
        raise ValueError("Unregistered B04 result")
    return result
