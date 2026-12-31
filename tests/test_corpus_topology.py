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


def test_cross_batch_cycle_reopens_exact_receipts_after_restart():
    from dataclasses import asdict
    from apps.live_control_server.integrations.worldkeeper import (
        registry_standing_consumer,
    )
    from apps.live_control_server.integrations.worldkeeper.corpus_topology import (
        batch_intent,
        plan_batches,
    )
    from tests import test_governed_native_source_publication_adoption as fixture

    case = fixture.setup()
    ev = case.root.bindings[0].evidence_ref_id

    def ref(a, b, line):
        return Finding(a, statement(a, evidence=[line], links=[b]), (line,), (), (b,))

    claims = (ref("A1", "A2", "W2.1"), ref("A2", "A1", "W2.2"))
    batches = plan_batches(claims, 1, legacy=True)
    assert batches == plan_batches(claims[::-1], 1, legacy=True)
    assert len(batches) == 4
    receipts = []

    def compile_batch(batch, revision="rev"):
        return batch_intent(
            case.space,
            "reader",
            batch,
            document="doc",
            revision=revision,
            campaign=None,
            session=None,
            audience_schema=False,
            evidence={a: ev for a in batch.aliases},
            receipts=tuple(wk.CommittedObjectResult(**r) for r in receipts),
        )

    with pytest.raises(ValueError, match="receipt"):
        compile_batch(batches[-1])
    for batch in batches:
        runtime = registry_standing_consumer.runtime(
            case.repo,
            case.domain,
            case.profile,
            now=fixture.NOW,
            operation_id=batch.key,
        )
        if batch.proposals_only:
            with pytest.raises(ValueError, match="receipt"):
                compile_batch(batch, "wrong-revision")
        intent = compile_batch(batch)
        result = runtime.commit_prepared_change(
            runtime.prepare_change(intent), confirmed_by="editor"
        )
        receipts.extend(map(asdict, result.object_results))
    stored = case.repo.get_revision(case.space, result.child_revision_id)
    graph = fixture.decode_native_graph_payload(stored.graph_payload)
    names = {
        a.subject_entity_id: a.metadata.domain_metadata[0].payload["local_id"]
        for a in graph.assertions
        if a.predicate == "dnd5e:summary"
    }
    pairs = [
        (names[a.subject_entity_id], names[a.value.entity_id])
        for a in graph.assertions
        if a.predicate == "dnd5e:associated_with"
        and a.metadata.domain_metadata[0].payload["kind"] == "proposal"
    ]
    assert sorted(pairs) == [("A1", "A2"), ("A2", "A1")]


def test_oversize_and_duplicate_proposals_do_not_drop_valid_claims():
    from apps.live_control_server.integrations.worldkeeper.corpus_topology import (
        publication_batches,
    )

    def ref(name, evidence, links):
        record = statement(name, evidence=evidence, links=links)
        return Finding(name, record, tuple(evidence), (), tuple(links))

    source = ref("A1", ["W1.1"], ["A2", "A3", "A3"])
    large = ref("A2", ["W1.1", "W1.2"], ["A1"])
    other = ref("A3", ["W1.1"], [])
    (batch,), held = publication_batches((source, large, other), 1)
    assert [(f.local_id, f.related) for f in batch.findings] == [
        ("A1", ("A3",)),
        ("A3", ()),
    ]
    assert batch.findings[0].record["links"] == ["A2", "A3", "A3"]
    assert [(h.local_id, h.reason, h.link_index) for h in held] == [
        ("A1", "unavailable_endpoint", 0),
        ("A1", "duplicate_proposal", 2),
        ("A2", "evidence_limit", None),
        ("A2", "unavailable_endpoint", 0),
    ]


def test_placeholder_entities_keep_original_record_and_role_index():
    record = statement("A1", entities=[" ? ", "unknown", "NONE", "Fin"])
    claim = BoundClaim(Finding("A1", record, ("W2.1",), (), ()), {"W2.1": "ev"})
    ops = compile_doc(claim, session=None).operations
    assert payload(ops[0].facts[1].metadata)["record"] == record
    (edge,) = [op for op in ops if isinstance(op, wk.CreateRelationship)]
    assert payload(edge.metadata)["index"] == 3


def test_historical_role_requires_both_source_revisions():
    from types import SimpleNamespace
    from application_state.ingest.role_publication import endpoints
    from apps.live_control_server.integrations.worldkeeper.corpus_topology import (
        role_manifest,
    )

    active = SimpleNamespace(
        document="doc", campaign="voyage", revision="2", digest="new"
    )
    earlier = SimpleNamespace(
        document="prior", campaign="voyage", revision="1", digest="old"
    )
    finding = _recap(
        kind="link", actor="Fin", target="token", standing="reported", past=["1.1"]
    )
    change = compile_doc(
        BoundClaim(finding, {"2.3": "current", "1.1": "history"}), revision="2"
    )
    data = SimpleNamespace(
        active=active,
        passages={
            "2.3": SimpleNamespace(source=active, start=0, end=9),
            "1.1": SimpleNamespace(source=earlier, start=0, end=7),
        },
    )
    manifest = role_manifest(change, data)
    receipts = [
        dict(client_op_id=op.client_op_id, durable_object_id=str(i))
        for i, op in enumerate(change.operations)
        if isinstance(op, wk.CreateObject)
    ]
    pins = {"doc": ["2", "new"], "prior": ["1", "old"]}

    def read(pages, rows=receipts):
        return tuple(endpoints("world", "doc", "voyage", manifest, rows, pages))

    assert read(pins)
    assert all(set(e.evidence) == {"current", "history"} for e in read(pins))
    assert not read({"doc": pins["doc"]})
    assert not read({**pins, "prior": ["2", "old"]})
    assert not read({**pins, "prior": ["1", "changed"]})
    with pytest.raises(ValueError, match="object receipts"):
        read(pins, receipts[:-1])


@pytest.mark.parametrize("legacy", [False, True])
@pytest.mark.parametrize("limit", [2, 4])
def test_proposal_support_is_specific_to_each_pair(limit, legacy):
    from apps.live_control_server.integrations.worldkeeper.corpus_topology import (
        batch_intent,
        publication_batches,
    )

    def ref(i, targets=()):
        name, line = f"A{i}", f"W2.{i}"
        record = statement(name, evidence=[line], links=list(targets))
        return Finding(name, record, (line,), (), targets)

    claims = (ref(1, ("A3", "A4")), ref(2), ref(3, ("A1",)), ref(4))
    batches, held = publication_batches(claims, limit, legacy=legacy)
    assert not held
    assert len(set(b.key for b in batches)) == len(batches)
    assert batches == publication_batches(claims[::-1], limit, legacy=legacy)[0]
    receipts = []
    names = {}
    edges = {}
    for b in batches:
        assert len(b.aliases) <= limit
        intent = batch_intent(
            "space",
            "reader",
            b,
            document="doc",
            revision="1",
            campaign=None,
            session=None,
            audience_schema=True,
            evidence={a: "ev-" + a for a in b.aliases},
            receipts=tuple(receipts),
        )
        for op in intent.operations:
            if isinstance(op, wk.CreateObject) and len(op.facts) > 1:
                key = op.client_op_id
                label = payload(op.facts[1].metadata)["local_id"]
                names[wk.ResultOf(key)] = label
                names[wk.DurableObjectRef(key)] = label
                receipts.append(wk.CommittedObjectResult(key, key))
                assert op.facts[1].metadata.evidence_ref_ids == ("ev-W2." + label[1:],)
            elif (
                isinstance(op, wk.CreateRelationship)
                and payload(op.metadata)["kind"] == "proposal"
            ):
                pair = names[op.source], names[op.target]
                assert pair not in edges
                edges[pair] = op.metadata.evidence_ref_ids
    assert set(edges) == {("A1", "A3"), ("A1", "A4"), ("A3", "A1")}
    for pair, refs in edges.items():
        expected = pair[:1] if legacy else pair
        assert refs == tuple(sorted("ev-W2." + n[1:] for n in expected))


def test_joint_limit_holds_only_the_edge():
    from apps.live_control_server.integrations.worldkeeper.corpus_topology import (
        publication_batches,
    )

    a = Finding("A1", statement("A1", links=["A2"]), ("W2.1",), (), ("A2",))
    b = Finding("A2", statement("A2"), ("W2.2",), ())
    batches, held = publication_batches((a, b), 1)
    assert [f.local_id for batch in batches for f in batch.findings] == ["A1", "A2"]
    assert [(h.target, h.reason, h.link_index) for h in held] == [
        ("A2", "proposal_evidence_limit", 0)
    ]
    assert batches[0].findings[0].record["links"] == ["A2"]
