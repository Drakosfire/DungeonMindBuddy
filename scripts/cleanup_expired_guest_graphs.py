"""Operator-only seven-day guest retention. No HTTP entry point or user-selected targets."""
import argparse
from contextlib import contextmanager
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import re
from uuid import NAMESPACE_URL, UUID, uuid5

import psycopg
from application_state.world_catalog.purge import _TRIM
from application_state.world_catalog.purge_content import CONVERSATION_CONFLICT
from application_state.world_catalog.purge_saved_work import _remove_sessions
from dungeonmind.contracts.vnext.deletion import DeletionRequest
from dungeonmind.domain.canonical import canonical_sha256
from dungeonmind.infrastructure.postgres import PostgresDatabase
from dungeonmind.infrastructure.postgres.record_world_copy import read_native_copy_completion
from dungeonmind.infrastructure.postgres.vnext_deletion import PostgresDeletionAuthority
from dungeonmind.infrastructure.postgres.vnext_knowledge import PostgresKnowledgeRevisionRepository

DUE = "s.expires_at <= statement_timestamp() - interval '168 hours'"
JOURNAL = "guest_graph_retirement_v1"


class Refused(Exception):
    pass


def require(value, reason):
    if not value:
        raise Refused(reason)


@dataclass(frozen=True)
class Guest:
    session: str
    allocation: str
    expires: str
    space: str
    genesis: str
    source: str
    managed: bool

    @property
    def world(self):
        return "guest-" + UUID(self.session).hex

    @property
    def owner(self):
        return "guest-session:" + self.session

    def request(self, head):
        identity = canonical_sha256(asdict(self))
        return DeletionRequest(
            operation_id=str(uuid5(NAMESPACE_URL, JOURNAL + ":" + identity)),
            owner_subject=self.owner, managed_world_id=self.world, space_id=self.space,
            catalog_revision=1, binding_version=1, inventory_sha256=identity,
            expected_revision_id=head, target_kind="world", target_id=self.space,
        )


def candidates(conn):
    return conn.execute(f"""
        SELECT s.session_id FROM application_state.index_graph_sessions s
        JOIN application_state.index_graph_bindings b USING (session_id)
        WHERE b.key='space_id' AND {DUE} ORDER BY s.expires_at,s.session_id
    """).fetchall()


def locked_guest(conn, sid):
    conn.execute("SET LOCAL lock_timeout='1s'")
    conn.execute("SET LOCAL statement_timeout='15s'")
    conn.execute("SET LOCAL timezone='UTC'")
    row = conn.execute(f"""
        SELECT allocation_id,expires_at FROM application_state.index_graph_sessions s
        WHERE s.session_id=%s AND {DUE} FOR UPDATE NOWAIT
    """, (sid,)).fetchone()
    require(row and re.fullmatch(r"buddy-index-graph:[0-9a-f]{32}", row[0]), "session")
    bindings = dict(conn.execute("""
        SELECT key,value FROM application_state.index_graph_bindings
        WHERE session_id=%s FOR UPDATE NOWAIT
    """, (sid,)).fetchall())
    space = bindings["space_id"]
    source = json.loads(bindings["source_snapshot"])["space_id"]
    world = "guest-" + sid.hex
    require(isinstance(source, str) and source.strip() and space and space == space.strip()
            and source.strip() != space and bindings["genesis_revision_id"], "source")
    # Same advisory key order and write fences as the catalog's purge guards.
    for key in ("buddy-world:" + world, "buddy-native:" + space):
        require(conn.execute("SELECT pg_try_advisory_xact_lock(hashtextextended(%s,0))",
                             (key,)).fetchone()[0], "busy")
    require(conn.execute("""
        SELECT FROM application_state.index_graph_bindings
         WHERE key IN ('space_id','source_snapshot')
           AND btrim(application_state.guest_graph_id(key,value),%(trim)s)=%(space)s
           AND (session_id<>%(sid)s OR key<>'space_id')
        UNION ALL SELECT FROM workspace.hosted_world_admission WHERE world_id=%(world)s
        UNION ALL SELECT FROM workspace.world_access_grant WHERE world_id=%(world)s
        UNION ALL SELECT FROM workspace.purge_operation WHERE world_id=%(world)s OR space_id=%(space)s
        UNION ALL SELECT FROM application_state.native_graph_explorer_operations
            WHERE btrim(native_world_id,%(trim)s)=%(space)s OR managed_world_id=%(world)s
        UNION ALL SELECT FROM media.map_publication WHERE btrim(native_world_id,%(trim)s)=%(space)s
        UNION ALL SELECT FROM media.graph_depiction WHERE btrim(native_world_id,%(trim)s)=%(space)s
        UNION ALL SELECT FROM public.character_draft WHERE btrim(native_world_id,%(trim)s)=%(space)s
        UNION ALL SELECT FROM public.character_decision WHERE btrim(native_world_id,%(trim)s)=%(space)s
        UNION ALL SELECT FROM public.player_sheet_revision WHERE btrim(native_world_id,%(trim)s)=%(space)s
        UNION ALL SELECT FROM public.player_sheet_source WHERE btrim(native_world_id,%(trim)s)=%(space)s
        UNION ALL SELECT FROM public.player_sheet_save WHERE btrim(native_world_id,%(trim)s)=%(space)s
        UNION ALL SELECT FROM workspace.guest_release WHERE btrim(native_world_id,%(trim)s)=%(space)s
        UNION ALL SELECT FROM workspace.guest_release_publication_receipt WHERE btrim(native_world_id,%(trim)s)=%(space)s
        LIMIT 1
    """, dict(space=space, sid=sid, world=world, trim=_TRIM)).fetchone() is None, "shared")
    owners = conn.execute("""
        SELECT owner_subject,revision FROM workspace.managed_world WHERE world_id=%s FOR UPDATE NOWAIT
    """, (world,)).fetchall()
    catalog = conn.execute("""
        SELECT world_id,native_world_id,status,binding_version,validated_head_revision_id
        FROM workspace.world_native_binding WHERE world_id=%s OR btrim(native_world_id,%s)=%s
        FOR UPDATE NOWAIT
    """, (world, _TRIM, space)).fetchall()
    guest = Guest(str(sid), row[0], row[1].isoformat(), space, bindings["genesis_revision_id"],
                  source, bool(owners))
    require(owners == ([(guest.owner, 1)] if guest.managed else []) and
            catalog == ([(world, space, "active", 1, guest.genesis)] if guest.managed else []),
            "ownership")
    return guest, json.loads(bindings[JOURNAL]) if JOURNAL in bindings else None


def verify_copy(repo, db, guest):
    copy = repo.get_space_provisioning_receipt("native-world-copy:" + guest.allocation)
    require(copy and copy.space_id == guest.space, "allocation")
    require(
        read_native_copy_completion(db, space_id=guest.space, expected_revision_id=guest.genesis),
        "copy",
    )


def authority(db, request, digest=None):
    wire = request.wire()
    fingerprint = canonical_sha256(wire)
    purge = "purge:" + canonical_sha256([JOURNAL, fingerprint, digest])

    @contextmanager
    def guard(candidate, action):
        require(candidate == request and (action == "preview" or digest), "intent")
        yield dict(actor_subject=request.owner_subject, owner_subject=request.owner_subject,
                   managed_world_id=request.managed_world_id, space_id=request.space_id,
                   catalog_revision=1, binding_version=1, inventory_sha256=request.inventory_sha256,
                   exclusive=True, mode="active", fenced_request_sha256=fingerprint,
                   confirmed_purge_id=purge, confirmed_preview_sha256=digest)

    return PostgresDeletionAuthority(db, guard=guard), dict(
        request=wire, preview_sha256=digest, purge_id=purge)


def remove_guest_conversations(conn, world):
    # Guest turns do not use the managed World trash trigger. Follow the
    # expired conversation sweeper's child-first order inside this transaction.
    require(not conn.execute("SELECT EXISTS (" + CONVERSATION_CONFLICT + ")",
                             {"world": world}).fetchone()[0], "foreign_turn")
    for table in ("turn_context_trace", "turn_rules_execution", "turn_reviewed_action"):
        conn.execute(f"""DELETE FROM agent.{table} WHERE turn_id IN
                     (SELECT turn_id FROM agent.turn WHERE world_id=%s)""", (world,))
    for table in ("command_resolution", "import_receipt", "command_receipt", "composer_draft",
                  "build_proposal_review", "build_proposal", "world_state", "turn", "conversation"):
        conn.execute(f"DELETE FROM agent.{table} WHERE world_id=%s", (world,))
    conn.execute("DELETE FROM plan_action.action WHERE world_id=%s", (world,))


def retire_app(conn, guest):
    world = guest.world
    if guest.managed:
        remove_guest_conversations(conn, world)
        # Block new inbound FKs before inspecting cross-World cascades.
        for table in ("work_object", "work_revision"):
            conn.execute(f"SELECT 1 FROM content.{table} WHERE world_id=%s FOR UPDATE NOWAIT", (world,))
        require(conn.execute("""
            SELECT 1 FROM ingest.document_revision_work d
            JOIN content.work_object w ON w.work_object_id=d.source_id
            JOIN content.work_revision r ON r.work_revision_id=d.revision_id
            WHERE %s IN (d.world_id,w.world_id,r.world_id) LIMIT 1
        """, (world,)).fetchone() is None, "ingest")
        _remove_sessions(conn, world)
        # Release the guest's seeded document copies only. Reject foreign references.
        require(conn.execute("""
            SELECT FROM content.work_revision r JOIN content.work_object w USING (work_object_id)
            WHERE %s IN (w.world_id,r.world_id) AND w.world_id IS DISTINCT FROM r.world_id
            UNION ALL SELECT FROM play.run r JOIN content.work_object w ON w.work_object_id=r.playable_work_object_id
            WHERE w.world_id=%s
            UNION ALL SELECT FROM agent.lore_page_confirmation a
            JOIN content.work_object w ON w.work_object_id=a.document_id WHERE w.world_id=%s
            UNION ALL SELECT FROM content.connected_page_operation c
            JOIN content.work_object w ON w.work_object_id=c.page_id WHERE w.world_id=%s
            LIMIT 1
        """, (world, world, world, world)).fetchone() is None, "foreign_work")
        for table in ("page_layout_writer_profile", "working_copy", "page_metadata"):
            conn.execute(f"""DELETE FROM content.{table} child USING content.work_object w
                WHERE w.world_id=%s AND child.work_object_id=w.work_object_id""", (world,))
        conn.execute("""DELETE FROM content.page_presentation p USING content.work_revision r
             WHERE r.world_id=%s AND p.work_revision_id=r.work_revision_id""", (world,))
        conn.execute("""WITH removed AS (DELETE FROM content.work_revision WHERE world_id=%s)
                     DELETE FROM content.work_object WHERE world_id=%s""", (world, world))
        require(conn.execute("""DELETE FROM workspace.world_native_binding
            WHERE world_id=%s AND native_world_id=%s""", (world, guest.space)).rowcount == 1, "binding")
        require(conn.execute("""DELETE FROM workspace.managed_world
            WHERE world_id=%s AND owner_subject=%s""", (world, guest.owner)).rowcount == 1, "owner")
    for name in ("operations", "reservations", "bindings", "sessions"):
        result = conn.execute(f"DELETE FROM application_state.index_graph_{name} WHERE session_id=%s",
                              (guest.session,))
    require(result.rowcount == 1, "session")
    conn.execute("SET CONSTRAINTS ALL IMMEDIATE")


def clean_one(conn, db, sid, apply):
    repo = PostgresKnowledgeRevisionRepository(db)
    with conn.transaction():
        guest, saved = locked_guest(conn, sid)
        if saved is None:
            verify_copy(repo, db, guest)
            request = guest.request(repo.get_head(guest.space).head_revision_id)
            service, _ = authority(db, request)
            preview = service.preview(request=request.wire())
            if not apply:
                with conn.transaction(force_rollback=True):
                    retire_app(conn, guest)
                return
            saved = dict(head=request.expected_revision_id, digest=preview["preview_sha256"],
                         request=canonical_sha256(request.wire()))
            conn.execute("""INSERT INTO application_state.index_graph_bindings(session_id,key,value)
                         VALUES (%s,%s,%s)""", (sid, JOURNAL, json.dumps(saved)))
    # Commit the exact intent before confirming in Core. A lost commit reply is
    # recovered using this same operation, even after provisioning rows disappear.
    with conn.transaction():
        current, journal = locked_guest(conn, sid)
        require(guest == current and saved == journal, "changed")
        request = current.request(saved["head"])
        require(canonical_sha256(request.wire()) == saved["request"], "changed")
        service, args = authority(db, request, saved["digest"])
        receipt = service.receipt(**args)
        if receipt is None:
            verify_copy(repo, db, current)
        if not apply:
            if receipt is None:
                preview = service.preview(request=request.wire())
                require(preview["preview_sha256"] == saved["digest"], "stale_intent")
            with conn.transaction(force_rollback=True):
                retire_app(conn, current)
            return
        retire_app(conn, current)
        if receipt is None:
            receipt = service.confirm(**args, confirmed=True)
        require(receipt and receipt == service.receipt(**args), "receipt")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--expect", type=int)
    parser.add_argument("--cohort")
    parser.add_argument("--config", type=Path)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    config = json.loads(args.config.read_text()) if args.config else os.environ
    db = PostgresDatabase(config["GUEST_GRAPH_DSN"])
    with psycopg.connect(config["GUEST_APP_DSN"], autocommit=True) as conn:
        selected = candidates(conn)
        cohort = canonical_sha256(sorted(str(row[0]) for row in selected))
        print("eligible", len(selected), "cohort", cohort, flush=True)
        require(args.cohort is None or args.cohort == cohort, "cohort")
        require(args.limit is None or args.limit > 0, "limit")
        require(args.expect is None or args.expect == len(selected), "count")
        failed = 0
        for i, (sid,) in enumerate(selected[:args.limit], 1):
            try:
                clean_one(conn, db, sid, args.apply)
            except Exception as exc:
                failed += 1
                print("deferred", i, type(exc).__name__, str(exc) if isinstance(exc, Refused) else "",
                      flush=True)
            if i % 20 == 0:
                print("processed", i, flush=True)
        print("applied" if args.apply else "previewed", len(selected[:args.limit])-failed,
              "deferred", failed, flush=True)
        return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
