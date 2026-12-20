"""Bind unfinished World cleanup to the exact journaled reservation."""

from alembic import op

revision = "20261219_0288"
down_revision = "20261219_0287"
branch_labels = None
depends_on = None


# Reinstall only the binding predicate. Preserve each function's other
# checks, SECURITY DEFINER owner, fixed search path and existing grants.
_GUARDS = (
    "guard_world_players()", "guard_world_mechanics()", "guard_world_sources()",
    "guard_world_explorer()", "claim_world_statblocks()",
)
_CLEANUP = (
    "ack_world_image(uuid,text,text,uuid,jsonb)", "remove_world_images(uuid,text,text)",
    "ack_world_statblock(uuid,text,text,jsonb,text,text)",
    "ack_world_statblock_files(uuid,text,text,jsonb,jsonb)",
    "remove_world_catalog(uuid,text,text,text,bigint,bigint)",
)


def _reservation(request: str) -> str:
    return f"""(b.status='provisioning' AND b.provisioning_id IS NOT NULL
                AND NOT ({request} ? 'expected_revision_id')
                AND {request} @> jsonb_build_object(
                    'target_kind','world','target_id',b.native_world_id,
                    'absent_provisioning_id',b.provisioning_id,
                    'binding_version',b.binding_version,'catalog_revision',w.revision))"""


def _install(*, restore: bool):
    conn = op.get_bind()
    for signature in _GUARDS + _CLEANUP:
        request = "NEW.request" if signature in _GUARDS else "p.request"
        original = "b.status='active'"
        scoped = f"(({original} AND NOT ({request} ? 'absent_provisioning_id')) OR {_reservation(request)})"
        before, after = (scoped, original) if restore else (original, scoped)
        definition = conn.exec_driver_sql(
            f"SELECT pg_get_functiondef('workspace.{signature}'::regprocedure)"
        ).scalar_one()
        if definition.count(before) != 1:
            raise RuntimeError(f"Unexpected World binding check in {signature}")
        conn.exec_driver_sql(definition.replace(before, after))


def _lock_journal():
    op.execute("""
        LOCK TABLE workspace.purge_operation IN SHARE ROW EXCLUSIVE MODE;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM workspace.purge_operation WHERE request ? 'absent_provisioning_id') THEN
                RAISE EXCEPTION 'Cannot reinterpret a journaled World reservation';
            END IF;
        END $$;
    """)


def upgrade():
    _lock_journal()
    _install(restore=False)
    # Even empty Worlds must validate before a claim freezes publication.
    op.execute(f"""
        CREATE FUNCTION workspace.check_world_reservation() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
        BEGIN
            IF NEW.request ? 'absent_provisioning_id' THEN
                PERFORM 1 FROM workspace.managed_world w JOIN workspace.world_native_binding b USING (world_id)
                WHERE w.world_id=NEW.world_id AND w.owner_subject=NEW.owner_subject
                  AND b.native_world_id=NEW.space_id AND {_reservation("NEW.request")}
                FOR UPDATE OF w,b NOWAIT;
                IF NOT FOUND THEN
                    RAISE check_violation USING MESSAGE='World reservation changed';
                END IF;
            ELSIF NEW.request->>'target_kind'='world' AND EXISTS (
                SELECT FROM workspace.world_native_binding b
                WHERE b.status='provisioning'
                  AND (b.world_id=NEW.world_id OR b.native_world_id=NEW.space_id)
            ) THEN
                RAISE check_violation USING MESSAGE='Expected the exact World reservation';
            END IF;
            RETURN NEW;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.check_world_reservation() FROM PUBLIC;
        CREATE TRIGGER check_world_reservation BEFORE INSERT ON workspace.purge_operation
            FOR EACH ROW EXECUTE FUNCTION workspace.check_world_reservation();
    """)


def downgrade():
    _lock_journal()
    op.execute("DROP TRIGGER check_world_reservation ON workspace.purge_operation")
    op.execute("DROP FUNCTION workspace.check_world_reservation()")
    _install(restore=True)
