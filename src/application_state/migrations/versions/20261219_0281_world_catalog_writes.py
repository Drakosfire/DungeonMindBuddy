"""Exclude catalog mutations and new graph aliases after a World claim."""

from alembic import op

revision = "20261219_0281"
down_revision = "20261219_0280"
branch_labels = None
depends_on = None

_TABLES = ("managed_world", "world_native_binding", "world_access_grant", "hosted_world_admission",
           "hosted_world_creation_receipt", "guest_release", "guest_release_publication_receipt",
           "guest_release_pointer", "guest_world_owner_generation")


def upgrade():
    # Exactly the whitespace set used by world_catalog.purge._lock_binding.
    trim = ("\t\n\v\f\r\x1c\x1d\x1e\x1f \x85\xa0\u1680"
            + "".join(map(chr, range(0x2000, 0x200b))) + "\u2028\u2029\u202f\u205f\u3000")
    op.execute(f"""
        CREATE FUNCTION workspace.guard_catalog_write() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
        DECLARE detaching boolean := false;
        BEGIN
            IF TG_RELID='workspace.hosted_world_admission'::regclass AND TG_OP='UPDATE' THEN
                -- Revocation must remain effective even during recovery.
                IF OLD.revoked_at IS NULL AND NEW.revoked_at IS NOT NULL
                   AND (NEW.world_id,NEW.creator_subject,NEW.created_at)
                       IS NOT DISTINCT FROM (OLD.world_id,OLD.creator_subject,OLD.created_at) THEN
                    RETURN NULL;
                END IF;
            END IF;
            IF TG_RELID='workspace.hosted_world_creation_receipt'::regclass AND TG_OP<>'INSERT' THEN
                IF OLD.world_id IS NULL OR TG_OP='DELETE' THEN
                    RAISE check_violation USING MESSAGE='Creation replay key is immutable';
                END IF;
                IF TG_OP='UPDATE' THEN
                    detaching := NEW.world_id IS NULL AND
                        (NEW.creator_subject,NEW.request_key,NEW.request_sha256,NEW.created_at)
                        IS NOT DISTINCT FROM (OLD.creator_subject,OLD.request_key,OLD.request_sha256,OLD.created_at);
                END IF;
                IF NOT detaching THEN
                    RAISE check_violation USING MESSAGE='Creation replay key is immutable';
                END IF;
            END IF;
            IF TG_OP<>'INSERT' THEN
                PERFORM workspace.check_world_write(OLD.world_id,TG_OP='DELETE' OR detaching);
            END IF;
            IF TG_OP<>'DELETE' THEN
                PERFORM workspace.check_world_write(NEW.world_id,false);
                IF TG_RELID IN ('workspace.world_native_binding'::regclass,'workspace.guest_release'::regclass,
                                'workspace.guest_release_publication_receipt'::regclass) THEN
                    PERFORM workspace.check_native_write(btrim(NEW.native_world_id,'{trim}'));
                END IF;
            END IF;
            RETURN NULL;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.guard_catalog_write() FROM PUBLIC;
    """)
    for table in _TABLES:
        op.execute(f"""CREATE TRIGGER guard_catalog_write AFTER INSERT OR UPDATE OR DELETE ON workspace.{table}
            FOR EACH ROW EXECUTE FUNCTION workspace.guard_catalog_write()""")


def downgrade():
    op.execute("""
        LOCK TABLE workspace.purge_operation IN SHARE MODE;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM workspace.purge_operation WHERE request->>'target_kind'='world') THEN
                RAISE EXCEPTION 'Cannot remove catalog protection after a World claim';
            END IF;
        END $$;
    """)
    for table in _TABLES:
        op.execute(f"DROP TRIGGER guard_catalog_write ON workspace.{table}")
    op.execute("DROP FUNCTION workspace.guard_catalog_write()")
