"""Internal whole-World replay. Call only with authorized input and current proofs.

The binding fence is not an access check. Callers supply a trusted review
history, never arbitrary client JSON. Supersession never overwrites a row.
"""

from dataclasses import asdict
from psycopg.rows import tuple_row
from psycopg.types.json import Jsonb
from graph_memory.extraction.corpus_reader.role_graph import RoleEndpoints, locate
from graph_memory.extraction.corpus_reader.identity import (
    SPAN_FIELDS,
    Decision,
    Occurrence,
    RoleKey,
    resolve,
)


def _decision(identifier, body):
    occurrence = body.pop("occurrence")
    key = RoleKey(**occurrence.pop("key"))
    return Decision(
        identifier,
        Occurrence(key, **occurrence),
        supersedes=tuple(body.pop("supersedes")),
        **body,
    )


def require_active_binding(cur, binding, *, lock: bool = False):
    sql = """
        SELECT 1 FROM workspace.world_native_binding
        WHERE world_id=%s AND native_world_id=%s AND binding_version=%s
          AND status='active'
    """
    cur.execute(sql + (" FOR UPDATE" if lock else ""), binding)
    if cur.fetchone() is None:
        raise ValueError("Stale world binding")


def lock_binding(cur, binding):
    # Serialize competing writes on the binding, including a simultaneous rebind.
    require_active_binding(cur, binding, lock=True)


def replay(conn, *, world, native_world, version, current, additions=(), endpoints=()):
    """Append one atomic batch and return only assignments to current occurrences."""
    binding = world, native_world, version
    with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
        lock_binding(cur, binding)
        return replay_at_binding(
            cur, binding, current=current, additions=additions,
            endpoints=RoleEndpoints(tuple(endpoints)),
        )


def read_decision_rows(cur, binding):
    cur.execute(
        """
        SELECT identifier, payload FROM ingest.role_decision
        WHERE world_id=%s AND native_world_id=%s AND binding_version=%s
        """,
        binding,
    )
    return cur


def replay_decision_rows(world, *, current, endpoints: RoleEndpoints, rows):
    """Resolve decisions already read from the caller's checked snapshot."""
    result, _ = _resolve_decisions(world, current, endpoints, (), lambda: rows)
    return result


def _resolve_decisions(world, current, endpoints, additions, read_rows):
    current, additions = tuple(current), tuple(additions)
    if any(o.key.role in SPAN_FIELDS for o in current):
        raise ValueError("Mentions require current field evidence")
    if any(o.world != world for o in current) or any(
        d.occurrence.world != world for d in additions
    ):
        raise ValueError("Foreign world")
    history = {i: _decision(i, b) for i, b in read_rows()}
    if any(d.occurrence.world != world for d in history.values()):
        raise ValueError("Foreign stored decision")
    sources = endpoints.mentions
    spans = {
        d.occurrence
        for d in (*history.values(), *additions)
        if locate(sources, d.occurrence)
    }
    current = (*current, *spans)
    visible = set(current)
    pending = {}
    for d in additions:
        if d.identifier not in history:
            if d.occurrence not in visible:
                raise ValueError("Stale occurrence")
            pending[d.identifier] = d
    return resolve(current, (*history.values(), *additions)), pending


def replay_at_binding(cur, binding, *, current, endpoints: RoleEndpoints, additions=()):
    """Read from a checked snapshot. Additions require the binding write lock."""
    result, pending = _resolve_decisions(
        binding[0], current, endpoints, additions, lambda: read_decision_rows(cur, binding),
    )
    if pending:
        entries = []
        for identifier, d in pending.items():
            body = asdict(d)
            if d.world_anchor is None:
                del body["world_anchor"]
            del body["identifier"]
            entries.append((identifier, Jsonb(body)))
        cur.executemany(
            """
            INSERT INTO ingest.role_decision
            (world_id,native_world_id,binding_version,identifier,payload)
            VALUES (%s,%s,%s,%s,%s)
        """,
            [(*binding, i, b) for i, b in entries],
        )
    return result
