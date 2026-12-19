"""Keep session, encounter and retained history writes behind the World claim."""

from alembic import op

revision = "20261219_0268"
down_revision = "20261219_0267"
branch_labels = None
depends_on = None

_DIRECT = """
    play.run play.run_edition play.scene_edit_proposal play.session_creation_cancellation
    play.session_preparation combat.encounter combat.mechanics_adoption combat.run_scene_cancellation
    combat.run_scene_encounter combat.scene_template combat.scene_template_cancellation
""".split()

_HISTORY = {
    "run": ("play.run", "run_id", """
        play.active_run play.prepared_table_receipt play.run_manifest play.session_review_revision
        play.run_edition_revision""".split()),
    "edition": ("play.run_edition", "run_id", ["play.run_edition_revision"]),
    "template": ("combat.scene_template", "encounter_id",
                 ["combat.scene_template_version", "combat.scene_roster_receipt"]),
}


def upgrade():
    for table in _DIRECT:
        op.execute(f"""CREATE TRIGGER fence_world_write AFTER INSERT OR UPDATE OR DELETE ON {table}
            FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('direct')""")
    for kind, (parent, key, tables) in _HISTORY.items():
        op.execute(f"""
            CREATE FUNCTION workspace.fence_{kind}_history() RETURNS trigger
            LANGUAGE plpgsql SET search_path = pg_catalog AS $$
            DECLARE target text;
            BEGIN
                FOR target IN SELECT DISTINCT world_id FROM {parent}
                              WHERE {key} IN (OLD.{key}, NEW.{key})
                LOOP
                    PERFORM workspace.check_world_write(target, TG_OP='DELETE');
                END LOOP;
                RETURN NULL;
            END $$;
        """)
        for table in tables:
            op.execute(f"""CREATE TRIGGER fence_{kind}_history AFTER INSERT OR UPDATE OR DELETE ON {table}
                FOR EACH ROW EXECUTE FUNCTION workspace.fence_{kind}_history()""")


def downgrade():
    op.execute("""
        LOCK TABLE workspace.purge_operation IN SHARE MODE;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM workspace.purge_operation WHERE request->>'target_kind'='world') THEN
                RAISE EXCEPTION 'Cannot remove session protection after a World claim';
            END IF;
        END $$;
    """)
    for table in _DIRECT:
        op.execute(f"DROP TRIGGER fence_world_write ON {table}")
    for kind, (_, _, tables) in _HISTORY.items():
        for table in tables:
            op.execute(f"DROP TRIGGER fence_{kind}_history ON {table}")
        op.execute(f"DROP FUNCTION workspace.fence_{kind}_history()")
