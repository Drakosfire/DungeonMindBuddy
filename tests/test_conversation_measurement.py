import pytest
from evals.conversation_first.measurement import (
    LIMIT_NS,
    Interval,
    breakdown,
    positions,
    verify_coverage,
)


def test_full_positions():
    rows = [(k, str(i)) for i, k in enumerate(sorted(positions()))]
    assert len(rows) == 99
    assert sum(k.startswith("supplemental/") for k, _ in rows) == 59
    verify_coverage(rows)
    for bad in [
        rows[:-1],
        rows + rows[:1],
        rows[:-1] + rows[:1],
        rows[:-1] + [(rows[-1][0], rows[0][1])],
        rows[:-1] + [(rows[-1][0], " ")],
    ]:
        with pytest.raises(ValueError):
            verify_coverage(bad)


def test_union_across_arms_and_review():
    spans = [
        Interval("model", "a", 10, 40),
        Interval("reviewer", "b", 30, 60),
        Interval("model", "c", 15, 25),
        Interval("approval", "d", 65, 75),
    ]
    assert breakdown(5, 80, spans[::-1]) == dict(
        wall_ns=75,
        per_kind_ns=dict(model=30, reviewer=30, approval=10),
        excluded_ns=60,
        overhead_ns=15,
        under_minute=True,
    )


def test_threshold_is_strict():
    assert breakdown(0, LIMIT_NS - 1, [])["under_minute"]
    assert not breakdown(0, LIMIT_NS, [])["under_minute"]


@pytest.mark.parametrize(
    "row",
    [
        Interval("browser", "b", 1, 4),
        Interval("model", "a", 3, 4),
        Interval("reviewer", "", 1, 4),
        Interval("approval", "b", 4, 3),
        Interval("model", "b", 0, 3),
        Interval("model", "b", 2, 6),
        Interval("model", "b", True, 4),
        Interval("model", "b", 3, 3),
    ],
)
def test_invalid_span(row):
    with pytest.raises(ValueError):
        breakdown(1, 5, [Interval("model", "a", 1, 3), row])


def test_exact_contract():
    from evals.think_with_me import admission, supplemental_worlds

    groups, _ = supplemental_worlds.schedule("node")
    expected = [
        f"supplemental/{step['key']}" for group in groups.values() for step in group
    ]
    expected.extend(
        f"{arm}/{k}"
        for arm in ("control", "candidate")
        for group in admission.schedule()
        for k, _ in group
    )
    verify_coverage([(k, str(i)) for i, k in enumerate(expected)])


def test_clock_edges():
    spans = [Interval("model", "a", 10, 50), Interval("reviewer", "b", 30, 60)]
    assert breakdown(0, LIMIT_NS + 49, spans)["under_minute"]
    assert not breakdown(0, LIMIT_NS + 50, spans)["under_minute"]
    for start, end in [(-1, 2), (1, 1), (3, 2), (False, 2), (0, 2.0)]:
        with pytest.raises(ValueError, match="command clock"):
            breakdown(start, end, [])
