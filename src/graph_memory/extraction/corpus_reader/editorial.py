"""Apply trusted, prepublication wording reviews to exact admitted recaps."""

from dataclasses import replace
from hashlib import sha256
import json

from . import admission


def digest(value):
    raw = json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))
    return sha256(raw.encode()).hexdigest()


def proof(result, finding):
    pins = []
    for alias in (*finding.current, *finding.earlier):
        p = result.passages[alias]
        s = p.source
        pins.append(
            [
                alias,
                s.world,
                s.campaign,
                s.document,
                s.revision,
                s.digest,
                s.ordinal,
                p.start,
                p.end,
            ]
        )
    return digest([finding.local_id, finding.record, pins])


def apply_reviews(result, reviews):
    """Caller owns authorization. Never interpret a model field as a review."""
    if not isinstance(reviews, dict):
        raise ValueError("Invalid review set")
    if not reviews:
        return result
    if not result.active.recap:
        raise ValueError("Expected recap review")
    pending = dict(reviews)
    findings = []
    for f in result.admission.findings:
        if f.local_id not in pending:
            findings.append(f)
            continue
        r = pending.pop(f.local_id)
        if not isinstance(r, dict) or set(r) != {
            "proof",
            "original",
            "changes",
            "reason",
            "review",
        }:
            raise ValueError("Invalid review")
        if r["proof"] != proof(result, f) or digest(r["original"]) != digest(f.record):
            raise ValueError("Stale review")
        delta = r["changes"]
        if (
            not isinstance(delta, dict)
            or not delta
            or not set(delta) <= {"predicate", "text"}
            or any(
                not isinstance(v, str) or not v.strip()
                for v in [r["reason"], r["review"], *delta.values()]
            )
            or any(f.record[k] == v for k, v in delta.items())
        ):
            raise ValueError("Invalid wording correction")
        updated = {**f.record, **delta}
        checked = admission.recap(
            {"records": [updated], "decisions": []},
            dict.fromkeys(f.current),
            dict.fromkeys(f.earlier),
        )
        if not checked.findings or checked.holds:
            raise ValueError("Inadmissible correction")
        stamp = {k: r[k] for k in ("review", "reason", "proof")}
        stamp["review_digest"] = digest(r)
        findings.append(replace(f, record=updated, editorial=stamp))
    if pending:
        raise ValueError("Unknown review target")
    return replace(
        result, admission=replace(result.admission, findings=tuple(findings))
    )
