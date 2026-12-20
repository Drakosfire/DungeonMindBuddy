"""Fence extraction writes and retire exact source identities after native proof."""

from alembic import op

revision = "20261219_0276"
down_revision = "20261219_0275"
branch_labels = None
depends_on = None

_TABLES = ("source.artifact", "source.revision", "ingest.run", "ingest.component_payload")


def upgrade():
    op.execute("""
        CREATE TABLE workspace.retired_source (identity_hash bytea PRIMARY KEY);
        REVOKE ALL ON workspace.retired_source FROM PUBLIC;
        -- Standalone runs are legal. A shared digest or a supersession
        -- pointer does not confer ownership. Check nonreciprocal links too.
        CREATE FUNCTION workspace.extraction_conflict(target text) RETURNS boolean
        LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
            SELECT EXISTS (
                SELECT 1 FROM source.artifact a
                JOIN ingest.run r USING (source_artifact_id)
                WHERE a.world_id=target AND (
                    (r.source_domain, r.campaign_id, r.session_id) IS DISTINCT FROM
                    (a.source_domain, a.campaign_id, a.session_id)
                    OR EXISTS (
                        SELECT FROM ingest.run peer
                        LEFT JOIN source.artifact b USING (source_artifact_id)
                        WHERE (peer.run_id IN (r.supersedes_run_id, r.superseded_by_run_id)
                               OR peer.supersedes_run_id=r.run_id OR peer.superseded_by_run_id=r.run_id)
                          AND b.world_id IS DISTINCT FROM target
                    )
                )
            )
        $$;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname='dmb_app_runtime') THEN
                REVOKE ALL ON workspace.retired_source FROM dmb_app_runtime;
                GRANT EXECUTE ON FUNCTION workspace.extraction_conflict(text) TO dmb_app_runtime;
            END IF;
        END $$;
    """)
    op.execute("""
        CREATE FUNCTION workspace.guard_source_write() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
        DECLARE
            row_data record;
            prior boolean;
            artifact text;
            run_key text;
            run_keys text[];
            removing boolean := TG_OP='DELETE';
        BEGIN
            IF current_setting('transaction_isolation') <> 'read committed' THEN
                RAISE EXCEPTION 'Source writes require read committed';
            END IF;
            FOREACH prior IN ARRAY ARRAY[true,false] LOOP
                IF prior THEN
                    CONTINUE WHEN TG_OP='INSERT';
                    row_data := OLD;
                ELSE
                    CONTINUE WHEN removing;
                    row_data := NEW;
                END IF;
                run_keys := '{}';
                IF TG_RELID='source.artifact'::regclass THEN
                    PERFORM workspace.check_world_write(row_data.world_id, removing);
                ELSIF TG_RELID='ingest.run'::regclass THEN
                    IF NOT pg_try_advisory_xact_lock(hashtextextended('buddy-run:' || row_data.run_id,0)) THEN
                        RAISE lock_not_available USING MESSAGE='Extraction run is busy';
                    END IF;
                    run_keys := ARRAY[row_data.supersedes_run_id,row_data.superseded_by_run_id];
                ELSIF TG_RELID='ingest.component_payload'::regclass THEN
                    run_keys := ARRAY[row_data.run_id];
                ELSIF TG_RELID <> 'source.revision'::regclass THEN
                    RAISE EXCEPTION 'Unexpected source table';
                END IF;

                -- Lock before looking up ownership. A deferred lineage FK
                -- can point at a not-yet-inserted run in this transaction.
                FOREACH run_key IN ARRAY run_keys LOOP
                    CONTINUE WHEN run_key IS NULL;
                    IF NOT pg_try_advisory_xact_lock_shared(hashtextextended('buddy-run:' || run_key,0)) THEN
                        RAISE lock_not_available USING MESSAGE='Extraction run is changing';
                    END IF;
                END LOOP;
                IF TG_RELID='ingest.component_payload'::regclass THEN
                    artifact := NULL;
                ELSE
                    artifact := row_data.source_artifact_id;
                END IF;
                FOR artifact IN
                    SELECT artifact WHERE artifact IS NOT NULL
                    UNION SELECT source_artifact_id FROM ingest.run WHERE run_id=ANY(run_keys)
                LOOP
                    IF TG_RELID='source.artifact'::regclass THEN
                        IF NOT pg_try_advisory_xact_lock(hashtextextended('buddy-source:' || artifact,0)) THEN
                            RAISE lock_not_available USING MESSAGE='Source is busy';
                        END IF;
                    ELSE
                        IF NOT pg_try_advisory_xact_lock_shared(hashtextextended('buddy-source:' || artifact,0)) THEN
                            RAISE lock_not_available USING MESSAGE='Source is changing';
                        END IF;
                        PERFORM workspace.check_world_write(a.world_id, removing)
                            FROM source.artifact a WHERE a.source_artifact_id=artifact;
                    END IF;
                    IF EXISTS (SELECT FROM workspace.retired_source
                               WHERE identity_hash=sha256(convert_to(artifact,'UTF8'))) THEN
                        RAISE object_not_in_prerequisite_state USING MESSAGE='Source has been removed';
                    END IF;
                END LOOP;
            END LOOP;
            RETURN NULL;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.guard_source_write() FROM PUBLIC;
    """)
    for table in _TABLES:
        op.execute(f"""CREATE TRIGGER guard_source_write AFTER INSERT OR UPDATE OR DELETE ON {table}
            FOR EACH ROW EXECUTE FUNCTION workspace.guard_source_write()""")
    op.execute("""
        CREATE FUNCTION workspace.guard_world_sources() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
        DECLARE retired text;
        BEGIN
            IF TG_RELID <> 'workspace.purge_operation'::regclass
               OR NEW.request->>'target_kind' IS DISTINCT FROM 'world'
               OR NEW.phase_xid IS DISTINCT FROM pg_current_xact_id_if_assigned() THEN
                RAISE EXCEPTION 'Expected current World operation';
            END IF;
            IF workspace.extraction_conflict(NEW.world_id) THEN
                RAISE check_violation USING MESSAGE='Extraction history conflicts with World ownership';
            END IF;
            IF TG_OP='INSERT' THEN RETURN NULL; END IF;
            IF OLD.cleaned_at IS NOT NULL OR NEW.cleaned_at IS NULL OR OLD.receipt IS NULL THEN
                RAISE EXCEPTION 'Expected terminal World operation';
            END IF;
            IF NOT EXISTS (SELECT FROM source.artifact WHERE world_id=NEW.world_id) THEN RETURN NULL; END IF;
            PERFORM 1 FROM workspace.managed_world w JOIN workspace.world_native_binding b USING (world_id)
                WHERE w.world_id=NEW.world_id AND w.owner_subject=NEW.owner_subject
                  AND b.native_world_id=NEW.space_id AND b.status='active'
                FOR UPDATE OF w,b NOWAIT;
            IF NOT FOUND THEN
                RAISE check_violation USING MESSAGE='Source World binding changed';
            END IF;
            DELETE FROM ingest.component_payload p USING ingest.run r, source.artifact a
                WHERE p.run_id=r.run_id AND r.source_artifact_id=a.source_artifact_id AND a.world_id=NEW.world_id;
            DELETE FROM ingest.run r USING source.artifact a
                WHERE r.source_artifact_id=a.source_artifact_id AND a.world_id=NEW.world_id;
            DELETE FROM source.revision r USING source.artifact a
                WHERE r.source_artifact_id=a.source_artifact_id AND a.world_id=NEW.world_id;
            FOR retired IN DELETE FROM source.artifact WHERE world_id=NEW.world_id RETURNING source_artifact_id LOOP
                INSERT INTO workspace.retired_source VALUES (sha256(convert_to(retired,'UTF8')));
            END LOOP;
            RETURN NULL;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.guard_world_sources() FROM PUBLIC;
        CREATE TRIGGER guard_world_sources AFTER INSERT OR UPDATE OF cleaned_at ON workspace.purge_operation
            FOR EACH ROW WHEN (NEW.request->>'target_kind'='world')
            EXECUTE FUNCTION workspace.guard_world_sources();
    """)


def downgrade():
    op.execute("""
        LOCK TABLE workspace.purge_operation IN SHARE MODE;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM workspace.purge_operation WHERE request->>'target_kind'='world') THEN
                RAISE EXCEPTION 'Cannot remove source protection after a World claim';
            END IF;
        END $$;
        DROP TRIGGER guard_world_sources ON workspace.purge_operation;
        DROP FUNCTION workspace.guard_world_sources();
        DROP FUNCTION workspace.extraction_conflict(text);
    """)
    for table in _TABLES:
        op.execute(f"DROP TRIGGER guard_source_write ON {table}")
    op.execute("DROP FUNCTION workspace.guard_source_write(); DROP TABLE workspace.retired_source")
