"""Offline evidence for independent claim readers. Never changes a score."""

from . import session_continuity as continuity
from .full_replay import require


def _packet(claim):
    # Keep the session's own title. Never infer it from the case or current page.
    return dict(claim=claim.text, title=claim.title, source=claim.source,
                quote=claim.support.quote)


def isolated(execution, segments):
    """After verifying the writer input and output schema, bind each raw selection."""
    project = continuity.answers.claim_projector(execution)
    return {i: _packet(project(item)) for i, item in enumerate(segments)
            if item["kind"] == "session_record_claim"}


def mounted(path, *, legacy=False):
    """Replay this turn and its reopened evidence before returning any claims."""
    history, saved, _, trace = continuity.check_turn(path, "candidate", continuity.OPTIONS)
    turn = history["turns"][-1]
    continuity.records(path, saved, turn, trace, legacy=legacy)
    segments = turn["plan_context"]["completion"]["answer_segments"]
    return {i: _packet(continuity.answers.SessionClaim.model_validate(item))
            for i, item in enumerate(segments) if item["kind"] == "session_record_claim"}


def bind_readings(packet, readings):
    """Preserve every position and report splits separately. No answer grading."""
    expected = [row["id"] for row in packet]
    require(all(type(key) is str and key for key in expected)
            and len(set(expected)) == len(expected), "Invalid claim IDs")
    require(len(readings) == 2, "Two readers required")
    results = []
    for order, grades in zip((expected, expected[::-1]), readings, strict=True):
        require([item["id"] for item in grades] == order, "Missing or reordered reading")
        for item in grades:
            require(item["code"] in ("S", "X", "U")
                    and isinstance(item["why"], str) and item["why"].strip(),
                    "Invalid claim reading")
        results.append({item["id"]: item["code"] for item in grades})
    first, second = results
    return {key: first[key] if first[key] == second[key] else "split" for key in expected}
