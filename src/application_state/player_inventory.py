"""Private GM observations anchored to a sheet. No materialized inventory."""

from contextlib import nullcontext
from psycopg.types.json import Jsonb
from .errors import ApplicationStateConflictError
from .unit_of_work import checked_unit_of_work


def history(scope, binding, pc, campaign, *, conn=None):
    with (checked_unit_of_work() if conn is None else nullcontext(conn)) as conn:
        rows = conn.execute(
            """SELECT version, payload, sheet_revision, graph_revision, created_at
            FROM public.player_inventory_observation
            WHERE world_id=%s AND native_world_id=%s AND binding_version=%s AND pc_id=%s AND campaign=%s
            ORDER BY version""",
            (*scope.params(), binding, pc, campaign),
        )
        return [
            dict(
                **payload,
                version=v,
                sheet_revision=revision,
                graph_revision=graph,
                created_at=created.isoformat(),
            )
            for v, payload, revision, graph, created in rows
        ]


def lock_players(conn, scope):
    conn.execute(
        "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
        ("players:" + scope.world_id,),
    )


def append(
    scope, binding, pc, campaign, *, revision, graph, expected, operation, payload, conn=None
):
    args = (*scope.params(), binding, pc, campaign)
    with (checked_unit_of_work() if conn is None else nullcontext(conn)) as conn:
        lock_players(conn, scope)
        if (
            conn.execute(
                """SELECT FROM workspace.world_native_binding
            WHERE world_id=%s AND native_world_id=%s AND binding_version=%s AND status='active' FOR SHARE""",
                args[:3],
            ).fetchone()
            is None
        ):
            raise ApplicationStateConflictError("World changed. Reopen Players.")
        current = conn.execute(
            """SELECT max(revision) FROM public.player_sheet_revision
            WHERE world_id=%s AND native_world_id=%s AND pc_id=%s""",
            (*scope.params(), pc),
        ).fetchone()[0]
        head, seen = conn.execute(
            """SELECT max(version),bool_or(operation_id=%s)
            FROM public.player_inventory_observation
            WHERE world_id=%s AND native_world_id=%s AND binding_version=%s AND pc_id=%s AND campaign=%s""",
            (operation, *args),
        ).fetchone()
        if current != revision or (head or 0) != expected or seen:
            raise ApplicationStateConflictError(
                "Inventory changed. Reload before saving."
            )
        conn.execute(
            """INSERT INTO public.player_inventory_observation
            (world_id,native_world_id,binding_version,pc_id,campaign,version,sheet_revision,graph_revision,operation_id,payload)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (*args, expected + 1, revision, graph, operation, Jsonb(payload)),
        )


def campaigns(scope, binding, pc):
    with checked_unit_of_work() as conn:
        return {
            row[0]
            for row in conn.execute(
                """SELECT DISTINCT campaign FROM public.player_inventory_observation
            WHERE world_id=%s AND native_world_id=%s AND binding_version=%s AND pc_id=%s AND campaign<>''""",
                (*scope.params(), binding, pc),
            )
        }


def require_uncontested(conn,scope,version,pc,key,position):
    """Under the Players lock, withhold an item claimed by another holder."""
    if not key.startswith("graph:"):
        return
    axes=[(position.campaign,position.session)]
    if position.prior:
        axes.append((position.prior.campaign,position.prior.through))
    for campaign,cutoff in axes:
        for (payload,) in conn.execute(
            """SELECT DISTINCT ON (pc_id) payload FROM public.player_inventory_observation
              WHERE world_id=%s AND native_world_id=%s AND binding_version=%s
                AND pc_id<>%s AND campaign=%s AND payload->>'key'=%s
                AND NOT (payload ? 'stock_event') AND NOT (payload ? 'bond_event')
                AND (payload->'observation'->>'session')::integer<=%s
              ORDER BY pc_id,version DESC""",
            (*scope.params(),version,pc,campaign,key,cutoff),
        ):
            if payload["observation"]["state"] in {"carried","possessed"}:
                raise ApplicationStateConflictError("Review competing item holders in Players.")
