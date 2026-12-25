"""Invalidate graph displays on changes to Buddy's document and map policy."""

from alembic import op

revision = "20261225_0294"
down_revision = "20261220_0293"
branch_labels = None
depends_on = None

# Inputs to current_document_support_policy and readable_map_origins.
_INPUTS = (
    "workspace.world_native_binding",
    "content.work_object",
    "content.work_revision",
    "content.page_metadata",
    "media.map_publication",
    "media.graph_depiction",
    "media.storage",
)


def upgrade():
    op.execute("""
        CREATE TABLE workspace.graph_support_generation (
            world_id text UNIQUE REFERENCES workspace.managed_world(world_id) ON DELETE CASCADE,
            generation uuid PRIMARY KEY DEFAULT gen_random_uuid()
        );
        CREATE UNIQUE INDEX graph_support_shared ON workspace.graph_support_generation
            ((world_id IS NULL)) WHERE world_id IS NULL;
        REVOKE ALL ON workspace.graph_support_generation FROM PUBLIC;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname='dmb_app_runtime') THEN
                REVOKE ALL ON workspace.graph_support_generation FROM dmb_app_runtime;
                GRANT SELECT ON workspace.graph_support_generation TO dmb_app_runtime;
            END IF;
        END $$;

        CREATE FUNCTION workspace.new_graph_support() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
        BEGIN
            -- TRUNCATE ... CASCADE removes the shared token too.
            IF TG_OP='TRUNCATE' THEN
                INSERT INTO workspace.graph_support_generation(world_id) VALUES (NULL);
            ELSE
                INSERT INTO workspace.graph_support_generation(world_id) VALUES (NEW.world_id);
            END IF;
            RETURN NULL;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.new_graph_support() FROM PUBLIC;
        CREATE TRIGGER new_graph_support AFTER INSERT ON workspace.managed_world
            FOR EACH ROW EXECUTE FUNCTION workspace.new_graph_support();

        CREATE TRIGGER reset_shared_support AFTER TRUNCATE ON workspace.graph_support_generation
            FOR EACH STATEMENT EXECUTE FUNCTION workspace.new_graph_support();

        INSERT INTO workspace.graph_support_generation(world_id)
            SELECT world_id FROM workspace.managed_world UNION ALL SELECT NULL;

        CREATE FUNCTION workspace.invalidate_graph_support() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
        DECLARE
            prior text;
            following text;
            shared boolean := false;
        BEGIN
            -- Storage has no World key. Looking up depictions here could
            -- miss another transaction linking the asset concurrently.
            IF TG_OP='TRUNCATE' THEN
                shared := true;
            ELSIF TG_RELID='media.storage'::regclass THEN
                IF TG_OP='UPDATE' AND OLD.asset_id=NEW.asset_id
                   AND (OLD.state IN ('staged','ready'))=(NEW.state IN ('staged','ready')) THEN
                    RETURN NULL;
                END IF;
                shared := true;
            ELSIF TG_RELID='content.page_metadata'::regclass THEN
                IF TG_OP='UPDATE' AND
                    (OLD.work_object_id,OLD.visibility_state,OLD.recap_source_revision_floor)
                    IS NOT DISTINCT FROM
                    (NEW.work_object_id,NEW.visibility_state,NEW.recap_source_revision_floor) THEN
                    RETURN NULL;
                END IF;
                IF TG_OP<>'INSERT' THEN
                    SELECT world_id INTO prior FROM content.work_object
                        WHERE work_object_id=OLD.work_object_id;
                    shared := prior IS NULL;
                END IF;
                IF TG_OP<>'DELETE' THEN
                    SELECT world_id INTO following FROM content.work_object
                        WHERE work_object_id=NEW.work_object_id;
                    shared := shared OR following IS NULL;
                END IF;
            ELSE
                IF TG_RELID='content.work_object'::regclass THEN
                    IF (TG_OP='INSERT' OR OLD.kind<>'worldbuilding_source')
                       AND (TG_OP='DELETE' OR NEW.kind<>'worldbuilding_source') THEN
                        RETURN NULL;
                    END IF;
                    IF TG_OP='UPDATE' AND
                        (OLD.work_object_id,OLD.world_id,OLD.kind,OLD.status,OLD.current_revision_id)
                        IS NOT DISTINCT FROM
                        (NEW.work_object_id,NEW.world_id,NEW.kind,NEW.status,NEW.current_revision_id) THEN
                        RETURN NULL;
                    END IF;
                ELSIF TG_RELID='content.work_revision'::regclass AND TG_OP='INSERT' THEN
                    -- The immediate current_revision FK prevents referencing a
                    -- new revision until the page itself changes. Still cover
                    -- replacement of a referenced key in the same statement.
                    IF NOT EXISTS (SELECT FROM content.work_object
                        WHERE work_object_id=NEW.work_object_id AND current_revision_id=NEW.work_revision_id) THEN
                        RETURN NULL;
                    END IF;
                END IF;
                IF TG_OP<>'INSERT' THEN prior := OLD.world_id; END IF;
                IF TG_OP<>'DELETE' THEN following := NEW.world_id; END IF;
            END IF;
            IF prior IS NOT NULL THEN
                UPDATE workspace.graph_support_generation SET generation=DEFAULT WHERE world_id=prior;
                shared := shared OR NOT FOUND;
            END IF;
            IF following IS NOT NULL AND following IS DISTINCT FROM prior THEN
                UPDATE workspace.graph_support_generation SET generation=DEFAULT WHERE world_id=following;
                shared := shared OR NOT FOUND;
            END IF;
            -- A document can predate its managed World. Cover a concurrent
            -- registration or removal even when there is no local row yet.
            IF shared THEN
                UPDATE workspace.graph_support_generation SET generation=DEFAULT WHERE world_id IS NULL;
            END IF;
            RETURN NULL;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.invalidate_graph_support() FROM PUBLIC;
    """)
    for table in _INPUTS:
        op.execute(f"""
            CREATE TRIGGER invalidate_graph_support AFTER INSERT OR UPDATE OR DELETE ON {table}
                FOR EACH ROW EXECUTE FUNCTION workspace.invalidate_graph_support();
            CREATE TRIGGER truncate_graph_support AFTER TRUNCATE ON {table}
                FOR EACH STATEMENT EXECUTE FUNCTION workspace.invalidate_graph_support();
        """)


def downgrade():
    # Tokens contain no user data. A subsequent upgrade mints fresh identities.
    for table in _INPUTS:
        op.execute(f"""
            DROP TRIGGER invalidate_graph_support ON {table};
            DROP TRIGGER truncate_graph_support ON {table};
        """)
    op.execute("""
        DROP TRIGGER new_graph_support ON workspace.managed_world;
        DROP TRIGGER reset_shared_support ON workspace.graph_support_generation;
        DROP FUNCTION workspace.new_graph_support();
        DROP FUNCTION workspace.invalidate_graph_support();
        DROP TABLE workspace.graph_support_generation;
    """)
