"""Offline full-suite accounting. The caller verifies evidence before projection."""

from dataclasses import dataclass
from collections import Counter
from typing import Literal

LIMIT_NS = 60_000_000_000


def positions() -> frozenset[str]:
    """Independent inventory. Keys are logical positions, never utterances."""
    paired = {
        f"{arm}/{track}{i:02}"
        for arm in ("control", "candidate")
        for track in "AB"
        for i in range(1, 11)
    }
    pages = (
        "Home",
        "Build",
        "Adventure Prep",
        "Adventure Run",
        "Graph",
        "Players",
        "Combat Tracker",
        "Ingest",
        "Statblock",
    )
    recalls = {f"cold:{page}/cold" for page in pages}
    recalls.update(
        f"{group}/R{i:02}"
        for group in ("cross", *(f"arc:{p}" for p in pages))
        for i in range(1, 5)
    )
    recalls.update(f"{name}/cold" for name in ("missing", "ambiguous", "inaccessible"))
    other = {f"memory/T{i:02}" for i in range(1, 5)} | {
        "bridge:A/I01",
        "bridge:A/I02",
        "bridge:B/I03",
    }
    return frozenset(paired | {"supplemental/" + k for k in recalls | other})


def verify_coverage(sends: list[tuple[str, str]]) -> None:
    """After joining original requests to saved outcomes, reject omissions and retries."""
    if Counter(k for k, _ in sends) != Counter(positions()):
        raise ValueError("Expected one original Send per full-suite position")
    clients = {client for _, client in sends}
    if len(clients) != len(sends) or any(
        not isinstance(c, str) or not c.strip() for c in clients
    ):
        raise ValueError("Missing or reused client identity")


@dataclass(frozen=True)
class Interval:
    kind: Literal["model", "reviewer", "approval"]
    evidence_id: str
    start_ns: int
    end_ns: int


def _union(intervals: list[Interval]) -> int:
    elapsed = last = 0
    for row in sorted(intervals, key=lambda i: i.start_ns):
        elapsed += max(0, row.end_ns - max(last, row.start_ns))
        last = max(last, row.end_ns)
    return elapsed


def breakdown(start_ns: int, end_ns: int, intervals: list[Interval]) -> dict:
    """All values use the same host monotonic clock, including subprocess spans."""
    if not (type(start_ns) is type(end_ns) is int and 0 <= start_ns < end_ns):
        raise ValueError("Invalid command clock")
    kinds = ("model", "reviewer", "approval")
    seen = set()
    for row in intervals:
        if (
            row.kind not in kinds
            or not isinstance(row.evidence_id, str)
            or not row.evidence_id.strip()
            or row.evidence_id in seen
            or type(row.start_ns) is not int
            or type(row.end_ns) is not int
            or not start_ns <= row.start_ns < row.end_ns <= end_ns
        ):
            raise ValueError("Invalid exclusion")
        seen.add(row.evidence_id)
    excluded = _union(intervals)
    wall = end_ns - start_ns
    return dict(
        wall_ns=wall,
        per_kind_ns={k: _union([i for i in intervals if i.kind == k]) for k in kinds},
        excluded_ns=excluded,
        overhead_ns=wall - excluded,
        under_minute=wall - excluded < LIMIT_NS,
    )
