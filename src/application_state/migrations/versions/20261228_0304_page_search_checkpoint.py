"""Track Core passage publication separately from obsolete support withdrawal."""

from alembic import op

revision = "20261228_0304"
down_revision = "20261228_0303"
branch_labels = None
depends_on = None


def upgrade():
    # 0233 already seeded committed Pages. NULL means no confirmed publication.
    op.execute("""
        ALTER TABLE ingest.document_support_work
            ADD COLUMN indexed_generation bigint,
            ADD COLUMN indexed_object_revision bigint,
            ADD COLUMN indexed_native_world_id text,
            ADD COLUMN indexed_binding_version bigint;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'dmb_app_runtime') THEN
                GRANT UPDATE (indexed_generation, indexed_object_revision,
                              indexed_native_world_id, indexed_binding_version)
                    ON ingest.document_support_work TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    raise RuntimeError("Page search checkpoints require forward recovery")
