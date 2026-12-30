import pytest
from worldkeeper.application import contracts as wk

from apps.live_control_server.integrations.worldkeeper.corpus_topology import (
    BoundClaim,
    document_intent,
)
from graph_memory.extraction.corpus_reader.admission import Finding
from tests.test_corpus_claims import _recap
from tests.test_corpus_reader import statement


def compile_doc(*claims, session=2, revision="rev"):
    return document_intent(
        "world",
        "reader",
        claims,
        document="doc",
        revision=revision,
        campaign="voyage",
        session=session,
        audience_schema=True,
    )


def payload(meta):
    return wk.thaw_json(meta.domain_metadata[0].payload)


def test_distinct_occurrences_even_for_equal_names():
    c = BoundClaim(
        _recap(actor="Ash", target="Ash", standing="reported"), {"2.3": "ev"}
    )
    ops = compile_doc(c).operations
    claim = ops[0]
    assert payload(claim.facts[1].metadata)["record"] == c.finding.record
    edges = [o for o in ops if isinstance(o, wk.CreateRelationship)]
    roles = {payload(e.metadata)["role"]: e.target for e in edges}
    assert roles["actor"] != roles["target"]
    for e in edges:
        assert e.source == wk.ResultOf(claim.client_op_id)
        assert e.metadata.scope == claim.facts[0].metadata.scope
        assert e.metadata.evidence_ref_ids == ("ev",)
        assert e.metadata.claim_mode == "dungeonbuddy.claim:fact"
    assert (
        compile_doc(c, revision="next").operations[0].client_op_id != claim.client_op_id
    )
    with pytest.raises(ValueError):
        compile_doc(c, c)


def test_proposal_is_directed_and_local_even_for_forward_references():
    def ref(name, targets):
        record = statement(name, links=list(targets))
        return BoundClaim(Finding(name, record, ("W2.1",), (), targets), {"W2.1": "ev"})

    a, b = ref("A1", ("A2",)), ref("A2", ())
    intent = compile_doc(a, b, session=None)
    assert intent == compile_doc(b, a, session=None)
    claims = {
        payload(o.facts[1].metadata)["local_id"]: wk.ResultOf(o.client_op_id)
        for o in intent.operations
        if isinstance(o, wk.CreateObject) and len(o.facts) > 1
    }
    (edge,) = [
        o
        for o in intent.operations
        if isinstance(o, wk.CreateRelationship)
        and payload(o.metadata)["kind"] == "proposal"
    ]
    assert (edge.source, edge.target) == (claims["A1"], claims["A2"])
    with pytest.raises(ValueError):
        compile_doc(a, session=None)


def test_native_snapshot_preserves_directed_roles_after_commit():
    from apps.live_control_server.integrations.worldkeeper import (
        registry_standing_consumer,
    )
    from tests import test_governed_native_source_publication_adoption as fixture

    case = fixture.setup()
    runtime = registry_standing_consumer.runtime(
        case.repo,
        case.domain,
        case.profile,
        now=fixture.NOW,
        operation_id="change:roles",
    )
    ev = case.root.bindings[0].evidence_ref_id
    record = _recap(actor="Elm", target="Holly", reporter="Sol", audience="Iris")
    intent = document_intent(
        case.space,
        "reader",
        (BoundClaim(record, {"2.3": ev}),),
        document="doc",
        revision="rev",
        campaign="voyage",
        session=2,
        audience_schema=False,
    )
    receipt = runtime.commit_prepared_change(
        runtime.prepare_change(intent), confirmed_by="editor"
    )
    stored = case.repo.get_revision(case.space, receipt.child_revision_id)
    graph = fixture.decode_native_graph_payload(stored.graph_payload)
    (summary,) = [a for a in graph.assertions if a.predicate == "dnd5e:summary"]
    names = {
        a.subject_entity_id: a.value.value
        for a in graph.assertions
        if a.predicate == "dnd5e:name"
    }
    roles = {}
    for a in graph.assertions:
        if a.predicate == "dnd5e:associated_with":
            assert a.subject_entity_id == summary.subject_entity_id
            assert a.metadata.evidence_ref_ids == [ev]
            assert a.metadata.scope == summary.metadata.scope
            assert a.value.kind == "entity_ref"
            role = a.metadata.domain_metadata[0].payload["role"]
            assert role not in roles
            roles[role] = names[a.value.entity_id]
    assert roles == {
        "actor": "Elm",
        "target": "Holly",
        "reporter": "Sol",
        "audience": "Iris",
    }
