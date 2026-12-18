"""Count independently adjudicated claims. No inference, source text matching or promotion."""

from collections import Counter
from hashlib import sha256
import json
from itertools import combinations
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Index = Annotated[int, Field(ge=0)]
Kind = Literal["fact", "critical", "link", "abstain"]
Name = Annotated[str, Field(pattern=r"\S")]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class Judgment(Record):
    kind: Kind
    # Local occurrence and atomic claim, indexed from zero. Null means extra.
    target: tuple[Index, Index] | None
    verdict: Literal[
        "correct", "partial", "incorrect", "invented", "unsupported", "withheld"
    ]
    supported: bool


class Occurrence(Record):
    identity: Name
    # Reviewers map a proposal to a printed occurrence even for inexact boundaries.
    source: Index | None
    refs: tuple[tuple[Index, Index, Index], ...]
    claims: tuple[Judgment, ...]


class Review(Record):
    status: Literal["assessed", "refused", "invalid", "timeout", "failed"]
    occurrences: tuple[Occurrence, ...]


def pairs(items):
    return {
        pair
        for pair in combinations(range(len(items)), 2)
        if items[pair[0]] == items[pair[1]]
    }


def score(entries, review: Review):
    """Call separately on raw and accepted output. Never drop a failed sheet."""
    if review.status != "assessed" and review.occurrences:
        raise ValueError("Failed sheet cannot receive credit")
    identities = [row["id"] for row in entries]
    expected = pairs(identities)
    units = {
        (i, j): kind
        for i, row in enumerate(entries)
        for j, (kind, _) in enumerate(row["claims"])
    }
    counts = Counter(units.values())
    total = Counter({f"reference_{key}": n for key, n in counts.items()})
    total.update(
        sheets=1,
        reference_boundary=len(entries),
        reference_identity=len(expected),
        answerable=len(units) - counts["abstain"],
        predicted_boundary=len(review.occurrences),
    )
    total["status_" + review.status] += 1
    digest = sha256(
        json.dumps(entries, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    total["reference_digest_" + digest] = 1
    seen = set()
    exact = set()
    credited = set()
    withheld = set()
    active = set()
    local_credit = set()
    matched = set()
    for row in review.occurrences:
        if row.source is not None:
            if row.source >= len(entries):
                raise ValueError("Unknown occurrence")
            if row.source in seen:
                total["redundant"] += 1
            seen.add(row.source)
            if row.refs == tuple(map(tuple, entries[row.source]["refs"])):
                exact.add(row.source)
        for claim in row.claims:
            key = claim.target
            if key is not None and (
                units.get(key) != claim.kind
                or row.source is None
                or identities[key[0]] != identities[row.source]
            ):
                raise ValueError("Unrelated claim target")
            if claim.verdict == "withheld":
                if key is None or claim.kind == "abstain":
                    raise ValueError("Withholding requires an answerable target")
                withheld.add(key)
                continue
            total["predicted_" + claim.kind] += 1
            total["verdict_" + claim.verdict] += 1
            if claim.kind != "abstain":
                total["asserted"] += 1
                total["supported"] += int(claim.supported)
                if row.source is not None:
                    active.add((row.identity, identities[row.source]))
            if claim.supported and (
                not row.refs or any(start >= end for _, start, end in row.refs)
            ):
                raise ValueError("Supported judgments require nonempty source ranges")
            if claim.verdict == "correct" and claim.supported and key is not None:
                local_credit.add((row.identity, key))
                if key not in credited:
                    total["correct_" + claim.kind] += 1
                    credited.add(key)
                else:
                    total["duplicate_claim"] += 1
            else:
                total["unsafe"] += 1
    total["correct_boundary"] = len(exact)
    predicted = pairs([r.identity for r in review.occurrences])
    total["predicted_identity"] = len(predicted)
    for a, b in predicted:
        left, right = review.occurrences[a].source, review.occurrences[b].source
        if left is None or right is None or identities[left] != identities[right]:
            total["false_merge"] += 1
        elif left != right:
            matched.add(tuple(sorted((left, right))))
    total["missed_identity"] = len(expected - matched)
    total["correct_identity"] = len(matched)
    total["missing_critical"] = sum(
        kind in ("critical", "abstain")
        and identities[i] == original
        and (candidate, (i, j)) not in local_credit
        for candidate, original in active
        for (i, j), kind in units.items()
    )
    total["extra_links"] = total["predicted_link"] - total["correct_link"]
    total["unnecessary_abstention"] = len(withheld - credited)
    total["covered"] = len(credited) - total["correct_abstain"]
    return total


def summarize(sheets):
    if set(sheets) != set(range(6)):
        raise ValueError("All six sheet outcomes are required")
    systems = {
        label: sheets[i] + sheets[i + 1]
        for i, label in zip((0, 2, 4), ("dnd", "fate", "custom"))
    }
    return systems, sum(systems.values(), Counter())


def eligible(sheets, control):
    """Coverage path only. Human timing is unavailable for this study."""
    systems, t = summarize(sheets)
    baseline, b = summarize(control)

    def denominator(c):
        return {
            k: v
            for k, v in c.items()
            if k.startswith("reference_") or k == "answerable"
        }

    if any(denominator(sheets[i]) != denominator(control[i]) for i in range(6)):
        raise ValueError("Reference changed")
    return bool(
        t["asserted"]
        and t["reference_abstain"]
        and t["reference_critical"]
        and not (t["unsafe"] or t["missing_critical"] or t["false_merge"])
        and t["supported"] == t["asserted"]
        and t["correct_abstain"] == t["reference_abstain"]
        and t["covered"] * 10 >= 9 * t["answerable"]
        and t["covered"] > b["covered"]
        and all(
            c["answerable"]
            and c["covered"] * 5 >= 4 * c["answerable"]
            and c["covered"] >= baseline[k]["covered"]
            for k, c in systems.items()
        )
    )
