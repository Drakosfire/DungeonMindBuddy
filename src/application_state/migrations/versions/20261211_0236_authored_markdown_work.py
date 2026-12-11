"""Enroll authored Markdown saves in the existing document reader queue."""

from alembic import op

revision = "20261211_0236"
down_revision = "20261211_0235"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE ingest.document_revision_work
            ADD COLUMN authored_markdown boolean NOT NULL DEFAULT false;
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dmb_app_runtime') THEN
                GRANT UPDATE (authored_markdown) ON ingest.document_revision_work TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    raise RuntimeError("Authored Markdown ingestion requires forward recovery")
