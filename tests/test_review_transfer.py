from dataclasses import replace
import psycopg
import pytest

from application_state.ingest import relation_reviews as journal
from application_state.ingest.role_decisions import replay
from application_state.ingest.review_transfer import capture_reviews, restore_reviews
from graph_memory.extraction.corpus_reader.identity import Decision, Occurrence, RoleKey
from graph_memory.extraction.corpus_reader.role_graph import Endpoint, project
from graph_memory.extraction.corpus_reader.relations import Proof, Review
from tests.test_role_decisions import seed


def test_atomic_review_transfer(application_state_dsn, monkeypatch):
    seed(application_state_dsn)
    role = Occurrence(
        RoleKey("book", "1", "actor", 0), "fixture", None, "revision", "Fin"
    )
    group = replace(role, key=replace(role.key, role="target"), surface="Guild")
    decision = Decision("fin", role, "person", "review")
    prior = dict(world="fixture", native_world="native", version=1)
    target = dict(world="fixture", native_world="replacement", version=3)

    # Supply verified receipts directly. Use the real journal, binding locks and transactions.
    def graph(conn, additions=(), **scope):
        key = str(scope["version"])
        e = Endpoint("claim" + key, "role" + key, role, ("ref" + key,))
        return project(
            [e, replace(e, role_object="group"+key, occurrence=group)],
            replay(conn, current=(role, group), endpoints=(e,), additions=additions, **scope),
        )

    monkeypatch.setattr(journal, "current_graph", graph)
    review = Review(
        "review",
        "fixture",
        None,
        "claim1",
        "episode_context",
        "scene",
        "verified",
        Proof("claim1", "revision", ("ref1",)),
    )
    with psycopg.connect(application_state_dsn) as conn:
        journal.current_snapshot(
            conn,
            **prior,
            decisions=[decision, Decision("guild", group, "guild", "review")],
            reviews=[review, replace(review, identifier="old", relation="member_of", source="person", target="guild")],
        )
        journal.current_snapshot(conn, **prior, withdrawals=[("old", "corrected")])
        stale = capture_reviews(conn, **prior)
        journal.current_snapshot(
            conn,
            **prior,
            decisions=[Decision("rename", role, "Fin", "correction", ("fin",))],
        )
        packet = capture_reviews(conn, **prior)
        conn.execute("""UPDATE workspace.world_native_binding SET native_world_id='replacement',
            binding_version=3 WHERE world_id='fixture'""")
    with psycopg.connect(application_state_dsn) as conn:
        with pytest.raises(ValueError, match="Source journal changed"):
            restore_reviews(conn, stale, **target)
        empty = capture_reviews(conn, **target)
        original = journal._journal

        def fail(cur, binding, graph, reviews, withdrawals, **options):
            result = original(cur, binding, graph, reviews, withdrawals, **options)
            if withdrawals:
                raise RuntimeError("interrupted after writes")
            return result

        with monkeypatch.context() as patch:
            patch.setattr(journal, "_journal", fail)
            with pytest.raises(RuntimeError, match="interrupted"):
                restore_reviews(conn, packet, **target)
        assert capture_reviews(conn, **target) == empty
        approved = restore_reviews(conn, packet, **target)
        assert approved[0].roles["role3"].assignment.anchor == "Fin"
        assert approved[1].held == {"old": "withdrawn"}
        assert approved[1].by_claim["claim3"][0].witness.evidence == ("ref3",)
    with psycopg.connect(application_state_dsn) as conn:
        assert restore_reviews(conn, packet, **target) == approved
        journal.current_snapshot(
            conn, **target, withdrawals=[("review", "later correction")]
        )
        with pytest.raises(ValueError, match="Conflicting target"):
            restore_reviews(conn, packet, **target)
        assert not journal.current_snapshot(conn, **target)[1].by_claim
