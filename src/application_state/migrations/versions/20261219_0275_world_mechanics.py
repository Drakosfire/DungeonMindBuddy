"""Protect mechanics history and retire World-local links and PDF reviews."""

from alembic import op

revision = "20261219_0275"
down_revision = "20261219_0274"
branch_labels = None
depends_on = None

_TABLES = ("world_mechanics.association", "public.pdf_statblock_review", "mechanics_revision.operation",
           "mechanics_revision.cancellation", "mechanics_revision.pdf_portrait", "mechanics_revision.purge")


def upgrade():
    for table in _TABLES:
        op.execute(f"""CREATE TRIGGER fence_world_write AFTER INSERT OR UPDATE OR DELETE ON {table}
            FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('direct')""")
    op.execute("""
        -- Protect new history links. Report pre-existing conflicts at review
        -- without rewriting or dropping another World's association.
        ALTER TABLE world_mechanics.association ADD CONSTRAINT association_world_key UNIQUE (association_id,world_id);
        ALTER TABLE world_mechanics.association ADD CONSTRAINT same_world_predecessor
            FOREIGN KEY (previous_association_id,world_id)
            REFERENCES world_mechanics.association(association_id,world_id) NOT VALID;

        CREATE FUNCTION workspace.mechanics_blocker(target text) RETURNS text
        LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
            SELECT CASE
                WHEN EXISTS (SELECT FROM mechanics_revision.operation
                             WHERE world_id=target AND state IN ('prepared','outcome_unknown'))
                    THEN 'Finish the pending mechanics save before deleting this World.'
                WHEN EXISTS (SELECT FROM mechanics_revision.purge WHERE world_id=target AND NOT complete)
                    THEN 'Finish the pending statblock deletion before deleting this World.'
                WHEN EXISTS (SELECT FROM mechanics_revision.operation WHERE world_id=target)
                     OR EXISTS (SELECT FROM mechanics_revision.pdf_portrait WHERE world_id=target)
                    THEN 'Statblock provider cleanup remains.'
                WHEN EXISTS (SELECT FROM world_mechanics.association a
                             JOIN world_mechanics.association b ON b.association_id=a.previous_association_id
                             WHERE target IN (a.world_id,b.world_id) AND a.world_id<>b.world_id)
                    THEN 'Mechanics history crosses World boundaries.'
            END
        $$;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname='dmb_app_runtime') THEN
                GRANT EXECUTE ON FUNCTION workspace.mechanics_blocker(text) TO dmb_app_runtime;
            END IF;
        END $$;

        CREATE FUNCTION workspace.guard_world_mechanics() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
        DECLARE blocker text;
        BEGIN
            IF TG_RELID <> 'workspace.purge_operation'::regclass
               OR NEW.request->>'target_kind' IS DISTINCT FROM 'world'
               OR NEW.phase_xid IS DISTINCT FROM pg_current_xact_id_if_assigned() THEN
                RAISE EXCEPTION 'Expected current World operation';
            END IF;
            blocker := workspace.mechanics_blocker(NEW.world_id);
            IF blocker IS NOT NULL THEN
                RAISE check_violation USING MESSAGE=blocker;
            END IF;
            IF TG_OP='INSERT' THEN RETURN NULL; END IF;
            IF OLD.cleaned_at IS NOT NULL OR NEW.cleaned_at IS NULL OR OLD.receipt IS NULL THEN
                RAISE EXCEPTION 'Expected terminal World operation';
            END IF;
            -- Canonical deletion owns the revision journal and portrait.
            -- Its identifier-only receipts continue to reject stale saves.
            IF NOT EXISTS (SELECT FROM world_mechanics.association WHERE world_id=NEW.world_id)
               AND NOT EXISTS (SELECT FROM public.pdf_statblock_review WHERE world_id=NEW.world_id)
               AND NOT EXISTS (SELECT FROM mechanics_revision.cancellation WHERE world_id=NEW.world_id) THEN
                RETURN NULL;
            END IF;
            PERFORM 1 FROM workspace.managed_world w JOIN workspace.world_native_binding b USING (world_id)
                WHERE w.world_id=NEW.world_id AND w.owner_subject=NEW.owner_subject
                  AND b.native_world_id=NEW.space_id AND b.status='active'
                FOR UPDATE OF w,b NOWAIT;
            IF NOT FOUND THEN
                RAISE EXCEPTION 'Mechanics World binding changed' USING ERRCODE='23514';
            END IF;
            DELETE FROM world_mechanics.association WHERE world_id=NEW.world_id;
            DELETE FROM public.pdf_statblock_review WHERE world_id=NEW.world_id;
            DELETE FROM mechanics_revision.cancellation WHERE world_id=NEW.world_id;
            RETURN NULL;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.guard_world_mechanics() FROM PUBLIC;
        CREATE TRIGGER guard_world_mechanics AFTER INSERT OR UPDATE OF cleaned_at ON workspace.purge_operation
            FOR EACH ROW WHEN (NEW.request->>'target_kind'='world')
            EXECUTE FUNCTION workspace.guard_world_mechanics();
    """)


def downgrade():
    op.execute("""
        LOCK TABLE workspace.purge_operation IN SHARE MODE;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM workspace.purge_operation WHERE request->>'target_kind'='world') THEN
                RAISE EXCEPTION 'Cannot remove mechanics protection after a World claim';
            END IF;
        END $$;
        DROP TRIGGER guard_world_mechanics ON workspace.purge_operation;
        DROP FUNCTION workspace.guard_world_mechanics();
        DROP FUNCTION workspace.mechanics_blocker(text);
        ALTER TABLE world_mechanics.association DROP CONSTRAINT same_world_predecessor;
        ALTER TABLE world_mechanics.association DROP CONSTRAINT association_world_key;
    """)
    for table in _TABLES:
        op.execute(f"DROP TRIGGER fence_world_write ON {table}")
