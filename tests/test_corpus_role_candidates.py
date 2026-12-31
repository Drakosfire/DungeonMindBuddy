import pytest

from graph_memory.extraction.corpus_reader.identity import (
    Decision,
    Occurrence,
    RoleKey,
    resolve,
)
from graph_memory.extraction.corpus_reader.role_graph import Endpoint, project


def endpoint(n, evidence, name="Rowan", campaign="voyage"):
    o = Occurrence(
        RoleKey(str(n), "1", "actor", 0), "world", campaign, "fingerprint", name
    )
    return Endpoint(f"claim{n}", f"role{n}", o, evidence)


def build(*, target=None, reviews=(), sessions=(1, 2, 3), reverse=False):
    edges = [
        endpoint(1, ("a",)),
        endpoint(2, ("b",)),
        target or endpoint(3, ("a", "c")),
    ]
    recaps = {
        e.occurrence.key.document: ("voyage", n)
        for e, n in zip(edges, sessions, strict=True)
    }
    decisions = [
        Decision(str(n), edges[n - 1].occurrence, "person", "review") for n in (1, 2)
    ]
    for n, anchor, parents in reviews:
        decisions.append(
            Decision(
                str(len(decisions) + 1),
                edges[n - 1].occurrence,
                anchor,
                "review",
                parents,
            )
        )
    if reverse:
        edges.reverse()
        decisions.reverse()
    return project(
        edges, resolve([e.occurrence for e in edges], decisions), recaps=recaps
    )


def test_proposal_is_reversible_and_never_an_identity():
    graph = build()
    assert graph.review_candidates == build(reverse=True).review_candidates
    candidate = graph.review_candidates["role3"]
    assert candidate.anchor == "person"
    assert candidate.supporting_roles == ("role1", "role2")
    assert candidate.cited_roles == ("role1",)
    assert graph.roles["role3"].assignment.identity is None
    assert len(graph.identities["world", "voyage", "person"]) == 2
    assert not build(reviews=[(3, "other", ())]).review_candidates
    assert not build(reviews=[(3, None, ())]).review_candidates
    assert not build(reviews=[(1, None, ("1",))]).review_candidates
    assert not build(reviews=[(2, "other", ())]).review_candidates
    assert not build(reviews=[(2, "other", ("2",))]).review_candidates


@pytest.mark.parametrize("sessions", [(1, 1, 3), (1, 3, 3), (4, 2, 3), (1, None, 3)])
def test_only_two_distinct_prior_sessions(sessions):
    assert not build(sessions=sessions).review_candidates


@pytest.mark.parametrize(
    "target",
    [
        endpoint(3, ("a",)),
        endpoint(3, ("c", "d")),
        endpoint(3, ("a", "c"), "Rowan II"),
        endpoint(3, ("a", "c"), campaign="other"),
    ],
)
def test_no_suggestion_without_new_and_shared_evidence_in_scope(target):
    assert not build(target=target).review_candidates


def test_no_chaining_or_same_session_conflict():
    edges = [endpoint(i, (str(i),)) for i in (1, 2)]
    edges += [
        endpoint(3, ("1", "3")),
        endpoint(4, ("1", "3", "4")),
        endpoint(5, ("5",)),
    ]
    recaps = {
        e.occurrence.key.document: ("voyage", i)
        for e, i in zip(edges, [1, 2, 3, 4, 4], strict=True)
    }
    decisions = [
        Decision(str(i), edges[i - 1].occurrence, "person", "review") for i in (1, 2)
    ]

    def snapshot():
        return project(
            edges, resolve([e.occurrence for e in edges], decisions), recaps=recaps
        )

    assert snapshot().review_candidates["role4"].cited_roles == ("role1",)
    decisions.append(Decision("5", edges[-1].occurrence, "other", "review"))
    assert set(snapshot().review_candidates) == {"role3"}
