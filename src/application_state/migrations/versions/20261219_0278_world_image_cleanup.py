"""Record exact public removal acknowledgements until verified local cleanup."""

from alembic import op

revision = "20261219_0278"
down_revision = "20261219_0277"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE workspace.image_erasure_ack (
            operation_id uuid NOT NULL REFERENCES workspace.purge_operation(operation_id),
            asset_id uuid PRIMARY KEY REFERENCES media.asset(asset_id) ON DELETE CASCADE,
            receipt_digest bytea NOT NULL
        );
        REVOKE ALL ON workspace.image_erasure_ack FROM PUBLIC;

        -- Only the provider adapter supplies a verified receipt. Do not
        -- grant direct insertion or updates to the runtime role.
        CREATE FUNCTION workspace.ack_world_image(op_id uuid, actor text, target text,
                                                  image uuid, original jsonb) RETURNS void
        LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
        DECLARE stored jsonb;
        BEGIN
            SELECT s.receipt INTO stored FROM workspace.purge_operation p
            JOIN workspace.managed_world w USING (world_id,owner_subject)
            JOIN workspace.world_native_binding b USING (world_id)
            JOIN media.asset a ON a.owner_id='hosted_world:' || p.world_id
            JOIN media.storage s ON s.asset_id=a.asset_id
            WHERE p.operation_id=op_id AND p.owner_subject=actor AND p.world_id=target
              AND p.request->>'target_kind'='world' AND p.receipt IS NOT NULL AND p.cleaned_at IS NULL
              AND b.native_world_id=p.space_id AND b.status='active'
              AND a.asset_id=image AND s.state='ready' AND s.receipt=original
            FOR SHARE OF p,w,b NOWAIT;
            IF NOT FOUND THEN
                RAISE check_violation USING MESSAGE='Expected current World and exact image receipt';
            END IF;
            INSERT INTO workspace.image_erasure_ack VALUES
                (op_id,image,sha256(convert_to(stored::text,'UTF8')))
                ON CONFLICT (asset_id) DO NOTHING;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.ack_world_image(uuid,text,text,uuid,jsonb) FROM PUBLIC;

        -- Check before the marker allows *any* ordinary media DELETE,
        -- including a caller that never invokes remove_world_images.
        CREATE FUNCTION workspace.require_world_image_acks() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
        BEGIN
            IF workspace.media_conflict(NEW.world_id) OR EXISTS (
                SELECT FROM media.asset a JOIN media.storage s USING (asset_id)
                WHERE a.owner_id='hosted_world:' || NEW.world_id AND s.state='ready' AND NOT EXISTS (
                    SELECT FROM workspace.image_erasure_ack ack WHERE ack.operation_id=NEW.operation_id
                      AND ack.asset_id=a.asset_id AND ack.receipt_digest=sha256(convert_to(s.receipt::text,'UTF8'))
                )
            ) THEN
                RAISE check_violation USING MESSAGE='World image removal is incomplete';
            END IF;
            RETURN NEW;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.require_world_image_acks() FROM PUBLIC;
        CREATE TRIGGER require_world_image_acks BEFORE UPDATE OF cleaned_at ON workspace.purge_operation
            FOR EACH ROW WHEN (NEW.cleaned_at IS NOT NULL AND NEW.request->>'target_kind'='world')
            EXECUTE FUNCTION workspace.require_world_image_acks();

        CREATE FUNCTION workspace.remove_world_images(op_id uuid, actor text, target text) RETURNS void
        LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
        DECLARE
            owner_key text := 'hosted_world:' || target;
        BEGIN
            PERFORM 1 FROM workspace.purge_operation p
            JOIN workspace.managed_world w USING (world_id,owner_subject)
            JOIN workspace.world_native_binding b USING (world_id)
            WHERE p.operation_id=op_id AND p.owner_subject=actor AND p.world_id=target
              AND p.request->>'target_kind'='world' AND p.receipt IS NOT NULL AND p.cleaned_at IS NOT NULL
              AND p.phase_xid=pg_current_xact_id_if_assigned()
              AND b.native_world_id=p.space_id AND b.status='active'
            FOR UPDATE OF p,w,b NOWAIT;
            IF NOT FOUND THEN
                RAISE check_violation USING MESSAGE='Expected terminal World transaction';
            END IF;
            DELETE FROM media.map_publication WHERE world_id=target;
            DELETE FROM media.graph_depiction WHERE world_id=target;
            DELETE FROM media.visual_reading r USING media.asset a WHERE r.asset_id=a.asset_id AND a.owner_id=owner_key;
            DELETE FROM media.map_original m USING media.asset a WHERE m.asset_id=a.asset_id AND a.owner_id=owner_key;
            DELETE FROM media.storage s USING media.asset a WHERE s.asset_id=a.asset_id AND a.owner_id=owner_key;
            DELETE FROM media.asset WHERE owner_id=owner_key;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.remove_world_images(uuid,text,text) FROM PUBLIC;

        CREATE FUNCTION workspace.finish_world_images() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
        BEGIN
            IF EXISTS (SELECT FROM media.asset WHERE owner_id='hosted_world:' || NEW.world_id)
               OR EXISTS (SELECT FROM media.map_publication WHERE world_id=NEW.world_id)
               OR EXISTS (SELECT FROM media.graph_depiction WHERE world_id=NEW.world_id) THEN
                RAISE check_violation USING MESSAGE='World images remain';
            END IF;
            RETURN NULL;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.finish_world_images() FROM PUBLIC;
        CREATE CONSTRAINT TRIGGER finish_world_images AFTER UPDATE ON workspace.purge_operation
            DEFERRABLE INITIALLY DEFERRED FOR EACH ROW
            WHEN (NEW.cleaned_at IS NOT NULL AND NEW.request->>'target_kind'='world')
            EXECUTE FUNCTION workspace.finish_world_images();
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname='dmb_app_runtime') THEN
                REVOKE ALL ON workspace.image_erasure_ack FROM dmb_app_runtime;
                GRANT SELECT ON workspace.image_erasure_ack TO dmb_app_runtime;
                GRANT EXECUTE ON FUNCTION workspace.ack_world_image(uuid,text,text,uuid,jsonb),
                    workspace.remove_world_images(uuid,text,text) TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    op.execute("""
        LOCK TABLE workspace.purge_operation IN SHARE MODE;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM workspace.purge_operation WHERE request->>'target_kind'='world') THEN
                RAISE EXCEPTION 'Cannot remove media recovery after a World claim';
            END IF;
        END $$;
        DROP TRIGGER require_world_image_acks ON workspace.purge_operation;
        DROP FUNCTION workspace.require_world_image_acks();
        DROP TRIGGER finish_world_images ON workspace.purge_operation;
        DROP FUNCTION workspace.finish_world_images();
        DROP FUNCTION workspace.remove_world_images(uuid,text,text);
        DROP FUNCTION workspace.ack_world_image(uuid,text,text,uuid,jsonb);
        DROP TABLE workspace.image_erasure_ack;
    """)
