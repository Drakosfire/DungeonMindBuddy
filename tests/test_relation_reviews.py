from dataclasses import replace
import pytest
import psycopg
from application_state.ingest.relation_reviews import current_snapshot
from graph_memory.extraction.corpus_reader.relations import Proof, Review
from tests.test_role_decisions import seed


def test_reject_missing_evidence_and_foreign_binding(application_state_dsn):
    seed(application_state_dsn)
    r = Review(
        "a",
        "fixture",
        None,
        "claim",
        "table_context",
        "table",
        "review",
        Proof("claim", "hash", ("p",)),
    )

    def run(**changes):
        with psycopg.connect(application_state_dsn) as conn:
            return current_snapshot(
                conn,
                world="fixture",
                native_world="native",
                version=changes.pop("version", 1),
                **changes,
            )

    with pytest.raises(ValueError, match="Unsupported"):
        run(reviews=[r])
    with pytest.raises(ValueError, match="Foreign"):
        run(reviews=[replace(r, world="other")])
    with pytest.raises(ValueError, match="Stale"):
        run(version=2)
    with pytest.raises(ValueError, match="Invalid withdrawal"):
        run(withdrawals=[("a", "remove")])
    assert not run()[1].held
