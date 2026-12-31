"""Private maintenance check on already-authorized, quiescent World bindings."""

from dataclasses import dataclass, field

from psycopg import sql
from psycopg.rows import tuple_row


_TABLES = (
    "player_sheet_source",
    "player_sheet_revision",
    "player_sheet_save",
    "character_draft",
    "character_decision",
    "player_inventory_observation",
)


@dataclass(frozen=True)
class PlayerHistory:
    world: str
    native_world: str
    version: int
    rows: tuple[tuple[str, bytes], ...] = field(repr=False)
    characters: frozenset[str] = field(repr=False)

    def counts(self):
        return {table: sum(t == table for t, _ in self.rows) for table in _TABLES}


def capture_players(conn, *, world, native_world, version):
    """Hash in Postgres so neither PDFs nor private observations leave storage."""
    scope = (world, native_world, version)
    with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
            ("players:" + world,),
        )
        cur.execute(
            """SELECT 1 FROM workspace.world_native_binding
            WHERE world_id=%s AND native_world_id=%s AND binding_version=%s
            AND status='active' FOR SHARE""",
            scope,
        )
        if cur.fetchone() is None:
            raise ValueError("Stale player binding")
        return _history(cur, scope)


def _history(cur, scope):
    rows = []
    characters = set()
    for table in _TABLES:
        inventory = table == "player_inventory_observation"
        value = sql.SQL("to_jsonb(t) - 'native_world_id'")
        if inventory:
            value += sql.SQL(" - 'binding_version'")
        pc = sql.SQL("pc_id" if table == "player_sheet_revision" else "NULL")
        query = sql.SQL("""SELECT {}, sha256(convert_to(({})::text,'UTF8'))
            FROM {} t WHERE world_id=%s AND native_world_id=%s""").format(
            pc, value, sql.Identifier("public", table)
        )
        if inventory:
            query += sql.SQL(" AND binding_version=%s")
        cur.execute(query, scope if inventory else scope[:2])
        for character, digest in cur:
            if character is not None:
                characters.add(character)
            rows.append((table, bytes(digest)))
    return PlayerHistory(*scope, tuple(sorted(rows)), frozenset(characters))


def require_player_parity(before, after, *, verified_pc_ids):
    """Reject history loss, changed rows, and sheets without verified PC continuity.

    Callers verify native PC identity under both bindings independently. Passing
    this check alone does not verify custody or graph-backed inventory state.
    """
    if before.world != after.world or after.version <= before.version:
        raise ValueError("Wrong replacement player binding")
    _require_reading_scope(before, after.native_world)
    changed = [
        table
        for table in _TABLES
        if tuple(d for t, d in before.rows if t == table)
        != tuple(d for t, d in after.rows if t == table)
    ]
    if changed:
        raise ValueError("Changed player history in " + ", ".join(changed))
    if before.characters != after.characters or not before.characters.issubset(
        verified_pc_ids
    ):
        raise ValueError("Unverified player identity")


def _require_reading_scope(before, native_world):
    # The evidence, input digest, draft base and decision lineage bind the
    # original native World. Copying JSON under another ID breaks reopen.
    if before.native_world != native_world and any(
        table in {"character_draft", "character_decision"} for table, _ in before.rows
    ):
        raise ValueError("Character readings require the original native World ID")


def _copy_history(cur, before, native_world, version):
    # Explicit column lists prevent accidental adoption of new private fields.
    columns = {
        "player_sheet_source": "digest pdf",
        "player_sheet_revision": "pc_id revision operation_id digest sheet created_at",
        "player_sheet_save": "operation_id request_hash",
        "character_draft": "pc_id revision owner_id base original created_at",
        "character_decision": "pc_id revision owner_id base sequence version operation_id decision",
        "player_inventory_observation": "pc_id campaign version sheet_revision graph_revision operation_id payload created_at",
    }
    for table in _TABLES:
        inventory = table == "player_inventory_observation"
        if not inventory and before.native_world == native_world:
            continue
        names = sql.SQL(", ").join(map(sql.Identifier, columns[table].split()))
        query = sql.SQL("""INSERT INTO {table} (world_id,native_world_id,{binding}{names})
            SELECT world_id,%s,{target}{names} FROM {table}
            WHERE world_id=%s AND native_world_id=%s""").format(
            table=sql.Identifier("public", table),
            names=names,
            binding=sql.SQL("binding_version," if inventory else ""),
            target=sql.SQL("%s," if inventory else ""),
        )
        args = [native_world]
        if inventory:
            args.append(version)
        args.extend([before.world, before.native_world])
        if inventory:
            query += sql.SQL(" AND binding_version=%s")
            args.append(before.version)
        cur.execute(query, args)


def restore_player_history(
    conn, before, *, world, native_world, version, verified_pc_ids
):
    """Internal only. Caller has checked owner, PC continuity and inventory evidence."""
    if world != before.world or version <= before.version:
        raise ValueError("Wrong replacement player binding")
    if not before.characters.issubset(verified_pc_ids):
        raise ValueError("Unverified player identity")
    with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
        dest = dict(world=world, native_world=native_world, version=version)
        current = capture_players(conn, **dest)
        if _history(cur, (world, before.native_world, before.version)) != before:
            raise ValueError("Source player history changed")
        _require_reading_scope(before, native_world)
        if current.rows != before.rows:
            if any(
                t == "player_inventory_observation"
                or native_world != before.native_world
                for t, _ in current.rows
            ):
                raise ValueError("Conflicting replacement player history")
            _copy_history(cur, before, native_world, version)
        after = capture_players(conn, **dest)
        require_player_parity(before, after, verified_pc_ids=verified_pc_ids)
        return after
