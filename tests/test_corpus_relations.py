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


def test_location_review_is_bound_to_both_documents_and_scoped_mentions():
    from graph_memory.extraction.corpus_reader.rebinding import rebind_reviews

    a = Occurrence(RoleKey("first", "1", "actor", 0), "w", "c", "v1", "guide")
    b = Occurrence(RoleKey("next", "2", "actor", 0), "w", "c", "v2", "visitor")

    def snapshot(second=b, omit=None):
        edges = (
            Endpoint("x", "one", a, ("p",), "School"),
            Endpoint("y", "two", second, ("q",), "Harbor"),
        )
        mentions = [
            replace(o, key=replace(o.key, role="mention:text", end=6), surface=e.text)
            for o, e in zip((a, second), edges)
        ]
        decisions = [
            Decision(str(i), m, m.surface, "verified mention")
            for i, m in enumerate(mentions)
            if i != omit
        ]
        assignments = resolve(
            (a, second, *(d.occurrence for d in decisions)), decisions
        )
        return edges, assignments, project(edges, assignments)

    edges, assignments, graph = snapshot()
    r = Review(
        "loc",
        "w",
        "c",
        "School",
        "located_in",
        "Harbor",
        "reviewed source",
        Proof("x", "v1", ("p",)),
        (Proof("y", "v2", ("q",)),),
    )
    assert not project_relations(graph, []).incoming
    result = project_relations(graph, [r, r])
    assert result.incoming["w", "c", "entity", "Harbor"] == (r,)
    assert result.outgoing["w", "c", "entity", "School"] == (r,)
    assert result.by_claim["x"] == result.by_claim["y"] == (r,)
    assert not graph.identities
    assert not project_relations(graph, [r], ["loc"]).outgoing
    for invalid in (
        snapshot(omit=0)[2],
        snapshot(omit=1)[2],
        snapshot(replace(b, campaign="other"))[2],
        snapshot(replace(b, key=replace(b.key, document="first")))[2],
    ):
        assert not project_relations(invalid, [r]).incoming
    for stale in (
        replace(r, witness=replace(r.witness, fingerprint="changed")),
        replace(r, external=(replace(r.external[0], evidence=("other",)),)),
    ):
        assert not project_relations(graph, [stale]).incoming
    reversed_edge = replace(r, source=r.target, target=r.source)
    assert not project_relations(graph, [reversed_edge]).outgoing
    with pytest.raises(ValueError, match="external witness"):
        project_relations(
            graph, [replace(r, external=(*r.external, Proof("z", "v3", ("r",))))]
        )
    with pytest.raises(ValueError, match="external witness"):
        project_relations(graph, [replace(r, external=())])
    new = tuple(
        replace(e, claim=e.claim + "2", role_object=e.role_object + "2") for e in edges
    )
    (moved,) = rebind_reviews("w", edges, new, [r])
    rebuilt = project_relations(project(new, assignments), [moved])
    assert rebuilt.by_claim["x2"] == rebuilt.by_claim["y2"] == (moved,)


def test_reviewed_title_uses_only_visible_exact_labels_and_disappears_on_withdrawal():
    from graph_memory.extraction.corpus_reader.paths import reviewed_labels

    text = "The guide became the Warden."
    actor = Occurrence(RoleKey("d", "1", "actor", 0), "w", "c", "fp", "Witness")
    edge = Endpoint("claim", "role", actor, ("p",), text)
    person, title = (
        replace(
            actor,
            key=replace(
                actor.key,
                role="mention:text",
                start=text.index(part),
                end=text.index(part) + len(part),
            ),
            surface=part,
        )
        for part in ("The guide", "the Warden")
    )
    ds = (
        Decision("a", person, "private-id", "private notes"),
        Decision("b", title, "internal", "review"),
    )
    g = project([edge], resolve((actor, person, title), ds))
    review = Review(
        "r",
        "w",
        "c",
        "private-id",
        "later_title",
        "internal",
        "private reason",
        Proof("claim", "fp", ("p",)),
    )

    def show(display, removed=()):
        current = project_relations(g, [review], removed)
        return reviewed_labels(
            g,
            "claim",
            dict(text=display),
            [("role", "actor", 0)],
            current.by_claim.get("claim", ()),
        )

    assert show(text) == [("The guide", "later_title", "the Warden")]
    assert show(text, ["r"]) == []
    assert show("A traveler became the Warden.") == []
    assert show("A dream about the Warden.") == []
    assert not g.identities
