"""Project pinned mounted action assessments onto the Right Action matrix."""

from collections import Counter
import json
from pathlib import Path
import re


MATRIX = Path(__file__).resolve().parents[1] / "right-action-coverage.md"
TIERS = ("direct", "contrast", "workflow")
_ACTION_ROW = re.compile(r"\| ([A-Z0-9]+(?:-[A-Z0-9]+)*) \|")
VERDICTS = {"pass", "fail", "unproven"}


def matrix_cases(matrix_bytes):
    """Read case IDs from the existing human-owned matrix in its display order."""
    rows = {}
    for line in matrix_bytes.decode().splitlines():
        action = _ACTION_ROW.match(line)
        if action:
            cells = line.strip().strip("|").split("|")
            if len(cells) != 4 or any(not cell.strip() for cell in cells[1:]):
                raise ValueError("Right Action matrix row requires three tier specifications")
            for number, tier in enumerate(TIERS, start=1):
                case_id = f"{action[1]}-{number}"
                if case_id in rows:
                    raise ValueError(f"Duplicate Right Action matrix case {case_id}")
                rows[case_id] = tier
    if not rows:
        raise ValueError("Right Action matrix contains no cases")
    return rows


def mounted_case_contracts():
    from .build_page_edit import FIXTURE
    from .plan_cards import FIXTURE as PLAN_CARDS

    clarification = json.loads(FIXTURE.with_name("clarification.json").read_bytes())
    discussion = json.loads(FIXTURE.with_name("discussion.json").read_bytes())
    page_edit = json.loads(FIXTURE.read_bytes())
    plan_cards = json.loads(PLAN_CARDS.read_bytes())
    return {
        **{case["id"]: ("clarification", case["surface"], {"primary"}) for case in clarification["cases"]},
        **{case["id"]: ("discussion", case["surface"], {"primary"}) for case in discussion["cases"]},
        page_edit["id"]: ("build_page_edit", page_edit["surface"], {"primary", "stale_target"}),
        plan_cards["id"]: ("plan_cards", plan_cards["surface"], {"primary"}),
    }


def coverage_report(path, *, case_id=None, tier=None, surface=None, expected_sha256=None):
    """Regrade pinned evidence and retain missing cases in the denominator."""
    from .workflow import action_report, read_pin

    path = Path(path).resolve()
    contents = path.read_bytes() if expected_sha256 is None else read_pin(
        {"path": path.name, "sha256": expected_sha256}, path.parent)
    cohort = json.loads(contents)
    if cohort.get("schema") != "dmb_right_action_coverage_v1":
        raise ValueError("Unknown Right Action coverage manifest")
    matrix = cohort["matrix"]
    matrix_bytes = read_pin(matrix, path.parent)
    if matrix_bytes != MATRIX.read_bytes():
        raise ValueError("Coverage manifest differs from the current canonical matrix")
    cases = matrix_cases(matrix_bytes)
    if case_id is not None and case_id not in cases:
        raise ValueError(f"Unknown Right Action case {case_id}")
    if tier is not None and tier not in TIERS:
        raise ValueError(f"Unknown Right Action tier {tier}")

    contracts = mounted_case_contracts()
    registrations = {}
    for registration in cohort["cases"]:
        case = registration["id"]
        owner_surface = registration["surface"]
        if case not in cases or case in registrations or not isinstance(owner_surface, str) or not owner_surface.strip():
            raise ValueError(f"Invalid or duplicate Right Action registration {case}")
        required = registration.get("required_variants", ["primary"])
        if (not isinstance(required, list) or not required
                or any(not isinstance(value, str) or not value for value in required)
                or len(required) != len(set(required))):
            raise ValueError(f"Invalid required variants for {case}")
        if case in contracts:
            _, expected_surface, expected_variants = contracts[case]
            if owner_surface != expected_surface or set(required) != expected_variants:
                raise ValueError(f"Registration differs from mounted case contract for {case}")
        registrations[case] = (owner_surface, required)

    observations = {}
    variants = set()
    for pin in cohort["assessments"]:
        assessment_path = path.parent / pin["path"]
        report = action_report(assessment_path, expected_sha256=pin["sha256"])
        if report["schema"] != "dmb_aw_assessment_report_v1":
            raise ValueError("Right Action coverage requires Buddy action assessments")
        for result in report["cases"]:
            case = result["id"]
            variant = result.get("variant", "primary")
            if (case not in registrations or variant not in registrations[case][1]
                    or (case, variant) in variants or result["status"] not in VERDICTS):
                raise ValueError(f"Unregistered, duplicate, or invalid Right Action verdict for {case}/{variant}")
            if case not in contracts or result["kind"] != contracts[case][0]:
                raise ValueError(f"Assessment kind differs from mounted case contract for {case}")
            variants.add((case, variant))
            observations.setdefault(case, []).append({"assessment": pin, **result, "variant": variant})

    rows = []
    for case, case_tier in cases.items():
        owner_surface, required = registrations.get(case, (None, []))
        if ((case_id is not None and case != case_id) or (tier is not None and case_tier != tier)
                or (surface is not None and owner_surface != surface)):
            continue
        evidence = observations.get(case, [])
        verdicts = {row["status"] for row in evidence}
        missing = [variant for variant in required if (case, variant) not in variants]
        if "fail" in verdicts:
            status = "fail"
        elif "unproven" in verdicts or (verdicts and missing):
            status = "unproven"
        elif verdicts:
            status = "pass"
        else:
            status = "registered_unrun" if owner_surface is not None else "unregistered"
        rows.append({"id": case, "tier": case_tier, "surface": owner_surface, "status": status,
                     "missing_variants": missing, "evidence": evidence})
    if not rows:
        raise ValueError("No Right Action cases match the selectors")

    counts = Counter(row["status"] for row in rows)
    return {
        "schema": "dmb_right_action_coverage_report_v1",
        "matrix": matrix,
        "selection": {"case": case_id, "tier": tier, "surface": surface},
        "denominators": {
            "matrix": len(cases),
            "selected": len(rows),
            "registered": sum(row["surface"] is not None for row in rows),
            "observed": sum(counts[status] for status in VERDICTS),
            "graded": counts["pass"] + counts["fail"],
        },
        "counts": dict(counts),
        "cases": rows,
    }
