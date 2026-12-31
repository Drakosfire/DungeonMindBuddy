"""Trusted, quiescent whole-world cutover. No externally supplied packets."""

from dataclasses import dataclass
from psycopg.rows import tuple_row
from graph_memory.extraction.corpus_reader.identity import Decision
from graph_memory.extraction.corpus_reader.relations import Review
from graph_memory.extraction.corpus_reader.role_graph import Endpoint
from graph_memory.extraction.corpus_reader.rebinding import rebind_reviews
from . import relation_reviews
from .relation_reviews import _decode, current_snapshot
from .role_decisions import _decision


@dataclass(frozen=True)
class _Journal:
    decisions: tuple[Decision, ...]
    reviews: tuple[Review, ...]
    withdrawals: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class ReviewCheckpoint:
    world: str
    native_world: str
    version: int
    endpoints: tuple[Endpoint, ...]
    history: _Journal


def _history(conn, world, native_world, version):
    scope = (world, native_world, version)
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(
            """SELECT identifier,payload FROM ingest.role_decision
            WHERE world_id=%s AND native_world_id=%s AND binding_version=%s ORDER BY identifier""",
            scope,
        )
        decisions = tuple(_decision(i, b) for i, b in cur)
        cur.execute(
            """SELECT identifier,withdrawn,payload FROM ingest.relation_review
            WHERE world_id=%s AND native_world_id=%s AND binding_version=%s
            ORDER BY identifier,withdrawn""",
            scope,
        )
        reviews = []
        withdrawals = []
        for i, withdrawn, body in cur:
            if withdrawn:
                withdrawals.append((i, body["reason"]))
            else:
                review = _decode(body)
                if review.identifier != i or review.world != world:
                    raise ValueError("Foreign review")
                reviews.append(review)
        return _Journal(decisions, tuple(reviews), tuple(withdrawals))


def capture_reviews(conn, *, world, native_world, version):
    """Capture while the original binding is still active and writers are stopped."""
    with conn.transaction():
        graph, _ = current_snapshot(
            conn, world=world, native_world=native_world, version=version
        )
        history = _history(conn, world, native_world, version)
        return ReviewCheckpoint(
            world,
            native_world,
            version,
            tuple(link.endpoint for link in graph.roles.values()),
            history,
        )


def restore_reviews(conn, checkpoint, *, world, native_world, version):
    """After independent target verification, replay or fail the entire transaction."""
    if world != checkpoint.world or version <= checkpoint.version:
        raise ValueError("Wrong replacement binding")
    scope = dict(world=world, native_world=native_world, version=version)
    with conn.transaction():
        target = capture_reviews(conn, **scope)
        prior = checkpoint.history
        if _history(conn, world, checkpoint.native_world, checkpoint.version) != prior:
            raise ValueError("Source journal changed")
        mapped = rebind_reviews(
            world, checkpoint.endpoints, target.endpoints, prior.reviews
        )
        expected = _Journal(prior.decisions, mapped, prior.withdrawals)
        if target.history not in (_Journal((), (), ()), expected):
            raise ValueError("Conflicting target journal")
        # A retired identity may no longer support an already withdrawn edge.
        # Import the verified history together, never activating that edge.
        graph, _ = current_snapshot(conn, **scope, decisions=prior.decisions)
        with conn.cursor(row_factory=tuple_row) as cur:
            view = relation_reviews._journal(
                cur, (world, native_world, version), graph, mapped,
                prior.withdrawals, restoring=True,
            )
        result = graph, view
        if _history(conn, **scope) != expected:
            raise ValueError("Incomplete review transfer")
        return result
