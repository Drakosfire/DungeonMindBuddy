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


def test_connections_reads_committed_binding_while_a_rebind_is_uncommitted(application_state_dsn, monkeypatch):
    from apps.live_control_server.services.native_graph_paths import _roles

    seed(application_state_dsn)
    binding = {"managed_world_id": "fixture", "native_world_id": "native", "binding_version": 1}
    original = _roles(binding)
    monkeypatch.setenv("PGOPTIONS", "-c lock_timeout=500ms")

    with psycopg.connect(application_state_dsn) as writer:
        writer.execute("UPDATE workspace.world_native_binding SET binding_version=2 WHERE world_id='fixture'")
        assert _roles(binding) == original
        with psycopg.connect(application_state_dsn) as reviewer:
            with pytest.raises(psycopg.errors.LockNotAvailable):
                current_snapshot(reviewer, world="fixture", native_world="native", version=1)

    with pytest.raises(ValueError, match="Stale world binding"):
        _roles(binding)
    assert _roles({**binding, "binding_version": 2}) == original
