"""Give an Adventure card cue its own identity when the GM pins an idea."""

from alembic import op

revision = "20261226_0299"
down_revision = "20261226_0298"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE loose_ends.scene_pin
            ADD COLUMN cue_id uuid, ADD COLUMN idea_title text,
            DROP CONSTRAINT scene_pin_pkey, ALTER COLUMN thread_id DROP NOT NULL,
            ADD CONSTRAINT scene_pin_linked UNIQUE (world_id, playable_id, scene_id, thread_id),
            ADD CONSTRAINT scene_pin_kind CHECK (
                (thread_id IS NULL AND cue_id IS NOT NULL AND idea_title IS NOT NULL)
                OR (thread_id IS NOT NULL AND cue_id IS NULL AND idea_title IS NULL)
            );
        CREATE UNIQUE INDEX loose_end_idea_cue_key ON loose_ends.scene_pin (world_id, playable_id, scene_id, cue_id)
            WHERE cue_id IS NOT NULL;
    """)


def downgrade():
    conn = op.get_bind()
    conn.exec_driver_sql("LOCK TABLE loose_ends.scene_pin IN ACCESS EXCLUSIVE MODE")
    if conn.exec_driver_sql("SELECT EXISTS (SELECT FROM loose_ends.scene_pin WHERE thread_id IS NULL)").scalar_one():
        raise RuntimeError("Downgrade would discard private idea cues")
    op.execute("""
        ALTER TABLE loose_ends.scene_pin DROP CONSTRAINT scene_pin_linked, DROP CONSTRAINT scene_pin_kind,
            ALTER COLUMN thread_id SET NOT NULL, DROP COLUMN cue_id, DROP COLUMN idea_title,
            ADD PRIMARY KEY (world_id, playable_id, scene_id, thread_id);
    """)
