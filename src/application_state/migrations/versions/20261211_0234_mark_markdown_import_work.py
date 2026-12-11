"""Distinguish saved Markdown imports from ordinary document revisions."""

from alembic import op

revision = "20261211_0234"
down_revision = "20261211_0233"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE ingest.document_revision_work
            ADD COLUMN markdown_import boolean NOT NULL DEFAULT false;
        DO $$
        BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'dmb_app_runtime') THEN
                GRANT UPDATE (markdown_import) ON ingest.document_revision_work TO dmb_app_runtime;
            END IF;
        END
        $$;
    """)


def downgrade():
    op.execute("ALTER TABLE ingest.document_revision_work DROP COLUMN markdown_import")
