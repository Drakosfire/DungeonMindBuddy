"""Protect hosted originals, worker leases and map links during World removal."""

from alembic import op

revision = "20261219_0277"
down_revision = "20261219_0276"
branch_labels = None
depends_on = None

_TABLES = ("asset", "storage", "map_original", "visual_reading", "graph_depiction", "map_publication")


def upgrade():
    op.execute("""
        CREATE FUNCTION workspace.media_conflict(target text) RETURNS boolean
        LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
            SELECT EXISTS (
                SELECT 1 FROM media.asset a
                LEFT JOIN media.storage s USING (asset_id)
                WHERE a.owner_id = 'hosted_world:' || target AND (
                    s.state IS NULL OR s.state NOT IN ('staged', 'ready')
                    OR EXISTS (SELECT FROM media.visual_reading r WHERE r.asset_id=a.asset_id
                               AND r.state='running' AND r.due_at>statement_timestamp())
                    OR EXISTS (SELECT FROM media.graph_depiction d
                               WHERE d.asset_id=a.asset_id AND d.world_id<>target)
                    OR EXISTS (SELECT FROM media.map_publication p
                               WHERE p.asset_id=a.asset_id AND p.world_id<>target)
                )
            )
        $$;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname='dmb_app_runtime') THEN
                GRANT EXECUTE ON FUNCTION workspace.media_conflict(text) TO dmb_app_runtime;
            END IF;
        END $$;

        CREATE FUNCTION workspace.guard_world_media() RETURNS trigger
        LANGUAGE plpgsql SET search_path=pg_catalog AS $$
        BEGIN
            IF workspace.media_conflict(NEW.world_id) THEN
                RAISE check_violation USING MESSAGE='World image is busy, unresolved or shared';
            END IF;
            RETURN NULL;
        END $$;
        CREATE TRIGGER guard_world_media AFTER INSERT ON workspace.purge_operation
            FOR EACH ROW WHEN (NEW.request->>'target_kind'='world')
            EXECUTE FUNCTION workspace.guard_world_media();

        CREATE FUNCTION workspace.guard_media_write() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
        DECLARE
            prior boolean;
            item record;
            owner_key text;
        BEGIN
            FOREACH prior IN ARRAY ARRAY[true,false] LOOP
                IF prior THEN
                    CONTINUE WHEN TG_OP='INSERT';
                    item := OLD;
                ELSE
                    CONTINUE WHEN TG_OP='DELETE';
                    item := NEW;
                END IF;
                IF TG_RELID='media.asset'::regclass THEN
                    owner_key := item.owner_id;
                ELSE
                    IF TG_RELID IN ('media.graph_depiction'::regclass, 'media.map_publication'::regclass) THEN
                        PERFORM workspace.check_world_write(item.world_id,TG_OP='DELETE');
                    END IF;
                    SELECT owner_id INTO STRICT owner_key FROM media.asset
                        WHERE asset_id=item.asset_id FOR SHARE NOWAIT;
                END IF;
                IF starts_with(owner_key,'hosted_world:') THEN
                    PERFORM workspace.check_world_write(substr(owner_key,length('hosted_world:')+1),TG_OP='DELETE');
                END IF;
            END LOOP;
            RETURN NULL;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.guard_media_write() FROM PUBLIC;
    """)
    for table in _TABLES:
        op.execute(f"""CREATE TRIGGER guard_media_write AFTER INSERT OR UPDATE OR DELETE ON media.{table}
            FOR EACH ROW EXECUTE FUNCTION workspace.guard_media_write()""")


def downgrade():
    op.execute("""
        LOCK TABLE workspace.purge_operation IN SHARE MODE;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM workspace.purge_operation WHERE request->>'target_kind'='world') THEN
                RAISE EXCEPTION 'Cannot remove media protection after a World claim';
            END IF;
        END $$;
        DROP TRIGGER guard_world_media ON workspace.purge_operation;
        DROP FUNCTION workspace.guard_world_media();
        DROP FUNCTION workspace.media_conflict(text);
    """)
    for table in _TABLES:
        op.execute(f"DROP TRIGGER guard_media_write ON media.{table}")
    op.execute("DROP FUNCTION workspace.guard_media_write()")
