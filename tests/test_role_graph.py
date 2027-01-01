from dataclasses import replace
import pytest
from graph_memory.extraction.corpus_reader.identity import (
    Decision,
    Occurrence,
    RoleKey,
    resolve,
)
from graph_memory.extraction.corpus_reader.role_graph import Endpoint, project


def test_both_directions_and_withdrawal():
    a = Occurrence(
        RoleKey("one", "1", "target", 0), "world", "campaign", "proof", "Wolf"
    )
    b = replace(a, key=RoleKey("two", "2", "actor", 0))
    edges = (
        Endpoint("claim1", "role1", a, ("p",)),
        Endpoint("claim2", "role2", b, ("q",)),
    )
    ds = (Decision("1", a, "wolf", "review"), Decision("2", b, "wolf", "review"))
    assignments = resolve((a, b), ds)
    g = project(edges, assignments[::-1])
    identity = g.claims["claim1"][0].assignment.identity
    assert g.identities[identity] == (g.roles["role1"], g.roles["role2"])
    undo = Decision("3", a, None, "withdraw", ("1",))
    after = project(edges, resolve((a, b), (*ds, undo)))
    assert after.identities[identity] == (g.roles["role2"],)
    assert after.claims["claim1"][0].endpoint == edges[0]
    for change in (
        dict(role_object="role2"),
        dict(claim="claim2"),
        dict(evidence=()),
        dict(occurrence=replace(a, fingerprint="changed")),
        dict(role_object="claim1"),
    ):
        with pytest.raises(ValueError):
            project((replace(edges[0], **change), edges[1]), assignments)


def test_component_decisions_keep_group_and_individuals_separate():
    from graph_memory.extraction.corpus_reader.role_graph import parts, reviewable

    o = Occurrence(
        RoleKey("one", "17", "actor", 0), "world", "campaign", "proof", "Sára and Frank"
    )
    e = Endpoint("claim", "pair", o, ("source",))
    a, b = parts(o)
    assert (a.key.start, a.key.end, b.key.start, b.key.end) == (0, 4, 9, 14)
    current = tuple(reviewable([e]))
    decisions = (
        Decision("group", o, "twins", "review"),
        Decision("a", a, "Sara", "review"),
        Decision("b", b, "Frank", "review"),
    )

    def graph(ds):
        return project([e], resolve(current, ds))

    assert not graph(()).components
    assert not graph(()).identities
    g = graph(decisions)
    assert len(g.roles) == len(g.claims) == 1
    assert g.roles["pair"].assignment.anchor == "twins"
    assert [link.assignment.anchor for link in g.components["pair"]] == [
        "Sara",
        "Frank",
    ]
    assert all(link.endpoint == e for links in g.identities.values() for link in links)
    revoked = graph((*decisions, Decision("withdraw", a, None, "correct", ("a",))))
    assert {k[2] for k in revoked.identities} == {"twins", "Frank"}
    bad = replace(a, key=replace(a.key, start=1, end=5))
    with pytest.raises(ValueError, match="Incomplete"):
        project([e], resolve((o, bad), (Decision("bad", bad, "Sara", "review"),)))


def test_mentions_are_exact_evidence_never_participants():
    o = Occurrence(RoleKey("doc", "1", "actor", 0), "w", "c", "proof", "Frank and Sara")
    e = Endpoint("claim", "role", o, ("ref",), "Franklin reported Sara.")
    m = replace(
        o, key=replace(o.key, role="mention:text", start=18, end=22), surface="Sara"
    )

    def graph(occ, *ds):
        return project([e], resolve((o, occ), ds))

    a = Decision("one", m, "Sara", "text")
    b = Decision("two", m, "other", "text")
    assert graph(m, a).mentioned_by and not graph(m, a).identities
    assert not graph(m, a, b).mentioned_by
    for bad in [
        replace(m, fingerprint="stale"),
        replace(m, campaign="elsewhere"),
        replace(m, key=replace(m.key, start=0, end=5), surface="Frank"),
    ]:
        with pytest.raises(ValueError, match="Unverified mention"):
            graph(bad, replace(a, occurrence=bad))


def test_type_and_instance_can_share_a_phrase_without_merging():
    o = Occurrence(RoleKey("doc", "1", "actor", 0), "w", "c", "proof", "Thrin")
    e = Endpoint("claim", "role", o, ("citation",), "Witness Seed")
    token = replace(o, key=replace(o.key, role="mention:text", end=12), surface=e.text)
    kind = replace(token, key=replace(token.key, role="mention:type"))
    ds = (
        Decision("type", kind, "Witness Seed", "category"),
        Decision("token", token, "Thrin seed", "identified object"),
        Decision("repeat", token, "Thrin seed", "same object"),
    )
    g = project([e], resolve((o, token, kind), ds))
    assert not g.identities and len(g.mentions[e.claim]) == 2
    assert {k[2] for k in g.mentioned_by} == {"Thrin seed", "Witness Seed"}
    assert (
        len(g.mentioned_by["w", "c", "Thrin seed"][0].assignment.active_decisions) == 2
    )


def test_world_reference_needs_both_live_reviews_and_cannot_bridge_campaigns():
    w = Occurrence(RoleKey("book", "1", "about", 0), "world", None, "public", "Bubbles")
    a = replace(w, campaign="one", fingerprint="goat")
    b = replace(w, campaign="two", fingerprint="booth")
    endpoints = [
        Endpoint("claim" + o.fingerprint, "role" + o.fingerprint, o, ("source",))
        for o in (w, a, b)
    ]

    def view(*ds):
        return project(endpoints, resolve((a, b, w), ds))

    public = Decision("pub", w, "Bubbles", "gazetteer")
    first = Decision("a", a, "Bubbles", "farm")
    second = Decision("b", b, "Bubbles", "market")
    common = ("world", None, "Bubbles")
    local = ("world", "one", "Bubbles")

    def claims(g, key=common, campaign="one"):
        return {link.endpoint.claim for link in g.related_roles(key, campaign=campaign)}

    assert claims(view(public, first, second)) == {"claimpublic"}
    review = Decision("review", a, "Bubbles", "verified goat", ("a",), "pub")
    g = view(public, first, second, review)
    assert claims(g) == claims(g, local) == {"claimpublic", "claimgoat"}
    assert claims(g, campaign=None) == claims(g, campaign="two") == {"claimpublic"}
    assert not claims(g, local, "two")
    assert claims(
        view(
            public,
            first,
            second,
            review,
            Decision("undo", a, "Bubbles", "unlink", ("review",)),
        )
    ) == {"claimpublic"}
    assert claims(
        view(
            public,
            first,
            second,
            review,
            Decision("gone", w, None, "withdraw", ("pub",)),
        ),
        local,
    ) == {"claimgoat"}
    assert claims(
        view(public, first, second, review, replace(first, identifier="fork"))
    ) == {"claimpublic"}
    for ref in ("b", "missing"):
        with pytest.raises(ValueError, match="World reference"):
            view(public, first, second, replace(review, world_decision=ref))


def test_contextual_subject_does_not_become_actor_or_mention():
    o = Occurrence(
        RoleKey("doc", "33", "actor", 0), "w", "c", "rev", "agreement with Glowkindle"
    )
    e = Endpoint("claim", "role", o, ("now", "earlier"))
    span = replace(
        o,
        key=replace(o.key, role="subject:actor", start=15, end=25),
        surface="Glowkindle",
    )
    d = Decision("review", span, "Glowkindle", "storage counterparty")
    g = project([e], resolve((o, span), (d,)))
    assert not g.identities and not g.mentions and not g.components
    assert g.roles["role"].assignment.anchor is None
    assert g.subjects_by_identity["w", "c", "Glowkindle"] == g.subjects["claim"]
    assert g.subjects["claim"][0].evidence == e.evidence
    stale = replace(span, surface="Glowkinder")
    with pytest.raises(ValueError):
        project([e], resolve((o, stale), (replace(d, occurrence=stale),)))


def test_shared_spelling_preserves_distinct_people_and_evidence():
    rows = [
        Occurrence(RoleKey(str(i), "1", "about", 0), "w", scope, "proof", name)
        for i, (scope, name) in enumerate(
            [("c", "Mayor"), ("c", "Mayor"), (None, "Mayor"), ("d", "Mayor"),
             ("c", "mayor"), ("c", "Mayor and Wolf")]
        )
    ]
    edges = tuple(
        Endpoint(f"claim{i}", f"role{i}", row, (f"ref{i}",))
        for i, row in enumerate(rows)
    )
    decisions = [Decision(str(i), row, str(i), "review") for i, row in enumerate(rows[:2])]
    graph = project(reversed(edges), resolve(rows, decisions))
    assert graph.surfaces["w", "c", "Mayor"] == edges[:2]
    assert len(graph.identities) == 2
    assert all(len(values) == 1 for values in graph.identities.values())
    assert not graph.mentioned_by
    assert project(edges, resolve(rows, ())).surfaces == graph.surfaces
    assert project(edges[1:], resolve(rows[1:], ())).surfaces["w", "c", "Mayor"] == edges[1:2]


def test_occurrence_world_review_preserves_local_peers_without_extending_authority():
    w = Occurrence(RoleKey("book", "1", "about", 0), "world", None, "w", "Fin")
    a = replace(w, campaign="one", fingerprint="a", surface="Sheriff")
    b = replace(a, key=replace(a.key, document="later"), fingerprint="b")
    os = (w, a, b)
    es = [
        Endpoint("c" + o.fingerprint, "r" + o.fingerprint, o, ("source",)) for o in os
    ]
    pub = Decision("pub", w, "Fin", "seed")
    local = Decision("a", a, "office", "town")
    peer = Decision("b", b, "office", "town")
    review = Decision("link", a, "office", "named episode", ("a",), "pub", "Fin")

    def view(*extra, link=review, current=os):
        return project(
            [e for e in es if e.occurrence in current],
            resolve(current, (link, pub, peer, local, *extra)),
        )

    g = view()
    assert g.world_role_pairs(campaign="one") == ((g.roles["ra"], g.roles["rw"]),)
    assert not g.world_role_pairs(campaign="two")
    assert not g.world_role_pairs(campaign=None)
    for identity, links in g.identities.items():
        assert g.related_roles(identity, campaign="one") == links
    assert len(g.identities["world", "one", "office"]) == 2
    for h in (
        view(current=(a, b)),
        view(current=(w, b)),
        view(Decision("undo", a, "office", "unlink", ("link",))),
        view(Decision("withdraw", w, None, "withdraw", ("pub",))),
        view(replace(local, identifier="fork")),
    ):
        assert not h.world_role_pairs(campaign="one")
    for invalid in (
        replace(review, world_anchor=None),
        replace(review, world_anchor="other"),
        replace(review, world_decision=None),
    ):
        with pytest.raises(ValueError, match="World reference"):
            view(link=invalid)


def test_same_anchor_occurrence_review_does_not_expand_either_group():
    w = Occurrence(RoleKey("book", "1", "about", 0), "world", None, "w", "Fin")
    peer = replace(w, key=replace(w.key, local_id="2"), fingerprint="other")
    a = replace(w, campaign="one", fingerprint="a")
    b = replace(peer, campaign="one", fingerprint="b")
    rows = (w, peer, a, b)
    endpoints = [
        Endpoint("c" + o.fingerprint, "r" + o.fingerprint, o, ("source",))
        for o in rows
    ]
    decisions = [
        Decision("pub", w, "Fin", "seed"),
        Decision("other", peer, "Fin", "book"),
        Decision("a", a, "Fin", "named episode", (), "pub", "Fin"),
        Decision("b", b, "Fin", "later"),
    ]
    g = project(endpoints, resolve(rows, decisions))
    assert g.world_role_pairs(campaign="one") == ((g.roles["ra"], g.roles["rw"]),)
    for identity, links in g.identities.items():
        assert len(links) == 2
        assert g.related_roles(identity, campaign="one") == links


def test_inherited_facet_is_bound_to_one_current_published_role():
    from application_state.ingest.reviewed_facets import active_types

    scope = ("world", "native", 5)
    a = Occurrence(RoleKey("one", "1", "actor", 0), "world", "c", "fp", "Ari")
    b = replace(a, key=RoleKey("two", "2", "actor", 0))
    ends = [Endpoint("c1", "r1", a, ("p",)), Endpoint("c2", "r2", b, ("q",))]
    ds = [Decision("a", a, "ari", "review"), Decision("b", b, "ari", "review")]
    graph = project(ends, resolve([a, b], ds))
    receipt = dict(scope=[*scope, "one", 7], facets=[["r1", "a", "character"]])
    rows = [("one", 7, receipt, [{"durable_object_id": "r1"}])]
    assert active_types(scope, graph, rows * 2) == {"r1": "character"}
    assert not active_types(("world", "native", 6), graph, rows)
    assert not active_types(scope, graph, [("one", 7, receipt, [])])
    for anchor in (None, "someone-else", "ari"):
        updated = Decision("new", a, anchor, "changed", ("a",))
        revised = project(ends, resolve([a, b], [*ds, updated]))
        assert not active_types(scope, revised, rows)
    assert not active_types(scope, graph, [("two", 7, receipt, rows[0][-1])])
    assert not active_types(scope, graph, [("one", 8, receipt, rows[0][-1])])
    conflict = dict(receipt, facets=[["r1", "a", "place"]])
    with pytest.raises(ValueError, match="Conflicting"):
        active_types(scope, graph, rows + [("one", 7, conflict, rows[0][-1])])
