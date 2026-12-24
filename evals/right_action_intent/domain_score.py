"""Offline Right Action labels and scoring. Never pass the label file to Jev."""
import json
from collections import Counter
from hashlib import sha256
from math import isfinite
from pathlib import Path

from .run import grade_choice, load_suite

DOMAINS = ("remember", "understand", "imagine", "decide", "make", "change", "run")
HERE = Path(__file__).parent


def context_digest(state):
    data = json.dumps(state, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return sha256(data.encode()).hexdigest()


def labels(path=HERE / "domain-v1.json"):
    """Bind a separate, local-only interpretation key to the untouched v1 input."""
    digest, _, cases = load_suite(HERE / "cases.json")
    key = json.loads(path.read_bytes())
    if key["fixture_sha256"] != digest or key["schema"] != "right_action_domains_v1":
        raise ValueError("Wrong fixture or domain key version")
    result = {}
    by_context = {}
    for case, row in zip(cases, key["rows"], strict=True):
        name, primary, alternatives, reason = row
        if name != case["id"] or name in result:
            raise ValueError("Missing, duplicated or reordered case")
        if primary is not None and primary not in DOMAINS:
            raise ValueError("Unknown primary domain")
        if (not isinstance(alternatives, list) or len(set(alternatives)) != len(alternatives)
                or not set(alternatives) <= set(DOMAINS) or primary in alternatives
                or (primary is None and alternatives)):
            raise ValueError("Invalid alternative domains")
        if (primary is None or alternatives) and not (isinstance(reason, str) and reason.strip()):
            raise ValueError("Missing ambiguity rationale")
        context = context_digest(case["input"])
        interpretation = (primary, tuple(alternatives))
        if by_context.setdefault(context, interpretation) != interpretation:
            raise ValueError("Identical input with conflicting domains")
        result[name] = (context, primary, tuple(alternatives), case["expected"])
    return result


def validate_vote(vote):
    selected, probabilities = vote["selected"], vote["probabilities"]
    if selected not in DOMAINS or set(probabilities) != set(DOMAINS):
        raise ValueError("Missing or unknown domain")
    if any(type(p) not in (float, int) or not isfinite(p) or not 0 <= p <= 1
           for p in probabilities.values()) or sum(probabilities.values()) == 0:
        raise ValueError("Invalid domain weight")
    return selected


def score(rows, key, *, control=False):
    """Grade previously verified decisions. Missing attempts require explicit failure rows."""
    if key != labels():
        raise ValueError("Expected complete registered label key")
    _, actions, _ = load_suite(HERE / "cases.json")
    counts = Counter()
    confusion = Counter()
    seen = set()
    for row in rows:
        name = row["id"]
        if name in seen or name not in key:
            raise ValueError("Duplicate or unexpected case")
        seen.add(name)
        context, primary, alternatives, expected = key[name]
        if row["input_sha256"] != context:
            raise ValueError("Wrong conversation")
        vote, action = row["domain"], row["action"]
        if control and vote is not None:
            raise ValueError("Control had a domain call")
        if not control and vote is None and action is not None:
            raise ValueError("Action without domain")
        if action is None:
            if not row.get("failure"):
                raise ValueError("Unexplained missing decision")
            counts["failed"] += 1
        else:
            if row.get("failure"):
                raise ValueError("Contradictory outcome")
            counts[grade_choice(action, expected, actions)] += 1
        if control:
            continue
        selected = validate_vote(vote) if vote is not None else None
        if primary is None:
            counts["unresolved"] += 1
            continue
        counts["domain_cases"] += 1
        confusion[f"{primary} -> {selected or 'failed'}"] += 1
        counts["strict"] += selected == primary
        acceptable = selected == primary or selected in alternatives
        counts["acceptable"] += acceptable
        counts["joint"] += acceptable and action == expected
    if seen != set(key):
        raise ValueError("Incomplete case schedule")
    return dict(cases=len(seen), counts=dict(counts), confusion=dict(confusion))
