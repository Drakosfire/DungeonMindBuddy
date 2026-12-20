"""Bind processing requests to a single revision worker."""
from alembic import op

revision = "20261217_0252"
down_revision = "20261217_0251"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE ingest.processing_operation (
            work_id bigint PRIMARY KEY REFERENCES ingest.document_revision_work ON DELETE CASCADE,
            operation_id uuid NOT NULL UNIQUE,
            page_revision bigint NOT NULL CHECK (page_revision > 0),
            subject text,
            binding text,
            session_number integer CHECK (session_number > 0),
            state text NOT NULL DEFAULT 'queued' CHECK (state IN
                ('queued','reading','unknown','failed','publishing','finished')),
            attempt_id uuid UNIQUE,
            run_id text,
            assessment_digest text,
            profile text NOT NULL,
            updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            CHECK ((state = 'queued') = (attempt_id IS NULL))
        );
        CREATE TABLE ingest.processing_request (
            request_id uuid PRIMARY KEY,
            work_id bigint NOT NULL REFERENCES ingest.processing_operation ON DELETE CASCADE
        );
        CREATE INDEX processing_request_work ON ingest.processing_request(work_id);
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dmb_app_runtime') THEN
                GRANT SELECT, INSERT ON ingest.processing_request, ingest.processing_operation TO dmb_app_runtime;
                GRANT UPDATE (state, attempt_id, run_id, updated_at, assessment_digest)
                    ON ingest.processing_operation TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    raise RuntimeError("Retain dispatch history and recover forward")
