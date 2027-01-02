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


@pytest.mark.parametrize("craft", [False, True])
def test_native_snapshot_preserves_directed_roles_after_commit(craft):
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
    extra = (
        dict(
            predicate="crafts",
            modality="completed",
            standing="reported",
            uncertainty="?",
        )
        if craft
        else {}
    )
    target = "brass amulet" if craft else "Holly"
    record = _recap(
        actor="Elm", target=target, reporter="Sol", audience="Iris", **extra
    )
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
    from graph_memory.extraction.corpus_reader.identity import (
        Occurrence,
        RoleKey,
        resolve,
    )
    from graph_memory.extraction.corpus_reader.role_graph import Endpoint, project
    from graph_memory.extraction.corpus_reader.paths import admitted_index, paths

    endpoints = []
    for a in graph.assertions:
        if a.predicate != "dnd5e:associated_with":
            continue
        role = a.metadata.domain_metadata[0].payload["role"]
        o = Occurrence(
            RoleKey("doc", record.local_id, role, 0),
            case.space,
            "voyage",
            "fp",
            roles[role],
        )
        endpoints.append(
            Endpoint(summary.subject_entity_id, a.value.entity_id, o, (ev,))
        )
    role_graph = project(endpoints, resolve([e.occurrence for e in endpoints], []))
    result = paths(role_graph, graph.assertions, world=case.space)
    [claim] = result["claims"]
    labels = {}
    assert admitted_index(graph.assertions, labels=labels) == admitted_index(graph.assertions)
    assert labels[claim["id"]] == {" ".join(summary.value.value.split())}
    for rid, role, _ in claim["roles"]:
        assert labels[rid] == {roles[role]}
    assert claim["predicate"] == record.record["predicate"]
    assert claim["standing"] == record.record["standing"]
    assert claim["modality"] == record.record["modality"]
    assert {r for _, r, _ in claim["roles"]} == roles.keys()
    if craft:
        ids = {role: rid for rid, role, _ in claim["roles"]}
        assert claim["semantic"]["edges"] == [(ids["actor"], "crafts", ids["target"])]
        assert claim["semantic"]["facets"] == [(ids["target"], "item")]
    assert claim["mode"] == summary.metadata.claim_mode
    assert claim["basis"] == summary.metadata.epistemic_basis
    assert result == paths(role_graph, reversed(graph.assertions), world=case.space)
    # An identity shared with a hidden role must never reveal its existence.
    from graph_memory.extraction.corpus_reader.identity import Decision

    reviewed = [
        Decision(str(i), e.occurrence, "private-label", "alias")
        for i, e in enumerate(endpoints)
        if e.occurrence.key.role in {"actor", "target"}
    ]
    reviewed_graph = project(
        endpoints, resolve([e.occurrence for e in endpoints], reviewed)
    )
    joined = paths(reviewed_graph, graph.assertions, world=case.space)
    assert joined["groups"] == [
        sorted(rid for rid, role, _ in claim["roles"] if role in {"actor", "target"})
    ]
    assert "private-label" not in repr(joined)
    assert joined["claims"][0]["semantic"]["rule"] == "review_boundary"
    actor = next(rid for rid, role, _ in claim["roles"] if role == "actor")
    assert not paths(
        reviewed_graph,
        [a for a in graph.assertions if a.subject_entity_id != actor],
        world=case.space,
    )["groups"]
    assert not paths(role_graph, graph.assertions, world="other")["claims"]
    for withheld in graph.assertions:
        subset = [a for a in graph.assertions if a != withheld]
        shown = paths(role_graph, subset, world=case.space)["claims"]
        if withheld == summary:
            assert not shown
        elif withheld.predicate == "dnd5e:associated_with" or (
            withheld.predicate == "dnd5e:name"
            and withheld.subject_entity_id != summary.subject_entity_id
        ):
            assert len(shown[0]["roles"]) == 3
            if not {"actor", "target"} <= {role for _, role, _ in shown[0]["roles"]}:
                assert not shown[0]["semantic"]["edges"]
                assert not shown[0]["semantic"]["facets"]

    assert roles == {
        "actor": "Elm",
        "target": target,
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


def _repair_example():
    from dataclasses import replace
    from graph_memory.extraction.corpus_reader import reader, admission
    from tests.test_corpus_reader import page

    active = replace(
        page(2, "Fin may be a ghost.\nFin knows Ash.", False), campaign=None
    )
    past = replace(page(1, "Fin first met Ash here.", False), campaign=None)
    edited = replace(
        page(1, "Fin retracted the account.", False), campaign=None, revision="edited"
    )
    assert reader.reference_window(active, [past]) == (active, [past])
    assert reader.reference_window(active, [edited]) == (active, [edited])
    a = Finding("A1", statement("A1", links=["A2"]), ("W2.1",), (), ("A2",))
    b = Finding(
        "A2",
        statement(
            "A2",
            links=["A1"],
            entities=["Ash"],
            evidence=["W2.2"],
            proposition="Fin knows Ash.",
        ),
        ("W2.2",),
        (),
        ("A1",),
    )
    old = replace(
        b,
        earlier=("W1.1",),
        record=b.record
        | dict(evidence=["W2.2", "W1.1"], proposition="Fin met Ash here."),
    )
    after = reader.Result(
        active,
        reader._lines(active) | reader._lines(edited),
        admission.Admission((a, b), ()),
        (),
    )
    before = replace(
        after,
        passages=after.passages | reader._lines(past),
        admission=admission.Admission((a, old), ()),
    )
    return before, after


def test_repair_native_equivalence():
    from apps.live_control_server.integrations.worldkeeper import (
        corpus_topology as topo,
        registry_standing_consumer,
        corpus_repair,
    )
    from tests import test_governed_native_source_publication_adoption as fixture

    before, after = _repair_example()
    src = after.active
    a, b = after.admission.findings

    def materialize(repair):
        case = fixture.setup()
        ev = case.root.bindings[0].evidence_ref_id
        receipts = []

        def write(jobs):
            for batch in jobs:
                runtime = registry_standing_consumer.runtime(
                    case.repo,
                    case.domain,
                    case.profile,
                    now=fixture.NOW,
                    operation_id=batch.key,
                )
                intent = topo.batch_intent(
                    case.space,
                    "reader",
                    batch,
                    document=src.document,
                    revision=src.revision,
                    campaign=None,
                    session=None,
                    audience_schema=False,
                    evidence={k: ev for k in batch.aliases},
                    receipts=tuple(receipts),
                )
                result = runtime.commit_prepared_change(
                    runtime.prepare_change(intent), confirmed_by="editor"
                )
                receipts.extend(result.object_results)
            stored = case.repo.get_revision(case.space, result.child_revision_id)
            return fixture.decode_native_graph_payload(stored.graph_payload)

        if repair:
            # Seed the post-withdrawal state. Only the local claim survives.
            write([topo.Batch("seed", (a,), frozenset({"A2"}))])
            root = topo._key(case.space, None, src.document, src.revision)
            (keep,) = (r for r in receipts if r.client_op_id == topo._key(root, "A1"))
            gone = wk.CommittedObjectResult(topo._key(root, "A2"), "withdrawn")
            plan = corpus_repair.repair_batches(
                before,
                after,
                space=case.space,
                receipts=(gone, keep),
                retired={"withdrawn"},
                limit=4,
            )
            assert plan.retained == (keep,)
            receipts[:] = plan.retained
            graph = write(plan.batches)
        else:
            graph = write(topo.publication_batches((a, b), 4)[0])
        names = {
            f.subject_entity_id: payload(f.metadata)["local_id"]
            for f in graph.assertions
            if f.predicate == "dnd5e:summary"
        }
        assert sorted(names.values()) == ["A1", "A2"]
        if repair:
            assert names[keep.durable_object_id] == "A1"
        for f in graph.assertions:
            if (
                f.predicate == "dnd5e:associated_with"
                and payload(f.metadata)["kind"] == "role"
            ):
                m = payload(f.metadata)
                names[f.value.entity_id] = (
                    names[f.subject_entity_id],
                    m["role"],
                    m["index"],
                )
        assert len(names) == 4
        facts = []
        for f in graph.assertions:
            if f.subject_entity_id in names:
                assert tuple(f.metadata.evidence_ref_ids) == (ev,)
                value = (
                    names[f.value.entity_id]
                    if hasattr(f.value, "entity_id")
                    else f.value
                )
                facts.append(
                    (
                        names[f.subject_entity_id],
                        f.predicate,
                        value,
                        payload(f.metadata) if f.metadata.domain_metadata else {},
                    )
                )
        assert sorted(
            (s, v) for s, _, v, m in facts if m.get("kind") == "proposal"
        ) == [("A1", "A2"), ("A2", "A1")]
        return sorted(facts, key=repr)

    assert materialize(True) == materialize(False)


def test_repair_guards_and_endpoint_evidence():
    from dataclasses import replace
    from apps.live_control_server.integrations.worldkeeper import (
        corpus_topology as topo,
        corpus_repair,
    )

    before, after = _repair_example()
    src = after.active
    root = topo._key("space", None, src.document, src.revision)
    keep, gone = (wk.CommittedObjectResult(topo._key(root, i), i) for i in ("A1", "A2"))

    def plan(result=after, receipts=(keep, gone), retired=("A2",)):
        return corpus_repair.repair_batches(
            before, result, space="space", receipts=receipts, retired=retired, limit=4
        )

    for invalid in (
        (keep,),
        (keep, gone, gone),
        (keep, replace(gone, durable_object_id="A1")),
    ):
        with pytest.raises(ValueError, match="exact prior"):
            plan(receipts=invalid)
    with pytest.raises(ValueError, match="historical"):
        plan(retired=("A1",))
    with pytest.raises(ValueError, match="historical"):
        plan(before)
    with pytest.raises(ValueError, match="historical"):
        plan(replace(after, passages=before.passages))
    from graph_memory.extraction.corpus_reader import reader

    shifted, _ = reader.reference_window(src, [])
    with pytest.raises(ValueError, match="same active"):
        plan(replace(after, active=shifted))
    with pytest.raises(ValueError, match="same active"):
        plan(replace(after, active=replace(src, revision="different")))
    a, b = after.admission.findings

    def changed(*items):
        return replace(after, admission=replace(after.admission, findings=items))

    assert plan() == plan(changed(b, a))
    for delta in (dict(entities=["Fin's father"]), dict(proposition="Fin is a ghost.")):
        with pytest.raises(ValueError, match="Surviving"):
            plan(changed(replace(a, record=a.record | delta), b))
    with pytest.raises(ValueError, match="Surviving"):
        plan(changed())
    with pytest.raises(ValueError, match="publication holds"):
        plan(changed(replace(a, record=a.record | dict(links=["A2", "A2"])), b))
    _, *edges = plan().batches
    assert len(edges) == 2
    for batch in edges:
        intent = topo.batch_intent(
            "space",
            "reader",
            batch,
            document=src.document,
            revision=src.revision,
            campaign=None,
            session=None,
            audience_schema=False,
            evidence={"W2.1": "ev1", "W2.2": "ev2"},
            receipts=(keep, replace(gone, durable_object_id="replacement")),
        )
        (edge,) = intent.operations
        assert set(edge.metadata.evidence_ref_ids) == {"ev1", "ev2"}
