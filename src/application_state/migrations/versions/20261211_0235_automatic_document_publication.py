"""Retain exact automatic Graph publication attempts for current document work."""

from alembic import op

revision = "20261211_0235"
down_revision = "20261211_0234"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE ingest.document_publication_candidate (
            work_id bigint NOT NULL REFERENCES ingest.document_revision_work(work_id) ON DELETE CASCADE,
            binding_version bigint NOT NULL CHECK (binding_version > 0),
            kind text NOT NULL CHECK (kind IN ('node', 'edge', 'source_observation')),
            candidate_id text NOT NULL CHECK (length(candidate_id) > 0),
            run_id text NOT NULL CHECK (length(run_id) > 0),
            label text NOT NULL,
            state text NOT NULL CHECK (state IN ('deferred', 'rejected', 'prepared', 'published')),
            generation bigint NOT NULL DEFAULT 1 CHECK (generation > 0),
            payload jsonb NOT NULL CHECK (jsonb_typeof(payload) = 'object'),
            PRIMARY KEY (work_id, binding_version, kind, candidate_id)
        );
        CREATE TABLE ingest.document_publication_assessment (
            work_id bigint NOT NULL REFERENCES ingest.document_revision_work(work_id) ON DELETE CASCADE,
            request_sha256 text NOT NULL CHECK (request_sha256 ~ '^[a-f0-9]{64}$'),
            receipt jsonb NOT NULL CHECK (jsonb_typeof(receipt) = 'object'),
            PRIMARY KEY (work_id, request_sha256)
        );
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dmb_app_runtime') THEN
                GRANT SELECT, INSERT ON ingest.document_publication_candidate TO dmb_app_runtime;
                GRANT SELECT, INSERT ON ingest.document_publication_assessment TO dmb_app_runtime;
                GRANT UPDATE (state, generation, payload) ON ingest.document_publication_candidate TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    raise RuntimeError("Automatic document publication receipts require forward recovery")
