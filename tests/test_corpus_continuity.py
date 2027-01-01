import pytest

from graph_memory.extraction.corpus_reader.continuity import (
    Passage,
    Support,
    candidate_evidence,
    continuity,
)
from graph_memory.extraction.corpus_reader.identity import (
    Decision,
    Occurrence,
    RoleKey,
    resolve,
)
from graph_memory.extraction.corpus_reader.role_graph import Endpoint, project


def build(
    *,
    campaign="c",
    numbers=(1, 2, 3),
    name="Rowan",
    text="Rowan left.",
    changes=(),
    reverse=False,
    missing=None,
):
    docs = ["one", "two", "three"]
    passages = {d: Passage(d, text) for d in docs if d != missing}
    recaps = dict(zip(docs, [(campaign, n) for n in numbers])) if campaign else {}
    edges = []
    for doc, refs in zip(docs, [("one",), ("one", "two"), ("two", "three")]):
        key = RoleKey(doc, "a", "actor" if campaign else "about", 0)
        o = Occurrence(key, "world", campaign, "fp", name)
        edges.append(Endpoint(doc, "role-" + doc, o, refs))
    decisions = [Decision("first", edges[0].occurrence, "person", "manual")]
    for i, (index, anchor, parents) in enumerate(changes):
        decisions.append(
            Decision(str(i), edges[index].occurrence, anchor, "review", parents)
        )
    if reverse:
        edges.reverse()
        decisions.reverse()
    graph = project(
        edges, resolve([e.occurrence for e in edges], decisions), recaps=recaps
    )
    before = dict(graph.roles)
    result = continuity(graph, passages, recaps)
    refs = candidate_evidence(graph, set(graph.roles))
    selected = {r: passages[r] for r in refs if r in passages}
    assert result == continuity(graph, selected, recaps)
    if result and not changes:
        assert refs == {"one", "two"}
        for hidden in ("role-one", "role-two"):
            assert not candidate_evidence(graph, set(graph.roles) - {hidden})
    assert dict(graph.roles) == before
    return result


@pytest.mark.parametrize("campaign", ["c", None])
def test_shared_reviewed_passage_only(campaign):
    result = build(campaign=campaign)
    assert list(result) == ["role-two"]
    assert result["role-two"].identity == ("world", campaign, "person")
    assert result["role-two"].support == (Support("role-one", "one"),)
    assert result == build(campaign=campaign, reverse=True)


@pytest.mark.parametrize(
    "kwargs",
    [
        dict(numbers=(32, 31, 33)),
        dict(numbers=(31, 31, 32)),
        dict(text="Rowanwood"),
        dict(name="party", text="party"),
        dict(missing="one"),
        dict(missing="two"),
        dict(changes=[(0, None, ("first",))]),
        dict(changes=[(0, "someone", ())]),
        dict(changes=[(2, "someone", ())]),
        dict(changes=[(1, None, ())]),
    ],
)
def test_no_unsafe_continuity(kwargs):
    assert not build(**kwargs)


def test_shared_spelling_and_an_unrelated_reference_do_not_suffice():
    source = Occurrence(
        RoleKey("one", "a", "about", 0), "world", None, "v1", "Stone Bridge"
    )
    target = Occurrence(
        RoleKey("two", "b", "about", 0), "world", None, "v2", "Stone Bridge"
    )
    other = Occurrence(
        RoleKey("three", "c", "about", 0), "world", None, "v3", "Stone Bridge"
    )
    decisions = [Decision("review", source, "town", "manual")]
    passages = {
        "shared": Passage("one", "Stone Bridge was founded here."),
        "other": Passage("one", "Stone Bridge was founded here."),
        "new": Passage("two", "Stone Bridge"),
        "third": Passage("three", "Stone Bridge"),
    }
    edges = [
        Endpoint("a", "source", source, ("shared",)),
        Endpoint("b", "target", target, ("other", "new")),
        Endpoint("c", "third", other, ("new", "third")),
    ]
    graph = project(edges, resolve([e.occurrence for e in edges], decisions))
    assert not continuity(graph, passages, {})
    assert not continuity(
        graph, {**passages, "other": Passage("two", "Stone Bridge")}, {}
    )
