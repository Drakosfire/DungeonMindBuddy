"""Queue private Loose Ends review with the saved recap intake transaction."""

from alembic import op

revision = "20261226_0301"
down_revision = "20261226_0300"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE loose_ends.recap_setting (
            world_id text PRIMARY KEY REFERENCES workspace.managed_world ON DELETE CASCADE,
            owner_subject text,
            enabled boolean NOT NULL
        );
        ALTER TABLE ingest.document_revision_work ADD CONSTRAINT document_work_recap_scope
            UNIQUE (work_id, world_id, source_id);
        CREATE TABLE loose_ends.recap_review (
            work_id bigint PRIMARY KEY,
            world_id text NOT NULL REFERENCES workspace.managed_world ON DELETE CASCADE,
            source_id uuid NOT NULL,
            attempts integer NOT NULL DEFAULT 0,
            available_at timestamptz NOT NULL DEFAULT now(),
            finished_at timestamptz,
            result_version integer NOT NULL DEFAULT 1 CHECK (result_version > 0),
            result_campaign_id text,
            result_session integer,
            suggestions jsonb,
            usage jsonb,
            CHECK (finished_at IS NULL OR (result_campaign_id IS NOT NULL AND result_session > 0
                   AND suggestions IS NOT NULL)),
            UNIQUE (work_id, world_id),
            FOREIGN KEY (work_id, world_id, source_id)
                REFERENCES ingest.document_revision_work (work_id, world_id, source_id) ON DELETE CASCADE
        );
        CREATE INDEX recap_review_pending ON loose_ends.recap_review (available_at, work_id)
            WHERE finished_at IS NULL AND attempts < 3;
        CREATE INDEX recap_review_source ON loose_ends.recap_review (world_id, source_id, work_id DESC);

        CREATE TABLE loose_ends.recap_decision (
            work_id bigint NOT NULL,
            world_id text NOT NULL REFERENCES workspace.managed_world ON DELETE CASCADE,
            result_version integer NOT NULL CHECK (result_version > 0),
            slot integer NOT NULL CHECK (slot > 0),
            title text NOT NULL,
            fingerprint text NOT NULL CHECK (fingerprint ~ '^[a-f0-9]{64}$'),
            actor text NOT NULL,
            action text NOT NULL CHECK (action IN ('track','link','dismiss')),
            thread_id uuid,
            reason text NOT NULL,
            decided_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (work_id, result_version, slot),
            FOREIGN KEY (work_id, world_id) REFERENCES loose_ends.recap_review (work_id, world_id) ON DELETE CASCADE,
            FOREIGN KEY (world_id, thread_id) REFERENCES loose_ends.thread ON DELETE CASCADE,
            CHECK ((thread_id IS NULL) = (action = 'dismiss'))
        );

        CREATE FUNCTION loose_ends.queue_recap_review() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        BEGIN
            INSERT INTO loose_ends.recap_review (work_id, world_id, source_id)
            SELECT NEW.work_id, NEW.world_id, NEW.source_id
            FROM loose_ends.recap_setting setting
            JOIN workspace.managed_world world USING (world_id)
            WHERE setting.world_id = NEW.world_id AND setting.enabled
              AND setting.owner_subject IS NOT DISTINCT FROM world.owner_subject
            ON CONFLICT (work_id) DO NOTHING;
            RETURN NULL;
        END $$;
        CREATE TRIGGER loose_end_recap_review AFTER INSERT ON ingest.document_revision_work
            FOR EACH ROW WHEN (NEW.reader_version = 'buddy-document-recap-v1')
            EXECUTE FUNCTION loose_ends.queue_recap_review();

        ALTER TABLE loose_ends.decision DROP CONSTRAINT decision_action_check;
        ALTER TABLE loose_ends.decision ADD CONSTRAINT decision_action_check CHECK (action IN
            ('create','edit','track','set_aside','dismiss','close','reopen',
             'attach_evidence','split','split_from','merge','merge_into','recap_review'));
    """)
    for table in ("recap_setting", "recap_review", "recap_decision"):
        op.execute(f"""
            CREATE TRIGGER fence_world_write AFTER INSERT OR UPDATE OR DELETE ON loose_ends.{table}
                FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('direct');
            DO $$ BEGIN
                IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'dmb_app_runtime') THEN
                    GRANT SELECT, INSERT, UPDATE ON loose_ends.{table} TO dmb_app_runtime;
                END IF;
            END $$;
        """)


def downgrade():
    raise RuntimeError("Loose Ends recap review requires forward recovery")
