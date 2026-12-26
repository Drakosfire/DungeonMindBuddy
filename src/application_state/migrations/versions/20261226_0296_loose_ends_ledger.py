"""Store Adventure's private loose ends and the GM's decision history."""

from alembic import op

revision = "20261226_0296"
down_revision = "20261225_0295"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE SCHEMA loose_ends;

        CREATE TABLE loose_ends.thread (
            world_id text NOT NULL REFERENCES workspace.managed_world(world_id) ON DELETE CASCADE,
            thread_id uuid NOT NULL,
            title text NOT NULL CHECK (btrim(title) <> ''),
            description text NOT NULL,
            actors text NOT NULL,
            scope_label text NOT NULL,
            status text NOT NULL CHECK (status IN ('open','parked','dismissed','closed','merged')),
            version bigint NOT NULL CHECK (version > 0),
            updated_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (world_id, thread_id)
        );

        CREATE INDEX loose_end_recent ON loose_ends.thread (world_id, updated_at DESC, thread_id);

        CREATE TABLE loose_ends.decision (
            world_id text NOT NULL,
            thread_id uuid NOT NULL,
            version bigint NOT NULL,
            actor text NOT NULL,
            action text NOT NULL CHECK (action IN
                ('create','edit','track','set_aside','dismiss','close','reopen',
                 'attach_evidence','split','split_from','merge','merge_into')),
            previous_status text,
            status text NOT NULL,
            reason text NOT NULL,
            related_thread_id uuid,
            decided_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (world_id, thread_id, version),
            FOREIGN KEY (world_id, thread_id)
                REFERENCES loose_ends.thread ON DELETE CASCADE,
            FOREIGN KEY (world_id, related_thread_id)
                REFERENCES loose_ends.thread DEFERRABLE INITIALLY DEFERRED,
            CHECK (action NOT IN ('close','merge','merge_into') OR btrim(reason) <> '')
        );

        CREATE TABLE loose_ends.manual_evidence (
            world_id text NOT NULL,
            thread_id uuid NOT NULL,
            evidence_id uuid NOT NULL,
            source_label text NOT NULL CHECK (btrim(source_label) <> ''),
            excerpt text NOT NULL CHECK (btrim(excerpt) <> ''),
            FOREIGN KEY (world_id, thread_id)
                REFERENCES loose_ends.thread ON DELETE CASCADE,
            PRIMARY KEY (world_id, thread_id, evidence_id)
        );

        CREATE TRIGGER fence_world_write AFTER INSERT OR UPDATE OR DELETE ON loose_ends.thread
            FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('direct');
        CREATE TRIGGER fence_world_write AFTER INSERT OR UPDATE OR DELETE ON loose_ends.decision
            FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('direct');
        CREATE TRIGGER fence_world_write AFTER INSERT OR UPDATE OR DELETE ON loose_ends.manual_evidence
            FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('direct');

        REVOKE ALL ON SCHEMA loose_ends FROM PUBLIC;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'dmb_app_runtime') THEN
                GRANT USAGE ON SCHEMA loose_ends TO dmb_app_runtime;
                GRANT SELECT, INSERT, UPDATE ON loose_ends.thread TO dmb_app_runtime;
                GRANT SELECT, INSERT ON loose_ends.decision, loose_ends.manual_evidence TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    conn = op.get_bind()
    conn.exec_driver_sql("LOCK TABLE loose_ends.thread IN ACCESS EXCLUSIVE MODE")
    if conn.exec_driver_sql("SELECT EXISTS (SELECT FROM loose_ends.thread)").scalar_one():
        raise RuntimeError("Downgrade would discard saved loose ends")
    op.drop_table("manual_evidence", schema="loose_ends")
    op.drop_table("decision", schema="loose_ends")
    op.drop_table("thread", schema="loose_ends")
    op.execute("DROP SCHEMA loose_ends")
