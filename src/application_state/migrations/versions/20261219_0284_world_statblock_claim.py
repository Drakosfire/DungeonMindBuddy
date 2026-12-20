"""Reserve exact provider identities in the transaction claiming their World."""

from alembic import op

revision = "20261219_0284"
down_revision = "20261219_0283"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE mechanics_revision.purge ADD COLUMN world_operation_id uuid
            REFERENCES workspace.purge_operation(operation_id);
        CREATE INDEX world_statblock_claim ON mechanics_revision.purge(world_operation_id)
            WHERE world_operation_id IS NOT NULL;

        -- Runtime INSERT grants exclude world_operation_id. Only the journal
        -- trigger can reserve targets after the World fence has closed.
        DROP TRIGGER fence_world_write ON mechanics_revision.purge;
        CREATE TRIGGER fence_world_write AFTER UPDATE OR DELETE ON mechanics_revision.purge
            FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('direct');
        CREATE TRIGGER fence_individual_insert AFTER INSERT ON mechanics_revision.purge
            FOR EACH ROW WHEN (NEW.world_operation_id IS NULL)
            EXECUTE FUNCTION content.fence_world_write('direct');

        CREATE FUNCTION workspace.claim_world_statblocks() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
        DECLARE targets jsonb := NEW.owner_preview->'statblock_targets';
        BEGIN
            IF TG_RELID <> 'workspace.purge_operation'::regclass
               OR NEW.phase_xid IS DISTINCT FROM pg_current_xact_id_if_assigned() THEN
                RAISE EXCEPTION 'Expected current World claim';
            END IF;
            IF TG_OP='UPDATE' THEN
                IF EXISTS (SELECT FROM mechanics_revision.purge
                           WHERE world_operation_id=NEW.operation_id AND NOT complete) THEN
                    RAISE check_violation USING MESSAGE='Statblock provider cleanup remains.';
                END IF;
                RETURN NULL;
            END IF;
            IF targets IS NULL OR targets='[]'::jsonb THEN RETURN NULL; END IF;
            PERFORM 1 FROM workspace.managed_world w JOIN workspace.world_native_binding b USING (world_id)
                WHERE w.world_id=NEW.world_id AND w.owner_subject=NEW.owner_subject
                  AND b.native_world_id=NEW.space_id AND b.status='active'
                FOR UPDATE OF w,b NOWAIT;
            IF NOT FOUND THEN
                RAISE check_violation USING MESSAGE='Statblock World binding changed.';
            END IF;
            IF EXISTS (SELECT FROM jsonb_array_elements(targets) t
                       WHERE NOT pg_try_advisory_xact_lock(
                           hashtextextended('mechanics-revision:' || (t->>'statblock_id'),0))) THEN
                RAISE lock_not_available USING MESSAGE='Statblock mechanics are changing.';
            END IF;
            INSERT INTO mechanics_revision.purge
                (statblock_id,world_id,draft_id,draft_version,expected_revision_id,world_operation_id)
            SELECT statblock_id,NEW.world_id,draft_id,draft_version,expected_revision_id,NEW.operation_id
            FROM jsonb_to_recordset(targets) AS x(statblock_id text,draft_id uuid,draft_version integer,
                                                  expected_revision_id text);
            IF EXISTS (
                SELECT FROM mechanics_revision.purge p WHERE p.world_operation_id=NEW.operation_id AND (
                    EXISTS (SELECT FROM world_mechanics.association a
                            WHERE a.world_id<>NEW.world_id
                              AND a.payload #>> '{proof,locator,statblock_id}'=p.statblock_id)
                    OR EXISTS (SELECT FROM mechanics_revision.operation o
                               WHERE o.statblock_id=p.statblock_id AND
                                 (o.world_id<>p.world_id OR o.draft_id<>p.draft_id OR
                                  (o.state='committed' AND o.payload #>> '{base,revision_id}'=p.expected_revision_id)))
                    OR EXISTS (SELECT FROM mechanics_revision.pdf_portrait i
                               WHERE i.statblock_id=p.statblock_id AND
                                   (i.world_id<>p.world_id OR i.draft_id<>p.draft_id)))
            ) THEN
                RAISE check_violation USING MESSAGE='Statblock history changed or shared.';
            END IF;
            RETURN NULL;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.claim_world_statblocks() FROM PUBLIC;
        -- Runs before guard_world_mechanics, which checks complete coverage.
        CREATE TRIGGER claim_world_statblocks AFTER INSERT OR UPDATE OF cleaned_at ON workspace.purge_operation
            FOR EACH ROW WHEN (NEW.request->>'target_kind'='world')
            EXECUTE FUNCTION workspace.claim_world_statblocks();

        ALTER FUNCTION workspace.mechanics_blocker(text) RENAME TO mechanics_preview_blocker;
        CREATE FUNCTION workspace.mechanics_blocker(target text) RETURNS text
        LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
            SELECT CASE
                WHEN NOT EXISTS (SELECT FROM mechanics_revision.purge
                                 WHERE world_id=target AND world_operation_id IS NOT NULL)
                    THEN workspace.mechanics_preview_blocker(target)
                WHEN EXISTS (SELECT FROM mechanics_revision.operation
                             WHERE world_id=target AND state IN ('prepared','outcome_unknown'))
                    THEN 'Finish the pending mechanics save before deleting this World.'
                WHEN EXISTS (SELECT FROM mechanics_revision.purge
                             WHERE world_id=target AND NOT complete AND world_operation_id IS NULL)
                    THEN 'Finish the pending statblock deletion before deleting this World.'
                WHEN EXISTS (
                    SELECT FROM (
                        SELECT statblock_id,draft_id FROM mechanics_revision.operation WHERE world_id=target
                        UNION ALL
                        SELECT statblock_id,draft_id FROM mechanics_revision.pdf_portrait WHERE world_id=target
                    ) h WHERE NOT EXISTS (
                        SELECT FROM mechanics_revision.purge p WHERE p.world_id=target
                          AND p.world_operation_id IS NOT NULL AND p.statblock_id=h.statblock_id
                          AND p.draft_id=h.draft_id)
                ) THEN 'Statblock provider cleanup remains.'
                WHEN EXISTS (SELECT FROM world_mechanics.association a
                             JOIN world_mechanics.association b ON b.association_id=a.previous_association_id
                             WHERE target IN (a.world_id,b.world_id) AND a.world_id<>b.world_id)
                    THEN 'Mechanics history crosses World boundaries.'
            END
        $$;
        REVOKE EXECUTE ON FUNCTION workspace.mechanics_blocker(text) FROM PUBLIC;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname='dmb_app_runtime') THEN
                REVOKE INSERT ON mechanics_revision.purge FROM dmb_app_runtime;
                GRANT INSERT (statblock_id, world_id, draft_id, draft_version, expected_revision_id)
                    ON mechanics_revision.purge TO dmb_app_runtime;
                GRANT EXECUTE ON FUNCTION workspace.mechanics_blocker(text) TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    op.execute("""
        LOCK TABLE workspace.purge_operation IN SHARE MODE;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM mechanics_revision.purge WHERE world_operation_id IS NOT NULL) THEN
                RAISE EXCEPTION 'Cannot discard World statblock reservations';
            END IF;
        END $$;
        DROP TRIGGER claim_world_statblocks ON workspace.purge_operation;
        DROP FUNCTION workspace.claim_world_statblocks();
        DROP FUNCTION workspace.mechanics_blocker(text);
        ALTER FUNCTION workspace.mechanics_preview_blocker(text) RENAME TO mechanics_blocker;
        DROP TRIGGER fence_individual_insert ON mechanics_revision.purge;
        DROP TRIGGER fence_world_write ON mechanics_revision.purge;
        CREATE TRIGGER fence_world_write AFTER INSERT OR UPDATE OR DELETE ON mechanics_revision.purge
            FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('direct');
        ALTER TABLE mechanics_revision.purge DROP COLUMN world_operation_id;
    """)
