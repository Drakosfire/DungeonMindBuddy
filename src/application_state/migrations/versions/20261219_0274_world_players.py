"""Keep private sheet history append-only outside verified World cleanup."""

from alembic import op

revision = "20261219_0274"
down_revision = "20261219_0273"
branch_labels = None
depends_on = None

_TABLES = ("character_decision", "character_draft", "player_sheet_revision", "player_sheet_source", "player_sheet_save")


def upgrade():
    for table in _TABLES:
        op.execute(f"""CREATE TRIGGER fence_world_write AFTER INSERT OR UPDATE OR DELETE ON public.{table}
            FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('direct')""")
    op.execute("""
        -- The Players route uses a hosted graph principal for draft ownership.
        -- Sheet copies (including historical bindings) belong to the local
        -- World. The composite FKs prevent a decision changing draft owners.
        CREATE FUNCTION workspace.foreign_player_draft(target text, actor text) RETURNS boolean
        LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
            SELECT EXISTS (SELECT FROM public.character_draft WHERE world_id=target
                AND owner_id <> 'hosted_dms:' || actor
                AND (owner_id <> actor OR starts_with(owner_id,'hosted_dms:')))
        $$;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname='dmb_app_runtime') THEN
                GRANT EXECUTE ON FUNCTION workspace.foreign_player_draft(text,text) TO dmb_app_runtime;
            END IF;
        END $$;

        CREATE FUNCTION workspace.guard_world_players() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
        BEGIN
            IF TG_RELID <> 'workspace.purge_operation'::regclass
               OR NEW.request->>'target_kind' IS DISTINCT FROM 'world'
               OR NEW.phase_xid IS DISTINCT FROM pg_current_xact_id_if_assigned() THEN
                RAISE EXCEPTION 'Expected current World operation';
            END IF;
            IF workspace.foreign_player_draft(NEW.world_id,NEW.owner_subject) THEN
                RAISE EXCEPTION 'Private character draft belongs to another owner' USING ERRCODE='23514';
            END IF;
            IF TG_OP='INSERT' THEN RETURN NULL; END IF;
            IF OLD.cleaned_at IS NOT NULL OR NEW.cleaned_at IS NULL OR OLD.receipt IS NULL THEN
                RAISE EXCEPTION 'Expected terminal World operation';
            END IF;
            IF NOT EXISTS (SELECT FROM public.player_sheet_source WHERE world_id=NEW.world_id)
               AND NOT EXISTS (SELECT FROM public.player_sheet_save WHERE world_id=NEW.world_id) THEN
                RETURN NULL;
            END IF;
            PERFORM 1 FROM workspace.managed_world w JOIN workspace.world_native_binding b USING (world_id)
                WHERE w.world_id=NEW.world_id AND w.owner_subject=NEW.owner_subject
                  AND b.native_world_id=NEW.space_id AND b.status='active'
                FOR UPDATE OF w,b NOWAIT;
            IF NOT FOUND THEN
                RAISE EXCEPTION 'Player World binding changed' USING ERRCODE='23514';
            END IF;
            DELETE FROM public.character_decision WHERE world_id=NEW.world_id;
            DELETE FROM public.character_draft WHERE world_id=NEW.world_id;
            DELETE FROM public.player_sheet_revision WHERE world_id=NEW.world_id;
            DELETE FROM public.player_sheet_source WHERE world_id=NEW.world_id;
            DELETE FROM public.player_sheet_save WHERE world_id=NEW.world_id;
            RETURN NULL;
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.guard_world_players() FROM PUBLIC;
        CREATE TRIGGER guard_world_players AFTER INSERT OR UPDATE OF cleaned_at ON workspace.purge_operation
            FOR EACH ROW WHEN (NEW.request->>'target_kind'='world')
            EXECUTE FUNCTION workspace.guard_world_players();
    """)


def downgrade():
    op.execute("""
        LOCK TABLE workspace.purge_operation IN SHARE MODE;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM workspace.purge_operation WHERE request->>'target_kind'='world') THEN
                RAISE EXCEPTION 'Cannot remove player protection after a World claim';
            END IF;
        END $$;
        DROP TRIGGER guard_world_players ON workspace.purge_operation;
        DROP FUNCTION workspace.guard_world_players();
        DROP FUNCTION workspace.foreign_player_draft(text,text);
    """)
    for table in _TABLES:
        op.execute(f"DROP TRIGGER fence_world_write ON public.{table}")
