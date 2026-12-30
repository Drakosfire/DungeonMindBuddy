"""Blind paired judgments for already verified Remember captures.

The caller owns admission, source evidence, the exact stage schedule, original
attempt and delivery checks. Preserve the existing per-case scoring fields.
"""

import json
import secrets

from evals.conversation_first.pair_review import FLAG, TEXT, both
from evals.conversation_first.readers import consult, obj, save

TASK = (
    "Judge each answer separately against the question, supplied source material and "
    "the citations the GM received. Do not use outside knowledge. Give answer credit "
    "only for a complete correct answer, including all requested details. Give grounded "
    "credit only for supported claims with citations when evidence is required. A plan "
    "or roster alone cannot establish play. Respect inaccessible or missing evidence. "
    "For connected, require the actual relationship across both sources. For scope, "
    "check both the intended records and the terms, and require clarification without "
    "reading when ambiguous. Give a short specific reason. Uncertainty earns no credit."
)
KINDS = {"fact": (), "connection": ("connected",), "catalog": ("scope",)}


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _validate(rows):
    _require(isinstance(rows, dict) and rows, "Missing pairs")
    for key, pair in rows.items():
        _require(isinstance(key, str) and key.strip(), "Invalid position key")
        _require(set(pair) == {"control", "candidate"}, "Missing comparison arm")
        for row in pair.values():
            _require(
                set(row)
                == {
                    "question",
                    "answer",
                    "kind",
                    "citations",
                    "references",
                    "delivered",
                    "unchanged",
                    "context",
                },
                "Unknown reader fields",
            )
            _require(row["kind"] in KINDS, "Unknown case kind")
            for field in ("citations", "references"):
                _require(
                    isinstance(row[field], list)
                    and all(
                        set(item) == {"title", "excerpt"}
                        and all(isinstance(v, str) and v.strip() for v in item.values())
                        for item in row[field]
                    ),
                    "Invalid source material",
                )
            _require(
                isinstance(row["context"], dict)
                and all(
                    k in {"prior", "query", "read", "scope"}
                    and isinstance(v, str)
                    and v.strip()
                    for k, v in row["context"].items()
                ),
                "Invalid case context",
            )
            for field in ("delivered", "unchanged"):
                _require(type(row[field]) is bool, "Missing independent check")
            for field in ("question", "answer"):
                _require(
                    isinstance(row[field], str) and row[field].strip(), "Missing text"
                )
        for field in ("kind", "question", "references"):
            _require(
                pair["control"][field] == pair["candidate"][field], "Unmatched pair"
            )


def review(root, rows, *, replay=False, allow_private_review=False):
    """Two opposite orders, stable across replay. No product calls or retries."""
    _require(
        type(replay) is bool and (replay or allow_private_review is True),
        "Private review not authorized",
    )
    _validate(rows)
    bindings = [[key, arm] for key in rows for arm in ("control", "candidate")]
    path = root / "bindings.json"
    if not replay:
        secrets.SystemRandom().shuffle(bindings)
        save(path, {secrets.token_hex(8): pair for pair in bindings})
    order = json.loads(path.read_bytes())
    _require(sorted(order.values()) == sorted(bindings), "Changed pairs")

    def reader(index):
        items = list(order if not index else reversed(order))
        packet, schema = [], {}
        for token in items:
            key, arm = order[token]
            row = rows[key][arm]
            packet.append(
                dict(
                    id=token,
                    **{
                        k: v
                        for k, v in row.items()
                        if k not in ("delivered", "unchanged")
                    },
                )
            )
            schema[token] = obj(
                dict(
                    answer=FLAG,
                    grounded=FLAG,
                    reason=TEXT,
                    **dict.fromkeys(KINDS[row["kind"]], FLAG),
                )
            )
        return consult(
            root, f"reader-{index}", TASK, packet, obj(schema), replay=replay
        )

    reviews = both(reader)
    judgments = {}
    for token, (key, arm) in order.items():
        row = rows[key][arm]
        judgments.setdefault(key, {})[arm] = [
            dict(result[token], delivered=row["delivered"], unchanged=row["unchanged"])
            for result, _ in reviews
        ]
    # Bind deterministic observations to the reviewed answer, including duplicate
    # prose across arms where a swapped order would otherwise be indistinguishable.
    evidence = dict(order=list(order.items()), rows=rows, judgments=judgments)
    evidence = json.loads(json.dumps(evidence))
    if not replay:
        save(root / "verified.json", evidence)
    _require(
        json.loads((root / "verified.json").read_bytes()) == evidence,
        "Changed review evidence",
    )
    return judgments, [span for _, span in reviews]
