"""Internal trusted whole-world review journal. Callers authorize scope and evidence."""

from dataclasses import asdict
from psycopg.rows import tuple_row
from psycopg.types.json import Jsonb
from graph_memory.extraction.corpus_reader.relations import (
    Proof,
    Review,
    project_relations,
)
from .role_decisions import require_active_binding
from .role_publication import current_graph, graph_at_binding


def _proof(p):
    return Proof(p["claim"], p["fingerprint"], tuple(p["evidence"]))


def _decode(body):
    return Review(
        **{
            **body,
            "witness": _proof(body["witness"]),
            "external": tuple(_proof(p) for p in body["external"]),
        }
    )


def current_snapshot(
    conn, *, world, native_world, version, decisions=(), reviews=(), withdrawals=()
):
    """Read roles and reviewed relationships together. No untrusted request payloads."""
    binding = world, native_world, version
    with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(
            """SELECT 1 FROM workspace.world_native_binding
            WHERE world_id=%s AND native_world_id=%s AND binding_version=%s
            AND status='active' FOR UPDATE""",
            binding,
        )
        if cur.fetchone() is None:
            raise ValueError("Stale world binding")
        graph = current_graph(
            conn,
            world=world,
            native_world=native_world,
            version=version,
            additions=decisions,
        )
        return graph, _journal(cur, binding, graph, reviews, withdrawals)


def read_current_snapshot(conn, *, world, native_world, version, role_cache=None):
    """Read current roles and relationships inside a read-only repeatable snapshot."""
    binding = world, native_world, version
    with conn.cursor(row_factory=tuple_row) as cur:
        require_active_binding(cur, binding)
        graph = (
            graph_at_binding(cur, binding) if role_cache is None
            else role_cache.read(conn, binding)
        )
        return graph, _journal(cur, binding, graph, (), ())


def _journal(cur, binding, graph, reviews, withdrawals, *, restoring=False):
    """Check reviews within the binding snapshot. Additions require its write lock."""
    cur.execute(
        """SELECT identifier,withdrawn,payload FROM ingest.relation_review
        WHERE world_id=%s AND native_world_id=%s AND binding_version=%s""",
        binding,
    )
    history = {}
    removed = {}
    for key, withdrawn, body in cur:
        if withdrawn:
            removed[key] = body["reason"]
        else:
            row = _decode(body)
            if row.identifier != key or row.world != binding[0]:
                raise ValueError("Foreign stored review")
            history[key] = row
    pending = []
    fresh = set()
    for row in reviews:
        if row.world != binding[0]:
            raise ValueError("Foreign review")
        key = row.identifier
        if key not in history:
            pending.append((*binding, key, False, Jsonb(asdict(row))))
            fresh.add(key)
        if history.setdefault(key, row) != row:
            raise ValueError("Review identifier reused")
    for key, reason in withdrawals:
        if key not in history or (key in fresh and not restoring) or not reason.strip():
            raise ValueError("Invalid withdrawal")
        if key not in removed:
            pending.append((*binding, key, True, Jsonb({"reason": reason})))
        if removed.setdefault(key, reason) != reason:
            raise ValueError("Withdrawal reason changed")
    result = project_relations(graph, history.values(), removed)
    if (fresh - removed.keys()).intersection(result.held):
        raise ValueError("Unsupported relationship")
    if pending:
        cur.executemany(
            """INSERT INTO ingest.relation_review
            (world_id,native_world_id,binding_version,identifier,withdrawn,payload)
            VALUES (%s,%s,%s,%s,%s,%s)""",
            pending,
        )
    return result
