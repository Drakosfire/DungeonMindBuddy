"""No private data, wall-clock timing assertions or external services in CI."""
import json
from types import SimpleNamespace as NS

import pytest

from apps.live_control_server.services import native_graph_reads as graph
from apps.live_control_server.services import record_graph_discovery as records
from scripts.elderwyld_graph_guard import BASELINE, evaluate


def test_thresholds_and_ordered_evidence():
    base = json.loads(BASELINE.read_text())
    rows = [dict(ms=350, proof=x) for x in base["proofs"] * 3]
    assert evaluate(rows, base)["passed"]
    for bad in (rows[:-1], rows[::-1], [dict(rows[0], proof="unknown"), *rows[1:]]):
        with pytest.raises(ValueError):
            evaluate(bad, base)
    assert not evaluate(rows, dict(base, median_ms=300))["passed"]
    assert not evaluate([dict(x, ms=401) for x in rows], base)["passed"]
    rows[0]["ms"] = rows[1]["ms"] = 630
    assert not evaluate(rows, base)["passed"]
    assert not evaluate(rows, dict(base, p95_ms=540))["passed"]
    rows[1]["ms"] = float("nan")
    with pytest.raises(ValueError):
        evaluate(rows, base)


def test_record_query_preserves_batch_cache_and_exact_digest(monkeypatch):
    """Drive the ordinary query up to the catalog, substituting Core IO only."""
    head = NS(space_id="w", revision_id="r", source_epoch=1,
              domain_contract_ref="d", semantic_profile_ref="p")
    discovery = records.RecordDiscovery(
        NS(repo=NS(record_database=object()), allowed=lambda: True, _sources=None), head)
    bound = NS(managed_world_id="w", native_world_id="w", binding_version=1)
    access = NS(source_view=NS(epoch=1))
    monkeypatch.setattr(records, "discovery", lambda *args, **kwargs: discovery)
    monkeypatch.setattr(records.RecordDiscovery, "source_access", lambda self: access)
    monkeypatch.setattr(graph, "_query_descriptors", lambda *args: dict(domain_ref="d", profile_ref="p"))
    monkeypatch.setattr(graph, "descriptor_reference", lambda ref, kind: ref)
    monkeypatch.setattr(graph, "NativePlanQueryAuthorityV1", NS)
    caches, batches, encoded = [], [], []
    keys = ("B", "A", "C")

    def search(db, *, fact_cache, **kw):
        caches.append(fact_cache)
        return NS(identity=head, completeness=NS(status="complete"), result_digest="hash",
                  hits=[NS(entity=NS(entity_id=k)) for k in keys])

    def claims(db, *, entity_ids, fact_cache, **kw):
        caches.append(fact_cache)
        batches.append(entity_ids)
        return tuple(NS(found=True, assertions=(), completeness=NS(status="complete"),
                        identity=NS(space_id="w", revision_id="r", entity_id=k)) for k in entity_ids)

    class Checked(Exception):
        pass

    claim = NS(assertion_id="shared")

    real_catalog = graph._entity_catalog

    def catalog(ids, pin, *, prefetch_entities, assertion_digest, **kw):
        real_catalog(ids, pin, prefetch_entities=prefetch_entities, assertion_digest=assertion_digest, **kw)
        assertion_digest(claim)
        assertion_digest(claim)
        raise Checked

    monkeypatch.setattr(records, "read_record_search_if_active", search)
    monkeypatch.setattr(records, "read_record_entity_claims_if_active", claims)
    monkeypatch.setattr(graph, "_wire_assertion_bytes", lambda x: encoded.append(x) or b"verified")
    monkeypatch.setattr(graph, "_entity_catalog", catalog)
    for _ in range(2):
        with pytest.raises(Checked):
            graph.prepare_query("w", "test", NS(role="gm"), revision_id="r",
                                repository=object(), resolve_binding=lambda _: bound)
    assert batches == [keys, keys]
    assert len(caches) == 4 and all(c is caches[0] and c is not None for c in caches)
    assert encoded == [claim]


def test_same_hits_with_partial_search_are_rejected(monkeypatch):
    from scripts import elderwyld_graph_guard as guard

    result = NS(hits=(NS(entity=NS(entity_id="A")),), completeness=NS(status="partial"))
    reader = NS(head=NS(space_id="w", revision_id="r"), search_entities=lambda q: result)
    monkeypatch.setattr(guard, "reader", lambda *args: reader)
    with pytest.raises(ValueError, match="Incomplete Graph search"):
        guard.read(None, {}, "test")
