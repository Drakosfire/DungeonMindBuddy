from dataclasses import replace
import pytest

from apps.live_control_server.services.corpus_scope import scoped_batches
from application_state.ingest.role_publication import endpoints
from graph_memory.extraction.corpus_reader.reader import Source, Passage, Result
from graph_memory.extraction.corpus_reader.admission import Admission, Finding


def test_narrow_only_supported_claim_and_keep_raw_proposals():
    page = Source("world", None, "page", "1", "hash", 3, False, "Fin")
    prior = replace(page, document="prior", ordinal=2)
    a = Finding("A", {"proposition": "Fin", "links": ["B"]}, ("W3.1",), (), ("B",))
    b = Finding(
        "B", {"proposition": "Ship", "links": ["A"]}, ("W3.1",), ("W2.1",), ("A",)
    )
    result = Result(
        page,
        {"W3.1": Passage(page, 0, 3, "Fin"), "W2.1": Passage(prior, 0, 3, "Fin")},
        Admission((a, b), ()),
        (),
    )
    jobs, holds = scoped_batches(result, {"page": "world", "prior": "voyage"}, 64)
    assert [r.active.campaign for _, r in jobs] == [None, "voyage"]
    assert [h.reason for h in holds] == ["different_scope"] * 2
    assert all(not batch.findings[0].related for batch, _ in jobs)
    assert jobs[0][0].findings[0].record["links"] == ["B"]
    assert jobs[1][1].passages["W3.1"].source.campaign == "voyage"
    assert page.campaign is None
    with pytest.raises(ValueError, match="Incompatible"):
        scoped_batches(result, {"page": "other", "prior": "voyage"}, 64)


def test_scope_rechecked_from_current_storage_owners():
    pins = {"page": ["1", "hash"], "prior": ["1", "hash"]}
    manifest = dict(
        document="page",
        campaign="voyage",
        claims={
            "c": dict(
                local="B", pins=pins, fingerprint="hash", evidence=["now", "before"]
            )
        },
        roles=[dict(claim="c", locator="r", role="about", index=0, surface="Fin")],
    )
    receipts = [dict(client_op_id=k, durable_object_id=k) for k in ("c", "r")]

    def run(owner):
        return tuple(
            endpoints(
                "world",
                "page",
                None,
                manifest,
                receipts,
                pins,
                {"page": "world", "prior": owner},
            )
        )

    assert run("voyage")[0].occurrence.campaign == "voyage"
    for foreign in ("world", "other"):
        with pytest.raises(ValueError, match="pinned evidence"):
            run(foreign)
