"""Keep private GM cues on stable Adventure cards outside saved Plan and Run bytes."""

from alembic import op

revision = "20261226_0297"
down_revision = "20261226_0296"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE loose_ends.scene_pin (
            world_id text NOT NULL,
            playable_id uuid NOT NULL,
            scene_id text NOT NULL CHECK (scene_id ~ '^scene:[a-z0-9][a-z0-9._-]{0,127}$'),
            thread_id uuid NOT NULL,
            cue text NOT NULL,
            PRIMARY KEY (world_id, playable_id, scene_id, thread_id),
            FOREIGN KEY (world_id, thread_id) REFERENCES loose_ends.thread ON DELETE CASCADE
        );
        CREATE INDEX loose_end_pin_thread ON loose_ends.scene_pin (world_id, thread_id);
        CREATE TRIGGER fence_world_write AFTER INSERT OR UPDATE OR DELETE ON loose_ends.scene_pin
            FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('direct');
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'dmb_app_runtime') THEN
                GRANT SELECT, INSERT, UPDATE, DELETE ON loose_ends.scene_pin TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    conn = op.get_bind()
    conn.exec_driver_sql("LOCK TABLE loose_ends.scene_pin IN ACCESS EXCLUSIVE MODE")
    if conn.exec_driver_sql("SELECT EXISTS (SELECT FROM loose_ends.scene_pin)").scalar_one():
        raise RuntimeError("Downgrade would discard private scene pins")
    op.drop_table("scene_pin", schema="loose_ends")
