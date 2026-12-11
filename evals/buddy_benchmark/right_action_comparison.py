"""Compare matched coverage from regraded, pinned Buddy assessments."""

from collections import Counter
from hashlib import sha256
from pathlib import Path

from .right_action_coverage import coverage_report


def compare_coverage(reference_path, candidate_path):
    inputs = {}
    reports = {}
    for name, source in (("reference", reference_path), ("candidate", candidate_path)):
        path = Path(source).resolve()
        digest = sha256(path.read_bytes()).hexdigest()
        inputs[name] = {"path": str(path), "sha256": digest}
        reports[name] = coverage_report(path, expected_sha256=digest)
    reference = {row["id"]: row for row in reports["reference"]["cases"]}
    candidate = {row["id"]: row for row in reports["candidate"]["cases"]}
    if reference.keys() != candidate.keys():
        raise ValueError("Right Action comparison requires a common matrix")

    cases = [compare_case(reference[case], row) for case, row in candidate.items()]
    counts = Counter(row["disposition"] for row in cases)
    return {
        "schema": "dmb_right_action_comparison_v1",
        "inputs": inputs,
        "matrix": reports["candidate"]["matrix"],
        "denominators": {name: report["denominators"] for name, report in reports.items()},
        "counts": dict(counts),
        "cases": cases,
    }


def compare_case(reference, candidate):
    """Keep coverage changes and unbound inputs outside the verdict delta."""
    before, after = reference["evidence"], candidate["evidence"]
    result = {
        "id": candidate["id"], "tier": candidate["tier"],
        "reference": reference["status"], "candidate": candidate["status"],
        "reference_surface": reference["surface"], "candidate_surface": candidate["surface"],
    }
    if not before or not after:
        disposition = "coverage_gained" if after else "coverage_lost" if before else "no_observations"
        return {**result, "disposition": disposition}
    old = {item["variant"]: item for item in before}
    new = {item["variant"]: item for item in after}
    reason = None
    if reference["surface"] != candidate["surface"]:
        reason = "surface_changed"
    elif reference["missing_variants"] or candidate["missing_variants"] or old.keys() != new.keys():
        reason = "incomplete_or_changed_variants"
    elif any(not item.get("fixture_binding") for item in (*before, *after)):
        reason = "fixture_state_unbound"
    elif any(old[name]["fixture_binding"] != item["fixture_binding"] for name, item in new.items()):
        reason = "fixture_changed"
    elif any(old[name]["kind"] != item["kind"] or old[name]["checks"].keys() != item["checks"].keys()
             for name, item in new.items()):
        reason = "assessment_changed"
    if reason is not None:
        return {**result, "disposition": "incomparable", "reason": reason}

    checks = {}
    for name, item in sorted(new.items()):
        checks[name] = {}
        for check, actual in sorted(item["checks"].items()):
            expected = old[name]["checks"][check]
            if actual is None or expected is None or actual != expected:
                checks[name][check] = {"reference": expected, "candidate": actual}
    if any(None in change.values() for group in checks.values() for change in group.values()):
        disposition = "matched_unproven"
    else:
        disposition = "matched_changed" if any(checks.values()) else "matched_unchanged"
    return {**result, "disposition": disposition, "check_differences": checks}
