from dataclasses import replace
import pytest
from graph_memory.extraction.corpus_reader.identity import (
    Occurrence,
    RoleKey,
    Decision,
    resolve,
)
from graph_memory.extraction.corpus_reader.role_graph import Endpoint, project
from graph_memory.extraction.corpus_reader.relations import (
    Proof,
    Review,
    project_relations,
)


def test_parts_review_and_withdrawal():
    a = Occurrence(RoleKey("d", "1", "actor", 0), "w", "c", "one", "halves")
    b = Occurrence(RoleKey("e", "2", "target", 0), "w", "c", "two", "creature")
    edges = (Endpoint("x", "a", a, ("p",)), Endpoint("y", "b", b, ("q",)))
    ds = (Decision("1", a, "parts", "review"), Decision("2", b, "whole", "review"))
    g = project(edges, resolve((a, b), ds))
    r = Review(
        "r",
        "w",
        "c",
        "parts",
        "parts_of",
        "whole",
        "review",
        Proof("x", "one", ("p",)),
        (Proof("y", "two", ("q",)),),
    )
    w = replace(r, identifier="a", source="x", relation="whole_of_actor")
    for external in ((r.witness,), r.external * 2):
        with pytest.raises(ValueError, match="Duplicate relationship witness"):
            project_relations(g, [replace(r, external=external)])
    current = project_relations(g, [w, r])
    assert current == project_relations(g, [r, w, r])
    assert current.outgoing["w", "c", "entity", "parts"] == (r,)
    assert current.incoming["w", "c", "entity", "whole"] == (r, w)
    assert current.by_claim["y"] == (r, w)
    assert not project_relations(g, [w, r], ["r"]).incoming
    assert not project_relations(g, [replace(r, campaign="other")]).outgoing
    assert not project_relations(g, [replace(r, external=())]).outgoing
    assert not project_relations(
        g, [replace(r, witness=Proof("x", "one", ("bad",)))]
    ).outgoing
    undo = Decision("3", b, None, "withdraw", ("2",))
    assert not project_relations(
        project(edges, resolve((a, b), (*ds, undo))), [r, w]
    ).incoming
    with pytest.raises(ValueError, match="reused"):
        project_relations(g, [r, replace(r, target="other")])
    context = replace(w, relation="table_context", external=())
    assert project_relations(g, [context]).incoming["w", "c", "context", "whole"] == (
        context,
    )
